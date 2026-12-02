//! M32R symbol table, symbolic address formatting, call tracing and per-function profiling.
//!
//! Parses `docs/re/m32r_symbols.tsv` (column contract in `docs/re/emu_symbol_integration_plan.md`
//! §9 — shared with `tools/re/export_ghidra_a2l.py`). No external crates.
//!
//! Hot-path design: [`SymbolTable::entry_index`] first probes a 1-bit-per-flash-word bitset
//! covering `0x0001_0000..0x000F_4E38`, so the overwhelmingly common "not a function entry"
//! answer costs one shift, one index and one AND. Only on a hit (or for out-of-range /
//! unaligned addresses) does it fall back to a `HashMap` lookup for the symbol index.

use std::cell::RefCell;
use std::collections::HashMap;
use std::fmt::Write as _;
use std::io::Write;
use std::path::Path;
use std::rc::Rc;
use std::sync::Arc;

use crate::cpu::{CpuState, REG_LR, REG_SP};

/// First flash address covered by the entry bitset (`mem::FLASH_BASE`).
pub const BITSET_BASE: u32 = 0x0001_0000;
/// One past the last flash address covered by the entry bitset.
pub const BITSET_END: u32 = 0x000F_4E38;

/// Maximum number of open call frames tracked by [`CallProfile`]; the oldest frame is dropped
/// (and counted in [`CallProfile::frames_dropped`]) when a deeper call arrives.
pub const MAX_CALL_DEPTH: usize = 256;

/// Indentation depth cap for `--trace-calls` output.
const MAX_TRACE_INDENT: usize = 64;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Symbol {
    pub addr: u32,
    /// Exclusive end address (derived from `size` or the next entry when the TSV omits it).
    pub end_addr: u32,
    pub name: String,
    pub layer: String,
    pub subsystem: String,
    pub confidence: String,
    pub notes: String,
    pub callers_count: u32,
    pub callees_count: u32,
    /// `false` for data-like symbols (same heuristic as `export_ghidra_a2l.py::_symbol_kind`).
    pub is_code: bool,
}

impl Symbol {
    pub fn size(&self) -> u32 {
        self.end_addr.saturating_sub(self.addr)
    }

    pub fn contains(&self, addr: u32) -> bool {
        addr >= self.addr && addr < self.end_addr
    }

    /// `name` at the entry, `name+0xNN` for an interior address.
    pub fn label_at(&self, addr: u32) -> String {
        let off = addr.wrapping_sub(self.addr);
        if off == 0 {
            self.name.clone()
        } else {
            format!("{}+0x{:X}", self.name, off)
        }
    }
}

/// Sorted, de-duplicated symbol table with O(1) entry probing.
#[derive(Debug, Clone)]
pub struct SymbolTable {
    sorted: Vec<Symbol>,
    by_addr: HashMap<u32, usize>,
    by_name: HashMap<String, usize>,
    entry_bits: Vec<u64>,
    /// Rows skipped while parsing (unparsable address or duplicate entry address).
    pub skipped_rows: usize,
}

fn parse_u32_field(s: &str) -> Option<u32> {
    let s = s.trim();
    if s.is_empty() {
        return None;
    }
    if let Some(hex) = s.strip_prefix("0x").or_else(|| s.strip_prefix("0X")) {
        u32::from_str_radix(hex.trim_start_matches('_'), 16).ok()
    } else {
        s.parse::<u32>().ok()
    }
}

/// Mirrors `_DATA_NAME_HINTS` in `tools/re/export_ghidra_a2l.py`.
fn data_name_hint(name: &str) -> bool {
    let n = name.to_ascii_lowercase();
    // `_buf\b`: "_buf" followed by end of name or a non-word character.
    let buf_word = n.match_indices("_buf").any(|(i, _)| {
        n[i + 4..]
            .chars()
            .next()
            .map_or(true, |c| !(c.is_ascii_alphanumeric() || c == '_'))
    });
    n.starts_with("boot_hdr")
        || n.starts_with("g_")
        || n.starts_with("rodata")
        || n.contains("_tbl")
        || n.contains("_buffer")
        || n.contains("_descriptor")
        || buf_word
        || [
            "_table", "_cfg", "_config", "_struct", "_map", "_array", "_str", "_string", "_const",
            "_vec", "_vector",
        ]
        .iter()
        .any(|suffix| n.ends_with(suffix))
}

