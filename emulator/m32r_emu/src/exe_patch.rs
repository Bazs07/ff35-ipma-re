//! Focus Mk3.5 IPMA M32R host EXE (`F1FT-14F397-AG`) 4-layer integrity re-seal.
//!
//! Verified layout (see `docs/architecture/m32r_csf2f0_architecture.md` §2.2):
//! - Raw EXE block: `firmware/stock/extracted/F1FT-14F397-AG.block00.0x00010000.bin`, flash base
//!   `0x0001_0000`, payload length `0xE4E38` (flash `0x10000..0xF4E38`).
//!   File offset = flash addr - `0x10000`.
//! - Layer 0 (internal `~CRC-32C` tail, checked at runtime by `0x840A4..0x840B4`):
//!   reflected Castagnoli CRC-32C (poly `0x82F63B78`, init `0xFFFFFFFF`, final bitwise
//!   NOT) over the two bands `block[0x000..0x224)` + `block[0x228..0xE4E30)` ->
//!   big-endian u32 at block offset `0xE4E30` (flash `0xF4E30`), between the
//!   `0xB0F0FFFF` sentinels at `0xE4E2C` and `0xE4E34`. Stock: `0x46C3AE4E`.
//! - Layer 1 (`BootNfo` CRC-32): zlib crc32 (IEEE reflected, final XOR `0xFFFFFFFF`,
//!   same as [`crate::patch::crc32_ieee`]) over the FULL payload `block[0x000..0xE4E38)`
//!   except the 4 bytes at `0x224..0x228` -> BE u32 at block offset `0x224`
//!   (flash `0x10224`). Computed AFTER layer 0 (it covers the layer-0 tail word).
//!   Stock: `0x0CBC60C1`.
//! - Layer 2 (VBF block CRC-16/CCITT-FALSE, poly `0x1021`, init `0xFFFF`, no final XOR,
//!   same as [`crate::patch::crc16_ccitt`]) over each VBF block payload -> BE u16 right
//!   after the payload. For `F1FT-14F397-AG.VBF` that is VBF file offset `0xE52E9`.
//!   Stock: `0x564A`.
//! - Layer 3 (VBF header `file_checksum`): `crc32_ieee(vbf[bin_start..EOF])` where
//!   `bin_start = 0x4A9` (first binary block header) -> stored as 8 uppercase ASCII hex
//!   chars at VBF file offset `0x49D` (inside `file_checksum = 0x........;`).
//!   Stock: `0xA07D1048`.
//!
//! Re-seal order is always: layer 0 -> layer 1 (on the raw block), then
//! layer 2 -> layer 3 (on the VBF file).

use crate::patch::{crc16_ccitt, crc32_ieee, crc32_raw};

/// Flash base of the M32R host EXE (`F1FT-14F397-AG`).
pub const EXE_FLASH_BASE: u32 = 0x0001_0000;
/// Payload length of the EXE block (flash `0x10000..0xF4E38`).
pub const EXE_PAYLOAD_LEN: usize = 0xE4E38;

/// Layer 1 (`BootNfo` CRC-32) location: block file offset `0x224` (flash `0x10224`).
pub const L1_CRC32_OFF: usize = 0x224;
/// Layer 0 (internal CRC-32C tail) location: block file offset `0xE4E30` (flash `0xF4E30`).
pub const L0_CRC32C_OFF: usize = 0xE4E30;
/// Sentinel words around the layer-0 tail: `B0F0FFFF` at `0xE4E2C` and `0xE4E34`.
pub const SENTINEL: u32 = 0xB0F0_FFFF;
pub const SENTINEL1_OFF: usize = 0xE4E2C;
pub const SENTINEL2_OFF: usize = 0xE4E34;
/// Layer-0 CRC-32C bands: `[0x000..BAND1_END)` + `[BAND2_START..BAND2_END)`.
pub const BAND1_END: usize = 0x224;
pub const BAND2_START: usize = 0x228;
pub const BAND2_END: usize = 0xE4E30;

