//! Renesas M32R / M32RX / M32192 CPU + FPU + DSP emulator core.

use std::collections::HashMap;
use std::sync::Arc;

use crate::fpu::{decode_fpu, exec_fpu};
use crate::mem::{MemError, MemoryBus};
use crate::syms::{CallProfile, SymbolTable};

pub const REG_FP: usize = 13;
pub const REG_LR: usize = 14;
pub const REG_SP: usize = 15;

/// Sentinel LR value used by `Cpu::call` to detect function return.
pub const RETURN_SENTINEL: u32 = 0xFFFF_FFF0;

#[derive(Debug)]
pub enum CpuError {
    Memory { pc: u32, err: MemError },
    UnknownInsn32 { pc: u32, word: u32 },
    UnknownInsn16 { pc: u32, slot: &'static str, insn: u16 },
    Trap { pc: u32, vector: u8 },
    StepLimit { pc: u32, limit: u64 },
    HookError { pc: u32, msg: String },
}

impl std::fmt::Display for CpuError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            CpuError::Memory { pc, err } => write!(f, "PC=0x{pc:08X}: {err}"),
            CpuError::UnknownInsn32 { pc, word } => {
                write!(f, "PC=0x{pc:08X}: unknown 32-bit insn 0x{word:08X}")
            }
            CpuError::UnknownInsn16 { pc, slot, insn } => {
                write!(f, "PC=0x{pc:08X}: unknown 16-bit {slot} insn 0x{insn:04X}")
            }
            CpuError::Trap { pc, vector } => write!(f, "PC=0x{pc:08X}: trap #{vector}"),
            CpuError::StepLimit { pc, limit } => {
                write!(f, "PC=0x{pc:08X}: exceeded step limit ({limit})")
            }
            CpuError::HookError { pc, msg } => write!(f, "PC=0x{pc:08X}: hook error: {msg}"),
        }
    }
}

impl std::error::Error for CpuError {}

/// Action returned by an address hook.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum HookAction {
    /// Hook emulated the whole function; execute `jmp lr` automatically.
    ReturnToLr,
    /// Hook adjusted PC/state itself; continue stepping from current PC.
    Continue,
    /// Stop execution immediately (e.g. breakpoint).
    Halt,
}

pub type HookFn = Box<dyn FnMut(&mut CpuState, &mut MemoryBus) -> Result<HookAction, String>>;

/// Pure CPU register/accumulator state (separate from MemoryBus & hooks so hooks can borrow both).
#[derive(Clone)]
pub struct CpuState {
    pub r: [u32; 16],
    pub pc: u32,
    /// Control registers: cr[0]=PSW (bit 0 = C), cr[1]=CBR, cr[2]=SPI, cr[3]=SPU, cr[4]=BPC, ...
    pub cr: [u32; 16],
    /// 56-bit signed DSP accumulators `a0` and `a1` (stored sign-extended in i64).
    pub acc: [i64; 2],
    /// Lock flag for `lock`/`unlock`.
    pub lock_flag: bool,
    /// Total executed 32-bit instruction packets.
    pub packets: u64,
    /// Total executed individual instructions (counting both halves of 16+16 packets).
    pub insns: u64,
}

impl CpuState {
    pub fn new() -> Self {
        Self {
            r: [0; 16],
            pc: 0,
            cr: [0; 16],
            acc: [0; 2],
            lock_flag: false,
            packets: 0,
            insns: 0,
        }
    }

    #[inline]
    pub fn c(&self) -> bool {
        (self.cr[0] & 1) != 0
    }

    #[inline]
    pub fn set_c(&mut self, val: bool) {
        if val {
            self.cr[0] |= 1;
            self.cr[1] = 1;
        } else {
            self.cr[0] &= !1;
            self.cr[1] = 0;
        }
    }

    #[inline]
    pub fn psw(&self) -> u32 {
        self.cr[0]
    }

    #[inline]
    pub fn set_psw(&mut self, val: u32) {
        self.cr[0] = val;
        self.cr[1] = val & 1;
    }
}

impl Default for CpuState {
    fn default() -> Self {
        Self::new()
    }
}

/// Sign-extend a 56-bit value into i64.
#[inline]
fn sext56(v: i64) -> i64 {
    (v << 8) >> 8
}

/// Result of executing one 16-bit instruction.
#[derive(Clone, Copy)]
enum SlotFlow {
    Next,
    Branch(u32),
    SkipRight,
}

/// Deferred state write for parallel `||` 16-bit pair execution.
#[derive(Default)]
struct ParallelDelta {
    reg_writes: [(usize, u32); 4],
    reg_count: usize,
    c_write: Option<bool>,
    psw_write: Option<u32>,
    cr_write: Option<(usize, u32)>,
    acc_write: Option<(usize, i64)>,
    branch: Option<u32>,
    lr_write: Option<u32>,
}

impl ParallelDelta {
    #[inline]
    fn write_reg(&mut self, reg: usize, val: u32) {
        self.reg_writes[self.reg_count] = (reg, val);
        self.reg_count += 1;
    }