fn classify_is_code(kind: Option<&str>, layer: &str, size: u32, name: &str) -> bool {
    if let Some(k) = kind {
        match k.trim().to_ascii_lowercase().as_str() {
            "data" | "object" | "variable" | "rodata" | "bss" | "false" | "0" => return false,
            "fn" | "func" | "function" | "code" | "text" | "true" | "1" => return true,
            _ => {}
        }
    }
    let layer = layer.to_ascii_uppercase();
    if (layer == "BOOT_INFO" || layer == "INTEGRITY") && size <= 0x40 {
        return false;
    }
    !data_name_hint(name)
}

impl SymbolTable {
    /// Parse a symbol TSV file. See [`SymbolTable::parse_tsv`].
    pub fn load_tsv(path: &Path) -> Result<Self, String> {
        let raw = std::fs::read(path).map_err(|e| format!("read {}: {e}", path.display()))?;
        let text = String::from_utf8(raw)
            .map_err(|_| format!("{}: not a UTF-8 text TSV", path.display()))?;
        Self::parse_tsv(&text).map_err(|e| format!("{}: {e}", path.display()))
    }

    /// Parse symbol TSV text.
    ///
    /// * The first non-blank, non-`#` line is the header; names are matched case-insensitively
    ///   and column order is irrelevant. Unknown columns are ignored, missing ones default.
    /// * The address column may be `addr`/`address`/`start`/`start_addr`/`flash_addr` and is
    ///   the only mandatory one.
    /// * A missing `end_addr` is derived from `size`, else from the next entry's address.
    /// * Rows with an unparsable address or a duplicate entry address are skipped (counted in
    ///   [`SymbolTable::skipped_rows`]); an input with zero usable rows is an error.
    pub fn parse_tsv(text: &str) -> Result<Self, String> {
        if text.contains('\0') {
            return Err("binary data (NUL bytes) in symbol TSV".into());
        }
        let text = text.strip_prefix('\u{FEFF}').unwrap_or(text);
        let mut lines = text
            .lines()
            .filter(|l| !l.trim().is_empty() && !l.trim_start().starts_with('#'));
        let header_line = lines.next().ok_or("empty symbol TSV")?;
        if !header_line.contains('\t') && header_line.trim().contains(char::is_whitespace) {
            return Err("header row is not tab-separated".into());
        }
        let header: Vec<String> = header_line
            .split('\t')
            .map(|h| h.trim().to_ascii_lowercase())
            .collect();
        let col = |names: &[&str]| names.iter().find_map(|n| header.iter().position(|h| h == n));
        let c_addr = col(&["addr", "address", "start", "start_addr", "flash_addr"])
            .ok_or("symbol TSV header has no address column (addr/address/start)")?;
        let c_end = col(&["end_addr", "end", "end_address"]);
        let c_size = col(&["size", "len", "length"]);
        let c_name = col(&["name", "symbol", "label"]);
        let c_layer = col(&["layer"]);
        let c_sub = col(&["subsystem"]);
        let c_conf = col(&["confidence"]);
        let c_notes = col(&["notes", "comment"]);
        let c_callers = col(&["callers_count", "callers"]);
        let c_callees = col(&["callees_count", "callees"]);
        let c_kind = col(&["kind", "symbol_type", "is_code", "type"]);

        struct Row {
            sym: Symbol,
            explicit_end: bool,
            kind: Option<String>,
        }
        let mut rows: Vec<Row> = Vec::new();
        let mut skipped = 0usize;
        for line in lines {
            let cells: Vec<&str> = line.split('\t').collect();
            let get = |c: Option<usize>| c.and_then(|i| cells.get(i)).map(|s| s.trim()).unwrap_or("");
            let Some(addr) = parse_u32_field(get(Some(c_addr))) else {
                skipped += 1;
                continue;
            };
            let size = parse_u32_field(get(c_size)).unwrap_or(0);
            let end = parse_u32_field(get(c_end)).filter(|&e| e > addr);
            let (end_addr, explicit_end) = match end {
                Some(e) => (e, true),
                None if size > 0 => (addr.saturating_add(size), true),
                None => (addr, false),
            };
            let name = match get(c_name) {
                "" => format!("sub_{addr:08X}"),
                n => n.to_string(),
            };
            rows.push(Row {
                sym: Symbol {
                    addr,
                    end_addr,
                    name,
                    layer: get(c_layer).to_string(),
                    subsystem: get(c_sub).to_string(),
                    confidence: get(c_conf).to_string(),
                    notes: get(c_notes).to_string(),
                    callers_count: parse_u32_field(get(c_callers)).unwrap_or(0),
                    callees_count: parse_u32_field(get(c_callees)).unwrap_or(0),
                    is_code: true,
                },
                explicit_end,
                kind: c_kind.map(|_| get(c_kind).to_string()).filter(|k| !k.is_empty()),
            });
        }
        if rows.is_empty() {
            return Err("symbol TSV contains no parsable rows".into());
        }
        rows.sort_by_key(|r| r.sym.addr);
        let before = rows.len();
        rows.dedup_by_key(|r| r.sym.addr);
        skipped += before - rows.len();

        let n = rows.len();
        for i in 0..n {
            if !rows[i].explicit_end {
                let next = if i + 1 < n { rows[i + 1].sym.addr } else { rows[i].sym.addr.saturating_add(4) };
                rows[i].sym.end_addr = next.max(rows[i].sym.addr.saturating_add(1));
            }
            let s = &rows[i].sym;
            let is_code = classify_is_code(rows[i].kind.as_deref(), &s.layer, s.size(), &s.name);
            rows[i].sym.is_code = is_code;
        }
        Ok(Self::from_symbols_inner(rows.into_iter().map(|r| r.sym).collect(), skipped))
    }

