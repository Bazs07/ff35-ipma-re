//! Milestone 2: Real M32R Bayer 5x5 light-point detector (`0x72B60 -> 0x73828`)
//! and blob/color classifier (`0x72BB8 -> 0x742D4`) running on synthetic night scenes.
//!
//! Verified firmware details (`F1FT-14F397-AG`):
//! - Image width: `0x2E4` = 740 pixels, 8-bit raw Bayer CFA, 21-row circular ring buffer (`15,540` B).
//! - `0x00064078`: Unpacks all 20 vision & AHB parameter tables from `0x000EB27C` + `Rec 27..29`
//!   into RAM (`0x80BD10`, `0x80BD24`, `0x80BCC0`, `0x80C080`, `0x80B968`, `0x80BCA2`, ...).
//! - `0x00072B60`: Per-row light-point entry (initializes Red/Green LUT `0x81099C[256]` via `0x7368C`
//!   and ambient zone splits via `0x72A00` on row 0, then calls `0x73828`).
//! - `0x00073828`: 2D same-Bayer-channel (`±2` px, `±2` rows) local-maximum detector + 5x5 diamond
//!   13-pixel patch extractor into `0x80E674[0..500]` (18 bytes/peak, count at `0x80CD1C`).
//!   Accepts BOTH bright headlights (`p > *0x80CD5D`) AND dimmer red taillights (`avg(4 green) < LUT[R]`).
//! - `0x00072BB8 -> 0x000742D4`: Clusters peaks into 20-byte light-spot objects at `*0x80CD58`
//!   (count at `0x80CD5C`), computing centroid `(x, y)`, peak, cluster bbox/area, and red/white ratio.

use crate::cpu::{CpuError, HookAction, REG_SP};
use crate::ipma::{addr as ipma_addr, ram as ipma_ram, IpmaEmu, DEFAULT_STACK_TOP, FLASH_DEFAULT_TABLE_PTR};

pub const FRAME_WIDTH: usize = 740; // 0x2E4 bytes/row
pub const RING_ROWS: usize = 21;
pub const RING_SIZE: usize = FRAME_WIDTH * RING_ROWS; // 15,540 B = 0x3CB4

// Dedicated RAM scratch regions inside 512 KiB RAM (`0x0080_0000..0x0088_0000`)
pub const VISION_RING_BUF: u32 = 0x0084_0000;      // 16 KiB (0x840000..0x843CB4)
pub const VISION_OUT_SPOTS: u32 = 0x0085_0000;     // 16 KiB (0x2B7C output spots + scratch @ +0x1400/+0x23A8)
pub const VISION_FRAME_DESC: u32 = 0x0086_0000;    // 32 B frame descriptor for 0x72B60
pub const VISION_OUT_DESC: u32 = 0x0086_0040;      // 32 B output descriptor for 0x72BB8
pub const VISION_CAM_HDR: u32 = 0x0086_0100;       // 256 B camera geometry header (*0x80C930)

pub mod vaddr {
    pub const ROW_DETECTOR_ENTRY: u32 = 0x0007_2B60;
    pub const BLOB_BUILDER_ENTRY: u32 = 0x0007_2BB8;
    pub const LUT_BOUNDS_INIT: u32 = 0x0007_2C68;
    pub const TONE_CURVE_INIT: u32 = 0x0007_31C8;
    pub const PROFILER_STOPWATCH: u32 = 0x000A_8C74;
    pub const EVENT_IPC_LOG: u32 = 0x0008_3088;
}

