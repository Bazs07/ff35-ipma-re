//! 4-layer re-seal tests for the M32R host EXE (`F1FT-14F397-AG`).
//!
//! Stock values (byte-exact, from `docs/architecture/m32r_csf2f0_architecture.md` §2.2):
//! - L0 internal CRC-32C tail @ block 0xE4E30 (flash 0xF4E30): 0x46C3AE4E
//! - L1 BootNfo CRC-32     @ block 0x00224 (flash 0x10224): 0x0CBC60C1
//! - L2 VBF block CRC-16   @ vbf   0xE52E9:                0x564A
//! - L3 VBF file_checksum  @ vbf   0x0049D (ASCII hex):    0xA07D1048

use m32r_emu::exe_patch::{
    apply_exe_patches, compute_layer0, compute_layer1, crc32c, parse_patch_file, parse_vbf_layout,
    reseal_exe_block, reseal_exe_vbf, verify_exe, EXE_FLASH_BASE, EXE_PAYLOAD_LEN, L0_CRC32C_OFF,
    L1_CRC32_OFF, SENTINEL, SENTINEL1_OFF, SENTINEL2_OFF, VBF_BIN_START,
};
use m32r_emu::patch::{crc16_ccitt, crc32_ieee};

const EXE_BIN_PATH: &str =
    concat!(env!("CARGO_MANIFEST_DIR"), "/../../firmware/stock/extracted/F1FT-14F397-AG.block00.0x00010000.bin");
const EXE_VBF_PATH: &str =
    concat!(env!("CARGO_MANIFEST_DIR"), "/../../firmware/stock/F1FT-14F397-AG.VBF");

const STOCK_L0: u32 = 0x46C3AE4E;
const STOCK_L1: u32 = 0x0CBC60C1;
const STOCK_L2: u16 = 0x564A;
const STOCK_L3: u32 = 0xA07D1048;

/// VBF file offsets of the EXE payload / CRC fields (bin_start 0x4A9 + 8-byte block hdr).
const VBF_PAYLOAD_OFF: usize = VBF_BIN_START + 8; // 0x4B1
const VBF_L1_OFF: usize = VBF_PAYLOAD_OFF + L1_CRC32_OFF; // 0x6D5
const VBF_L0_OFF: usize = VBF_PAYLOAD_OFF + L0_CRC32C_OFF; // 0xE52E1
const VBF_L2_OFF: usize = VBF_PAYLOAD_OFF + EXE_PAYLOAD_LEN; // 0xE52E9
const VBF_L3_HEX_OFF: usize = 0x49D;

fn load_stock() -> (Vec<u8>, Vec<u8>) {
    let block = std::fs::read(EXE_BIN_PATH).expect("read EXE bin");
    let vbf = std::fs::read(EXE_VBF_PATH).expect("read EXE vbf");
    (block, vbf)
}

fn be_u32(b: &[u8], off: usize) -> u32 {
    u32::from_be_bytes([b[off], b[off + 1], b[off + 2], b[off + 3]])
}

fn be_u16(b: &[u8], off: usize) -> u16 {
    u16::from_be_bytes([b[off], b[off + 1]])
}

/// Replace the EXE payload inside a VBF copy with `block` and reseal layers 2+3.
/// Returns the new VBF bytes plus the layer 2+3 report of that first reseal.
fn vbf_with_block(orig_vbf: &[u8], block: &[u8]) -> (Vec<u8>, m32r_emu::exe_patch::VbfSealReport) {
    let mut vbf = orig_vbf.to_vec();
    let layout = parse_vbf_layout(&vbf).unwrap();
    let b = layout
        .blocks
        .iter()
        .find(|b| b.addr == EXE_FLASH_BASE)
        .expect("EXE block in VBF");
    assert_eq!(b.len, block.len());
    vbf[b.payload_off..b.payload_off + b.len].copy_from_slice(block);
    let rep = reseal_exe_vbf(&mut vbf).unwrap();
    (vbf, rep)
}

fn diff_offsets(a: &[u8], b: &[u8]) -> Vec<usize> {
    assert_eq!(a.len(), b.len());
    (0..a.len()).filter(|&i| a[i] != b[i]).collect()
}