    /// Build a table from already-constructed symbols (sorted + de-duplicated here).
    pub fn from_symbols(mut syms: Vec<Symbol>) -> Self {
        syms.sort_by_key(|s| s.addr);
        let before = syms.len();
        syms.dedup_by_key(|s| s.addr);
        let skipped = before - syms.len();
        Self::from_symbols_inner(syms, skipped)
    }

    fn from_symbols_inner(sorted: Vec<Symbol>, skipped_rows: usize) -> Self {
        let words = ((BITSET_END - BITSET_BASE) / 4) as usize;
        let mut entry_bits = vec![0u64; words.div_ceil(64)];
        let mut by_addr = HashMap::with_capacity(sorted.len());
        let mut by_name = HashMap::with_capacity(sorted.len());
        for (i, s) in sorted.iter().enumerate() {
            by_addr.insert(s.addr, i);
            by_name.entry(s.name.clone()).or_insert(i);
            if (BITSET_BASE..BITSET_END).contains(&s.addr) && s.addr % 4 == 0 {
                let w = ((s.addr - BITSET_BASE) / 4) as usize;
                entry_bits[w >> 6] |= 1u64 << (w & 63);
            }
        }
        Self { sorted, by_addr, by_name, entry_bits, skipped_rows }
    }

    pub fn len(&self) -> usize {
        self.sorted.len()
    }

    pub fn is_empty(&self) -> bool {
        self.sorted.is_empty()
    }

    pub fn symbols(&self) -> &[Symbol] {
        &self.sorted
    }

    pub fn symbol(&self, index: usize) -> &Symbol {
        &self.sorted[index]
    }

    /// O(1) "is `pc` a function entry?" test.
    #[inline]
    pub fn is_entry(&self, pc: u32) -> bool {
        if pc.wrapping_sub(BITSET_BASE) < (BITSET_END - BITSET_BASE) && pc % 4 == 0 {
            let w = ((pc - BITSET_BASE) / 4) as usize;
            (self.entry_bits[w >> 6] >> (w & 63)) & 1 != 0
        } else {
            self.by_addr.contains_key(&pc)
        }
    }

    /// Exact-entry lookup: index of the symbol starting at `pc`.
    #[inline]
    pub fn entry_index(&self, pc: u32) -> Option<usize> {
        if pc.wrapping_sub(BITSET_BASE) < (BITSET_END - BITSET_BASE) && pc % 4 == 0 {
            let w = ((pc - BITSET_BASE) / 4) as usize;
            if (self.entry_bits[w >> 6] >> (w & 63)) & 1 == 0 {
                return None;
            }
        }
        self.by_addr.get(&pc).copied()
    }

    /// Index of the symbol whose `[addr, end_addr)` range contains `addr` (binary search).
    pub fn containing_index(&self, addr: u32) -> Option<usize> {
        let p = self.sorted.partition_point(|s| s.addr <= addr);
        // Tolerate a few overlapping ranges: walk back over nearby candidates.
        (p.saturating_sub(4)..p).rev().find(|&i| self.sorted[i].contains(addr))
    }

    pub fn containing(&self, addr: u32) -> Option<&Symbol> {
        self.containing_index(addr).map(|i| &self.sorted[i])
    }

