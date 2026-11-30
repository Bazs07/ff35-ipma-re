//! End-to-end M32R CPU + FPU + MT9V024 I2C emulation tests for the Focus Mk3.5 IPMA
//! (`F1FT-14F397-AG`) Night Vision Boost (`MT9V024 R0x35` Analog Gain in State 2 +
//! anti-oscillation hysteresis @ `0x0007F030` + `ambient_lux` compensation @ `0x0007FDA4`)
//! and full all-in-one regression on `F1FT-14F397-AG_TIER0_FG_NV1p5x.VBF`.

use std::cell::RefCell;
use std::collections::BTreeMap;
use std::path::Path;
use std::rc::Rc;

use m32r_emu::cpu::{HookAction, REG_SP};
use m32r_emu::exe_patch::verify_exe;
use m32r_emu::ipma::{bswap32_words, ram, IpmaEmu, DEFAULT_STACK_TOP};
use m32r_emu::mem::HpiDevice;

const STOCK_EXE_BIN: &str =
    concat!(env!("CARGO_MANIFEST_DIR"), "/../../firmware/stock/extracted/F1FT-14F397-AG.block00.0x00010000.bin");
const CAL_BIN_PATH: &str =
    concat!(env!("CARGO_MANIFEST_DIR"), "/../../firmware/stock/extracted/F1FT-14F398-AG.block00.0x00902000.bin");

const NV_1P5X_VBF: &str =
    concat!(env!("CARGO_MANIFEST_DIR"), "/../../firmware/patched/m32r_exe/F1FT-14F397-AG_NIGHTVISION_1p5x.VBF");
const NV_2P0X_VBF: &str =
    concat!(env!("CARGO_MANIFEST_DIR"), "/../../firmware/patched/m32r_exe/F1FT-14F397-AG_NIGHTVISION_2p0x.VBF");
const ALL_IN_ONE_VBF: &str =
    concat!(env!("CARGO_MANIFEST_DIR"), "/../../firmware/patched/m32r_exe/F1FT-14F397-AG_TIER0_FG_NV1p5x.VBF");
const ALL_IN_ONE_PATCH: &str =
    concat!(env!("CARGO_MANIFEST_DIR"), "/../../firmware/patched/m32r_exe/patches/exe_tier0_fg_nv1p5x.patch");

// Real firmware entry points & RAM addresses verified in ipma_fl_m32r.lst
const FN_IC_STATE_MACHINE: u32 = 0x0007_ECC8;
const FN_AMBIENT_LUX_INIT: u32 = 0x0007_FCC0;
const FN_AMBIENT_LUX: u32 = 0x0007_FCCC;
const FN_MT9V024_VERIFY_REG: u32 = 0x0008_0538;
const FN_I2C_WRITE_RAW: u32 = 0x0004_DC4C;
const FN_I2C_READ_RAW: u32 = 0x0004_DFB8;
const FN_TIMER_READ: u32 = 0x0005_21E0;

const RAM_IC_MODE: u32 = 0x0081_EB34;         // u32 (0 = normal active IC loop)
const RAM_IC_STATE: u32 = 0x0081_EB3C;        // u32 (0=day, 1=twilight, 2=night)
const RAM_IC_DARK_FLAG: u32 = 0x0081_EB38;    // u32 (1 when in State 2 path)
const RAM_SHADOW_REG_0A: u32 = 0x0081_9550;    // u16 BE (bit 7 of byte 0 = 1 skips R0xD4 path)
const RAM_SHADOW_REG_0B: u32 = 0x0081_9552;    // u16 BE shutter (0x024E = 590 in State 2)
const RAM_SHADOW_REG_0F: u32 = 0x0081_955A;    // u16 BE (bit 7 of byte 1 = 0x01)
const RAM_SHADOW_REG_35: u32 = 0x0081_95A6;    // u16 BE MT9V024 R0x35 Analog Gain
const RAM_SHADOW_REG_D5: u32 = 0x0081_96E6;    // u16 BE
const RAM_SHADOW_TARGET: u32 = 0x0081_9686;   // u16 BE target brightness (0x001F = 31)
const RAM_REG_MISMATCH_CNT: u32 = 0x0081_EAEC;// u32 incremented by 0x80538 on shadow!=HW
const RAM_LUX_RING_BUF: u32 = 0x0081_EC30;    // 8 x u32 moving average ring
const RAM_LUX_RING_IDX: u32 = 0x0081_EC50;    // u8
const RAM_LUX_RING_SHIFT: u32 = 0x0081_EC51;  // u8 (3 -> /8)
const RAM_TIMER_DIV: u32 = 0x0080_4DB8;       // u32 divisor in 0x80274 log timestamp