#[test]
fn crc32c_known_check_vector() {
    // Standard CRC-32C (Castagnoli) check value.
    assert_eq!(crc32c(b"123456789"), 0xE306_9283);
}

#[test]
fn stock_layers_compute_exact_readonly() {
    let (block, vbf) = load_stock();

    // Sizes / layout
    assert_eq!(block.len(), EXE_PAYLOAD_LEN, "EXE block must be 0xE4E38 bytes");
    assert_eq!(vbf.len(), VBF_L2_OFF + 2, "VBF must end right after block CRC16");
    assert_eq!(parse_vbf_layout(&vbf).unwrap().bin_start, VBF_BIN_START);

    // Stored stock bytes in the raw block
    assert_eq!(be_u32(&block, L1_CRC32_OFF), STOCK_L1, "stored L1");
    assert_eq!(be_u32(&block, L0_CRC32C_OFF), STOCK_L0, "stored L0");
    assert_eq!(be_u32(&block, SENTINEL1_OFF), SENTINEL, "sentinel1");
    assert_eq!(be_u32(&block, SENTINEL2_OFF), SENTINEL, "sentinel2");

    // Computed stock values (read-only, before any modification)
    assert_eq!(compute_layer0(&block).unwrap(), STOCK_L0, "computed L0");
    assert_eq!(compute_layer1(&block).unwrap(), STOCK_L1, "computed L1");

    // VBF payload is byte-identical to the extracted block
    let layout = parse_vbf_layout(&vbf).unwrap();
    assert_eq!(layout.blocks.len(), 1, "single-block VBF");
    let blk = &layout.blocks[0];
    assert_eq!(blk.addr, EXE_FLASH_BASE);
    assert_eq!(blk.len, EXE_PAYLOAD_LEN);
    assert_eq!(&vbf[blk.payload_off..blk.payload_off + blk.len], &block[..]);

    // Layer 2: stored + computed CRC-16
    assert_eq!(be_u16(&vbf, VBF_L2_OFF), STOCK_L2, "stored L2");
    assert_eq!(crc16_ccitt(&block), STOCK_L2, "computed L2");

    // Layer 3: stored ASCII hex + computed crc32 over vbf[0x4A9..EOF]
    assert_eq!(&vbf[VBF_L3_HEX_OFF..VBF_L3_HEX_OFF + 8], b"A07D1048", "stored L3 ascii");
    assert_eq!(crc32_ieee(&vbf[VBF_BIN_START..]), STOCK_L3, "computed L3");

    // Full verify report on stock: everything OK, payload matches
    let rep = verify_exe(&vbf, Some(&block)).unwrap();
    assert!(rep.all_ok(), "stock verify must pass: {rep:?}");
    assert_eq!(rep.vbf_payload_matches_exe, Some(true));
    assert_eq!(rep.sentinel1, SENTINEL);
    assert_eq!(rep.sentinel2, SENTINEL);
    assert_eq!(rep.layers_ok(), rep.layers_total());
    assert_eq!(rep.layers_total(), 4);

    // Same but deriving the block from the VBF payload (no --exe)
    let rep2 = verify_exe(&vbf, None).unwrap();
    assert!(rep2.all_ok());
    assert_eq!(rep2.vbf_payload_matches_exe, None);
}

