use std::path::Path;

use m32r_emu::canlog::{parse_ahb_log, replay_frames};
use m32r_emu::cpu::{Cpu, REG_SP, RETURN_SENTINEL};
use m32r_emu::fpu::{decode_fpu, exec_fpu, FpuOp};
use m32r_emu::ipma::{addr, ram, Can298Summary, IpmaEmu, SyntheticTarget, DEFAULT_STACK_TOP};
use m32r_emu::mem::{MemoryBus, CAL_LOAD_ADDR, FLASH_BASE, RAM_BASE};
use m32r_emu::patch::{patch_cal_bytes, rebuild_vbf, recompute_all_jamcrcs, AhbPatchSpec};
use m32r_emu::vbf::load_bin_or_vbf;

const EXE_PATH: &str =
    concat!(env!("CARGO_MANIFEST_DIR"), "/../../firmware/stock/extracted/F1FT-14F397-AG.block00.0x00010000.bin");
const CAL_BIN_PATH: &str =
    concat!(env!("CARGO_MANIFEST_DIR"), "/../../firmware/stock/extracted/F1FT-14F398-AG.block00.0x00902000.bin");
const CAL_VBF_PATH: &str =
    concat!(env!("CARGO_MANIFEST_DIR"), "/../../firmware/stock/F1FT-14F398-AG.VBF");

#[test]
fn test_m32r_parallel_swap_and_branch_skip() {
    let mut mem = MemoryBus::new();
    // 0x00010000: mv r1, r2 || mv r2, r1  -> 0x1182 | (0x8000 | 0x1281) = 0x1182_9281
    // 0x00010004: bra.s +2 (0x0001000C) -> ldi8 r3, #99 (MUST BE SKIPPED!) -> 0x7F02_6363
    // 0x00010008: ldi8 r3, #88 || nop (SKIPPED) -> 0x6358_F000
    // 0x0001000C: jmp lr || nop -> 0x1FCE_F000
    let code: [u32; 4] = [0x1182_9281, 0x7F02_6363, 0x6358_F000, 0x1FCE_F000];
    let mut bytes = Vec::new();
    for w in code {
        bytes.extend_from_slice(&w.to_be_bytes());
    }
    mem.load_flash(FLASH_BASE, &bytes).unwrap();

    let mut cpu = Cpu::new(mem);
    cpu.state.r[1] = 0x1111_2222;
    cpu.state.r[2] = 0xAAAA_BBBB;
    cpu.state.r[3] = 42;
    cpu.state.r[14] = RETURN_SENTINEL;
    cpu.state.pc = FLASH_BASE;

    cpu.run_until(RETURN_SENTINEL, 100).unwrap();
    assert_eq!(cpu.state.r[1], 0xAAAA_BBBB, "parallel swap r1 failed");
    assert_eq!(cpu.state.r[2], 0x1111_2222, "parallel swap r2 failed");
    assert_eq!(cpu.state.r[3], 42, "branch slot must skip right half");
}

#[test]
fn test_m32r_big_endian_bit_ops() {
    let mut mem = MemoryBus::new();
    // Test bset #0 (@0, r4) => sets 0x80; bset #6 (@0, r4) => sets 0x02;
    // ldub r0, @r4 -> btst #6, r0; bclr #0 (@0, r4); jmp lr
    let code: [u32; 5] = [
        0xA064_0000, // bset #0, @(0, r4) -> 0x80
        0xA664_0000, // bset #6, @(0, r4) -> 0x82
        0x2094_06F0, // ldub r0, @r4 -> btst #6, r0 (C should be 1)
        0xA074_0000, // bclr #0, @(0, r4) -> 0x02
        0x1FCE_F000, // jmp lr || nop
    ];
    let mut bytes = Vec::new();
    for w in code {
        bytes.extend_from_slice(&w.to_be_bytes());
    }
    mem.load_flash(FLASH_BASE, &bytes).unwrap();

    let mut cpu = Cpu::new(mem);
    cpu.call(FLASH_BASE, &[RAM_BASE], 100).unwrap();
    assert!(cpu.state.c(), "btst #6 should see 0x02 bit set");
    assert_eq!(cpu.mem.read_u8(RAM_BASE).unwrap(), 0x02);
}

#[test]
fn test_m32192_fpu_all_ops() {
    let mut regs = [0u32; 16];
    regs[1] = 10.5f32.to_bits();
    regs[2] = 2.5f32.to_bits();

    // fadd r3, r1, r2 -> 0xD102_0300
    let op = decode_fpu(0xD102_0300).unwrap();
    assert_eq!(op, FpuOp::Fadd { dst: 3, src1: 1, src2: 2 });
    exec_fpu(op, &mut regs);
    assert_eq!(f32::from_bits(regs[3]), 13.0);

    // fsub r4, r1, r2 -> 0xD102_0440
    exec_fpu(decode_fpu(0xD102_0440).unwrap(), &mut regs);
    assert_eq!(f32::from_bits(regs[4]), 8.0);

    // fmul r5, r1, r2 -> 0xD102_1500
    exec_fpu(decode_fpu(0xD102_1500).unwrap(), &mut regs);
    assert_eq!(f32::from_bits(regs[5]), 26.25);

    // fdiv r6, r1, r2 -> 0xD102_2600
    exec_fpu(decode_fpu(0xD102_2600).unwrap(), &mut regs);
    assert_eq!(f32::from_bits(regs[6]), 4.2);

    // fcmpe r7, r2, r1 (2.5 < 10.5 => -1) -> 0xD201_07D0
    exec_fpu(decode_fpu(0xD201_07D0).unwrap(), &mut regs);
    assert_eq!(regs[7] as i32, -1);

    // fcmp r8, r1, r1 (equal => 0) -> 0xD101_08C0
    exec_fpu(decode_fpu(0xD101_08C0).unwrap(), &mut regs);
    assert_eq!(regs[8] as i32, 0);

    // itof r9, r10 (-42 -> -42.0f) -> 0xDA00_4900
    regs[10] = (-42i32) as u32;
    exec_fpu(decode_fpu(0xDA00_4900).unwrap(), &mut regs);
    assert_eq!(f32::from_bits(regs[9]), -42.0);

    // utof r11, r12 (40000 -> 40000.0f) -> 0xDC00_4B40
    regs[12] = 40_000u32;
    exec_fpu(decode_fpu(0xDC00_4B40).unwrap(), &mut regs);
    assert_eq!(f32::from_bits(regs[11]), 40_000.0);

    // ftoi r0, r6 (4.2f -> 4) -> 0xD600_4080
    exec_fpu(decode_fpu(0xD600_4080).unwrap(), &mut regs);
    assert_eq!(regs[0] as i32, 4);
}