const MT9V024_SLAVE_ADDR: u32 = 0x98;
const MT9V024_REG_GAIN: u8 = 0x35;
const STOCK_GAIN: u16 = 0x0012;
const BOOST_1P5X: u16 = 0x0018;
const BOOST_2P0X: u16 = 0x0020;

const SESSION_EXTENDED: u8 = 0x42;

/// Simulated Aptina MT9V024 CMOS imager attached to M32R GPIO I2C (`0x4DFB8` / `0x4DC4C`).
#[derive(Debug, Default)]
struct MockMt9v024 {
    regs: BTreeMap<u8, u16>,
    writes: Vec<(u8, u16)>,
    reads: Vec<u8>,
    fail_next_write: bool,
}

impl MockMt9v024 {
    fn new_stock() -> Self {
        let mut regs = BTreeMap::new();
        regs.insert(0x0A, 0x0162);
        regs.insert(0x0B, 0x024E); // 590 rows
        regs.insert(0x0F, 0x0001);
        regs.insert(0x35, STOCK_GAIN); // 0x0012 = 1.125x
        regs.insert(0xD5, 0x0000);
        Self {
            regs,
            writes: Vec::new(),
            reads: Vec::new(),
            fail_next_write: false,
        }
    }

    fn r0x35_writes(&self) -> Vec<u16> {
        self.writes
            .iter()
            .filter(|&&(reg, _)| reg == MT9V024_REG_GAIN)
            .map(|&(_, val)| val)
            .collect()
    }
}

