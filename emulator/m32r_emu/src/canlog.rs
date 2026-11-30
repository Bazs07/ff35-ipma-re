//! Streaming parser and M32R replay engine for Focus Mk3.5 HS-CAN logs (`Can_bus_logger_*.log`).
//!
//! Log line format (pins `6/14:` = HS-CAN, `3/11:` = MS-CAN):
//! `6/14:\t298\t00 00 00 1B C8 2B 09 00\t\t12345.6\t0.1`
//!
//! Decoded HS-CAN signals:
//! - `0x130`: Vehicle speed = `(((b6 & 0x7F) << 8) | b7) as f32 / 100.0` (km/h)
//! - `0x298`: IPMA AHB output (25 Hz / 40 ms cadence):
//!   - `b4[4:3]` (`(b4 >> 3) & 3`): AHB high-beam request (`0`=OFF, `1`=ON)
//!   - `b6`: Light / target class (`0x08`=daylight, `0x09`=dark/clear, `0x02`=oncoming, `0x06`=preceding)
//!   - `b7`: Target distance raw (`* 2.5 m`)

use std::fs::File;
use std::io::{BufRead, BufReader};
use std::path::Path;

use crate::ipma::{IpmaEmu, SyntheticTarget};

#[derive(Debug, Clone, Copy)]
pub struct AhbLogFrame {
    pub time_s: f64,
    pub speed_kmh: f32,
    pub real_req: u8,
    pub light_class: u8,
    pub dist_raw: u8,
}

#[derive(Debug, Clone)]
pub struct TransitionEvent {
    pub time_s: f64,
    pub speed_kmh: f32,
    pub from: u8,
    pub to: u8,
    pub light_class: u8,
}

#[derive(Debug, Clone)]
pub struct ReplayResult {
    pub frames: usize,
    pub duration_s: f64,
    pub real_on_ticks: usize,
    pub emu_on_ticks: usize,
    pub match_ticks: usize,
    pub real_short_flashes_lt2s: usize,
    pub emu_short_flashes_lt2s: usize,
    pub real_transitions: Vec<TransitionEvent>,
    pub emu_transitions: Vec<TransitionEvent>,
    pub total_packets: u64,
}

fn count_short_flashes(transitions: &[TransitionEvent], max_dur_s: f64) -> usize {
    let mut count = 0usize;
    let mut on_start: Option<f64> = None;
    for tr in transitions {
        if tr.from == 0 && tr.to == 1 {
            on_start = Some(tr.time_s);
        } else if tr.from == 1 && tr.to == 0 {
            if let Some(t0) = on_start.take() {
                if (tr.time_s - t0) < max_dur_s {
                    count += 1;
                }
            }
        }
    }
    count
}

fn parse_hex_byte(s: &str) -> Option<u8> {
    u8::from_str_radix(s, 16).ok()
}

/// Stream-parse a `Can_bus_logger_*.log` file, extracting synchronized 25 Hz `0x298` frames
/// paired with the latest `6/14: 0x130` vehicle speed.
pub fn parse_ahb_log(path: &Path) -> Result<Vec<AhbLogFrame>, String> {
    let file = File::open(path).map_err(|e| format!("failed to open {}: {e}", path.display()))?;
    let reader = BufReader::with_capacity(256 * 1024, file);

    let mut frames = Vec::new();
    let mut last_speed_kmh: f32 = 0.0;
    let mut have_speed = false;

    for line_res in reader.lines() {
        let line = line_res.map_err(|e| format!("read error: {e}"))?;
        if !line.starts_with("6/14:") {
            continue;
        }
        // Fast tab-split without allocating strings
        let mut parts = line.split('\t');
        let _bus = parts.next();
        let id = match parts.next() {
            Some(s) => s.trim(),
            None => continue,
        };
        if id != "130" && id != "298" {
            continue;
        }
        let data_str = match parts.next() {
            Some(s) => s.trim(),
            None => continue,
        };
        let mut bytes = [0u8; 8];
        let mut b_idx = 0usize;
        for tok in data_str.split_whitespace() {
            if b_idx >= 8 {
                break;
            }
            if let Some(v) = parse_hex_byte(tok) {
                bytes[b_idx] = v;
                b_idx += 1;
            }
        }
        if b_idx < 8 {
            continue;
        }

        if id == "130" {
            let raw = (((bytes[6] & 0x7F) as u16) << 8) | (bytes[7] as u16);
            last_speed_kmh = (raw as f32) / 100.0;
            have_speed = true;
        } else if id == "298" && have_speed {
            // Find timestamp token (first non-empty field after data bytes, in ms)
            let ts_ms: f64 = parts
                .find(|s| !s.trim().is_empty())
                .and_then(|s| s.trim().parse::<f64>().ok())
                .unwrap_or(0.0);
            let real_req = (bytes[4] >> 3) & 0x03;
            frames.push(AhbLogFrame {
                time_s: ts_ms / 1000.0,
                speed_kmh: last_speed_kmh,
                real_req,
                light_class: bytes[6],
                dist_raw: bytes[7],
            });
        }
    }

    Ok(frames)
}