pub mod vram {
    pub const DET_INIT_FLAG: u32 = 0x0080_4E9C;
    pub const TONE_CURVE_TBL: u32 = 0x0080_4EA0;
    pub const TONE_CURVE_CNT: u32 = 0x0080_5081;
    pub const BORDER_DOUBLE: u32 = 0x0080_5084;
    pub const BAYER_PATTERN: u32 = 0x0080_B968;
    pub const FRAME_HEIGHT_U16: u32 = 0x0080_BCA2;
    pub const PEAK_THRESH_U8: u32 = 0x0080_BD10;
    pub const SAT_THRESH_U8: u32 = 0x0080_BD11;
    pub const PEAK_COUNT_U16: u32 = 0x0080_CD1C;
    pub const AMBIENT_TOP_SUM: u32 = 0x0080_CD2C;
    pub const AMBIENT_MID_SUM: u32 = 0x0080_CD30;
    pub const AMBIENT_BOT_SUM: u32 = 0x0080_CD34;
    pub const SPOT_OUT_PTR: u32 = 0x0080_CD58;
    pub const SPOT_COUNT_U8: u32 = 0x0080_CD5C;
    pub const LUT_R_MIN_U32: u32 = 0x0080_E65C;
    pub const LUT_R_MAX_U32: u32 = 0x0080_E660;
    pub const LUT_G_MIN_U32: u32 = 0x0080_E664;
    pub const LUT_G_MAX_U32: u32 = 0x0080_E668;
    pub const LUT_B_MIN_U32: u32 = 0x0080_E66C;
    pub const LUT_B_MAX_U32: u32 = 0x0080_E670;
    pub const PEAK_ARRAY_18B: u32 = 0x0080_E674;
    pub const RG_LUT_256B: u32 = 0x0081_099C;
}

/// Synthetic 8-bit raw Bayer camera frame (`740 x height`).
#[derive(Clone)]
pub struct SyntheticBayerFrame {
    pub width: usize,
    pub height: usize,
    /// Bayer red-pixel parity `(r_row_mod2, r_col_mod2)` matching firmware `0x80CD14` / `0x80CD18`.
    pub red_row_parity: usize,
    pub red_col_parity: usize,
    pub pixels: Vec<u8>,
}

impl SyntheticBayerFrame {
    pub fn new_dark(height: usize, bg_luma: u8, red_row_parity: usize, red_col_parity: usize) -> Self {
        Self {
            width: FRAME_WIDTH,
            height,
            red_row_parity: red_row_parity & 1,
            red_col_parity: red_col_parity & 1,
            pixels: vec![bg_luma; FRAME_WIDTH * height],
        }
    }

    /// Paint a smooth Gaussian RGB light source directly onto the raw Bayer CFA mosaic.
    pub fn add_light(
        &mut self,
        cx: f32,
        cy: f32,
        sigma_px: f32,
        r_peak: f32,
        g_peak: f32,
        b_peak: f32,
    ) {
        let rad = (sigma_px * 3.5).ceil() as isize;
        let x0 = ((cx as isize) - rad).max(0) as usize;
        let x1 = ((cx as isize) + rad).min((self.width as isize) - 1) as usize;
        let y0 = ((cy as isize) - rad).max(0) as usize;
        let y1 = ((cy as isize) + rad).min((self.height as isize) - 1) as usize;
        let inv2s2 = 1.0 / (2.0 * sigma_px * sigma_px);

        for y in y0..=y1 {
            let dy = (y as f32) - cy;
            let row_off = y * self.width;
            for x in x0..=x1 {
                let dx = (x as f32) - cx;
                let w = (-(dx * dx + dy * dy) * inv2s2).exp();
                let is_r_row = (y & 1) == self.red_row_parity;
                let is_r_col = (x & 1) == self.red_col_parity;
                let chan_peak = match (is_r_row, is_r_col) {
                    (true, true) => r_peak,   // R
                    (false, false) => b_peak, // B
                    _ => g_peak,              // Gr / Gb
                };
                let add = (chan_peak * w).round();
                let cur = self.pixels[row_off + x] as f32;
                self.pixels[row_off + x] = (cur + add).clamp(0.0, 255.0) as u8;
            }
        }
    }

    /// Build a standard night test scene:
    /// - Oncoming vehicle headlights (bright white pair near horizon)
    /// - Preceding vehicle taillights (dimmer pure-red pair right of center)
    /// - Overhead streetlights (warm white spots in upper sky)
    pub fn night_demo_scene(red_row_parity: usize, red_col_parity: usize) -> Self {
        let mut f = Self::new_dark(320, 6, red_row_parity, red_col_parity);
        // Oncoming vehicle headlights (left lane, bright white)
        f.add_light(250.0, 170.0, 2.2, 245.0, 240.0, 235.0);
        f.add_light(282.0, 170.0, 2.2, 245.0, 240.0, 235.0);
        // Preceding vehicle taillights (center-right lane, pure red — tests Red/Green LUT!)
        f.add_light(420.0, 196.0, 2.0, 195.0, 22.0, 18.0);
        f.add_light(448.0, 196.0, 2.0, 195.0, 22.0, 18.0);
        // Overhead streetlights (upper region)
        f.add_light(140.0, 56.0, 2.5, 235.0, 210.0, 150.0);
        f.add_light(590.0, 64.0, 2.5, 235.0, 210.0, 150.0);
        f
    }
}

