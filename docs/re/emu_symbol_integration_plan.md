# M32R emulator symbol integration plan (W1-CROSS-A2L-TOOLS)

Status: **design only, no emulator code changed** (the emulator tree is read-only for this workstream).
Scope: load `docs/re/m32r_symbols.tsv` into `emulator/m32r_emu/` so the emulator can print
**symbolic call traces**, **per-function profiling** and **annotated disassembly**, and so crashes
show a symbol-resolved backtrace.

Companion tool: [`tools/re/export_ghidra_a2l.py`](../../tools/re/export_ghidra_a2l.py) consumes the same
TSV columns for the Ghidra import scripts and the ASAP2 skeleton, so both sides must agree on the
column contract described in [§9](#9-shared-artifact-contract).

---

## 1. Current emulator inventory

| File | Lines | Role relevant to this plan |
|---|---:|---|
| `src/lib.rs` | 9 | flat module list (`canlog, cpu, exe_patch, fpu, ipma, mem, patch, vbf, vision`) |
| `src/cpu.rs` | 1072 | `M32R` core; `Cpu` struct at `cpu.rs:187`, `step()` at `cpu.rs:263`, `trace_stdout` at `cpu.rs:194` |
| `src/mem.rs` | 553 | `MemoryBus` at `mem.rs:266` (`flash`/`ram`/`cal` vectors), `fetch_u32` at `mem.rs:500`, address map constants `mem.rs:11-29` |
| `src/ipma.rs` | 1034 | `IpmaEmu` harness at `ipma.rs:231`, `from_mem` at `ipma.rs:318`, `load_exe` at `ipma.rs:267` |
| `src/main.rs` | 1383 | CLI: `print_usage` `main.rs:17`, arg loop `main.rs:126-295`, `--trace` at `main.rs:279`, `trace_stdout` assignment `main.rs:301` and `main.rs:1014`, `bench` at `main.rs:1359` |
| `Cargo.toml` | 10 | **no dependencies at all** — this is a hard constraint, no `serde`, no `csv` |

Two facts drive the whole design:

1. `Cpu::step()` already performs **one hash lookup per executed packet**:
   `self.hooks.contains_key(&pc)` (`cpu.rs:268`). Hook dispatch removes the boxed closure, calls it and
   re-inserts it (`cpu.rs:269-271`), so registering 3 300 symbol hooks would (a) be far more expensive
   than a lookup and (b) would shadow real code with `HookAction::ReturnToLr` semantics. **Do not
   implement tracing with `add_hook`.**
2. `recent_pcs: [u32; 32]` + `recent_idx` (`cpu.rs:190-192`) and `recent_pc_history()` (`cpu.rs:220`)
   already exist. A symbol-resolved crash backtrace is therefore a **main.rs-only** change.

`trace_stdout` today prints one raw `eprintln!` per packet (`cpu.rs:292-303`) with no symbol context —
that is the thing this plan upgrades.

---

## 2. Design at a glance

```
docs/re/m32r_symbols.tsv ──► src/syms.rs (new, ~200 lines)
                                │  SymbolTable: name/range/comment, sorted + entry bitset
                                ├─► Cpu.syms         (Option<Box<SymbolTable>>)
                                ├─► Cpu.trace_calls  (bool)  ─┐
                                ├─► Cpu.profile       (bool)  ├─ one `note_pc` call in step()
                                │                             ┘
                                ├─► main.rs: --symbols --trace-calls --profile --profile-top
                                ├─► main.rs: `disasm` subcommand  (annotates tools/dsp_work/WS5/host.lst)
                                └─► main.rs: symbol-resolved backtrace on CpuError
```

Five touch points, one new module, no new crate dependencies:

| # | Change | File(s) | Size |
|---|---|---|---:|
| 1 | new `syms` module (`Symbol`, `SymbolTable`, `Profiler`, `fmt_trace_line`) | `src/syms.rs` (new) | ~200 |
| 2 | `pub mod syms;` | `src/lib.rs` | +1 |
| 3 | 4 fields + `note_pc()` + one call site in `step()` | `src/cpu.rs` | +30 |
| 4 | `attach_symbols()` convenience on the harness | `src/ipma.rs` | +8 |
| 5 | flags, `disasm` subcommand, backtrace printer, usage text | `src/main.rs` | +150 |
| 6 | loader/trace/profile tests | `tests/symbols.rs` (new) | ~110 |

---

## 3. `src/syms.rs`

### 3.1 Types

```rust
//! Symbol table + call tracing/profiling for the M32R emulator.
//! Parses docs/re/m32r_symbols.tsv (see the column contract in §9).

use std::collections::HashMap;

pub const FLASH_BASE: u32 = 0x0001_0000;
pub const FLASH_END: u32 = 0x000F_4E38;   // matches mem::FLASH_BASE/FLASH_SIZE

#[derive(Debug, Clone)]
pub struct Symbol {
    pub addr: u32,
    pub end_addr: u32,          // exclusive; next entry when the TSV omits it
    pub name: String,
    pub layer: String,
    pub subsystem: String,
    pub confidence: String,     // VERIFIED / INFERRED / HYPOTHESIS
    pub notes: String,
    pub is_code: bool,
}

impl Symbol {
    pub fn size(&self) -> u32 { self.end_addr.saturating_sub(self.addr) }
    /// "0x000AD1B4", or "cal_verify_jamcrc+0x8" style annotation for an interior address.
    pub fn label_at(&self, pc: u32) -> String { /* name or name+0xNN */ }
}

pub struct SymbolTable {
    sorted: Vec<Symbol>,                 // ascending by addr
    by_addr: HashMap<u32, usize>,        // exact entry -> index
    entry_bits: Vec<u64>,                // 1 bit per 4-byte flash word: "is a function entry"
    entry_bit_base: u32,                 // FLASH_BASE
    entry_bit_words: u32,                // (FLASH_END - FLASH_BASE) / 4
}
```

`entry_bits` is the reason this design is cheap: a bitset lookup is one shift, one array index and one
`&` — a few nanoseconds and perfectly branch-predicted — whereas `HashSet<u32>` costs ~20 ns per packet
and would double the cost of simple `step()` bodies. Size: `(0xE4E38/4)/8` ≈ **29 KiB**.

### 3.2 API

```rust
impl SymbolTable {
    /// Parse a symbol TSV. Unknown/extra columns are ignored; missing columns default.
    /// Errors only when the file is unreadable or has no address column.
    pub fn load_tsv(path: &Path) -> Result<Self, String>;

    /// Exact-entry lookup (fast path for trace/profiling).
    pub fn entry_index(&self, pc: u32) -> Option<usize>;
    pub fn symbol(&self, index: usize) -> &Symbol;

    /// Name for any PC: exact entry, containing function (`name+0xNN`), else hex.
    pub fn resolve(&self, pc: u32) -> String;

    /// Function-entry test used on the hot path (bitset).
    #[inline]
    pub fn is_entry(&self, pc: u32) -> bool;

    /// Annotated static disassembly of `host.lst` (§7).
    pub fn annotate_listing(&self, listing: &str, lo: u32, hi: u32) -> String;

    pub fn len(&self) -> usize;
}
```

Parser rules (mirrors `tools/re/export_ghidra_a2l.py`, so both tools accept the same files):

* header row is mandatory and lower-cased; the address column may be `addr`/`address`/`start`;
* `end_addr`, `size`, `name`, `layer`, `subsystem`, `source_tu`, `callers_count`, `callees_count`,
  `confidence`, `notes` are optional — a missing `end_addr` is derived from `size`, a missing `size`
  from the next entry's address;
* columns beyond the declared header are ignored (they already occur: the DSP table has
  `source_tu`, the M32R table does not);
* addresses accept `0x`-prefixed hex or decimal; rows that fail to parse are skipped, not fatal;
* `is_code` = `layer`/`name` heuristic identical to the Python exporter's `_DATA_NAME_HINTS`
  (`boot_hdr_*`, `*_table`, `*_cfg`, `g_BOOT…`), so Ghidra and the emulator agree on data vs code.

### 3.3 Trace + profile state

```rust
pub struct TraceFrame { pub index: usize, pub depth: u32, pub start_packet: u64 }

#[derive(Default)]
pub struct Profiler {
    pub calls: HashMap<usize, u64>,        // entry index -> call count
    pub self_packets: HashMap<usize, u64>, // entry index -> exclusive packet count
    stack: Vec<TraceFrame>,                // bounded, e.g. 64 frames deep
    last_packet: u64,
}

impl Profiler {
    /// Called on every function entry. Closes the innermost frame (attributing the packets it
    /// consumed to `self_packets`) and opens a new one.
    pub fn on_entry(&mut self, index: usize, packet: u64);
    pub fn top(&self, n: usize) -> Vec<(usize, u64, u64)>;   // (entry, calls, self_packets)
    pub fn reset(&mut self);
}
```

Attribution is deliberately **exclusive-time by frame interleaving**: packets executed between two
consecutive entries belong to the innermost open frame. Re-entered frames are popped when the same
entry appears again, and the stack is capped (64) so runaway/interrupted frames cannot grow.

---

## 4. `src/cpu.rs` diff

Four fields, one helper, one call site.

```rust
// cpu.rs:187  pub struct Cpu {
    // ... existing fields ...
    /// Loaded symbol table (None = tracing/profiling disabled, zero overhead).
    pub syms: Option<Box<syms::SymbolTable>>,
    /// Print one line per function entry/exit to stderr.
    pub trace_calls: bool,
    /// Collect per-function call/packet counts.
    pub profile: bool,
    pub profiler: syms::Profiler,
```

```rust
// cpu.rs, new method next to recent_pc_history() (cpu.rs:220)
#[inline]
fn note_pc(&mut self, pc: u32) {
    // Caller guarantees syms.is_some() && (trace_calls || profile).
    let index = match self.syms.as_ref().and_then(|s| s.entry_index_if(pc)) {
        Some(idx) => idx,
        None => return,
    };
    if self.profile { self.profiler.on_entry(index, self.state.packets); }
    if self.trace_calls {
        let depth = self.profiler.depth();
        let line = format!("{}{}", "  ".repeat(depth.min(64) as usize),
                           self.syms.as_ref().unwrap().resolve(pc));
        eprintln!("{}", line);
    }
}
```

```rust
// cpu.rs:263  pub fn step(&mut self) -> Result<bool, CpuError> {
    let pc = self.state.pc;
    let tracing = self.syms.is_some() && (self.trace_calls || self.profile);
    if tracing { self.note_pc(pc); }        // <-- the only added line on the hot path
    self.recent_pcs[self.recent_idx] = pc;
    // ...
```

Notes:

* the guard is a single predictable `bool` (false in every existing command) — `bench` will show the
  cost as noise; `--profile` costs one bitset probe per packet;
* `Cpu::new` initialises `syms: None, trace_calls: false, profile: false, profiler: default()`, so
  **all existing behaviour is bit-identical when no symbols are loaded**;
* `trace_stdout` keeps its current semantics; when `--symbols` is given its line gains a symbol column
  instead of being replaced (`PC=0x000AD1B4 <cal_verify_jamcrc+0x000> W=…`).

---

## 5. `src/ipma.rs` (one convenience, no behaviour change)

```rust
// ipma.rs, after load_exe (ipma.rs:267)
/// Attach a symbol table for tracing/profiling. Returns the number of symbols.
pub fn attach_symbols(&mut self, path: &Path) -> Result<usize, String> {
    let table = crate::syms::SymbolTable::load_tsv(path)?;
    let n = table.len();
    self.cpu.syms = Some(Box::new(table));
    Ok(n)
}
```

---

## 6. `src/main.rs` (CLI surface)

New global flags, accepted by every subcommand:

```
--symbols PATH        load docs/re/m32r_symbols.tsv (default: none; tracing/profiling disabled)
--trace-calls         print symbol-resolved call entry lines to stderr
--profile             collect per-function call counts and exclusive packets
--profile-top N       with --profile, print the N hottest functions after the run (default 20)
```

New subcommand (annotated disassembly):

```
m32r_emu disasm [--addr HEX] [--len HEX] [--symbols PATH] [--lst PATH]
```

Default `--lst` = `tools/dsp_work/WS5/host.lst` (234 382 words, the canonical M32R disassembly the
symbol table was built from), default window = the whole image.

Profile output (after the existing per-command summary):

```
=== symbol profile: 1,284,551 packets / 1,402,110 insns (F1FT-14F397-AG) ===
  self%   packets    calls  function
  41.8%    537,204       16  cal_verify_jamcrc            @0x000AD1B4
  12.4%    159,330      812  flash_cal_reader_weird       @0x00089124
   8.1%    104,002       29  ahb_state_machine            @0x0006C738
```

Backtrace on failure (reuses the existing 32-entry ring, no `cpu.rs` change):

```
Error: PC=0x000C1234: unknown 32-bit insn 0xFFFFFFFF
== symbol backtrace (newest first) ==
  0x000C1234  cal_verify_jamcrc+0x080
  0x000AD2A8  cal_verify_jamcrc+0x0F4
  0x00089124  flash_cal_reader+0x000
  ...
```

---

## 7. Annotated disassembly: reuse `host.lst`, do not write a second decoder

`exec16_seq`/`exec32` decode instructions inline (`cpu.rs:360`, `cpu.rs:649`) and there is **no
decoder abstraction**: no mnemonic table, no `decode()` fn. Adding one would duplicate ~1 000 lines of
bit-twiddling a second time and would silently diverge from the *executable* decoder — a classic
double-source-of-truth trap.

Instead `disasm` annotates the already-canonical textual listing (`tools/dsp_work/WS5/host.lst`, the
same input `tools/re/build_m32r_symbols.py` used), which costs ~40 lines of line parsing:

```
0x000AD1B4  3E FF FF 20      add3 sp,sp,#0xFE20      ; <<< cal_verify_jamcrc  [VERIFIED] 588 B
0x000AD1B8  4F 3E            st r8,@-sp
...
0x000AD298  72 00 00 0C      ldi8 r0,#12             ; <<< (no symbol)
```

Formatting: keep the original address/bytes columns verbatim, append ` ; <<< <name> [<confidence>] <bytes> B`
on lines that are symbol entries, and close functions with ` ; <<< end <name>`. `--addr/--len` window the
output so a 10 MB listing is never dumped by accident.

DSP side: `dsp_symbols.tsv`/`dsp_full.dis` are served the same way by a future `disasm-dsp`
(mirror of the same code path, different listing file); the M32R path is the only one needed now.

---

## 8. Tests (`tests/symbols.rs`, new)

| Test | Asserts |
|---|---|
| `loads_repo_table` | `SymbolTable::load_tsv(docs/re/m32r_symbols.tsv)` → >3000 entries, strictly ascending, first `>= 0x00010000` |
| `tolerates_extra_and_missing_columns` | header with an extra column and a missing `end_addr` parses; sizes derived correctly |
| `rejects_non_tsv` | binary/garbage input → `Err`, no panic |
| `entry_and_resolve` | `0x000AD1B4` resolves exactly; `0x000AD1B8` renders `…+0x4`; unknown PC renders hex |
| `bitset_matches_map` | for every symbol, `is_entry(addr)` is true and `is_entry(addr+2)` false (odd offsets) |
| `trace_records_calls` | `bare()` PIC loop calling a known address with symbols attached records ≥1 call for it |
| `profile_exclusive_sums` | exclusive packet counts never exceed total packets, and the top entry is stable across two runs |
| `no_symbols_no_overhead` | with `syms: None`, `run_cal_verify` result is identical to the pre-change numbers (regression guard) |
| `disasm_annotates` | windowed `annotate_listing` contains the symbol name on the entry line only |

---

## 9. Shared artifact contract

Both the emulator and `tools/re/export_ghidra_a2l.py` read `docs/re/m32r_symbols.tsv`; the emitter also
reads the DSP table and the calibration/UDS JSON. The contract both implement:

```
addr  end_addr  size  name  layer  subsystem  [source_tu]  callers_count  callees_count  confidence  notes
```

* column order is **not** significant (lookup by name), extra columns are ignored;
* `addr` is mandatory; for M32R it is always `flash_addr` (image base `0x00010000`), for DSP it is the
  DSP address (`0x1080_xxxx` L2 / `0x80xx_xxxx` DDR2 / `0x8111_xxxx` text);
* `cal_schema.json` (real shape, produced by `W1-CAL-SCHEMA`): `records[]` carry `index`, `offset`,
  `size`, `flash_addr`, `family`; the per-record field layouts live once per family under
  `families[<name>].fields[]` with `offset`, `size`, `type` (`f32`, `u16`, `f32[5]`, `pad`, `bytes`),
  `count`, `units` (`-` = none), `stock_rec_values`. Flash address is always
  `0x00902000 + record.offset + field.offset` — verified for all 3 288 stock values against
  `firmware/stock/extracted/F1FT-14F398-AG.block00.0x00902000.bin`;
* `m32r_uds_tables.json`: table anchors and handler addresses (`uds_dispatch.services[].instances[].handler`,
  `dids.entries[].read_handler`, `routines.entries[].subfunctions.*.handler`) are cross-checked against the
  M32R symbol entries — currently 113/113 handlers resolve exactly.

---

## 10. Risks and non-goals

| Risk | Mitigation |
|---|---|
| Hot-path cost of tracing | bitset probe (~ns) behind one bool; off by default; `bench` before/after |
| Symbol names colliding with Rust identifiers | names are only ever printed, never code-generated |
| Trace volume on long runs (millions of entries) | `--trace-calls` writes to stderr only; document `2>` redirection; `--profile` is the bulk-mode answer |
| Frame stack overflow on interrupts/tail calls | cap at 64 frames, drop oldest on overflow, count a `frames_dropped` counter |
| Stale symbol table (regenerated while emulating) | table is loaded once at start; document that it must be reloaded per run |
| Divergence between the Rust parser and the Python exporter | identical column rules and the same data/code heuristic; `--self-test` in the Python tool asserts the live TSVs, `tests/symbols.rs` asserts the same file from Rust |

Non-goals: no change to hook semantics, no new crate, no `.tsv`/`.json` writing from the emulator, no
Ghidra/ASAP2 emission from Rust (that stays in `tools/re/export_ghidra_a2l.py`), no modifications to
the patching/CRC paths.

---

## 11. Rollout order

1. `src/syms.rs` + `tests/symbols.rs` (`cargo test`) — nothing else touched.
2. `src/cpu.rs` fields + `note_pc` + the one `step()` line; `cargo test` must stay green with
   `syms: None` (proves zero behaviour change).
3. `src/lib.rs` module line, `src/ipma.rs::attach_symbols`.
4. `src/main.rs`: flags, profile summary, backtrace printer, `disasm` subcommand, usage text.
5. `bench` before/after on `0xAD1B4` (expect <2 % with everything off, ≈5–10 % with `--profile`).
6. Only then: wire the same symbols into `sim-uds-upload`/`sim-vision` outputs if useful.

Total estimated diff: **~500 added lines**, 1 modified line in an existing hot function, 4 new fields.
