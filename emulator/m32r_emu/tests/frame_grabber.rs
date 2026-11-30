//! End-to-end M32R CPU + Vector CANdesc + HPI tests for the Focus Mk3.5 IPMA
//! (`F1FT-14F397-AG`) Raw Frame Grabber (`0x35 RequestUpload` + `0x36 TransferData` +
//! `0x37 RequestTransferExit`) and combined Tier 0 + Raw Frame Grabber firmware.

use std::path::Path;

use m32r_emu::cpu::REG_SP;
use m32r_emu::exe_patch::verify_exe;
use m32r_emu::ipma::{bswap32_words, ram, IpmaEmu, DEFAULT_STACK_TOP};
use m32r_emu::mem::HpiDevice;

const STOCK_EXE_BIN: &str =
    concat!(env!("CARGO_MANIFEST_DIR"), "/../../firmware/stock/extracted/F1FT-14F397-AG.block00.0x00010000.bin");
const CAL_BIN_PATH: &str =
    concat!(env!("CARGO_MANIFEST_DIR"), "/../../firmware/stock/extracted/F1FT-14F398-AG.block00.0x00902000.bin");
const FG_PATCH_PATH: &str =
    concat!(env!("CARGO_MANIFEST_DIR"), "/../../firmware/patched/m32r_exe/patches/exe_raw_frame_grabber.patch");
const COMBINED_PATCH_PATH: &str =
    concat!(env!("CARGO_MANIFEST_DIR"), "/../../firmware/patched/m32r_exe/patches/exe_tier0_plus_framegrabber.patch");
const FG_VBF_PATH: &str =
    concat!(env!("CARGO_MANIFEST_DIR"), "/../../firmware/patched/m32r_exe/F1FT-14F397-AG_FRAMEGRABBER.VBF");
const COMBINED_VBF_PATH: &str =
    concat!(env!("CARGO_MANIFEST_DIR"), "/../../firmware/patched/m32r_exe/F1FT-14F397-AG_TIER0_FRAMEGRABBER.VBF");

const SESSION_DEFAULT: u8 = 0x12;
const SESSION_EXTENDED: u8 = 0x42;

fn build_req35(dfi: u8, alfi: u8, addr: u32, size: u32) -> Vec<u8> {
    let mut v = Vec::with_capacity(11);
    v.push(0x35);
    v.push(dfi);
    v.push(alfi);
    v.extend_from_slice(&addr.to_be_bytes());
    v.extend_from_slice(&size.to_be_bytes());
    v
}

/// Plant non-zero canary bytes in CANdesc globals adjacent to the 160-byte shared buffer
/// (`0x808EE6..0x808F85`) so `IpmaEmu::uds_request` detects even a 1-byte buffer overrun.
fn plant_desc_canaries(emu: &mut IpmaEmu) {
    let canaries: &[(u32, u8)] = &[
        (0x0080_8F86, 0xA5),
        (0x0080_8F88, 0x5A),
        (0x0080_8F89, 0xC3),
        (0x0080_8F8D, 0x3C),
        (0x0080_8F8E, 0x96),
        (0x0080_8F8F, 0x69),
        (0x0080_8F90, 0xDE),
        (0x0080_8F91, 0xAD),
        (0x0080_8F92, 0xBE),
        (0x0080_8F93, 0xEF),
        (0x0080_8F94, 0xCA),
        (0x0080_8F95, 0xFE),
        (0x0080_8F96, 0xBA),
        (0x0080_8F97, 0xBE),
    ];
    for &(addr, val) in canaries {
        emu.cpu.mem.write_u8(addr, val).unwrap();
    }
}