    #[inline]
    fn apply(&self, st: &mut CpuState) {
        for i in 0..self.reg_count {
            let (reg, val) = self.reg_writes[i];
            st.r[reg] = val;
        }
        if let Some(lr) = self.lr_write {
            st.r[REG_LR] = lr;
        }
        if let Some((idx, val)) = self.cr_write {
            if idx == 0 {
                st.set_psw(val);
            } else if idx == 1 {
                st.set_c((val & 1) != 0);
            } else {
                st.cr[idx] = val;
            }
        }
        if let Some(psw) = self.psw_write {
            st.set_psw(psw);
        }
        if let Some(c) = self.c_write {
            st.set_c(c);
        }
        if let Some((a, val)) = self.acc_write {
            st.acc[a] = val;
        }
    }
}

pub struct Cpu {
    pub state: CpuState,
    pub mem: MemoryBus,
    hooks: HashMap<u32, HookFn>,
    /// Ring buffer of recent PCs for diagnostics on error.
    pub recent_pcs: [u32; 32],
    recent_idx: usize,
    pub trace_stdout: bool,
    /// Loaded symbol table (`None` = no symbols: symbolic output and tracing disabled).
    pub syms: Option<Arc<SymbolTable>>,
    /// Call tracker / profiler. `None` (the default) keeps `step()` on its original path —
    /// the only added hot-path cost is this one `Option` discriminant test.
    pub calls: Option<Box<CallProfile>>,
}

impl Cpu {
    pub fn new(mem: MemoryBus) -> Self {
        Self {
            state: CpuState::new(),
            mem,
            hooks: HashMap::new(),
            recent_pcs: [0; 32],
            recent_idx: 0,
            trace_stdout: false,
            syms: None,
            calls: None,
        }
    }

    /// Attach a symbol table (enables symbolic `--trace` lines and backtraces).
    pub fn attach_symbols(&mut self, table: Arc<SymbolTable>) {
        self.syms = Some(table);
    }

    /// Start call tracking/profiling with the attached symbol table. `trace` receives one line
    /// per call entry/return (`None` = profile only). Returns `false` if no symbols are attached.
    pub fn enable_call_profile(&mut self, trace: Option<Box<dyn std::io::Write>>) -> bool {
        let Some(table) = self.syms.clone() else {
            return false;
        };
        let mut cp = CallProfile::new(table);
        cp.set_trace_writer(trace);
        cp.resync(&self.state);
        self.calls = Some(Box::new(cp));
        true
    }

    /// Detach and return the call profile (open frames are closed first).
    pub fn take_call_profile(&mut self) -> Option<Box<CallProfile>> {
        let mut cp = self.calls.take()?;
        cp.unwind_all(&self.state);
        Some(cp)
    }

    /// Out of line so the disabled case adds only one predictable branch to `step()`.
    #[cold]
    #[inline(never)]
    fn note_call_profile(&mut self) {
        if let Some(cp) = self.calls.as_deref_mut() {
            cp.on_packet(&self.state);
        }
    }

    /// `--trace` line for one packet (gains a `<symbol+0xOFF>` column when symbols are attached).
    #[cold]
    #[inline(never)]
    fn trace_packet(&self, pc: u32, word: u32) {
        let sym = match self.syms.as_ref() {
            Some(t) => format!(" <{}>", t.format_addr(pc)),
            None => String::new(),
        };
        eprintln!(
            "PC=0x{:08X}{} W=0x{:08X} r0={:08X} r1={:08X} r4={:08X} r5={:08X} sp={:08X} C={}",
            pc,
            sym,
            word,
            self.state.r[0],
            self.state.r[1],
            self.state.r[4],
            self.state.r[5],
            self.state.r[REG_SP],
            self.state.c() as u8
        );
    }

    /// Symbol-resolved backtrace (recent-PC ring + open call frames), or `None` without symbols.
    pub fn symbolic_backtrace(&self) -> Option<String> {
        let table = self.syms.as_ref()?;
        let mut out = crate::syms::format_backtrace(table, &self.recent_pc_history());
        if let Some(cp) = self.calls.as_ref() {
            out.push_str(&cp.format_call_stack(self.state.pc));
        }
        Some(out)
    }

    pub fn add_hook<F>(&mut self, addr: u32, f: F)
    where
        F: FnMut(&mut CpuState, &mut MemoryBus) -> Result<HookAction, String> + 'static,
    {
        self.hooks.insert(addr, Box::new(f));
    }

    pub fn remove_hook(&mut self, addr: u32) {
        self.hooks.remove(&addr);
    }

    pub fn recent_pc_history(&self) -> Vec<u32> {
        let mut out = Vec::with_capacity(32);
        for i in 0..32 {
            let idx = (self.recent_idx + i) & 31;
            let pc = self.recent_pcs[idx];
            if pc != 0 {
                out.push(pc);
            }
        }
        out
    }

    /// Call an M32R function at `addr` with up to 4 arguments (`r4..r7`) and wait for return to `RETURN_SENTINEL`.
    pub fn call(&mut self, addr: u32, args: &[u32], max_packets: u64) -> Result<u32, CpuError> {
        for (i, &arg) in args.iter().take(4).enumerate() {
            self.state.r[4 + i] = arg;
        }
        self.state.r[REG_LR] = RETURN_SENTINEL;
        self.state.pc = addr;
        if let Some(cp) = self.calls.as_deref_mut() {
            cp.unwind_all(&self.state);
        }
        let res = self.run_until(RETURN_SENTINEL, max_packets);
        if res.is_ok() {
            if let Some(cp) = self.calls.as_deref_mut() {
                cp.unwind_all(&self.state);
            }
        }
        res?;
        Ok(self.state.r[0])
    }

