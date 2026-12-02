//! Focus Mk3.5 IPMA (`F1FT-14F397-AG` + `F1FT-14F398-AG`) emulation harness.
//!
//! Verified firmware addresses (`F1FT-14F397-AG`, base `0x0001_0000`):
//! - `0x000AD1B4`: Full calibration loader + 2-stage runtime JAMCRC verifier
//! - `0x000A8C2C` / `0x000A8B30`: JAMCRC-32 helper
//! - `0x00089124`: Calibration flash reader `(offset, dst, len, flags) -> 0` (hooked)
//! - `0x0002CD04`: DTC fault reporter `(dtc_id, state)` (hooked; `0x0E08`, `0`=OK, `1`=FAIL)
//! - `0x0008B9EC` / `0x0008BA0C`: RTOS mutex lock/unlock (hooked as no-op)
//! - `0x000AFD34`: AHB calibration loader 1 (`0x80BCC0`, 80 bytes)
//! - `0x000AFEE0`: AHB calibration loader 2 (`0x80C080..0x80C1E0`, 352 bytes)
//! - `0x0006C738`: M32R AHB state machine (`0x6C738..0x6E0B0`, uses M32R-FPU)
//! - `0x0006E0B4`: Target list evaluator (`0x8050A0` linked list -> dark-confirm recovery timer)
//! - `0x000250D0`: `HS 0x298` CAN TX builder (calls `0x0002A120` per signal)
//! - `0x0002A120`: COM TX signal setter `(signal_id, ptr_to_be_val)` (hooked)

use std::cell::RefCell;
use std::path::Path;
use std::rc::Rc;

use crate::cpu::{Cpu, CpuError, HookAction, REG_SP};
use crate::mem::{MemoryBus, CAL_BASE, CAL_LOAD_ADDR, FLASH_BASE};
use crate::vbf::load_bin_or_vbf;

pub const DEFAULT_STACK_TOP: u32 = 0x0083_F000;
pub const CONFIG_STRUCT_ADDR: u32 = 0x0083_E000;
pub const STATUS_OUT_ADDR: u32 = 0x0083_E100;
pub const CAM_HDR_BUF_ADDR: u32 = 0x0083_D000;
pub const TARGET_POOL_ADDR: u32 = 0x0083_C000;
pub const TARGET_NODE_STRIDE: u32 = 0x90;

/// Flash address of built-in default calibration table (stored into `0x805EC0` by `0xAF47C`).
pub const FLASH_DEFAULT_TABLE_PTR: u32 = 0x000E_B27C;

/// Key firmware function entry points.
pub mod addr {
    pub const CAL_LOAD_AND_VERIFY: u32 = 0x000A_D1B4;
    pub const CRC_HELPER: u32 = 0x000A_8C2C;
    pub const FLASH_CAL_READ: u32 = 0x0008_9124;
    pub const RTOS_MUTEX_LOCK: u32 = 0x0008_B9EC;
    pub const RTOS_MUTEX_UNLOCK: u32 = 0x0008_BA0C;
    pub const DTC_REPORT: u32 = 0x0002_CD04;
    pub const AHB_CAL_INIT_ALL: u32 = 0x0006_4078;
    pub const AHB_CAL_LOAD_1: u32 = 0x000A_FD34;
    pub const AHB_CAL_LOAD_2: u32 = 0x000A_FEE0;
    pub const AHB_STATE_MACHINE: u32 = 0x0006_C738;
    pub const AHB_TARGET_EVAL: u32 = 0x0006_E0B4;
    pub const COM_TX_CALLOUT_298: u32 = 0x0002_4650;
    pub const CAN_TX_298: u32 = 0x0002_50D0;
    pub const COM_TX_SIGNAL: u32 = 0x0002_A120;
    pub const COM_CFG_ROM: u32 = 0x000D_5058;
    /// Tier 0 hook site: first epilogue word of `0x250D0` (patched to `bl.l HOOK_298_STUB`).
    pub const HOOK_298_SITE: u32 = 0x0002_548C;
    /// Tier 0 stub in the free `0xFF` flash region `0x1013C..0x101FF` (196 B).
    pub const HOOK_298_STUB: u32 = 0x0001_013C;
    // --- Vector CANdesc UDS & HPI firmware entry points ---
    pub const DESC_SET_NEG_RESPONSE: u32 = 0x0003_6F10;
    pub const DESC_DISPATCH: u32 = 0x0003_7090;
    pub const DESC_PROCESSING_DONE: u32 = 0x0003_72F8;
    pub const IRQ_LOCK: u32 = 0x0003_9C40;
    pub const IRQ_UNLOCK: u32 = 0x0003_9C74;
    pub const HPI_READ_ALIGNED: u32 = 0x0004_F3EC;
}