fn verify_frame_grabber_on_emu(emu: &mut IpmaEmu) {
    emu.cpu.mem.attach_hpi(HpiDevice::new());
    plant_desc_canaries(emu);

    // ------------------------------------------------------------------
    // 1. Window 1 (DFI=0x01): Full 16,384 B (0x4000) DRI strip @ 0x81983C
    //    106 blocks = 105 x 156 B + 1 x 4 B, in Extended session (0x42)
    // ------------------------------------------------------------------
    let dri_src: Vec<u8> = (0..ram::DRI_STRIP_SIZE)
        .map(|i| ((i.wrapping_mul(73).wrapping_add(19)) ^ (i >> 6)) as u8)
        .collect();
    emu.cpu
        .mem
        .write_bytes(ram::DRI_STRIP_ADDR, &dri_src)
        .unwrap();

    let dri_res = emu
        .uds_upload(
            SESSION_EXTENDED,
            0x01,
            ram::DRI_STRIP_ADDR,
            ram::DRI_STRIP_SIZE as u32,
        )
        .expect("DRI 16 KiB upload failed");
    assert_eq!(dri_res.max_block_len, 0x009E, "maxNumberOfBlockLength = 158");
    assert_eq!(dri_res.blocks, 106, "16384 B = 105*156 + 1*4 = 106 blocks");
    assert_eq!(dri_res.data, dri_src, "DRI strip must match byte-for-byte");

    // Also verify Default session (0x12) works & M32R Flash direct read (0x00010200, 512 B)
    let flash_expected = emu.cpu.mem.read_bytes(0x0001_0200, 512).unwrap();
    let flash_res = emu
        .uds_upload(SESSION_DEFAULT, 0x01, 0x0001_0200, 512)
        .expect("Default-session Flash upload failed");
    assert_eq!(flash_res.blocks, 4, "512 B = 3*156 + 1*44 = 4 blocks");
    assert_eq!(flash_res.data, flash_expected, "Flash read must match byte-for-byte");

    // ------------------------------------------------------------------
    // 2. Window 2 (DFI=0x02): DSP DDR2 frame @ 0x80000E00 (42,000 B = 270 blocks)
    //    Wraps blockSequenceCounter across 0xFF -> 0x00 -> 0x01!
    //    Verifies bswap32 recovers exact DSP LE 10-bit uint16 pixels,
    //    HpiDevice.flush_count == 270, read_words == 10,500, IRQ lock balanced,
    //    and Desc globals 0x808F86..0x808F97 untouched.
    // ------------------------------------------------------------------
    const DSP_DDR2_FRAME: u32 = 0x8000_0E00;
    const DSP_TEST_BYTES: u32 = 42_000; // 269 * 156 + 36 = 42,000 -> 270 blocks (wraps past 0xFF!)
    let mut dsp_le_src = Vec::with_capacity(DSP_TEST_BYTES as usize);
    for px_idx in 0..(DSP_TEST_BYTES as usize / 2) {
        let pixel_10bit: u16 = ((px_idx.wrapping_mul(29).wrapping_add(7)) & 0x03FF) as u16;
        dsp_le_src.extend_from_slice(&pixel_10bit.to_le_bytes());
    }
    emu.cpu
        .mem
        .hpi
        .as_mut()
        .unwrap()
        .write_dsp_bytes(DSP_DDR2_FRAME, &dsp_le_src)
        .unwrap();

    let mut dsp_res = emu
        .uds_upload(SESSION_EXTENDED, 0x02, DSP_DDR2_FRAME, DSP_TEST_BYTES)
        .expect("DSP DDR2 42,000 B upload failed");
    assert_eq!(dsp_res.max_block_len, 0x009E);
    assert_eq!(dsp_res.blocks, 270, "42000 B = 269*156 + 1*36 = 270 blocks");
    // Raw M32R HPI bytes are bswap32 of DSP LE bytes; confirm swap recovers exact LE pixels!
    bswap32_words(&mut dsp_res.data);
    assert_eq!(
        dsp_res.data, dsp_le_src,
        "DSP DDR2 10-bit LE pixels must match byte-for-byte after bswap32"
    );

    {
        let hpi = emu.cpu.mem.hpi.as_ref().unwrap();
        assert_eq!(
            hpi.read_words,
            (DSP_TEST_BYTES / 4) as u64,
            "HPI must read exact 32-bit word count"
        );
        assert_eq!(
            hpi.flush_count, 270,
            "OEM HPI flush (HPIA=0 + fixed read +0x1C) must execute once per block"
        );
    }

    // Also verify DSP L2 SRAM window (0x10800000, 512 B)
    let l2_src: Vec<u8> = (0..512usize)
        .map(|i| ((i.wrapping_mul(11) ^ 0x5A) & 0xFF) as u8)
        .collect();
    emu.cpu
        .mem
        .hpi
        .as_mut()
        .unwrap()
        .write_dsp_bytes(0x1080_0000, &l2_src)
        .unwrap();
    let mut l2_res = emu
        .uds_upload(SESSION_EXTENDED, 0x02, 0x1080_0000, 512)
        .expect("DSP L2 512 B upload failed");
    assert_eq!(l2_res.blocks, 4);
    bswap32_words(&mut l2_res.data);
    assert_eq!(l2_res.data, l2_src, "DSP L2 bytes must match after bswap32");
    assert_eq!(emu.cpu.mem.hpi.as_ref().unwrap().flush_count, 274);
    assert_eq!(emu.cpu.mem.read_u32(ram::IRQ_LOCK_DEPTH).unwrap(), 0);
}