    /// Execute until `pc == stop_pc` or a hook returns `HookAction::Halt`.
    pub fn run_until(&mut self, stop_pc: u32, max_packets: u64) -> Result<u64, CpuError> {
        let start = self.state.packets;
        while self.state.pc != stop_pc {
            if self.state.packets - start >= max_packets {
                return Err(CpuError::StepLimit {
                    pc: self.state.pc,
                    limit: max_packets,
                });
            }
            if !self.step()? {
                break;
            }
        }
        Ok(self.state.packets - start)
    }

    /// Execute a single 32-bit instruction packet at `self.state.pc`.
    /// Returns `Ok(false)` if halted by a hook.
    #[inline]
    pub fn step(&mut self) -> Result<bool, CpuError> {
        let pc = self.state.pc;
        if self.calls.is_some() {
            self.note_call_profile();
        }
        self.recent_pcs[self.recent_idx] = pc;
        self.recent_idx = (self.recent_idx + 1) & 31;

        if self.hooks.contains_key(&pc) {
            let mut hook = self.hooks.remove(&pc).unwrap();
            let res = hook(&mut self.state, &mut self.mem);
            self.hooks.insert(pc, hook);
            match res {
                Ok(HookAction::ReturnToLr) => {
                    self.state.pc = self.state.r[REG_LR] & !3;
                    self.state.packets += 1;
                    return Ok(true);
                }
                Ok(HookAction::Continue) => {
                    self.state.packets += 1;
                    return Ok(true);
                }
                Ok(HookAction::Halt) => return Ok(false),
                Err(msg) => return Err(CpuError::HookError { pc, msg }),
            }
        }

        let word = self
            .mem
            .fetch_u32(pc)
            .map_err(|err| CpuError::Memory { pc, err })?;

        if self.trace_stdout {
            self.trace_packet(pc, word);
        }

        self.state.packets += 1;

        if (word & 0x8000_0000) != 0 {
            self.state.insns += 1;
            self.exec32(pc, word)?;
        } else {
            let left = (word >> 16) as u16;
            let right_raw = (word & 0xFFFF) as u16;
            let parallel = (right_raw & 0x8000) != 0;
            let right = right_raw & 0x7FFF;

            if parallel {
                // Parallel execution: both slots read pre-packet state.
                self.state.insns += 2;
                let snap = self.state.clone();
                let mut d_left = ParallelDelta::default();
                let mut d_right = ParallelDelta::default();
                exec16_parallel(pc, "left", left, &snap, &mut self.mem, &mut d_left)?;
                exec16_parallel(pc, "right", right, &snap, &mut self.mem, &mut d_right)?;
                d_left.apply(&mut self.state);
                d_right.apply(&mut self.state);
                if let Some(target) = d_left.branch.or(d_right.branch) {
                    self.state.pc = target;
                } else {
                    self.state.pc = pc.wrapping_add(4);
                }
            } else {
                // Sequential execution: left -> right.
                self.state.insns += 1;
                match exec16_seq(pc, "left", left, &mut self.state, &mut self.mem)? {
                    SlotFlow::Branch(target) => {
                        self.state.pc = target;
                    }
                    SlotFlow::SkipRight => {
                        self.state.pc = pc.wrapping_add(4);
                    }
                    SlotFlow::Next => {
                        self.state.insns += 1;
                        match exec16_seq(pc, "right", right, &mut self.state, &mut self.mem)? {
                            SlotFlow::Branch(target) => {
                                self.state.pc = target;
                            }
                            SlotFlow::Next | SlotFlow::SkipRight => {
                                self.state.pc = pc.wrapping_add(4);
                            }
                        }
                    }
                }
            }
        }
        Ok(true)
    }