#[test]
fn test_ipma_cal_verify_bin_vbf_and_tamper() {
    if !Path::new(EXE_PATH).exists() || !Path::new(CAL_BIN_PATH).exists() {
        return;
    }

    // 1. Stock BIN passes 2-stage JAMCRC for all 3 AHB records (0: 40/31, 1: 50/42, 2: 40/31 km/h)
    let expected_thresholds: [(u8, f32, f32); 3] = [
        (0, 11.11, 8.61),
        (1, 13.89, 11.67),
        (2, 11.11, 8.61),
    ];
    for (ahb_rec, exp_on, exp_off) in expected_thresholds {
        let mut emu = IpmaEmu::load(Path::new(EXE_PATH), Path::new(CAL_BIN_PATH)).unwrap();
        let mut cfg = [0u8; 12];
        cfg[11] = ahb_rec;
        let rep = emu.run_cal_verify(&cfg).unwrap();
        assert!(rep.passed, "stock BIN failed for ahb_rec={ahb_rec}");
        assert_eq!(rep.cal_valid_flag, 1);
        assert_eq!(rep.rec27_29_ptr, ram::CAL_REC27_29_BUF);

        let ahb_cal = emu.run_ahb_cal_load(ahb_rec).unwrap();
        assert!(
            (ahb_cal.v_on_mps - exp_on).abs() < 0.02,
            "ahb_rec={ahb_rec} V_ON mismatch: got {}, expected {exp_on}",
            ahb_cal.v_on_mps
        );
        assert!(
            (ahb_cal.v_off_mps - exp_off).abs() < 0.02,
            "ahb_rec={ahb_rec} V_OFF mismatch: got {}, expected {exp_off}",
            ahb_cal.v_off_mps
        );
    }

    // 2. Stock VBF parses & passes 0xAD1B4 identically
    if Path::new(CAL_VBF_PATH).exists() {
        let mut emu = IpmaEmu::load(Path::new(EXE_PATH), Path::new(CAL_VBF_PATH)).unwrap();
        let rep = emu.run_cal_verify(&[0u8; 12]).unwrap();
        assert!(rep.passed, "stock VBF failed 0xAD1B4");
    }

    // 3. Tamper inside AHB Rec 27 (Stage 1 per-record JAMCRC failure)
    {
        let mut emu = IpmaEmu::load(Path::new(EXE_PATH), Path::new(CAL_BIN_PATH)).unwrap();
        emu.tamper_cal_byte(0x0090_81B8, 0x01).unwrap();
        let rep = emu.run_cal_verify(&[0u8; 12]).unwrap();
        assert!(!rep.passed, "Rec 27 tamper must fail Stage 1 JAMCRC");
        assert_eq!(rep.cal_valid_flag, 0);
    }

    // 4. Tamper inside Header (Stage 2 header +0x1C JAMCRC failure)
    {
        let mut emu = IpmaEmu::load(Path::new(EXE_PATH), Path::new(CAL_BIN_PATH)).unwrap();
        emu.tamper_cal_byte(0x0090_2004, 0x01).unwrap();
        let rep = emu.run_cal_verify(&[0u8; 12]).unwrap();
        assert!(!rep.passed, "Header tamper must fail Stage 2 JAMCRC");
        assert_eq!(rep.cal_valid_flag, 1);
    }
}