/// Attach MT9V024 I2C hooks (`0x4DFB8` read, `0x4DC4C` write, `0x521E0` timer) and initialize
/// IC shadow/runtime RAM to realistic post-boot steady state.
fn attach_imager_harness(emu: &mut IpmaEmu) -> Rc<RefCell<MockMt9v024>> {
    let sensor = Rc::new(RefCell::new(MockMt9v024::new_stock()));

    // Hook 0x0004DFB8: i2c_read(r4=slave_addr, r5=buf[reg, hi, lo], r6=len=3) -> 0 OK
    {
        let s = Rc::clone(&sensor);
        emu.cpu.add_hook(FN_I2C_READ_RAW, move |st, mem| {
            assert_eq!(st.r[4], MT9V024_SLAVE_ADDR, "unexpected I2C slave on read");
            assert_eq!(st.r[6], 3, "expected 3-byte MT9V024 reg read");
            let buf = st.r[5];
            let reg = mem.read_u8(buf).map_err(|e| format!("{e}"))?;
            let mut dev = s.borrow_mut();
            dev.reads.push(reg);
            let val = *dev.regs.get(&reg).unwrap_or(&0);
            mem.write_u8(buf + 1, (val >> 8) as u8).map_err(|e| format!("{e}"))?;
            mem.write_u8(buf + 2, (val & 0xFF) as u8).map_err(|e| format!("{e}"))?;
            st.r[0] = 0;
            Ok(HookAction::ReturnToLr)
        });
    }

    // Hook 0x0004DC4C: i2c_write(r4=slave_addr, r5=buf[reg, hi, lo], r6=len=3) -> 0 OK / 1 NACK
    {
        let s = Rc::clone(&sensor);
        emu.cpu.add_hook(FN_I2C_WRITE_RAW, move |st, mem| {
            assert_eq!(st.r[4], MT9V024_SLAVE_ADDR, "unexpected I2C slave on write");
            assert_eq!(st.r[6], 3, "expected 3-byte MT9V024 reg write");
            let buf = st.r[5];
            let reg = mem.read_u8(buf).map_err(|e| format!("{e}"))?;
            let hi = mem.read_u8(buf + 1).map_err(|e| format!("{e}"))? as u16;
            let lo = mem.read_u8(buf + 2).map_err(|e| format!("{e}"))? as u16;
            let val = (hi << 8) | lo;
            let mut dev = s.borrow_mut();
            if dev.fail_next_write {
                dev.fail_next_write = false;
                st.r[0] = 1; // transient I2C NACK
                return Ok(HookAction::ReturnToLr);
            }
            dev.regs.insert(reg, val);
            dev.writes.push((reg, val));
            st.r[0] = 0;
            Ok(HookAction::ReturnToLr)
        });
    }

    // Hook 0x000521E0: monotonic timestamp timer used by 0x00080274 register-write log
    emu.cpu.add_hook(FN_TIMER_READ, |st, _mem| {
        st.r[0] = 1000;
        Ok(HookAction::ReturnToLr)
    });

    // Initialize IC shadow registers & runtime RAM matching post-boot state
    emu.cpu.mem.write_u32(RAM_IC_MODE, 0).unwrap();
    emu.cpu.mem.write_u32(RAM_IC_STATE, 1).unwrap(); // start in State 1 (twilight)
    emu.cpu.mem.write_u16(RAM_SHADOW_REG_0A, 0x0162).unwrap();
    emu.cpu.mem.write_u16(RAM_SHADOW_REG_0B, 0x024E).unwrap();
    emu.cpu.mem.write_u16(RAM_SHADOW_REG_0F, 0x0001).unwrap();
    emu.cpu.mem.write_u16(RAM_SHADOW_REG_35, STOCK_GAIN).unwrap();
    emu.cpu.mem.write_u16(RAM_SHADOW_REG_D5, 0x0000).unwrap();
    emu.cpu.mem.write_u16(RAM_SHADOW_TARGET, 31).unwrap();
    emu.cpu.mem.write_u32(RAM_TIMER_DIV, 1).unwrap();
    emu.cpu.mem.write_u32(RAM_REG_MISMATCH_CNT, 0).unwrap();

    // Initialize ambient_lux LUT pointer [0x8050F0] = 0x000E1B70 via real firmware 0x0007FCC0!
    emu.cpu.call(FN_AMBIENT_LUX_INIT, &[], 10_000).unwrap();
    emu.cpu.mem.write_u8(RAM_LUX_RING_IDX, 0).unwrap();
    emu.cpu.mem.write_u8(RAM_LUX_RING_SHIFT, 3).unwrap(); // /8 moving average

    sensor
}

/// Execute one tick of the REAL M32R IC state machine (`0x0007ECC8(r4=avg_luma, r5=shutter, r6=0)`).
fn run_ic_tick(emu: &mut IpmaEmu, avg_luma: u32, shutter: u32) -> (u32, u32, u16) {
    let sp_before = emu.cpu.state.r[REG_SP];
    let ret = emu
        .cpu
        .call(FN_IC_STATE_MACHINE, &[avg_luma, shutter, 0], 500_000)
        .expect("0x0007ECC8 execution failed");
    assert_eq!(
        emu.cpu.state.r[REG_SP], sp_before,
        "SP must be perfectly balanced after 0x0007ECC8"
    );
    let state = emu.cpu.mem.read_u32(RAM_IC_STATE).unwrap();
    let shadow_r0x35 = emu.cpu.mem.read_u16(RAM_SHADOW_REG_35).unwrap();
    (ret, state, shadow_r0x35)
}