    #[inline]
    fn exec32(&mut self, pc: u32, word: u32) -> Result<(), CpuError> {
        let op_hi = word >> 28;
        let dr = ((word >> 24) & 0xF) as usize;
        let n5 = (word >> 20) & 0xF;
        let sr = ((word >> 16) & 0xF) as usize;
        let imm16 = (word & 0xFFFF) as u16;
        let simm16 = imm16 as i16 as i32;
        let next_pc = pc.wrapping_add(4);

        match op_hi {
            0x8 => match n5 {
                0xA => {
                    // add3 dr, sr, #slo16
                    self.state.r[dr] = self.state.r[sr].wrapping_add(simm16 as u32);
                    self.state.pc = next_pc;
                }
                0xC => {
                    // and3 dr, sr, #uimm16
                    self.state.r[dr] = self.state.r[sr] & (imm16 as u32);
                    self.state.pc = next_pc;
                }
                0xE => {
                    // or3 dr, sr, #ulo16
                    self.state.r[dr] = self.state.r[sr] | (imm16 as u32);
                    self.state.pc = next_pc;
                }
                0xD => {
                    // xor3 dr, sr, #uimm16
                    self.state.r[dr] = self.state.r[sr] ^ (imm16 as u32);
                    self.state.pc = next_pc;
                }
                0x8 => {
                    // addv3 dr, sr, #simm16
                    let (res, ovf) = (self.state.r[sr] as i32).overflowing_add(simm16);
                    self.state.r[dr] = res as u32;
                    self.state.set_c(ovf);
                    self.state.pc = next_pc;
                }
                0x4 if dr == 0 => {
                    // cmpi src2, #simm16
                    self.state.set_c((self.state.r[sr] as i32) < simm16);
                    self.state.pc = next_pc;
                }
                0x5 if dr == 0 => {
                    // cmpui src2, #simm16 (sign-extended to 32-bit, compared unsigned)
                    self.state.set_c(self.state.r[sr] < (simm16 as u32));
                    self.state.pc = next_pc;
                }
                0x6 => match imm16 {
                    0x0000 => {
                        // sat dr, sr
                        let v = self.state.r[sr];
                        self.state.r[dr] = if !self.state.c() {
                            v
                        } else if (v as i32) < 0 {
                            0x7FFF_FFFF
                        } else {
                            0x8000_0000
                        };
                        self.state.pc = next_pc;
                    }
                    0x0200 => {
                        // sath dr, sr
                        let v = (self.state.r[sr] as i32).clamp(-32768, 32767);
                        self.state.r[dr] = v as u32;
                        self.state.pc = next_pc;
                    }
                    0x0300 => {
                        // satb dr, sr
                        let v = (self.state.r[sr] as i32).clamp(-128, 127);
                        self.state.r[dr] = v as u32;
                        self.state.pc = next_pc;
                    }
                    _ => return Err(CpuError::UnknownInsn32 { pc, word }),
                },
                _ => return Err(CpuError::UnknownInsn32 { pc, word }),
            },
            0x9 => match n5 {
                0xF if sr == 0 => {
                    // ldi16 dr, #slo16
                    self.state.r[dr] = simm16 as u32;
                    self.state.pc = next_pc;
                }
                0xC => {
                    // sll3 dr, sr, #simm16
                    self.state.r[dr] = self.state.r[sr] << (imm16 & 0x1F);
                    self.state.pc = next_pc;
                }
                0xA => {
                    // sra3 dr, sr, #simm16
                    self.state.r[dr] = ((self.state.r[sr] as i32) >> (imm16 & 0x1F)) as u32;
                    self.state.pc = next_pc;
                }
                0x8 => {
                    // srl3 dr, sr, #simm16
                    self.state.r[dr] = self.state.r[sr] >> (imm16 & 0x1F);
                    self.state.pc = next_pc;
                }
                0x0 => {
                    // div / divh / divb
                    let rhs = self.state.r[sr] as i32;
                    if rhs != 0 {
                        let lhs = match imm16 {
                            0x0000 => self.state.r[dr] as i32,
                            0x0010 => (self.state.r[dr] as i16) as i32,
                            0x0018 => (self.state.r[dr] as i8) as i32,
                            _ => return Err(CpuError::UnknownInsn32 { pc, word }),
                        };
                        let rhs_adj = match imm16 {
                            0x0000 => rhs,
                            0x0010 => (rhs as i16) as i32,
                            0x0018 => (rhs as i8) as i32,
                            _ => unreachable!(),
                        };
                        if rhs_adj != 0 {
                            self.state.r[dr] = lhs.wrapping_div(rhs_adj) as u32;
                        }
                    }
                    self.state.pc = next_pc;
                }
                0x1 => {
                    // divu / divuh / divub
                    let (lhs, rhs) = match imm16 {
                        0x0000 => (self.state.r[dr], self.state.r[sr]),
                        0x0010 => (self.state.r[dr] & 0xFFFF, self.state.r[sr] & 0xFFFF),
                        0x0018 => (self.state.r[dr] & 0xFF, self.state.r[sr] & 0xFF),
                        _ => return Err(CpuError::UnknownInsn32 { pc, word }),
                    };
                    if rhs != 0 {
                        self.state.r[dr] = lhs / rhs;
                    }
                    self.state.pc = next_pc;
                }
                0x2 => {
                    // rem / remh / remb
                    let (lhs, rhs) = match imm16 {
                        0x0000 => (self.state.r[dr] as i32, self.state.r[sr] as i32),
                        0x0010 => ((self.state.r[dr] as i16) as i32, (self.state.r[sr] as i16) as i32),
                        0x0018 => ((self.state.r[dr] as i8) as i32, (self.state.r[sr] as i8) as i32),
                        _ => return Err(CpuError::UnknownInsn32 { pc, word }),
                    };
                    if rhs != 0 {
                        self.state.r[dr] = lhs.wrapping_rem(rhs) as u32;
                    }
                    self.state.pc = next_pc;
                }
                0x3 => {
                    // remu / remuh / remub
                    let (lhs, rhs) = match imm16 {
                        0x0000 => (self.state.r[dr], self.state.r[sr]),
                        0x0010 => (self.state.r[dr] & 0xFFFF, self.state.r[sr] & 0xFFFF),
                        0x0018 => (self.state.r[dr] & 0xFF, self.state.r[sr] & 0xFF),
                        _ => return Err(CpuError::UnknownInsn32 { pc, word }),
                    };
                    if rhs != 0 {
                        self.state.r[dr] = lhs % rhs;
                    }
                    self.state.pc = next_pc;
                }
                _ => return Err(CpuError::UnknownInsn32 { pc, word }),
            },
            0xA => {
                let addr = self.state.r[sr].wrapping_add(simm16 as u32);
                match n5 {
                    0x8 => {
                        let v = self.mem.read_u8(addr).map_err(|err| CpuError::Memory { pc, err })?;
                        self.state.r[dr] = (v as i8 as i32) as u32;
                    }
                    0x9 => {
                        let v = self.mem.read_u8(addr).map_err(|err| CpuError::Memory { pc, err })?;
                        self.state.r[dr] = v as u32;
                    }
                    0xA => {
                        let v = self.mem.read_u16(addr).map_err(|err| CpuError::Memory { pc, err })?;
                        self.state.r[dr] = (v as i16 as i32) as u32;
                    }
                    0xB => {
                        let v = self.mem.read_u16(addr).map_err(|err| CpuError::Memory { pc, err })?;
                        self.state.r[dr] = v as u32;
                    }
                    0xC => {
                        let v = self.mem.read_u32(addr).map_err(|err| CpuError::Memory { pc, err })?;
                        self.state.r[dr] = v;
                    }
                    0x0 => {
                        self.mem
                            .write_u8(addr, self.state.r[dr] as u8)
                            .map_err(|err| CpuError::Memory { pc, err })?;
                    }
                    0x2 => {
                        self.mem
                            .write_u16(addr, self.state.r[dr] as u16)
                            .map_err(|err| CpuError::Memory { pc, err })?;
                    }
                    0x4 => {
                        self.mem
                            .write_u32(addr, self.state.r[dr])
                            .map_err(|err| CpuError::Memory { pc, err })?;
                    }
                    0x6 if (dr & 8) == 0 => {
                        // bset #uimm3, @(slo16, sr) (big-endian bit numbering: #0 = 0x80, #7 = 0x01)
                        let mask = 0x80u8 >> (dr & 7);
                        let b = self.mem.read_u8(addr).map_err(|err| CpuError::Memory { pc, err })?;
                        self.mem
                            .write_u8(addr, b | mask)
                            .map_err(|err| CpuError::Memory { pc, err })?;
                    }
                    0x7 if (dr & 8) == 0 => {
                        // bclr #uimm3, @(slo16, sr)
                        let mask = 0x80u8 >> (dr & 7);
                        let b = self.mem.read_u8(addr).map_err(|err| CpuError::Memory { pc, err })?;
                        self.mem
                            .write_u8(addr, b & !mask)
                            .map_err(|err| CpuError::Memory { pc, err })?;
                    }
                    _ => return Err(CpuError::UnknownInsn32 { pc, word }),
                }
                self.state.pc = next_pc;
            }
            0xB => {
                let target = pc.wrapping_add((simm16.wrapping_mul(4)) as u32);
                let taken = match n5 {
                    0x0 => self.state.r[dr] == self.state.r[sr],
                    0x1 => self.state.r[dr] != self.state.r[sr],
                    0x8 if dr == 0 => self.state.r[sr] == 0,
                    0x9 if dr == 0 => self.state.r[sr] != 0,
                    0xA if dr == 0 => (self.state.r[sr] as i32) < 0,
                    0xB if dr == 0 => (self.state.r[sr] as i32) >= 0,
                    0xC if dr == 0 => (self.state.r[sr] as i32) <= 0,
                    0xD if dr == 0 => (self.state.r[sr] as i32) > 0,
                    _ => return Err(CpuError::UnknownInsn32 { pc, word }),
                };
                self.state.pc = if taken { target } else { next_pc };
            }
            0xD => {
                if n5 == 0xC && sr == 0 {
                    // seth dr, #hi16
                    self.state.r[dr] = (imm16 as u32) << 16;
                    self.state.pc = next_pc;
                } else if let Some(fpu_op) = decode_fpu(word) {
                    exec_fpu(fpu_op, &mut self.state.r);
                    self.state.pc = next_pc;
                } else {
                    return Err(CpuError::UnknownInsn32 { pc, word });
                }
            }
            0xE => {
                // ld24 dr, #uimm24
                self.state.r[dr] = word & 0x00FF_FFFF;
                self.state.pc = next_pc;
            }
            0xF => {
                let disp24 = (((word & 0x00FF_FFFF) as i32) << 8) >> 8;
                let target = pc.wrapping_add((disp24.wrapping_mul(4)) as u32);
                match (word >> 24) & 0xFF {
                    0xF8 => {
                        if self.state.c() {
                            self.state.r[REG_LR] = next_pc;
                            self.state.pc = target;
                        } else {
                            self.state.pc = next_pc;
                        }
                    }
                    0xF9 => {
                        if !self.state.c() {
                            self.state.r[REG_LR] = next_pc;
                            self.state.pc = target;
                        } else {
                            self.state.pc = next_pc;
                        }
                    }
                    0xFC => self.state.pc = if self.state.c() { target } else { next_pc },
                    0xFD => self.state.pc = if !self.state.c() { target } else { next_pc },
                    0xFE => {
                        self.state.r[REG_LR] = next_pc;
                        self.state.pc = target;
                    }
                    0xFF => self.state.pc = target,
                    _ => return Err(CpuError::UnknownInsn32 { pc, word }),
                }
            }
            _ => return Err(CpuError::UnknownInsn32 { pc, word }),
        }
        Ok(())
    }
}