/// Key RAM addresses in `F1FT-14F397-AG`.
pub mod ram {
    pub const DEFAULT_TABLE_PTR: u32 = 0x0080_5EC0;
    pub const AHB_PROFILE_PTR: u32 = 0x0080_4E60; // points to 0x80C0C8 + profile * 0x40 (default profile=1 -> 0x80C108)
    pub const CAL_PTR_BASE: u32 = 0x0082_C210;
    pub const CAL_PTR_REC27_29: u32 = 0x0082_C230; // points to 0x82C5CC after 0xAD1B4
    pub const CAL_REC27_29_BUF: u32 = 0x0082_C5CC; // 200-byte AHB cal record buffer
    pub const CAL_VALID_FLAG: u32 = 0x0082_C23C;
    pub const AHB_CAL1_DST: u32 = 0x0080_BCC0; // 80 bytes (0xAFD34)
    pub const AHB_CAL2_DST: u32 = 0x0080_C080; // 352 bytes (0xAFEE0)
    pub const AHB_CAL2_PROFILE0: u32 = 0x0080_C0C8; // Profile 0 ("Slow": 6.0s / 5.0s)
    pub const AHB_CAL2_PROFILE1: u32 = 0x0080_C108; // Profile 1 ("Normal" — ECU default: 4.0s)
    pub const AHB_CAL2_PROFILE2: u32 = 0x0080_C148; // Profile 2 ("Fast": 3.0s)
    pub const AHB_ENABLED_U32: u32 = 0x0080_C828; // must be 1 for AHB active
    pub const AHB_ACTIVE_U8: u32 = 0x0080_C81C;   // non-zero for AHB active
    pub const AHB_NIGHT_EN_U32: u32 = 0x0080_C8BC; // 1 = night/dark active
    pub const AHB_AMBIENT_DIRECT_U8: u32 = 0x0080_4E66; // 1 = use 0x80CD20/28 directly without EMA lag
    pub const AHB_AMBIENT_1: u32 = 0x0080_CD20;   // f32 ambient metric 1 (< 6.0 -> dark)
    pub const AHB_AMBIENT_2: u32 = 0x0080_CD28;   // f32 ambient metric 2 (< 8.0 -> dark)
    pub const AHB_STATE_R9: u32 = 0x0080_CBE4;    // r9 base in 0x6C738
    pub const AHB_INHIBIT_BITS: u32 = 0x0080_CBE8; // r9+0x04: bit1(0x02)=low speed, bit2(0x04), bit3(0x08), bit4(0x10)=curve
    pub const AHB_DELAY_TICKS: u32 = 0x0080_CBF0;  // r9+0x0C: dark-confirm / target recovery timer (ticks)
    pub const AHB_OUT_R10: u32 = 0x0080_C860;     // 52-byte output struct (r10 in 0x6C738)
    pub const AHB_OUT_REQ: u32 = 0x0080_C870;     // +0x10: High-beam request (0=OFF, 1=ON)
    pub const AHB_OUT_STATUS: u32 = 0x0080_C874;  // +0x14
    pub const AHB_OUT_DIST: u32 = 0x0080_C884;    // +0x24: target distance (f32, m)
    pub const AHB_OUT_VALID: u32 = 0x0080_C888;   // +0x28: target state
    pub const AHB_OUT_QUAL: u32 = 0x0080_C88C;    // +0x2C: qualifier
    pub const AHB_OUT_OK: u32 = 0x0080_C890;      // +0x30: struct valid
    pub const AHB_SPEED_MPS: u32 = 0x0080_C8E0;   // vehicle speed (f32, m/s)
    pub const AHB_YAW_RATE: u32 = 0x0080_C8E8;    // yaw rate (f32, rad/s)
    pub const AHB_FLAGS_BYTE: u32 = 0x0080_C8A8;
    pub const AHB_FRAME_MS: u32 = 0x0080_C8C0;    // ambient light (u32, millilux 0..15,000,000; 0x7FCCC -> 0xB09A8)
    pub const AHB_CAM_HDR_PTR: u32 = 0x0080_C930; // pointer to camera frame geometry struct
    pub const AHB_TARGET_LIST: u32 = 0x0080_50A0; // linked list head of detected light targets (0 = none)
    pub const AHB_DT_SEC: u32 = 0x0080_B96C;      // frame dt (f32, s, e.g. 0.04)
    pub const AHB_EXT_BLOCK: u32 = 0x0080_DBBC;   // external inhibit/block (1 or 2 -> forces HB OFF)
    pub const AHB_PUB_OUT: u32 = 0x0082_C88C;     // 52-byte mailbox read by 0xAF9A4 -> 0x250D0 (sp+0x60..sp+0x93)
    pub const AHB_PUB_OUT_STATE: u32 = 0x0082_C8B4; // +0x28: 2=active target, 1=none -> sp+0x88 (sig 74 -> b6[1:0])
    pub const AHB_PUB_OUT_CLASS: u32 = 0x0082_C8B8; // +0x2C: 0=C3, 1=C1, 2=C2, 3/4=none -> sp+0x8C (sig 73 -> b6[3:2])
    pub const AHB_PUB_OUT_VALID: u32 = 0x0082_C8BC; // +0x30: 1=valid -> sp+0x90
    pub const AHB_SIG71_VAL: u32 = 0x0082_C8FC;   // 0/1/2 enum copied by 0xAFA4C -> sig 71 (b4[7])
    pub const AHB_SIG71_VALID: u32 = 0x0082_C900; // 0/1/3 validity flag (NEVER a pointer!)
    pub const SYS_MODE_U32: u32 = 0x0082_C938;    // read by 0xB0314 -> @(0xB0, sp) in 0x250D0
    pub const SYS_MODE_VALID: u32 = 0x0082_C93C;
    // --- Tier 0 0x298 hook stub (`addr::HOOK_298_STUB`) & real Vector COM RAM interface ---
    pub const COM_CFG_PTR: u32 = 0x0080_7E74;     // pointer to COM config struct (0x000D5058)
    pub const CAN_298_SCRATCH_BUF: u32 = 0x0080_79C4; // 4-byte temp staging word passed to Com_SendSignal (0x2A120)
    pub const CAN_298_PDU_BUF: u32 = 0x0080_7C44; // REAL 8-byte HS 0x298 TX PDU buffer (0x807B9C+0xA8: b0..b7; b2=0x807C46)
    pub const CAM_LUX_U32: u32 = 0x0080_C8C0;     // u32 ambient light in millilux (0..15,000,000); b2 = min(lux>>10, 63)
    pub const AHB_SEL_C2: u32 = 0x0080_CC34;      // static 36 B Class 2 (oncoming) struct (+0x00 node_ptr, +0x04 x_px, +0x08 y_px)
    pub const AHB_SEL_C1: u32 = 0x0080_CC58;      // static 36 B Class 1 (preceding) struct (+0x00 node_ptr, +0x04 x_px, +0x08 y_px)
    pub const AHB_SEL_C3: u32 = 0x0080_CC7C;      // static 36 B Class 3 (other) struct (+0x00 node_ptr, +0x04 x_px, +0x08 y_px)
    pub const CAM_V_HORIZON_F32: u32 = 0x0080_CDC8; // f32 calibrated horizon row in px (written by 0x6BB40)
    pub const CAM_FY_F32: u32 = 0x0080_E398;      // f32 camera vertical focal length fy (0x80E268+0x130, default 1167.0)
    // --- Vector CANdesc UDS & Raw Frame Grabber RAM layout ---
    pub const DESC_TP_CH: u32 = 0x0080_8E44;         // TP channel struct (+0x16 len u16, +0x18 buf ptr)
    pub const DESC_TP_PTR: u32 = 0x0080_8E78;        // pointer to active TP channel struct
    pub const DESC_SESSION_STATE: u32 = 0x0080_8E84; // 0x12=Default, 0x42=Extended, 0x22=Programming
    pub const DESC_MSG_CTX: u32 = 0x0080_8E88;       // DescMsgContext passed in r4 to handlers
    pub const DESC_REQ_DATA_LEN: u32 = 0x0080_8E8C;  // +0x04 u16
    pub const DESC_RES_DATA_LEN: u32 = 0x0080_8E94;  // +0x0C u16
    pub const DESC_MSG_FLAGS: u32 = 0x0080_8E96;     // +0x0E u8 (0x40 = physical request)
    pub const DESC_BUF: u32 = 0x0080_8EE6;           // 160-byte (0xA0) shared RX/TX UDS buffer
    pub const DESC_BUF_SIZE: usize = 160;
    pub const DESC_BUF_END: u32 = 0x0080_8F86;       // first byte AFTER shared UDS buffer
    pub const DESC_REQ_SID: u32 = 0x0080_8F87;       // current request SID
    pub const DESC_NEG_RES_CODE: u32 = 0x0080_8F8C;  // g_descNegResCode (0 = positive)
    pub const IRQ_LOCK_SAVED_IE: u32 = 0x0080_8FF0;  // saved PSW IE bit
    pub const IRQ_LOCK_DEPTH: u32 = 0x0080_8FF4;     // nested IRQ lock counter
    pub const DRI_STRIP_ADDR: u32 = 0x0081_983C;     // 21-line M32R DRI ring strip (0x4000 B)
    pub const DRI_STRIP_SIZE: usize = 0x4000;
    pub const FG_STATE_ADDR: u32 = 0x0082_F800;      // 16-byte Raw Frame Grabber state block
}