/// Run the REAL `0x0007FCCC(r4=avg_luma, r5=shutter)` 8 times to flush the 8-slot moving average
/// and return the steady-state `ambient_lux` in millilux.
fn eval_ambient_lux_steady(emu: &mut IpmaEmu, avg_luma: u32, shutter: u32) -> u32 {
    for i in 0..8u32 {
        emu.cpu.mem.write_u32(RAM_LUX_RING_BUF + i * 4, 0).unwrap();
    }
    emu.cpu.mem.write_u8(RAM_LUX_RING_IDX, 0).unwrap();
    emu.cpu.mem.write_u8(RAM_LUX_RING_SHIFT, 3).unwrap();
    let mut out = 0u32;
    for _ in 0..8 {
        out = emu
            .cpu
            .call(FN_AMBIENT_LUX, &[avg_luma, shutter], 200_000)
            .expect("0x0007FCCC execution failed");
    }
    out
}

/// Run the REAL OEM periodic MT9V024 register self-check (`0x00080538(0x35, shadow[R0x35])`).
fn run_oem_r0x35_self_check(emu: &mut IpmaEmu) -> u32 {
    let shadow = emu.cpu.mem.read_u16(RAM_SHADOW_REG_35).unwrap() as u32;
    emu.cpu
        .call(FN_MT9V024_VERIFY_REG, &[MT9V024_REG_GAIN as u32, shadow], 200_000)
        .expect("0x00080538 execution failed");
    emu.cpu.mem.read_u32(RAM_REG_MISMATCH_CNT).unwrap()
}

#[test]
fn test_stock_ic_never_boosts_r0x35_and_exits_state2_at_luma_31() {
    if !Path::new(STOCK_EXE_BIN).exists() {
        return;
    }
    let mut emu = IpmaEmu::load_exe(Path::new(STOCK_EXE_BIN)).unwrap();
    let sensor = attach_imager_harness(&mut emu);

    // State 1 -> State 2 entry (shutter=590, luma=20 < 25)
    let (ret, st, sh) = run_ic_tick(&mut emu, 20, 590);
    assert_eq!(ret, 0);
    assert_eq!(st, 2, "stock enters State 2");
    assert_eq!(sh, STOCK_GAIN, "stock never raises R0x35 shadow");
    assert!(sensor.borrow().r0x35_writes().is_empty(), "stock never writes R0x35");

    // In stock, luma=31 immediately exits State 2 -> State 1
    let (_, st2, _) = run_ic_tick(&mut emu, 30, 590);
    assert_eq!(st2, 2);
    let (_, st3, _) = run_ic_tick(&mut emu, 31, 590);
    assert_eq!(st3, 1, "stock exits State 2 at luma == 31");

    // Stock ambient_lux at shutter=590, luma=8 -> exact LUT[20] = 2700 mlux (lux6 = 2)
    assert_eq!(eval_ambient_lux_steady(&mut emu, 8, 590), 2700);
    // Stock ambient_lux at luma=32 hits cmpui r4,#32 dropout -> returns 0!
    assert_eq!(eval_ambient_lux_steady(&mut emu, 32, 590), 0);
}