#[test]
fn test_ipma_ahb_speed_hysteresis_and_can_298() {
    if !Path::new(EXE_PATH).exists() || !Path::new(CAL_BIN_PATH).exists() {
        return;
    }

    let mut emu = IpmaEmu::load(Path::new(EXE_PATH), Path::new(CAL_BIN_PATH)).unwrap();
    let rep = emu.run_cal_verify(&[0u8; 12]).unwrap();
    assert!(rep.passed);
    emu.run_ahb_cal_load(0).unwrap();
    emu.init_ahb_runtime(true, 0.04).unwrap();

    // 20 km/h (< 40.0 km/h ON threshold) -> low-speed inhibit bit (0x02) set, HB OFF
    let s1 = emu.run_ahb_sm_tick(20.0, 2_000_000).unwrap();
    assert_ne!(s1.inhibit_bits & 0x02, 0, "low-speed inhibit should be set at 20 km/h");
    assert_eq!(s1.hb_req, 0);
    let c1 = emu.run_can_tx_298(500_000).unwrap();
    assert_eq!(c1.sig70_ahb_req, Some(0));

    // 45 km/h (> 40.0 km/h ON threshold) -> low-speed inhibit cleared, HB ON
    let s2 = emu.run_ahb_sm_tick(45.0, 2_000_000).unwrap();
    assert_eq!(s2.inhibit_bits & 0x02, 0, "low-speed inhibit should clear at 45 km/h");
    assert_eq!(s2.hb_req, 1);
    let c2 = emu.run_can_tx_298(500_000).unwrap();
    assert_eq!(c2.sig70_ahb_req, Some(1));
    assert_eq!(c2.sig75_dist_raw_2p5m, Some(240)); // 600.0 m / 2.5 m = 240

    // 35 km/h (between 31.0 km/h OFF and 40.0 km/h ON) -> hysteresis keeps HB ON
    let s3 = emu.run_ahb_sm_tick(35.0, 2_000_000).unwrap();
    assert_eq!(s3.inhibit_bits & 0x02, 0);
    assert_eq!(s3.hb_req, 1, "hysteresis should keep HB ON at 35 km/h");

    // 29 km/h (< 31.0 km/h OFF threshold) -> low-speed inhibit set, HB OFF
    let s4 = emu.run_ahb_sm_tick(29.0, 2_000_000).unwrap();
    assert_ne!(s4.inhibit_bits & 0x02, 0);
    assert_eq!(s4.hb_req, 0, "HB should turn OFF below 31 km/h");
    let c4 = emu.run_can_tx_298(500_000).unwrap();
    assert_eq!(c4.sig70_ahb_req, Some(0));

    // 36 km/h (re-accel, still below 40.0 km/h ON) -> hysteresis keeps HB OFF
    let s5 = emu.run_ahb_sm_tick(36.0, 2_000_000).unwrap();
    assert_ne!(s5.inhibit_bits & 0x02, 0);
    assert_eq!(s5.hb_req, 0, "hysteresis should keep HB OFF at 36 km/h until >40 km/h");

    // 42 km/h (> 40.0 km/h) -> low-speed inhibit clears immediately, then firmware re-activation delay runs
    let s6_first = emu.run_ahb_sm_tick(42.0, 2_000_000).unwrap();
    assert_eq!(s6_first.inhibit_bits & 0x02, 0, "low-speed inhibit clears above 40 km/h");
    assert_eq!(s6_first.hb_req, 0, "HB waits during re-activation qualification window");

    // Step through qualification ticks (40 ms/tick) until HB turns ON again
    let mut s6 = s6_first;
    let mut waited_ticks = 1u32;
    while s6.hb_req == 0 && waited_ticks < 250 {
        s6 = emu.run_ahb_sm_tick(42.0, 2_000_000).unwrap();
        waited_ticks += 1;
    }
    assert_eq!(s6.hb_req, 1, "HB should turn ON after qualification finishes");
    assert!(waited_ticks > 1, "expected multi-tick qualification window, got {waited_ticks}");

    // External inhibit/block (0x80DBBC = 1) -> immediately forces HB OFF
    emu.cpu.mem.write_u32(ram::AHB_EXT_BLOCK, 1).unwrap();
    let s7 = emu.run_ahb_sm_tick(60.0, 2_000_000).unwrap();
    assert_eq!(s7.hb_req, 0, "external block 0x80DBBC=1 must force HB OFF");
    let c7 = emu.run_can_tx_298(500_000).unwrap();
    assert_eq!(c7.sig70_ahb_req, Some(0));
    assert_eq!(c7.sig75_dist_raw_2p5m, Some(0)); // external block zeroes distance output

    // Clear external block and verify tight curve (yaw = 0.35 rad/s -> R ≈ 48m) sets curve inhibit (0x10)
    emu.cpu.mem.write_u32(ram::AHB_EXT_BLOCK, 0).unwrap();
    emu.cpu.mem.write_f32(ram::AHB_YAW_RATE, 0.35).unwrap();
    let s8 = emu.run_ahb_sm_tick(60.0, 2_000_000).unwrap();
    assert_ne!(s8.inhibit_bits & 0x10, 0, "tight curve should set inhibit bit 0x10");
    assert_eq!(s8.hb_req, 0, "tight curve must inhibit HB");
}

#[test]
fn test_patch_cal_vbf_roundtrip_and_target_recovery() {
    if !Path::new(EXE_PATH).exists() || !Path::new(CAL_VBF_PATH).exists() {
        return;
    }

    let orig_vbf = std::fs::read(CAL_VBF_PATH).unwrap();
    let stock_cal = load_bin_or_vbf(Path::new(CAL_VBF_PATH), CAL_LOAD_ADDR)
        .unwrap()
        .remove(0)
        .data;

    // 1. Exact byte-for-byte VBF round-trip on unmodified stock payload
    let (rebuilt_stock, crc16, crc32) = rebuild_vbf(&orig_vbf, &stock_cal).unwrap();
    assert_eq!(crc16, 0xC572);
    assert_eq!(crc32, 0x0676_391F);
    assert_eq!(rebuilt_stock, orig_vbf, "unmodified VBF rebuild must match stock byte-for-byte");

    // 2. Patch V_ON=35 km/h, V_OFF=25 km/h, P1 dark-confirm=2.0 s across all 3 AHB records
    let mut patched_cal = stock_cal.clone();
    let spec = AhbPatchSpec {
        ahb_records: vec![0, 1, 2],
        v_on_kmh: Some(35.0),
        v_off_kmh: Some(25.0),
        dark_confirm_s: Some(2.0),
        ..Default::default()
    };
    let sum = patch_cal_bytes(&mut patched_cal, &spec).unwrap();
    assert_eq!(sum.records.len(), 3);
    assert_ne!(sum.old_hdr_crc, sum.new_hdr_crc);

    // 3. Rebuilt patched VBF must parse back cleanly and PASS real M32R 0xAD1B4 for all 3 records
    let (patched_vbf, _, _) = rebuild_vbf(&orig_vbf, &patched_cal).unwrap();
    let reparsed = m32r_emu::vbf::parse_vbf(&patched_vbf).unwrap();
    assert_eq!(reparsed[0].data, patched_cal);

    for ahb_rec in 0..=2u8 {
        let mut emu = IpmaEmu::load_with_cal_bytes(Path::new(EXE_PATH), &patched_cal).unwrap();
        let mut cfg = [0u8; 12];
        cfg[11] = ahb_rec;
        let rep = emu.run_cal_verify(&cfg).unwrap();
        assert!(rep.passed, "patched cal failed 0xAD1B4 for ahb_rec={ahb_rec}");
        let dump = emu.run_ahb_cal_load(ahb_rec).unwrap();
        assert!((dump.v_on_mps * 3.6 - 35.0).abs() < 0.05);
        assert!((dump.v_off_mps * 3.6 - 25.0).abs() < 0.05);
        assert!((dump.profile_confirm_s[1] - 2.0).abs() < 0.01);

        // Verify live target injection drops HB immediately and recovers in 50 ticks (2.00 s)
        emu.init_ahb_runtime_profile(1, true, 0.04).unwrap();
        let mut s = emu.run_ahb_sm_tick(60.0, 2_000_000).unwrap();
        assert_eq!(s.hb_req, 1);

        emu.set_targets(&[SyntheticTarget {
            oncoming: true,
            dist_m: 120.0,
            hold_time_s: 6.0,
        }])
        .unwrap();
        s = emu.run_ahb_sm_tick(60.0, 2_000_000).unwrap();
        assert_eq!(s.hb_req, 0, "oncoming target must drop HB immediately");
        assert_eq!(s.delay_ticks, 50, "patched 2.0 s must arm exactly 50 ticks");

        emu.set_targets(&[]).unwrap();
        let mut ticks = 0u32;
        while s.hb_req == 0 && ticks < 100 {
            s = emu.run_ahb_sm_tick(60.0, 2_000_000).unwrap();
            ticks += 1;
        }
        assert_eq!(ticks, 50, "patched recovery must complete in 50 ticks (2.00 s)");
    }
}

