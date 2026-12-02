//! Symbol-table integration tests: TSV parsing, entry bitset / containing lookups, call
//! tracing, exclusive/inclusive profiling, symbolic backtraces, `disasm` annotation and the
//! "no symbols = bit-identical emulation" regression guard.

use std::cell::RefCell;
use std::io::Write;
use std::path::Path;
use std::process::Command;
use std::rc::Rc;
use std::sync::Arc;

use m32r_emu::cpu::{Cpu, CpuState, HookAction, REG_LR, REG_SP, RETURN_SENTINEL};
use m32r_emu::ipma::IpmaEmu;
use m32r_emu::mem::{MemoryBus, FLASH_BASE};
use m32r_emu::syms::{
    format_backtrace, listing_line_addr, CallProfile, SharedWriter, Symbol, SymbolTable, MAX_CALL_DEPTH,
};

const REPO_SYMBOLS: &str = concat!(env!("CARGO_MANIFEST_DIR"), "/../../docs/re/m32r_symbols.tsv");
const REPO_LST: &str = concat!(env!("CARGO_MANIFEST_DIR"), "/../../tools/dsp_work/WS5/host.lst");
const EXE_PATH: &str =
    concat!(env!("CARGO_MANIFEST_DIR"), "/../../firmware/stock/extracted/F1FT-14F397-AG.block00.0x00010000.bin");
const CAL_PATH: &str =
    concat!(env!("CARGO_MANIFEST_DIR"), "/../../firmware/stock/extracted/F1FT-14F398-AG.block00.0x00902000.bin");

fn have(paths: &[&str]) -> bool {
    let ok = paths.iter().all(|p| Path::new(p).exists());
    if !ok {
        eprintln!("skipping: missing one of {paths:?}");
    }
    ok
}

/// In-memory trace sink.
#[derive(Clone, Default)]
struct Buf(Rc<RefCell<Vec<u8>>>);

impl Write for Buf {
    fn write(&mut self, b: &[u8]) -> std::io::Result<usize> {
        self.0.borrow_mut().extend_from_slice(b);
        Ok(b.len())
    }
    fn flush(&mut self) -> std::io::Result<()> {
        Ok(())
    }
}

impl Buf {
    fn text(&self) -> String {
        String::from_utf8(self.0.borrow().clone()).unwrap()
    }
}

// --------------------------------------------------------------------------------------------
// Synthetic M32R program
//
//   0x10000 main:   mv r8,lr || nop ; bl.l func_a ; bl.l func_b ; mv lr,r8 || nop ; jmp lr || nop
//   0x10020 func_a: mv r9,lr || nop ; bl.l func_b ; mv lr,r9 || nop ; jmp lr || nop
//   0x10040 func_b: ldi8 r3,#1 || nop ; ldi8 r3,#2 || nop ; jmp lr || nop
//   0x10060 func_c: bra.l func_b                          (tail call)
//   0x10080 main2:  mv r8,lr || nop ; bl.l func_c ; mv lr,r8 || nop ; jmp lr || nop
// --------------------------------------------------------------------------------------------

const NOP2: u32 = 0x7000_7000;

fn synthetic_program() -> Vec<u8> {
    let mut words = vec![NOP2; 0x28];
    let put = |w: &mut Vec<u32>, addr: u32, v: &[u32]| {
        let i = ((addr - FLASH_BASE) / 4) as usize;
        w[i..i + v.len()].copy_from_slice(v);
    };
    put(&mut words, 0x10000, &[0x188E_F000, 0xFE00_0007, 0xFE00_000E, 0x1E88_F000, 0x1FCE_F000]);
    put(&mut words, 0x10020, &[0x198E_F000, 0xFE00_0007, 0x1E89_F000, 0x1FCE_F000]);
    put(&mut words, 0x10040, &[0x6301_F000, 0x6302_F000, 0x1FCE_F000]);
    put(&mut words, 0x10060, &[0xFFFF_FFF8]);
    put(&mut words, 0x10080, &[0x188E_F000, 0xFEFF_FFF7, 0x1E88_F000, 0x1FCE_F000]);
    words.iter().flat_map(|w| w.to_be_bytes()).collect()
}

const SYNTH_TSV: &str = "addr\tend_addr\tsize\tname\tlayer\tsubsystem\tconfidence\tnotes\n\
0x00010000\t0x00010020\t32\tmain\tTEST\tT\tVERIFIED\tentry\n\
0x00010020\t0x00010040\t32\tfunc_a\tTEST\tT\tVERIFIED\t\n\
0x00010040\t0x00010060\t32\tfunc_b\tTEST\tT\tINFERRED\tleaf\n\
0x00010060\t0x00010080\t32\tfunc_c\tTEST\tT\tINFERRED\ttail caller\n\
0x00010080\t0x000100A0\t32\tmain2\tTEST\tT\tINFERRED\t\n";