    /// Lookup by exact name (falls back to a case-insensitive scan).
    pub fn by_name(&self, name: &str) -> Option<&Symbol> {
        if let Some(&i) = self.by_name.get(name) {
            return Some(&self.sorted[i]);
        }
        self.sorted.iter().find(|s| s.name.eq_ignore_ascii_case(name))
    }

    /// `name`, `name+0xOFF`, or `0xXXXXXXXX` when no symbol covers `addr`.
    pub fn format_addr(&self, addr: u32) -> String {
        match self.containing(addr) {
            Some(s) => s.label_at(addr),
            None => format!("0x{addr:08X}"),
        }
    }

    /// Alias of [`SymbolTable::format_addr`] (name used by the integration plan).
    pub fn resolve(&self, addr: u32) -> String {
        self.format_addr(addr)
    }

    /// Symbol-annotate a textual M32R listing (`tools/dsp_work/WS5/host.lst` format:
    /// `0xADDR  bb bb bb bb  mnemonic operands`) for lines with `lo <= addr < hi`.
    ///
    /// * a header comment block precedes every function entry;
    /// * branch/call targets (`bl`, `bra`, `bc`, `beq`, ...) leaving the current function — and
    ///   every `bl` — are suffixed with `; -> name[+0xOFF]`;
    /// * other `0x........` operands that hit an exact code-symbol entry (function pointers)
    ///   are suffixed with `; &name`;
    /// * `; ---- end name` closes a function when the next line leaves its range.
    pub fn annotate_listing(&self, listing: &str, lo: u32, hi: u32) -> String {
        let mut out = String::new();
        let mut open: Option<usize> = None;
        for line in listing.lines() {
            let Some(addr) = listing_line_addr(line) else {
                continue;
            };
            if addr < lo {
                continue;
            }
            if addr >= hi {
                break;
            }
            if let Some(oi) = open {
                if !self.sorted[oi].contains(addr) {
                    let _ = writeln!(out, "                                    ; ---- end {}", self.sorted[oi].name);
                    open = None;
                }
            }
            if let Some(ei) = self.entry_index(addr) {
                if let Some(oi) = open.take() {
                    let _ = writeln!(out, "                                    ; ---- end {}", self.sorted[oi].name);
                }
                let s = &self.sorted[ei];
                out.push('\n');
                let _ = writeln!(
                    out,
                    "; ==== {}  0x{:08X}..0x{:08X} ({} B)  [{}]  {}/{}  callers={} callees={}{}",
                    s.name,
                    s.addr,
                    s.end_addr,
                    s.size(),
                    if s.confidence.is_empty() { "-" } else { &s.confidence },
                    if s.layer.is_empty() { "-" } else { &s.layer },
                    if s.subsystem.is_empty() { "-" } else { &s.subsystem },
                    s.callers_count,
                    s.callees_count,
                    if s.is_code { "" } else { "  (DATA)" }
                );
                if !s.notes.is_empty() {
                    let _ = writeln!(out, ";      {}", s.notes);
                }
                open = Some(ei);
            } else if open.is_none() {
                open = self.containing_index(addr);
            }
            out.push_str(line.trim_end());
            let notes = self.operand_notes(line, open);
            if !notes.is_empty() {
                out.push_str("    ; ");
                out.push_str(&notes.join(", "));
            }
            out.push('\n');
        }
        if let Some(oi) = open {
            let s = &self.sorted[oi];
            if s.end_addr <= hi {
                let _ = writeln!(out, "                                    ; ---- end {}", s.name);
            }
        }
        out
    }

    fn operand_notes(&self, line: &str, cur: Option<usize>) -> Vec<String> {
        let text = listing_insn_text(line);
        let mut notes = Vec::new();
        // Parallel / sequential pairs: annotate each slot separately.
        for slot in text.split("||").flat_map(|s| s.split(" -> ")) {
            let slot = slot.trim();
            let mnem = slot.split_whitespace().next().unwrap_or("").to_ascii_lowercase();
            let is_branch = mnem.starts_with('b') && !mnem.starts_with("btst") && !mnem.starts_with("bclr")
                && !mnem.starts_with("bset");
            let is_call = mnem.starts_with("bl") && !mnem.starts_with("blez") && !mnem.starts_with("blt");
            for target in hex_tokens(slot) {
                if is_branch {
                    let Some(ti) = self.containing_index(target) else {
                        continue;
                    };
                    let internal = cur == Some(ti) && target != self.sorted[ti].addr;
                    if is_call || !internal {
                        notes.push(format!("-> {}", self.sorted[ti].label_at(target)));
                    }
                } else if let Some(ei) = self.entry_index(target) {
                    if self.sorted[ei].is_code && target >= BITSET_BASE {
                        notes.push(format!("&{}", self.sorted[ei].name));
                    }
                }
            }
        }
        notes
    }
}