/// Synthetic light target injected into the real firmware target list (`0x8050A0`).
#[derive(Debug, Clone, Copy)]
pub struct SyntheticTarget {
    /// `true` = oncoming headlights (`+0x0F` bit `#7` = `0x01`), `false` = preceding taillights (`0x02`).
    pub oncoming: bool,
    /// Distance in meters (encoded as `(dist_m * 64.0) as i16` at `+0x44`).
    pub dist_m: f32,
    /// Target visibility/hold time in seconds (`f32` at `+0x40`, clamped against profile `+0x1C` recovery time).
    pub hold_time_s: f32,
}

#[derive(Debug, Clone)]
pub struct DtcEvent {
    pub dtc_id: u32,
    pub state: u32,
}

#[derive(Debug, Clone)]
pub struct CanSignalEvent {
    pub signal_id: u32,
    pub raw_u32: u32,
    pub top_byte: u8,
}

#[derive(Debug, Clone)]
pub struct CalVerifyReport {
    pub passed: bool,
    pub dtc_events: Vec<DtcEvent>,
    pub cal_valid_flag: u8,
    pub rec27_29_ptr: u32,
    pub record_ptrs: [(u32, u32); 9],
    pub packets: u64,
    pub insns: u64,
}

#[derive(Debug, Clone)]
pub struct AhbCalDump {
    pub rec_index: u8,
    pub cal_src_ptr: u32,
    pub ahb_cal1_u32: Vec<u32>,
    pub ahb_cal2_u32: Vec<u32>,
    /// `0x80BCC0`: AHB activation speed threshold (m/s, stock = 11.11 m/s = 40.0 km/h)
    pub v_on_mps: f32,
    /// `0x80BCC4`: AHB deactivation speed threshold (m/s, stock = 8.61 m/s = 31.0 km/h)
    pub v_off_mps: f32,
    /// Unpacked dark-confirm recovery timers (`+0x1C` in each 64B profile): `[P0 Slow, P1 Normal, P2 Fast]`
    pub profile_confirm_s: [f32; 3],
    /// Distance thresholds unpacked from `Rec +0x2C..+0x38` into `0x80C1A8..0x80C1D8`:
    /// `[no_target (600m), oncoming (450m), preceding (150m), range3 (300m)]`
    pub dist_thresholds_m: [f32; 4],
    /// Ambient/urban light count & level thresholds (`0x80BCC0 + 0x18..+0x30`, 7 u32 values)
    pub urban_light_params: [u32; 7],
    /// Road curvature / yaw thresholds (`0x80BCC0 + 0x34..+0x3C`, 3 f32 values)
    pub curvature_thresh: [f32; 3],
    /// Ambient darkness hysteresis thresholds (`0x80BCC0 + 0x40..+0x4C`, `[6, 8, 8, 14]`)
    pub ambient_dark_hyst: [u32; 4],
    pub packets: u64,
}

#[derive(Debug, Clone)]
pub struct AhbStepSnapshot {
    pub packets: u64,
    pub speed_kmh: f32,
    pub inhibit_bits: u32,
    pub delay_ticks: i32,
    pub hb_req: u32,
    pub status: u32,
    pub qual: u32,
    pub valid: u32,
    pub dist_m: f32,
    pub flags_byte: u8,
}

#[derive(Debug, Clone)]
pub struct Can298Summary {
    pub sig70_ahb_req: Option<u8>,
    pub sig73_qualifier: Option<u8>,
    pub sig74_target_state: Option<u8>,
    pub sig75_dist_raw_2p5m: Option<u8>,
    pub all_signals: Vec<CanSignalEvent>,
}

/// Result of a complete UDS `0x35 -> N x 0x36 -> 0x37` upload session.
#[derive(Debug, Clone)]
pub struct UdsUploadResult {
    pub data: Vec<u8>,
    pub max_block_len: u16,
    pub blocks: usize,
    pub packets: u64,
    pub insns: u64,
}

pub struct IpmaEmu {
    pub cpu: Cpu,
    pub dtc_log: Rc<RefCell<Vec<DtcEvent>>>,
    pub can_tx_log: Rc<RefCell<Vec<CanSignalEvent>>>,
    pub flash_read_count: Rc<RefCell<u64>>,
}

impl IpmaEmu {
    pub fn load(exe_path: &Path, cal_path: &Path) -> Result<Self, String> {
        let mut mem = MemoryBus::new();

        let exe_blocks = load_bin_or_vbf(exe_path, FLASH_BASE)?;
        for blk in &exe_blocks {
            mem.load_flash(blk.addr, &blk.data)?;
        }

        let cal_blocks = load_bin_or_vbf(cal_path, CAL_LOAD_ADDR)?;
        for blk in &cal_blocks {
            mem.load_cal(blk.addr, &blk.data)?;
        }

        Ok(Self::from_mem(mem))
    }

    /// Construct an emulator from raw EXE file path + in-memory calibration payload bytes (at `0x0090_2000`).
    pub fn load_with_cal_bytes(exe_path: &Path, cal_bytes: &[u8]) -> Result<Self, String> {
        let mut mem = MemoryBus::new();
        let exe_blocks = load_bin_or_vbf(exe_path, FLASH_BASE)?;
        for blk in &exe_blocks {
            mem.load_flash(blk.addr, &blk.data)?;
        }
        mem.load_cal(CAL_LOAD_ADDR, cal_bytes)?;
        Ok(Self::from_mem(mem))
    }

