
## 5. Free DDR2 verification

Claim under test: "`0x81221200..0x82000000` (~14 MB) is unused". Result: **confirmed for the running application**, with
one refinement (the stage-1 loader uses `0x81400000..0x81E02BD6` before the application starts) and two additional
unreferenced holes below `0x81000000`.

### 5.1 Checks performed and results

| # | Check | Tool | Result | Tag |
|---|---|---|---|---|
| 1 | High halves of **all 6901 `MVKH`/`MVKLH`** instructions in the image (all code sections incl. L2) | `constscan.py` → `mvkh_all.tsv` | Present `0x8xxx` halves: `8000, 800B, 8016, 801B, 801C, 8021, 802C, 8037, 8042, 804D, 8080, 8081, 8086, 8088, 8090, 8091, 8093, 8097–809F, 80A0–80A6, 80F0, 80F2, 8100–8122` plus arithmetic constants (`8765, 88E3, 893A, 89AB, 8E38, 8FFF`). **None in `0x8123..0x81FF`, none in `0x80A7..0x80EF`, none `0x80F1`/`0x80F3..0x80FF`, none `0x8200`.** Highest `0x8122xxxx` constant = `0x81221000` (ISTP, §3) | **[VERIFIED]** |
| 2 | Constant propagation over the whole listing (MVK/MVKH/MVKL/MVKLH/ZERO/SET/CLR/SHL/SHRU/ADDK/ADD/SUB/ADDA*/OR/AND/XOR/MV), 55 315 register-constant events | `constscan.py` → `consts.tsv` | Values in `81221200..82000000`: 3 events (`811DF74E`, `811DF7AC`, `811DF820`); in `80A6A4A0..80E00000`: 2 (`8115C0D0`, `8115C100`); in `80F2B744..81000000`: 0. All 5 are artefacts of the linear (non-flow-sensitive) scan — see below | **[VERIFIED]** by reading each site |
| 3 | Aligned 32-bit words in all initialised data (Sec 1,2,3,6,11,12,15–20 + every cinit destination) with a value in the three ranges | `ptrscan.py` | `80A514F8..80A519E4` (7 words: `80C06060`, `80C0C0C0`, `80C0E0E0`, `80C0E060`, `80FF8040`) and `80A05BB0..80A05C04` (`81818282`, `81818181`) = byte/colour tables; Sec 15: `810FC5C0 … 810FE20C`, `8110864C`, `81108B50` = entries of the CRC tables (`810FC270..810FE270`, `81108400..81108C00`), `81103734..81103750` = `0x81` fill bytes, `810FE220`, `81108588` = CRC entries. **No pointer.** Unaligned scan: 35 hits, all straddles of the same byte patterns | **[VERIFIED]** |
| 4 | `.cinit` destinations, BIOS fill table, section load addresses | `cinit_ranges.py`, Sec 12 dump | highest cinit byte `0x80F2B743`; no fill-table entry and no section above `0x81221200` or inside the two lower holes | **[VERIFIED]** |
| 5 | BIOS `MEM` heap | §4.3 | one segment, `0x80E00000..0x80F00000`; end is far below `0x81000000` | **[VERIFIED]** |
| 6 | Size / bound constants (`0x82000000`, `0x02000000`, `0x01000000`, `0x00E00000`, …) | `consts.tsv` | `8121B8E0 SET A14,25,25` (= `0x02000000`) with `8121B8EC MVKH 0x80000000,A15`, `0x09FFFFFF`, `0x8FFFFFFF`, `0x42000000`, `0x49FFFFFF` is the BIOS cache routine's "is this address external memory" classification (`CMPGTU` only, no memory access); `811776A8` (`4 << 23`) and `8121AA74` are arithmetic masks; `0x00400000` at `811E966A` is the CODE SEG CRC length (WS2). The 33 K-references to `0x80000000` in application code are sign-bit / `INT_MIN` constants (checked: `811FCC54` MSB mask of a bit-serial CRC with poly `04C11DB7`, `811FD230..811FD2AC` 64-bit compare, `8122002C` STS init). **No loop bound or base in the free ranges.** | **[VERIFIED]** for the cited sites |
| 7 | EDMA3 PaRAM set-up | §7.4 | PaRAM entries are written through the EDMA3 LLD with run-time arguments: source = `job[7]` (frame data) + offset, destination = pointer taken from the ROI object (`811d5b60..6c`). No static source/destination constant exists, hence none in the free ranges | **[VERIFIED]** no constant; run-time values **[HYPOTHESIS]** (stay inside frame buffers / ROI buffers) |
| 8 | CCDC `SDR_ADDR` (`0x01C7042C` = base `0x01C70400` + word 11) | grep `STW …[11]` in `811D1xxx–811D2xxx` | three writers: `811d1c68 STW B0,*+A12[11]` (B0 = 0, init), `811d25d4 STW B0,*+B11[11]` (B0 = `*+A11[2]`, frame descriptor), `811d2b34 [!A0] STW B3,*+A11[11]` (ISR path). All run-time; the frame pool is the 7-entry table of §4.4 | writers **[VERIFIED]**; values **[HYPOTHESIS]** |
| 9 | Peripheral / megamodule pointers in data | `periph_ptrs.py` | only `80A314BC`, `80A320C4` (country-table bytes) and the EDMA3 config `80A520B8..C0` | **[VERIFIED]** |