#[test]
fn test_real_can_log_replay_1721() {
    let log_path = Path::new(r"D:\FF3.5 firmware mods\CAN logs\Can_bus_logger_2911261721.log");
    if !Path::new(EXE_PATH).exists() || !Path::new(CAL_BIN_PATH).exists() || !log_path.exists() {
        return;
    }

    let frames = parse_ahb_log(log_path).unwrap();
    assert!(frames.len() > 3000);

    let mut emu = IpmaEmu::load(Path::new(EXE_PATH), Path::new(CAL_BIN_PATH)).unwrap();
    assert!(emu.run_cal_verify(&[0u8; 12]).unwrap().passed);
    emu.run_ahb_cal_load(0).unwrap();
    emu.init_ahb_runtime_profile(1, true, 0.04).unwrap();

    let res = replay_frames(&mut emu, &frames).unwrap();
    let agreement = (res.match_ticks as f64) / (res.frames as f64);
    assert!(
        agreement > 0.85,
        "expected >85% agreement with real car HS 0x298 on log 1721, got {:.2}%",
        agreement * 100.0
    );
}

#[test]
fn test_recompute_all_jamcrcs_on_stock_and_patches() {
    if !Path::new(EXE_PATH).exists() || !Path::new(CAL_VBF_PATH).exists() {
        return;
    }

    // 1. Stock calibration must require ZERO record CRC updates and keep identical header CRC
    let mut stock_cal = load_bin_or_vbf(Path::new(CAL_VBF_PATH), CAL_LOAD_ADDR)
        .unwrap()
        .remove(0)
        .data;
    let sum = recompute_all_jamcrcs(&mut stock_cal).unwrap();
    assert!(sum.updated_records.is_empty(), "stock cal had mismatched record CRCs: {:?}", sum.updated_records);
    assert_eq!(sum.old_hdr_crc, sum.new_hdr_crc);

    // 2. Every F1FT-14F398-AG_*.VBF in firmware/patched/cal/ must pass 0xAD1B4 across all 13 LKA x 3 AHB combinations
    let patches_dir = Path::new(concat!(env!("CARGO_MANIFEST_DIR"), "/../../firmware/patched/cal"));
    if let Ok(entries) = std::fs::read_dir(patches_dir) {
        for ent in entries.flatten() {
            let p = ent.path();
            let name = p.file_name().and_then(|s| s.to_str()).unwrap_or("");
            if name.starts_with("F1FT-14F398-AG_") && name.ends_with(".VBF") {
                let cal = load_bin_or_vbf(&p, CAL_LOAD_ADDR).unwrap().remove(0).data;
                for lka in 0..=12u8 {
                    for ahb in 0..=2u8 {
                        let mut emu = IpmaEmu::load_with_cal_bytes(Path::new(EXE_PATH), &cal).unwrap();
                        let mut cfg = [0u8; 12];
                        cfg[7] = lka;
                        cfg[11] = ahb;
                        let rep = emu.run_cal_verify(&cfg).unwrap();
                        assert!(
                            rep.passed,
                            "patch {name} failed real M32R 0xAD1B4 at lka={lka} ahb={ahb}"
                        );
                    }
                }
            }
        }
    }
}

// ---------------------------------------------------------------------------
// Tier 0 0x298 hook — firmware/patched/m32r_exe/patches/exe_298_hook_tier0.patch
//   hook 0x2548C = bl.l 0x1013C ; stub 0x1013C..0x101FF (196 bytes)
// ---------------------------------------------------------------------------

const PATCH_PATH: &str =
    concat!(env!("CARGO_MANIFEST_DIR"), "/../../firmware/patched/m32r_exe/patches/exe_298_hook_tier0.patch");
const TIER0_VBF_PATH: &str =
    concat!(env!("CARGO_MANIFEST_DIR"), "/../../firmware/patched/m32r_exe/F1FT-14F397-AG_298HOOK_TIER0.VBF");
const HOOK_SITE: u32 = 0x0002_548C; // 0x250D0 epilogue word, patched to bl.l 0x1013C
const STUB_ADDR: u32 = 0x0001_013C; // stub in the free 0xFF region 0x1013C..0x101FF

struct StubInputs {
    sys_mode: u32,
    valid: u32,
    state: u32,
    cls: u32,
    /// Value stored at `struct + 0x00` (`node_ptr`); tested != 0 only, NEVER dereferenced!
    node_ptr: u32,
    y_px: i32,
    fy: f32,
    v_horizon: f32,
    lux_mlux: u32,
    /// Initial contents of the real 8-byte 0x298 TX PDU buffer `0x00807C44..0x00807C4B`.
    pdu_init: [u8; 8],
}

impl Default for StubInputs {
    fn default() -> Self {
        Self {
            sys_mode: 1,
            valid: 1,
            state: 2,
            cls: 2,              // Class 2 oncoming -> 0x80CC34
            node_ptr: 0x0000_0001, // Deliberately odd & unmapped to prove ZERO dereference!
            y_px: 260,
            fy: 1167.0,
            v_horizon: 220.0,
            lux_mlux: 2_700,
            pdu_init: [0xA8, 0x55, 0xFF, 0x11, 0x22, 0x33, 0x44, 0x55],
        }
    }
}

struct StubOut {
    pdu: [u8; 8],
    q: u16,
    b0_top6: u8,
    b2: u8,
    sp_after: u32,
    r8_after: u32,
}