    /// Load an EXE (`.bin` or `.VBF`) without a calibration file (e.g. for UDS / HPI emulation).
    pub fn load_exe(exe_path: &Path) -> Result<Self, String> {
        let mut mem = MemoryBus::new();
        let exe_blocks = load_bin_or_vbf(exe_path, FLASH_BASE)?;
        for blk in &exe_blocks {
            mem.load_flash(blk.addr, &blk.data)?;
        }
        Ok(Self::from_mem(mem))
    }

    /// Bare emulator (empty `0xFF` flash, zeroed RAM, all IPMA hooks installed) — for
    /// CPU-level stub tests where only the patch bytes are loaded into flash.
    pub fn bare() -> Self {
        Self::from_mem(MemoryBus::new())
    }

    /// Load a symbol TSV (e.g. `docs/re/m32r_symbols.tsv`) and attach it to the CPU for
    /// symbolic traces/backtraces. Returns the number of symbols. Tracing/profiling is
    /// enabled separately with [`Cpu::enable_call_profile`].
    pub fn attach_symbols(&mut self, path: &Path) -> Result<usize, String> {
        let table = crate::syms::SymbolTable::load_tsv(path)?;
        let n = table.len();
        self.cpu.attach_symbols(std::sync::Arc::new(table));
        Ok(n)
    }

    /// Load a patched EXE: read the raw EXE block, parse the `.patch` file
    /// (`"0xFLASH_ADDR hexbytes"` lines), apply the patches with
    /// [`crate::exe_patch::apply_exe_patches`], re-seal layers 0+1 with
    /// [`crate::exe_patch::reseal_exe_block`], then load flash + calibration and build
    /// the emulator. Returns the emulator plus the layer-0/1 seal report.
    pub fn load_patched_exe(
        exe_path: &Path,
        cal_path: &Path,
        patch_file: &Path,
    ) -> Result<(Self, crate::exe_patch::ExeSealReport), String> {
        let mut block = std::fs::read(exe_path)
            .map_err(|e| format!("read EXE {}: {e}", exe_path.display()))?;
        let text = std::fs::read_to_string(patch_file)
            .map_err(|e| format!("read patch {}: {e}", patch_file.display()))?;
        let patches = crate::exe_patch::parse_patch_file(&text)?;
        let nbytes = crate::exe_patch::apply_exe_patches(&mut block, &patches)?;
        if nbytes == 0 {
            return Err(format!(
                "patch file {} applied 0 bytes",
                patch_file.display()
            ));
        }
        let report = crate::exe_patch::reseal_exe_block(&mut block)?;
        if !report.sentinels_ok() {
            return Err("EXE 0xB0F0FFFF sentinels broken".to_string());
        }

        let mut mem = MemoryBus::new();
        mem.load_flash(FLASH_BASE, &block)?;
        let cal_blocks = load_bin_or_vbf(cal_path, CAL_LOAD_ADDR)?;
        for blk in &cal_blocks {
            mem.load_cal(blk.addr, &blk.data)?;
        }
        Ok((Self::from_mem(mem), report))
    }

    fn from_mem(mem: MemoryBus) -> Self {
        let mut cpu = Cpu::new(mem);
        cpu.state.r[REG_SP] = DEFAULT_STACK_TOP;

        let dtc_log = Rc::new(RefCell::new(Vec::new()));
        let can_tx_log = Rc::new(RefCell::new(Vec::new()));
        let flash_read_count = Rc::new(RefCell::new(0u64));

        // Hook 0x00089124: flash calibration reader (r4=offset_from_0x900000, r5=dst, r6=len, r7=flags)
        {
            let cnt = Rc::clone(&flash_read_count);
            cpu.add_hook(addr::FLASH_CAL_READ, move |st, mem| {
                let offset = st.r[4];
                let dst = st.r[5];
                let len = st.r[6] as usize;
                let src = CAL_BASE.wrapping_add(offset);
                let data = mem
                    .read_bytes(src, len)
                    .map_err(|e| format!("cal read src=0x{src:08X} len={len}: {e}"))?;
                mem.write_bytes(dst, &data)
                    .map_err(|e| format!("cal write dst=0x{dst:08X} len={len}: {e}"))?;
                *cnt.borrow_mut() += 1;
                st.r[0] = 0; // 0 = OK
                Ok(HookAction::ReturnToLr)
            });
        }

        // Hook RTOS mutex lock/unlock as no-ops for single-threaded emulation.
        cpu.add_hook(addr::RTOS_MUTEX_LOCK, |st, _mem| {
            st.r[0] = 0;
            Ok(HookAction::ReturnToLr)
        });
        cpu.add_hook(addr::RTOS_MUTEX_UNLOCK, |st, _mem| {
            st.r[0] = 0;
            Ok(HookAction::ReturnToLr)
        });

        // Hook 0x0002CD04: DTC reporter (r4=dtc_id, r5=state)
        {
            let log = Rc::clone(&dtc_log);
            cpu.add_hook(addr::DTC_REPORT, move |st, _mem| {
                log.borrow_mut().push(DtcEvent {
                    dtc_id: st.r[4],
                    state: st.r[5],
                });
                st.r[0] = 0;
                Ok(HookAction::ReturnToLr)
            });
        }

        // Hook 0x0002A120: COM TX signal write (r4=signal_id, r5=ptr_to_value)
        {
            let log = Rc::clone(&can_tx_log);
            cpu.add_hook(addr::COM_TX_SIGNAL, move |st, mem| {
                let signal_id = st.r[4];
                let val_ptr = st.r[5];
                let raw_u32 = mem
                    .read_u32(val_ptr)
                    .map_err(|e| format!("COM TX read ptr=0x{val_ptr:08X}: {e}"))?;
                log.borrow_mut().push(CanSignalEvent {
                    signal_id,
                    raw_u32,
                    top_byte: (raw_u32 >> 24) as u8,
                });
                st.r[0] = 0;
                Ok(HookAction::ReturnToLr)
            });
        }

        Self {
            cpu,
            dtc_log,
            can_tx_log,
            flash_read_count,
        }
    }

    /// Flip bits in a single calibration byte (for negative JAMCRC testing).
    pub fn tamper_cal_byte(&mut self, cal_addr: u32, xor_mask: u8) -> Result<(u8, u8), String> {
        let old_prot = self.cpu.mem.protect_rom;
        self.cpu.mem.protect_rom = false;
        let old = self
            .cpu
            .mem
            .read_u8(cal_addr)
            .map_err(|e| format!("{e}"))?;
        let new = old ^ xor_mask;
        self.cpu
            .mem
            .write_u8(cal_addr, new)
            .map_err(|e| format!("{e}"))?;
        self.cpu.mem.protect_rom = old_prot;
        Ok((old, new))
    }