fn synth_cpu() -> (Cpu, Arc<SymbolTable>) {
    let mut mem = MemoryBus::new();
    mem.load_flash(FLASH_BASE, &synthetic_program()).unwrap();
    let mut cpu = Cpu::new(mem);
    cpu.state.r[REG_SP] = 0x0081_0000;
    let table = Arc::new(SymbolTable::parse_tsv(SYNTH_TSV).unwrap());
    (cpu, table)
}

// ------------------------------------------------------------------------------------ parsing

#[test]
fn repo_symbol_table_parses_cleanly() {
    if !have(&[REPO_SYMBOLS]) {
        return;
    }
    let t = SymbolTable::load_tsv(Path::new(REPO_SYMBOLS)).expect("repo TSV must parse");
    assert!(t.len() >= 3000, "only {} symbols", t.len());
    assert_eq!(t.skipped_rows, 0, "repo TSV has unparsable/duplicate rows");
    let syms = t.symbols();
    assert!(syms[0].addr >= FLASH_BASE);
    assert!(syms.windows(2).all(|w| w[0].addr < w[1].addr), "not strictly ascending");
    assert!(syms.iter().all(|s| s.end_addr > s.addr), "empty symbol range");
    for (i, s) in syms.iter().enumerate() {
        assert!(t.is_entry(s.addr), "bitset misses {}", s.name);
        assert_eq!(t.entry_index(s.addr), Some(i));
        assert_eq!(t.containing_index(s.addr), Some(i));
    }
    let cal = t.entry_index(0x000A_D1B4).map(|i| t.symbol(i)).expect("0xAD1B4");
    assert_eq!(cal.name, "CAL_record_apply");
    assert_eq!(cal.confidence, "VERIFIED");
    assert!(cal.size() >= 0x100, "CAL_record_apply range collapsed: {} B", cal.size());
    assert_eq!(t.format_addr(0x000A_D1B8), "CAL_record_apply+0x4");
    assert_eq!(t.format_addr(0x0002_50D0), "COM_HS_0x298_TX_builder");
    assert_eq!(t.by_name("COM_HS_0x298_TX_builder").unwrap().addr, 0x0002_50D0);
}

#[test]
fn tolerant_header_extra_and_missing_columns() {
    // BOM, comments, upper-case + re-ordered header, an extra column, no end_addr, size only
    // on some rows, decimal + hex addresses, a garbage row, a duplicate entry.
    let tsv = "\u{FEFF}# generated by a test\n\
               \n\
               Name\tSIZE\tExtra_Col\tAddress\tConfidence\n\
               alpha\t\tx\t0x00010000\tVERIFIED\n\
               beta\t16\ty\t65568\tINFERRED\n\
               not_an_address\t4\tz\tzzz\t\n\
               gamma\t\tw\t0x00010040\t\n\
               alpha_dup\t\tq\t0x00010000\t\n";
    let t = SymbolTable::parse_tsv(tsv).unwrap();
    assert_eq!(t.len(), 3);
    assert_eq!(t.skipped_rows, 2, "garbage row + duplicate address");
    let s = t.symbols();
    assert_eq!((s[0].name.as_str(), s[0].addr, s[0].end_addr), ("alpha", 0x10000, 0x10020)); // next entry
    assert_eq!((s[1].name.as_str(), s[1].addr, s[1].end_addr), ("beta", 0x10020, 0x10030)); // from size
    assert_eq!((s[2].name.as_str(), s[2].end_addr), ("gamma", 0x10044)); // last: +4
    assert_eq!(s[0].confidence, "VERIFIED");
    assert_eq!(s[1].layer, "");
    // gap between beta's end and gamma: not covered
    assert_eq!(t.format_addr(0x10034), "0x00010034");
    // Missing name column -> sub_XXXXXXXX
    let t2 = SymbolTable::parse_tsv("start\n0x00020000\n").unwrap();
    assert_eq!(t2.symbol(0).name, "sub_00020000");
}

