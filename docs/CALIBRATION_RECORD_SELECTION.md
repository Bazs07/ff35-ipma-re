# Calibration container, record selection, and a cross-platform comparison

This document records what was established by reverse engineering the IPMA calibration loader in
`F1FT-14F397-AG` (Renesas M32R, big-endian, loaded at `0x10000`), cross-checked against a second
vehicle platform: a **Ford Kuga Mk2.5 IPMA** calibration (`CV4T-14F398-AF`), for which both the stock
file and a third-party modified version ("LKA40 / LCA45") were available.

The Kuga comparison is what made the record-selection question concrete, so both are documented here.

---

## 1. Calibration container format

Both platforms use the same container, which confirms the loader analysis previously recorded in the
main README:

| Field | Meaning |
|---|---|
| `+0x00` | `"BootNfo\0"` signature |
| `+0x0C` | Magic `0xAA5AA555` — validated by the loader |
| … | start address, end address, CRC (position differs, see below) |
| `+0x28` | `"CSF…"` build tag, then `"_FSPR0000"`, then the ASCII part number |

### 1.1 The header layout is NOT the same on both platforms

This matters for any tool that parses these files:

| Offset | Focus Mk3.5 `F1FT-14F398-AG` | Kuga Mk2.5 `CV4T-14F398-AF` |
|---|---|---|
| `0x10` | start address `0x00902000` | ASCII `"A.D.C._CRCst"` |
| `0x14` | end address `0x0090840C` | (string continues) |
| `0x18` | CRC `0x340BC6D9` | (string continues) |
| `0x1C` | — | start address `0x00003000` |
| `0x20` | — | end address `0x00007427` |
| `0x24` | — | CRC `0xCEDEF18D` |

The Kuga inserts a 12-byte name string at `0x10`, shifting start/end/CRC down by 12 bytes. A parser
must detect this rather than assume fixed offsets.

---

## 2. The loader at `0x15D94` — confirmed behaviour

Disassembly (M32R) confirms the previously documented behaviour and adds detail. In order:

1. **Null check** on the header pointer.
2. **Alignment check** — `slli r0,#0x1E` followed by `bnez`, i.e. the low 2 bits must be zero
   (4-byte aligned).
3. **Bounds check** via the helper at `0x000AA110`, called with `(hdr, hdr+40)`.
4. **Magic check:**
   ```
   ld   r1,@(0xC,r0)        ; r1 = hdr[0x0C]
   seth r0,#0xAA5A
   or3  r0,r0,#0xA555       ; r0 = 0xAA5AA555
   bne  r1,r0, fail
   ```
5. **Relocation delta** is computed and stored as `out[0]`: the difference between where the block
   actually sits and where it expected to sit.
6. Then one of two paths is taken, selected by a check on `hdr+0x10`:
   - simple path: `out[8] = hdr + 0x1C`
   - descriptor-table path (see below)

**Updated 2026-11-30 (proven via M32R `0x000AD1B4` / `0x000AD8E4` disassembly & live emulation):**
The earlier conclusion that there was no payload CRC was **incomplete** — `0x15D94` only checks structural bounds and magic, while **`0x000AD1B4` and `0x000AD8E4–0x000AD910` enforce a two-stage runtime `JAMCRC-32`**! All **4 integrity layers** must be recomputed on every calibration edit:
1. **L1 — Per-record `JAMCRC-32` (`cal+0x74 + r*12 + 8`, all 30 records):** `~zlib.crc32(record_bytes) & 0xFFFFFFFF` (checked by `0x000AD1B4 → 0xA8C2C/0xA8B30`).
2. **L2 — `BootNfo +0x1C` metadata `JAMCRC-32` (`0xBFEB7F98` stock):** `~zlib.crc32(cal[0x00:0x10] + cal[0x28:0x1DC]) & 0xFFFFFFFF` (checked by `0x000AD8E4–0x000AD910`; mismatch causes `U2101-00` / `DTC 0x0E08`).
3. **L3 — VBF block `CRC16-CCITT`** (`0xC572` stock).
4. **L4 — VBF header `file_checksum` (`CRC32`)** (`0x0676391F` stock).

*(Note: `cal+0x18 = 0x340BC6D9` is a fixed algorithm tag `~crc32("123456789")`, not a payload CRC.)*

---

## 3. Record selection: a 12-byte descriptor table indexed by a configuration byte

This is the substantive new finding.

### 3.1 In the loader — the table is validated and relocated