/// Load the Tier 0 patch into a bare emulator, populate the real 0x250D0 stack snapshot
/// (`sp+0xB0`, `sp+0x90`, `sp+0x88`, `sp+0x8C`) and static RAM structs (`0x80CC34/58/7C`,
/// `0x80E398`, `0x80CDC8`, `0x80C8C0`, `0x807C44..0x807C4B`), run the stub directly,
/// and return the resulting 8-byte real TX PDU buffer.
fn run_stub_direct(inp: &StubInputs) -> StubOut {
    let mut emu = IpmaEmu::bare();
    let text = std::fs::read_to_string(PATCH_PATH).expect("read patch file");
    let patches = m32r_emu::exe_patch::parse_patch_file(&text).expect("parse patch file");
    for (addr, bytes) in &patches {
        emu.cpu.mem.load_flash(*addr, bytes).expect("load patch into flash");
    }

    // Populate the static selected-target struct matching `inp.cls` (if cls < 3).
    if inp.cls < 3 {
        let s_addr = ram::AHB_SEL_C3 - inp.cls * 0x24;
        emu.cpu.mem.write_u32(s_addr, inp.node_ptr).unwrap();
        emu.cpu.mem.write_u32(s_addr + 0x08, inp.y_px as u32).unwrap();
    }
    emu.cpu.mem.write_u32(ram::CAM_FY_F32, inp.fy.to_bits()).unwrap();
    emu.cpu.mem.write_u32(ram::CAM_V_HORIZON_F32, inp.v_horizon.to_bits()).unwrap();
    emu.cpu.mem.write_u32(ram::CAM_LUX_U32, inp.lux_mlux).unwrap();
    emu.cpu.mem.write_bytes(ram::CAN_298_PDU_BUF, &inp.pdu_init).unwrap();

    // Also set [0x82C900] = 3 (real sig71 validity flag, odd!) to verify stub never touches it.
    emu.cpu.mem.write_u32(ram::AHB_SIG71_VALID, 3).unwrap();

    // Construct the exact 0x000250D0 stack frame (`sp = TOP - 0xB4`).
    let sp_frame = DEFAULT_STACK_TOP - 0xB4;
    emu.cpu.mem.write_u32(sp_frame, RETURN_SENTINEL).unwrap();
    emu.cpu.mem.write_u32(sp_frame + 0x04, 0xCAFE_BABE).unwrap();
    emu.cpu.mem.write_u32(sp_frame + 0x88, inp.state).unwrap();
    emu.cpu.mem.write_u32(sp_frame + 0x8C, inp.cls).unwrap();
    emu.cpu.mem.write_u32(sp_frame + 0x90, inp.valid).unwrap();
    emu.cpu.mem.write_u32(sp_frame + 0xB0, inp.sys_mode).unwrap();
    emu.cpu.state.r[REG_SP] = sp_frame;

    emu.cpu
        .call(STUB_ADDR, &[], 100_000)
        .expect("stub must return cleanly without exception");

    let raw = emu.cpu.mem.read_bytes(ram::CAN_298_PDU_BUF, 8).unwrap();
    let mut pdu = [0u8; 8];
    pdu.copy_from_slice(&raw);
    let q = u16::from_be_bytes([pdu[0] & 0x03, pdu[1]]);
    StubOut {
        pdu,
        q,
        b0_top6: pdu[0] & 0xFC,
        b2: pdu[2],
        sp_after: emu.cpu.state.r[REG_SP],
        r8_after: emu.cpu.state.r[8],
    }
}

#[test]
fn test_tier0_patch_file_layout() {
    if !Path::new(PATCH_PATH).exists() {
        return;
    }
    let text = std::fs::read_to_string(PATCH_PATH).unwrap();
    let patches = m32r_emu::exe_patch::parse_patch_file(&text).unwrap();
    assert_eq!(patches.len(), 2, "expected hook entry + stub entry");
    assert_eq!(patches[0].0, HOOK_SITE);
    assert_eq!(
        patches[0].1,
        vec![0xFE, 0xFF, 0xAB, 0x2C],
        "hook word must be bl.l 0x0001013C"
    );
    let w = u32::from_be_bytes([0xFE, 0xFF, 0xAB, 0x2C]);
    let disp24 = (((w & 0x00FF_FFFF) as i32) << 8) >> 8;
    assert_eq!(HOOK_SITE.wrapping_add((disp24.wrapping_mul(4)) as u32), STUB_ADDR);
    assert_eq!(patches[1].0, STUB_ADDR);
    assert!(
        patches[1].1.len() <= 196,
        "stub must fit inside 0x1013C..0x101FF (196 bytes before BootNfo @ 0x10200), got {}",
        patches[1].1.len()
    );
    assert_eq!(patches[1].1.len(), 196, "current verified stub is 49 words = 196 bytes");
}

#[test]
fn test_stub_direct_geometry_classes_and_hill_crest() {
    if !Path::new(PATCH_PATH).exists() {
        return;
    }

    // Class 2 oncoming (0x80CC34): y_px=260, v_horizon=220, fy=1167
    // alpha = (220 - 260) / 1167 * (180/pi) = -1.96385 deg -> q = trunc(-196.385 + 512.5) = 316 (0x013C)
    let out_c2 = run_stub_direct(&StubInputs::default());
    assert_eq!(out_c2.q, 316, "Class 2 oncoming y=260 -> alpha=-1.96 deg -> q=316");
    assert_eq!(out_c2.b0_top6, 0xA8, "b0[7:2] must be preserved via RMW");
    assert_eq!(out_c2.b2, 2, "lux=2700 mlux -> 2700>>10 = 2 (<5 HCM dark)");
    assert_eq!(&out_c2.pdu[3..8], &[0x11, 0x22, 0x33, 0x44, 0x55], "b3..b7 untouched");
    assert_eq!(out_c2.sp_after, DEFAULT_STACK_TOP, "sp balanced");
    assert_eq!(out_c2.r8_after, 0xCAFE_BABE, "r8 restored");

    // Class 1 preceding (0x80CC58): y_px=240 -> alpha = -0.9819 deg -> q = 414 (0x019E)
    let out_c1 = run_stub_direct(&StubInputs {
        cls: 1,
        node_ptr: 0xDEAD_BEEF, // odd & invalid -> must NEVER be dereferenced!
        y_px: 240,
        ..Default::default()
    });
    assert_eq!(out_c1.q, 414, "Class 1 preceding y=240 -> alpha=-0.98 deg -> q=414");

    // Class 2 oncoming ABOVE horizon (hill crest): y_px=190 < 220 -> alpha = +1.4729 deg -> q = 659
    let out_hill = run_stub_direct(&StubInputs {
        cls: 2,
        y_px: 190,
        ..Default::default()
    });
    assert_eq!(out_hill.q, 659, "Hill crest y=190 < v_horizon=220 -> alpha=+1.47 deg -> q=659");

    // Class 3 other (0x80CC7C): y_px=220 == v_horizon -> alpha = 0.00 deg -> q = 512
    let out_c3 = run_stub_direct(&StubInputs {
        cls: 0,
        y_px: 220,
        ..Default::default()
    });
    assert_eq!(out_c3.q, 512, "Class 3 at horizon -> q=512 (0.00 deg)");
}