#[derive(Debug, Clone)]
pub struct DetectedPeak {
    pub x: u16,
    pub y: u16,
    pub center: u8,
    pub green_avg: u8,
}

/// Verified 20-byte output spot record emitted by `0x000742D4` into `*0x80CD58`:
/// - `+0x00 (u16)`: subpixel-corrected centroid `x`
/// - `+0x02 (u16)`: subpixel-corrected centroid `y`
/// - `+0x04 (u16)`: `radius_x100` (`round(100 * 0.5 * (sqrt(I/cx) + sqrt(I/cy)))`)
/// - `+0x06 (u8)`:  `intensity` (`(r + g + b) / 3` of peak cluster winner)
/// - `+0x07 (u8)`:  `r` (demosaiced + `0xE0938` LUT-inverted Red, 0..255)
/// - `+0x08 (u8)`:  `g` (demosaiced + `0xE0938` LUT-inverted Green, 0..255)
/// - `+0x09 (u8)`:  `b` (demosaiced + `0xE0938` LUT-inverted Blue, 0..255)
/// - `+0x0A..+0x0B`: flags (0)
/// - `+0x10 (u32)`: `raw_peak_ptr` (pointer into `0x80E674` 18-byte raw Bayer peak table)
#[derive(Debug, Clone)]
pub struct DetectedSpot {
    pub x: u16,
    pub y: u16,
    pub radius_x100: u16,
    pub intensity: u8,
    pub r: u8,
    pub g: u8,
    pub b: u8,
    pub raw_peak_ptr: u32,
}

impl DetectedSpot {
    /// Ratio of firmware-demosaiced Red to Green (`r / max(g, 1)`).
    pub fn red_to_green(&self) -> f32 {
        (self.r as f32) / (self.g.max(1) as f32)
    }

    /// Human-readable classification hint based on M32R-computed RGB + vertical position.
    pub fn class_hint(&self) -> &'static str {
        if self.r >= 50 && self.red_to_green() >= 2.0 && (self.r as i32 - self.g as i32) >= 35 {
            "RED (taillight)"
        } else if self.y < 100 {
            "UPPER (streetlight)"
        } else {
            "WHITE (headlight)"
        }
    }
}

#[derive(Debug, Clone)]
pub struct VisionRunReport {
    pub width: usize,
    pub height: usize,
    pub bayer_pattern_cfg: u8,
    pub red_row_parity: usize,
    pub red_col_parity: usize,
    pub peak_thresh: u8,
    pub sat_thresh: u8,
    pub tone_curve_points: u8,
    pub lut_bounds: [(u32, u32); 3],
    pub rg_lut_samples: [(u8, u8); 4],
    pub raw_peak_count: u16,
    pub raw_peaks: Vec<DetectedPeak>,
    pub merged_spots: Vec<DetectedSpot>,
    pub ambient_sums: [u32; 3],
    pub total_packets: u64,
    pub total_insns: u64,
}

