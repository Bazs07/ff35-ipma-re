use std::cell::RefCell;
use std::io::Write;
use std::path::{Path, PathBuf};
use std::rc::Rc;
use std::sync::Arc;
use std::time::Instant;

use m32r_emu::canlog::{parse_ahb_log, replay_frames};
use m32r_emu::cpu::Cpu;
use m32r_emu::exe_patch;
use m32r_emu::ipma::{bswap32_words, ram, IpmaEmu, SyntheticTarget};
use m32r_emu::mem::{HpiDevice, CAL_LOAD_ADDR};
use m32r_emu::patch::{patch_cal_bytes, rebuild_vbf, recompute_all_jamcrcs, AhbPatchSpec};
use m32r_emu::syms::{CallProfile, SharedWriter, SymbolTable};
use m32r_emu::vbf::load_bin_or_vbf;
use m32r_emu::vision::{init_vision_pipeline, run_vision_frame, SyntheticBayerFrame};

const DEFAULT_EXE: &str =
    concat!(env!("CARGO_MANIFEST_DIR"), "/../../firmware/stock/extracted/F1FT-14F397-AG.block00.0x00010000.bin");
const DEFAULT_CAL: &str =
    concat!(env!("CARGO_MANIFEST_DIR"), "/../../firmware/stock/extracted/F1FT-14F398-AG.block00.0x00902000.bin");

const DEFAULT_SYMBOLS: &str = concat!(env!("CARGO_MANIFEST_DIR"), "/../../docs/re/m32r_symbols.tsv");
const DEFAULT_LST: &str = concat!(env!("CARGO_MANIFEST_DIR"), "/../../tools/dsp_work/WS5/host.lst");

/// `--symbols` / `--trace-calls` / `--profile` state shared by every emulating subcommand.
///
/// Every emulator instance gets the table attached via [`SymCli::attach`]; its [`CallProfile`]
/// merges itself into `sink` when the instance is dropped, so multi-instance commands
/// (`verify-matrix`, `patch-cal`, `batch-replay`, ...) report one aggregated profile.
struct SymCli {
    table: Option<Arc<SymbolTable>>,
    trace_calls: bool,
    trace_limit: u64,
    profile: bool,
    profile_top: usize,
    sink: Option<Rc<RefCell<CallProfile>>>,
    writer: Option<SharedWriter>,
}

impl SymCli {
    fn attach(&self, emu: &mut IpmaEmu) {
        let Some(table) = self.table.as_ref() else {
            return;
        };
        emu.cpu.attach_symbols(Arc::clone(table));
        if self.trace_calls || self.profile {
            let w = self.writer.clone().map(|w| Box::new(w) as Box<dyn Write>);
            emu.cpu.enable_call_profile(w);
            if let Some(cp) = emu.cpu.calls.as_deref_mut() {
                cp.set_sink(self.sink.clone());
                cp.trace_limit = self.trace_limit;
            }
        }
    }

    /// Detach an instance's profile now (merging it into the aggregate) — for exit paths
    /// where the emulator is still alive.
    fn collect(&self, emu: &mut IpmaEmu) {
        drop(emu.cpu.take_call_profile());
    }

    fn finish(&self, title: &str) {
        if let Some(w) = self.writer.as_ref() {
            let _ = w.clone().flush();
        }
        if self.profile {
            if let Some(sink) = self.sink.as_ref() {
                println!("{}", sink.borrow().report(self.profile_top, title));
            }
        }
    }

    fn exit(&self, title: &str, code: i32) -> ! {
        self.finish(title);
        std::process::exit(code);
    }
}

fn print_sym_backtrace(cpu: &Cpu) {
    if let Some(bt) = cpu.symbolic_backtrace() {
        eprint!("{bt}");
    }
}

/// Report a CPU/emulation failure with the raw PC ring and (with `--symbols`) a symbolic
/// backtrace, then exit 1.
fn die_cpu(emu: &IpmaEmu, ctx: &str, err: &dyn std::fmt::Display) -> ! {
    eprintln!("{ctx}: {err}");
    eprintln!("Recent PCs: {:08X?}", emu.cpu.recent_pc_history());
    print_sym_backtrace(&emu.cpu);
    std::process::exit(1);
}

/// `expr.expect(ctx)` replacement that prints a symbolic backtrace of `$emu` on error.
macro_rules! cpu_try {
    ($emu:ident, $e:expr, $ctx:expr) => {
        match $e {
            Ok(v) => v,
            Err(err) => die_cpu(&$emu, $ctx, &err),
        }
    };
}

fn load_symbol_table(path: &Path) -> Arc<SymbolTable> {
    match SymbolTable::load_tsv(path) {
        Ok(t) => {
            eprintln!(
                "Loaded {} symbols from {}{}",
                t.len(),
                path.display(),
                if t.skipped_rows > 0 { format!(" ({} rows skipped)", t.skipped_rows) } else { String::new() }
            );
            Arc::new(t)
        }
        Err(e) => {
            eprintln!("Symbol load error: {e}");
            std::process::exit(1);
        }
    }
}

/// Parse `START:END`, `START..END` (END exclusive) or `START+LEN`.
fn parse_range(s: &str) -> Result<(u32, u32), String> {
    let (a, b, is_len) = if let Some((a, b)) = s.split_once("..") {
        (a, b, false)
    } else if let Some((a, b)) = s.split_once(':') {
        (a, b, false)
    } else if let Some((a, b)) = s.split_once('+') {
        (a, b, true)
    } else {
        return Err(format!("invalid range '{s}' (use START:END or START+LEN)"));
    };
    let lo = parse_hex_or_dec(a)?;
    let v = parse_hex_or_dec(b)?;
    let hi = if is_len { lo.saturating_add(v) } else { v };
    if hi <= lo {
        return Err(format!("empty range '{s}'"));
    }
    Ok((lo, hi))
}

/// Resolve `--func NAME|ADDR` to the containing symbol's `[addr, end)`.
fn resolve_func_range(table: &SymbolTable, spec: &str) -> Result<(u32, u32), String> {
    let sym = if let Ok(a) = parse_hex_or_dec(spec) {
        table
            .containing(a)
            .ok_or_else(|| format!("no symbol contains 0x{a:08X}"))?
    } else {
        table.by_name(spec).ok_or_else(|| format!("no symbol named '{spec}'"))?
    };
    Ok((sym.addr, sym.end_addr))
}

fn print_usage() {
    eprintln!(
        "Focus Mk3.5 IPMA M32R (M32192) Emulator, Verifier & Cal Patcher\n\
         Usage:\n\
         \tm32r_emu verify-cal   [--exe PATH] [--cal PATH] [--ahb-rec 0..2] [--lka-rec N] [--tamper HEX_ADDR]\n\
         \tm32r_emu load-ahb-cal [--exe PATH] [--cal PATH] [--ahb-rec 0..2]\n\
         \tm32r_emu sim-ahb      [--exe PATH] [--cal PATH] [--ahb-rec 0..2] [--profile 0|1|2] [--speed-kmh F32] [--ticks N] [--day]\n\
         \tm32r_emu sim-ramp     [--exe PATH] [--cal PATH] [--ahb-rec 0..2] [--profile 0|1|2]\n\
         \tm32r_emu sim-target   [--exe PATH] [--cal PATH] [--ahb-rec 0..2] [--profile 0|1|2] [--speed-kmh 60] [--oncoming|--preceding] [--dist-m 120] [--hold-s 4.0]\n\
         \tm32r_emu sim-vision   [--exe PATH] [--cal PATH] [--ahb-rec 0..2] [--scene demo|dark]\n\
         \tm32r_emu patch-cal    [--exe PATH] [--cal PATH] [--out PATH] [--rec all|0|1|2] [--v-on-kmh F32] [--v-off-kmh F32] [--dark-confirm-s F32] [--slow-confirm-s F32] [--fast-confirm-s F32] [--curve-radius-m F32]\n\
         \tm32r_emu fix-crc      --cal PATH [--out PATH] [--exe PATH]\n\
         \tm32r_emu verify-matrix --cal PATH [--exe PATH]\n\
         \tm32r_emu verify-exe   --vbf PATH [--exe PATH]\n\
         \tm32r_emu reseal-exe   --vbf ORIG.vbf [--exe EXE.bin] [--patch PATCHFILE] --out OUT.vbf\n\
         \tm32r_emu sim-uds-upload [--vbf PATH | --exe PATH] [--dsp-bytes N | --full-frame] [--session HEX]\n\
         \tm32r_emu replay-log   --log PATH [--exe PATH] [--cal PATH] [--ahb-rec 0..2] [--profile 0|1|2] [--v-on-kmh F32] [--v-off-kmh F32] [--dark-confirm-s F32]\n\
         \tm32r_emu batch-replay --dir DIR [--prefix STR] [--exe PATH] [--cal PATH] [--ahb-rec 0..2] [--profile 0|1|2]\n\
         \tm32r_emu bench        [--exe PATH] [--cal PATH] [--iters N]\n\
         \tm32r_emu disasm       [--lst host.lst] [--symbols TSV] (--func NAME|ADDR | --range START:END|START+LEN | --addr HEX [--len HEX])\n\
         \n\
         Symbol options (every emulating subcommand):\n\
         \t--symbols PATH|auto    load an M32R symbol TSV (auto = docs/re/m32r_symbols.tsv): symbolic --trace lines + crash backtraces\n\
         \t--trace-calls          one line per function entry/return (stderr, or --trace-calls-out PATH)\n\
         \t--trace-calls-limit N  stop the call trace after N lines (default: unlimited)\n\
         \t--profile              (bare) or --sym-profile: per-function calls + exclusive/inclusive packets;\n\
         \t                       '--profile 0|1|2' with a number still selects the AHB sensitivity profile\n\
         \t--profile-top N        rows in the profile table (default 20)\n\
         \t(--trace-calls/--profile without --symbols auto-load docs/re/m32r_symbols.tsv)"
    );
}

