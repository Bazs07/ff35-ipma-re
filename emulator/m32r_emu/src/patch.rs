//! Focus Mk3.5 IPMA calibration (`F1FT-14F398-AG`) patcher with exact 2-stage JAMCRC
//! and Ford VBF (CRC16-CCITT + file_checksum CRC32) recalculation.
//!
//! Verified binary layout (`F1FT-14F398-AG`, base `0x0090_2000`, length `0x640D`):
//! - Header `+0x1C`: JAMCRC-32 over `cal[0x00..0x10] || cal[0x28..0x74] || cal[0x74..0x1DC]`
//! - Descriptor table at `cal[0x74..0x1DC]`: 30 entries x 12 bytes `(offset, tag, jamcrc32)`
//! - AHB records: entries 27, 28, 29 (`Rec 27..29`), fixed length `0xC8` (200 bytes):
//!   - Rec 27 (`ahb_rec=0`): offset `0x61B4` (`0x0090_81B4`)
//!   - Rec 28 (`ahb_rec=1`): offset `0x627C` (`0x0090_827C`)
//!   - Rec 29 (`ahb_rec=2`): offset `0x6344` (`0x0090_8344`)
//!
//! Verified `Rec 27..29` field offsets (from `0x000AFD34` & `0x000AFEE0`):
//! - `+0x00` (f32): `V_ON` activation speed (m/s) -> `0x80BCC0` (stock: 11.11 / 13.89 / 11.11)
//! - `+0x04` (f32): `V_OFF` deactivation speed (m/s) -> `0x80BCC4` (stock: 8.61 / 11.67 / 8.61)
//! - `+0x08` (f32): Curve OFF radius (m) -> `0x80C098` (stock: 0.0)
//! - `+0x0C` (f32): Curve ON inhibit radius (m) -> `0x80C09C` (stock: 100.0)
//! - `+0x74, +0x78, +0x80, +0x88` (f32): Profile 1 ("Normal" — ECU default!) recovery timers (stock: 4.0 s)
//! - `+0x90, +0x94, +0x9C, +0xA4` (f32): Profile 2 ("Fast") recovery timers (stock: 3.0 s)
//! - `+0xAC, +0xB0, +0xB8, +0xC0` (f32): Profile 0 ("Slow") recovery timers (stock: 6.0 / 6.0 / 6.0 / 5.0 s)

use crate::mem::CAL_LOAD_ADDR;

pub const DESC_TABLE_OFFSET: usize = 0x74;
pub const DESC_TABLE_COUNT: usize = 30;
pub const DESC_TABLE_LEN: usize = DESC_TABLE_COUNT * 12; // 0x168 bytes
pub const HDR_CRC_OFFSET: usize = 0x1C;
pub const AHB_REC_LEN: usize = 0xC8; // 200 bytes

/// Exact per-record payload lengths verified against stock `F1FT-14F398-AG` & `0x000AD1B4`.
pub const RECORD_LENGTHS: [usize; DESC_TABLE_COUNT] = [
    0x624, 0x624, 0x624, 0x624, 0x624, 0x624, 0x624, 0x624, 0x624, 0x624, 0x624, 0x624, 0x624, // Rec 0..12
    0x35C, // Rec 13
    0x3F8, 0x3F8, 0x3F8, // Rec 14..16
    0x010, 0x010, 0x010, 0x010, 0x010, 0x010, 0x010, 0x010, 0x010, // Rec 17..25
    0x030, // Rec 26
    0x0C8, 0x0C8, 0x0C8, // Rec 27..29 (AHB)
];

/// Standard reflected IEEE 802.3 CRC-32 (poly 0xEDB88320, init 0xFFFFFFFF, final XOR 0xFFFFFFFF).
pub fn crc32_ieee(data: &[u8]) -> u32 {
    crc32_raw(data, 0xFFFF_FFFF) ^ 0xFFFF_FFFF
}

/// JAMCRC-32 used by IPMA `0x000A8C2C` / `0x000A8B30` (init 0xFFFFFFFF, NO final XOR).
pub fn jamcrc32(data: &[u8]) -> u32 {
    crc32_raw(data, 0xFFFF_FFFF)
}

/// Streaming JAMCRC-32 update matching `0x000A8C2C`.
pub fn crc32_raw(data: &[u8], mut crc: u32) -> u32 {
    for &b in data {
        crc ^= b as u32;
        for _ in 0..8 {
            if (crc & 1) != 0 {
                crc = (crc >> 1) ^ 0xEDB8_8320;
            } else {
                crc >>= 1;
            }
        }
    }
    crc
}