/// Execute a 16-bit instruction in sequential mode (reads and mutates `st` directly).
#[inline]
fn exec16_seq(
    pc: u32,
    slot: &'static str,
    insn: u16,
    st: &mut CpuState,
    mem: &mut MemoryBus,
) -> Result<SlotFlow, CpuError> {
    let op = (insn >> 12) & 0xF;
    let d = ((insn >> 8) & 0xF) as usize;
    let n1 = (insn >> 4) & 0xF;
    let s = (insn & 0xF) as usize;
    let next_word = (pc & !3).wrapping_add(4);

    match op {
        0x0 => match n1 {
            0x0 => {
                // subv dr, sr
                let (res, ovf) = (st.r[d] as i32).overflowing_sub(st.r[s] as i32);
                st.r[d] = res as u32;
                st.set_c(ovf);
            }
            0x1 => {
                // subx dr, sr
                let a = st.r[d] as u64;
                let b = (st.r[s] as u64) + (st.c() as u64);
                st.r[d] = a.wrapping_sub(b) as u32;
                st.set_c(a < b);
            }
            0x2 => st.r[d] = st.r[d].wrapping_sub(st.r[s]),
            0x3 => st.r[d] = 0u32.wrapping_sub(st.r[s]),
            0x4 => st.set_c((st.r[d] as i32) < (st.r[s] as i32)),
            0x5 => st.set_c(st.r[d] < st.r[s]),
            0x6 => st.set_c(st.r[d] == st.r[s]),
            0x7 => match d {
                0x0 => st.set_c(st.r[s] == 0),
                0x3 => {
                    let v = st.r[s];
                    let has_zero = (v & 0xFF) == 0
                        || ((v >> 8) & 0xFF) == 0
                        || ((v >> 16) & 0xFF) == 0
                        || ((v >> 24) & 0xFF) == 0;
                    st.set_c(has_zero);
                }
                _ => return Err(CpuError::UnknownInsn16 { pc, slot, insn }),
            },
            0x8 => {
                // addv dr, sr
                let (res, ovf) = (st.r[d] as i32).overflowing_add(st.r[s] as i32);
                st.r[d] = res as u32;
                st.set_c(ovf);
            }
            0x9 => {
                // addx dr, sr
                let sum = (st.r[d] as u64) + (st.r[s] as u64) + (st.c() as u64);
                st.r[d] = sum as u32;
                st.set_c(sum > 0xFFFF_FFFF);
            }
            0xA => st.r[d] = st.r[d].wrapping_add(st.r[s]),
            0xB => st.r[d] = !st.r[s],
            0xC => st.r[d] &= st.r[s],
            0xD => st.r[d] ^= st.r[s],
            0xE => st.r[d] |= st.r[s],
            0xF if (d & 8) == 0 => {
                // btst #uimm3, sr (big-endian bit numbering in low byte: #0 = 0x80, #7 = 0x01)
                let mask = 0x80u32 >> (d & 7);
                st.set_c((st.r[s] & mask) != 0);
            }
            _ => return Err(CpuError::UnknownInsn16 { pc, slot, insn }),
        },
        0x1 => match n1 {
            0x0 => st.r[d] = st.r[d] >> (st.r[s] & 0x1F),
            0x2 => st.r[d] = ((st.r[d] as i32) >> (st.r[s] & 0x1F)) as u32,
            0x4 => st.r[d] = st.r[d] << (st.r[s] & 0x1F),
            0x6 => st.r[d] = st.r[d].wrapping_mul(st.r[s]),
            0x8 => st.r[d] = st.r[s],
            0x9 => {
                // mvfc dr, scr
                st.r[d] = if s == 1 { st.c() as u32 } else { st.cr[s] };
            }
            0xA => {
                // mvtc sr, dcr (dcr = d, sr = s)
                let v = st.r[s];
                if d == 0 {
                    st.set_psw(v);
                } else if d == 1 {
                    st.set_c((v & 1) != 0);
                } else {
                    st.cr[d] = v;
                }
            }
            0xC => match d {
                0xC => {
                    if st.c() {
                        return Ok(SlotFlow::Branch(st.r[s] & !3));
                    }
                }
                0xD => {
                    if !st.c() {
                        return Ok(SlotFlow::Branch(st.r[s] & !3));
                    }
                }
                0xE => {
                    let target = st.r[s] & !3;
                    st.r[REG_LR] = next_word;
                    return Ok(SlotFlow::Branch(target));
                }
                0xF => return Ok(SlotFlow::Branch(st.r[s] & !3)),
                _ => return Err(CpuError::UnknownInsn16 { pc, slot, insn }),
            },
            0xD if insn == 0x10D6 => {
                // rte
                let bpc = st.cr[4] & !3;
                let psw = st.psw();
                let new_psw = (psw & 0xFF00) | ((psw >> 8) & 0xFF);
                st.set_psw(new_psw);
                return Ok(SlotFlow::Branch(bpc));
            }
            0xF if d == 0 => {
                return Err(CpuError::Trap {
                    pc,
                    vector: s as u8,
                });
            }
            _ => return Err(CpuError::UnknownInsn16 { pc, slot, insn }),
        },
        0x2 => match n1 {
            0x0 => {
                mem.write_u8(st.r[s], st.r[d] as u8)
                    .map_err(|err| CpuError::Memory { pc, err })?;
            }
            0x1 => {
                let addr = st.r[s];
                mem.write_u8(addr, st.r[d] as u8)
                    .map_err(|err| CpuError::Memory { pc, err })?;
                st.r[s] = addr.wrapping_add(1);
            }
            0x2 => {
                mem.write_u16(st.r[s], st.r[d] as u16)
                    .map_err(|err| CpuError::Memory { pc, err })?;
            }
            0x3 => {
                let addr = st.r[s];
                mem.write_u16(addr, st.r[d] as u16)
                    .map_err(|err| CpuError::Memory { pc, err })?;
                st.r[s] = addr.wrapping_add(2);
            }
            0x4 => {
                mem.write_u32(st.r[s], st.r[d])
                    .map_err(|err| CpuError::Memory { pc, err })?;
            }
            0x5 => {
                // unlock src1, @src2
                mem.write_u32(st.r[s], st.r[d])
                    .map_err(|err| CpuError::Memory { pc, err })?;
                st.lock_flag = false;
            }
            0x6 => {
                // st src1, @+src2 (pre-increment)
                let addr = st.r[s].wrapping_add(4);
                st.r[s] = addr;
                mem.write_u32(addr, st.r[d])
                    .map_err(|err| CpuError::Memory { pc, err })?;
            }
            0x7 => {
                // st src1, @-src2 (pre-decrement)
                let val = st.r[d];
                let addr = st.r[s].wrapping_sub(4);
                st.r[s] = addr;
                mem.write_u32(addr, val)
                    .map_err(|err| CpuError::Memory { pc, err })?;
            }
            0x8 => {
                let v = mem.read_u8(st.r[s]).map_err(|err| CpuError::Memory { pc, err })?;
                st.r[d] = (v as i8 as i32) as u32;
            }
            0x9 => {
                let v = mem.read_u8(st.r[s]).map_err(|err| CpuError::Memory { pc, err })?;
                st.r[d] = v as u32;
            }
            0xA => {
                let v = mem.read_u16(st.r[s]).map_err(|err| CpuError::Memory { pc, err })?;
                st.r[d] = (v as i16 as i32) as u32;
            }
            0xB => {
                let v = mem.read_u16(st.r[s]).map_err(|err| CpuError::Memory { pc, err })?;
                st.r[d] = v as u32;
            }
            0xC => {
                let v = mem.read_u32(st.r[s]).map_err(|err| CpuError::Memory { pc, err })?;
                st.r[d] = v;
            }
            0xD => {
                // lock dr, @sr
                let v = mem.read_u32(st.r[s]).map_err(|err| CpuError::Memory { pc, err })?;
                st.r[d] = v;
                st.lock_flag = true;
            }
            0xE => {
                // ld dr, @sr+ (post-increment)
                let addr = st.r[s];
                let v = mem.read_u32(addr).map_err(|err| CpuError::Memory { pc, err })?;
                st.r[s] = addr.wrapping_add(4);
                st.r[d] = v;
            }
            _ => return Err(CpuError::UnknownInsn16 { pc, slot, insn }),
        },
        0x3 => {
            // DSP multiply / MAC (bits 7 = acc index 0/1, bits 6..4 = subop 0..7)
            let acc_idx = ((insn >> 7) & 1) as usize;
            let subop = (insn >> 4) & 7;
            let s1 = st.r[d];
            let s2 = st.r[s];
            let prod: i64 = match subop & 3 {
                0 => (((s1 >> 16) as i16 as i64) * ((s2 >> 16) as i16 as i64)) << 16, // hi
                1 => ((s1 as i16 as i64) * (s2 as i16 as i64)) << 16,                 // lo
                2 => (s1 as i32 as i64) * ((s2 >> 16) as i16 as i64),                 // whi
                3 => (s1 as i32 as i64) * (s2 as i16 as i64),                         // wlo
                _ => unreachable!(),
            };
            if (subop & 4) == 0 {
                st.acc[acc_idx] = sext56(prod);
            } else {
                st.acc[acc_idx] = sext56(st.acc[acc_idx].wrapping_add(prod));
            }
        }
        0x4 => {
            // addi dr, #simm8
            let imm = (insn as u8) as i8 as i32;
            st.r[d] = st.r[d].wrapping_add(imm as u32);
        }
        0x5 => {
            let low8 = insn & 0xFF;
            if low8 < 0x60 {
                let sh = (low8 & 0x1F) as u32;
                match low8 >> 5 {
                    0 => st.r[d] >>= sh,
                    1 => st.r[d] = ((st.r[d] as i32) >> sh) as u32,
                    2 => st.r[d] <<= sh,
                    _ => unreachable!(),
                }
            } else {
                match n1 {
                    0x7 => {
                        let acc_idx = ((insn >> 2) & 1) as usize;
                        match insn & 3 {
                            0 => {
                                // mvtachi
                                let lo24 = st.acc[acc_idx] & 0x00FF_FFFF;
                                st.acc[acc_idx] = sext56(((st.r[d] as i32 as i64) << 24) | lo24);
                            }
                            1 => {
                                // mvtaclo
                                let hi24 = st.acc[acc_idx] & !0xFFFF_FFFFi64;
                                st.acc[acc_idx] = sext56(hi24 | (st.r[d] as u64 as i64));
                            }
                            _ => return Err(CpuError::UnknownInsn16 { pc, slot, insn }),
                        }
                    }
                    0x8 | 0x9 => {
                        // rach / rac
                        let accd = ((insn >> 10) & 1) as usize;
                        let accs = ((insn >> 2) & 1) as usize;
                        let shift = ((insn & 1) + 1) as u32; // imm1: 0 -> <<1, 1 -> <<2
                        let shifted = st.acc[accs] << shift;
                        let rounded = if n1 == 0x8 {
                            // rach: round to upper 16 bits of 32-bit (add 0x8000_0000)
                            let v = shifted.wrapping_add(0x8000_0000);
                            let sat = v.clamp(-0x8000_0000_0000i64, 0x7FFF_FFFF_FFFFi64);
                            sat & !0xFFFF_FFFFi64
                        } else {
                            // rac: round to upper 32 bits (add 0x8000)
                            let v = shifted.wrapping_add(0x8000);
                            let sat = v.clamp(-0x8000_0000_0000i64, 0x7FFF_FFFF_FFFFi64);
                            sat & !0xFFFFi64
                        };
                        st.acc[accd] = sext56(rounded);
                    }
                    0xA => {
                        // mulwu1
                        let prod = (st.r[d] as i32 as i64) * ((st.r[s] & 0xFFFF) as i64);
                        st.acc[1] = sext56(prod);
                    }
                    0xB => {
                        // macwu1
                        let prod = (st.r[d] as i32 as i64) * ((st.r[s] & 0xFFFF) as i64);
                        st.acc[1] = sext56(st.acc[1].wrapping_add(prod));
                    }
                    0xC => {
                        // maclh1
                        let prod = ((st.r[d] as i16 as i64) * ((st.r[s] >> 16) as i16 as i64)) << 16;
                        st.acc[1] = sext56(st.acc[1].wrapping_add(prod));
                    }
                    0xD => {
                        // msblo
                        let prod = ((st.r[d] as i16 as i64) * (st.r[s] as i16 as i64)) << 16;
                        st.acc[0] = sext56(st.acc[0].wrapping_sub(prod));
                    }
                    0xE if insn == 0x50E4 => {
                        // sadd
                        st.acc[0] = sext56(st.acc[0].wrapping_add(st.acc[1] >> 16));
                    }
                    0xF => {
                        let acc_idx = ((insn >> 2) & 1) as usize;
                        match insn & 3 {
                            0 => st.r[d] = (st.acc[acc_idx] >> 24) as u32, // mvfachi
                            1 => st.r[d] = st.acc[acc_idx] as u32,         // mvfaclo
                            2 => st.r[d] = (st.acc[acc_idx] >> 16) as u32, // mvfacmi
                            _ => return Err(CpuError::UnknownInsn16 { pc, slot, insn }),
                        }
                    }
                    _ => return Err(CpuError::UnknownInsn16 { pc, slot, insn }),
                }
            }
        }
        0x6 => {
            // ldi8 dr, #simm8
            st.r[d] = ((insn as u8) as i8 as i32) as u32;
        }
        0x7 => {
            let disp8 = ((insn as u8) as i8 as i32).wrapping_mul(4);
            let target = (pc & !3).wrapping_add(disp8 as u32);
            match (insn >> 8) & 0xFF {
                0x70 if insn == 0x7000 => {} // nop
                0x71 => {
                    let mask = (insn & 0xFF) as u32;
                    st.set_psw(st.psw() | mask);
                }
                0x72 => {
                    let mask = (insn & 0xFF) as u32;
                    st.set_psw(st.psw() & !mask);
                }
                0x74 if insn == 0x7401 => {
                    if st.c() {
                        return Ok(SlotFlow::SkipRight);
                    }
                }
                0x75 if insn == 0x7501 => {
                    if !st.c() {
                        return Ok(SlotFlow::SkipRight);
                    }
                }
                0x78 => {
                    if st.c() {
                        st.r[REG_LR] = next_word;
                        return Ok(SlotFlow::Branch(target));
                    }
                }
                0x79 => {
                    if !st.c() {
                        st.r[REG_LR] = next_word;
                        return Ok(SlotFlow::Branch(target));
                    }
                }
                0x7C => {
                    if st.c() {
                        return Ok(SlotFlow::Branch(target));
                    }
                }
                0x7D => {
                    if !st.c() {
                        return Ok(SlotFlow::Branch(target));
                    }
                }
                0x7E => {
                    st.r[REG_LR] = next_word;
                    return Ok(SlotFlow::Branch(target));
                }
                0x7F => return Ok(SlotFlow::Branch(target)),
                _ => return Err(CpuError::UnknownInsn16 { pc, slot, insn }),
            }
        }
        _ => return Err(CpuError::UnknownInsn16 { pc, slot, insn }),
    }
    Ok(SlotFlow::Next)
}