#[test]
fn test_night_vision_1p5x_lifecycle_anti_oscillation_i2c_retry_and_lux_comp() {
    if !Path::new(NV_1P5X_VBF).exists() {
        return;
    }
    // Verify 4/4 CRC on sealed VBF first
    let raw = std::fs::read(NV_1P5X_VBF).unwrap();
    let rep = verify_exe(&raw, None).unwrap();
    assert!(rep.all_ok() && rep.layers_ok() == 4, "NV 1.5x VBF verify failed: {rep:?}");

    let mut emu = IpmaEmu::load_exe(Path::new(NV_1P5X_VBF)).unwrap();
    let sensor = attach_imager_harness(&mut emu);

    // 1. Steady State 1 (twilight, luma=30 >= 25): stays State 1, R0x35 stays 0x12, 0 I2C writes!
    for _ in 0..3 {
        let (ret, st, sh) = run_ic_tick(&mut emu, 30, 590);
        assert_eq!(ret, 0);
        assert_eq!(st, 1);
        assert_eq!(sh, STOCK_GAIN);
    }
    assert_eq!(sensor.borrow().r0x35_writes(), Vec::<u16>::new(), "0 I2C spam in State 1");

    // 2. State 1 -> State 2 entry (shutter=590, luma=20 < 25):
    //    R0x35 switches 0x12 -> 0x18 (1.50x) with EXACTLY 1 I2C write!
    let (ret, st, sh) = run_ic_tick(&mut emu, 20, 590);
    assert_eq!(ret, 0);
    assert_eq!(st, 2);
    assert_eq!(sh, BOOST_1P5X, "shadow[R0x35] must update to 0x0018");
    assert_eq!(sensor.borrow().regs[&MT9V024_REG_GAIN], BOOST_1P5X, "HW R0x35 must be 0x0018");
    assert_eq!(sensor.borrow().r0x35_writes(), vec![BOOST_1P5X], "exactly 1 I2C write on 1->2");

    // Periodic OEM register self-check 0x00080538 must report 0 mismatch faults!
    assert_eq!(run_oem_r0x35_self_check(&mut emu), 0, "0 DTC mismatch while boosted");

    // 3. Anti-oscillation + ZERO I2C spam across boosted State 2 frames (luma=32..40)!
    //    At worst-case entry (stock luma=24 -> boosted luma=32) and up to 40, MUST stay in State 2!
    for luma in [20u32, 31, 32, 35, 38, 40] {
        let (ret, st, sh) = run_ic_tick(&mut emu, luma, 590);
        assert_eq!(ret, 0);
        assert_eq!(st, 2, "anti-oscillation: luma={luma} (<41) must NOT drop back to State 1");
        assert_eq!(sh, BOOST_1P5X);
        assert_eq!(emu.cpu.mem.read_u32(RAM_IC_DARK_FLAG).unwrap(), 1);
    }
    assert_eq!(
        sensor.borrow().r0x35_writes(),
        vec![BOOST_1P5X],
        "ZERO additional I2C writes while holding State 2"
    );

    // 4. ambient_lux (0x0007FCCC) exact inverse-gain compensation in boosted State 2!
    //    Stock luma=8 -> 2700 mlux (lux6=2). Boosted 1.5x gives luma=11 -> comp (11*3+2)>>2 = 8 -> 2700 mlux!
    let mlux_dark = eval_ambient_lux_steady(&mut emu, 11, 590);
    assert_eq!(mlux_dark, 2700, "boosted luma=11 (1.5x) must map back to exact 2700 mlux (lux6=2)");
    assert_eq!(mlux_dark >> 10, 2, "HCM lux6 remains 2 (< 5 dark)");
    //    Stock luma=24 -> boosted luma=32 -> comp (32*3+2)>>2 = 24 (NO dropout at cmpui r4,#32!)
    let mlux_hi = eval_ambient_lux_steady(&mut emu, 32, 590);
    assert!(
        mlux_hi > 16_500 && mlux_hi < 22_000,
        "boosted luma=32 must interpolate ~18,333 mlux without >=32 dropout, got {mlux_hi}"
    );

    // 5. Brightening exit (luma=41 >= 41): State 2 -> State 1 AND R0x35 IMMEDIATELY restores 0x12!
    let (ret, st, sh) = run_ic_tick(&mut emu, 41, 590);
    assert_eq!(ret, 0);
    assert_eq!(st, 1, "luma=41 must exit State 2 -> State 1");
    assert_eq!(sh, STOCK_GAIN, "shadow[R0x35] must immediately restore 0x0012");
    assert_eq!(sensor.borrow().regs[&MT9V024_REG_GAIN], STOCK_GAIN, "HW R0x35 must restore 0x0012");
    assert_eq!(
        sensor.borrow().r0x35_writes(),
        vec![BOOST_1P5X, STOCK_GAIN],
        "exactly 1 I2C write on 2->1 restore"
    );
    assert_eq!(run_oem_r0x35_self_check(&mut emu), 0, "0 DTC mismatch after restore");

    // Subsequent State 1 ticks: 0 extra I2C writes, and ambient_lux is stock uncompensated!
    for _ in 0..4 {
        let (ret, st, sh) = run_ic_tick(&mut emu, 31, 500);
        assert_eq!(ret, 0);
        assert_eq!(st, 1);
        assert_eq!(sh, STOCK_GAIN);
    }
    assert_eq!(sensor.borrow().r0x35_writes().len(), 2, "0 spam after restore");
    assert_eq!(eval_ambient_lux_steady(&mut emu, 8, 590), 2700, "State 1 uncompensated LUT intact");

    // 6. Transient I2C NACK resilience: fail write on 1->2 entry, verify NO shadow desync & auto-retry!
    sensor.borrow_mut().fail_next_write = true;
    let (ret_err, st_err, sh_err) = run_ic_tick(&mut emu, 15, 590);
    assert_eq!(ret_err, 3, "I2C write failure must propagate OEM error code 3");
    assert_eq!(st_err, 2, "state transitioned to 2");
    assert_eq!(sh_err, STOCK_GAIN, "shadow MUST stay 0x12 on I2C failure so next tick retries");
    assert_eq!(sensor.borrow().regs[&MT9V024_REG_GAIN], STOCK_GAIN);
    // Next tick: I2C succeeds -> automatically commits 0x18!
    let (ret_ok, st_ok, sh_ok) = run_ic_tick(&mut emu, 15, 590);
    assert_eq!(ret_ok, 0);
    assert_eq!(st_ok, 2);
    assert_eq!(sh_ok, BOOST_1P5X, "auto-retry succeeded on next frame");
    assert_eq!(sensor.borrow().regs[&MT9V024_REG_GAIN], BOOST_1P5X);

    // 7. Shutter-driven exit (shutter=576 < 577 even while luma=20): State 2 -> State 1 & restore 0x12!
    let (ret_sh, st_sh, sh_sh) = run_ic_tick(&mut emu, 20, 576);
    assert_eq!(ret_sh, 0);
    assert_eq!(st_sh, 1, "shutter < 577 must exit State 2 -> State 1");
    assert_eq!(sh_sh, STOCK_GAIN, "R0x35 must restore 0x0012 on shutter-driven exit");
    assert_eq!(sensor.borrow().regs[&MT9V024_REG_GAIN], STOCK_GAIN);
}