/// Address of a listing line (`0x000250D0  8f af ff 54  add3 ...`).
pub fn listing_line_addr(line: &str) -> Option<u32> {
    let tok = line.split_whitespace().next()?;
    let hex = tok.strip_prefix("0x").or_else(|| tok.strip_prefix("0X"))?;
    let hex = hex.trim_end_matches(':');
    u32::from_str_radix(hex, 16).ok()
}

/// Instruction text of a listing line: everything after the address and the hex-byte column.
fn listing_insn_text(line: &str) -> &str {
    let mut rest = line.trim_start();
    // address
    rest = rest.split_once(char::is_whitespace).map(|x| x.1).unwrap_or("").trim_start();
    // up to 4 two-digit hex byte tokens
    for _ in 0..4 {
        let tok = rest.split_whitespace().next().unwrap_or("");
        if tok.len() == 2 && tok.chars().all(|c| c.is_ascii_hexdigit()) {
            rest = rest[tok.len()..].trim_start();
        } else {
            break;
        }
    }
    rest
}

fn hex_tokens(s: &str) -> impl Iterator<Item = u32> + '_ {
    s.match_indices("0x").filter_map(move |(i, _)| {
        let digits: String = s[i + 2..].chars().take_while(|c| c.is_ascii_hexdigit()).collect();
        if digits.len() >= 5 && digits.len() <= 8 {
            u32::from_str_radix(&digits, 16).ok()
        } else {
            None
        }
    })
}

/// Symbolic backtrace of a PC history (oldest first, as returned by
/// [`crate::cpu::Cpu::recent_pc_history`]), printed newest first; consecutive packets in the
/// same function are collapsed into one line.
pub fn format_backtrace(table: &SymbolTable, history_oldest_first: &[u32]) -> String {
    let mut out = String::from("== symbol backtrace (recent PCs, newest first) ==\n");
    let mut i = history_oldest_first.len();
    let mut frame = 0usize;
    while i > 0 {
        let pc = history_oldest_first[i - 1];
        let func = table.containing_index(pc);
        let mut j = i - 1;
        while j > 0 && func.is_some() && table.containing_index(history_oldest_first[j - 1]) == func {
            j -= 1;
        }
        let run = i - j;
        let _ = write!(out, "  #{frame:<2} 0x{pc:08X}  {}", table.format_addr(pc));
        if run > 1 {
            let _ = write!(out, "   ({run} pkts in this function)");
        }
        out.push('\n');
        frame += 1;
        i = j;
    }
    out
}

/// Per-function statistics collected by [`CallProfile`].
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct FuncStats {
    pub calls: u64,
    /// Packets executed while this function was the innermost open frame.
    pub excl_packets: u64,
    pub excl_insns: u64,
    /// Packets from entry to return (outermost activation only, so recursion is not
    /// double-counted).
    pub incl_packets: u64,
    pub incl_insns: u64,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Frame {
    pub index: usize,
    /// Return address (`LR & !3` at entry).
    pub ret: u32,
    /// Stack pointer at entry; the frame is considered dead once `SP` rises above it.
    pub sp: u32,
    pub start_packets: u64,
    pub start_insns: u64,
}

/// One row of [`CallProfile::top`].
#[derive(Debug, Clone)]
pub struct ProfileRow {
    pub index: usize,
    pub name: String,
    pub addr: u32,
    pub stats: FuncStats,
}

/// Call tracker + profiler driven by [`crate::cpu::Cpu::step`] (one [`CallProfile::on_packet`]
/// per executed packet, only when attached).
///
/// * **Entry** — `pc` is an exact symbol entry: a frame is pushed (`ret = LR & !3`). If the
///   entry's `LR` equals the innermost frame's return address and `SP` is not below that
///   frame's entry `SP`, it is a tail call (`bra` into another function) and replaces that
///   frame; the same situation at the innermost function's own entry is a loop, not a call.
/// * **Return** — `pc` equals the innermost frame's return address, or `SP` rose above the
///   frame's entry `SP` (missed/unwound returns).
/// * **Exclusive** time is charged to the innermost frame at every frame transition; packets
///   outside any known frame go to `unattributed_*`.
pub struct CallProfile {
    table: Arc<SymbolTable>,
    pub stats: Vec<FuncStats>,
    stack: Vec<Frame>,
    active: Vec<u32>,
    mark_packets: u64,
    mark_insns: u64,
    pub unattributed_packets: u64,
    pub unattributed_insns: u64,
    pub total_calls: u64,
    pub max_depth: usize,
    pub frames_dropped: u64,
    trace: Option<Box<dyn Write>>,
    /// Aggregate profile this one is merged into when dropped (see [`CallProfile::set_sink`]).
    sink: Option<Rc<RefCell<CallProfile>>>,
    /// Stop writing trace lines after this many (0 = unlimited).
    pub trace_limit: u64,
    pub trace_lines: u64,
}

impl std::fmt::Debug for CallProfile {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("CallProfile")
            .field("symbols", &self.table.len())
            .field("depth", &self.stack.len())
            .field("total_calls", &self.total_calls)
            .field("tracing", &self.trace.is_some())
            .finish()
    }
}

