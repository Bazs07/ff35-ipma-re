# W1-M32R-OSEK-SBL — M32192 low-level runtime, OSEK/RTOS, vectors, MMIO, SBL, DSP Stage-1

Scope: 100% code-backed reverse engineering of the Renesas **M32192** (big-endian M32R host MCU of the
Continental CSF2F0 IPMA, Ford Focus Mk3.5, ECU `0x706`) low-level runtime in `F1FT-14F397-AG`, plus the
Secondary Bootloader `F1FT-14F399-AD` and the embedded DSP Stage-1 loader.

Primary inputs (read-only):
- `D:\FF3.5 firmware mods\_github_staging\IPMA\tools\dsp_work\WS5\host.lst` — canonical word-by-word M32R disassembly (234,382 words, addr = `0x10000 + 4*line`)
- `D:\FF3.5 firmware mods\_github_staging\IPMA\firmware\stock\extracted\F1FT-14F397-AG.block00.0x00010000.bin` — 937,528 B AG image, flash `0x00010000..0x000F4E37`
- `D:\FF3.5 firmware mods\_github_staging\IPMA\firmware\stock\extracted\sbl\sbl.asm` + `F1FT-14F399-AD.block00.0x00820000.bin` (4,912 B SBL) + `F1FT-14F399-AD.header.txt` / `.manifest.json`
- Existing docs: [m32r_csf2f0_architecture.md](../architecture/m32r_csf2f0_architecture.md), [WS2_integrity.md](../dsp/WS2_integrity.md), [m32r_callgraph_summary.md](m32r_callgraph_summary.md), [m32r_symbols.tsv](m32r_symbols.tsv)

Tags: **[VERIFIED]** = read instruction-by-instruction / byte-exact in this analysis. **[HYPOTHESIS]** = inferred
from context, not yet proven instruction-by-instruction.

---

## 0. Memory map

| Address range | Size | Content | Tag |
|---|---|---|---|
| `0x00000000..0x0000FFFF` | 64 KB | **Primary bootloader** (not present in any VBF; only its *effect* is visible: it jumps to `0x10000`) | [VERIFIED absence in all VBFs; HYPOTHESIS on its content] |
| `0x00010000..0x000F4E37` | 937,528 B | `F1FT-14F397-AG` M32R application (this analysis) | [VERIFIED] |
| `0x00100000..` | ext. bus | **HPI window to DM6437**: HPIA `0x100008`, HPID `0x10000C`, HPID-auto-inc `0x10001C` (used by `0x4F3EC`/`0x4F528`/`0x90C4C`) | [VERIFIED] |
| `0x00200000` | logical | DSP container block (`F1FT-14F397-BE`); lives in an **external SPI flash on the DSP**, not in M32R flash — read by the DSP stage-1 loader, mapped to logical `0x200000` by the download path | [VERIFIED per WS2 §2.4] |
| `0x00800000..0x00803FFF` | 16 KB | **On-chip peripheral (MMIO) space** | [VERIFIED] |
| `0x00804000..0x0083FFFF` | 16 KB | **Internal data RAM**. `.data` VMA `0x804008..0x806130`, stack-canary region `0x8064C8..0x806130`, BSS `0x8064CC..0x82F688`, boot RAM top `0x82FEE0` | [VERIFIED] |
| `0x00902000` | 0x640D B | Calibration block `F1FT-14F398-AG` (referenced from app at `0xCF6F0` etc.) | [VERIFIED] |
| `0x00820000..0x0082132F` | 4,912 B | **SBL `F1FT-14F399-AD` runs from RAM** (VBF `call = 0x820000`; the address is in the RAM window, so the primary bootloader downloads it to RAM and calls it) | [VERIFIED from manifest + address range] |

Internal flash total = 1 MB (`0x0..0xFFFFF`), proven by the SBL block table at `0x82125C` (20 × `{start,end}`:
`0..0x1FFF, 0x2000..0x2FFF, 0x3000..0x3FFF, 0x4000..0x7FFF, 0x8000..0xFFFF` = bootloader area, then
`0x10000..0xFFFFF` in 64 KB blocks) [VERIFIED]. A data-flash alias range `0x804000..0x81FFFF` appears in the
app's BootNfo scan ranges [VERIFIED per WS2 §2.4, citing `0xD4704..`].

---

## 1. Startup & boot sequence (`0x10000` entry → `StartOS`)

### 1.1 Entry handoff
- CPU vector 0 (reset) at `0x00010000` = `bra.l 0x000AB750` [VERIFIED, host.lst line 0].
- `0xAB750`: trampoline `seth r0,#0xD / or3 r0,r0,#0x2340 / jmp r0` → real reset handler at **`0xD2340`** [VERIFIED].
- The primary bootloader (`0x0..0xFFFF`) hands over by jumping to `0x10000` after any download; the AG image
  takes it from there. [HYPOTHESIS: exact register setup at handoff — PBL is not in any VBF]

### 1.2 Reset handler `0xD2340..0xD24F8` — step by step [VERIFIED unless noted]