/// VBF binary section start (first block header) in `F1FT-14F397-AG.VBF`.
pub const VBF_BIN_START: usize = 0x4A9;
/// VBF header `file_checksum` value: 8 ASCII hex chars at this offset (`0x49D`).
pub const VBF_FILE_CHECKSUM_HEX_OFF: usize = 0x49D;

// ---------------------------------------------------------------------------
// CRC primitives
// ---------------------------------------------------------------------------

/// Streaming reflected Castagnoli CRC-32C (poly `0x82F63B78`, init `0xFFFFFFFF`,
/// NO final XOR — the caller applies the bitwise NOT).
fn crc32c_raw(data: &[u8], mut crc: u32) -> u32 {
    for &b in data {
        crc ^= b as u32;
        for _ in 0..8 {
            crc = if crc & 1 != 0 {
                (crc >> 1) ^ 0x82F6_3B78
            } else {
                crc >> 1
            };
        }
    }
    crc
}

/// Reflected Castagnoli CRC-32C (poly `0x82F63B78`, init `0xFFFFFFFF`, final bitwise NOT).
/// Check value: `crc32c(b"123456789") == 0xE3069283`.
pub fn crc32c(data: &[u8]) -> u32 {
    !crc32c_raw(data, 0xFFFF_FFFF)
}

// ---------------------------------------------------------------------------
// Small BE helpers
// ---------------------------------------------------------------------------

fn read_be_u32(buf: &[u8], off: usize) -> u32 {
    u32::from_be_bytes([buf[off], buf[off + 1], buf[off + 2], buf[off + 3]])
}

fn write_be_u32(buf: &mut [u8], off: usize, val: u32) {
    buf[off..off + 4].copy_from_slice(&val.to_be_bytes());
}

fn read_be_u16(buf: &[u8], off: usize) -> u16 {
    u16::from_be_bytes([buf[off], buf[off + 1]])
}

fn write_be_u16(buf: &mut [u8], off: usize, val: u16) {
    buf[off..off + 2].copy_from_slice(&val.to_be_bytes());
}

// ---------------------------------------------------------------------------
// Layer 0 + 1 on the raw EXE block (read-only compute + in-place reseal)
// ---------------------------------------------------------------------------

fn check_block_len(block: &[u8]) -> Result<(), String> {
    if block.len() < EXE_PAYLOAD_LEN {
        return Err(format!(
            "EXE block too small: 0x{:X} bytes (need >= 0x{:X})",
            block.len(),
            EXE_PAYLOAD_LEN
        ));
    }
    Ok(())
}

/// Layer 0: CRC-32C over `block[0x000..0x224)` + `block[0x228..0xE4E30)` (read-only).
pub fn compute_layer0(block: &[u8]) -> Result<u32, String> {
    check_block_len(block)?;
    let c = crc32c_raw(&block[..BAND1_END], 0xFFFF_FFFF);
    let c = crc32c_raw(&block[BAND2_START..BAND2_END], c);
    Ok(!c)
}

/// Layer 1: `BootNfo` CRC-32 (zlib crc32) over the full payload
/// `block[0x000..0xE4E38)` except `block[0x224..0x228)` (read-only).
/// Must be computed AFTER layer 0 was written (it covers the layer-0 tail word).
pub fn compute_layer1(block: &[u8]) -> Result<u32, String> {
    check_block_len(block)?;
    let c = crc32_raw(&block[..L1_CRC32_OFF], 0xFFFF_FFFF);
    let c = crc32_raw(&block[L1_CRC32_OFF + 4..EXE_PAYLOAD_LEN], c);
    Ok(c ^ 0xFFFF_FFFF)
}

/// One sealed layer inside the raw EXE block.
#[derive(Debug, Clone)]
pub struct LayerSeal {
    /// Block file offset of the 4-byte BE field.
    pub off: usize,
    /// Equivalent flash address.
    pub flash_addr: u32,
    pub old: u32,
    pub new: u32,
}