impl CallProfile {
    pub fn new(table: Arc<SymbolTable>) -> Self {
        let n = table.len();
        Self {
            table,
            stats: vec![FuncStats::default(); n],
            stack: Vec::with_capacity(64),
            active: vec![0; n],
            mark_packets: 0,
            mark_insns: 0,
            unattributed_packets: 0,
            unattributed_insns: 0,
            total_calls: 0,
            max_depth: 0,
            frames_dropped: 0,
            trace: None,
            sink: None,
            trace_limit: 0,
            trace_lines: 0,
        }
    }

    pub fn table(&self) -> &Arc<SymbolTable> {
        &self.table
    }

    /// Route `--trace-calls` lines to `w` (`None` disables tracing, profiling continues).
    pub fn set_trace_writer(&mut self, w: Option<Box<dyn Write>>) {
        self.trace = w;
    }

    /// Merge this profile's statistics into `sink` when it is dropped. Lets a CLI aggregate the
    /// profiles of many short-lived emulator instances without explicit collection code.
    pub fn set_sink(&mut self, sink: Option<Rc<RefCell<CallProfile>>>) {
        self.sink = sink;
    }

    pub fn take_trace_writer(&mut self) -> Option<Box<dyn Write>> {
        if let Some(w) = self.trace.as_mut() {
            let _ = w.flush();
        }
        self.trace.take()
    }

    pub fn is_tracing(&self) -> bool {
        self.trace.is_some()
    }

    pub fn depth(&self) -> usize {
        self.stack.len()
    }

    /// Open frames, outermost first.
    pub fn frames(&self) -> &[Frame] {
        &self.stack
    }

    #[inline]
    fn charge(&mut self, packets: u64, insns: u64) {
        let dp = packets.wrapping_sub(self.mark_packets);
        let di = insns.wrapping_sub(self.mark_insns);
        match self.stack.last() {
            Some(top) => {
                let s = &mut self.stats[top.index];
                s.excl_packets += dp;
                s.excl_insns += di;
            }
            None => {
                self.unattributed_packets += dp;
                self.unattributed_insns += di;
            }
        }
        self.mark_packets = packets;
        self.mark_insns = insns;
    }

    fn pop(&mut self, packets: u64, insns: u64, r0: u32, why: &str) {
        let Some(f) = self.stack.pop() else {
            return;
        };
        let a = &mut self.active[f.index];
        *a = a.saturating_sub(1);
        if *a == 0 {
            let s = &mut self.stats[f.index];
            s.incl_packets += packets.wrapping_sub(f.start_packets);
            s.incl_insns += insns.wrapping_sub(f.start_insns);
        }
        if self.trace.is_some() {
            let line = format!(
                "{:>10} {}<- {} r0=0x{:08X}{}",
                packets,
                "  ".repeat(self.stack.len().min(MAX_TRACE_INDENT)),
                self.table.sorted[f.index].name,
                r0,
                why
            );
            self.emit(&line);
        }
    }

    fn emit(&mut self, line: &str) {
        if self.trace_limit != 0 && self.trace_lines >= self.trace_limit {
            return;
        }
        self.trace_lines += 1;
        if let Some(w) = self.trace.as_mut() {
            let _ = writeln!(w, "{line}");
            if self.trace_limit != 0 && self.trace_lines == self.trace_limit {
                let _ = writeln!(w, "... call trace limit ({}) reached, further lines suppressed", self.trace_limit);
            }
        }
    }