| PC | Action |
|---|---|
| `0xD2340` | `clrpsw #0x40` — clear PSW bit 6 (IE: interrupts disabled) |
| `0xD2344` | `ld24 r2,#0x810000; mvtc r2,spu` — **user stack pointer SPU = `0x810000`** |
| `0xD234C` | `bra.l 0x83888` — early HW init: writes `90` to `0x82FEEC` (boot RAM top marker `0x82FEE0+0xC`), clears/sets bit 2 of MMIO `0x800707`/`0x800727` (port), zeroes `0x82176A`, calls `0x84C84` |
| `0xD2350..0xD2458` | installs exception/IRQ handler addresses into RAM shadow: stores handler ptr to `0x82FFF4` and ORs the vector number into byte `0x82FEED` via helper `0x83978` (`ldub @0x82FEED; or r4&0xFF; stb`), with vector numbers **1, 2, 4, 8, 16, 32, 64** and handler addrs `0xD236C, 0xD2380, 0xD23A4, 0xD23CC, 0xD23EC, 0xD2414, 0xD243C`; also `mvtc r0,cr7` with `0x7C00` then `0x7D00` (cache/PSM control [HYPOTHESIS]) |
| `0xD245C` | `[0x82FFFC] = 0xD2500`, `[0x82FFF4] = 0xD2840` (default exception handlers) |
| `0xD2484` | `ld24 r2,#0x8064C8; mvtc r2,spi` — **interrupt/supervisor stack pointer SPI = `0x8064C8`** |
| `0xD248C` | `ld24 r12,#0x800000; clrpsw #0x40; bl.l 0xAA1B8` — MMIO/port init: zeroes port data regs `0x800720..0x800736`, `0x800213 &= 0xFC`, `0x800238 |= 0x80`, `0x800212 &= 0xF8` (see §4) |
| `0xD2498` | `bl.l 0xAB4E0` — currently a no-op (`jmp lr`) [VERIFIED] |
| `0xD249C` | **BSS zero**: `0x8064CC .. 0x82F688` (`0x291BC` bytes) set to 0 [VERIFIED: loop at `0xD24AC..0xD24B4`] |
| `0xD24B8` | **`.data` copy**: `0x2124` bytes from flash LMA `0x1027C` → RAM `0x804008`, then 4 bytes from `0xEC408` → `0x80612C` [VERIFIED: loops at `0xD24C8`/`0xD24E8`]. So `.data` = `0x804008..0x806130`, LMA `0x1027C..0x123A0` + 4 B tail at `0xEC408` |
| `0xD24F8` | `bl.l 0xAC2C0` — **OS start**: calls `0xAB6EC(1)`, `0xAB6EC(2)`, `0xAB6EC(5)` (ActivateTask 1, 2, 5) |

`0xAB6EC(r4)` = ActivateTask: reads `0x805DFC`, calls `0xA77A0`, uses task-id table `0xE71F8` (`1,2,5,3,4,6,7,8,9,10,44,...`), dispatches via the big switch `0xAB4E4`; **case 5 → `0xAB5B8` → `0xD27F0`**: `mvtc 0,psw`, fill `0x8064C8..0x806130` with `0xAAAA` (stack canary [VERIFIED loop at `0xD2804`]), `mvtc 0x8064C8,spi`, `bra.l 0x8BBA4` = **`StartOS`** [VERIFIED].

### 1.3 `StartOS` = `0x8BBA4` [VERIFIED]
- Sets trace byte `0x82635A = 57`, calls `0x8BFB8`, inits OS state: `0x826354 = 0` (next task), `0x826350/0x82634C/0x826352/0x82634E = 0xFFFF` (current task = none), `0x826362 = 0`, `0x82635C = 0`, `0x82635E = 0`, `0x826361 = 1`, `0x82635B = 0`, `0x826348 = 0x6601` via error hook `0x8C58C`.
- Clears 30 bytes at `0x82631E` and 30 u16 at `0x82628E = 0xFFFF`; for each task `i < 14`: state `0x826302[i] = 4`; if byte `0xE3BC4[i]` nonzero → `0x8D5A4(i)`.
- Calls `0x8DE4C` (init per-task alarm countdowns `0x8262CA[i]` from `0xE3B7E[i]` if `0xE3BFE[i]!=0`, and event masks `0x8262E6[i]` from `0xE3B9A[i]`), then `0xAC2AC`, then **sets PSW IE (`or3 r0,r0,#0x40; mvtc r0,psw`)** at `0x8BD4C`, then idles in a loop polling `0x800707` bit 3 (`0x8BDAC..0x8BDB4`) — the scheduler now runs via interrupts. [VERIFIED]

### 1.4 BootNfo header & image tail [VERIFIED byte-exact]
- `0x10200..0x10227` (0x28 B): `"BootNfo\0"`, `+0x08 = 0x007C6314`, `+0x0C = 0xAA5AA555`, `+0x10 "A.D.C._CRCst\0"`, `+0x1C = 0x00010000` (start), `+0x20 = 0x000F4E37` (end), `+0x24 = 0x0CBC60C1` (CRC-32 over payload with those 4 B excluded), `+0x28 "CSF2F0\0\0"`, `+0x30 "APP_release\0"`, `+0x3C = FF 1E 0A 10`.
- Tail `0xF4E18..0xF4E37`: `0xF4E18 = 0x00008A0C` (stage-1 length in bytes), `0xF4E1C = 0x00002283` (stage-1 length in **words**, used by `0x90F5C`: `ld r9,@0xF4E1C; slli r9,#2`), `0xF4E2C = 0xB0F0FFFF` sentinel, **`0xF4E30 = 0x46C3AE4E` (CRC-32C tail)**, `0xF4E34 = 0xB0F0FFFF` sentinel.
- Free flash: `0x1013C..0x101FF` all `0xFF` (196 B, the only free area; Tier-0 hook cave) [VERIFIED].
- Extra config at `0x11A00..0x11AF0`: 13 × `{0x8DFA0, 0xE3D2C, base, top}` records (base `0x8056F4+0xC*i`, top `0x826368+0xC*i`) — "BUF objects" (error string `"Failed to initialize BUF-objects"` at `0xE39C0`); handler table `0xE3D2C = {0x8DFA0, 0x8E03C, 0x8E054, 0x8E094}`; then `0x11AD8..`: `0xD0000, 1, 3, 1, 0x10000, 0x1FFFF, 0...` (flash scan range `0x10000..0x1FFFF` etc.) [VERIFIED bytes].