/// Ford VBF block checksum: CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF, no final XOR).
pub fn crc16_ccitt(data: &[u8]) -> u16 {
    let mut crc: u16 = 0xFFFF;
    for &b in data {
        crc ^= (b as u16) << 8;
        for _ in 0..8 {
            if (crc & 0x8000) != 0 {
                crc = (crc << 1) ^ 0x1021;
            } else {
                crc <<= 1;
            }
        }
    }
    crc
}

/// Compute the IPMA header `+0x1C` JAMCRC-32 over `cal[0x00..0x10] + cal[0x28..0x74] + cal[0x74..0x1DC]`.
pub fn compute_cal_header_jamcrc(cal: &[u8]) -> Result<u32, String> {
    if cal.len() < DESC_TABLE_OFFSET + DESC_TABLE_LEN {
        return Err(format!("cal buffer too small: 0x{:X} bytes", cal.len()));
    }
    let c = crc32_raw(&cal[0x00..0x10], 0xFFFF_FFFF);
    let c = crc32_raw(&cal[0x28..0x74], c);
    let c = crc32_raw(&cal[DESC_TABLE_OFFSET..DESC_TABLE_OFFSET + DESC_TABLE_LEN], c);
    Ok(c)
}

fn read_be_u32(buf: &[u8], off: usize) -> u32 {
    u32::from_be_bytes([buf[off], buf[off + 1], buf[off + 2], buf[off + 3]])
}

fn write_be_u32(buf: &mut [u8], off: usize, val: u32) {
    buf[off..off + 4].copy_from_slice(&val.to_be_bytes());
}

fn write_be_f32(buf: &mut [u8], off: usize, val: f32) {
    write_be_u32(buf, off, val.to_bits());
}

#[derive(Debug, Clone, Default)]
pub struct AhbPatchSpec {
    /// Which AHB records (0=Rec27, 1=Rec28, 2=Rec29) to patch. Empty => all 3 `[0, 1, 2]`.
    pub ahb_records: Vec<u8>,
    /// New `V_ON` activation speed in km/h (stored as m/s at `Rec+0x00`).
    pub v_on_kmh: Option<f32>,
    /// New `V_OFF` deactivation speed in km/h (stored as m/s at `Rec+0x04`).
    pub v_off_kmh: Option<f32>,
    /// New curve ON inhibit radius in meters (`Rec+0x0C`, stock 100.0 m).
    pub curve_on_radius_m: Option<f32>,
    /// New Profile 1 ("Normal" — ECU default) dark-confirm / recovery time in seconds (`Rec+0x74/+0x78/+0x80/+0x88`, stock 4.0 s).
    pub dark_confirm_s: Option<f32>,
    /// Optional Profile 0 ("Slow") recovery time in seconds (`Rec+0xAC/+0xB0/+0xB8/+0xC0`, stock 6.0/5.0 s).
    pub slow_confirm_s: Option<f32>,
    /// Optional Profile 2 ("Fast") recovery time in seconds (`Rec+0x90/+0x94/+0x9C/+0xA4`, stock 3.0 s).
    pub fast_confirm_s: Option<f32>,
}

#[derive(Debug, Clone)]
pub struct PatchedRecordInfo {
    pub ahb_idx: u8,
    pub desc_entry: usize,
    pub cal_offset: usize,
    pub flash_addr: u32,
    pub old_crc: u32,
    pub new_crc: u32,
    pub v_on_mps: f32,
    pub v_off_mps: f32,
    pub p1_confirm_s: f32,
}

#[derive(Debug, Clone)]
pub struct PatchSummary {
    pub records: Vec<PatchedRecordInfo>,
    pub old_hdr_crc: u32,
    pub new_hdr_crc: u32,
}