    /// Observe the packet about to execute at `st.pc` (called before it executes).
    #[inline]
    pub fn on_packet(&mut self, st: &CpuState) {
        let pc = st.pc;
        let sp = st.r[REG_SP];
        if let Some(top) = self.stack.last() {
            if pc == top.ret || sp > top.sp {
                self.on_return(st);
            }
        }
        if let Some(index) = self.table.entry_index(pc) {
            self.on_entry(index, st);
        }
    }

    #[cold]
    fn on_return(&mut self, st: &CpuState) {
        let pc = st.pc;
        let sp = st.r[REG_SP];
        self.charge(st.packets, st.insns);
        if let Some(top) = self.stack.last() {
            if pc == top.ret {
                self.pop(st.packets, st.insns, st.r[0], "");
            }
        }
        while let Some(top) = self.stack.last() {
            if sp > top.sp {
                self.pop(st.packets, st.insns, st.r[0], "  (unwound: SP above frame)");
            } else {
                break;
            }
        }
    }

    #[cold]
    fn on_entry(&mut self, index: usize, st: &CpuState) {
        let pc = st.pc;
        let lr = st.r[REG_LR] & !3;
        let sp = st.r[REG_SP];
        if lr == pc {
            // Fell through into the next function after a no-return call: not a call.
            return;
        }
        let mut tail = false;
        if let Some(top) = self.stack.last() {
            // Same return address *and* the stack is back at (or above) the innermost frame's
            // entry SP: control left that frame via a plain branch. A real call — including
            // recursion from one call site, where LR repeats — happens below the caller's
            // prologue, i.e. with SP < frame SP.
            if top.ret == lr && sp >= top.sp {
                if top.index == index {
                    // Branch back to the innermost function's own entry: a loop, not a call.
                    return;
                }
                tail = true;
            }
        }
        self.charge(st.packets, st.insns);
        if tail {
            self.pop(st.packets, st.insns, st.r[0], "  (tail call)");
        }
        if self.stack.len() >= MAX_CALL_DEPTH {
            let dropped = self.stack.remove(0);
            let a = &mut self.active[dropped.index];
            *a = a.saturating_sub(1);
            self.frames_dropped += 1;
        }
        if self.trace.is_some() {
            let caller = st.r[REG_LR].wrapping_sub(4);
            let line = format!(
                "{:>10} {}{} {}  (from {}{})",
                st.packets,
                "  ".repeat(self.stack.len().min(MAX_TRACE_INDENT)),
                if tail { "=>" } else { "->" },
                self.table.sorted[index].name,
                self.table.format_addr(caller),
                if tail { ", tail" } else { "" }
            );
            self.emit(&line);
        }
        self.stack.push(Frame {
            index,
            ret: lr,
            sp,
            start_packets: st.packets,
            start_insns: st.insns,
        });
        self.active[index] += 1;
        self.stats[index].calls += 1;
        self.total_calls += 1;
        self.max_depth = self.max_depth.max(self.stack.len());
    }

    /// Close every open frame (end of a harness `Cpu::call`, or end of run).
    pub fn unwind_all(&mut self, st: &CpuState) {
        self.charge(st.packets, st.insns);
        while !self.stack.is_empty() {
            self.pop(st.packets, st.insns, st.r[0], "  (harness return)");
        }
    }

    /// Re-base the packet/instruction marks (e.g. after the CPU counters were reset) without
    /// charging the gap to any frame.
    pub fn resync(&mut self, st: &CpuState) {
        self.mark_packets = st.packets;
        self.mark_insns = st.insns;
    }

    /// Accumulate another profile (same symbol table) into this one.
    pub fn merge(&mut self, other: &CallProfile) {
        assert_eq!(self.stats.len(), other.stats.len(), "merging profiles of different symbol tables");
        for (a, b) in self.stats.iter_mut().zip(other.stats.iter()) {
            a.calls += b.calls;
            a.excl_packets += b.excl_packets;
            a.excl_insns += b.excl_insns;
            a.incl_packets += b.incl_packets;
            a.incl_insns += b.incl_insns;
        }
        self.unattributed_packets += other.unattributed_packets;
        self.unattributed_insns += other.unattributed_insns;
        self.total_calls += other.total_calls;
        self.max_depth = self.max_depth.max(other.max_depth);
        self.frames_dropped += other.frames_dropped;
    }

    pub fn total_excl_packets(&self) -> u64 {
        self.stats.iter().map(|s| s.excl_packets).sum::<u64>() + self.unattributed_packets
    }