#[test]
fn rejects_non_tsv_input() {
    assert!(SymbolTable::parse_tsv("").is_err());
    assert!(SymbolTable::parse_tsv("# only a comment\n").is_err());
    assert!(SymbolTable::parse_tsv("name\tsize\nfoo\t4\n").is_err(), "no address column");
    assert!(SymbolTable::parse_tsv("addr\tname\nxyz\tfoo\n").is_err(), "no parsable rows");
    assert!(SymbolTable::parse_tsv("addr name size\n0x10000 a 4\n").is_err(), "not tab separated");
    assert!(SymbolTable::parse_tsv("addr\tname\n0x10000\tf\0oo\n").is_err(), "NUL bytes");
    // A binary file on disk (the stock EXE image, or synthetic bytes) must fail without panicking.
    let dir = std::env::temp_dir().join(format!("m32r_syms_test_{}", std::process::id()));
    std::fs::create_dir_all(&dir).unwrap();
    let bin = dir.join("garbage.tsv");
    std::fs::write(&bin, [0xFFu8, 0xFE, 0x00, 0x81, 0x09, 0x0A, 0xC3, 0x28]).unwrap();
    assert!(SymbolTable::load_tsv(&bin).is_err());
    assert!(SymbolTable::load_tsv(&dir.join("does_not_exist.tsv")).is_err());
    let _ = std::fs::remove_dir_all(&dir);
}

#[test]
fn data_vs_code_heuristic_matches_python_exporter() {
    let tsv = "addr\tname\tlayer\tsize\tkind\n\
               0x10000\tboot_hdr_magic\tBOOT\t4\t\n\
               0x10010\tg_counter\tAPP\t4\t\n\
               0x10020\tcan_id_table\tAPP\t4\t\n\
               0x10030\trx_buf\tAPP\t4\t\n\
               0x10040\trx_bufx\tAPP\t4\t\n\
               0x10050\tcrc_tbl_init\tAPP\t4\t\n\
               0x10060\tsub_00010060\tAPP\t4\t\n\
               0x10070\tbootnfo\tBOOT_INFO\t16\t\n\
               0x10080\tsome_table\tAPP\t4\tcode\n";
    let t = SymbolTable::parse_tsv(tsv).unwrap();
    let code: Vec<(String, bool)> = t.symbols().iter().map(|s| (s.name.clone(), s.is_code)).collect();
    let expect = [
        ("boot_hdr_magic", false),
        ("g_counter", false),
        ("can_id_table", false),
        ("rx_buf", false),
        ("rx_bufx", true),
        ("crc_tbl_init", false),
        ("sub_00010060", true),
        ("bootnfo", false),
        ("some_table", true), // explicit kind column wins
    ];
    for (got, want) in code.iter().zip(expect.iter()) {
        assert_eq!((got.0.as_str(), got.1), *want);
    }
}

// ----------------------------------------------------------------------------------- lookups

#[test]
fn bitset_exact_and_containing_lookups() {
    let syms = vec![
        Symbol { addr: 0x10000, end_addr: 0x10010, name: "f1".into(), layer: String::new(), subsystem: String::new(),
                 confidence: String::new(), notes: String::new(), callers_count: 0, callees_count: 0, is_code: true },
        Symbol { addr: 0x000F_4E34, end_addr: 0x000F_4E38, name: "last_word".into(), ..sym0() },
        Symbol { addr: 0x000F_4E38, end_addr: 0x000F_4E40, name: "past_bitset".into(), ..sym0() },
        Symbol { addr: 0x0080_0000, end_addr: 0x0080_0100, name: "ram_thunk".into(), ..sym0() },
        Symbol { addr: 0x0001_0102, end_addr: 0x0001_0108, name: "unaligned".into(), ..sym0() },
    ];
    let t = SymbolTable::from_symbols(syms);
    // In-bitset, aligned
    assert!(t.is_entry(0x10000));
    assert!(!t.is_entry(0x10004) && !t.is_entry(0x10002));
    assert!(t.is_entry(0x000F_4E34), "last bitset word");
    // Fallback paths: past the bitset, RAM, unaligned
    assert!(t.is_entry(0x000F_4E38));
    assert!(t.is_entry(0x0080_0000));
    assert!(t.is_entry(0x0001_0102));
    assert!(!t.is_entry(0x0000_0000) && !t.is_entry(0xFFFF_FFF0) && !t.is_entry(0x0001_0100));
    let idx = |name: &str| t.symbols().iter().position(|s| s.name == name);
    assert_eq!(t.entry_index(0x0080_0000), idx("ram_thunk"));
    assert_eq!(t.entry_index(0x10008), None);
    // Containing lookups + formatting
    assert_eq!(t.format_addr(0x10000), "f1");
    assert_eq!(t.format_addr(0x1000C), "f1+0xC");
    assert_eq!(t.format_addr(0x10010), "0x00010010", "end is exclusive");
    assert_eq!(t.format_addr(0x0080_00FC), "ram_thunk+0xFC");
    assert_eq!(t.format_addr(0x0001_0106), "unaligned+0x4");
    assert_eq!(t.format_addr(0x0000_FFFC), "0x0000FFFC");
    assert_eq!(t.resolve(0x10004), t.format_addr(0x10004));
}