/// Apply `spec` in-place to a raw `F1FT-14F398-AG` calibration payload and update BOTH:
/// 1. Per-record JAMCRC in descriptor entries 27..29 (`+8`), and
/// 2. Header `+0x1C` JAMCRC.
pub fn patch_cal_bytes(cal: &mut [u8], spec: &AhbPatchSpec) -> Result<PatchSummary, String> {
    if cal.len() < 0x640D {
        return Err(format!("unexpected cal length 0x{:X} (expected >= 0x640D)", cal.len()));
    }

    if let (Some(on), Some(off)) = (spec.v_on_kmh, spec.v_off_kmh) {
        if off >= on {
            return Err(format!(
                "invalid hysteresis: V_OFF ({off:.1} km/h) must be < V_ON ({on:.1} km/h)"
            ));
        }
    }

    let targets: Vec<u8> = if spec.ahb_records.is_empty() {
        vec![0, 1, 2]
    } else {
        spec.ahb_records.clone()
    };

    let old_hdr_crc = read_be_u32(cal, HDR_CRC_OFFSET);
    let mut patched_records = Vec::new();

    for ahb_idx in targets {
        if ahb_idx > 2 {
            return Err(format!("invalid AHB record index {ahb_idx} (must be 0..=2)"));
        }
        let desc_entry = 27 + (ahb_idx as usize);
        let desc_pos = DESC_TABLE_OFFSET + desc_entry * 12;
        let rec_off = read_be_u32(cal, desc_pos) as usize;
        let old_crc = read_be_u32(cal, desc_pos + 8);

        if rec_off + AHB_REC_LEN > cal.len() {
            return Err(format!(
                "Rec {desc_entry} out of bounds: off=0x{rec_off:X} len=0x{AHB_REC_LEN:X}"
            ));
        }

        if let Some(v_on_kmh) = spec.v_on_kmh {
            write_be_f32(cal, rec_off + 0x00, v_on_kmh / 3.6);
        }
        if let Some(v_off_kmh) = spec.v_off_kmh {
            write_be_f32(cal, rec_off + 0x04, v_off_kmh / 3.6);
        }
        if let Some(r_m) = spec.curve_on_radius_m {
            write_be_f32(cal, rec_off + 0x0C, r_m);
        }
        if let Some(t_s) = spec.dark_confirm_s {
            for &off in &[0x74usize, 0x78, 0x80, 0x88] {
                write_be_f32(cal, rec_off + off, t_s);
            }
        }
        if let Some(t_s) = spec.slow_confirm_s {
            for &off in &[0xACusize, 0xB0, 0xB8, 0xC0] {
                write_be_f32(cal, rec_off + off, t_s);
            }
        }
        if let Some(t_s) = spec.fast_confirm_s {
            for &off in &[0x90usize, 0x94, 0x9C, 0xA4] {
                write_be_f32(cal, rec_off + off, t_s);
            }
        }

        // Verify hysteresis after patching even if only one of V_ON/V_OFF was specified.
        let v_on_mps = f32::from_bits(read_be_u32(cal, rec_off + 0x00));
        let v_off_mps = f32::from_bits(read_be_u32(cal, rec_off + 0x04));
        if v_off_mps >= v_on_mps {
            return Err(format!(
                "Rec {desc_entry}: resulting V_OFF ({:.1} km/h) >= V_ON ({:.1} km/h)",
                v_off_mps * 3.6,
                v_on_mps * 3.6
            ));
        }
        let p1_confirm_s = f32::from_bits(read_be_u32(cal, rec_off + 0x80));

        // Recompute Stage 1 per-record JAMCRC over the 200-byte record
        let new_crc = jamcrc32(&cal[rec_off..rec_off + AHB_REC_LEN]);
        write_be_u32(cal, desc_pos + 8, new_crc);

        patched_records.push(PatchedRecordInfo {
            ahb_idx,
            desc_entry,
            cal_offset: rec_off,
            flash_addr: CAL_LOAD_ADDR + (rec_off as u32),
            old_crc,
            new_crc,
            v_on_mps,
            v_off_mps,
            p1_confirm_s,
        });
    }

    // Recompute Stage 2 header `+0x1C` JAMCRC
    let new_hdr_crc = compute_cal_header_jamcrc(cal)?;
    write_be_u32(cal, HDR_CRC_OFFSET, new_hdr_crc);

    Ok(PatchSummary {
        records: patched_records,
        old_hdr_crc,
        new_hdr_crc,
    })
}

#[derive(Debug, Clone)]
pub struct FixCrcSummary {
    pub updated_records: Vec<(usize, u32, u32)>,
    pub old_hdr_crc: u32,
    pub new_hdr_crc: u32,
}

/// Recompute ALL 30 descriptor-table per-record JAMCRC-32 entries and the header `+0x1C` JAMCRC-32.
/// Useful for repairing any externally edited calibration (such as `LKA20..50.VBF`) so it passes
/// the real M32R `0x000AD1B4` runtime verifier across every possible variant index.
pub fn recompute_all_jamcrcs(cal: &mut [u8]) -> Result<FixCrcSummary, String> {
    if cal.len() < 0x640D {
        return Err(format!("unexpected cal length 0x{:X} (expected >= 0x640D)", cal.len()));
    }
    let old_hdr_crc = read_be_u32(cal, HDR_CRC_OFFSET);
    let mut updated_records = Vec::new();

    for (r, &len) in RECORD_LENGTHS.iter().enumerate() {
        let desc_pos = DESC_TABLE_OFFSET + r * 12;
        let rec_off = read_be_u32(cal, desc_pos) as usize;
        let old_crc = read_be_u32(cal, desc_pos + 8);
        if rec_off + len > cal.len() {
            return Err(format!(
                "Rec {r} out of bounds: off=0x{rec_off:X} len=0x{len:X}"
            ));
        }
        let new_crc = jamcrc32(&cal[rec_off..rec_off + len]);
        if new_crc != old_crc {
            write_be_u32(cal, desc_pos + 8, new_crc);
            updated_records.push((r, old_crc, new_crc));
        }
    }

    let new_hdr_crc = compute_cal_header_jamcrc(cal)?;
    write_be_u32(cal, HDR_CRC_OFFSET, new_hdr_crc);

    Ok(FixCrcSummary {
        updated_records,
        old_hdr_crc,
        new_hdr_crc,
    })
}