    pub fn total_excl_insns(&self) -> u64 {
        self.stats.iter().map(|s| s.excl_insns).sum::<u64>() + self.unattributed_insns
    }

    pub fn stats_for(&self, name: &str) -> Option<FuncStats> {
        let s = self.table.by_name(name)?;
        let i = *self.table.by_addr.get(&s.addr)?;
        Some(self.stats[i])
    }

    pub fn stats_at(&self, addr: u32) -> Option<FuncStats> {
        self.table.by_addr.get(&addr).map(|&i| self.stats[i])
    }

    /// The `n` hottest functions by exclusive packets (ties: more calls, then lower address).
    pub fn top(&self, n: usize) -> Vec<ProfileRow> {
        let mut idx: Vec<usize> = (0..self.stats.len())
            .filter(|&i| self.stats[i].calls > 0 || self.stats[i].excl_packets > 0)
            .collect();
        idx.sort_by(|&a, &b| {
            let (sa, sb) = (&self.stats[a], &self.stats[b]);
            sb.excl_packets
                .cmp(&sa.excl_packets)
                .then(sb.calls.cmp(&sa.calls))
                .then(a.cmp(&b))
        });
        idx.truncate(n);
        idx.into_iter()
            .map(|i| ProfileRow {
                index: i,
                name: self.table.sorted[i].name.clone(),
                addr: self.table.sorted[i].addr,
                stats: self.stats[i],
            })
            .collect()
    }

    /// Human-readable profile table.
    pub fn report(&self, top_n: usize, title: &str) -> String {
        let tot_p = self.total_excl_packets();
        let tot_i = self.total_excl_insns();
        let funcs = self.stats.iter().filter(|s| s.calls > 0).count();
        let mut out = String::new();
        let _ = writeln!(
            out,
            "=== symbol profile{}{}: {} packets / {} insns | {} calls into {} functions | max depth {} | frames dropped {} | unattributed {} pkts ===",
            if title.is_empty() { "" } else { " " },
            title,
            tot_p,
            tot_i,
            self.total_calls,
            funcs,
            self.max_depth,
            self.frames_dropped,
            self.unattributed_packets
        );
        let _ = writeln!(
            out,
            "  {:>6} {:>11} {:>11} {:>11} {:>8}  {:<34} {}",
            "self%", "self_pkts", "self_insns", "incl_pkts", "calls", "function", "addr"
        );
        for r in self.top(top_n) {
            let pct = if tot_p == 0 { 0.0 } else { 100.0 * r.stats.excl_packets as f64 / tot_p as f64 };
            let _ = writeln!(
                out,
                "  {:>5.1}% {:>11} {:>11} {:>11} {:>8}  {:<34} @0x{:08X}",
                pct,
                r.stats.excl_packets,
                r.stats.excl_insns,
                r.stats.incl_packets,
                r.stats.calls,
                r.name,
                r.addr
            );
        }
        out
    }

    /// Open call frames as text, innermost first.
    pub fn format_call_stack(&self, pc: u32) -> String {
        let mut out = String::from("== call stack (innermost first) ==\n");
        let _ = writeln!(out, "  #0  0x{pc:08X}  {}", self.table.format_addr(pc));
        for (k, f) in self.stack.iter().rev().enumerate() {
            let call_site = f.ret.wrapping_sub(4);
            let _ = writeln!(
                out,
                "  #{:<2} 0x{:08X}  {}   (called {})",
                k + 1,
                call_site,
                self.table.format_addr(call_site),
                self.table.sorted[f.index].name
            );
        }
        out
    }
}

impl Drop for CallProfile {
    fn drop(&mut self) {
        if let Some(w) = self.trace.as_mut() {
            let _ = w.flush();
        }
        if let Some(sink) = self.sink.take() {
            if let Ok(mut agg) = sink.try_borrow_mut() {
                agg.merge(self);
            }
        }
    }
}

/// Cloneable `Write` handle so several sequential emulator instances can share one trace
/// destination (stderr, a file, or an in-memory buffer in tests).
#[derive(Clone)]
pub struct SharedWriter(pub Rc<RefCell<Box<dyn Write>>>);

impl SharedWriter {
    pub fn new(w: Box<dyn Write>) -> Self {
        Self(Rc::new(RefCell::new(w)))
    }
}

impl Write for SharedWriter {
    fn write(&mut self, buf: &[u8]) -> std::io::Result<usize> {
        self.0.borrow_mut().write(buf)
    }

    fn flush(&mut self) -> std::io::Result<()> {
        self.0.borrow_mut().flush()
    }
}