/// Result of [`reseal_exe_block`]: layers 0 + 1 (old -> new) plus sentinel words.
#[derive(Debug, Clone)]
pub struct ExeSealReport {
    /// Layer 0: internal CRC-32C tail at block `0xE4E30` (flash `0xF4E30`).
    pub layer0: LayerSeal,
    /// Layer 1: `BootNfo` CRC-32 at block `0x224` (flash `0x10224`).
    pub layer1: LayerSeal,
    /// Sentinel word at `0xE4E2C` (checked, never modified).
    pub sentinel1: u32,
    /// Sentinel word at `0xE4E34` (checked, never modified).
    pub sentinel2: u32,
}

impl ExeSealReport {
    pub fn sentinels_ok(&self) -> bool {
        self.sentinel1 == SENTINEL && self.sentinel2 == SENTINEL
    }
}

/// Re-seal layers 0 + 1 in-place on a raw EXE block, in the mandatory order:
/// layer 0 (CRC-32C tail) first, then layer 1 (`BootNfo` CRC-32, which covers the
/// freshly written layer-0 word). The `0xB0F0FFFF` sentinels are only checked and
/// reported, never modified.
pub fn reseal_exe_block(block: &mut [u8]) -> Result<ExeSealReport, String> {
    check_block_len(block)?;
    let sentinel1 = read_be_u32(block, SENTINEL1_OFF);
    let sentinel2 = read_be_u32(block, SENTINEL2_OFF);

    // Layer 0
    let old0 = read_be_u32(block, L0_CRC32C_OFF);
    let new0 = compute_layer0(block)?;
    write_be_u32(block, L0_CRC32C_OFF, new0);

    // Layer 1 (covers the layer-0 word just written)
    let old1 = read_be_u32(block, L1_CRC32_OFF);
    let new1 = compute_layer1(block)?;
    write_be_u32(block, L1_CRC32_OFF, new1);

    Ok(ExeSealReport {
        layer0: LayerSeal {
            off: L0_CRC32C_OFF,
            flash_addr: EXE_FLASH_BASE + L0_CRC32C_OFF as u32,
            old: old0,
            new: new0,
        },
        layer1: LayerSeal {
            off: L1_CRC32_OFF,
            flash_addr: EXE_FLASH_BASE + L1_CRC32_OFF as u32,
            old: old1,
            new: new1,
        },
        sentinel1,
        sentinel2,
    })
}

// ---------------------------------------------------------------------------
// VBF layout (offset-aware parse; `crate::vbf::parse_vbf` drops offsets)
// ---------------------------------------------------------------------------

/// One binary block inside a VBF file, with absolute file offsets.
#[derive(Debug, Clone)]
pub struct VbfBlockLayout {
    pub addr: u32,
    pub len: usize,
    /// Absolute file offset of the payload.
    pub payload_off: usize,
    /// Absolute file offset of the trailing CRC-16 (BE u16).
    pub crc16_off: usize,
}

#[derive(Debug, Clone)]
pub struct VbfLayout {
    /// Absolute file offset where the binary section starts (first block header).
    pub bin_start: usize,
    pub blocks: Vec<VbfBlockLayout>,
}