fn sym0() -> Symbol {
    Symbol {
        addr: 0,
        end_addr: 0,
        name: String::new(),
        layer: String::new(),
        subsystem: String::new(),
        confidence: String::new(),
        notes: String::new(),
        callers_count: 0,
        callees_count: 0,
        is_code: true,
    }
}

// ------------------------------------------------------------------------- tracing/profiling

#[test]
fn call_trace_and_exclusive_inclusive_profile() {
    let (mut cpu, table) = synth_cpu();
    cpu.attach_symbols(table);
    let buf = Buf::default();
    assert!(cpu.enable_call_profile(Some(Box::new(buf.clone()))));
    cpu.call(0x10000, &[], 100).unwrap();
    assert_eq!(cpu.state.r[3], 2);
    assert_eq!(cpu.state.packets, 15);
    assert_eq!(cpu.state.insns, 27);

    let cp = cpu.take_call_profile().unwrap();
    let st = |n: &str| cp.stats_for(n).unwrap();
    // calls
    assert_eq!((st("main").calls, st("func_a").calls, st("func_b").calls), (1, 1, 2));
    assert_eq!(cp.total_calls, 4);
    assert_eq!(cp.max_depth, 3);
    // exclusive packets / insns
    assert_eq!((st("main").excl_packets, st("func_a").excl_packets, st("func_b").excl_packets), (5, 4, 6));
    assert_eq!((st("main").excl_insns, st("func_a").excl_insns, st("func_b").excl_insns), (8, 7, 12));
    assert_eq!(cp.total_excl_packets(), 15);
    assert_eq!(cp.total_excl_insns(), 27);
    assert_eq!(cp.unattributed_packets, 0);
    // inclusive
    assert_eq!((st("main").incl_packets, st("main").incl_insns), (15, 27));
    assert_eq!((st("func_a").incl_packets, st("func_a").incl_insns), (7, 13));
    assert_eq!((st("func_b").incl_packets, st("func_b").incl_insns), (6, 12));
    // ranking
    let top = cp.top(10);
    assert_eq!(top.iter().map(|r| r.name.as_str()).collect::<Vec<_>>(), ["func_b", "main", "func_a"]);
    let report = cp.report(10, "synthetic");
    assert!(report.contains("=== symbol profile synthetic: 15 packets / 27 insns | 4 calls into 3 functions"));
    assert!(report.contains("func_b") && report.contains("@0x00010040"));
    drop(cp);

    let text = buf.text();
    let lines: Vec<&str> = text.lines().collect();
    assert_eq!(
        lines,
        [
            format!("{:>10} -> main  (from 0xFFFFFFEC)", 0),
            format!("{:>10}   -> func_a  (from main+0x4)", 2),
            format!("{:>10}     -> func_b  (from func_a+0x4)", 4),
            format!("{:>10}     <- func_b r0=0x00000000", 7),
            format!("{:>10}   <- func_a r0=0x00000000", 9),
            format!("{:>10}   -> func_b  (from main+0x8)", 10),
            format!("{:>10}   <- func_b r0=0x00000000", 13),
            format!("{:>10} <- main r0=0x00000000  (harness return)", 15),
        ]
    );
}

#[test]
fn tail_call_replaces_frame() {
    let (mut cpu, table) = synth_cpu();
    cpu.attach_symbols(table);
    let buf = Buf::default();
    cpu.enable_call_profile(Some(Box::new(buf.clone())));
    cpu.call(0x10080, &[], 100).unwrap();
    let cp = cpu.take_call_profile().unwrap();
    let st = |n: &str| cp.stats_for(n).unwrap();
    assert_eq!((st("main2").calls, st("func_c").calls, st("func_b").calls), (1, 1, 1));
    assert_eq!((st("main2").excl_packets, st("func_c").excl_packets, st("func_b").excl_packets), (4, 1, 3));
    assert_eq!(st("func_c").incl_packets, 1, "tail-calling frame closes at the jump");
    assert_eq!(st("main2").incl_packets, 8);
    assert_eq!(cp.max_depth, 2, "tail call must not deepen the stack");
    let text = buf.text();
    assert!(text.contains("=> func_b  (from main2+0x4, tail)"), "{text}");
    assert!(text.contains("<- func_c r0=0x00000000  (tail call)"), "{text}");
}

fn feed(cp: &mut CallProfile, st: &mut CpuState, pc: u32, lr: u32, sp: u32) {
    st.pc = pc;
    st.r[REG_LR] = lr;
    st.r[REG_SP] = sp;
    cp.on_packet(st);
    st.packets += 1;
    st.insns += 1;
}