fn parse_hex_or_dec(s: &str) -> Result<u32, String> {
    let s = s.trim();
    if let Some(hex) = s.strip_prefix("0x").or_else(|| s.strip_prefix("0X")) {
        u32::from_str_radix(hex, 16).map_err(|e| format!("invalid hex '{s}': {e}"))
    } else {
        s.parse::<u32>()
            .map_err(|e| format!("invalid integer '{s}': {e}"))
    }
}

fn load_cal_payload(path: &Path) -> Result<(Vec<u8>, Option<Vec<u8>>), String> {
    let raw = std::fs::read(path).map_err(|e| format!("failed to read {}: {e}", path.display()))?;
    let is_vbf = raw.starts_with(b"vbf_version") || raw.starts_with(b"//") || raw.starts_with(b"/*");
    let blocks = load_bin_or_vbf(path, CAL_LOAD_ADDR)?;
    let payload = blocks
        .into_iter()
        .next()
        .ok_or_else(|| "empty calibration file".to_string())?
        .data;
    Ok((payload, if is_vbf { Some(raw) } else { None }))
}

fn measure_target_recovery(
    emu: &mut IpmaEmu,
    speed_kmh: f32,
    oncoming: bool,
    dist_m: f32,
    hold_s: f32,
) -> (u32, i32, u32) {
    // 1. Ensure HB is ON at cruise speed
    emu.set_targets(&[]).unwrap();
    let mut s = cpu_try!(emu, emu.run_ahb_sm_tick(speed_kmh, 2_000_000), "run_ahb_sm_tick failed");
    let mut warmup = 0u32;
    while s.hb_req == 0 && warmup < 200 {
        s = cpu_try!(emu, emu.run_ahb_sm_tick(speed_kmh, 2_000_000), "run_ahb_sm_tick failed");
        warmup += 1;
    }
    // 2. Inject target for 10 ticks (0.4 s) -> must drop HB OFF immediately on tick 1
    let tgt = SyntheticTarget {
        oncoming,
        dist_m,
        hold_time_s: hold_s,
    };
    emu.set_targets(&[tgt]).unwrap();
    let s_det = cpu_try!(emu, emu.run_ahb_sm_tick(speed_kmh, 2_000_000), "run_ahb_sm_tick failed");
    let req_on_detect = s_det.hb_req;
    let armed_ticks = s_det.delay_ticks;
    // 3. Remove target and count 40 ms ticks until HB turns ON again
    emu.set_targets(&[]).unwrap();
    let mut recovery_ticks = 0u32;
    let mut cur = s_det;
    while cur.hb_req == 0 && recovery_ticks < 600 {
        cur = cpu_try!(emu, emu.run_ahb_sm_tick(speed_kmh, 2_000_000), "run_ahb_sm_tick failed");
        recovery_ticks += 1;
    }
    (req_on_detect, armed_ticks, recovery_ticks)
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.is_empty() || args[0] == "-h" || args[0] == "--help" {
        print_usage();
        return;
    }

    let cmd = args[0].as_str();
    let mut exe_path = PathBuf::from(DEFAULT_EXE);
    let mut exe_explicit = false;
    let mut vbf_path: Option<PathBuf> = None;
    let mut patch_path: Option<PathBuf> = None;
    let mut cal_path = PathBuf::from(DEFAULT_CAL);
    let mut out_path: Option<PathBuf> = None;
    let mut log_path: Option<PathBuf> = None;
    let mut dir_path: Option<PathBuf> = None;
    let mut prefix = String::new();
    let mut ahb_rec: u8 = 0;
    let mut lka_rec: u8 = 0;
    let mut profile: u8 = 1; // ECU default = Profile 1 ("Normal", 4.0 s)
    let mut tamper_addr: Option<u32> = None;
    let mut speed_kmh: f32 = 60.0;
    let mut ticks: u32 = 5;
    let mut night_dark = true;
    let mut oncoming = true;
    let mut dist_m: f32 = 120.0;
    let mut hold_s: f32 = 4.0;
    let mut scene_name = String::from("demo");
    let mut iters: u32 = 200;
    let mut trace = false;
    let mut dsp_bytes: u32 = 4096;
    let mut uds_session: u8 = 0x42; // Extended session
    let mut symbols_path: Option<PathBuf> = None;
    let mut trace_calls = false;
    let mut trace_calls_out: Option<PathBuf> = None;
    let mut trace_calls_limit: u64 = 0;
    let mut sym_profile = false;
    let mut profile_top: usize = 20;
    let mut lst_path = PathBuf::from(DEFAULT_LST);
    let mut func_spec: Option<String> = None;
    let mut range_spec: Option<(u32, u32)> = None;
    let mut disasm_addr: Option<u32> = None;
    let mut disasm_len: Option<u32> = None;

    let mut patch_spec = AhbPatchSpec::default();
    let mut has_patch_flags = false;

    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--exe" if i + 1 < args.len() => {
                exe_path = PathBuf::from(&args[i + 1]);
                exe_explicit = true;
                i += 2;
            }
            "--vbf" if i + 1 < args.len() => {
                vbf_path = Some(PathBuf::from(&args[i + 1]));
                i += 2;
            }
            "--patch" if i + 1 < args.len() => {
                patch_path = Some(PathBuf::from(&args[i + 1]));
                i += 2;
            }
            "--cal" if i + 1 < args.len() => {
                cal_path = PathBuf::from(&args[i + 1]);
                i += 2;
            }
            "--out" if i + 1 < args.len() => {
                out_path = Some(PathBuf::from(&args[i + 1]));
                i += 2;
            }
            "--log" if i + 1 < args.len() => {
                log_path = Some(PathBuf::from(&args[i + 1]));
                i += 2;
            }
            "--dir" if i + 1 < args.len() => {
                dir_path = Some(PathBuf::from(&args[i + 1]));
                i += 2;
            }
            "--prefix" if i + 1 < args.len() => {
                prefix = args[i + 1].clone();
                i += 2;
            }
            "--ahb-rec" if i + 1 < args.len() => {
                ahb_rec = args[i + 1].parse().expect("invalid --ahb-rec");
                i += 2;
            }
            "--lka-rec" if i + 1 < args.len() => {
                lka_rec = args[i + 1].parse().expect("invalid --lka-rec");
                i += 2;
            }
            "--profile" => {
                // `--profile N` (numeric) = AHB sensitivity profile; bare `--profile` = symbol profiler.
                match args.get(i + 1).map(|a| a.parse::<u8>()) {
                    Some(Ok(v)) => {
                        profile = v;
                        i += 2;
                    }
                    _ => {
                        sym_profile = true;
                        i += 1;
                    }
                }
            }
            "--sym-profile" => {
                sym_profile = true;
                i += 1;
            }
            "--profile-top" if i + 1 < args.len() => {
                profile_top = args[i + 1].parse().expect("invalid --profile-top");
                i += 2;
            }
            "--symbols" if i + 1 < args.len() => {
                symbols_path = Some(if args[i + 1] == "auto" {
                    PathBuf::from(DEFAULT_SYMBOLS)
                } else {
                    PathBuf::from(&args[i + 1])
                });
                i += 2;
            }
            "--trace-calls" => {
                trace_calls = true;
                i += 1;
            }
            "--trace-calls-out" if i + 1 < args.len() => {
                trace_calls = true;
                trace_calls_out = Some(PathBuf::from(&args[i + 1]));
                i += 2;
            }
            "--trace-calls-limit" if i + 1 < args.len() => {
                trace_calls_limit = args[i + 1].parse().expect("invalid --trace-calls-limit");
                i += 2;
            }
            "--lst" if i + 1 < args.len() => {
                lst_path = PathBuf::from(&args[i + 1]);
                i += 2;
            }
            "--func" if i + 1 < args.len() => {
                func_spec = Some(args[i + 1].clone());
                i += 2;
            }
            "--range" if i + 1 < args.len() => {
                range_spec = Some(parse_range(&args[i + 1]).unwrap_or_else(|e| {
                    eprintln!("{e}");
                    std::process::exit(2);
                }));
                i += 2;
            }
            "--addr" if i + 1 < args.len() => {
                disasm_addr = Some(parse_hex_or_dec(&args[i + 1]).expect("invalid --addr"));
                i += 2;
            }
            "--len" if i + 1 < args.len() => {
                disasm_len = Some(parse_hex_or_dec(&args[i + 1]).expect("invalid --len"));
                i += 2;
            }
            "--rec" if i + 1 < args.len() => {
                let s = &args[i + 1];
                if s == "all" {
                    patch_spec.ahb_records = vec![0, 1, 2];
                } else {
                    patch_spec.ahb_records = s
                        .split(',')
                        .map(|x| x.trim().parse::<u8>().expect("invalid --rec"))
                        .collect();
                }
                i += 2;
            }
            "--v-on-kmh" if i + 1 < args.len() => {
                patch_spec.v_on_kmh = Some(args[i + 1].parse().expect("invalid --v-on-kmh"));
                has_patch_flags = true;
                i += 2;
            }
            "--v-off-kmh" if i + 1 < args.len() => {
                patch_spec.v_off_kmh = Some(args[i + 1].parse().expect("invalid --v-off-kmh"));
                has_patch_flags = true;
                i += 2;
            }
            "--dark-confirm-s" if i + 1 < args.len() => {
                patch_spec.dark_confirm_s =
                    Some(args[i + 1].parse().expect("invalid --dark-confirm-s"));
                has_patch_flags = true;
                i += 2;
            }
            "--slow-confirm-s" if i + 1 < args.len() => {
                patch_spec.slow_confirm_s =
                    Some(args[i + 1].parse().expect("invalid --slow-confirm-s"));
                has_patch_flags = true;
                i += 2;
            }
            "--fast-confirm-s" if i + 1 < args.len() => {
                patch_spec.fast_confirm_s =
                    Some(args[i + 1].parse().expect("invalid --fast-confirm-s"));
                has_patch_flags = true;
                i += 2;
            }
            "--curve-radius-m" if i + 1 < args.len() => {
                patch_spec.curve_on_radius_m =
                    Some(args[i + 1].parse().expect("invalid --curve-radius-m"));
                has_patch_flags = true;
                i += 2;
            }
            "--tamper" if i + 1 < args.len() => {
                tamper_addr = Some(parse_hex_or_dec(&args[i + 1]).expect("invalid --tamper"));
                i += 2;
            }
            "--speed-kmh" if i + 1 < args.len() => {
                speed_kmh = args[i + 1].parse().expect("invalid --speed-kmh");
                i += 2;
            }
            "--ticks" if i + 1 < args.len() => {
                ticks = args[i + 1].parse().expect("invalid --ticks");
                i += 2;
            }
            "--dist-m" if i + 1 < args.len() => {
                dist_m = args[i + 1].parse().expect("invalid --dist-m");
                i += 2;
            }
            "--hold-s" if i + 1 < args.len() => {
                hold_s = args[i + 1].parse().expect("invalid --hold-s");
                i += 2;
            }
            "--scene" if i + 1 < args.len() => {
                scene_name = args[i + 1].clone();
                i += 2;
            }
            "--oncoming" => {
                oncoming = true;
                i += 1;
            }
            "--preceding" => {
                oncoming = false;
                i += 1;
            }
            "--day" => {
                night_dark = false;
                i += 1;
            }
            "--iters" if i + 1 < args.len() => {
                iters = args[i + 1].parse().expect("invalid --iters");
                i += 2;
            }
            "--dsp-bytes" if i + 1 < args.len() => {
                dsp_bytes = parse_hex_or_dec(&args[i + 1]).expect("invalid --dsp-bytes");
                i += 2;
            }
            "--full-frame" => {
                dsp_bytes = 752 * 480 * 2; // 721,920 B (0x0B0400) full CCDC frame
                i += 1;
            }
            "--session" if i + 1 < args.len() => {
                uds_session = parse_hex_or_dec(&args[i + 1]).expect("invalid --session") as u8;
                i += 2;
            }
            "--trace" => {
                trace = true;
                i += 1;
            }
            other => {
                eprintln!("Unknown argument: {other}");
                print_usage();
                std::process::exit(2);
            }
        }
    }

    if cmd == "disasm" {
        let table = load_symbol_table(&symbols_path.unwrap_or_else(|| PathBuf::from(DEFAULT_SYMBOLS)));
        let (lo, hi) = if let Some(spec) = func_spec.as_deref() {
            resolve_func_range(&table, spec).unwrap_or_else(|e| {
                eprintln!("disasm: {e}");
                std::process::exit(2);
            })
        } else if let Some(r) = range_spec {
            r
        } else if let Some(a) = disasm_addr {
            match disasm_len {
                Some(l) => (a, a.saturating_add(l.max(1))),
                None => match table.containing(a) {
                    Some(sym) => (sym.addr, sym.end_addr),
                    None => (a, a.saturating_add(0x40)),
                },
            }
        } else {
            eprintln!("disasm requires --func NAME|ADDR, --range START:END or --addr HEX [--len HEX]");
            std::process::exit(2);
        };
        let listing = std::fs::read_to_string(&lst_path).unwrap_or_else(|e| {
            eprintln!("disasm: cannot read listing {}: {e}", lst_path.display());
            std::process::exit(1);
        });
        let out = table.annotate_listing(&listing, lo, hi);
        if out.is_empty() {
            eprintln!("disasm: no listing lines in 0x{lo:08X}..0x{hi:08X}");
            std::process::exit(3);
        }
        print!("{out}");
        return;
    }

    let want_calls = trace_calls || sym_profile;
    if want_calls && symbols_path.is_none() {
        symbols_path = Some(PathBuf::from(DEFAULT_SYMBOLS));
    }
    let sym = {
        let table = symbols_path.as_deref().map(load_symbol_table);
        let writer = if trace_calls && table.is_some() {
            let w: Box<dyn Write> = match trace_calls_out.as_ref() {
                Some(p) => Box::new(std::io::BufWriter::new(std::fs::File::create(p).unwrap_or_else(|e| {
                    eprintln!("cannot create {}: {e}", p.display());
                    std::process::exit(1);
                }))),
                None => Box::new(std::io::BufWriter::new(std::io::stderr())),
            };
            Some(SharedWriter::new(w))
        } else {
            None
        };
        let sink = match table.as_ref() {
            Some(t) if want_calls => Some(Rc::new(RefCell::new(CallProfile::new(Arc::clone(t))))),
            _ => None,
        };
        SymCli {
            table,
            trace_calls,
            trace_limit: trace_calls_limit,
            profile: sym_profile,
            profile_top,
            sink,
            writer,
        }
    };

    let mut cfg = [0u8; 12];
    cfg[7] = lka_rec;
    cfg[11] = ahb_rec;

    match cmd {
        "verify-cal" => {
            let mut emu = IpmaEmu::load(&exe_path, &cal_path).unwrap_or_else(|e| {
                eprintln!("Load error: {e}");
                std::process::exit(1);
            });
            sym.attach(&mut emu);
            emu.cpu.trace_stdout = trace;
            if let Some(addr) = tamper_addr {
                let (old, new) = emu.tamper_cal_byte(addr, 0x01).expect("tamper failed");
                println!("Tampered cal[0x{addr:08X}]: 0x{old:02X} -> 0x{new:02X}");
            }
            let t0 = Instant::now();
            match emu.run_cal_verify(&cfg) {
                Ok(rep) => {
                    let dt = t0.elapsed();
                    println!(
                        "0xAD1B4 result: {} (cal_valid_flag={}, rec27_29_ptr=0x{:08X})",
                        if rep.passed { "PASS" } else { "FAIL" },
                        rep.cal_valid_flag,
                        rep.rec27_29_ptr
                    );
                    println!("  DTC calls: {:?}", rep.dtc_events);
                    println!(
                        "  Executed: {} packets / {} insns in {:.3} ms ({:.1} MIPS)",
                        rep.packets,
                        rep.insns,
                        dt.as_secs_f64() * 1e3,
                        (rep.insns as f64) / dt.as_secs_f64() / 1e6
                    );
                    for (a, v) in rep.record_ptrs {
                        println!("  [0x{a:08X}] = 0x{v:08X}");
                    }
                    if !rep.passed {
                        sym.collect(&mut emu);
                        sym.exit(cmd, 3);
                    }
                }
                Err(e) => die_cpu(&emu, "CPU error", &e),
            }
        }
        "load-ahb-cal" => {
            let mut emu = IpmaEmu::load(&exe_path, &cal_path).expect("load failed");
            sym.attach(&mut emu);
            let rep = cpu_try!(emu, emu.run_cal_verify(&cfg), "0xAD1B4 error");
            println!(
                "0xAD1B4: {} (rec27_29_ptr=0x{:08X})",
                if rep.passed { "PASS" } else { "FAIL" },
                rep.rec27_29_ptr
            );
            let dump = cpu_try!(emu, emu.run_ahb_cal_load(ahb_rec), "AHB cal load error");
            println!(
                "0xAFEE0 + 0xAFD34 completed in {} packets: V_ON={:.2} m/s ({:.1} km/h), V_OFF={:.2} m/s ({:.1} km/h)",
                dump.packets,
                dump.v_on_mps,
                dump.v_on_mps * 3.6,
                dump.v_off_mps,
                dump.v_off_mps * 3.6
            );
            println!(
                "Sensitivity profiles (+0x1C recovery time): P0(Slow)={:.1}s  P1(Normal/default)={:.1}s  P2(Fast)={:.1}s",
                dump.profile_confirm_s[0], dump.profile_confirm_s[1], dump.profile_confirm_s[2]
            );
            println!(
                "Distance thresholds (0x80C1A8..D8): no_target={:.0}m  oncoming={:.0}m  preceding={:.0}m  range3={:.0}m",
                dump.dist_thresholds_m[0],
                dump.dist_thresholds_m[1],
                dump.dist_thresholds_m[2],
                dump.dist_thresholds_m[3]
            );
            println!(
                "Ambient/urban thresholds (0x80BCC0+18..4C): urban={:?}  curv={:?}  dark_hyst={:?}",
                dump.urban_light_params, dump.curvature_thresh, dump.ambient_dark_hyst
            );
            println!("--- 0x80BCC0 (0xAFD34, 80 B) ---");
            for (idx, &w) in dump.ahb_cal1_u32.iter().enumerate() {
                println!(
                    "  +0x{:02X} (0x{:08X}): 0x{:08X}  u32={:10}  f32={:.4}",
                    idx * 4,
                    ram::AHB_CAL1_DST + (idx as u32) * 4,
                    w,
                    w,
                    f32::from_bits(w)
                );
            }
        }
        "sim-ahb" => {
            let mut emu = IpmaEmu::load(&exe_path, &cal_path).expect("load failed");
            sym.attach(&mut emu);
            let rep = cpu_try!(emu, emu.run_cal_verify(&cfg), "0xAD1B4 failed");
            assert!(rep.passed, "cal verify failed");
            let dump = cpu_try!(emu, emu.run_ahb_cal_load(ahb_rec), "AHB cal load failed");
            cpu_try!(emu, emu.init_ahb_runtime_profile(profile, night_dark, 0.04), "init failed");

            println!(
                "AHB cal: V_ON={:.1} km/h, V_OFF={:.1} km/h, profile={} ({:.1}s) | night={}",
                dump.v_on_mps * 3.6,
                dump.v_off_mps * 3.6,
                profile,
                dump.profile_confirm_s[(profile as usize).min(2)],
                night_dark
            );
            for tick in 0..ticks {
                let s = cpu_try!(emu, emu.run_ahb_sm_tick(speed_kmh, 2_000_000), "AHB SM failed");
                let can = cpu_try!(emu, emu.run_can_tx_298(500_000), "CAN TX failed");
                println!(
                    "tick {:3}: v={:5.1}km/h pkts={:4} inh=0x{:02X} delay={:3} req={} dist={:5.1}m | 0x298[sig70={:?} sig73={:?} sig74={:?} sig75={:?}]",
                    tick,
                    s.speed_kmh,
                    s.packets,
                    s.inhibit_bits,
                    s.delay_ticks,
                    s.hb_req,
                    s.dist_m,
                    can.sig70_ahb_req,
                    can.sig73_qualifier,
                    can.sig74_target_state,
                    can.sig75_dist_raw_2p5m
                );
            }
        }
        "sim-ramp" => {
            let mut emu = IpmaEmu::load(&exe_path, &cal_path).expect("load failed");
            sym.attach(&mut emu);
            let rep = cpu_try!(emu, emu.run_cal_verify(&cfg), "0xAD1B4 failed");
            assert!(rep.passed, "cal verify failed");
            let dump = cpu_try!(emu, emu.run_ahb_cal_load(ahb_rec), "AHB cal load failed");
            cpu_try!(emu, emu.init_ahb_runtime_profile(profile, true, 0.04), "init failed");
            println!(
                "=== AHB Speed Hysteresis + Inhibit + HS 0x298 (V_ON={:.1} km/h, V_OFF={:.1} km/h, P{}={:.1}s) ===",
                dump.v_on_mps * 3.6,
                dump.v_off_mps * 3.6,
                profile,
                dump.profile_confirm_s[(profile as usize).min(2)]
            );
            let scenarios: &[(&str, f32, u32, f32, u32)] = &[
                ("1. Slow start (20 km/h)", 20.0, 1, 0.0, 0),
                ("2. Below ON (38 km/h)", 38.0, 1, 0.0, 0),
                ("3. Above ON (45 km/h)", 45.0, 1, 0.0, 0),
                ("4. Cruise (60 km/h)", 60.0, 1, 0.0, 0),
                ("5. Decel hysteresis (35 km/h)", 35.0, 1, 0.0, 0),
                ("6. Below OFF (29 km/h)", 29.0, 1, 0.0, 0),
                ("7. Re-accel below ON (36 km/h)", 36.0, 1, 0.0, 0),
                ("8. Re-accel above ON (42 km/h, 1 tick)", 42.0, 1, 0.0, 0),
                ("9. Cooldown wait (42 km/h, +155 ticks)", 42.0, 155, 0.0, 0),
                ("10. Tight curve (60 km/h, yaw=0.35)", 60.0, 1, 0.35, 0),
                ("11. External block (0x80DBBC=1)", 60.0, 1, 0.0, 1),
            ];
            for &(label, v, n_ticks, yaw, ext_blk) in scenarios {
                emu.cpu.mem.write_f32(ram::AHB_YAW_RATE, yaw).unwrap();
                emu.cpu.mem.write_u32(ram::AHB_EXT_BLOCK, ext_blk).unwrap();
                let mut s = cpu_try!(emu, emu.run_ahb_sm_tick(v, 2_000_000), "AHB SM failed");
                for _ in 1..n_ticks {
                    s = cpu_try!(emu, emu.run_ahb_sm_tick(v, 2_000_000), "AHB SM failed");
                }
                let can = cpu_try!(emu, emu.run_can_tx_298(500_000), "CAN TX failed");
                println!(
                    "{:<42} v={:4.1}km/h inh=0x{:02X} req={} dist={:5.1}m -> 0x298[sig70={:?} sig73={:?} sig74={:?} sig75={:?}]",
                    label,
                    v,
                    s.inhibit_bits,
                    s.hb_req,
                    s.dist_m,
                    can.sig70_ahb_req,
                    can.sig73_qualifier,
                    can.sig74_target_state,
                    can.sig75_dist_raw_2p5m
                );
            }
        }
        "sim-target" => {
            let (mut cal_bytes, _) = load_cal_payload(&cal_path).expect("cal load failed");
            if has_patch_flags {
                let sum = patch_cal_bytes(&mut cal_bytes, &patch_spec).expect("patch failed");
                println!(
                    "In-memory patched {} record(s), new hdr JAMCRC=0x{:08X}",
                    sum.records.len(),
                    sum.new_hdr_crc
                );
            }
            let mut emu = IpmaEmu::load_with_cal_bytes(&exe_path, &cal_bytes).expect("load failed");
            sym.attach(&mut emu);
            let rep = cpu_try!(emu, emu.run_cal_verify(&cfg), "0xAD1B4 failed");
            assert!(rep.passed, "cal verify failed");
            let dump = cpu_try!(emu, emu.run_ahb_cal_load(ahb_rec), "AHB cal load failed");
            cpu_try!(emu, emu.init_ahb_runtime_profile(profile, true, 0.04), "init failed");

            let kind = if oncoming { "ONCOMING" } else { "PRECEDING" };
            let (req_det, armed_ticks, rec_ticks) =
                measure_target_recovery(&mut emu, speed_kmh, oncoming, dist_m, hold_s);
            println!(
                "=== Target Injection Test ({kind}, dist={dist_m:.0}m, hold={hold_s:.1}s, v={speed_kmh:.0}km/h, P{profile}={:.1}s) ===",
                dump.profile_confirm_s[(profile as usize).min(2)]
            );
            println!("  On target detect (tick 0): hb_req={req_det} (immediate OFF={}), armed delay_ticks={armed_ticks} ({:.2} s)",
                req_det == 0,
                (armed_ticks as f32) * 0.04
            );
            println!(
                "  After target clears:       HB back ON after {rec_ticks} ticks = {:.2} s (at 25 Hz / 40 ms)",
                (rec_ticks as f32) * 0.04
            );
        }
        "sim-vision" => {
            let mut emu = IpmaEmu::load(&exe_path, &cal_path).unwrap_or_else(|e| {
                eprintln!("Load error: {e}");
                std::process::exit(1);
            });
            sym.attach(&mut emu);
            let rep = cpu_try!(emu, emu.run_cal_verify(&cfg), "0xAD1B4 failed");
            assert!(rep.passed, "cal verify failed");

            let height = 320usize;
            let (r_row, r_col) = init_vision_pipeline(&mut emu, height).unwrap_or_else(|e| {
                eprintln!("init_vision_pipeline error: {e}");
                eprintln!("Recent PCs: {:08X?}", emu.cpu.recent_pc_history());
                print_sym_backtrace(&emu.cpu);
                std::process::exit(1);
            });
            let frame = if scene_name == "dark" {
                SyntheticBayerFrame::new_dark(height, 6, r_row, r_col)
            } else {
                SyntheticBayerFrame::night_demo_scene(r_row, r_col)
            };

            let t0 = Instant::now();
            let vrep = run_vision_frame(&mut emu, &frame).unwrap_or_else(|e| {
                eprintln!("run_vision_frame error: {e}");
                eprintln!("Recent PCs: {:08X?}", emu.cpu.recent_pc_history());
                print_sym_backtrace(&emu.cpu);
                std::process::exit(1);
            });
            let dt = t0.elapsed();

            println!(
                "=== M32R Vision Detector (`0x72B60->0x73828` + `0x72BB8->0x742D4`) | scene={} ===",
                scene_name
            );
            println!(
                "  Frame: {}x{} raw Bayer (cfg={}, R_parity=({},{})) | peak_thr={} sat_thr={} | tone_pts={}",
                vrep.width,
                vrep.height,
                vrep.bayer_pattern_cfg,
                vrep.red_row_parity,
                vrep.red_col_parity,
                vrep.peak_thresh,
                vrep.sat_thresh,
                vrep.tone_curve_points
            );
            println!(
                "  0xE0938 LUT bounds: R={:?} G={:?} B={:?} | RG LUT[R->Gmax]: {:?}",
                vrep.lut_bounds[0], vrep.lut_bounds[1], vrep.lut_bounds[2], vrep.rg_lut_samples
            );
            println!(
                "  Executed: {} packets / {} insns in {:.2} ms ({:.1} MIPS)",
                vrep.total_packets,
                vrep.total_insns,
                dt.as_secs_f64() * 1e3,
                (vrep.total_insns as f64) / dt.as_secs_f64() / 1e6
            );
            println!(
                "  Ambient sums (top/mid/bot): {:?} | Raw Bayer peaks: {} | Merged light spots: {}",
                vrep.ambient_sums,
                vrep.raw_peak_count,
                vrep.merged_spots.len()
            );
            for (idx, sp) in vrep.merged_spots.iter().enumerate() {
                println!(
                    "  Spot #{:2}: ({:3}, {:3})  RGB=({:3},{:3},{:3})  I={:3}  R/G={:4.2}  rad={:4.2}px  peak=0x{:06X}  -> {}",
                    idx,
                    sp.x,
                    sp.y,
                    sp.r,
                    sp.g,
                    sp.b,
                    sp.intensity,
                    sp.red_to_green(),
                    (sp.radius_x100 as f32) / 100.0,
                    sp.raw_peak_ptr,
                    sp.class_hint()
                );
            }
        }
        "patch-cal" => {
            if !has_patch_flags {
                eprintln!("patch-cal requires at least one parameter flag (e.g. --v-on-kmh 35 --v-off-kmh 25 --dark-confirm-s 2.5)");
                std::process::exit(2);
            }
            let (mut cal_bytes, orig_vbf) = load_cal_payload(&cal_path).unwrap_or_else(|e| {
                eprintln!("Cal load error: {e}");
                std::process::exit(1);
            });
            let summary = patch_cal_bytes(&mut cal_bytes, &patch_spec).unwrap_or_else(|e| {
                eprintln!("Patch error: {e}");
                std::process::exit(1);
            });
            println!("=== Patched AHB Calibration Summary ===");
            println!(
                "  Header +0x1C JAMCRC: 0x{:08X} -> 0x{:08X}",
                summary.old_hdr_crc, summary.new_hdr_crc
            );
            for r in &summary.records {
                println!(
                    "  Rec {} (ahb_rec={}, 0x{:08X}): V_ON={:.2} m/s ({:.1} km/h), V_OFF={:.2} m/s ({:.1} km/h), P1_confirm={:.2}s | JAMCRC 0x{:08X} -> 0x{:08X}",
                    r.desc_entry,
                    r.ahb_idx,
                    r.flash_addr,
                    r.v_on_mps,
                    r.v_on_mps * 3.6,
                    r.v_off_mps,
                    r.v_off_mps * 3.6,
                    r.p1_confirm_s,
                    r.old_crc,
                    r.new_crc
                );
            }

            // Mandatory M32R live verification for ALL 3 AHB record indices (0, 1, 2)
            println!("=== Live M32R Verification (0xAD1B4 + 0xAFEE0/0xAFD34 + 0x6C738) ===");
            for test_rec in 0..=2u8 {
                let mut emu =
                    IpmaEmu::load_with_cal_bytes(&exe_path, &cal_bytes).expect("load failed");
                sym.attach(&mut emu);
                let mut tcfg = [0u8; 12];
                tcfg[7] = lka_rec;
                tcfg[11] = test_rec;
                let rep = cpu_try!(emu, emu.run_cal_verify(&tcfg), "0xAD1B4 error");
                if !rep.passed {
                    eprintln!(
                        "CRITICAL: Patched calibration FAILED real M32R 0xAD1B4 for ahb_rec={test_rec}! DTC={:?}",
                        rep.dtc_events
                    );
                    sym.exit(cmd, 3);
                }
                let dump = cpu_try!(emu, emu.run_ahb_cal_load(test_rec), "AHB cal load error");
                cpu_try!(emu, emu.init_ahb_runtime_profile(profile, true, 0.04), "init error");
                let (req_det, armed, rec_ticks) =
                    measure_target_recovery(&mut emu, 60.0, true, 120.0, 6.0);
                println!(
                    "  ahb_rec={test_rec}: 0xAD1B4 PASS (DTC 0x0E08=0) | V_ON={:.1} km/h V_OFF={:.1} km/h | target detect req={req_det}, armed={armed} ticks, recovery={:.2}s",
                    dump.v_on_mps * 3.6,
                    dump.v_off_mps * 3.6,
                    (rec_ticks as f32) * 0.04
                );
            }

            if let Some(out) = out_path {
                let want_vbf = out
                    .extension()
                    .and_then(|s| s.to_str())
                    .map(|s| s.eq_ignore_ascii_case("vbf"))
                    .unwrap_or(false);
                if want_vbf {
                    let vbf_template = orig_vbf.unwrap_or_else(|| {
                        eprintln!("To output .VBF, pass a stock .VBF as --cal");
                        std::process::exit(2);
                    });
                    let (vbf_out, crc16, crc32) =
                        rebuild_vbf(&vbf_template, &cal_bytes).expect("rebuild_vbf failed");
                    std::fs::write(&out, &vbf_out).expect("failed writing output VBF");
                    println!(
                        "Wrote verified VBF -> {} ({} bytes, block CRC16=0x{:04X}, file_checksum=0x{:08X})",
                        out.display(),
                        vbf_out.len(),
                        crc16,
                        crc32
                    );
                } else {
                    std::fs::write(&out, &cal_bytes).expect("failed writing output BIN");
                    println!("Wrote verified BIN -> {} ({} bytes)", out.display(), cal_bytes.len());
                }
            } else {
                println!("Dry-run complete (pass --out PATH.vbf or PATH.bin to write patched file).");
            }
        }
        "fix-crc" => {
            let (mut cal_bytes, orig_vbf) = load_cal_payload(&cal_path).unwrap_or_else(|e| {
                eprintln!("Cal load error: {e}");
                std::process::exit(1);
            });
            let sum = recompute_all_jamcrcs(&mut cal_bytes).unwrap_or_else(|e| {
                eprintln!("recompute_all_jamcrcs error: {e}");
                std::process::exit(1);
            });
            println!(
                "=== fix-crc: {} (updated {} descriptor CRC(s), hdr +0x1C: 0x{:08X} -> 0x{:08X}) ===",
                cal_path.display(),
                sum.updated_records.len(),
                sum.old_hdr_crc,
                sum.new_hdr_crc
            );
            for (r, old_c, new_c) in &sum.updated_records {
                println!("  Rec {r:2}: 0x{old_c:08X} -> 0x{new_c:08X}");
            }

            let mut pass_cnt = 0usize;
            for lka in 0..=12u8 {
                for ahb in 0..=2u8 {
                    let mut emu =
                        IpmaEmu::load_with_cal_bytes(&exe_path, &cal_bytes).expect("load failed");
                    sym.attach(&mut emu);
                    let mut tcfg = [0u8; 12];
                    tcfg[7] = lka;
                    tcfg[11] = ahb;
                    let rep = cpu_try!(emu, emu.run_cal_verify(&tcfg), "0xAD1B4 error");
                    if !rep.passed {
                        eprintln!(
                            "CRITICAL: fix-crc FAILED 0xAD1B4 at lka={lka}, ahb={ahb}! DTC={:?}",
                            rep.dtc_events
                        );
                        sym.exit(cmd, 3);
                    }
                    pass_cnt += 1;
                }
            }
            println!(
                "  M32R 0xAD1B4 matrix verification: {pass_cnt}/39 PASS (DTC 0x0E08=0 for all 13 LKA x 3 AHB)"
            );

            if let Some(out) = out_path {
                let want_vbf = out
                    .extension()
                    .and_then(|s| s.to_str())
                    .map(|s| s.eq_ignore_ascii_case("vbf"))
                    .unwrap_or(false);
                if want_vbf {
                    let vbf_template = orig_vbf.unwrap_or_else(|| {
                        eprintln!("To output .VBF, pass a .VBF input as --cal");
                        std::process::exit(2);
                    });
                    let (vbf_out, crc16, crc32) =
                        rebuild_vbf(&vbf_template, &cal_bytes).expect("rebuild_vbf failed");
                    std::fs::write(&out, &vbf_out).expect("failed writing output VBF");
                    println!(
                        "  Wrote verified VBF -> {} ({} B, CRC16=0x{:04X}, file_checksum=0x{:08X})",
                        out.display(),
                        vbf_out.len(),
                        crc16,
                        crc32
                    );
                } else {
                    std::fs::write(&out, &cal_bytes).expect("failed writing output BIN");
                    println!(
                        "  Wrote verified BIN -> {} ({} B)",
                        out.display(),
                        cal_bytes.len()
                    );
                }
            }
        }
        "verify-matrix" => {
            let (cal_bytes, _) = load_cal_payload(&cal_path).unwrap_or_else(|e| {
                eprintln!("Cal load error: {e}");
                std::process::exit(1);
            });
            let mut pass = 0usize;
            let mut fail = 0usize;
            let t0 = Instant::now();
            for lka in 0..=12u8 {
                for ahb in 0..=2u8 {
                    let mut emu =
                        IpmaEmu::load_with_cal_bytes(&exe_path, &cal_bytes).expect("load failed");
                    sym.attach(&mut emu);
                    let mut tcfg = [0u8; 12];
                    tcfg[7] = lka;
                    tcfg[11] = ahb;
                    let rep = cpu_try!(emu, emu.run_cal_verify(&tcfg), "0xAD1B4 error");
                    if rep.passed {
                        pass += 1;
                    } else {
                        fail += 1;
                    }
                }
            }
            println!(
                "verify-matrix {}: {pass}/39 PASS, {fail}/39 FAIL in {:.1} ms",
                cal_path
                    .file_name()
                    .and_then(|s| s.to_str())
                    .unwrap_or("?"),
                t0.elapsed().as_secs_f64() * 1e3
            );
            if fail > 0 {
                sym.exit(cmd, 3);
            }
        }
        "verify-exe" => {
            let vpath = vbf_path.unwrap_or_else(|| {
                eprintln!("verify-exe requires --vbf PATH");
                std::process::exit(2);
            });
            let vbf_raw = std::fs::read(&vpath).unwrap_or_else(|e| {
                eprintln!("failed to read {}: {e}", vpath.display());
                std::process::exit(1);
            });
            let exe_bytes: Option<Vec<u8>> = if exe_explicit {
                Some(std::fs::read(&exe_path).unwrap_or_else(|e| {
                    eprintln!("failed to read {}: {e}", exe_path.display());
                    std::process::exit(1);
                }))
            } else {
                None
            };
            let rep = exe_patch::verify_exe(&vbf_raw, exe_bytes.as_deref()).unwrap_or_else(|e| {
                eprintln!("verify-exe error: {e}");
                std::process::exit(1);
            });
            println!("=== verify-exe: {} ===", vpath.display());
            if exe_explicit {
                println!("  EXE block: {} ({} bytes)", exe_path.display(), exe_bytes.as_ref().map(|b| b.len()).unwrap_or(0));
            } else {
                println!("  EXE block taken from the VBF payload (no --exe given)");
            }
            for l in &rep.block_layers {
                println!(
                    "  {:58} stored=0x{:08X} computed=0x{:08X} {}",
                    l.name,
                    l.stored,
                    l.computed,
                    if l.ok { "OK" } else { "MISMATCH" }
                );
            }
            for l in &rep.vbf_block_layers {
                println!(
                    "  {:58} stored=0x{:04X} computed=0x{:04X} {}",
                    l.name,
                    l.stored,
                    l.computed,
                    if l.ok { "OK" } else { "MISMATCH" }
                );
            }
            let fc = &rep.file_checksum;
            println!(
                "  {:58} stored=0x{:08X} computed=0x{:08X} {}",
                fc.name,
                fc.stored,
                fc.computed,
                if fc.ok { "OK" } else { "MISMATCH" }
            );
            println!(
                "  sentinels block[0xE4E2C]/block[0xE4E34]: 0x{:08X} / 0x{:08X} {}",
                rep.sentinel1,
                rep.sentinel2,
                if rep.sentinel1 == exe_patch::SENTINEL && rep.sentinel2 == exe_patch::SENTINEL {
                    "OK"
                } else {
                    "BAD"
                }
            );
            match rep.vbf_payload_matches_exe {
                Some(true) => println!("  VBF payload == EXE block: yes"),
                Some(false) => println!("  VBF payload == EXE block: NO (MISMATCH)"),
                None => {}
            }
            println!(
                "  OVERALL: {} ({}/{})",
                if rep.all_ok() { "PASS" } else { "FAIL" },
                rep.layers_ok(),
                rep.layers_total()
            );
            if !rep.all_ok() {
                sym.exit(cmd, 3);
            }
        }
        "reseal-exe" => {
            let vpath = vbf_path.unwrap_or_else(|| {
                eprintln!("reseal-exe requires --vbf ORIG.vbf");
                std::process::exit(2);
            });
            let out = out_path.unwrap_or_else(|| {
                eprintln!("reseal-exe requires --out OUT.vbf");
                std::process::exit(2);
            });
            let vbf_raw = std::fs::read(&vpath).unwrap_or_else(|e| {
                eprintln!("failed to read {}: {e}", vpath.display());
                std::process::exit(1);
            });
            let layout = exe_patch::parse_vbf_layout(&vbf_raw).unwrap_or_else(|e| {
                eprintln!("VBF parse error: {e}");
                std::process::exit(1);
            });
            let blk = layout
                .blocks
                .iter()
                .find(|b| b.addr == exe_patch::EXE_FLASH_BASE)
                .unwrap_or_else(|| {
                    eprintln!("VBF has no block at EXE base 0x{:08X}", exe_patch::EXE_FLASH_BASE);
                    std::process::exit(1);
                })
                .clone();
            let mut block = std::fs::read(&exe_path).unwrap_or_else(|e| {
                eprintln!("failed to read {}: {e}", exe_path.display());
                std::process::exit(1);
            });
            if block.len() != blk.len {
                eprintln!(
                    "EXE bin length 0x{:X} != VBF block length 0x{:X} at 0x{:08X}",
                    block.len(),
                    blk.len,
                    blk.addr
                );
                std::process::exit(1);
            }
            println!(
                "=== reseal-exe: vbf={} exe={} ({} bytes, block 0x{:08X}/0x{:X}) ===",
                vpath.display(),
                exe_path.display(),
                block.len(),
                blk.addr,
                blk.len
            );

            // 1. Apply flash-addressed patches to the raw block
            let patches = match &patch_path {
                Some(p) => {
                    let text = std::fs::read_to_string(p).unwrap_or_else(|e| {
                        eprintln!("failed to read patch file {}: {e}", p.display());
                        std::process::exit(1);
                    });
                    let patches = exe_patch::parse_patch_file(&text).unwrap_or_else(|e| {
                        eprintln!("patch file {} parse error: {e}", p.display());
                        std::process::exit(2);
                    });
                    println!("Parsed {} patch line(s) from {}", patches.len(), p.display());
                    patches
                }
                None => {
                    println!("No --patch given; resealing the unmodified EXE block.");
                    Vec::new()
                }
            };
            let nbytes = exe_patch::apply_exe_patches(&mut block, &patches).unwrap_or_else(|e| {
                eprintln!("apply_exe_patches error: {e}");
                std::process::exit(1);
            });
            for (addr, bytes) in &patches {
                let hex: Vec<String> = bytes.iter().map(|b| format!("{b:02X}")).collect();
                println!(
                    "  patch flash 0x{addr:08X} -> block[0x{:05X}] {} bytes: {}",
                    (addr - exe_patch::EXE_FLASH_BASE) as usize,
                    bytes.len(),
                    hex.join(" ")
                );
            }
            println!("Applied {} patch(es), {} bytes total", patches.len(), nbytes);

            // 2. Layers 0 -> 1 on the raw block
            let rep0 = exe_patch::reseal_exe_block(&mut block).unwrap_or_else(|e| {
                eprintln!("reseal_exe_block error: {e}");
                std::process::exit(1);
            });
            if !rep0.sentinels_ok() {
                eprintln!(
                    "WARNING: sentinels 0x{:08X}/0x{:08X} != 0x{:08X}",
                    rep0.sentinel1,
                    rep0.sentinel2,
                    exe_patch::SENTINEL
                );
            }
            println!(
                "L0 crc32c tail    block[0x{:05X}] (flash 0x{:08X}): 0x{:08X} -> 0x{:08X}",
                rep0.layer0.off, rep0.layer0.flash_addr, rep0.layer0.old, rep0.layer0.new
            );
            println!(
                "L1 BootNfo crc32  block[0x{:05X}] (flash 0x{:08X}): 0x{:08X} -> 0x{:08X}",
                rep0.layer1.off, rep0.layer1.flash_addr, rep0.layer1.old, rep0.layer1.new
            );

            // 3. Embed the resealed block into the VBF payload (structure preserved)
            let mut vbf_out = vbf_raw.clone();
            vbf_out[blk.payload_off..blk.payload_off + blk.len].copy_from_slice(&block);

            // 4. Layers 2 -> 3 on the VBF file
            let rep2 = exe_patch::reseal_exe_vbf(&mut vbf_out).unwrap_or_else(|e| {
                eprintln!("reseal_exe_vbf error: {e}");
                std::process::exit(1);
            });
            for b in &rep2.blocks {
                println!(
                    "L2 VBF block crc16 vbf[0x{:05X}] (block 0x{:08X} len 0x{:X}): 0x{:04X} -> 0x{:04X}",
                    b.crc16_off, b.addr, b.len, b.old, b.new
                );
            }
            println!(
                "L3 VBF file_checksum vbf[0x{:05X}] (ascii hex): 0x{:08X} -> 0x{:08X}",
                rep2.file_checksum_hex_off, rep2.old_file_checksum, rep2.new_file_checksum
            );

            std::fs::write(&out, &vbf_out).unwrap_or_else(|e| {
                eprintln!("failed to write {}: {e}", out.display());
                std::process::exit(1);
            });
            println!("Wrote resealed VBF -> {} ({} bytes)", out.display(), vbf_out.len());

            // 5. Self-verify all 4 layers on the output
            let chk = exe_patch::verify_exe(&vbf_out, Some(&block)).unwrap_or_else(|e| {
                eprintln!("self-verify error: {e}");
                std::process::exit(1);
            });
            println!(
                "Self-verify: {} ({}/{})",
                if chk.all_ok() { "PASS" } else { "FAIL" },
                chk.layers_ok(),
                chk.layers_total()
            );
            if !chk.all_ok() {
                sym.exit(cmd, 3);
            }
        }
        "sim-uds-upload" => {
            const DEFAULT_FG_VBF: &str =
                concat!(env!("CARGO_MANIFEST_DIR"), "/../../firmware/patched/m32r_exe/F1FT-14F397-AG_FRAMEGRABBER.VBF");
            let img_path = if let Some(ref vp) = vbf_path {
                vp.clone()
            } else if exe_explicit {
                exe_path.clone()
            } else {
                PathBuf::from(DEFAULT_FG_VBF)
            };
            let mut emu = IpmaEmu::load_exe(&img_path).unwrap_or_else(|e| {
                eprintln!("Load error ({}): {e}", img_path.display());
                std::process::exit(1);
            });
            sym.attach(&mut emu);
            emu.cpu.trace_stdout = trace;
            emu.cpu.mem.attach_hpi(HpiDevice::new());

            // 1. Populate M32R DRI strip (0x81983C, 16,384 B)
            let dri_src: Vec<u8> = (0..ram::DRI_STRIP_SIZE)
                .map(|idx| ((idx.wrapping_mul(37) ^ (idx >> 5)) & 0xFF) as u8)
                .collect();
            emu.cpu
                .mem
                .write_bytes(ram::DRI_STRIP_ADDR, &dri_src)
                .expect("write DRI strip");

            // 2. Populate DSP DDR2 CCDC frame buffer (0x80000E00, 10-bit unpacked LE uint16 pixels)
            const DSP_FRAME_ADDR: u32 = 0x8000_0E00;
            let mut dsp_src = Vec::with_capacity(dsp_bytes as usize);
            let num_pixels = (dsp_bytes as usize) / 2;
            for p in 0..num_pixels {
                let px: u16 = ((p.wrapping_mul(13) ^ (p >> 3)) & 0x03FF) as u16;
                dsp_src.extend_from_slice(&px.to_le_bytes());
            }
            emu.cpu
                .mem
                .hpi
                .as_mut()
                .unwrap()
                .write_dsp_bytes(DSP_FRAME_ADDR, &dsp_src)
                .expect("write DSP DDR2");

            println!("=== sim-uds-upload: {} (session=0x{:02X}) ===", img_path.display(), uds_session);

            // Window 1: DFI=0x01 M32R RAM DRI strip
            let t0 = Instant::now();
            let dri_res = emu
                .uds_upload(uds_session, 0x01, ram::DRI_STRIP_ADDR, ram::DRI_STRIP_SIZE as u32)
                .unwrap_or_else(|e| {
                    eprintln!("DRI upload failed: {e}");
                    std::process::exit(1);
                });
            let dt_dri = t0.elapsed();
            assert_eq!(dri_res.data, dri_src, "DRI byte-for-byte mismatch!");
            println!(
                "  [DFI=0x01 M32R DRI]  0x{:08X} ({} B): PASS | {} blocks (maxBlockLen={}) | {} pkts / {} insns in {:.2} ms ({:.1} MIPS)",
                ram::DRI_STRIP_ADDR,
                dri_res.data.len(),
                dri_res.blocks,
                dri_res.max_block_len,
                dri_res.packets,
                dri_res.insns,
                dt_dri.as_secs_f64() * 1e3,
                (dri_res.insns as f64) / dt_dri.as_secs_f64().max(1e-9) / 1e6
            );

            // Window 2: DFI=0x02 DSP DDR2 via HPI (0x4F3EC + IRQ lock + OEM HPIA=0 flush)
            let t1 = Instant::now();
            let mut dsp_res = emu
                .uds_upload(uds_session, 0x02, DSP_FRAME_ADDR, dsp_bytes)
                .unwrap_or_else(|e| {
                    eprintln!("DSP HPI upload failed: {e}");
                    std::process::exit(1);
                });
            let dt_dsp = t1.elapsed();
            bswap32_words(&mut dsp_res.data);
            assert_eq!(dsp_res.data, dsp_src, "DSP DDR2 byte-for-byte mismatch after bswap32!");
            let hpi = emu.cpu.mem.hpi.as_ref().unwrap();
            assert_eq!(hpi.read_words, (dsp_bytes as u64) / 4, "HPI read_words mismatch");
            assert_eq!(hpi.flush_count, dsp_res.blocks as u64, "HPI OEM flush_count mismatch");
            println!(
                "  [DFI=0x02 DSP DDR2]  0x{:08X} ({} B): PASS (bswap32 exact) | {} blocks | HPI words={} flushes={} | {} pkts / {} insns in {:.2} ms ({:.1} MIPS)",
                DSP_FRAME_ADDR,
                dsp_res.data.len(),
                dsp_res.blocks,
                hpi.read_words,
                hpi.flush_count,
                dsp_res.packets,
                dsp_res.insns,
                dt_dsp.as_secs_f64() * 1e3,
                (dsp_res.insns as f64) / dt_dsp.as_secs_f64().max(1e-9) / 1e6
            );
        }
        "replay-log" => {
            let lpath = log_path.unwrap_or_else(|| {
                eprintln!("replay-log requires --log PATH");
                std::process::exit(2);
            });
            let t0 = Instant::now();
            let frames = parse_ahb_log(&lpath).unwrap_or_else(|e| {
                eprintln!("Log parse error: {e}");
                std::process::exit(1);
            });
            let parse_ms = t0.elapsed().as_secs_f64() * 1e3;
            println!(
                "Loaded {} HS 0x298 frames ({:.1} s) from {} in {:.1} ms",
                frames.len(),
                frames
                    .last()
                    .and_then(|b| frames.first().map(|a| b.time_s - a.time_s))
                    .unwrap_or(0.0),
                lpath.display(),
                parse_ms
            );
            if frames.is_empty() {
                eprintln!("No HS 0x298 + 0x130 frames found in log.");
                std::process::exit(1);
            }

            // 1. Replay STOCK calibration
            let (stock_cal, _) = load_cal_payload(&cal_path).expect("cal load failed");
            let mut emu_stock =
                IpmaEmu::load_with_cal_bytes(&exe_path, &stock_cal).expect("load failed");
            sym.attach(&mut emu_stock);
            assert!(cpu_try!(emu_stock, emu_stock.run_cal_verify(&cfg), "run_cal_verify failed").passed);
            let dump_s = cpu_try!(emu_stock, emu_stock.run_ahb_cal_load(ahb_rec), "run_ahb_cal_load failed");
            emu_stock
                .init_ahb_runtime_profile(profile, true, 0.04)
                .unwrap();

            let t1 = Instant::now();
            let res_stock = cpu_try!(emu_stock, replay_frames(&mut emu_stock, &frames), "stock replay failed");
            let dt_s = t1.elapsed();
            let agreement = 100.0 * (res_stock.match_ticks as f64) / (res_stock.frames as f64);
            println!(
                "\n=== STOCK Replay (V_ON={:.1} / V_OFF={:.1} km/h, P{profile}={:.1}s) — {:.1} ms ===",
                dump_s.v_on_mps * 3.6,
                dump_s.v_off_mps * 3.6,
                dump_s.profile_confirm_s[(profile as usize).min(2)],
                dt_s.as_secs_f64() * 1e3
            );
            println!(
                "  Real car ON:  {:4} ticks ({:5.1} s) | {:2} transitions",
                res_stock.real_on_ticks,
                (res_stock.real_on_ticks as f64) * 0.04,
                res_stock.real_transitions.len()
            );
            println!(
                "  Emu stock ON: {:4} ticks ({:5.1} s) | {:2} transitions | Frame agreement: {:.2}%",
                res_stock.emu_on_ticks,
                (res_stock.emu_on_ticks as f64) * 0.04,
                res_stock.emu_transitions.len(),
                agreement
            );
            println!("  Real car HS 0x298 transitions:");
            for tr in res_stock.real_transitions.iter().take(20) {
                println!(
                    "    t={:6.2}s  {}->{}  v={:5.1} km/h  b6=0x{:02X}",
                    tr.time_s, tr.from, tr.to, tr.speed_kmh, tr.light_class
                );
            }
            println!("  Emulated M32R STOCK transitions:");
            for tr in res_stock.emu_transitions.iter().take(20) {
                println!(
                    "    t={:6.2}s  {}->{}  v={:5.1} km/h  b6=0x{:02X}",
                    tr.time_s, tr.from, tr.to, tr.speed_kmh, tr.light_class
                );
            }

            // 2. If patch flags were provided, replay PATCHED calibration side-by-side!
            if has_patch_flags {
                let mut patched_cal = stock_cal;
                patch_cal_bytes(&mut patched_cal, &patch_spec).expect("patch failed");
                let mut emu_p =
                    IpmaEmu::load_with_cal_bytes(&exe_path, &patched_cal).expect("load failed");
                sym.attach(&mut emu_p);
                assert!(
                    cpu_try!(emu_p, emu_p.run_cal_verify(&cfg), "run_cal_verify failed").passed,
                    "patched cal failed 0xAD1B4"
                );
                let dump_p = cpu_try!(emu_p, emu_p.run_ahb_cal_load(ahb_rec), "run_ahb_cal_load failed");
                cpu_try!(emu_p, emu_p.init_ahb_runtime_profile(profile, true, 0.04), "init_ahb_runtime_profile failed");

                let res_p = cpu_try!(emu_p, replay_frames(&mut emu_p, &frames), "patched replay failed");
                let delta_s = ((res_p.emu_on_ticks as isize) - (res_stock.emu_on_ticks as isize))
                    as f64
                    * 0.04;
                println!(
                    "\n=== PATCHED Replay (V_ON={:.1} / V_OFF={:.1} km/h, P{profile}={:.1}s) ===",
                    dump_p.v_on_mps * 3.6,
                    dump_p.v_off_mps * 3.6,
                    dump_p.profile_confirm_s[(profile as usize).min(2)]
                );
                println!(
                    "  Emu patched ON: {:4} ticks ({:5.1} s) | {:2} transitions | Delta vs stock: {:+.2} s",
                    res_p.emu_on_ticks,
                    (res_p.emu_on_ticks as f64) * 0.04,
                    res_p.emu_transitions.len(),
                    delta_s
                );
                for tr in res_p.emu_transitions.iter().take(20) {
                    println!(
                        "    t={:6.2}s  {}->{}  v={:5.1} km/h  b6=0x{:02X}",
                        tr.time_s, tr.from, tr.to, tr.speed_kmh, tr.light_class
                    );
                }
            }
        }
        "batch-replay" => {
            let dpath = dir_path.unwrap_or_else(|| {
                eprintln!("batch-replay requires --dir DIR");
                std::process::exit(2);
            });
            let mut log_files: Vec<PathBuf> = std::fs::read_dir(&dpath)
                .unwrap_or_else(|e| {
                    eprintln!("Failed reading dir {}: {e}", dpath.display());
                    std::process::exit(1);
                })
                .filter_map(|e| e.ok().map(|x| x.path()))
                .filter(|p| {
                    p.is_file()
                        && p.extension().and_then(|s| s.to_str()) == Some("log")
                        && p.file_name()
                            .and_then(|s| s.to_str())
                            .map(|n| n.starts_with(&prefix))
                            .unwrap_or(false)
                })
                .collect();
            log_files.sort();

            let (stock_cal, _) = load_cal_payload(&cal_path).expect("cal load failed");
            let presets: &[(&str, Option<(f32, f32, f32)>)] = &[
                ("Stock (40/31, 4.0s)", None),
                ("Conserv (35/28, 2.5s)", Some((35.0, 28.0, 2.5))),
                ("Balanced (35/25, 2.0s)", Some((35.0, 25.0, 2.0))),
                ("Fast (30/22, 1.5s)", Some((30.0, 22.0, 1.5))),
            ];

            // Pre-build & verify calibration bytes for all 4 presets once
            let mut preset_cals: Vec<(&str, Vec<u8>)> = Vec::new();
            for &(name, params) in presets {
                let mut cal = stock_cal.clone();
                if let Some((v_on, v_off, t_s)) = params {
                    let spec = AhbPatchSpec {
                        ahb_records: vec![0, 1, 2],
                        v_on_kmh: Some(v_on),
                        v_off_kmh: Some(v_off),
                        dark_confirm_s: Some(t_s),
                        ..Default::default()
                    };
                    patch_cal_bytes(&mut cal, &spec).expect("preset patch failed");
                }
                let mut emu = IpmaEmu::load_with_cal_bytes(&exe_path, &cal).expect("load failed");
                sym.attach(&mut emu);
                assert!(cpu_try!(emu, emu.run_cal_verify(&cfg), "run_cal_verify failed").passed, "{name} failed 0xAD1B4");
                preset_cals.push((name, cal));
            }

            let t_all = Instant::now();
            println!(
                "{:<32} {:>6} {:>6} | {:>6} {:>6} | {:>7} {:>7} {:>7} | {:>5}/{:>5}/{:>5}/{:>5}",
                "Log", "Dur(s)", "RealON", "StkON", "Match%", "Con+s", "Bal+s", "Fst+s", "F<2s", "C", "B", "F"
            );
            println!("{}", "-".repeat(118));

            let mut tot_frames = 0usize;
            let mut tot_match = 0usize;
            let mut tot_real_on = 0usize;
            let mut tot_preset_on = [0usize; 4];
            let mut tot_preset_tr = [0usize; 4];
            let mut tot_preset_sf = [0usize; 4];
            let mut active_logs = 0usize;

            for lf in &log_files {
                let frames = match parse_ahb_log(lf) {
                    Ok(f) if !f.is_empty() => f,
                    _ => continue,
                };
                // Skip pure daytime logs with zero dark (0x09/0x02/0x06) frames
                let dark_cnt = frames.iter().filter(|f| f.light_class != 0x08).count();
                if dark_cnt < 25 {
                    continue;
                }
                active_logs += 1;

                let mut results = Vec::with_capacity(4);
                for &(_name, ref cal) in &preset_cals {
                    let mut emu = IpmaEmu::load_with_cal_bytes(&exe_path, cal).unwrap();
                    sym.attach(&mut emu);
                    cpu_try!(emu, emu.run_cal_verify(&cfg), "run_cal_verify failed");
                    cpu_try!(emu, emu.run_ahb_cal_load(ahb_rec), "run_ahb_cal_load failed");
                    cpu_try!(emu, emu.init_ahb_runtime_profile(profile, true, 0.04), "init_ahb_runtime_profile failed");
                    let r = cpu_try!(emu, replay_frames(&mut emu, &frames), "replay failed");
                    results.push(r);
                }

                let r0 = &results[0];
                let agree = 100.0 * (r0.match_ticks as f64) / (r0.frames as f64);
                let real_s = (r0.real_on_ticks as f64) * 0.04;
                let stk_s = (r0.emu_on_ticks as f64) * 0.04;
                let d1 = ((results[1].emu_on_ticks as isize) - (r0.emu_on_ticks as isize)) as f64 * 0.04;
                let d2 = ((results[2].emu_on_ticks as isize) - (r0.emu_on_ticks as isize)) as f64 * 0.04;
                let d3 = ((results[3].emu_on_ticks as isize) - (r0.emu_on_ticks as isize)) as f64 * 0.04;

                let short_name = lf.file_name().and_then(|s| s.to_str()).unwrap_or("?");
                println!(
                    "{:<32} {:>6.1} {:>6.1} | {:>6.1} {:>5.1}% | {:>+7.1} {:>+7.1} {:>+7.1} | {:>5}/{:>5}/{:>5}/{:>5}",
                    short_name,
                    r0.duration_s,
                    real_s,
                    stk_s,
                    agree,
                    d1,
                    d2,
                    d3,
                    r0.emu_short_flashes_lt2s,
                    results[1].emu_short_flashes_lt2s,
                    results[2].emu_short_flashes_lt2s,
                    results[3].emu_short_flashes_lt2s,
                );

                tot_frames += r0.frames;
                tot_match += r0.match_ticks;
                tot_real_on += r0.real_on_ticks;
                for idx_p in 0..4 {
                    tot_preset_on[idx_p] += results[idx_p].emu_on_ticks;
                    tot_preset_tr[idx_p] += results[idx_p].emu_transitions.len();
                    tot_preset_sf[idx_p] += results[idx_p].emu_short_flashes_lt2s;
                }
            }

            println!("{}", "-".repeat(118));
            let tot_agree = if tot_frames > 0 {
                100.0 * (tot_match as f64) / (tot_frames as f64)
            } else {
                0.0
            };
            println!(
                "TOTAL ({} night logs, {} frames = {:.1} min) in {:.2} s | Stock vs Real agreement: {:.2}%",
                active_logs,
                tot_frames,
                (tot_frames as f64) * 0.04 / 60.0,
                t_all.elapsed().as_secs_f64(),
                tot_agree
            );
            println!(
                "  Real Car:               ON={:6.1} s",
                (tot_real_on as f64) * 0.04
            );
            for (idx_p, &(name, _)) in presets.iter().enumerate() {
                let on_s = (tot_preset_on[idx_p] as f64) * 0.04;
                let delta_s = ((tot_preset_on[idx_p] as isize) - (tot_preset_on[0] as isize)) as f64 * 0.04;
                let pct = if tot_preset_on[0] > 0 {
                    100.0 * delta_s / ((tot_preset_on[0] as f64) * 0.04)
                } else {
                    0.0
                };
                println!(
                    "  {:<24} ON={:6.1} s ({:+6.1} s / {:+5.1}%) | transitions={:3} | short<2s flashes={:2}",
                    name, on_s, delta_s, pct, tot_preset_tr[idx_p], tot_preset_sf[idx_p]
                );
            }
        }
        "bench" => {
            let mut emu = IpmaEmu::load(&exe_path, &cal_path).expect("load failed");
            sym.attach(&mut emu);
            let t0 = Instant::now();
            let mut total_insns = 0u64;
            for _ in 0..iters {
                let rep = cpu_try!(emu, emu.run_cal_verify(&cfg), "cal verify failed");
                assert!(rep.passed);
                total_insns += rep.insns;
            }
            let dt = t0.elapsed();
            println!(
                "Bench: {} x 0xAD1B4 = {} M32R insns in {:.3} s => {:.1} MIPS ({:.3} ms/run)",
                iters,
                total_insns,
                dt.as_secs_f64(),
                (total_insns as f64) / dt.as_secs_f64() / 1e6,
                dt.as_secs_f64() * 1e3 / (iters as f64)
            );
        }
        _ => {
            print_usage();
            std::process::exit(2);
        }
    }
    sym.finish(cmd);
}