#[test]
fn test_night_vision_2p0x_lifecycle_anti_oscillation_and_lux_comp() {
    if !Path::new(NV_2P0X_VBF).exists() {
        return;
    }
    let raw = std::fs::read(NV_2P0X_VBF).unwrap();
    let rep = verify_exe(&raw, None).unwrap();
    assert!(rep.all_ok() && rep.layers_ok() == 4, "NV 2.0x VBF verify failed: {rep:?}");

    let mut emu = IpmaEmu::load_exe(Path::new(NV_2P0X_VBF)).unwrap();
    let sensor = attach_imager_harness(&mut emu);

    // State 1 -> State 2: R0x35 switches 0x12 -> 0x20 (2.00x), exactly 1 I2C write!
    let (ret, st, sh) = run_ic_tick(&mut emu, 24, 590);
    assert_eq!(ret, 0);
    assert_eq!(st, 2);
    assert_eq!(sh, BOOST_2P0X);
    assert_eq!(sensor.borrow().regs[&MT9V024_REG_GAIN], BOOST_2P0X);
    assert_eq!(sensor.borrow().r0x35_writes(), vec![BOOST_2P0X]);
    assert_eq!(run_oem_r0x35_self_check(&mut emu), 0);

    // Anti-oscillation across boosted 2.0x range (worst-case 24 * 32/18 = 43, up to 54 < 55)
    for luma in [31u32, 41, 43, 50, 54] {
        let (ret, st, sh) = run_ic_tick(&mut emu, luma, 590);
        assert_eq!(ret, 0);
        assert_eq!(st, 2, "2.0x anti-oscillation: luma={luma} (<55) must stay in State 2");
        assert_eq!(sh, BOOST_2P0X);
    }
    assert_eq!(sensor.borrow().r0x35_writes().len(), 1, "0 I2C spam in 2.0x State 2");

    // ambient_lux compensation in 2.0x: stock luma=8 -> boosted luma=14 -> comp (14*9+8)>>4 = 8 -> 2700 mlux!
    let mlux_dark = eval_ambient_lux_steady(&mut emu, 14, 590);
    assert_eq!(mlux_dark, 2700, "boosted luma=14 (2.0x) must map back to exact 2700 mlux (lux6=2)");
    assert_eq!(mlux_dark >> 10, 2, "HCM lux6 remains 2 (< 5 dark) even at 2.0x");
    // Boosted luma=43 (from stock 24): comp (43*9+8)>>4 = 24 -> no dropout!
    let mlux_hi = eval_ambient_lux_steady(&mut emu, 43, 590);
    assert!(mlux_hi > 16_500 && mlux_hi < 22_000, "2.0x luma=43 no dropout, got {mlux_hi}");

    // Brightening exit (luma=55 >= 55): State 2 -> State 1 & R0x35 restores 0x12!
    let (ret, st, sh) = run_ic_tick(&mut emu, 55, 590);
    assert_eq!(ret, 0);
    assert_eq!(st, 1, "luma=55 must exit State 2 -> State 1");
    assert_eq!(sh, STOCK_GAIN);
    assert_eq!(sensor.borrow().regs[&MT9V024_REG_GAIN], STOCK_GAIN);
    assert_eq!(sensor.borrow().r0x35_writes(), vec![BOOST_2P0X, STOCK_GAIN]);
    assert_eq!(run_oem_r0x35_self_check(&mut emu), 0);
}