/// Execute one half of a parallel `left || right` pair against frozen pre-packet state `snap`.
#[inline]
fn exec16_parallel(
    pc: u32,
    slot: &'static str,
    insn: u16,
    snap: &CpuState,
    mem: &mut MemoryBus,
    delta: &mut ParallelDelta,
) -> Result<(), CpuError> {
    if insn == 0x7000 {
        return Ok(());
    }
    // Clone snapshot into a local scratch state, run sequential executor, and diff modified fields.
    let mut tmp = snap.clone();
    let flow = exec16_seq(pc, slot, insn, &mut tmp, mem)?;

    for i in 0..16 {
        if tmp.r[i] != snap.r[i] {
            if i == REG_LR && matches!(flow, SlotFlow::Branch(_)) {
                delta.lr_write = Some(tmp.r[i]);
            } else {
                delta.write_reg(i, tmp.r[i]);
            }
        }
    }
    if tmp.cr[0] != snap.cr[0] {
        if (tmp.cr[0] ^ snap.cr[0]) == 1 {
            delta.c_write = Some(tmp.c());
        } else {
            delta.psw_write = Some(tmp.cr[0]);
        }
    }
    for i in 2..16 {
        if tmp.cr[i] != snap.cr[i] {
            delta.cr_write = Some((i, tmp.cr[i]));
        }
    }
    for a in 0..2 {
        if tmp.acc[a] != snap.acc[a] {
            delta.acc_write = Some((a, tmp.acc[a]));
        }
    }
    if let SlotFlow::Branch(target) = flow {
        delta.branch = Some(target);
    }
    Ok(())
}