    /// Run `0x000AD1B4` (full calibration loader + 2-stage JAMCRC verification).
    /// `config_bytes` (12 bytes at `r4`): selects record indices (`[7]` = LKA rec, `[11]` = AHB rec `0..=2`).
    pub fn run_cal_verify(&mut self, config_bytes: &[u8; 12]) -> Result<CalVerifyReport, CpuError> {
        self.dtc_log.borrow_mut().clear();
        *self.flash_read_count.borrow_mut() = 0;

        self.cpu.state.r[REG_SP] = DEFAULT_STACK_TOP;
        self.cpu
            .mem
            .write_bytes(CONFIG_STRUCT_ADDR, config_bytes)
            .map_err(|err| CpuError::Memory { pc: 0, err })?;

        let start_pkts = self.cpu.state.packets;
        let start_insns = self.cpu.state.insns;

        self.cpu
            .call(addr::CAL_LOAD_AND_VERIFY, &[CONFIG_STRUCT_ADDR], 5_000_000)?;

        let dtc_events = self.dtc_log.borrow().clone();
        let cal_valid_flag = self
            .cpu
            .mem
            .read_u8(ram::CAL_VALID_FLAG)
            .map_err(|err| CpuError::Memory { pc: 0, err })?;
        let rec27_29_ptr = self
            .cpu
            .mem
            .read_u32(ram::CAL_PTR_REC27_29)
            .map_err(|err| CpuError::Memory { pc: 0, err })?;

        let mut record_ptrs = [(0u32, 0u32); 9];
        for (i, slot) in record_ptrs.iter_mut().enumerate() {
            let a = ram::CAL_PTR_BASE + (i as u32) * 4;
            let v = self
                .cpu
                .mem
                .read_u32(a)
                .map_err(|err| CpuError::Memory { pc: 0, err })?;
            *slot = (a, v);
        }

        let passed = dtc_events
            .iter()
            .any(|e| e.dtc_id == 0x0E08 && e.state == 0)
            && !dtc_events.iter().any(|e| e.dtc_id == 0x0E08 && e.state != 0);

        Ok(CalVerifyReport {
            passed,
            dtc_events,
            cal_valid_flag,
            rec27_29_ptr,
            record_ptrs,
            packets: self.cpu.state.packets - start_pkts,
            insns: self.cpu.state.insns - start_insns,
        })
    }

    /// Initialize default flash table pointer (`0x805EC0 = 0xEB27C`) and execute `0xAFEE0` + `0xAFD34`
    /// (the real firmware AHB calibration unpackers) into `0x80C080` and `0x80BCC0`.
    pub fn run_ahb_cal_load(&mut self, ahb_rec_idx: u8) -> Result<AhbCalDump, CpuError> {
        self.cpu
            .mem
            .write_u32(ram::DEFAULT_TABLE_PTR, FLASH_DEFAULT_TABLE_PTR)
            .map_err(|err| CpuError::Memory { pc: 0, err })?;

        let start_pkts = self.cpu.state.packets;

        self.cpu.state.r[REG_SP] = DEFAULT_STACK_TOP;
        self.cpu.call(
            addr::AHB_CAL_LOAD_2,
            &[ram::AHB_CAL2_DST, STATUS_OUT_ADDR],
            500_000,
        )?;

        self.cpu.state.r[REG_SP] = DEFAULT_STACK_TOP;
        self.cpu.call(
            addr::AHB_CAL_LOAD_1,
            &[ram::AHB_CAL1_DST, STATUS_OUT_ADDR],
            500_000,
        )?;

        let cal_src_ptr = self
            .cpu
            .mem
            .read_u32(ram::CAL_PTR_REC27_29)
            .map_err(|err| CpuError::Memory { pc: 0, err })?;

        let mut ahb_cal1_u32 = Vec::with_capacity(20);
        for i in 0..20u32 {
            ahb_cal1_u32.push(
                self.cpu
                    .mem
                    .read_u32(ram::AHB_CAL1_DST + i * 4)
                    .map_err(|err| CpuError::Memory { pc: 0, err })?,
            );
        }

        let mut ahb_cal2_u32 = Vec::with_capacity(88);
        for i in 0..88u32 {
            ahb_cal2_u32.push(
                self.cpu
                    .mem
                    .read_u32(ram::AHB_CAL2_DST + i * 4)
                    .map_err(|err| CpuError::Memory { pc: 0, err })?,
            );
        }

        let v_on_mps = f32::from_bits(ahb_cal1_u32[0]);
        let v_off_mps = f32::from_bits(ahb_cal1_u32[1]);
        let p0 = self
            .cpu
            .mem
            .read_f32(ram::AHB_CAL2_PROFILE0 + 0x1C)
            .map_err(|err| CpuError::Memory { pc: 0, err })?;
        let p1 = self
            .cpu
            .mem
            .read_f32(ram::AHB_CAL2_PROFILE1 + 0x1C)
            .map_err(|err| CpuError::Memory { pc: 0, err })?;
        let p2 = self
            .cpu
            .mem
            .read_f32(ram::AHB_CAL2_PROFILE2 + 0x1C)
            .map_err(|err| CpuError::Memory { pc: 0, err })?;

        let d_no_target = self
            .cpu
            .mem
            .read_f32(0x0080_C1A8)
            .map_err(|err| CpuError::Memory { pc: 0, err })?;
        let d_oncoming = self
            .cpu
            .mem
            .read_f32(0x0080_C1B8)
            .map_err(|err| CpuError::Memory { pc: 0, err })?;
        let d_preceding = self
            .cpu
            .mem
            .read_f32(0x0080_C1C8)
            .map_err(|err| CpuError::Memory { pc: 0, err })?;
        let d_range3 = self
            .cpu
            .mem
            .read_f32(0x0080_C1D8)
            .map_err(|err| CpuError::Memory { pc: 0, err })?;

        let urban_light_params = [
            ahb_cal1_u32[6],
            ahb_cal1_u32[7],
            ahb_cal1_u32[8],
            ahb_cal1_u32[9],
            ahb_cal1_u32[10],
            ahb_cal1_u32[11],
            ahb_cal1_u32[12],
        ];
        let curvature_thresh = [
            f32::from_bits(ahb_cal1_u32[13]),
            f32::from_bits(ahb_cal1_u32[14]),
            f32::from_bits(ahb_cal1_u32[15]),
        ];
        let ambient_dark_hyst = [
            ahb_cal1_u32[16],
            ahb_cal1_u32[17],
            ahb_cal1_u32[18],
            ahb_cal1_u32[19],
        ];

        Ok(AhbCalDump {
            rec_index: ahb_rec_idx,
            cal_src_ptr,
            ahb_cal1_u32,
            ahb_cal2_u32,
            v_on_mps,
            v_off_mps,
            profile_confirm_s: [p0, p1, p2],
            dist_thresholds_m: [d_no_target, d_oncoming, d_preceding, d_range3],
            urban_light_params,
            curvature_thresh,
            ambient_dark_hyst,
            packets: self.cpu.state.packets - start_pkts,
        })
    }