#[test]
fn recursion_loopback_and_depth_cap() {
    let t = Arc::new(SymbolTable::parse_tsv("addr\tsize\tname\n0x10000\t256\trec\n0x10100\t16\tother\n").unwrap());
    let mut cp = CallProfile::new(Arc::clone(&t));
    let mut st = CpuState::new();
    let mut sp = 0x0081_0000u32;
    // Recursion from one call site: LR repeats, SP keeps dropping -> every entry is a call.
    feed(&mut cp, &mut st, 0x10000, RETURN_SENTINEL, sp);
    for _ in 1..300 {
        sp -= 8;
        feed(&mut cp, &mut st, 0x10010, 0x10014, sp); // body (pushes lr)
        feed(&mut cp, &mut st, 0x10000, 0x10014, sp); // bl rec
    }
    let s = cp.stats_for("rec").unwrap();
    assert_eq!(s.calls, 300);
    assert_eq!(cp.max_depth, MAX_CALL_DEPTH);
    assert_eq!(cp.frames_dropped, (300 - MAX_CALL_DEPTH) as u64);
    assert_eq!(cp.depth(), MAX_CALL_DEPTH);
    // Return of the innermost activation: pc == ret.
    feed(&mut cp, &mut st, 0x10014, 0, sp);
    assert_eq!(cp.depth(), MAX_CALL_DEPTH - 1);
    // A branch back to the same function's entry at the same SP with the same LR is a loop.
    let top_sp = cp.frames().last().unwrap().sp;
    let top_ret = cp.frames().last().unwrap().ret;
    feed(&mut cp, &mut st, 0x10000, top_ret, top_sp);
    assert_eq!(cp.stats_for("rec").unwrap().calls, 300, "loop-back counted as a call");
    // SP above every frame's entry SP unwinds them all (missed returns / longjmp).
    feed(&mut cp, &mut st, 0x10100 - 4, 0, 0x0090_0000);
    assert_eq!(cp.depth(), 0);
    // The packet just executed is charged at the next transition / unwind.
    assert_eq!(cp.total_excl_packets(), st.packets - 1);
    cp.unwind_all(&st);
    assert_eq!(cp.total_excl_packets(), st.packets);
    assert_eq!(cp.unattributed_packets, 1);
    let s = cp.stats_for("rec").unwrap();
    assert!(s.incl_packets <= st.packets && s.incl_packets > 0);
}

#[test]
fn merge_and_sink_aggregate_on_drop() {
    let (mut cpu, table) = synth_cpu();
    let sink = Rc::new(RefCell::new(CallProfile::new(Arc::clone(&table))));
    for _ in 0..3 {
        let (mut c, _) = synth_cpu();
        c.attach_symbols(Arc::clone(&table));
        c.enable_call_profile(None);
        c.calls.as_deref_mut().unwrap().set_sink(Some(Rc::clone(&sink)));
        c.call(0x10000, &[], 100).unwrap();
        // `c` (and its CallProfile) dropped here -> merged into the sink
    }
    let agg = sink.borrow();
    assert_eq!(agg.stats_for("func_b").unwrap().calls, 6);
    assert_eq!(agg.stats_for("main").unwrap().incl_packets, 45);
    assert_eq!(agg.total_excl_packets(), 45);
    drop(agg);
    // A shared writer funnels several instances into one stream.
    let buf = Buf::default();
    let sw = SharedWriter::new(Box::new(buf.clone()));
    cpu.attach_symbols(Arc::clone(&table));
    cpu.enable_call_profile(Some(Box::new(sw.clone())));
    cpu.call(0x10000, &[], 100).unwrap();
    drop(cpu.take_call_profile());
    assert_eq!(buf.text().lines().count(), 8);
}

#[test]
fn trace_limit_suppresses_after_n_lines() {
    let (mut cpu, table) = synth_cpu();
    cpu.attach_symbols(table);
    let buf = Buf::default();
    cpu.enable_call_profile(Some(Box::new(buf.clone())));
    cpu.calls.as_deref_mut().unwrap().trace_limit = 3;
    cpu.call(0x10000, &[], 100).unwrap();
    let text = buf.text();
    assert_eq!(text.lines().count(), 4, "{text}");
    assert!(text.lines().last().unwrap().contains("call trace limit (3) reached"));
    // Profiling still sees every call.
    assert_eq!(cpu.take_call_profile().unwrap().total_calls, 4);
}

// -------------------------------------------------------------------------------- backtraces