### 1.5 Runtime integrity checks [VERIFIED mechanism]
- The image carries 4 integrity layers (see [m32r_csf2f0_architecture.md](../architecture/m32r_csf2f0_architecture.md) §2.2): runtime **~CRC-32C tail** `0x46C3AE4E` @ `0xF4E30` (reflected Castagnoli, poly `0x82F63B78` — constant found at rodata `0xE7478`), BootNfo CRC-32 `0x0CBC60C1` @ `0x10224`, VBF block CRC-16, VBF `file_checksum`.
- Runtime scanner: a task body entered via table `0xE05DC → 0x84012` walks the BootNfo record list pointed to by `[0x821718]` (record: `+4` = end address, e.g. `0xF4E37`). At **`0x840A4..0x840B4`**: `r2 = [rec+4]; r0 = [r2-7]` → reads flash word at `end-7` = **`0xF4E30`**, compares against `~[0x82171C]` (the runtime-computed CRC-32C); mismatch → `or3 r9,r9,#2` (error flag → event). [VERIFIED]
- IEEE CRC-32 (JAMCRC, `~zlib.crc32`) table located at **`0xE767C`** (table[1] = `0x77073096`) — used for the calibration record CRCs (`0xA8C2C/0xA8B30`, `0xAD8E4..0xAD910`). [VERIFIED]

---

## 2. CPU vector table, interrupt dispatch & exception handlers