    /// Initialize AHB runtime globals with sensitivity profile `0` (Slow), `1` (Normal — ECU default!), or `2` (Fast).
    pub fn init_ahb_runtime_profile(
        &mut self,
        profile: u8,
        night_dark: bool,
        dt_sec: f32,
    ) -> Result<(), CpuError> {
        let prof_addr = match profile {
            0 => ram::AHB_CAL2_PROFILE0,
            2 => ram::AHB_CAL2_PROFILE2,
            _ => ram::AHB_CAL2_PROFILE1, // ECU default per 0x63534
        };
        let m = &mut self.cpu.mem;
        let map_e = |err| CpuError::Memory { pc: 0, err };
        m.write_u32(ram::AHB_PROFILE_PTR, prof_addr).map_err(map_e)?;
        m.write_u32(ram::AHB_CAM_HDR_PTR, CAM_HDR_BUF_ADDR).map_err(map_e)?;
        m.write_u32(ram::AHB_TARGET_LIST, 0).map_err(map_e)?;
        m.write_u32(ram::AHB_ENABLED_U32, 1).map_err(map_e)?;
        m.write_u8(ram::AHB_ACTIVE_U8, 1).map_err(map_e)?;
        m.write_u8(ram::AHB_AMBIENT_DIRECT_U8, 1).map_err(map_e)?;
        m.write_f32(ram::AHB_DT_SEC, dt_sec).map_err(map_e)?;
        m.write_u32(ram::AHB_FRAME_MS, (dt_sec * 1000.0) as u32)
            .map_err(map_e)?;
        m.write_f32(ram::AHB_YAW_RATE, 0.0).map_err(map_e)?;
        m.write_u32(ram::AHB_EXT_BLOCK, 0).map_err(map_e)?;
        m.write_u32(ram::SYS_MODE_U32, 1).map_err(map_e)?;
        m.write_u32(ram::SYS_MODE_VALID, 1).map_err(map_e)?;
        self.set_night_dark(night_dark)?;
        Ok(())
    }

    /// Convenience wrapper using ECU default sensitivity profile 1 ("Normal", 4.0 s dark-confirm).
    pub fn init_ahb_runtime(&mut self, night_dark: bool, dt_sec: f32) -> Result<(), CpuError> {
        self.init_ahb_runtime_profile(1, night_dark, dt_sec)
    }

    /// Switch ambient light between dark/night (`true`) and daylight (`false`).
    pub fn set_night_dark(&mut self, night_dark: bool) -> Result<(), CpuError> {
        let m = &mut self.cpu.mem;
        let map_e = |err| CpuError::Memory { pc: 0, err };
        m.write_u32(ram::AHB_NIGHT_EN_U32, if night_dark { 1 } else { 0 })
            .map_err(map_e)?;
        m.write_f32(ram::AHB_AMBIENT_1, if night_dark { 0.0 } else { 50.0 })
            .map_err(map_e)?;
        m.write_f32(ram::AHB_AMBIENT_2, if night_dark { 0.0 } else { 50.0 })
            .map_err(map_e)?;
        Ok(())
    }

    /// Populate the real firmware target linked list at `0x8050A0` (`0x6E0B4` evaluator).
    /// Passing an empty slice clears `0x8050A0` to NULL (no targets).
    pub fn set_targets(&mut self, targets: &[SyntheticTarget]) -> Result<(), CpuError> {
        let map_e = |err| CpuError::Memory { pc: 0, err };
        if targets.is_empty() {
            self.cpu.mem.write_u32(ram::AHB_TARGET_LIST, 0).map_err(map_e)?;
            return Ok(());
        }

        let max_nodes = 16usize;
        let count = targets.len().min(max_nodes);
        for (i, tgt) in targets.iter().take(count).enumerate() {
            let base = TARGET_POOL_ADDR + (i as u32) * TARGET_NODE_STRIDE;
            let next = if i + 1 < count {
                TARGET_POOL_ADDR + ((i + 1) as u32) * TARGET_NODE_STRIDE
            } else {
                0
            };
            // Zero node
            self.cpu
                .mem
                .write_bytes(base, &[0u8; TARGET_NODE_STRIDE as usize])
                .map_err(map_e)?;
            // +0x00: next pointer
            self.cpu.mem.write_u32(base + 0x00, next).map_err(map_e)?;
            // +0x08: tracked ID (non-zero)
            self.cpu
                .mem
                .write_u32(base + 0x08, (i + 1) as u32)
                .map_err(map_e)?;
            // +0x0F (@(0x3, node+0xC)): 0x01 = oncoming (btst #7), 0x02 = preceding (btst #6)
            let type_flag: u8 = if tgt.oncoming { 0x01 } else { 0x02 };
            self.cpu.mem.write_u8(base + 0x0F, type_flag).map_err(map_e)?;
            // +0x40: hold/visibility time (f32, s)
            self.cpu
                .mem
                .write_f32(base + 0x40, tgt.hold_time_s)
                .map_err(map_e)?;
            // +0x44: distance fixed-point (i16, dist_m * 64)
            let dist_fp = ((tgt.dist_m * 64.0).clamp(0.0, 32700.0)) as i16;
            self.cpu
                .mem
                .write_u16(base + 0x44, dist_fp as u16)
                .map_err(map_e)?;
            // +0x7A: active flag (0 = active)
            self.cpu.mem.write_u8(base + 0x7A, 0).map_err(map_e)?;
        }
        self.cpu
            .mem
            .write_u32(ram::AHB_TARGET_LIST, TARGET_POOL_ADDR)
            .map_err(map_e)?;
        Ok(())
    }