#[test]
fn flip_reseal_changes_all_4_layers_idempotent_and_restores_to_stock() {
    let (mut block, vbf) = load_stock();
    let orig_byte = block[0x1000];

    // --- flip 1 payload byte (flash 0x11000) ---
    block[0x1000] ^= 0xFF;
    assert_ne!(block[0x1000], orig_byte);

    // --- reseal layers 0+1 on the block, then embed into VBF and reseal 2+3 ---
    let rep0 = reseal_exe_block(&mut block).unwrap();
    assert!(rep0.sentinels_ok());
    assert_ne!(rep0.layer0.new, STOCK_L0, "L0 must change");
    assert_ne!(rep0.layer1.new, STOCK_L1, "L1 must change");
    assert_eq!(rep0.layer0.old, STOCK_L0);
    assert_eq!(rep0.layer1.old, STOCK_L1);

    let (mut vbf2, rep2) = vbf_with_block(&vbf, &block);
    assert_eq!(rep2.blocks.len(), 1);
    assert_ne!(rep2.blocks[0].new, STOCK_L2, "L2 must change");
    assert_ne!(rep2.new_file_checksum, STOCK_L3, "L3 must change");
    assert_eq!(rep2.blocks[0].old, STOCK_L2);
    assert_eq!(rep2.old_file_checksum, STOCK_L3);

    // verify: all 4 layers self-consistent after reseal
    let chk = verify_exe(&vbf2, Some(&block)).unwrap();
    assert!(chk.all_ok(), "resealed image must verify: {chk:?}");
    assert_eq!(chk.block_layers[0].computed, rep0.layer0.new);
    assert_eq!(chk.block_layers[1].computed, rep0.layer1.new);
    assert_eq!(chk.vbf_block_layers[0].computed as u16, rep2.blocks[0].new);
    assert_eq!(chk.file_checksum.computed, rep2.new_file_checksum);

    // --- second reseal must be idempotent (same bytes out) ---
    let block_snapshot = block.clone();
    let vbf_snapshot = vbf2.clone();
    let rep0b = reseal_exe_block(&mut block).unwrap();
    assert_eq!(rep0b.layer0.old, rep0b.layer0.new, "L0 idempotent");
    assert_eq!(rep0b.layer1.old, rep0b.layer1.new, "L1 idempotent");
    assert_eq!(block, block_snapshot, "block bytes stable after 2nd reseal");
    let rep2b = reseal_exe_vbf(&mut vbf2).unwrap();
    assert_eq!(rep2b.blocks[0].old, rep2b.blocks[0].new, "L2 idempotent");
    assert_eq!(rep2b.old_file_checksum, rep2b.new_file_checksum, "L3 idempotent");
    assert_eq!(vbf2, vbf_snapshot, "vbf bytes stable after 2nd reseal");

    // --- restore original byte, reseal -> stock values again ---
    block[0x1000] = orig_byte;
    let rep0c = reseal_exe_block(&mut block).unwrap();
    assert_eq!(rep0c.layer0.new, STOCK_L0, "L0 back to stock");
    assert_eq!(rep0c.layer1.new, STOCK_L1, "L1 back to stock");
    let (vbf3, _) = vbf_with_block(&vbf, &block);
    assert_eq!(vbf3, vbf, "restored+resealed VBF must be byte-identical to the original");
    let chk3 = verify_exe(&vbf3, Some(&block)).unwrap();
    assert!(chk3.all_ok());
    assert_eq!(chk3.block_layers[0].stored, STOCK_L0);
    assert_eq!(chk3.block_layers[1].stored, STOCK_L1);
    assert_eq!(chk3.vbf_block_layers[0].stored as u16, STOCK_L2);
    assert_eq!(chk3.file_checksum.stored, STOCK_L3);
}

#[test]
fn reseal_only_touches_crc_fields_and_patched_bytes() {
    let (mut block, vbf) = load_stock();
    let flip_off = 0x1000usize;
    block[flip_off] ^= 0xA5;
    reseal_exe_block(&mut block).unwrap();
    let (vbf2, _) = vbf_with_block(&vbf, &block);

    // Block: only the flipped byte + the two 4-byte CRC fields may differ
    let allowed_block: Vec<usize> = (flip_off..flip_off + 1)
        .chain(L1_CRC32_OFF..L1_CRC32_OFF + 4)
        .chain(L0_CRC32C_OFF..L0_CRC32C_OFF + 4)
        .collect();
    let d_block = diff_offsets(&load_stock().0, &block);
    for off in &d_block {
        assert!(
            allowed_block.contains(off),
            "unexpected block byte change at 0x{off:X}"
        );
    }
    assert!(d_block.contains(&flip_off));
    assert!(d_block.iter().any(|&o| o == L1_CRC32_OFF));
    assert!(d_block.iter().any(|&o| o == L0_CRC32C_OFF));
    // sentinels untouched
    assert_eq!(be_u32(&block, SENTINEL1_OFF), SENTINEL);
    assert_eq!(be_u32(&block, SENTINEL2_OFF), SENTINEL);

    // VBF: only payload flip + L0/L1 mirrors + L2 + L3 ascii hex may differ
    let allowed_vbf: Vec<usize> = (VBF_PAYLOAD_OFF + flip_off..VBF_PAYLOAD_OFF + flip_off + 1)
        .chain(VBF_L1_OFF..VBF_L1_OFF + 4)
        .chain(VBF_L0_OFF..VBF_L0_OFF + 4)
        .chain(VBF_L2_OFF..VBF_L2_OFF + 2)
        .chain(VBF_L3_HEX_OFF..VBF_L3_HEX_OFF + 8)
        .collect();
    let d_vbf = diff_offsets(&vbf, &vbf2);
    assert!(!d_vbf.is_empty());
    for off in &d_vbf {
        assert!(
            allowed_vbf.contains(off),
            "unexpected VBF byte change at 0x{off:X}"
        );
    }
    // every CRC field actually changed (flip guarantees new CRCs differ from stock)
    for &(start, len) in &[
        (VBF_L1_OFF, 4usize),
        (VBF_L0_OFF, 4),
        (VBF_L2_OFF, 2),
        (VBF_L3_HEX_OFF, 8),
    ] {
        assert!(
            d_vbf.iter().any(|&o| o >= start && o < start + len),
            "CRC field at 0x{start:X} should have changed"
        );
    }
}