#[test]
fn test_stub_direct_clamps_and_fallbacks_never_emit_q0() {
    if !Path::new(PATCH_PATH).exists() {
        return;
    }

    // Lower clamp: far below horizon (y_px=480 -> -12.76 deg) -> MUST clamp to 1 (NEVER 0!)
    let out_lo = run_stub_direct(&StubInputs {
        y_px: 480,
        ..Default::default()
    });
    assert_eq!(out_lo.q, 1, "lower clamp MUST be 1 (never 0 so HCM stays in Stage 2)");

    // Upper clamp: far above horizon (y_px=0 -> +10.80 deg) -> clamp to 1022 (0x03FE)
    let out_hi = run_stub_direct(&StubInputs {
        y_px: 0,
        ..Default::default()
    });
    assert_eq!(out_hi.q, 1022, "upper clamp MUST be 1022");

    // All no-target / invalid-calibration fallbacks MUST emit q=512 (0.00 deg, NEVER 0!)
    let fallback_cases: &[(&str, StubInputs)] = &[
        ("sys_mode=0", StubInputs { sys_mode: 0, ..Default::default() }),
        ("valid=0", StubInputs { valid: 0, ..Default::default() }),
        ("state=1 (no target)", StubInputs { state: 1, ..Default::default() }),
        ("cls=3 (none)", StubInputs { cls: 3, ..Default::default() }),
        ("cls=4 (inhibit)", StubInputs { cls: 4, ..Default::default() }),
        ("node_ptr=0", StubInputs { node_ptr: 0, ..Default::default() }),
        ("fy=0.0", StubInputs { fy: 0.0, ..Default::default() }),
        ("fy=-100.0", StubInputs { fy: -100.0, ..Default::default() }),
        ("fy=NaN", StubInputs { fy: f32::NAN, ..Default::default() }),
        ("v_horizon=0.0", StubInputs { v_horizon: 0.0, ..Default::default() }),
        ("v_horizon=-5.0", StubInputs { v_horizon: -5.0, ..Default::default() }),
        ("v_horizon=NaN", StubInputs { v_horizon: f32::NAN, ..Default::default() }),
    ];
    for (name, inp) in fallback_cases {
        let out = run_stub_direct(inp);
        assert_eq!(out.q, 512, "fallback case `{name}` must emit q=512 (not 0)");
        assert_eq!(out.b0_top6, 0xA8, "fallback case `{name}` must preserve b0[7:2]");
        assert_eq!(out.sp_after, DEFAULT_STACK_TOP, "fallback case `{name}` sp balanced");
    }
}

#[test]
fn test_stub_direct_ambient_lux_saturation_no_daylight_wrap() {
    if !Path::new(PATCH_PATH).exists() {
        return;
    }

    let cases: &[(u32, u8, &str)] = &[
        (0, 0x00, "0 mlux -> 0"),
        (2_700, 0x02, "pitch dark 2.7 lux -> 2 (<5 HCM dark)"),
        (4_096, 0x04, "4.096 lux -> 4 (<5 HCM dark)"),
        (8_800, 0x08, "city streetlight 8.8 lux -> 8 (>=8 HCM city)"),
        (48_000, 0x2E, "48 lux -> 46"),
        (64_511, 0x3E, "62.999 lux -> 62"),
        (64_512, 0x3F, "63.000 lux -> 63"),
        (131_072, 0x3F, "128 lux -> MUST saturate to 63 (not wrap to 0!)"),
        (15_000_000, 0x3F, "bright daylight 15,000 lux -> MUST saturate to 63"),
        (u32::MAX, 0x3F, "u32::MAX -> MUST saturate to 63 (unsigned cmpui)"),
    ];
    for &(mlux, exp_b2, label) in cases {
        let out = run_stub_direct(&StubInputs {
            lux_mlux: mlux,
            ..Default::default()
        });
        assert_eq!(out.b2, exp_b2, "lux saturation failed for {label}");
        assert_eq!(out.b2 & 0xC0, 0, "b2[7:6] must be 0 cleanly for {label}");
    }
}

// --- B) Full 0x250D0 & real Vector COM integration tests ---