    /// Execute one tick of the real M32R AHB state machine (`0x0006C738`).
    pub fn run_ahb_sm_tick(
        &mut self,
        speed_kmh: f32,
        max_packets: u64,
    ) -> Result<AhbStepSnapshot, CpuError> {
        let map_e = |err| CpuError::Memory { pc: 0, err };
        self.cpu
            .mem
            .write_f32(ram::AHB_SPEED_MPS, speed_kmh / 3.6)
            .map_err(map_e)?;
        self.cpu.state.r[REG_SP] = DEFAULT_STACK_TOP;
        let start = self.cpu.state.packets;
        self.cpu.call(addr::AHB_STATE_MACHINE, &[], max_packets)?;
        let packets = self.cpu.state.packets - start;

        let inhibit_bits = self.cpu.mem.read_u32(ram::AHB_INHIBIT_BITS).map_err(map_e)?;
        let delay_ticks = self.cpu.mem.read_u32(ram::AHB_DELAY_TICKS).map_err(map_e)? as i32;
        let hb_req = self.cpu.mem.read_u32(ram::AHB_OUT_REQ).map_err(map_e)?;
        let status = self.cpu.mem.read_u32(ram::AHB_OUT_STATUS).map_err(map_e)?;
        let dist_m = self.cpu.mem.read_f32(ram::AHB_OUT_DIST).map_err(map_e)?;
        let valid = self.cpu.mem.read_u32(ram::AHB_OUT_VALID).map_err(map_e)?;
        let qual = self.cpu.mem.read_u32(ram::AHB_OUT_QUAL).map_err(map_e)?;
        let flags_byte = self.cpu.mem.read_u8(ram::AHB_FLAGS_BYTE).map_err(map_e)?;

        Ok(AhbStepSnapshot {
            packets,
            speed_kmh,
            inhibit_bits,
            delay_ticks,
            hb_req,
            status,
            qual,
            valid,
            dist_m,
            flags_byte,
        })
    }

    /// Copy the 52-byte AHB output struct (`0x80C860..0x80C894`) to the CAN TX mailbox (`0x82C88C`)
    /// with valid flag `+0x30 = 1`, then run the real `0x000250D0` (`HS 0x298` CAN TX builder).
    pub fn run_can_tx_298(&mut self, max_packets: u64) -> Result<Can298Summary, CpuError> {
        let map_e = |err| CpuError::Memory { pc: 0, err };
        let mut ahb_struct = self.cpu.mem.read_bytes(ram::AHB_OUT_R10, 52).map_err(map_e)?;
        ahb_struct[0x30..0x34].copy_from_slice(&1u32.to_be_bytes());
        self.cpu
            .mem
            .write_bytes(ram::AHB_PUB_OUT, &ahb_struct)
            .map_err(map_e)?;

        self.can_tx_log.borrow_mut().clear();
        self.cpu.state.r[REG_SP] = DEFAULT_STACK_TOP;
        self.cpu.call(addr::CAN_TX_298, &[], max_packets)?;

        let all_signals = self.can_tx_log.borrow().clone();
        let find_sig = |id: u32| {
            all_signals
                .iter()
                .rev()
                .find(|s| s.signal_id == id)
                .map(|s| s.top_byte)
        };

        Ok(Can298Summary {
            sig70_ahb_req: find_sig(70),
            sig73_qualifier: find_sig(73),
            sig74_target_state: find_sig(74),
            sig75_dist_raw_2p5m: find_sig(75),
            all_signals,
        })
    }

    /// Execute a single UDS request through the REAL Vector CANdesc dispatcher (`0x00037090`)
    /// in the loaded M32R EXE image.
    ///
    /// - `session_state`: byte written to `0x808E84` (e.g. `0x12` = Default, `0x42` = Extended).
    /// - `req`: raw UDS PDU starting with SID (max 160 bytes).
    /// - Returns the UDS response PDU (`[SID+0x40, ...]` on positive response, or `[0x7F, SID, NRC]`).
    /// - Verifies `DescProcessingDone` (`0x372F8`) was called, stack & IRQ lock (`0x808FF4`) are
    ///   balanced, PSW IE bit (`0x40`) is preserved, `resDataLen <= 159`, and adjacent CANdesc
    ///   globals (`0x808F86`, `0x808F88..0x808F89`, `0x808F8D..0x808F97`) were not corrupted.
    pub fn uds_request(
        &mut self,
        session_state: u8,
        req: &[u8],
        max_steps: u64,
    ) -> Result<Vec<u8>, String> {
        if req.is_empty() {
            return Err("UDS request cannot be empty".to_string());
        }
        if req.len() > ram::DESC_BUF_SIZE {
            return Err(format!(
                "UDS request length {} exceeds shared buffer ({} B)",
                req.len(),
                ram::DESC_BUF_SIZE
            ));
        }

        // Snapshot CANdesc globals adjacent to 0x808EE6..0x808F85 (excluding 0x808F87/8A/8B/8C written by Desc).
        let guard_addrs: &[u32] = &[
            0x0080_8F86,
            0x0080_8F88,
            0x0080_8F89,
            0x0080_8F8D,
            0x0080_8F8E,
            0x0080_8F8F,
            0x0080_8F90,
            0x0080_8F91,
            0x0080_8F92,
            0x0080_8F93,
            0x0080_8F94,
            0x0080_8F95,
            0x0080_8F96,
            0x0080_8F97,
        ];
        let mut guard_before = Vec::with_capacity(guard_addrs.len());
        for &a in guard_addrs {
            guard_before.push(
                self.cpu
                    .mem
                    .read_u8(a)
                    .map_err(|e| format!("guard read 0x{a:08X}: {e}"))?,
            );
        }

        // Populate CANdesc TP channel & message context
        let map_m = |e: crate::mem::MemError| format!("uds setup mem error: {e}");
        self.cpu.mem.write_u32(ram::DESC_TP_PTR, ram::DESC_TP_CH).map_err(map_m)?;
        self.cpu
            .mem
            .write_u16(ram::DESC_TP_CH + 0x16, req.len() as u16)
            .map_err(map_m)?;
        self.cpu
            .mem
            .write_u32(ram::DESC_TP_CH + 0x18, ram::DESC_BUF)
            .map_err(map_m)?;
        self.cpu
            .mem
            .write_u8(ram::DESC_SESSION_STATE, session_state)
            .map_err(map_m)?;
        self.cpu
            .mem
            .write_u16(ram::DESC_REQ_DATA_LEN, req.len() as u16)
            .map_err(map_m)?;
        self.cpu
            .mem
            .write_u8(ram::DESC_MSG_FLAGS, 0x40) // physical addressing
            .map_err(map_m)?;
        self.cpu
            .mem
            .write_u8(ram::DESC_REQ_SID, req[0])
            .map_err(map_m)?;
        self.cpu
            .mem
            .write_u8(ram::DESC_NEG_RES_CODE, 0)
            .map_err(map_m)?;
        self.cpu
            .mem
            .write_bytes(ram::DESC_BUF, req)
            .map_err(map_m)?;

        // Ensure IE bit (0x40) in PSW is set so we verify real IRQ lock/unlock restores it.
        let initial_psw = self.cpu.state.psw() | 0x40;
        self.cpu.state.set_psw(initial_psw);
        self.cpu.state.r[REG_SP] = DEFAULT_STACK_TOP;

        // Hook DescProcessingDone (0x372F8) to capture completion without needing CAN TP hardware.
        let done_flag = Rc::new(RefCell::new(false));
        {
            let flag = Rc::clone(&done_flag);
            self.cpu.add_hook(addr::DESC_PROCESSING_DONE, move |_st, _mem| {
                *flag.borrow_mut() = true;
                Ok(HookAction::ReturnToLr)
            });
        }

        let call_res = self.cpu.call(addr::DESC_DISPATCH, &[], max_steps);
        self.cpu.remove_hook(addr::DESC_PROCESSING_DONE);

        if let Err(e) = call_res {
            return Err(format!(
                "CPU error in UDS 0x{:02X}: {e} (recent PCs: {:08X?})",
                req[0],
                self.cpu.recent_pc_history()
            ));
        }

        if !*done_flag.borrow() {
            return Err(format!(
                "DescProcessingDone (0x{:08X}) was never called for SID 0x{:02X}",
                addr::DESC_PROCESSING_DONE,
                req[0]
            ));
        }

        // Verify stack, IRQ lock depth, PSW IE bit, and adjacent Desc globals
        if self.cpu.state.r[REG_SP] != DEFAULT_STACK_TOP {
            return Err(format!(
                "unbalanced stack after SID 0x{:02X}: sp=0x{:08X} != 0x{:08X}",
                req[0], self.cpu.state.r[REG_SP], DEFAULT_STACK_TOP
            ));
        }
        let lock_depth = self
            .cpu
            .mem
            .read_u32(ram::IRQ_LOCK_DEPTH)
            .map_err(|e| format!("read IRQ_LOCK_DEPTH: {e}"))?;
        if lock_depth != 0 {
            return Err(format!(
                "unbalanced IRQ lock depth after SID 0x{:02X}: {lock_depth}",
                req[0]
            ));
        }
        if (self.cpu.state.psw() & 0x40) != (initial_psw & 0x40) {
            return Err(format!(
                "PSW IE bit not restored after SID 0x{:02X}: psw=0x{:08X}",
                req[0],
                self.cpu.state.psw()
            ));
        }
        for (&a, &expected) in guard_addrs.iter().zip(guard_before.iter()) {
            let got = self
                .cpu
                .mem
                .read_u8(a)
                .map_err(|e| format!("guard verify 0x{a:08X}: {e}"))?;
            if got != expected {
                return Err(format!(
                    "CANdesc global corruption at 0x{a:08X} after SID 0x{:02X}: 0x{expected:02X} -> 0x{got:02X}",
                    req[0]
                ));
            }
        }

        let nrc = self
            .cpu
            .mem
            .read_u8(ram::DESC_NEG_RES_CODE)
            .map_err(|e| format!("read NRC: {e}"))?;
        if nrc != 0 {
            return Ok(vec![0x7F, req[0], nrc]);
        }

        let res_len = self
            .cpu
            .mem
            .read_u16(ram::DESC_RES_DATA_LEN)
            .map_err(|e| format!("read resDataLen: {e}"))? as usize;
        if res_len > ram::DESC_BUF_SIZE - 1 {
            return Err(format!(
                "resDataLen={res_len} exceeds 159-byte buffer limit after SID 0x{:02X}",
                req[0]
            ));
        }
        let payload = self
            .cpu
            .mem
            .read_bytes(ram::DESC_BUF + 1, res_len)
            .map_err(|e| format!("read resData: {e}"))?;
        let mut resp = Vec::with_capacity(1 + res_len);
        resp.push(req[0].wrapping_add(0x40));
        resp.extend_from_slice(&payload);
        Ok(resp)
    }