#[test]
fn test_stock_exe_rejects_35_36_37_in_extended_session() {
    if !Path::new(STOCK_EXE_BIN).exists() {
        return;
    }
    let mut emu = IpmaEmu::load_exe(Path::new(STOCK_EXE_BIN)).unwrap();

    let req35 = build_req35(0x01, 0x44, ram::DRI_STRIP_ADDR, 16);
    assert_eq!(
        emu.uds_request(SESSION_EXTENDED, &req35, 100_000).unwrap(),
        vec![0x7F, 0x35, 0x7F],
        "stock EXE must reject 0x35 with NRC 0x7F"
    );
    assert_eq!(
        emu.uds_request(SESSION_EXTENDED, &[0x36, 0x01], 100_000).unwrap(),
        vec![0x7F, 0x36, 0x7F],
        "stock EXE must reject 0x36 in Extended session with NRC 0x7F"
    );
    assert_eq!(
        emu.uds_request(SESSION_EXTENDED, &[0x37], 100_000).unwrap(),
        vec![0x7F, 0x37, 0x7F],
        "stock EXE must reject 0x37 in Extended session with NRC 0x7F"
    );
}

#[test]
fn test_patched_frame_grabber_dri_and_dsp_hpi_standalone() {
    if !Path::new(STOCK_EXE_BIN).exists() || !Path::new(CAL_BIN_PATH).exists() || !Path::new(FG_PATCH_PATH).exists() {
        return;
    }
    let (mut emu, seal) = IpmaEmu::load_patched_exe(
        Path::new(STOCK_EXE_BIN),
        Path::new(CAL_BIN_PATH),
        Path::new(FG_PATCH_PATH),
    )
    .unwrap();
    assert!(seal.sentinels_ok());
    verify_frame_grabber_on_emu(&mut emu);
}

