//! Renesas M32192 single-precision IEEE-754 FPU extension (`0xD...` 32-bit opcodes).
//!
//! Encoding format verified against Focus Mk3.5 IPMA firmware `F1FT-14F397-AG`:
//!
//! ```text
//!   31..28 | 27..24 | 23..20 | 19..16 | 15..12 | 11..8 |  7..0
//!    0xD   |  src1  |  0x0   |  src2  |  op_hi |  dst  | op_lo
//! ```
//!
//! Note: `seth dr, #hi16` also lives in `0xD` with bits 23..16 = `0xC0` (`mask 0xF0FF_0000`,
//! `base 0xD0C0_0000`), so `n5 == 0x0` cleanly distinguishes FPU instructions from `seth`.
//!
//! All 9 FPU opcodes present in the IPMA firmware:
//! - `(op_hi=0, op_lo=0x00)` : `fadd  dst, src1, src2` -> `f32(src1) + f32(src2)`
//! - `(op_hi=0, op_lo=0x40)` : `fsub  dst, src1, src2` -> `f32(src1) - f32(src2)`
//! - `(op_hi=1, op_lo=0x00)` : `fmul  dst, src1, src2` -> `f32(src1) * f32(src2)`
//! - `(op_hi=2, op_lo=0x00)` : `fdiv  dst, src1, src2` -> `f32(src1) / f32(src2)`
//! - `(op_hi=0, op_lo=0xC0)` : `fcmp  dst, src1, src2` -> `-1 / 0 / +1` (quiet compare)
//! - `(op_hi=0, op_lo=0xD0)` : `fcmpe dst, src1, src2` -> `-1 / 0 / +1` (signaling compare)
//! - `(op_hi=4, op_lo=0x00)` : `itof  dst, src1`       -> `(src1 as i32) as f32`
//! - `(op_hi=4, op_lo=0x40)` : `utof  dst, src1`       -> `src1 as f32`
//! - `(op_hi=4, op_lo=0x80)` : `ftoi  dst, src1`       -> `f32(src1).trunc() as i32`

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum FpuOp {
    Fadd { dst: usize, src1: usize, src2: usize },
    Fsub { dst: usize, src1: usize, src2: usize },
    Fmul { dst: usize, src1: usize, src2: usize },
    Fdiv { dst: usize, src1: usize, src2: usize },
    Fcmp { dst: usize, src1: usize, src2: usize, signaling: bool },
    Itof { dst: usize, src1: usize },
    Utof { dst: usize, src1: usize },
    Ftoi { dst: usize, src1: usize },
}

#[inline]
pub fn decode_fpu(word: u32) -> Option<FpuOp> {
    if (word >> 28) != 0xD {
        return None;
    }
    let n5 = (word >> 20) & 0xF;
    if n5 != 0 {
        return None;
    }
    let src1 = ((word >> 24) & 0xF) as usize;
    let src2 = ((word >> 16) & 0xF) as usize;
    let op_hi = (word >> 12) & 0xF;
    let dst = ((word >> 8) & 0xF) as usize;
    let op_lo = word & 0xFF;

    match (op_hi, op_lo) {
        (0, 0x00) => Some(FpuOp::Fadd { dst, src1, src2 }),
        (0, 0x40) => Some(FpuOp::Fsub { dst, src1, src2 }),
        (1, 0x00) => Some(FpuOp::Fmul { dst, src1, src2 }),
        (2, 0x00) => Some(FpuOp::Fdiv { dst, src1, src2 }),
        (0, 0xC0) => Some(FpuOp::Fcmp { dst, src1, src2, signaling: false }),
        (0, 0xD0) => Some(FpuOp::Fcmp { dst, src1, src2, signaling: true }),
        (4, 0x00) => Some(FpuOp::Itof { dst, src1 }),
        (4, 0x40) => Some(FpuOp::Utof { dst, src1 }),
        (4, 0x80) => Some(FpuOp::Ftoi { dst, src1 }),
        _ => None,
    }
}

#[inline]
pub fn exec_fpu(op: FpuOp, regs: &mut [u32; 16]) {
    match op {
        FpuOp::Fadd { dst, src1, src2 } => {
            let a = f32::from_bits(regs[src1]);
            let b = f32::from_bits(regs[src2]);
            regs[dst] = (a + b).to_bits();
        }
        FpuOp::Fsub { dst, src1, src2 } => {
            let a = f32::from_bits(regs[src1]);
            let b = f32::from_bits(regs[src2]);
            regs[dst] = (a - b).to_bits();
        }
        FpuOp::Fmul { dst, src1, src2 } => {
            let a = f32::from_bits(regs[src1]);
            let b = f32::from_bits(regs[src2]);
            regs[dst] = (a * b).to_bits();
        }
        FpuOp::Fdiv { dst, src1, src2 } => {
            let a = f32::from_bits(regs[src1]);
            let b = f32::from_bits(regs[src2]);
            regs[dst] = (a / b).to_bits();
        }
        FpuOp::Fcmp { dst, src1, src2, signaling: _ } => {
            let a = f32::from_bits(regs[src1]);
            let b = f32::from_bits(regs[src2]);
            let res: i32 = if a < b {
                -1
            } else if a > b {
                1
            } else if a == b {
                0
            } else {
                // Unordered (NaN): non-zero so `==` is false and `< 1` so `>` is false.
                -2
            };
            regs[dst] = res as u32;
        }
        FpuOp::Itof { dst, src1 } => {
            let v = (regs[src1] as i32) as f32;
            regs[dst] = v.to_bits();
        }
        FpuOp::Utof { dst, src1 } => {
            let v = regs[src1] as f32;
            regs[dst] = v.to_bits();
        }
        FpuOp::Ftoi { dst, src1 } => {
            let f = f32::from_bits(regs[src1]);
            // IEEE-754 truncation toward zero, saturating on overflow to i32::MIN/MAX
            let v = if f.is_nan() {
                0i32
            } else {
                f.trunc() as i32
            };
            regs[dst] = v as u32;
        }
    }
}

pub fn format_fpu(op: FpuOp) -> String {
    match op {
        FpuOp::Fadd { dst, src1, src2 } => format!("fadd r{dst},r{src1},r{src2}"),
        FpuOp::Fsub { dst, src1, src2 } => format!("fsub r{dst},r{src1},r{src2}"),
        FpuOp::Fmul { dst, src1, src2 } => format!("fmul r{dst},r{src1},r{src2}"),
        FpuOp::Fdiv { dst, src1, src2 } => format!("fdiv r{dst},r{src1},r{src2}"),
        FpuOp::Fcmp { dst, src1, src2, signaling } => {
            let m = if signaling { "fcmpe" } else { "fcmp" };
            format!("{m} r{dst},r{src1},r{src2}")
        }
        FpuOp::Itof { dst, src1 } => format!("itof r{dst},r{src1}"),
        FpuOp::Utof { dst, src1 } => format!("utof r{dst},r{src1}"),
        FpuOp::Ftoi { dst, src1 } => format!("ftoi r{dst},r{src1}"),
    }
}