    /// Perform a full UDS `0x35 RequestUpload -> N x 0x36 TransferData -> 0x37 RequestTransferExit`
    /// sequence through the real M32R CPU & CANdesc dispatcher.
    ///
    /// Note: For `dfi == 0x02` (DSP HPI), each 4-byte word in `result.data` is in M32R big-endian
    /// word order (`bswap32` of the DSP LE byte stream). Call [`bswap32_words`] to recover DSP LE bytes.
    pub fn uds_upload(
        &mut self,
        session_state: u8,
        dfi: u8,
        addr: u32,
        size: u32,
    ) -> Result<UdsUploadResult, String> {
        let start_pkts = self.cpu.state.packets;
        let start_insns = self.cpu.state.insns;

        // 0x35 RequestUpload: [0x35, dfi, 0x44, addr(BE32), size(BE32)]
        let mut req35 = Vec::with_capacity(11);
        req35.push(0x35);
        req35.push(dfi);
        req35.push(0x44);
        req35.extend_from_slice(&addr.to_be_bytes());
        req35.extend_from_slice(&size.to_be_bytes());

        let resp35 = self.uds_request(session_state, &req35, 100_000)?;
        if resp35.len() != 4 || resp35[0] != 0x75 || resp35[1] != 0x20 {
            return Err(format!("unexpected 0x35 response: {:02X?}", resp35));
        }
        let max_block_len = u16::from_be_bytes([resp35[2], resp35[3]]);
        if max_block_len < 6 {
            return Err(format!("invalid maxBlockLen={max_block_len}"));
        }

        let mut data = Vec::with_capacity(size as usize);
        let mut seq: u8 = 1;
        let mut blocks = 0usize;

        while data.len() < size as usize {
            let resp36 = self.uds_request(session_state, &[0x36, seq], 200_000)?;
            if resp36.len() < 2 || resp36[0] != 0x76 || resp36[1] != seq {
                return Err(format!(
                    "unexpected 0x36(seq={seq}) response at offset {}: {:02X?}",
                    data.len(),
                    &resp36[..resp36.len().min(16)]
                ));
            }
            data.extend_from_slice(&resp36[2..]);
            seq = seq.wrapping_add(1);
            blocks += 1;
        }

        let resp37 = self.uds_request(session_state, &[0x37], 100_000)?;
        if resp37 != [0x77] {
            return Err(format!("unexpected 0x37 response: {:02X?}", resp37));
        }

        Ok(UdsUploadResult {
            data,
            max_block_len,
            blocks,
            packets: self.cpu.state.packets - start_pkts,
            insns: self.cpu.state.insns - start_insns,
        })
    }
}

/// Byte-swap every 4-byte word in-place (converts M32R HPI big-endian words back to DSP little-endian bytes).
pub fn bswap32_words(buf: &mut [u8]) {
    for chunk in buf.chunks_exact_mut(4) {
        chunk.reverse();
    }
}