/// Rebuild a single-block Ford `.VBF` file with updated payload, recomputed block CRC16-CCITT,
/// and updated `file_checksum = 0xXXXXXXXX;` in the ASCII header.
pub fn rebuild_vbf(orig_vbf: &[u8], new_payload: &[u8]) -> Result<(Vec<u8>, u16, u32), String> {
    // Locate exact end of ASCII header
    let mut i = 0usize;
    let mut depth = 0i32;
    let mut in_str = false;
    let mut in_line_comment = false;
    let mut in_block_comment = false;
    let mut saw_open = false;

    while i < orig_vbf.len() {
        let b = orig_vbf[i];
        if in_line_comment {
            if b == b'\n' {
                in_line_comment = false;
            }
            i += 1;
            continue;
        }
        if in_block_comment {
            if b == b'*' && i + 1 < orig_vbf.len() && orig_vbf[i + 1] == b'/' {
                in_block_comment = false;
                i += 2;
                continue;
            }
            i += 1;
            continue;
        }
        if in_str {
            if b == b'\\' && i + 1 < orig_vbf.len() {
                i += 2;
                continue;
            }
            if b == b'"' {
                in_str = false;
            }
            i += 1;
            continue;
        }
        if b == b'/' && i + 1 < orig_vbf.len() {
            if orig_vbf[i + 1] == b'/' {
                in_line_comment = true;
                i += 2;
                continue;
            }
            if orig_vbf[i + 1] == b'*' {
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
                    break;
                }
            }
            _ => {}
        }
        i += 1;
    }

    if !saw_open || depth != 0 || i + 10 > orig_vbf.len() {
        return Err("invalid VBF structure".to_string());
    }

    let orig_hdr = std::str::from_utf8(&orig_vbf[..i])
        .map_err(|e| format!("VBF header not UTF-8: {e}"))?;
    let block_addr = u32::from_be_bytes([
        orig_vbf[i],
        orig_vbf[i + 1],
        orig_vbf[i + 2],
        orig_vbf[i + 3],
    ]);

    // Build new binary section: addr (4B BE) + len (4B BE) + payload + crc16 (2B BE)
    let block_crc16 = crc16_ccitt(new_payload);
    let mut bin_sec = Vec::with_capacity(8 + new_payload.len() + 2);
    bin_sec.extend_from_slice(&block_addr.to_be_bytes());
    bin_sec.extend_from_slice(&(new_payload.len() as u32).to_be_bytes());
    bin_sec.extend_from_slice(new_payload);
    bin_sec.extend_from_slice(&block_crc16.to_be_bytes());

    let file_crc32 = crc32_ieee(&bin_sec);

    // Replace `file_checksum = 0xXXXXXXXX;` in header while preserving exact whitespace/newlines
    let key = "file_checksum";
    let key_pos = orig_hdr
        .find(key)
        .ok_or_else(|| "VBF header missing 'file_checksum'".to_string())?;
    let hex_pos = orig_hdr[key_pos..]
        .find("0x")
        .or_else(|| orig_hdr[key_pos..].find("0X"))
        .ok_or_else(|| "VBF header missing '0x' after file_checksum".to_string())?
        + key_pos;
    let semi_pos = orig_hdr[hex_pos..]
        .find(';')
        .ok_or_else(|| "VBF header missing ';' after file_checksum".to_string())?
        + hex_pos;

    let mut new_hdr = String::with_capacity(orig_hdr.len() + 4);
    new_hdr.push_str(&orig_hdr[..hex_pos]);
    new_hdr.push_str(&format!("0x{file_crc32:08X}"));
    new_hdr.push_str(&orig_hdr[semi_pos..]);

    let mut out = Vec::with_capacity(new_hdr.len() + bin_sec.len());
    out.extend_from_slice(new_hdr.as_bytes());
    out.extend_from_slice(&bin_sec);
    Ok((out, block_crc16, file_crc32))
}