/// Find the end of the VBF ASCII header (first top-level `}` after the first `{`),
/// honoring strings and `//` / `/* */` comments — same scanner as `vbf::parse_vbf`.
fn scan_header_end(raw: &[u8]) -> Result<usize, String> {
    let mut i = 0usize;
    let mut depth = 0i32;
    let mut in_str = false;
    let mut in_line_comment = false;
    let mut in_block_comment = false;
    let mut saw_open = false;

    while i < raw.len() {
        let b = raw[i];
        if in_line_comment {
            if b == b'\n' {
                in_line_comment = false;
            }
            i += 1;
            continue;
        }
        if in_block_comment {
            if b == b'*' && i + 1 < raw.len() && raw[i + 1] == b'/' {
                in_block_comment = false;
                i += 2;
                continue;
            }
            i += 1;
            continue;
        }
        if in_str {
            if b == b'\\' && i + 1 < raw.len() {
                i += 2;
                continue;
            }
            if b == b'"' {
                in_str = false;
            }
            i += 1;
            continue;
        }
        if b == b'/' && i + 1 < raw.len() {
            if raw[i + 1] == b'/' {
                in_line_comment = true;
                i += 2;
                continue;
            }
            if raw[i + 1] == b'*' {
                in_block_comment = true;
                i += 2;
                continue;
            }
        }
        match b {
            b'"' => in_str = true,
            b'{' => {
                depth += 1;
                saw_open = true;
            }
            b'}' => {
                depth -= 1;
                if saw_open && depth == 0 {
                    i += 1;
                    return Ok(i);
                }
            }
            _ => {}
        }
        i += 1;
    }
    Err("invalid VBF header (unbalanced braces)".to_string())
}

/// Absolute file offset where the binary section of a VBF file starts.
pub fn vbf_bin_start(vbf: &[u8]) -> Result<usize, String> {
    scan_header_end(vbf)
}

/// Offset-aware VBF parse: header end + every block with payload/CRC16 offsets.
pub fn parse_vbf_layout(raw: &[u8]) -> Result<VbfLayout, String> {
    let bin_start = scan_header_end(raw)?;
    let mut i = bin_start;
    let mut blocks = Vec::new();
    while i + 8 <= raw.len() {
        let addr = read_be_u32(raw, i);
        let len = read_be_u32(raw, i + 4) as usize;
        i += 8;
        if i + len + 2 > raw.len() {
            return Err(format!(
                "truncated VBF block at addr=0x{addr:08X} len=0x{len:X}"
            ));
        }
        blocks.push(VbfBlockLayout {
            addr,
            len,
            payload_off: i,
            crc16_off: i + len,
        });
        i += len + 2;
    }
    if blocks.is_empty() {
        return Err("no binary blocks found in VBF".to_string());
    }
    Ok(VbfLayout { bin_start, blocks })
}

/// Locate the 8 ASCII hex chars of the `file_checksum = 0x........;` value in the
/// VBF ASCII header and return their absolute file offset.
pub fn locate_file_checksum_hex(raw: &[u8], header_end: usize) -> Result<usize, String> {
    let hdr = std::str::from_utf8(&raw[..header_end])
        .map_err(|e| format!("VBF header not UTF-8: {e}"))?;
    let key_pos = hdr
        .find("file_checksum")
        .ok_or_else(|| "VBF header missing 'file_checksum'".to_string())?;
    let after = &hdr[key_pos..];
    let x_pos = after
        .find("0x")
        .or_else(|| after.find("0X"))
        .ok_or_else(|| "VBF header missing '0x' after file_checksum".to_string())?
        + key_pos;
    let val_off = x_pos + 2;
    if val_off + 8 > header_end {
        return Err("file_checksum value truncated".to_string());
    }
    if !raw[val_off..val_off + 8].iter().all(|b| b.is_ascii_hexdigit()) {
        return Err("file_checksum value is not 8 hex chars".to_string());
    }
    Ok(val_off)
}

fn read_file_checksum_ascii(raw: &[u8], header_end: usize) -> Result<u32, String> {
    let off = locate_file_checksum_hex(raw, header_end)?;
    let s = std::str::from_utf8(&raw[off..off + 8]).map_err(|e| format!("bad hex: {e}"))?;
    u32::from_str_radix(s, 16).map_err(|e| format!("bad file_checksum hex '{s}': {e}"))
}

fn write_file_checksum_ascii(raw: &mut [u8], header_end: usize, val: u32) -> Result<usize, String> {
    let off = locate_file_checksum_hex(raw, header_end)?;
    raw[off..off + 8].copy_from_slice(format!("{val:08X}").as_bytes());
    Ok(off)
}