#[test]
fn patchfile_parse_and_apply_exe_patches() {
    // Parsing: continuous + spaced hex, comments, empty lines
    let text = "# hook patch\n\
                0x1013C 2eef28ef\n\
                \n\
                // spaced bytes\n\
                0x10140 de ad be ef\n";
    let patches = parse_patch_file(text).unwrap();
    assert_eq!(patches.len(), 2);
    assert_eq!(patches[0].0, 0x1013C);
    assert_eq!(patches[0].1, vec![0x2E, 0xEF, 0x28, 0xEF]);
    assert_eq!(patches[1].0, 0x10140);
    assert_eq!(patches[1].1, vec![0xDE, 0xAD, 0xBE, 0xEF]);

    // Parse errors
    assert!(parse_patch_file("0x1013C abc").is_err(), "odd hex digits");
    assert!(parse_patch_file("0x1013C").is_err(), "no bytes");
    assert!(parse_patch_file("zzzz 00").is_err(), "bad addr");

    // Apply to a zeroed block (flash addr -> file offset = addr - 0x10000)
    let mut block = vec![0u8; EXE_PAYLOAD_LEN];
    let n = apply_exe_patches(&mut block, &patches).unwrap();
    assert_eq!(n, 8);
    assert_eq!(&block[0x13C..0x140], &[0x2E, 0xEF, 0x28, 0xEF]);
    assert_eq!(&block[0x140..0x144], &[0xDE, 0xAD, 0xBE, 0xEF]);

    // Bounds errors
    assert!(apply_exe_patches(&mut block, &[(0xFFFF, vec![0x00])]).is_err(), "below base");
    assert!(
        apply_exe_patches(&mut block, &[(EXE_FLASH_BASE + EXE_PAYLOAD_LEN as u32, vec![0x00])])
            .is_err(),
        "past end"
    );
    assert!(
        apply_exe_patches(&mut block, &[(0xF4E34, vec![0u8; 8])]).is_err(),
        "patch at 0xF4E34 + 8 bytes runs past payload end"
    );

    // End-to-end: patch + full 4-layer reseal verifies clean
    let (mut stock_block, stock_vbf) = load_stock();
    let n = apply_exe_patches(&mut stock_block, &patches).unwrap();
    assert_eq!(n, 8);
    reseal_exe_block(&mut stock_block).unwrap();
    let (out_vbf, _) = vbf_with_block(&stock_vbf, &stock_block);
    let rep = verify_exe(&out_vbf, Some(&stock_block)).unwrap();
    assert!(rep.all_ok(), "patched+resealed EXE must verify: {rep:?}");
    assert_ne!(rep.block_layers[0].stored, STOCK_L0);
    assert_ne!(rep.block_layers[1].stored, STOCK_L1);
    assert_ne!(rep.vbf_block_layers[0].stored as u16, STOCK_L2);
    assert_ne!(rep.file_checksum.stored, STOCK_L3);
}