#[test]
fn backtrace_formatting() {
    let t = SymbolTable::parse_tsv("addr\tend_addr\tname\n0x10000\t0x10010\tf1\n0x10010\t0x10040\tf2\n").unwrap();
    let hist = [0x10000, 0x10004, 0x10010, 0x10014, 0x10018, 0x20000];
    let bt = format_backtrace(&t, &hist);
    assert_eq!(
        bt,
        "== symbol backtrace (recent PCs, newest first) ==\n\
         \x20 #0  0x00020000  0x00020000\n\
         \x20 #1  0x00010018  f2+0x8   (3 pkts in this function)\n\
         \x20 #2  0x00010004  f1+0x4   (2 pkts in this function)\n"
    );
}

#[test]
fn crash_produces_symbolic_backtrace_and_call_stack() {
    let (mut cpu, table) = synth_cpu();
    assert!(cpu.symbolic_backtrace().is_none(), "no symbols -> no backtrace");
    cpu.add_hook(0x10044, |_, _| -> Result<HookAction, String> { Err("boom".into()) });
    cpu.attach_symbols(table);
    let err = cpu.call(0x10000, &[], 100).unwrap_err();
    assert!(err.to_string().contains("PC=0x00010044: hook error: boom"));
    let bt_ring_only = cpu.symbolic_backtrace().unwrap();
    assert!(bt_ring_only.starts_with("== symbol backtrace"));
    assert!(bt_ring_only.contains("#0  0x00010044  func_b+0x4"), "{bt_ring_only}");
    assert!(bt_ring_only.contains("func_a+0x4") && bt_ring_only.contains("main+0x4"));
    assert!(!bt_ring_only.contains("call stack"), "no profile -> ring only");

    // With call tracking the true call stack is appended.
    let (mut cpu, table) = synth_cpu();
    cpu.add_hook(0x10044, |_, _| -> Result<HookAction, String> { Err("boom".into()) });
    cpu.attach_symbols(table);
    cpu.enable_call_profile(None);
    cpu.call(0x10000, &[], 100).unwrap_err();
    let bt = cpu.symbolic_backtrace().unwrap();
    let stack = bt.split("== call stack (innermost first) ==\n").nth(1).expect(&bt);
    assert_eq!(
        stack,
        "  #0  0x00010044  func_b+0x4\n\
         \x20 #1  0x00010024  func_a+0x4   (called func_b)\n\
         \x20 #2  0x00010004  main+0x4   (called func_a)\n\
         \x20 #3  0xFFFFFFEC  0xFFFFFFEC   (called main)\n"
    );
}

// ------------------------------------------------------------------------------------ disasm

const SYNTH_LST: &str = "\
0x00010000  18 8e f0 00  mv r8,lr || nop
0x00010004  fe 00 00 07  bl.l 0x00010020
0x00010008  fe 00 00 0e  bl.l 0x00010040
0x0001000C  1e 88 f0 00  mv lr,r8 || nop
0x00010010  7f 02 f0 00  bra.s 0x00010018 || nop
0x00010014  e1 01 00 60  ld24 r1,#0x010060
0x00010018  1f ce f0 00  jmp lr || nop
0x00010020  19 8e f0 00  mv r9,lr || nop
0x00010024  fe 00 00 07  bl.l 0x00010040
0x00010028  1e 89 f0 00  mv lr,r9 || nop
0x0001002C  1f ce f0 00  jmp lr || nop
0x00010040  63 01 f0 00  ldi8 r3,#1 || nop
";

#[test]
fn disasm_annotation() {
    let t = SymbolTable::parse_tsv(SYNTH_TSV).unwrap();
    let out = t.annotate_listing(SYNTH_LST, 0x10000, 0x10030);
    let lines: Vec<&str> = out.lines().collect();
    // Function headers appear exactly once per entry, before the entry line.
    assert_eq!(out.matches("; ==== main ").count(), 1);
    assert_eq!(out.matches("; ==== func_a ").count(), 1);
    assert!(!out.contains("func_b  0x"), "func_b is outside the window");
    let hdr = lines.iter().position(|l| l.starts_with("; ==== main ")).unwrap();
    assert!(lines[hdr].contains("0x00010000..0x00010020 (32 B)  [VERIFIED]  TEST/T"));
    assert_eq!(lines[hdr + 1], ";      entry");
    assert!(lines[hdr + 2].starts_with("0x00010000  18 8e f0 00  mv r8,lr || nop"));
    // bl targets resolved; intra-function branch left alone; function pointer marked.
    let find = |a: &str| *lines.iter().find(|l| l.starts_with(a)).unwrap();
    assert!(find("0x00010004").ends_with("; -> func_a"));
    assert!(find("0x00010008").ends_with("; -> func_b"));
    assert!(!find("0x00010010").contains(';'), "internal bra.s must not be annotated");
    assert!(find("0x00010014").ends_with("; &func_c"));
    assert!(find("0x00010024").ends_with("; -> func_b"));
    // Function end markers.
    assert!(out.contains("; ---- end main\n"));
    assert!(!out.contains("; ---- end func_a"), "func_a extends past the window (ends 0x10040)");
    let full = t.annotate_listing(SYNTH_LST, 0x10000, 0x10040);
    assert!(full.trim_end().ends_with("; ---- end func_a"));
    // Original columns are kept verbatim.
    for l in SYNTH_LST.lines().take(11) {
        let a = listing_line_addr(l).unwrap();
        if a < 0x10030 {
            assert!(out.contains(l), "missing original line {l}");
        }
    }
    assert!(t.annotate_listing(SYNTH_LST, 0x20000, 0x20010).is_empty());
}