### 2.1 Vector table at `0x10000` [VERIFIED from host.lst + raw bin]
23 `bra.l` slots at `0x10000..0x10090` (vector # = offset/4), then `0x10094..0x1013B` is a second region ("boot
parameter table") that doubles as extended vector entries (direct addresses, consumed by the dispatcher §2.2):

| Slot addr | Vector # | Target | Meaning |
|---|---|---|---|
| `0x10000` | 0 (reset) | `0xAB750` → `0xD2340` | reset (§1.2) |
| `0x10010` | 4 | `0x8C5B0` | exception → reports error `0x2801` via `0x8C564`, returns |
| `0x10020` | 8 | `0xA944C` → `0xA7518` | → event **12** via `0xAAE0C` |
| `0x10030` | 12 | `0xA9458` → `0xA7524` | → event **11** via `0xAAE0C` |
| `0x10040..0x1007C` | 16..31 | `0xA7620..0xA76D4` (16 stubs) | each stub: `ldi8 r4,#(79..94); bl.l 0xAAE0C` → event dispatcher (IRQ sources; mapping of specific sources to 79..94 = [HYPOTHESIS]) |
| `0x10080` | 32 | `0xD24FC` | **master IRQ dispatcher** (§2.2) |
| `0x10084..0x1008C` | 33..35 | self-loop `bra.l` | unused |
| `0x10090` | 36 | `0xD2880` | saves r2,r3,lr,acc,r4-r7, calls `0xA9464`, restores, `rte` (a second-level exception/IRQ entry) |

Extended/direct entries inside `0x10094..0x10138` (fetched by the dispatcher when ICU offset ≥ 0x94):
`0x100BC = 0x0008DEE4` (**OS tick handler**, see §3.4), `0x100A8..0x100C4 = 0xA76E1, 0xA76ED, 0xA76F9, 0xA7705,
0xA7711, 0x8DEE5, 0xA771D, 0xA7729, 0x4F6B1`, `0x100DC = 0x508E9`, `0x100E4 = 0x523C9`, `0x100E8 = 0x4F7B9`,
`0x100F0 = 0xD25E5`, `0x10108 = 0x50EE9`, `0x1010C = 0x26ED9`, `0x10110 = 0x2564D`, `0x10114 = 0x7D431`,
`0x1011C = 0x7D249`; default = `0x8C5B0` (error). [VERIFIED as data; per-source meaning HYPOTHESIS]

### 2.2 Master IRQ dispatcher `0xD24FC` (vector offset `0x80`) [VERIFIED]
1. Saves r0, PSW, r1, r2, r3, lr on the (interrupt) stack.
2. `r1 = ldub @0x800004` (**ICU cause register**, saved), `r1 = ldh @0x800000` (**ICU vector-offset register**, u16 byte offset into the table at `0x10000`).
3. `r0 = [0x10000 + r1]` = vector word. If `r0 & 1 == 0` → `jl r0` (direct ISR address, e.g. tick `0x8DEE4`).
   Else the word is a `bra.l` instruction: clear bit 1, then at `0xD257C`:
   - if offset == `0xF0` → **reschedule/context switch** `0xD25E4` (§3.3);
   - else store offset>>2 to `0x826365`, push BBPC (`mvfc r1,cr6` — the exception return PC), accumulators
     (`mvfachi/mvfaclo`), r4-r7, bump counter `0x82635E`, set `PSW = 0x40`, `jl r0` (execute the vector's `bra.l`,
     e.g. an IRQ stub at `0xA7620..`), on return restore and loop back to `0xD2540`.
4. Epilogue `0xD2540`: if `[0x806130] != 0xAAAA` call `0x8BE2C` (scheduler post-hook); pop r1 → `stb @0x800004`
   (ICU acknowledge), pop r3,r2,r1,r0, `mvtc r0,psw`, **`rte`** (returns via BBPC=CR6 / BBPSW). [VERIFIED]

M32R CPU mechanics used here [VERIFIED from code + repo emulator `emulator/m32r_emu/src/cpu.rs:64`]:
CR0=PSW (bit 6 = IE), CR1=CBR, CR2=SPI, CR3=SPU, CR4=BPC; on exception the CPU saves PC→CR6 (BBPC) and the
handler returns with `rte`; task start hijacks this by loading CR6 with the task entry (`0xD279C`).

### 2.3 IRQ stubs → events
The 16 stubs at `0xA7620..0xA76D4` (vectors 16..31) each do `ldi8 r4,#(79+i); bl.l 0xAAE0C; jmp lr` — i.e. they
raise OSEK-ish **event 79..94** in the event dispatcher `0xAAE0C`. Which physical source maps to which of
79..94 is [HYPOTHESIS] (the ICU offset comes from HW register `0x800000`).

### 2.4 Event dispatcher `0xAAE0C(event)` [VERIFIED structure]
- IRQ-lock via `0xD27D4` (reads PSW bit 6), calls `0xD14CC`, stores event to `0x805D84`, calls `0xAAB5C`
  (SetEvent core), then walks the **event table at `0xE8384`** — 9-byte records, `rec = 0xE8384 + 9*event`:
  byte[0] → `0xAAB58` if 1, byte[1] → `0xAB740` if 1, byte[2] → IRQ re-enable, byte[3] → `0xAA9A0(event)` if 1
  (wake task: writes `0x82FF00`, copies event mask into the task's TCB at `0x82FEE0+0x3C` area), byte[4] → `0xD14E0`,
  byte[5] → `0xAAAE0` if 1, byte[7] → `0xAB1B4(event,1)` if 1, byte[8] → `0xAB174(event,0)` if 1.
- Table decoded for events 0..82 (`ev2 = 01 01 00 00 00 01 01 00 00`, `ev4 = 01 01 01 01 00 01 01 00 01`, …);
  beyond ~ev82 the region turns into float constants, so the table has ≈83 entries. [VERIFIED for 0..82]

---

## 3. OSEK-like RTOS: tasks, alarms, scheduler

The kernel is the code cluster **`0x8B9xx..0x8Dxxx`** plus the dispatch code at `0xD24FC..0xD27BC`.
It is a small OSEK/VDX-flavoured kernel (tasks, events, alarms, resources) — [VERIFIED structures below;
the "OSEK" naming is HYPOTHESIS from API shapes].

### 3.1 OS state variables (RAM `0x826xxx`) [VERIFIED]
`0x82634E` current task (u16, `0xFFFF`=none), `0x82634C`/`0x826350`/`0x826352` scheduler copies, `0x826354` next task,
`0x826344` tick counter (u16), `0x826302[14]` task state bytes (0=never started, 1=running/ready, 3=waiting, 4=init),
`0x821AD8[14]` saved SPU per task, `0x8261D8` ready bitmap (u16 array), `0x82635A` trace byte, `0x82635E` IRQ depth,
`0x826348` error/event log u16, `0x8262CA[14]` alarm countdowns, `0x8262E6[14]` alarm event/action ids,
`0x82FFF4`/`0x82FFFC` default exception handlers, `0x82FEED` vector-number shadow byte, `0x82FEE0` boot RAM top.

### 3.2 Task configuration tables (flash) [VERIFIED byte-exact]
- **Task entry table `0xE3A54[14]`** (used at `0xD2794`: `ld r1,@(0xE3A54+4*task); mvtc r1,cr6`):
  `A8058, A7FBC, ABDC0, A7FCC, ABD04, A8638, A8068, ABE2C, A88DC, A82F8, A8078, ABE78, ABE68, ABFB4`
- **Stack-top (SPU init) table `0xE39E4[14]`** (used at `0xD27A0`: `mvtc r1,spu`): `821E10, 822180, 822780, 8229B0,
  822E60, 823040, 823568, 823968, 823B68, 824F68, 825AD0, 825D00, 825F80, 8261D8` — stack tops in RAM
  `0x821E10..0x8261D8` (sizes ≈ deltas `0x370, 0x600, 0x230, 0x4B0, 0x1E0, 0x528, 0x400, 0x200, 0x13A0, 0xB68,
  0x230, 0x280, 0x258` B [HYPOTHESIS: bottoms = next top]).
- **TCB pointer table `0xE3A1C[14]`** (used at `0xD2688`: `ld r2,@(0xE3A1C+4*task); lduh r2,@r2` = task state u16):
  `821B10, 821E10, 822180, ..., 825F80` (TCB+0 = u16 state, `0xAAAA` = uninitialised).
- **Priority table `0xE3A92`** (u16 bitmask per task, read at `0xD2800`): `0x2000, 0x0008, 0x0002, 0x0001, 0x2000,
  0x1000, 0x0800, 0x0400, 0x0200, 0x0100, 0x0080, 0x0040, 0x0020, 0x0010` — i.e. prio bits 13, 3, 1, 0, 13, 12..4.
- **Event id per task `0xE3AB0`** (u16): `28, 30, 31, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, (0x7D7C)`; **type byte
  `0xE3BD2`**: `0,1,1,1,2,2,...` (0 = idle/autostart special, 1/2 = basic/extended [HYPOTHESIS]).
- Task-id list `0xE71F8`: `1, 2, 5, 3, 4, 6, 7, 8, 9, 10, 44, 1, 1, ...` (activation order) [VERIFIED].

### 3.3 The 14 tasks [VERIFIED table; app meaning HYPOTHESIS]

| # | Entry | SPU | Prio | First calls observed (host.lst) |
|---|---|---|---|---|
| 0 | `0xA8058` | `0x821E10` | 13 | `bl 0x8F058` (main init), then `0x8D724` (TerminateTask) |
| 1 | `0xA7FBC` | `0x822180` | 3 | `bl 0x134F8`, `0x8D724` |
| 2 | `0xABDC0` | `0x822780` | 1 | WaitEvent(1) loop (`0x8CC38`) → runnable 2 (`0x8CA74`), `0xA9470` |
| 3 | `0xA7FCC` | `0x8229B0` | 0 | `0x82820` init, WaitEvent(13), `0x8CB6C(3)`, `0x8CA74(4)`… |
| 4 | `0xABD04` | `0x822E60` | 13 | WaitEvent(1) → `0x8CA74(1)` |
| 5 | `0xA8638` | `0x823040` | 12 | WaitEvent(105) → `0x8CA74(1)` |
| 6 | `0xA8068` | `0x823568` | 11 | `bl 0x8EF14`, `0x8D724` |
| 7 | `0xABE2C` | `0x823968` | 10 | WaitEvent(1) → `0x8CA74(7)`, `0xCF488(10)` |
| 8 | `0xA88DC` | `0x823B68` | 9 | WaitEvent(6) → runnable 2 = **`0x90F44` DSP/HPI boot** (`r4=0x100000, r5=0x02020202`), then `0x910D4`/`0x910FC` poll, result → `0x805A8C`; this is the DSP boot state machine [VERIFIED] |
| 9 | `0xA82F8` | `0x824F68` | 8 | loop over table `0x82BE74` |
| 10 | `0xA8078` | `0x825AD0` | 7 | `0x82BC7C`, `0xD3448` (TSR result consumer chain), event `0xF9` |
| 11 | `0xABE78` | `0x825D00` | 6 | `0x8B9E0`, then ActivateTask(6,7,8,9,…) via `0xAB6EC` — startup/activation task |
| 12 | `0xABE68` | `0x825F80` | 5 | `bl 0x87274`, `0x8D724` |
| 13 | `0xABFB4` | `0x8261D8` | 4 | `0x8CB6C(13)`, `0x8CA74(r)`, `0xA9510` — background/idle-ish loop |

Kernel API wrappers (all in `0x8Cxxx`, error codes via `0x8C5C8` + `0x8BF44`): [VERIFIED entry points]
`0x8CC38(r4)` = **WaitEvent** (err `0x4404`), `0x8CB6C(r4,r5)` = **GetEvent/SetEvent-ish** (err `0x4301`),
`0x8CA74(r4)` = **call runnable/callback r4** (err `0x4201/0x4202`), `0x8D724` = **TerminateTask/ChainTask**
(err `0x1204`, switches via prio table `0xE3AAE`), `0xAB6EC(r4)` = **ActivateTask**, `0x8C180` = SetAlarm core,
`0x8C8C0` = SetEvent core, `0x8D5A4` = task wake, `0x39C40/0x39C74` = IRQ lock/unlock (PSW bit 6).

### 3.4 Scheduler & context switch [VERIFIED]
- The **reschedule** pseudo-vector: dispatcher offset `0xF0` → `0xD25E4`.
- `0xD25E4`: store vector, read current task `0x82634E`; if its state `0x826302[t]` == 1 → `0x8DE30`; then save
  context onto the task's own stack (SPU): 7 × r1-slot, r4..fp, CR6 (BBPC), accumulators; store SPU to
  `0x821AD8[task]`; read next task `0x826354`; if `0xFFFF` → idle path `0xD26AC`; else set current = next
  (`0x82634C`/`0x82634E`), and either **start** it (`0xD2710`: build fake frame — push `0xC000`, `sub sp,#12`,
  push `0x8C5A0` (exit addr), push `7` (PSW), `cr6 = 0xE3A54[task]`, `spu = 0xE39E4[task]`,
  `stb 0xFF @0x826365`, `bra 0xD2540` → `rte` into the task) or **resume** it (`0xD2720`: reload SPU from
  `0x821AD8[task]`, pop acc/CR6/r12..r1, `mvtc spu`, → `0xD2540` → `rte`).
- **OS tick**: ICU vector offset `0xBC` (slot `0x100BC` = `0x8DEE4`): `0x8DEE4` reads MMIO **`0x800230` bit 6**
  (timer compare flag); if set: `0x826344++` (tick), IRQ-lock, call **alarm tick `0x8AB94`**, clear the flag
  (bit 1), then call `0xAC298` (which performs the reschedule). [VERIFIED]

### 3.5 Alarms / cyclic periods [VERIFIED table]
- **Alarm config table at `0xE83EC`**, 24-byte records (used by `0xAB3F4` SetRelAlarm → `0x8C180(alarm, start, cycle)`
  with `start = u16@rec+0x12`, `cycle = u16@rec+0x14`, id `u16@rec+0x10`; event masks at rec+0/+4/+8):

| Alarm | @ | id | start | cycle (ticks) |
|---|---|---|---|---|
| al0 | `0xE83EC` | 0xFF | 30 | **30** |
| al1 | `0xE8404` | 0 | 5 | **20** |
| al2 | `0xE841C` | 0xFF | 5 | **50** |
| al3 | `0xE8434` | 2 | 5 | **10** |
| al4 | `0xE844C` | 3 | 5 | **10** |
| al5 | `0xE8464` | 0xFF | 5 | **50** |
| al6..al8 | `0xE847C..` | 0xFF | 5/0 | 0 (one-shot/disabled) |

- **Alarm tick `0x8AB94`** walks the 14 countdowns `0x8262CA[i]`; on expiry fires action from `0x8262E6[i]` via
  `0x8C8C0(event, …)` (SetEvent) or `0x8D5A4(task)` (ActivateTask) with event ids 2, 12, 4, 7, 11, 0 observed.
  [VERIFIED]
- Tick rate: the timer tick increments `0x826344`; the HW timer setup is in the `0x51xxx` block writing MMIO
  `0x800110..0x800148` (MFT timer channels [HYPOTHESIS]) and `0x8002xx` control regs. If the tick is 1 ms the
  cyclic periods above are **10/20/30/50 ms** [HYPOTHESIS on tick rate; the table values are VERIFIED].
  Additional alarms may be armed at runtime through `0x8C180` (not traced further).

---

## 4. M32192 on-chip MMIO register map (`0x00800000..0x00803FFF`)

Method: every `ld24/st …, #0x80xxxx` constant in `host.lst` outside the DSP stage-1 blob (`0xEC40C..0xF4E17`
is C64x code byte-swapped — refs from there are spurious), grouped by the code region that uses them.
Peripheral *names* are [HYPOTHESIS] from function context unless marked [VERIFIED].

| Addr(s) | Refs from | Function | Tag |
|---|---|---|---|
| `0x800000` (u16) / `0x800004` (u8) | `0xD24FC` dispatcher, `0x50214`, `0xAA7E0`, `0x38xxx`, … | **ICU**: `0x800000` = vector byte-offset into table at `0x10000`; `0x800004` = IRQ cause/ack byte (written `\|7` at `0x5021C`, restored at `0xD2568`) | [VERIFIED] |
| `0x800001` | `0x38990` | ICU secondary (IRQ enable/pending, bit ops) | [HYPOTHESIS] |
| `0x800056` | `0x50248/0x502B4` | ICU mask (`stb #7` at `0x80056+off`) | [HYPOTHESIS] |
| `0x80006C`, `0x800080..0x8000A2` | `0x4E9BC..0x4F210` (HPI driver next to `0x4F3EC`) | **External-bus/HPI glue control**: `0x800080 = 2`, byte → `0x800081/0x800082`, `0x80006C = 0` during HPI setup | [HYPOTHESIS] |
| `0x800110..0x800148` | `0x50FEC..0x518E8` (9–11 refs on `0x800120/0x800130/0x800140`) | **MFT timer channels** (control/compare/count) | [HYPOTHESIS] |
| `0x800180` | `0x90494` (DSP boot code) | **DSP reset/boot control** (writes 96/80) | [HYPOTHESIS] |
| `0x800200`, `0x800212..0x80021A` (u16), `0x800230` (bit 6 = timer IRQ flag), `0x800238..0x80023F`, `0x800252` | `0xAA1B8`, `0x50968..0x50A84`, `0x51FDC`, `0x8DEE4`, `0xA744C` | **Port/ICU-adjacent control block**: `0x800212..0x80021A` = 16-bit port-mode regs (cleared at init), `0x800238=1, 0x800239=15, 0x80023A=0, 0x80023B=31, 0x80023D=0xFF, 0x80023E=15` init values; `0x800230` bit 6 polled by OS tick | flag bit [VERIFIED], rest [HYPOTHESIS] |
| `0x800300` | `0x?`, `0x8003E0` cluster | part of SIO block | [HYPOTHESIS] |
| **`0x8003E0`** | `0x4DCB4..0x4DF74` (I2C driver `0x4DFB8`, MT9V024 regs `0x98/0x99`), SBL `0x8205D6..` | **SIO/I²C data register** (also read as a free-running counter for delays in SBL) | [VERIFIED usage as data port for the camera I²C] |
| `0x8001E0..0x8001E5` | SBL `0x8205D8..0x820A50` | **SIO status/control** (bit 7 busy, etc.) in SBL | [HYPOTHESIS: same block as `0x8003E0`] |
| `0x800400, 0x800401, 0x800408..0x800416, 0x800460/0x800466, 0x800480/0x800486` | `0x4F6B0..0x4FC80` | **Data-transfer engine control** (status bit 0 at `0x800400` polled; descriptor fetch from `0xDB208`, target `0x809C24`) — DRI/DMA-adjacent | [HYPOTHESIS] |
| `0x800500..0x80050D`, `0x800510` | `0x52404..0x52488` | init sequence loaded from flash table `0xDB310..` — **watchdog/PLL/CAN-init block** | [HYPOTHESIS] |
| `0x80052B` | `0x7DF08` (DRI pipeline) | DRI-adjacent flag | [HYPOTHESIS] |
| `0x800700..0x8007FF` (67 distinct, 268 refs) | `0xAA1B8`, `0x50xxx`, `0x52xxx`, `0x90xxx`, `0x4Dxxx/0x4Exxx`, SBL (`0x80070C` bit 6 = SBL lock pin) | **GPIO port data registers** (`0x800720+idx` per port pin 0..22; `0x8007C0..0x8007E3` = pin group ctrl; `0x80070C` = SBL mutex pin) | [VERIFIED as port data; exact pin map HYPOTHESIS] |
| `0x800A10..0x800A28` | `0x510A0..0x51900` | init from RAM `0x804D8C..` — **UART/SIO channel config** | [HYPOTHESIS] |
| `0x800BAC, 0x800BD0..0x800BDF` | `0x7D0E8..0x7D134` (DRI pipeline `0x7Dxxx`) | **DRI/DMA descriptor registers** (base ptr from `0xE1A7C`, halfwords from `0xE1A78/0xE1A7E`) | [HYPOTHESIS] |
| `0x800BE1/0x800BE2` | `0x50998/0x509D0`, `0xAA428..` | external-interrupt sense/port ctrl (written with `0x8007E1/0x8007E2`) | [HYPOTHESIS] |
| **`0x802000..0x802040`, `0x8020E0`** | `0x7D258..0x7E494`, `0xF1244`, `0x8E4D4` | **DRI (Digital Video Input) registers** — `0x802010/0x802020/0x802028` = DRI control/status/data (21-line ring buffer, stride `0x2E4`) | [VERIFIED per existing docs] |
| `0x8021C0`, `0x803120`, `0x803310`, `0x800C30`, `0x800DA0`, `0x800F60`, `0x801000`, `0x801020`, `0x801C00` | single refs | isolated config writes | [HYPOTHESIS] |
| **`0x00100000..0x0010001C`** | `0x4F3EC/0x4F528/0x90C4C/0x90CA0/0x912FC` | **HPI to DM6437**: HPIA `0x100008`, HPID `0x10000C`, HPID auto-inc `0x10001C`; DSP L2 mailboxes `0x10800000/04/08/0C/10/14/1C` | [VERIFIED] |

Not directly constant-referenced (accessed via RAM-held base pointers): the **CAN controller** — the CAN_HW
driver (`0x38A7C..0x39Cxx`, `CAN_HW_tx_memcpy 0x39BB8`) works on a RAM mailbox mirror `0x808E64..0x808FF4` and
touches only ICU regs `0x800000/0x800001` directly; the CAN register base must be loaded from a config struct
(e.g. COM config `0xD5058` via `[0x807E74]`). [HYPOTHESIS]
Flash/DataFlash controller: the app never touches flash-control MMIO at runtime — programming is delegated to
the SBL (§5). [VERIFIED by absence of flash-controller refs]

---

## 5. Secondary Bootloader `F1FT-14F399-AD` (4,912 B @ `0x820000`, runs from RAM)

Header/manifest [VERIFIED]: `sw_part_type = SBL`, `call = 0x820000`, `file_checksum = 0xB5D7B0CB`,
block `0x820000` len 4912 CRC16 `0xE62D` (58861), sha256 `91bd7aaa…`. BootNfo at image start `0x820000`:
`"BootNfo\0"`, `+0x08 = 0x5C130C`, `+0x0C = 0xAA5AA555`, `"A.D.C._CRCst\0"`, `+0x1C = 0x00820000`,
`+0x20 = 0x0082132F`, `+0x24 = 0x31B60A17` (CRC-32), `"CSF2*\0\0\0"`, `"GENERAL00001"`, then code from `0x820054`.

### 5.1 Calling interface from the primary bootloader [VERIFIED]
- PBL downloads the 4,912 B to RAM `0x820000` and calls `0x820000` (VBF `call`).
- RAM workspace (beyond the image, `0x821330+`): `0x821330` lock flag, `0x821334` = **flash-op callback A**
  (registered by PBL via `0x820264`), `0x821338` = **flash-op callback B**, `0x82133C` = current phase handler,
  `0x821340` = transfer context `{ptr, remaining, buf}`, `0x821344` = status, `0x82125C` = block table
  (20 × `{start,end}` internal-flash ranges, §0). So **internal-flash erase/program primitives live in the
  primary bootloader** and are invoked through callbacks A/B; the SBL orchestrates. [VERIFIED pointers;
  callback semantics HYPOTHESIS]
- Lock: `0x82005C` — if `[0x821330]==0`: clear bit 6 of MMIO `0x80070C`, store 1 to `*r1` (lock acquired);
  `0x82007C` — set bit 6 of `0x80070C`, store 0 (unlock). `0x820578` similar (set bit6, clear bit5).

### 5.2 Command/message layer (`0x8200C8..0x820220`, sbl.asm) [VERIFIED]
- `0x820090(r4,r5)`: if `[0x821334]≠0` → `jl` it (call callback A). `0x8200AC`: same for `0x821338` (callback B).
- Message builders send small stack structs via callback A with type in r4:
  - `0x8200C8`: lock; A(r4=1, r5=`0x821258`); unlock.
  - `0x8200DC`: lock; A(1, `0x821259`); B(1, &ret); unlock; returns ret — **request/response**.
  - `0x820102(r4)`: msg `{1, r4}` type 2 → A(2, msg).
  - `0x820130(r4,r5,r6)`: msg `{3, +0x10, +8, r4}` type 4 → A(4, msg), then B(r5, r6) — **write+verify**.
  - `0x820180(r4,r5,r6)`: msg `{2, …}` type 4 → A(4, msg), A(r5, r6) — **write**.
  - `0x8201D0(r4)`: msg `{0xD8(-40), …}` type 4 — **reset/jump command**.
  - `0x82020C` / `0x820220`: A(1, `0x82125A` / `0x82125B`).
- `0x820234`: returns 1 iff callbacks A and B registered and phase handler unset (ready check).
- `0x820264(r4,r5)`: register callbacks `[0x821334]=r4, [0x821338]=r5`. `0x82055C`: `jl [0x82133C]` (run phase).

### 5.3 Flash programming state machine [VERIFIED from sbl.asm]
- **Data phase** `0x820330`: chunk = `min(0x100 - (addr & 0xFF), remaining)` (256-B page alignment), calls
  `0x8200C8` then `0x820180(addr, len, buf)` (write page), advances `{ptr, remaining, buf}` in `0x821340`,
  stores remaining to `0x820394`; on completion registers next phase `0x820394` at `[0x82133C]`.
- **Write loop** `0x820284`: chunks ≤ 256 B via `0x820130`; when done calls error sink `0x8211BC(14, 5, 0)`.
- **Erase phase** `0x82041C`: `0x8200C8`, then `0x8201D0(addr)`, `addr += 0x10000` (**64 KB sectors**),
  `remaining -= 0x10000`, register `0x820498` (verify/next) at `[0x82133C]`.
- **Address router** `0x8204D4(r4=addr, r5=len)`: normalises to 64 KB-aligned `{addr,len}` in `0x821340`;
  if `addr == 0 && len == 0x200000` → handler **`0x82041C`** (SPI-flash/DSP erase path), else **`0x82045C`**
  (internal-flash path). So the **DSP container at logical `0x200000` is erased in 64 KB sectors via the
  SIO bit-banged SPI flash**, while internal flash goes through the PBL callbacks. [VERIFIED]
- `0x820394` / `0x820498`: call `0x8200DC` (request/verify); if `[0x821344]==0` → error `0x8211BC(14, 6, …)`
  else register next phase.
- **Block lookup** `0x820588(r4=addr)`: scans table `0x82125C` (20 × `{start,end}`) for the range containing
  `addr`; returns pointer or 20. `0x82060C(idx)`: descriptor from `0x82125C[idx*8]`, writes `0x2020` to `[start]`,
  `0xD0D0` patterns — block header init. `0x8205C8`: writes `0x5050` to `[0x82125C]`.
- **Error sink** `0x8211BC(r4=14, r5=code, r6=sub)`: called with `(14,5,0)`, `(14,6,0/1)`, `(14,7,1)`, `(14,2,18)` —
  code 14 = programming error class, r5 = sub-code (5 = write, 6 = verify, 7 = erase, 2 = init). [VERIFIED calls]

### 5.4 Low-level SPI-flash (SIO) routines `0x820640..0x821330` [structure VERIFIED via constant scan + partial decode; fine detail HYPOTHESIS]
- Bit-bangs the external SPI flash (M25P-family, per WS2 §2.4) through **SIO**: data register **`0x8003E0`**,
  control/status **`0x8001E0..0x8001E5`** (bit 7 = busy at `0x8001E5`, polled at `0x8001E0/0x8001E1`).
- Delay/timeout helper `0x8205D6`: set bit 7 of `0x8001E5`, poll `0x8003E0` until the value changes by > 100,
  clear bit 7, poll `0x8001E0` bit r3. Return codes seen: 1 (ok), 16, 19, 21 (timeouts/errors).
- Writes command patterns `0xD0D0`, `0x5050`, `0x2020` to the block table / SIO. Range constants used:
  `0x10000` (sector), `0x20000`, `0x3FFFF`, `0xFFFFF`, `0x100000`, `0x200000` (DSP block boundary).
- `0x8211BC` (error/log) and further helpers occupy the tail up to `0x82132F`.

---

## 6. Embedded DSP Stage-1 loader (`0xEC40C..0xF4E17` inside `F1FT-14F397-AG`)

### 6.1 Container in the AG image [VERIFIED]
- Blob at flash **`0xEC40C..0xF4E17`**, stored as big-endian words that are byte-swapped C64x (DM6437) code.
- Length words in the tail: `[0xF4E18] = 0x8A0C` bytes; `[0xF4E1C] = 0x2283` words (`0x2283*4 = 0x8A0C`).
- Because it is inside the AG payload, it is covered by the AG CRC-32C tail (`0xF4E30`) and BootNfo CRC
  (`0x10224`). [VERIFIED by range]
- Parsed TI `hex6x` boot table (per WS2 §2.1 [VERIFIED there]): entry `0x81000000`; sections
  `0x81000000` (0x40 stub), `0x10800000` (0x1C L2 header: `01010101 10000000 0 0 0 FFFFFFFF 0`),
  `0x81C08AE8` (0x9C init records), `0x81C02DE0` (0x5C60 code), `0x81C08A40` (0xA4 switch tables),
  `0x81E00000` (0x2BD6 const, contains zlib 1.2.3 strings). The loader inflates the DM6437 application from
  the external SPI flash (container magic `0xADC0C119`, limits `comp_len+0x20 ≤ 0x200000`,
  `uncomp_len ≤ 0x600000`, zlib wbits ≤ 11, `crc_comp`/`crc_uncomp` = zlib crc32) into DDR2 `0x81400000/0x81600000`,
  walks the boot table, copies sections, computes the code-segment CRC-32 reference into `0x10800018`, and
  jumps to the app entry. [VERIFIED per WS2 §2.2]

### 6.2 M32R side: HPI transfer [VERIFIED]
- **DSP boot task** = task 8 (`0xA88DC`, §3.3): WaitEvent(6) → runnable 2 → **`0x90F44(r4=0x100000, r5=0x02020202, r6)`**.
- `0x90F44`: `r9 = [0xF4E1C]<<2 = 0x8A0C`; `r8 = 0xEC40C`; `r9 = 0xF4E18` (blob end); HPI init via `0x9039C`/`0x903C8`;
  DSP reset control via `0x90444`/`0x90464` (MMIO `0x800180`); on failures reports host events **`0x2E01`,
  `0x2E00`, `0x2E05`, `0x2E06`** via `0x2CD04`. If `r6 == 2`:
  - **`0x90C4C(r4=0x100000, r5=0xEC40C)`** — write entry point: reads entry word at blob start, requires
    `(entry & 0x3FF)==0`, sets HPIA (`[0x100008]`) = `0x1C40008` (`0x388001<<3`), writes entry to HPID
    (`[0x10000C]`), reads back via `[0x10001C]` and verifies (`& 0xFC00` compare) → **DSP `0x01C40008`**
    receives the stage-1 entry.
  - **`0x90CA0(r4=0x100000, r5=0xEC40C, r6=0xF4E18)`** — walk the boot table: `size = [r5]`; if `(size<<22)==0`
    → done; else `addr = [r5+4]`, data at `r5+8`, `r5 += 8 + ((size+3)&~3)`, `bl.l 0x4F528(r4=0x100000, r5=addr,
    r6=data, r7=size)` = **HPI block write** (HPIA=addr at `[0x100008]`, then HPID auto-increment `[0x10001C]`),
    loop until the zero terminator at the blob end; final check `r5 - r9 ≤ 1`. [VERIFIED]
- Poll `0x90E24` [VERIFIED per WS2 §3.2]: waits until DSP L2 `0x10800008` (error) ≠ 0 or `0x10800004`
  (progress) == `0x12345670`, else 4000 polls → event `0x2E01`.

### 6.3 DSP L2 mailbox / error-code table [VERIFIED]
DSP L2 header at `0x10800000` (written by M32R through HPI): `0x10800000` mode (`0x02020202`), `0x10800004`
progress, **`0x10800008` error code**, `0x1080000C/0x10800010` ring-buffer pointers, `0x10800014` host option,
`0x1080001C` crash text; `0x10800018` code-seg CRC reference (DSP-side only).

| `0x10800008` value | Meaning | Tag |
|---|---|---|
| `4` | Stage-1 loader check failed (container magic/size/CRC/inflate/boot-table) — written by loader top `0x81C0654C` on any failed check; app entry not taken | [VERIFIED per WS2 §2.3] |
| `0` + progress `0x12345670` | Boot OK (progress written by DSP main app) | [VERIFIED per WS2 §3.2] |

Progress codes recognised by the M32R as "still booting" (`0x912FC` [VERIFIED]): `0x12000000, 0x10000000,
0x12300000, 0x12340000, 0x12345000, 0x12345600` (loader stages: container fetch, header checks, CRC comp,
inflate, CRC uncomp, section copy, done). Host-side outcome mapping: boot state machine `0xA88DC..0xA8978`
stores the error code in `0x805A8C` and reports host events **`0x2E00..0x2E06`** via `0x2CD04(id,status)`; a
restart counter at `0x805A98` raises `0x2E04` when it reaches 5. [VERIFIED code path; DTC mapping not traced]

---

## 7. Open items / hypotheses to verify next
- Exact ICU source → vector-offset mapping (which of events 79..94 is CAN RX/TX, MFT, I²C, DRI, HPI HINT, WDT).
- OS tick rate (1 ms vs 10 ms) → converts alarm table ticks to ms; locate MFT channel config for the tick.
- CAN controller register base (RAM-held pointer) and mailbox flush path.
- `0x800500..0x800510` init block identity (WDT vs CAN vs PLL).
- SBL tail `0x820640..0x821330` fine-grained decode (SPI command sequences, `0x8211BC` error encoding).
- PBL (`0x0..0xFFFF`) content — not in any VBF; needed for the exact handoff contract (callbacks A/B at
  `0x821334/0x821338`, UDS download routing into the SBL).