Artefacts of check 2, each read in the listing **[VERIFIED]**:

```text
811df744  MVK.S1 0xffffb02c,A3 / 811df748 MVKH.S1 0x320000,A3   ; A3 = 0x0032B02C (member offset)
811df74e  ADD.L1 A3,A4,A4          ; A4 = function argument (object pointer); the scanner still held the
                                   ; previous function's A4 = 0x8110FACB (string) -> bogus 0x8143AAF7
8115c0d0  ADDAW.D1 A7,A15,A3       ; A7/A15 are loop variables of the preceding SPLOOP; stale scanner state
```

Not checkable statically (stated limitation): pointers computed at run time from a legal base plus a data-dependent
index (out-of-bounds writes), and pointers received from the host over HPI. Neither is "use" of the range by design.

### 5.2 The stage-1 loader and the top of DDR2

From `work\WS2\stage1.dis` (loader sections: stub `81000000`, L2 header `10800000`, init records `81C08AE8`, code
`81C02DE0..81C08A40`, tables `81C08A40`, const `81E00000..81E02BD6`):

```text
81c088a0  MVK.S2 0xfffffffc,B15 / 81c088a4 MVKH.S2 0x81df0000,B15 / 81c088a8 AND.D2 -8,B15,B15   ; SP = 0x81DFFFF8
81c088ac  MVK.S2 0x001c,B14     / 81c088b0 MVKH.S2 0x10800000,B14                               ; DP = 0x1080001C
```

All `MVKH` high halves in the loader: `0x10800000`, `0x81000000` (CRC base), `0x81400000` (container buffer),
`0x81600000` (inflate output), `0x81C00000` (own code/state, state at `0x81C00008`), `0x81DF0000` (stack),
`0x81E00000` (const), `0x81FF0000` (the `0x81FFFFFF` section-range test) **[VERIFIED]**. So before the application runs:

| Range | Loader use |
|---|---|
| `81400000-81600000` | 2 MB copy of the serial-flash container (WS2 §2.2) |
| `81600000-81C00000` | inflate output: zeroed (`memset 0x600000`), then filled up to `0x81824480` |
| `81C00000-81C08B84` | loader state, code, switch tables, init records |
| `… -81DFFFF8` | loader stack (grows down from `0x81DFFFF8`) |
| `81E00000-81E02BD6` | loader const (zlib tables/strings) |
| `81E02BD6-82000000` | not touched by the loader |

After the loader jumps to the entry point (`81c06668 B.S2 B0`) nothing returns to it: the application installs its own
vector table (`ISTP = 0x81221000`), resets the caches (§7.2) and has **no constant, pointer, cinit record or branch
into `0x81221200..0x82000000`** (checks 1–4). The loader region is therefore neither reused nor overwritten after
boot; it simply keeps stale loader bytes **[VERIFIED statically]**. It is rewritten on every DSP restart, so nothing
stored there survives a restart.

### 5.3 Conclusion — where new code and new variables can go

| Range | Size | In the image (loader accepts section)? | In CODE SEG CRC? | New code / const | New RAM variables |
|---|---:|---|---|---|---|
| `81221200-813FFFFF` | 1.87 MB | yes (`addr+size-1 < 0x81400000`) | **yes** | **yes — preferred.** Load as an extra boot-table section; the reference CRC is taken after loading (WS2 §1.3), so constant bytes are self-consistent | **no** — any run-time write trips error `0x810` |
| `81400000-81FFFFFF` | 12 MB | **no** (loader rejects, WS2 §2.2 check 7) | no | only if copied there at run time | **yes** — uninitialised at start (stale loader data; `81E03000..82000000` is never written by anyone); must be initialised by the patch |
| `80A6A4A0-80DFFFFF` | 3.59 MB | yes | no | possible (not CRC-monitored) | **yes — preferred** (use `0x80A70000..` to keep a margin). Can also carry an initialised data section in the image |
| `80F2B744-80FFFFFF` | 850 KB | yes | no | possible | yes (use `0x80F30000..`) |
| BIOS heap `80E00000-80EFFFFF` | 1 MB | — | no | — | yes, through the allocator: `0x8121A840(segid 0, size, align)` or `0x8121DBC0(segid 0, size, align, fill)`; task context, after BIOS init |
| `81000000-81221200` | — | occupied | yes | patch in place only (bytes are constant after load) | **no** |

Notes:
* All of `0x80000000..0x9FFFFFFF` is cacheable (MAR128..159 = 1, §7.2), so the free ranges behave like the rest of DDR2.
  Code copied or patched at run time would additionally need a cache write-back/invalidate.
* The small gaps `81110207..81110220`, `81217A74..81217A80`, `81220D64..81221000` are also inside the CRC window and
  unloaded; usable for a few constant bytes, never for variables.
* **[HYPOTHESIS]** Physical DDR2 size = 32 MB. It is implied by the loader executing at `0x81C0xxxx`, keeping const at
  `0x81E00000` and by its section bound `0x81FFFFFF`; the DDR2 controller configuration (`SDBCR` at `0x20000008`) was not
  decoded here. The first 30 MB (`..0x81E02BD6`) are **[VERIFIED]** present because the loader runs from them.
* **[HYPOTHESIS]** The two holes below `0x81000000` are unused link-map space. Evidence is the absence of any static
  reference; a memory dump after a few minutes of operation (fill pattern check) would turn this into a measurement.