#[test]
fn disasm_real_listing_known_function() {
    if !have(&[REPO_SYMBOLS, REPO_LST]) {
        return;
    }
    let t = SymbolTable::load_tsv(Path::new(REPO_SYMBOLS)).unwrap();
    let lst = std::fs::read_to_string(REPO_LST).unwrap();
    let f = t.by_name("COM_HS_0x298_TX_builder").unwrap();
    let out = t.annotate_listing(&lst, f.addr, f.end_addr);
    assert_eq!(out.matches("; ==== ").count(), 1);
    assert!(out.contains(&format!(
        "; ==== COM_HS_0x298_TX_builder  0x000250D0..0x{:08X} ({} B)  [VERIFIED]",
        f.end_addr,
        f.size()
    )));
    assert!(out.contains("0x000250D0  8f af ff 54  add3 sp,sp,#0xFF54"));
    let callee = t.format_addr(0x000B_0314);
    assert!(out.contains(&format!("bl.l 0x000B0314    ; -> {callee}")), "{callee}");
    assert!(out.trim_end().ends_with("; ---- end COM_HS_0x298_TX_builder"));
    let n_insn = out.lines().filter(|l| l.starts_with("0x")).count();
    assert_eq!(n_insn, (f.size() / 4) as usize, "one listing line per word of the function");
}

// ------------------------------------------------------------------- real-firmware regression

/// Packet/instruction counts of `run_cal_verify` on the stock AG image recorded **before** the
/// symbol integration existed (`m32r_emu verify-cal`, 2026-11-30).
const BASELINE_PACKETS: u64 = 30_801;
const BASELINE_INSNS: u64 = 49_024;

fn cfg() -> [u8; 12] {
    [0u8; 12]
}

#[test]
fn no_symbols_is_bit_identical_to_pre_integration_baseline() {
    if !have(&[EXE_PATH, CAL_PATH]) {
        return;
    }
    let mut emu = IpmaEmu::load(Path::new(EXE_PATH), Path::new(CAL_PATH)).unwrap();
    assert!(emu.cpu.syms.is_none() && emu.cpu.calls.is_none());
    let rep = emu.run_cal_verify(&cfg()).unwrap();
    assert!(rep.passed);
    assert_eq!((rep.packets, rep.insns), (BASELINE_PACKETS, BASELINE_INSNS));
}