/// Initialize full M32R vision + AHB parameters via real firmware routines:
/// 1. `0x00064078()`: Unpacks all 20 vision + AHB cal structs from `0xEB27C` + `Rec 27..29`.
/// 2. `0x00072C68()`: Scans flash LUT `0x000E0938` to compute exact R/G/B binary-search bounds (`0x80E65C..0x80E670`).
/// 3. `0x000731C8()`: Builds the factory camera tone curve table at `0x804EA0` (`count` at `0x805081`).
pub fn init_vision_pipeline(emu: &mut IpmaEmu, frame_height: usize) -> Result<(usize, usize), CpuError> {
    let map_e = |err| CpuError::Memory { pc: 0, err };

    // Hook profiler stopwatch (0xA8C74) and IPC event log (0x83088) as clean no-ops
    emu.cpu.add_hook(vaddr::PROFILER_STOPWATCH, |st, _mem| {
        st.r[0] = 0;
        Ok(HookAction::ReturnToLr)
    });
    emu.cpu.add_hook(vaddr::EVENT_IPC_LOG, |st, _mem| {
        st.r[0] = 0;
        Ok(HookAction::ReturnToLr)
    });

    // 1. Run real firmware 0x00064078 (unpacks all 20 vision + AHB cal structs from 0xEB27C + Rec 27..29)
    emu.cpu
        .mem
        .write_u32(ipma_ram::DEFAULT_TABLE_PTR, FLASH_DEFAULT_TABLE_PTR)
        .map_err(map_e)?;
    emu.cpu.state.r[REG_SP] = DEFAULT_STACK_TOP;
    emu.cpu.call(ipma_addr::AHB_CAL_INIT_ALL, &[], 2_000_000)?;

    // 2. Run real firmware 0x00072C68 (initializes 0xE0938 LUT binary-search bounds @ 0x80E65C..0x80E670)
    emu.cpu.state.r[REG_SP] = DEFAULT_STACK_TOP;
    emu.cpu.call(vaddr::LUT_BOUNDS_INIT, &[], 2_000_000)?;

    // 3. Configure linear 2-point camera sensor response curve at 0x804EA0:
    //    Each 16-byte entry is `(irradiance_x, R_8bit, G_8bit, B_8bit)` (in HW read from sensor via 0xB4A10).
    //    `0x7368C` interpolates `(R -> X * (*0x80BD1C) -> G_max)` to populate the 256-byte Red/Green LUT at `0x81099C`.
    emu.cpu.mem.write_u8(vram::TONE_CURVE_CNT, 2).map_err(map_e)?;
    for off in [0x00u32, 0x04, 0x08, 0x0C] {
        emu.cpu.mem.write_f32(vram::TONE_CURVE_TBL + off, 0.0).map_err(map_e)?;
        emu.cpu.mem.write_f32(vram::TONE_CURVE_TBL + 0x10 + off, 255.0).map_err(map_e)?;
    }

    // Reset one-time vision init flag so 0x72B60 runs 0x7368C (builds 256-entry Red/Green LUT @ 0x81099C)
    emu.cpu.mem.write_u32(vram::DET_INIT_FLAG, 0).map_err(map_e)?;

    // Configure camera geometry header at VISION_CAM_HDR and point 0x80C930 to it
    emu.cpu.mem.write_bytes(VISION_CAM_HDR, &[0u8; 256]).map_err(map_e)?;
    emu.cpu.mem.write_u16(VISION_CAM_HDR + 0x54, 0).map_err(map_e)?;
    emu.cpu.mem.write_u16(VISION_CAM_HDR + 0x5A, 0).map_err(map_e)?;
    emu.cpu
        .mem
        .write_u16(VISION_CAM_HDR + 0x5C, frame_height as u16)
        .map_err(map_e)?;
    emu.cpu
        .mem
        .write_u32(ipma_ram::AHB_CAM_HDR_PTR, VISION_CAM_HDR)
        .map_err(map_e)?;

    // Configure frame height & scan margin (`0x805084 = 4` -> 2-row border for 5x5 diamond)
    emu.cpu
        .mem
        .write_u16(vram::FRAME_HEIGHT_U16, frame_height as u16)
        .map_err(map_e)?;
    emu.cpu.mem.write_u32(vram::BORDER_DOUBLE, 4).map_err(map_e)?;
    // Ensure AHB night mode active (0x80CDD5=0, 0x80CBEC=0) so 0x73828 does not early-exit
    emu.cpu.mem.write_u8(0x0080_CDD5, 0).map_err(map_e)?;
    emu.cpu.mem.write_u32(0x0080_CBEC, 0).map_err(map_e)?;

    // Exact Bayer Red parity per `0x737A8..0x7380C` and `0x7390C..0x73938` (with x0=0, y0=0):
    //   `0x80CD14 = pat`: `cmp r2, #2` -> C = (pat < 2); row runs iff `(y-2)%2 != C`
    //   => pat in {0, 1} -> C=1 -> processes EVEN rows (y%2 == 0)
    //   => pat in {2, 3} -> C=0 -> processes ODD  rows (y%2 == 1)
    //   `0x80CD18 = (pat % 2) + 2` -> red_col_parity = pat & 1!
    let pat = emu.cpu.mem.read_u8(vram::BAYER_PATTERN).map_err(map_e)?;
    let red_row_parity = if pat < 2 { 0 } else { 1 };
    let red_col_parity = (pat & 1) as usize;
    Ok((red_row_parity, red_col_parity))
}