#[test]
fn test_all_in_one_tier0_fg_nv1p5x_full_regression_including_721920b_frame() {
    if !Path::new(ALL_IN_ONE_VBF).exists()
        || !Path::new(CAL_BIN_PATH).exists()
        || !Path::new(STOCK_EXE_BIN).exists()
        || !Path::new(ALL_IN_ONE_PATCH).exists()
    {
        return;
    }

    // 1. Sealed all-in-one VBF passes 4/4 CRC verify
    let raw = std::fs::read(ALL_IN_ONE_VBF).unwrap();
    let rep = verify_exe(&raw, None).unwrap();
    assert!(rep.all_ok() && rep.layers_ok() == 4, "All-in-one VBF verify failed: {rep:?}");

    // 2. Load all-in-one VBF + stock calibration on a SINGLE emulator instance
    let mut emu = IpmaEmu::load(Path::new(ALL_IN_ONE_VBF), Path::new(CAL_BIN_PATH)).unwrap();
    assert!(emu.run_cal_verify(&[0u8; 12]).unwrap().passed);
    emu.run_ahb_cal_load(0).unwrap();
    emu.init_ahb_runtime(true, 0.04).unwrap();
    assert_eq!(emu.run_ahb_sm_tick(45.0, 2_000_000).unwrap().hb_req, 1);

    // 3. Part 1 regression: Tier 0 0x298 hook (0x807C44..4B)
    emu.cpu.mem.write_u32(ram::AHB_SIG71_VAL, 1).unwrap();
    emu.cpu.mem.write_u32(ram::AHB_SIG71_VALID, 3).unwrap();
    emu.cpu.mem.write_u32(ram::AHB_OUT_DIST, 150.0f32.to_bits()).unwrap();
    emu.cpu.mem.write_u32(ram::AHB_OUT_VALID, 2).unwrap();
    emu.cpu.mem.write_u32(ram::AHB_OUT_QUAL, 2).unwrap();
    emu.cpu.mem.write_u32(ram::AHB_SEL_C2, 0x0000_0001).unwrap();
    emu.cpu.mem.write_u32(ram::AHB_SEL_C2 + 0x08, 260).unwrap();
    emu.cpu.mem.write_u32(ram::CAM_FY_F32, 1167.0f32.to_bits()).unwrap();
    emu.cpu.mem.write_u32(ram::CAM_V_HORIZON_F32, 220.0f32.to_bits()).unwrap();
    emu.cpu.mem.write_u32(ram::CAM_LUX_U32, 8_800).unwrap();
    emu.cpu
        .mem
        .write_bytes(ram::CAN_298_PDU_BUF, &[0xFC, 0x00, 0xFF, 0x33, 0x44, 0x55, 0x66, 0x77])
        .unwrap();
    let c = emu.run_can_tx_298(500_000).unwrap();
    assert_eq!(c.sig70_ahb_req, Some(1));
    assert_eq!(c.sig75_dist_raw_2p5m, Some(60));
    let pdu = emu.cpu.mem.read_bytes(ram::CAN_298_PDU_BUF, 8).unwrap();
    assert_eq!(&pdu[0..3], &[0xFD, 0x3C, 0x08], "Tier 0 0x298 b0..b2 intact");
    assert_eq!(&pdu[3..8], &[0x33, 0x44, 0x55, 0x66, 0x77], "Tier 0 b3..b7 intact");
    assert_eq!(emu.cpu.state.r[REG_SP], DEFAULT_STACK_TOP);

    // 4. Part 2 regression: Raw Frame Grabber FULL 721,920 B (0x0B0400) DSP CCDC frame over HPI!
    const FULL_FRAME_BYTES: u32 = 752 * 480 * 2; // 721,920 B = 0x0B0400 (4,628 blocks!)
    const DSP_FRAME_ADDR: u32 = 0x8000_0E00;
    emu.cpu.mem.attach_hpi(HpiDevice::new());
    let mut frame_le = Vec::with_capacity(FULL_FRAME_BYTES as usize);
    for px in 0..(FULL_FRAME_BYTES as usize / 2) {
        let v = ((px.wrapping_mul(17).wrapping_add(3)) & 0x03FF) as u16;
        frame_le.extend_from_slice(&v.to_le_bytes());
    }
    emu.cpu
        .mem
        .hpi
        .as_mut()
        .unwrap()
        .write_dsp_bytes(DSP_FRAME_ADDR, &frame_le)
        .unwrap();
    let mut fg_res = emu
        .uds_upload(SESSION_EXTENDED, 0x02, DSP_FRAME_ADDR, FULL_FRAME_BYTES)
        .expect("Full 721,920 B DSP frame upload failed on all-in-one VBF");
    assert_eq!(fg_res.max_block_len, 0x009E);
    assert_eq!(fg_res.blocks, 4628, "721920 B = 4627*156 + 1*108 = 4628 blocks");
    bswap32_words(&mut fg_res.data);
    assert_eq!(fg_res.data, frame_le, "721,920 B DSP CCDC frame matches byte-for-byte");
    assert_eq!(emu.cpu.mem.hpi.as_ref().unwrap().flush_count, 4628);
    assert_eq!(emu.cpu.mem.read_u32(ram::IRQ_LOCK_DEPTH).unwrap(), 0);

    // 5. Part 3 regression: Night Vision 1.5x on the EXACT SAME emulator instance!
    let sensor = attach_imager_harness(&mut emu);
    let (r1, st1, sh1) = run_ic_tick(&mut emu, 18, 590);
    assert_eq!((r1, st1, sh1), (0, 2, BOOST_1P5X));
    let (r2, st2, sh2) = run_ic_tick(&mut emu, 40, 590);
    assert_eq!((r2, st2, sh2), (0, 2, BOOST_1P5X));
    assert_eq!(eval_ambient_lux_steady(&mut emu, 11, 590), 2700);
    let (r3, st3, sh3) = run_ic_tick(&mut emu, 41, 590);
    assert_eq!((r3, st3, sh3), (0, 1, STOCK_GAIN));
    assert_eq!(sensor.borrow().r0x35_writes(), vec![BOOST_1P5X, STOCK_GAIN]);
    assert_eq!(run_oem_r0x35_self_check(&mut emu), 0);

    // 6. Verify applying exe_tier0_fg_nv1p5x.patch directly onto stock BIN reseals cleanly
    let (_emu2, seal2) = IpmaEmu::load_patched_exe(
        Path::new(STOCK_EXE_BIN),
        Path::new(CAL_BIN_PATH),
        Path::new(ALL_IN_ONE_PATCH),
    )
    .unwrap();
    assert!(seal2.sentinels_ok());
}