#[test]
fn test_frame_grabber_negative_protocol_cases() {
    if !Path::new(FG_VBF_PATH).exists() {
        return;
    }
    let mut emu = IpmaEmu::load_exe(Path::new(FG_VBF_PATH)).unwrap();
    emu.cpu.mem.attach_hpi(HpiDevice::new());
    plant_desc_canaries(&mut emu);

    // 1. 0x36 / 0x37 while idle -> NRC 0x24 (requestSequenceError)
    assert_eq!(
        emu.uds_request(SESSION_EXTENDED, &[0x36, 0x01], 100_000).unwrap(),
        vec![0x7F, 0x36, 0x24],
        "0x36 before 0x35 must return NRC 0x24"
    );
    assert_eq!(
        emu.uds_request(SESSION_EXTENDED, &[0x37], 100_000).unwrap(),
        vec![0x7F, 0x37, 0x24],
        "0x37 while idle must return NRC 0x24"
    );

    // 2. 0x35 bad length -> NRC 0x13
    assert_eq!(
        emu.uds_request(SESSION_EXTENDED, &[0x35, 0x01, 0x44], 100_000).unwrap(),
        vec![0x7F, 0x35, 0x13],
        "short 0x35 must return NRC 0x13"
    );
    let mut long35 = build_req35(0x01, 0x44, ram::DRI_STRIP_ADDR, 16);
    long35.push(0x00);
    assert_eq!(
        emu.uds_request(SESSION_EXTENDED, &long35, 100_000).unwrap(),
        vec![0x7F, 0x35, 0x13],
        "long 0x35 must return NRC 0x13"
    );

    // 3. 0x35 bad DFI / ALFI / alignment / zero size / wrap / out-of-range -> NRC 0x31
    let bad_35_cases: &[(&str, u8, u8, u32, u32)] = &[
        ("bad DFI 0x00", 0x00, 0x44, 0x0081_983C, 16),
        ("bad DFI 0x03", 0x03, 0x44, 0x0081_983C, 16),
        ("bad ALFI 0x22", 0x01, 0x22, 0x0081_983C, 16),
        ("unaligned addr DFI=1", 0x01, 0x44, 0x0081_983D, 16),
        ("unaligned size DFI=1", 0x01, 0x44, 0x0081_983C, 15),
        ("unaligned addr DFI=2", 0x02, 0x44, 0x8000_0E02, 16),
        ("unaligned size DFI=2", 0x02, 0x44, 0x8000_0E00, 6),
        ("zero size", 0x01, 0x44, 0x0081_983C, 0),
        ("wrap overflow", 0x02, 0x44, 0x81FF_FFFC, 0x8000_0008),
        ("DFI=1 below Flash", 0x01, 0x44, 0x0000_FFFC, 8),
        ("DFI=1 past Flash end", 0x01, 0x44, 0x000F_4E34, 8),
        ("DFI=1 below RAM", 0x01, 0x44, 0x007F_FFFC, 8),
        ("DFI=1 past RAM end", 0x01, 0x44, 0x0082_FFFC, 8),
        ("DFI=1 given DSP addr", 0x01, 0x44, 0x8000_0E00, 16),
        ("DFI=2 given M32R addr", 0x02, 0x44, 0x0081_983C, 16),
        ("DFI=2 below L2", 0x02, 0x44, 0x107F_FFFC, 8),
        ("DFI=2 past L2 end", 0x02, 0x44, 0x1081_FFFC, 8),
        ("DFI=2 below DDR2", 0x02, 0x44, 0x7FFF_FFFC, 8),
        ("DFI=2 past DDR2 end", 0x02, 0x44, 0x81FF_FFFC, 8),
    ];
    for &(label, dfi, alfi, addr, size) in bad_35_cases {
        let req = build_req35(dfi, alfi, addr, size);
        let resp = emu.uds_request(SESSION_EXTENDED, &req, 100_000).unwrap();
        assert_eq!(resp, vec![0x7F, 0x35, 0x31], "case '{label}' must return NRC 0x31");
    }

    // 4. Start valid 8-byte upload -> test 0x36 bad length, wrong seq, completion, extra 0x36, 0x37
    let pat = [0x11u8, 0x22, 0x33, 0x44, 0x55, 0x66, 0x77, 0x88];
    emu.cpu.mem.write_bytes(ram::DRI_STRIP_ADDR, &pat).unwrap();

    let resp35 = emu
        .uds_request(
            SESSION_EXTENDED,
            &build_req35(0x01, 0x44, ram::DRI_STRIP_ADDR, 8),
            100_000,
        )
        .unwrap();
    assert_eq!(resp35, vec![0x75, 0x20, 0x00, 0x9E]);

    // 0x36 bad lengths -> NRC 0x13
    assert_eq!(
        emu.uds_request(SESSION_EXTENDED, &[0x36], 100_000).unwrap(),
        vec![0x7F, 0x36, 0x13],
        "0x36 without BSC must return NRC 0x13"
    );
    assert_eq!(
        emu.uds_request(SESSION_EXTENDED, &[0x36, 0x01, 0xFF], 100_000).unwrap(),
        vec![0x7F, 0x36, 0x13],
        "0x36 with extra byte must return NRC 0x13"
    );

    // 0x36 wrong sequence counter -> NRC 0x73 (state remains at expected_seq=1)
    assert_eq!(
        emu.uds_request(SESSION_EXTENDED, &[0x36, 0x02], 100_000).unwrap(),
        vec![0x7F, 0x36, 0x73],
        "0x36 wrong seq=2 must return NRC 0x73"
    );
    assert_eq!(
        emu.uds_request(SESSION_EXTENDED, &[0x36, 0x00], 100_000).unwrap(),
        vec![0x7F, 0x36, 0x73],
        "0x36 wrong seq=0 must return NRC 0x73"
    );

    // 0x36 with expected seq=1 -> returns all 8 bytes
    let resp36 = emu
        .uds_request(SESSION_EXTENDED, &[0x36, 0x01], 100_000)
        .unwrap();
    assert_eq!(resp36, [vec![0x76, 0x01], pat.to_vec()].concat());

    // 0x36 after transfer complete (remaining == 0) -> NRC 0x24
    assert_eq!(
        emu.uds_request(SESSION_EXTENDED, &[0x36, 0x02], 100_000).unwrap(),
        vec![0x7F, 0x36, 0x24],
        "0x36 after remaining==0 must return NRC 0x24"
    );

    // 0x37 with extra byte -> NRC 0x13 (Desc exactLen=1)
    assert_eq!(
        emu.uds_request(SESSION_EXTENDED, &[0x37, 0x00], 100_000).unwrap(),
        vec![0x7F, 0x37, 0x13],
        "0x37 with extra byte must return NRC 0x13"
    );

    // 0x37 valid -> positive [0x77], then second 0x37 -> NRC 0x24
    assert_eq!(
        emu.uds_request(SESSION_EXTENDED, &[0x37], 100_000).unwrap(),
        vec![0x77]
    );
    assert_eq!(
        emu.uds_request(SESSION_EXTENDED, &[0x37], 100_000).unwrap(),
        vec![0x7F, 0x37, 0x24],
        "second 0x37 after exit must return NRC 0x24"
    );
}