// ---------------------------------------------------------------------------
// Layers 2 + 3 on the VBF file
// ---------------------------------------------------------------------------

/// One resealed VBF block CRC-16.
#[derive(Debug, Clone)]
pub struct BlockSeal {
    pub addr: u32,
    pub len: usize,
    /// Absolute file offset of the BE u16 CRC-16.
    pub crc16_off: usize,
    pub old: u16,
    pub new: u16,
}

/// Result of [`reseal_exe_vbf`]: layers 2 + 3 (old -> new).
#[derive(Debug, Clone)]
pub struct VbfSealReport {
    pub bin_start: usize,
    /// Layer 2 per block.
    pub blocks: Vec<BlockSeal>,
    /// Absolute file offset of the 8 ASCII hex chars of `file_checksum`.
    pub file_checksum_hex_off: usize,
    /// Layer 3: old / new `file_checksum` value.
    pub old_file_checksum: u32,
    pub new_file_checksum: u32,
}

/// Re-seal layers 2 + 3 in-place on a full VBF file, in the mandatory order:
/// layer 2 (per-block CRC-16/CCITT-FALSE over each payload, written BE right after
/// the payload), then layer 3 (`file_checksum = crc32_ieee(vbf[bin_start..EOF])`,
/// written as 8 uppercase ASCII hex chars in the header). Only these CRC fields are
/// touched; every other byte is preserved.
pub fn reseal_exe_vbf(vbf: &mut [u8]) -> Result<VbfSealReport, String> {
    let layout = parse_vbf_layout(vbf)?;
    let bin_start = layout.bin_start;

    // Layer 2: per-block CRC-16
    let mut blocks = Vec::with_capacity(layout.blocks.len());
    for b in &layout.blocks {
        let old = read_be_u16(vbf, b.crc16_off);
        let new = crc16_ccitt(&vbf[b.payload_off..b.payload_off + b.len]);
        write_be_u16(vbf, b.crc16_off, new);
        blocks.push(BlockSeal {
            addr: b.addr,
            len: b.len,
            crc16_off: b.crc16_off,
            old,
            new,
        });
    }

    // Layer 3: header file_checksum over the whole binary section (now incl. new CRC16s)
    let old_fc = read_file_checksum_ascii(vbf, bin_start)?;
    let new_fc = crc32_ieee(&vbf[bin_start..]);
    let hex_off = write_file_checksum_ascii(vbf, bin_start, new_fc)?;

    Ok(VbfSealReport {
        bin_start,
        blocks,
        file_checksum_hex_off: hex_off,
        old_file_checksum: old_fc,
        new_file_checksum: new_fc,
    })
}

// ---------------------------------------------------------------------------
// Read-only 4-layer verify (used by `verify-exe` and the tests)
// ---------------------------------------------------------------------------

/// One checked layer: stored vs recomputed.
#[derive(Debug, Clone)]
pub struct LayerCheck {
    pub name: String,
    pub stored: u32,
    pub computed: u32,
    pub ok: bool,
}

/// Full 4-layer verification report.
#[derive(Debug, Clone)]
pub struct ExeVerifyReport {
    /// Layers 0 + 1 on the raw EXE block.
    pub block_layers: Vec<LayerCheck>,
    /// Layer 2 per VBF block.
    pub vbf_block_layers: Vec<LayerCheck>,
    /// Layer 3: VBF header `file_checksum`.
    pub file_checksum: LayerCheck,
    /// If an external EXE block was supplied: does it equal the VBF payload?
    pub vbf_payload_matches_exe: Option<bool>,
    pub sentinel1: u32,
    pub sentinel2: u32,
}

impl ExeVerifyReport {
    pub fn all_ok(&self) -> bool {
        self.block_layers.iter().all(|l| l.ok)
            && self.vbf_block_layers.iter().all(|l| l.ok)
            && self.file_checksum.ok
            && self.sentinel1 == SENTINEL
            && self.sentinel2 == SENTINEL
            && self.vbf_payload_matches_exe.unwrap_or(true)
    }