/// Replay `frames` through an already-initialized `IpmaEmu` (after `run_cal_verify` + `run_ahb_cal_load`
/// + `init_ahb_runtime_profile`).
///
/// Maps real camera light-class (`b6`) into the M32R AHB state machine inputs:
/// - `0x08` (daylight): sets ambient daylight (`night_dark = false`)
/// - `0x09` (dark/clear): sets night-dark, empty target list
/// - `0x02` (oncoming vehicle): sets night-dark + injects oncoming target into `0x8050A0`
/// - `0x06` (preceding vehicle): sets night-dark + injects preceding target into `0x8050A0`
pub fn replay_frames(emu: &mut IpmaEmu, frames: &[AhbLogFrame]) -> Result<ReplayResult, String> {
    let mut real_on_ticks = 0usize;
    let mut emu_on_ticks = 0usize;
    let mut match_ticks = 0usize;
    let mut real_transitions = Vec::new();
    let mut emu_transitions = Vec::new();
    let mut total_packets = 0u64;

    let mut prev_real: Option<u8> = None;
    let mut prev_emu: Option<u8> = None;

    for f in frames {
        let is_dark = f.light_class != 0x08;
        emu.set_night_dark(is_dark)
            .map_err(|e| format!("set_night_dark error: {e}"))?;

        match f.light_class {
            0x02 | 0x06 => {
                let dist_m = if f.dist_raw > 0 {
                    (f.dist_raw as f32) * 2.5
                } else {
                    120.0
                };
                let tgt = SyntheticTarget {
                    oncoming: f.light_class == 0x02,
                    dist_m,
                    // Firmware clamps hold_time_s against active profile +0x1C (4.0s stock, or patched value)
                    hold_time_s: 10.0,
                };
                emu.set_targets(&[tgt])
                    .map_err(|e| format!("set_targets error: {e}"))?;
            }
            _ => {
                emu.set_targets(&[])
                    .map_err(|e| format!("clear targets error: {e}"))?;
            }
        }

        let snap = emu
            .run_ahb_sm_tick(f.speed_kmh, 2_000_000)
            .map_err(|e| format!("AHB SM error at t={:.2}s: {e}", f.time_s))?;
        total_packets += snap.packets;

        let emu_req = if snap.hb_req != 0 { 1u8 } else { 0u8 };
        let real_req = if f.real_req == 1 { 1u8 } else { 0u8 };

        if real_req == 1 {
            real_on_ticks += 1;
        }
        if emu_req == 1 {
            emu_on_ticks += 1;
        }
        if real_req == emu_req {
            match_ticks += 1;
        }

        if let Some(pr) = prev_real {
            if pr != real_req {
                real_transitions.push(TransitionEvent {
                    time_s: f.time_s,
                    speed_kmh: f.speed_kmh,
                    from: pr,
                    to: real_req,
                    light_class: f.light_class,
                });
            }
        }
        if let Some(pe) = prev_emu {
            if pe != emu_req {
                emu_transitions.push(TransitionEvent {
                    time_s: f.time_s,
                    speed_kmh: f.speed_kmh,
                    from: pe,
                    to: emu_req,
                    light_class: f.light_class,
                });
            }
        }

        prev_real = Some(real_req);
        prev_emu = Some(emu_req);
    }

    let duration_s = match (frames.first(), frames.last()) {
        (Some(a), Some(b)) => (b.time_s - a.time_s).max(0.0),
        _ => 0.0,
    };

    let real_short_flashes_lt2s = count_short_flashes(&real_transitions, 2.0);
    let emu_short_flashes_lt2s = count_short_flashes(&emu_transitions, 2.0);

    Ok(ReplayResult {
        frames: frames.len(),
        duration_s,
        real_on_ticks,
        emu_on_ticks,
        match_ticks,
        real_short_flashes_lt2s,
        emu_short_flashes_lt2s,
        real_transitions,
        emu_transitions,
        total_packets,
    })
}