/// Run the REAL M32R light-point detector (`0x72B60` per row + `0x72BB8 -> 0x742D4` blob/color stage)
/// on `frame` and return all detected peaks and merged light spots.
pub fn run_vision_frame(
    emu: &mut IpmaEmu,
    frame: &SyntheticBayerFrame,
) -> Result<VisionRunReport, CpuError> {
    let map_e = |err| CpuError::Memory { pc: 0, err };

    // Zero ring buffer and output buffer
    emu.cpu
        .mem
        .write_bytes(VISION_RING_BUF, &vec![0u8; RING_SIZE])
        .map_err(map_e)?;
    emu.cpu
        .mem
        .write_bytes(VISION_OUT_SPOTS, &vec![0u8; 0x5000])
        .map_err(map_e)?;

    // Prepare frame descriptor for 0x72B60: +0x00 = cam_hdr, +0x04 = ring_buf, +0x0C = row_idx (u16)
    emu.cpu
        .mem
        .write_u32(VISION_FRAME_DESC + 0x00, VISION_CAM_HDR)
        .map_err(map_e)?;
    emu.cpu
        .mem
        .write_u32(VISION_FRAME_DESC + 0x04, VISION_RING_BUF)
        .map_err(map_e)?;

    let start_pkts = emu.cpu.state.packets;
    let start_insns = emu.cpu.state.insns;

    // Stream rows into the 21-row circular ring buffer just like the camera DMA ISR + call 0x72B60!
    // Note: 0x73828 processes row (y - 2) using rows [y-4..y], so we run y = 0..height.
    for y in 0..frame.height {
        let slot = y % RING_ROWS;
        let dst = VISION_RING_BUF + (slot * FRAME_WIDTH) as u32;
        let src_off = y * FRAME_WIDTH;
        emu.cpu
            .mem
            .write_bytes(dst, &frame.pixels[src_off..src_off + FRAME_WIDTH])
            .map_err(map_e)?;

        emu.cpu
            .mem
            .write_u16(VISION_FRAME_DESC + 0x0C, y as u16)
            .map_err(map_e)?;
        emu.cpu.state.r[REG_SP] = DEFAULT_STACK_TOP;
        emu.cpu
            .call(vaddr::ROW_DETECTOR_ENTRY, &[VISION_FRAME_DESC], 2_000_000)?;
    }

    // Read raw 18-byte peaks emitted by 0x73828 into 0x80E674
    let raw_peak_count = emu.cpu.mem.read_u16(vram::PEAK_COUNT_U16).map_err(map_e)?;
    let mut raw_peaks = Vec::with_capacity(raw_peak_count as usize);
    for i in 0..(raw_peak_count.min(500) as u32) {
        let base = vram::PEAK_ARRAY_18B + i * 18;
        let x = emu.cpu.mem.read_u16(base).map_err(map_e)?;
        let y = emu.cpu.mem.read_u16(base + 2).map_err(map_e)?;
        let center = emu.cpu.mem.read_u8(base + 4 + 6).map_err(map_e)?;
        let g0 = emu.cpu.mem.read_u8(base + 4 + 2).map_err(map_e)? as u16;
        let g1 = emu.cpu.mem.read_u8(base + 4 + 5).map_err(map_e)? as u16;
        let g2 = emu.cpu.mem.read_u8(base + 4 + 7).map_err(map_e)? as u16;
        let g3 = emu.cpu.mem.read_u8(base + 4 + 10).map_err(map_e)? as u16;
        raw_peaks.push(DetectedPeak {
            x,
            y,
            center,
            green_avg: ((g0 + g1 + g2 + g3) / 4) as u8,
        });
    }

    // Call Stage 2: 0x00072BB8 -> 0x000742D4 (peak clustering + red/white color scoring!)
    emu.cpu
        .mem
        .write_u32(VISION_OUT_DESC + 0x04, VISION_OUT_SPOTS)
        .map_err(map_e)?;
    emu.cpu.state.r[REG_SP] = DEFAULT_STACK_TOP;
    emu.cpu
        .call(vaddr::BLOB_BUILDER_ENTRY, &[VISION_OUT_DESC], 10_000_000)?;

    let spot_count = emu.cpu.mem.read_u8(vram::SPOT_COUNT_U8).map_err(map_e)? as usize;
    let out_base = emu.cpu.mem.read_u32(vram::SPOT_OUT_PTR).map_err(map_e)?;
    let mut merged_spots = Vec::with_capacity(spot_count);
    for i in 0..spot_count {
        let p = out_base + (i as u32) * 20;
        let x = emu.cpu.mem.read_u16(p + 0x00).map_err(map_e)?;
        let y = emu.cpu.mem.read_u16(p + 0x02).map_err(map_e)?;
        let radius_x100 = emu.cpu.mem.read_u16(p + 0x04).map_err(map_e)?;
        let intensity = emu.cpu.mem.read_u8(p + 0x06).map_err(map_e)?;
        let r = emu.cpu.mem.read_u8(p + 0x07).map_err(map_e)?;
        let g = emu.cpu.mem.read_u8(p + 0x08).map_err(map_e)?;
        let b = emu.cpu.mem.read_u8(p + 0x09).map_err(map_e)?;
        let raw_peak_ptr = emu.cpu.mem.read_u32(p + 0x10).map_err(map_e)?;
        merged_spots.push(DetectedSpot {
            x,
            y,
            radius_x100,
            intensity,
            r,
            g,
            b,
            raw_peak_ptr,
        });
    }

    let bayer_pattern_cfg = emu.cpu.mem.read_u8(vram::BAYER_PATTERN).map_err(map_e)?;
    let peak_thresh = emu.cpu.mem.read_u8(vram::PEAK_THRESH_U8).map_err(map_e)?;
    let sat_thresh = emu.cpu.mem.read_u8(vram::SAT_THRESH_U8).map_err(map_e)?;
    let tone_curve_points = emu.cpu.mem.read_u8(vram::TONE_CURVE_CNT).map_err(map_e)?;
    let lut_bounds = [
        (
            emu.cpu.mem.read_u32(vram::LUT_R_MIN_U32).map_err(map_e)?,
            emu.cpu.mem.read_u32(vram::LUT_R_MAX_U32).map_err(map_e)?,
        ),
        (
            emu.cpu.mem.read_u32(vram::LUT_G_MIN_U32).map_err(map_e)?,
            emu.cpu.mem.read_u32(vram::LUT_G_MAX_U32).map_err(map_e)?,
        ),
        (
            emu.cpu.mem.read_u32(vram::LUT_B_MIN_U32).map_err(map_e)?,
            emu.cpu.mem.read_u32(vram::LUT_B_MAX_U32).map_err(map_e)?,
        ),
    ];
    let rg_lut_samples = [
        (60, emu.cpu.mem.read_u8(vram::RG_LUT_256B + 60).map_err(map_e)?),
        (90, emu.cpu.mem.read_u8(vram::RG_LUT_256B + 90).map_err(map_e)?),
        (150, emu.cpu.mem.read_u8(vram::RG_LUT_256B + 150).map_err(map_e)?),
        (220, emu.cpu.mem.read_u8(vram::RG_LUT_256B + 220).map_err(map_e)?),
    ];
    let ambient_sums = [
        emu.cpu.mem.read_u32(vram::AMBIENT_TOP_SUM).map_err(map_e)?,
        emu.cpu.mem.read_u32(vram::AMBIENT_MID_SUM).map_err(map_e)?,
        emu.cpu.mem.read_u32(vram::AMBIENT_BOT_SUM).map_err(map_e)?,
    ];

    Ok(VisionRunReport {
        width: frame.width,
        height: frame.height,
        bayer_pattern_cfg,
        red_row_parity: frame.red_row_parity,
        red_col_parity: frame.red_col_parity,
        peak_thresh,
        sat_thresh,
        tone_curve_points,
        lut_bounds,
        rg_lut_samples,
        raw_peak_count,
        raw_peaks,
        merged_spots,
        ambient_sums,
        total_packets: emu.cpu.state.packets - start_pkts,
        total_insns: emu.cpu.state.insns - start_insns,
    })
}