    pub fn layers_total(&self) -> usize {
        self.block_layers.len() + self.vbf_block_layers.len() + 1
    }

    pub fn layers_ok(&self) -> usize {
        self.block_layers.iter().filter(|l| l.ok).count()
            + self.vbf_block_layers.iter().filter(|l| l.ok).count()
            + if self.file_checksum.ok { 1 } else { 0 }
    }
}

/// Recompute all 4 layers read-only and compare with the stored values.
///
/// `exe`: optional raw EXE block (e.g. the extracted `.bin`). If `None`, the VBF's own
/// `0x10000` block payload is used as the EXE block. If `Some`, it is additionally
/// compared byte-for-byte against the VBF payload (`vbf_payload_matches_exe`).
pub fn verify_exe(vbf: &[u8], exe: Option<&[u8]>) -> Result<ExeVerifyReport, String> {
    let layout = parse_vbf_layout(vbf)?;
    let bin_start = layout.bin_start;
    let exe_blk = layout
        .blocks
        .iter()
        .find(|b| b.addr == EXE_FLASH_BASE)
        .ok_or_else(|| format!("VBF has no block at EXE base 0x{EXE_FLASH_BASE:08X}"))?;
    if exe_blk.len < EXE_PAYLOAD_LEN {
        return Err(format!(
            "VBF EXE block too small: 0x{:X} (need >= 0x{:X})",
            exe_blk.len, EXE_PAYLOAD_LEN
        ));
    }
    let vbf_payload = &vbf[exe_blk.payload_off..exe_blk.payload_off + exe_blk.len];

    let (block, payload_matches) = match exe {
        Some(b) => {
            check_block_len(b)?;
            (b, Some(b[..EXE_PAYLOAD_LEN] == vbf_payload[..EXE_PAYLOAD_LEN]))
        }
        None => (vbf_payload, None),
    };

    // Layers 0 + 1
    let l0_computed = compute_layer0(block)?;
    let l0_stored = read_be_u32(block, L0_CRC32C_OFF);
    let l1_computed = compute_layer1(block)?;
    let l1_stored = read_be_u32(block, L1_CRC32_OFF);
    let sentinel1 = read_be_u32(block, SENTINEL1_OFF);
    let sentinel2 = read_be_u32(block, SENTINEL2_OFF);

    let block_layers = vec![
        LayerCheck {
            name: format!(
                "L0 crc32c tail    block[0x{L0_CRC32C_OFF:05X}] (flash 0x{:08X})",
                EXE_FLASH_BASE + L0_CRC32C_OFF as u32
            ),
            stored: l0_stored,
            computed: l0_computed,
            ok: l0_stored == l0_computed,
        },
        LayerCheck {
            name: format!(
                "L1 BootNfo crc32  block[0x{L1_CRC32_OFF:05X}] (flash 0x{:08X})",
                EXE_FLASH_BASE + L1_CRC32_OFF as u32
            ),
            stored: l1_stored,
            computed: l1_computed,
            ok: l1_stored == l1_computed,
        },
    ];

    // Layer 2 (per VBF block)
    let mut vbf_block_layers = Vec::with_capacity(layout.blocks.len());
    for b in &layout.blocks {
        let stored = read_be_u16(vbf, b.crc16_off) as u32;
        let computed = crc16_ccitt(&vbf[b.payload_off..b.payload_off + b.len]) as u32;
        vbf_block_layers.push(LayerCheck {
            name: format!(
                "L2 VBF block crc16 vbf[0x{:05X}] (block 0x{:08X} len 0x{:X})",
                b.crc16_off, b.addr, b.len
            ),
            stored,
            computed,
            ok: stored == computed,
        });
    }

    // Layer 3
    let fc_hex_off = locate_file_checksum_hex(vbf, bin_start)?;
    let fc_stored = read_file_checksum_ascii(vbf, bin_start)?;
    let fc_computed = crc32_ieee(&vbf[bin_start..]);
    let file_checksum = LayerCheck {
        name: format!("L3 VBF file_checksum vbf[0x{fc_hex_off:05X}] = crc32(vbf[0x{bin_start:05X}..EOF])"),
        stored: fc_stored,
        computed: fc_computed,
        ok: fc_stored == fc_computed,
    };

    Ok(ExeVerifyReport {
        block_layers,
        vbf_block_layers,
        file_checksum,
        vbf_payload_matches_exe: payload_matches,
        sentinel1,
        sentinel2,
    })
}