#[test]
fn test_vbfs_4layer_crc_and_combined_tier0_plus_frame_grabber_regression() {
    if !Path::new(FG_VBF_PATH).exists()
        || !Path::new(COMBINED_VBF_PATH).exists()
        || !Path::new(CAL_BIN_PATH).exists()
        || !Path::new(STOCK_EXE_BIN).exists()
        || !Path::new(COMBINED_PATCH_PATH).exists()
    {
        return;
    }

    // 1. Both sealed VBFs on disk must pass 4/4 CRC verification
    for path in [FG_VBF_PATH, COMBINED_VBF_PATH] {
        let raw = std::fs::read(path).unwrap();
        let rep = verify_exe(&raw, None).unwrap();
        assert!(rep.all_ok(), "VBF {path} failed 4-layer verify: {rep:?}");
        assert_eq!(rep.layers_ok(), 4);
        assert_eq!(rep.layers_total(), 4);
    }

    // 2. Load combined VBF + stock calibration -> verify calibration (0xAD1B4),
    //    Tier 0 0x298 hook (0x250D0), AND Raw Frame Grabber (DRI + DSP DDR2) ALL work!
    let mut emu = IpmaEmu::load(Path::new(COMBINED_VBF_PATH), Path::new(CAL_BIN_PATH)).unwrap();
    assert!(emu.run_cal_verify(&[0u8; 12]).unwrap().passed);
    emu.run_ahb_cal_load(0).unwrap();
    emu.init_ahb_runtime(true, 0.04).unwrap();
    let s = emu.run_ahb_sm_tick(45.0, 2_000_000).unwrap();
    assert_eq!(s.hb_req, 1);

    // Tier 0 0x298 hook check with REAL RAM layout:
    //   [0x82C900] = 3 (real sig71 validity flag, odd -> proves ZERO pointer dereference!)
    //   Class 2 oncoming (0x80CC34): y_px=260, v_horizon=220, fy=1167 -> q=316 (0x013C)
    //   ambient lux = 8800 mlux -> b2 = 0x08 (aim_mode=0, lux6=8)
    emu.cpu.mem.write_u32(ram::AHB_SIG71_VAL, 1).unwrap();
    emu.cpu.mem.write_u32(ram::AHB_SIG71_VALID, 3).unwrap();
    emu.cpu.mem.write_u32(ram::AHB_OUT_DIST, 150.0f32.to_bits()).unwrap();
    emu.cpu.mem.write_u32(ram::AHB_OUT_VALID, 2).unwrap(); // state = 2 (active target)
    emu.cpu.mem.write_u32(ram::AHB_OUT_QUAL, 2).unwrap();  // class = 2 (Class 2 oncoming)
    emu.cpu.mem.write_u32(ram::AHB_SEL_C2, 0x0000_0001).unwrap(); // non-zero odd node_ptr (never deref'd)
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
    assert_eq!(c.sig73_qualifier, Some(1));
    assert_eq!(c.sig74_target_state, Some(2));
    assert_eq!(c.sig75_dist_raw_2p5m, Some(60));
    let pdu = emu.cpu.mem.read_bytes(ram::CAN_298_PDU_BUF, 8).unwrap();
    assert_eq!(&pdu[0..3], &[0xFD, 0x3C, 0x08], "Tier 0 0x298 hook real PDU b0..b2");
    assert_eq!(&pdu[3..8], &[0x33, 0x44, 0x55, 0x66, 0x77], "Tier 0 preserves b3..b7");
    assert_eq!(emu.cpu.state.r[REG_SP], DEFAULT_STACK_TOP);

    // Now run the full Raw Frame Grabber suite on the exact same combined emulator instance!
    verify_frame_grabber_on_emu(&mut emu);

    // Also verify applying exe_tier0_plus_framegrabber.patch directly produces the exact same behavior
    let (mut emu2, seal2) = IpmaEmu::load_patched_exe(
        Path::new(STOCK_EXE_BIN),
        Path::new(CAL_BIN_PATH),
        Path::new(COMBINED_PATCH_PATH),
    )
    .unwrap();
    assert!(seal2.sentinels_ok());
    verify_frame_grabber_on_emu(&mut emu2);
}