/// Boot an emulator through cal-verify + AHB cal load + one AHB tick, then populate real
/// IPMA RAM state (calibrated fy/v_horizon, static AHB target struct, ambient lux, real
/// sig71 validity flag `[0x82C900]`, and real `0x00807C44..0x00807C4B` TX PDU prefill).
fn boot_and_prepare_298_real(
    emu: &mut IpmaEmu,
    sig71_val: u32,
    sig71_valid: u32,
    target_state: u32,
    target_cls: u32,
    y_px: i32,
    lux_mlux: u32,
) {
    assert!(emu.run_cal_verify(&[0u8; 12]).unwrap().passed);
    emu.run_ahb_cal_load(0).unwrap();
    emu.init_ahb_runtime(true, 0.04).unwrap();
    let s = emu.run_ahb_sm_tick(45.0, 2_000_000).unwrap();
    assert_eq!(s.hb_req, 1);

    // Real sig71 validity flag at [0x82C900] = 0, 1, or 3 (NOT a pointer!)
    emu.cpu.mem.write_u32(ram::AHB_SIG71_VAL, sig71_val).unwrap();
    emu.cpu.mem.write_u32(ram::AHB_SIG71_VALID, sig71_valid).unwrap();

    // Real AHB output struct (0x80C860, copied by run_can_tx_298 -> 0x82C88C -> sp+0x60)
    emu.cpu.mem.write_u32(ram::AHB_OUT_DIST, 150.0f32.to_bits()).unwrap();
    emu.cpu.mem.write_u32(ram::AHB_OUT_VALID, target_state).unwrap();
    emu.cpu.mem.write_u32(ram::AHB_OUT_QUAL, target_cls).unwrap();

    // Real static AHB selected-target struct + calibrated camera constants
    if target_cls < 3 {
        let s_addr = ram::AHB_SEL_C3 - target_cls * 0x24;
        emu.cpu.mem.write_u32(s_addr, 0x0080_5100).unwrap(); // non-zero node_ptr (never deref'd)
        emu.cpu.mem.write_u32(s_addr + 0x08, y_px as u32).unwrap();
    }
    emu.cpu.mem.write_u32(ram::CAM_FY_F32, 1167.0f32.to_bits()).unwrap();
    emu.cpu.mem.write_u32(ram::CAM_V_HORIZON_F32, 220.0f32.to_bits()).unwrap();
    emu.cpu.mem.write_u32(ram::CAM_LUX_U32, lux_mlux).unwrap();

    // Prefill real 0x298 TX PDU buffer with non-zero b0[7:2] + canary b3..b7
    emu.cpu
        .mem
        .write_bytes(ram::CAN_298_PDU_BUF, &[0xFC, 0xAA, 0xCC, 0x33, 0x44, 0x55, 0x66, 0x77])
        .unwrap();
}

fn signal_tuples(c: &Can298Summary) -> Vec<(u32, u32, u8)> {
    c.all_signals
        .iter()
        .map(|s| (s.signal_id, s.raw_u32, s.top_byte))
        .collect()
}

#[test]
fn test_patched_exe_298_sig71_validity_flag_0_1_3_no_address_error() {
    if !Path::new(EXE_PATH).exists() || !Path::new(CAL_BIN_PATH).exists() || !Path::new(PATCH_PATH).exists() {
        return;
    }

    // Regression test for Audit Bug #1: [0x82C900] is a 0/1/3 validity flag, NOT a pointer.
    // The old stub dereferenced ldh @(0x5C, [0x82C900]) -> odd 0x5D / 0x5F -> M32R Address Error!
    // Must succeed cleanly for ALL real firmware values {0, 1, 3}.
    for &(sig71_val, sig71_valid) in &[(0u32, 0u32), (1, 1), (1, 3)] {
        let (mut emu_p, report) = IpmaEmu::load_patched_exe(
            Path::new(EXE_PATH),
            Path::new(CAL_BIN_PATH),
            Path::new(PATCH_PATH),
        )
        .unwrap();
        assert!(report.sentinels_ok());
        assert_eq!(report.layer0.old, 0x46C3_AE4E, "stock L0 CRC-32C tail");
        assert_eq!(report.layer1.old, 0x0CBC_60C1, "stock L1 BootNfo CRC-32");
        assert_eq!(emu_p.cpu.mem.read_u32(HOOK_SITE).unwrap(), 0xFEFF_AB2C);

        // Class 2 oncoming at y_px=260 -> q = 316 (0x013C), lux = 8800 mlux -> b2 = 0x08
        boot_and_prepare_298_real(&mut emu_p, sig71_val, sig71_valid, 2, 2, 260, 8_800);
        let c_p = emu_p
            .run_can_tx_298(500_000)
            .unwrap_or_else(|e| panic!("Address Error or fault with [0x82C900]={sig71_valid}: {e}"));

        // Verify REAL 0x298 TX PDU buffer (0x00807C44..0x00807C4B)
        let pdu_p = emu_p.cpu.mem.read_bytes(ram::CAN_298_PDU_BUF, 8).unwrap();
        assert_eq!(
            &pdu_p[0..3],
            &[0xFD, 0x3C, 0x08],
            "[0x82C900]={sig71_valid}: b0:b1 = (0xFC00 | 316) = 0xFD3C, b2 = 0x08"
        );
        assert_eq!(
            &pdu_p[3..8],
            &[0x33, 0x44, 0x55, 0x66, 0x77],
            "b3..b7 must remain untouched by Tier 0 stub"
        );
        assert_eq!(emu_p.cpu.state.r[REG_SP], DEFAULT_STACK_TOP, "sp balanced");

        // Compare against stock EXE with identical inputs: COM signals 70..81 must be 100% identical!
        let mut emu_s = IpmaEmu::load(Path::new(EXE_PATH), Path::new(CAL_BIN_PATH)).unwrap();
        assert_eq!(emu_s.cpu.mem.read_u32(HOOK_SITE).unwrap(), 0x2EEF_28EF);
        boot_and_prepare_298_real(&mut emu_s, sig71_val, sig71_valid, 2, 2, 260, 8_800);
        let c_s = emu_s.run_can_tx_298(500_000).unwrap();

        assert_eq!(
            signal_tuples(&c_p),
            signal_tuples(&c_s),
            "all COM TX signal writes (70-81) must match stock for [0x82C900]={sig71_valid}"
        );
        assert_eq!(c_p.sig70_ahb_req, Some(1));
        assert_eq!(c_p.sig73_qualifier, Some(1), "Class 2 oncoming -> sig 73 = 1");
        assert_eq!(c_p.sig74_target_state, Some(2), "active target -> sig 74 = 2");
        assert_eq!(c_p.sig75_dist_raw_2p5m, Some(60), "150 m / 2.5 m = 60");
    }
}