#[test]
fn symbols_and_profiling_do_not_perturb_emulation() {
    if !have(&[EXE_PATH, CAL_PATH, REPO_SYMBOLS]) {
        return;
    }
    let mut plain = IpmaEmu::load(Path::new(EXE_PATH), Path::new(CAL_PATH)).unwrap();
    let rep_a = plain.run_cal_verify(&cfg()).unwrap();

    let mut inst = IpmaEmu::load(Path::new(EXE_PATH), Path::new(CAL_PATH)).unwrap();
    let n = inst.attach_symbols(Path::new(REPO_SYMBOLS)).unwrap();
    assert!(n >= 3000);
    let buf = Buf::default();
    assert!(inst.cpu.enable_call_profile(Some(Box::new(buf.clone()))));
    let rep_b = inst.run_cal_verify(&cfg()).unwrap();

    assert_eq!(rep_a.passed, rep_b.passed);
    assert_eq!((rep_a.packets, rep_a.insns), (rep_b.packets, rep_b.insns));
    assert_eq!(rep_a.cal_valid_flag, rep_b.cal_valid_flag);
    assert_eq!(rep_a.rec27_29_ptr, rep_b.rec27_29_ptr);
    assert_eq!(rep_a.record_ptrs, rep_b.record_ptrs);
    assert_eq!(format!("{:?}", rep_a.dtc_events), format!("{:?}", rep_b.dtc_events));
    assert_eq!(plain.cpu.state.r, inst.cpu.state.r);
    assert_eq!(plain.cpu.state.pc, inst.cpu.state.pc);
    assert_eq!(plain.cpu.state.cr, inst.cpu.state.cr);
    assert_eq!(plain.cpu.state.acc, inst.cpu.state.acc);
    assert!(plain.cpu.mem.ram == inst.cpu.mem.ram, "RAM diverged");
    assert_eq!(plain.cpu.recent_pc_history(), inst.cpu.recent_pc_history());

    // Profile invariants on the real firmware.
    let cp = inst.cpu.take_call_profile().unwrap();
    assert_eq!(cp.total_excl_packets(), rep_b.packets, "exclusive packets must partition the run");
    assert_eq!(cp.total_excl_insns(), rep_b.insns);
    assert_eq!(cp.unattributed_packets, 0, "everything runs inside 0xAD1B4");
    let root = cp.stats_at(0x000A_D1B4).unwrap();
    assert_eq!(root.calls, 1);
    assert_eq!((root.incl_packets, root.incl_insns), (rep_b.packets, rep_b.insns));
    assert!(cp.total_calls > 1, "0xAD1B4 calls helpers");
    for r in cp.top(usize::MAX) {
        assert!(r.stats.excl_packets <= r.stats.incl_packets || r.stats.incl_packets == 0 || r.stats.calls == 0,
                "{}: excl {} > incl {}", r.name, r.stats.excl_packets, r.stats.incl_packets);
    }
    drop(cp);
    let trace = buf.text();
    assert!(trace.lines().next().unwrap().contains("-> CAL_record_apply"), "{}", &trace[..200.min(trace.len())]);
    // Deterministic: a second profiled run yields the same ranking.
    let mut again = IpmaEmu::load(Path::new(EXE_PATH), Path::new(CAL_PATH)).unwrap();
    again.attach_symbols(Path::new(REPO_SYMBOLS)).unwrap();
    again.cpu.enable_call_profile(None);
    again.run_cal_verify(&cfg()).unwrap();
    let cp2 = again.cpu.take_call_profile().unwrap();
    let names = |c: &CallProfile| c.top(10).into_iter().map(|r| (r.name, r.stats)).collect::<Vec<_>>();
    let mut first = IpmaEmu::load(Path::new(EXE_PATH), Path::new(CAL_PATH)).unwrap();
    first.attach_symbols(Path::new(REPO_SYMBOLS)).unwrap();
    first.cpu.enable_call_profile(None);
    first.run_cal_verify(&cfg()).unwrap();
    assert_eq!(names(&cp2), names(&first.cpu.take_call_profile().unwrap()));
}

// ---------------------------------------------------------------------------------- CLI smoke

fn bin() -> Command {
    Command::new(env!("CARGO_BIN_EXE_m32r_emu"))
}

#[test]
fn cli_disasm_and_profile() {
    if !have(&[REPO_SYMBOLS, REPO_LST, EXE_PATH, CAL_PATH]) {
        return;
    }
    let out = bin().args(["disasm", "--func", "0x000250D0"]).output().unwrap();
    assert!(out.status.success(), "{}", String::from_utf8_lossy(&out.stderr));
    let text = String::from_utf8(out.stdout).unwrap();
    assert!(text.contains("; ==== COM_HS_0x298_TX_builder"));
    let out = bin().args(["disasm", "--func", "CAL_record_apply"]).output().unwrap();
    assert!(String::from_utf8_lossy(&out.stdout).contains("0x000AD1B4"));
    let out = bin().args(["disasm"]).output().unwrap();
    assert_eq!(out.status.code(), Some(2), "disasm without a window must refuse");

    // Without symbol flags the output is unchanged (no profile table).
    let plain = bin().args(["verify-cal"]).output().unwrap();
    assert!(plain.status.success());
    let plain = String::from_utf8(plain.stdout).unwrap();
    assert!(!plain.contains("symbol profile"));
    assert!(plain.contains("Executed: 30801 packets / 49024 insns"));

    let prof = bin().args(["verify-cal", "--symbols", "auto", "--profile", "--profile-top", "5"]).output().unwrap();
    assert!(prof.status.success(), "{}", String::from_utf8_lossy(&prof.stderr));
    let prof = String::from_utf8(prof.stdout).unwrap();
    assert!(prof.contains("Executed: 30801 packets / 49024 insns"));
    assert!(prof.contains("=== symbol profile verify-cal: 30801 packets / 49024 insns"), "{prof}");
    // --profile N keeps its AHB meaning.
    let ahb = bin().args(["sim-ahb", "--profile", "2", "--ticks", "1"]).output().unwrap();
    assert!(ahb.status.success());
    assert!(String::from_utf8_lossy(&ahb.stdout).contains("profile=2"));
}