```
ld   r5,@(0x1C,r0)      ; r5 = descriptor table base
ld   r0,@(0x20,r0)      ; r0 = entry count
ldi8 r3,#12
mul  r0,r3              ; r0 = count * 12      <- 12-byte entries
add  r5,r0              ; end of table
add  r5,<delta>         ; relocated
bl   0x000AA110         ; bounds check the relocated table
...
st   r2,@(0x8,r8)       ; out[8] = relocated table pointer
```

### 3.2 In the consumer at `0x000AD1B4` — the index is applied

Function entry establishes that `r9` is the first argument:

```
0x000AD1B4  add3 sp,sp,#0xFE20     ; 0x1E0 bytes of locals
0x000AD1B8  st r8,@-sp / st r9,@-sp
0x000AD1BC  mv r9,r4               ; r9 = arg0 (a caller-supplied struct)
```

and later:

```
0x000AD298  ldi8 r0,#12
0x000AD2A0  ldub r5,@(0x7,r9)      ; index = byte at arg0 + 7
0x000AD2A4  mul  r5,r0             ; index * 12
0x000AD2A8  add3 r0,sp,#0x20
0x000AD2AC  add  r5,r0 / ld r5,@r5 ; entry = table[index]; load pointer from it
```

**So which calibration record is live is decided by a single configuration byte** at offset `+7` of a
structure passed into this function.

### 3.3 The `0x624` record stride

`0x624` (1572) — the stride between repeated parameter records in the Focus calibration — appears in
the executable at `0x000AD28C`:

```
ldi16 r10,#0x624        ; total
ldi16 r11,#0x624        ; remaining
```

used as the length of a block moved in `0x80`-byte chunks (`cmpui r11,#128`, `add3 r1,r11,#0xFF80`).
This is consistent with one variant record being handled as a unit.

### 3.4 Resolved runtime record selection (Focus Mk3.5 EU — 2026-11-30)

The selection chain (`0xB36C0 → 0xB5AD8 → 0xAD7FC → 0xAD1B4`) is now **fully resolved** from disassembly and As-Built key matching (`DE00[0:6] + DE02[13]`):

- **Focus Mk3.5 EU As-Built (`DE00 = 06 01 01 02 01 12`, `DE02[13] = 0`):** selects variant row `0x0F` (15), which maps to:
  - **LKA / LCA active record:** **`Rec 5`** (`cal+0x2090`, flash `0x00904090`, `0x624` B) — proven in [`LCA_ALSO_SEBESSEGHATAR_2026-11-30.md`](LCA_ALSO_SEBESSEGHATAR_2026-11-30.md).
  - **AHB active record:** **`Rec 27`** (`cal+0x61B4`, flash `0x009081B4`, `0xC8` B, family `Rec 27–29`) — proven in [`IPMA_CSF2F0_VERIFIKALT_ARCHITEKTURA.md`](IPMA_CSF2F0_VERIFIKALT_ARCHITEKTURA.md).
- For any custom calibration edit, always verify all `13 LKA × 3 AHB = 39` combinations on the real M32R `0x000AD1B4` routine via `tools/m32r_emu verify-matrix --cal <CAL.VBF>`.

---

## 4. Cross-platform comparison: Kuga Mk2.5 vs Focus Mk3.5

| | Kuga `CV4T-14F398-AF` | Focus `F1FT-14F398-AG` |
|---|---|---|
| IPMA release | 4.27.0 | 4.93.06 |
| Load address | `0x3000` | `0x902000` |
| Block size | 17 448 B | 25 613 B |
| LKA speed-window records | 8 | 26 |
| "LCA" family records | 4 | 13 |
| AHB table records | 4 | 3 |
| Gain-curve records | 4 | 3 |

### 4.1 The Focus set is a superset of the Kuga set

The LKA speed-window family (identified by the invariant `37.04` marker following the threshold):

| Threshold | Upper | Kuga | Focus |
|---|---|---|---|
| 59.60 | 173.00 | 2 | 2 |
| 59.60 | 191.00 | 2 | 2 |
| 60.60 | 173.00 | 1 | 1 |
| 60.60 | 191.00 | 1 | 1 |
| 64.60 | 173.00 | 1 | 1 |
| 64.60 | 191.00 | 1 | 1 |
| **61.00** | **172.00** | 0 | **9** |
| **61.00** | **191.00** | 0 | **9** |

The Focus contains the Kuga's complete 8-record set unchanged, plus an additional 18-record group at
61.00 km/h with a distinct 172.00 upper limit that does not exist in the Kuga at all. This is
consistent with the newer release supporting more vehicle variants from one calibration — and with
the descriptor-table selection mechanism above.

### 4.2 Shared tuning is byte-identical

Ford reuses the same core ADAS tuning across both vehicles:

- **Block B (`Rec 14–16`, `0x3F8`, originally mislabelled "AHB table"):** speeds 15 / 25 / 30.5 / 40 km/h with 6000 / 6000 / 600 ms timers — identical across platforms (drives `HS 0x298 b5` lane bits; real AHB table is `Rec 27–29`, `0xC8` B).
- **LKA gain curve:** axis `[25, 27.8, 31.3, 36.1, 41.7, 70]` km/h, coefficients
  `[1.0, 1.0, 0.906, 0.82, 0.745, 0.69, 0.63, 0.56, 0.485, 0.278]` — identical.
- **"LCA" family threshold:** 80.00 in both.

### 4.3 Speed thresholds are stored twice — in km/h and in m/s

Every threshold appears in both representations, and both must be edited together:

| m/s | km/h | Present in |
|---|---|---|
| 16.67 | 60.00 | both |
| 17.94 | 64.60 | both |
| 16.95 | 61.02 | Focus only (5×) |
| 15.56 | 56.02 | Focus only (5×) |
| 17.60 | 63.36 | Kuga only (4×) |
| 27.78 | 100.01 | Kuga only (2×) |
| 28.05 | 100.98 | Focus only (3×) |

---

## 5. What the third-party Kuga modification actually changed

Diffing the stock Kuga calibration against the modified one gives an exact answer — **8 parameter
slots** (plus the checksum region):

| Offset | Stock | Modified | Note |
|---|---|---|---|
| `0x02454` | 16.67 | 9.72 | m/s: 60.0 → 35.0 km/h |
| `0x02458` | 17.94 | 11.11 | m/s: 64.6 → 40.0 km/h |
| `0x02DE4` | 64.60 | 40.00 | km/h |
| `0x03AE0` | 64.60 | 40.00 | km/h |
| `0x03348` | 80.00 | 45.00 | "LCA" family |
| `0x033D4` | 80.00 | 45.00 | |
| `0x03460` | 80.00 | 45.00 | |
| `0x034EC` | 80.00 | 45.00 | |

Two observations:

- The edit is **unit-aware and consistent** — the same hysteresis pair (35 on / 40 off) was applied in
  both the m/s and km/h representations.
- It **did not touch** the 59.60 or 60.60 records, nor the `60.00` value in the separate
  `… 0.38 50.00 0.50 [60.00] 10 3 1 1 …` record family that this project's own LKA patches target.

---

## 6. Implications for patching this module (updated 2026-11-30)

- **Active Focus Mk3.5 EU records are known:** **`Rec 5`** (`cal+0x2090`, LKA/LCA) and **`Rec 27`** (`cal+0x61B4`, AHB).
- **Important correction on the old `60.0` field (`rec+0x600`):** Disassembly proved that `rec+0x600` (`60.0`) is **`L_max` (max lookahead distance in meters)**, NOT an LKA speed threshold! The real LKA/LCA speed gates inside each `0x624` record are `+0x080` and `+0x334` (LKA arm), `+0x4AC` (LKA hold time), and `+0x598` (LCA arm). The old `LKA20..50.VBF` files that edited `60.0` were removed.
- **AHB records:** The `Rec 14–16` (`0x3F8`) block previously labelled "AHB table" in section 4.2 actually feeds `HS 0x298 b5` lane-assist bits; the **real AHB table is `Rec 27–29` (`0xC8` B)**.
- **4-layer reseal & live verification:** Use `tools/m32r_emu` (`patch-cal`, `verify-matrix`) or `tools/build_lca_cal.py` so that all 4 integrity layers (per-record `JAMCRC`, `BootNfo+0x1C`, VBF `CRC16`, VBF `CRC32`) are updated and verified `39/39 PASS` on live M32R `0x000AD1B4`. See [`../patches/00_FLASH_GUIDE.md`](../patches/00_FLASH_GUIDE.md) for the 7 verified VBFs.

---

## 7. Method notes

Tools used, all in this repository's sibling projects:

- `m32r_disasm.py` (table-driven M32R disassembler built from GNU binutils opcode tables)
- `m32r_calxref.py` / `m32r_calmap.py` (calibration cross-reference scanners — these confirmed that the
  calibration is **not** reached by absolute addressing from code; the only direct `0x902000`
  reference in the executable, at `0x000CF6F0`, turned out to be an upper bound for a different
  `0x900000`–`0x902000` region, not a calibration base pointer)
- VBF parsing and float-grid scanning scripts written for this comparison

All addresses in this document are absolute (executable loaded at `0x10000`), except calibration
offsets, which are relative to the start of the calibration block.