// ---------------------------------------------------------------------------
// Patch application (flash-address based) + PATCHFILE parsing
// ---------------------------------------------------------------------------

/// Apply `(flash_addr, bytes)` patches to a raw EXE block in-place.
/// File offset = flash addr - [`EXE_FLASH_BASE`]. Returns the total number of bytes written.
pub fn apply_exe_patches(block: &mut [u8], patches: &[(u32, Vec<u8>)]) -> Result<usize, String> {
    let mut total = 0usize;
    for &(addr, ref bytes) in patches {
        if bytes.is_empty() {
            continue;
        }
        if addr < EXE_FLASH_BASE {
            return Err(format!(
                "patch addr 0x{addr:08X} is below EXE base 0x{EXE_FLASH_BASE:08X}"
            ));
        }
        let off = (addr - EXE_FLASH_BASE) as usize;
        if off + bytes.len() > block.len() {
            return Err(format!(
                "patch at flash 0x{addr:08X} (file 0x{off:X}, {} bytes) exceeds block len 0x{:X}",
                bytes.len(),
                block.len()
            ));
        }
        block[off..off + bytes.len()].copy_from_slice(bytes);
        total += bytes.len();
    }
    Ok(total)
}

fn parse_addr(s: &str) -> Result<u32, String> {
    let s = s.trim();
    if let Some(hex) = s.strip_prefix("0x").or_else(|| s.strip_prefix("0X")) {
        u32::from_str_radix(hex, 16).map_err(|e| format!("invalid hex addr '{s}': {e}"))
    } else {
        s.parse::<u32>()
            .map_err(|e| format!("invalid addr '{s}': {e}"))
    }
}

/// Parse a PATCHFILE: one patch per line as `"0xCÍM hexbytes"`, e.g.
/// `0x1013C 2eef28ef` (hex bytes may also be space-separated: `2e ef 28 ef`).
/// Empty lines and lines starting with `#` or `//` are ignored.
pub fn parse_patch_file(text: &str) -> Result<Vec<(u32, Vec<u8>)>, String> {
    let mut out = Vec::new();
    for (idx, raw_line) in text.lines().enumerate() {
        let lineno = idx + 1;
        let line = raw_line.trim();
        if line.is_empty() || line.starts_with('#') || line.starts_with("//") {
            continue;
        }
        let mut it = line.split_whitespace();
        let addr_s = it
            .next()
            .ok_or_else(|| format!("line {lineno}: missing address"))?;
        let addr = parse_addr(addr_s).map_err(|e| format!("line {lineno}: {e}"))?;
        let hex: String = it.collect::<Vec<_>>().concat();
        if hex.is_empty() {
            return Err(format!("line {lineno}: no hex bytes after 0x{addr:08X}"));
        }
        if hex.len() % 2 != 0 {
            return Err(format!(
                "line {lineno}: odd number of hex digits ({})",
                hex.len()
            ));
        }
        let mut bytes = Vec::with_capacity(hex.len() / 2);
        for pair in hex.as_bytes().chunks(2) {
            let s = std::str::from_utf8(pair).map_err(|e| format!("line {lineno}: {e}"))?;
            let v = u8::from_str_radix(s, 16)
                .map_err(|e| format!("line {lineno}: invalid hex byte '{s}': {e}"))?;
            bytes.push(v);
        }
        out.push((addr, bytes));
    }
    Ok(out)
}