#[test]
fn test_patched_exe_298_full_unhooked_vector_com_pdu_end_to_end() {
    if !Path::new(TIER0_VBF_PATH).exists() || !Path::new(CAL_BIN_PATH).exists() {
        return;
    }

    // 1. Verify sealed Tier 0 VBF passes 4/4 CRC layers on disk
    let raw_vbf = std::fs::read(TIER0_VBF_PATH).unwrap();
    let vrep = m32r_emu::exe_patch::verify_exe(&raw_vbf, None).unwrap();
    assert!(vrep.all_ok(), "sealed Tier 0 VBF failed 4/4 CRC: {vrep:?}");

    // 2. Load the sealed VBF directly & UNHOOK 0x0002A120 (Com_SendSignal) so the REAL
    //    Vector COM stack (0x00024650 -> 0x000250D0 -> 0x0002A120 -> 0x000285F8 -> 0x0001013C)
    //    bit-packs ALL signals into the REAL 0x00807C44..0x00807C4B TX PDU buffer!
    let mut emu = IpmaEmu::load(Path::new(TIER0_VBF_PATH), Path::new(CAL_BIN_PATH)).unwrap();
    emu.cpu.remove_hook(addr::COM_TX_SIGNAL);

    // Initialize real Vector COM config pointer [0x807E74] = 0x000D5058
    emu.cpu.mem.write_u32(ram::COM_CFG_PTR, addr::COM_CFG_ROM).unwrap();
    // Enable IE bit in PSW so 0x39C40 / 0x39C74 IRQ lock/unlock works cleanly
    emu.cpu.state.set_psw(0x0040);

    // Prepare real RAM state: [0x82C900] = 3 (sig 71 valid, odd!), Class 2 oncoming at y=260,
    // distance 150.0 m (raw 60), dark ambient lux = 2700 mlux -> b2 = 0x02.
    boot_and_prepare_298_real(&mut emu, 1, 3, 2, 2, 260, 2_700);
    // Copy AHB_OUT_R10 -> AHB_PUB_OUT with valid=1 (matching 0x63DA8 -> 0xAF8CC)
    let mut ahb_struct = emu.cpu.mem.read_bytes(ram::AHB_OUT_R10, 52).unwrap();
    ahb_struct[0x30..0x34].copy_from_slice(&1u32.to_be_bytes());
    emu.cpu.mem.write_bytes(ram::AHB_PUB_OUT, &ahb_struct).unwrap();
    // Clear PDU buffer except non-zero b0[7:2] = 0xA8 to verify RMW preservation
    emu.cpu
        .mem
        .write_bytes(ram::CAN_298_PDU_BUF, &[0xA8, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00])
        .unwrap();

    // Invoke REAL Vector COM TX callout 0x00024650(pduId=0, buf=0x00807C44)
    emu.cpu.state.r[REG_SP] = DEFAULT_STACK_TOP;
    emu.cpu
        .call(addr::COM_TX_CALLOUT_298, &[0, ram::CAN_298_PDU_BUF], 500_000)
        .expect("real unhooked 0x24650 -> 0x250D0 -> 0x2A120 -> 0x285F8 -> 0x1013C must succeed");
    assert_eq!(emu.cpu.state.r[0], 1, "0x24650 TX callout must return TRUE (1)");
    assert_eq!(emu.cpu.state.r[REG_SP], DEFAULT_STACK_TOP, "sp balanced");

    let pdu = emu.cpu.mem.read_bytes(ram::CAN_298_PDU_BUF, 8).unwrap();
    // Verify our Tier 0 bytes (b0..b2) in the REAL 0x00807C44..0x00807C46 TX PDU:
    assert_eq!(pdu[0] & 0xFC, 0xA8, "b0[7:2] preserved");
    assert_eq!(u16::from_be_bytes([pdu[0] & 0x03, pdu[1]]), 316, "b0[1:0]:b1 = q = 316");
    assert_eq!(pdu[2], 0x02, "b2 = 0x02 (pitch dark 2700 mlux -> lux6=2, aim_mode=0)");
    // Verify REAL Vector COM bit-packed factory signals in b4, b6, b7:
    assert_eq!((pdu[4] >> 3) & 0x03, 1, "b4[4:3] = sig 70 (AHB req = 1)");
    assert_eq!((pdu[4] >> 7) & 0x01, 1, "b4[7] = sig 71 (from [0x82C8FC]=1, valid [0x82C900]=3)");
    assert_eq!(pdu[6] & 0x03, 2, "b6[1:0] = sig 74 (target state = 2 tracked)");
    assert_eq!((pdu[6] >> 2) & 0x03, 1, "b6[3:2] = sig 73 (target class = 1 oncoming)");
    assert_eq!(pdu[7], 60, "b7 = sig 75 (distance = 150.0 m / 2.5 = 60)");

    // Second frame: switch to NO target (state=1, cls=3) + bright noon daylight (15,000,000 mlux)
    emu.cpu.mem.write_u32(ram::AHB_PUB_OUT_STATE, 1).unwrap();
    emu.cpu.mem.write_u32(ram::AHB_PUB_OUT_CLASS, 3).unwrap();
    emu.cpu.mem.write_u32(ram::CAM_LUX_U32, 15_000_000).unwrap();
    emu.cpu.state.r[REG_SP] = DEFAULT_STACK_TOP;
    emu.cpu
        .call(addr::COM_TX_CALLOUT_298, &[0, ram::CAN_298_PDU_BUF], 500_000)
        .unwrap();
    let pdu2 = emu.cpu.mem.read_bytes(ram::CAN_298_PDU_BUF, 8).unwrap();
    assert_eq!(pdu2[0] & 0xFC, 0xA8, "b0[7:2] still preserved");
    assert_eq!(u16::from_be_bytes([pdu2[0] & 0x03, pdu2[1]]), 512, "no target -> q = 512 (0.00 deg, NOT 0)");
    assert_eq!(pdu2[2], 0x3F, "daylight 15,000,000 mlux -> saturated b2 = 0x3F (63, NO wrap!)");
    assert_eq!(pdu2[6] & 0x03, 1, "b6[1:0] = sig 74 (target state = 1 none)");
    assert_eq!((pdu2[6] >> 2) & 0x03, 2, "b6[3:2] = sig 73 (target class = 2 none)");
}

