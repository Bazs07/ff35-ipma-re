# DM6437 DSP Video Capture / ROI / EDMA3 Pipeline, Front-End Vision Math (`LDPreprocess`, Canny, Extract, Group), `TSK_ACTL_main` / `TSK_MON` / `TSK_ERR` and the L2 CPU Self-Test

- **Target:** Ford Focus Mk3.5 IPMA (Continental `CSF2F0`, TI TMS320DM6437Q C64x+ Vision DSP), application image `F1FT-14F397-BE`
- **Workstream:** `W1-DSP-VIDEO-EDMA`
- **Primary evidence:** [`tools/dsp/dsp_full.dis`](../../tools/dsp/dsp_full.dis) (full 604k-line disassembly, `dis6x`), [`tools/dsp/refs.tsv`](../../tools/dsp/refs.tsv), [`tools/dsp/strings.tsv`](../../tools/dsp/strings.tsv), [`firmware/stock/extracted/F1FT-14F397-BE.dsp_inflated.bin`](../../firmware/stock/extracted/F1FT-14F397-BE.dsp_inflated.bin)
- **Builds upon (does not repeat):** [`dsp_dm6437_architecture.md`](../architecture/dsp_dm6437_architecture.md), [`WS1_bios_memmap.md`](../dsp/WS1_bios_memmap.md), [`WS3_video_diag.md`](../dsp/WS3_video_diag.md), [`WS3_ENC.md`](../dsp/WS3_ENC.md), [`WS5_m32r_consumers_canny.md`](../dsp/WS5_m32r_consumers_canny.md), [`WS7_DEEP_PIPELINE_AND_HPI_MAP.md`](../dsp/WS7_DEEP_PIPELINE_AND_HPI_MAP.md), and the symbol map [`dsp_symbols.tsv`](dsp_symbols.tsv) / [`dsp_callgraph_summary.md`](dsp_callgraph_summary.md)
- **Conventions:** `[VERIFIED]` = directly proven from `dsp_full.dis`/`refs.tsv`/image data in this workstream or quoted WS reports; `[HYPOTHESIS]` = inferred. `DP[n]` denotes the data-page-relative word at `B14 + 4n` with `DP = B14 = 0x80A569C0`. All addresses are DSP virtual (VA) addresses.

---


## 0. Shared DSP/BIOS helper identities used throughout (cross-verified)

| Address | Identity | Evidence |
|---|---|---|
| `0x8121dec0` | `SEM_pend(sem, timeout)` | WS1/WS3; timeout `-1` = `SYS_FOREVER` |
| `0x8121cd80`, `0x8121dda0`, `0x8121e228` | `SEM_post` variants | WS3_MEAS §, call patterns here |
| `0x8121ddcc`, `0x8121dc80` | `SEM`-object pend/new helpers | WS3_MEAS "Thunks" note |
| `0x8121d0c0` | `MSGQ_alloc(poolId, size)` | dispatcher calls `A4=pool, A6=size` |
| `0x8121d2e0` | `MSGQ_put(queue, msg)` | CCDC/ROI/ACTX call sites |
| `0x8121d240` | `MSGQ_get(queue, &out, timeout)` | worker loops `A4=queue, B4=&out, A6=timeout` |
| `0x8121e1c0` | `MSGQ_free(msg)` | TSK_ERR / worker loops |
| `0x8121e3c0` | `LOG_printf` | WS2 §; LOG obj `0x10807CC4` |
| `0x8121ba10` / `0x8121ba34` | `BCACHE_wbInv` / `BCACHE_inv` | EDMA3_CopyRoiJob |
| `0x811ed580` | TSCL/TSCH timestamp read (→ `0x811FD220`) | WS3_MEAS §"Pump" |
| `0x811ff2c0` | `memset` | buffer fill loops |
| `0x8120048c` | fatal/`LOG_error` helper (string + 2 args) | CCDC assert strings |
| `0x811efd00` / `0x811eff30` | DSP error-report functions (id, severity [, extra2]) | §4.5 below |

---

## 1. VPFE/CCDC capture and the 7-buffer frame ring

The register-level CCDC configuration (MMR values written by `0x811D19C0`, `SYN_MODE` DATSIZ=6 → 10-bit sensor input, `HSIZE_OFF=1504`, active 752×480) is fully covered in [`WS3_video_diag.md`](../dsp/WS3_video_diag.md) §1 and is not repeated. This section documents what WS3 did **not**: the complete run-time state machine of `TSK_ccdc` itself — the buffer/descriptor lifecycle, tear-free hand-off, frame timestamping, the diagnostic strip, the drop watchdog, and the exact synchronization points toward `TSK_ACTL_main` and the ROI workers.

### 1.1 Buffer-pool initialization — `CCDC_InitFrameBufferPool` (`0x811C99F0`) [VERIFIED]

Called as the first action of `TSK_ccdc` (`811c9f12 CALLP.S2 0x811c99f0`). Disassembly:

- 7 frame-packet descriptors are built at `0x80000C08..0x80000DC8`, stride `0x40` (`811c9a12 MVK 64,A4`; `ADDAD` steps of 8 doublewords = 64 B) — pixel buffer pointer stored at **descriptor+0x08** (`811c9a60/62/78/7a/80 STW *desc[2]`).
- The 7 DDR2 pixel buffers `0x80000E00, 0x800B1200, 0x80161600, 0x80211A00, 0x802C1E00, 0x80372200, 0x80422600` are materialized with `MVK/MVKH` pairs (`811c9a00-0x811c9a78`).
- Each buffer is cleared with `0x80` fill (`811c9a94 MVK.S2 0x0080,B12`) and flushed with `BCACHE_wbInv` (`811c9ad4 CALLP 0x8121ba10`).
- Frame size is computed at runtime, not a constant: `811c9aa4 MPY32.M2X B0,A0,B0; 811c9aaa ADD B0,B0,B0` with `A0 = *(0x80000BE0)` (752) and `B0 = *(0x80000BE8)` (480) → **`752 × 480 × 2 = 0xB0400`** [VERIFIED].
- The per-descriptor status fields are then initialized in `TSK_ccdc` (`811c9fc4..811ca020` loop over 7 entries): `+0x2C ← 0` (refcount), `+0x30 ← 1`, `+0x34 ← 0`, `+0x3C ← 0` (pinned flag) [VERIFIED].

Frame-packet descriptor (64 B per slot, 7 slots at `0x80000C08`), consolidated field map [VERIFIED where marked]:

| Offset | Meaning | Evidence |
|---|---|---|
| `+0x04` | next-packet chain | `811ca804 LDW *+A10[1]` after free |
| `+0x08` | raw pixel buffer (one of the 7 ring slots) | pool init `STW *desc[2]` |
| `+0x14` | per-frame ROI job source block (see §2.4) | `811d5580 LDW.D1T1 *+A10[5],A0` in the dispatch `0x811D5538` (A10 = pkt) |
| `+0x18` | frame counter / timestamp (tick) | `811ca5d8 LDW *+A10[6]` |
| `+0x1C` | hword frame id | `811ca6d8 LDHU *+A10[14]` |
| `+0x20` | `FrameCnt` | `811ca7cc LDW *+B10[8]` |
| `+0x38` | ROI state-block pointer for this frame | `811ca7d0 LDW *+B10[14]` |
| `+0x2C`/`+0x30`/`+0x3C` | refcount / dma-owned / pinned | init loop + WS7 §2.1 |

### 1.2 GIO channel, custom submit command, and the message pump [VERIFIED]

- `GIO_create("/CCDC")` (name string `0x81109F91`, create-params `{chanp 0x80000B64, params 0x80000BAC}` at `0x80000BF0`) — WS3 §1.1 [VERIFIED].
- `TSK_ccdc` issues an **IOM custom command `0x320086`** to the channel — built at `811ca196-0x811ca1a6` as `A0 = (50 << 16) | 134` (`MVK.S1 50 → A15; SHL A15,0x10 → A1; MVK.S1 134,A0; OR` → **`0x00320086`**), passed with `B4 = A0` to `0x8121b360` (`811ca1b4`, `A4 = *(DP[851])`, `A6/B6` = stack out-buffers, `A8 = 0`) [VERIFIED value]. The same helper is called in the descriptor-init loop with `B4 = 1` (`811c9fc4`); its identity as `GIO_submit`/`SIO_submit` with a custom CCDC command (0x86 with sub-parameter 50) is `[HYPOTHESIS]`; `IOM_EBADMODE`-style results 2/3 are checked at `811ca03a`/`811ca1c0`.
- A queue-consistency barrier before consuming completed frames: `811ca580..811ca5b2` — `CALLP 0x8121e200; LDW DP[850]; LDW DP[850]` compared twice until stable (`CMPEQ A4,B0`), i.e. wait until the CCDC driver's FIFO is quiescent [VERIFIED pattern, helper identity `[HYPOTHESIS]`].

### 1.3 Completed-frame path — tear-free FIFO, staleness classes, ROI dispatch, VSYNC message [VERIFIED]

Per completed frame, `TSK_ccdc` executes (addresses in `0x811CA5B2..0x811CAD8C`):

1. **Tear check** (`811ca5c4-0x811ca5d0`): reads the pinned completed-frame FIFO at `0x80000100` (`4 × 12 B` slots, index `DP[848] = 0x80A57700`): `A10 = *(fifo)`, `A0 = *(B15[26])`, `CMPEQ A10,A0` — if the head entry changed during the read, retry.
2. **Timestamp/staleness validation** (`811ca608..0x811ca678`): compares the packet tick `*(pkt+0x18)` against the global tick word **`0x80000138`** (`LDW *B4[0]`, `B4 = 0x80000138`); deltas are classified against thresholds `0x0A` (10) and `0x15` (21) — a frame older than 21 ticks is treated as stale and takes the drop path; a signature check (`XOR/CMPGTU` chain `811ca6e4-811ca718` on packet counter, tick and `hword pkt+0x1C`) validates counter continuity.
3. **Latency accounting**: `811ca7c4 CALLP 0x811d54c0(pkt, delta)` with 16-bit signed wrap handling (`NEG` at `811ca7b8`).
4. **ROI dispatch**: `811ca7e0 CALLP 0x811d5538(A4=pkt, B4=*(pkt+0x38), A6=FrameCnt, B6=timestamp16, A8=pixelbuf, B8=…)` — hands the raw frame to the ROI/EDMA3 subsystem (§2).
5. **VSYNC message to ACTL**: `811ca7f0 CALLP 0x811c9c2c` → `0x811C9B14`:
   - `CALLP 0x811e080c` — publishes the frame counter to `DP[925] = 0x80A572A4` and runs the MEAS-freeze state machine (`DP[921]`==2 gate → `SEM_post` + `0x811F7F80` MEASFreezeData pump, `811e86c-811e88c`) [VERIFIED].
   - `MSGQ_alloc(pool 7, 36 B)` (`811c9b34`); on failure logs `"Failed to send the VSYNC message to the ACTL han"` (`0x81109F57`) via `0x8120048c`.
   - Message content [VERIFIED]: `hword msg+0x12 = 4` (**VSYNC message id 4**, `811c9b74 STH B0(4),*B4[9]`), `msg+0x14 = A10` (frame kind/id arg), `msg+0x1C = B10` (frame arg), `msg+0x18 = msg+0x20 = 0` (`MVK.S2 0,B3` at `811c9b40`, stored at `+B5[6]/+B6[8]`), then `MSGQ_put` to **`DP[859] = 0x80A5772C`** — the queue `ACTL_MainMsgLoop` reads (§4.2) [VERIFIED].
   - A frame descriptor triple `{A10, B10, A11}` is written at `0x804D2A00` (kind==1) or `0x804D2A0C` (`811c9bf0-811c9c0c`), followed by `CALLP 0x811f0c74` with destination **`0x801B1000` / `0x801B1080`** — the strip diagnostic ping-pong pair (§1.4).
   - Per-VSYNC counter byte at **`0x80A57710`** incremented (`811c9c14`) [VERIFIED].
6. **Diagnostic flag word `0x8000014C`** — the per-frame heartbeat: bits are set/cleared throughout the loop — `bit0 OR 1` (`811ca204`), `bit1` (`811ca240`), `bit2` (`811ca7a0`), `bit3` (`811ca516`), `bit4` (`811ca918`), `bit5 |= 0x20` (`811ca9b0`), and `bit31`/`bit27` masks (`0x80000001`, `0x08000000`) are kept in locals `B15[18]/B15[20]`. When bit31 is set, `0x01C60704` (I²C0/peripheral register) is toggled/written (`811ca9c8-0x811caad4`, with an `0x316` command comparison) — consistent with a sensor-side per-frame control write [VERIFIED bit operations; exact peripheral meaning `[HYPOTHESIS]`].
7. **Pinned-FIFO append** (`811cab18..811cab74`): `idx = DP[848]` (`0x80A57700`), `slot = 0x80000100 + idx*12`; entry `{pkt_ptr, frameCnt−1, raw_ptr}`; `idx = (idx+1) & 3` written back; then `SEM_post` — this is the "tore-free latest completed frame" pointer published for the frame grabber (WS7 §2.1 golden finding) [VERIFIED].
8. **Queue drain** (`811cabf0..811cad44`): iterates the FIFO slots (`A12` counter), tests each packet's `+0x2C/+0x30/+0x3C` (refcount/dma-owned/pinned) — frees fully-released packets and re-arms via `GIO_submit`-style `STW *(0x80000148) = pkt; *(0x8000014C) |= 1` (bit0 = re-arm) plus `SEM` ping (`811cad48/811cad70`).

### 1.4 `CCDC_CalcStripBrightness` (`0x811C9C48`) — diagnostic strip averaging [VERIFIED]

- Reads width `752` from the params struct (`LDHU *+B4[0]`, `B4 = 0x80000BE0`), computes a row byte offset `(y × pitch) << 1` aligned to 8 bytes (`AND -8`, `SHR 1`), validates the strip line index against constants `310`/`308` (`54|0x100`, `44|0x100`, `811c9c56-811c9c6a`).
- Software-pipelined (`SPLOOPD 10`) accumulation over the strip: 4×`LDDW` per iteration (= 16 pixels), lanes summed separately with `ADD2` and split via `EXTU/SHRU`, final horizontal reduction `811c9de0-811c9e00`.
- Result: average strip brightness into `0x80000178` (symbol-map note) — this feeds the SigMon exposure/brightness plausibility descriptors (§4.4). The strip pixels are fetched by the ROI job dispatched from the VSYNC path into the `0x801B1000/0x801B1080` ping-pong scratch (§1.3 step 5, §2.4) [VERIFIED dataflow, dst-address field-level `[HYPOTHESIS]`].

### 1.5 `ccdc_task_sub_811C9778` — coefficient-driven 3-tap filter [VERIFIED instructions, HYPOTHESIS purpose]

An `SPLOOPD 3` loop applying `y = c0·x[n] + c1·x[n+1] + c2·x[n+2]` over halfwords (`MPY.M1/MPY.M2` with coefficients read from two interleaved banks at `0x80A0F768+0x44`/`+0x88`, stride 2, table `0x80A0F768..0x80A0F838`), 289 outer × 32 inner iterations, plus an index transform `(i·17)>>4` (`811c97a8-811c97cc`). Given the coefficient table in `.far`, this is a sensor-specific FIR (lens-shading or AEC-preprocessing) applied outside the per-frame fast path [HYPOTHESIS].

### 1.6 Frame-drop watchdog (error `0x80E`) [VERIFIED]

`811ca94c..811ca974`: a counter at `0x80A42160+8/12` (`*(0x80A42168)`) is compared against `2000` (`125<<4`, `811ca958`) and a second threshold `0x998` (2456, `811ca424`); on breach, error id **`0x80E`** is built (`MVK.S2 14,B0; SET.S2 B0,11,11` → `14|0x800 = 0x80E`) and reported via `0x811efd00`/`0x811eff30` (`811ca974`, `811ca994`, `811caa84`). See §4.5 catalog.

### 1.7 Synchronization summary (CCDC ↔ ACTL ↔ ROI workers) [VERIFIED]

```
/CCDC VD0/VD1 ISRs (ops[6]=0x811D2354, ops[7]=0x811D2488; per-frame SDR_ADDR @0x01C7042C, frame counter @0x80000B78)
   → GIO submit completion → TSK_ccdc (prio 10)
        ├─ SEM-post completion of FIFO fill (pinned FIFO 0x80000100, idx DP[848])
        ├─ 0x811D5538 → MSGQ 0x80A57748 (MQA_ROI_DMA_JOBS) → TSK_ROI_DMAJobHandler (prio 11)
        ├─ 0x811C9B14 → MSGQ 0x80A5772C (VSYNC id 4) → TSK_ACTL_main / ACTL_MainMsgLoop (prio 8)
        └─ 0x811f0c74  → strip ROI DMA job → 0x801B1000/0x801B1080 ping-pong
```

---

## 2. EDMA3 and the ROI scheduler

### 2.1 Subsystem bring-up (from `TSK_ACTL_main`) [VERIFIED]

`TSK_ACTL_main` (`0x811FA628`, §4.1) performs, in order:

1. `CALLP 0x81200C80` (`ACTL_StartupInit1`), `CALLP 0x811EFFD8`.
2. Branch-subroutine to **`0x811F8FA0` (`EDMA3_SubsystemBringup`)** → `0x811F9024` (`EDMA3_CreateAndOpen`):
   - `EDMA3_DRV_create` (`0x81192588`) from the controller-0 GMCFG block at **`0x80A52098`** (stride `0x2D4`; only reference `0x8119264C` [VERIFIED]) — this is the EDMA3 driver configuration table (the "PaRAM/config" block of the mission brief; per-channel PaRAM entries are programmed by the LLD, below).
   - `EDMA3_DRV_open` (`0x811915E0`); handle stored at **`DP[1082] = 0x80A57AA8`** (`811f90a8 STW A4,*+B14[1082]`) — matches `EDMA3_GetDriverHandle` (`0x811F9010`).
   - `EDMA3_HookInterrupts` (`0x811F90C8`): plugs EDMA3 ISRs `0x811A43E4 / 0x811A48D0 / 0x811A41B0` on combined events 36/37/38+ (symbol map).
3. `CALLP 0x811D5658` (ROI subsystem init) with **A4 = 752 (`0x2F0`), B4 = 480 (`0x1E0`)** — both synthesized from nibbles (`SET.S2 B4,8,8` on `0xE0`, `SET.S1 A4,9,9` on `0xF0` at `811fa648-811fa658`) [VERIFIED]:
   - circular-list anchors `{0x809F0128, 0x809F012C}` and `{0x809F0130, 0x809F0134}` initialized to self-pointers (`811d5670-811d5690`),
   - `memset` over the ROI worker-request table at `0x809E42C8` (`811d5694`),
   - **`hword[0x809F010C] = 752`** (the frame pitch in halfwords — the same word `EDMA3_CopyRoiJob` later uses as source stride) (`811d56a8-811d56b6`),
   - `CALLP 0x811F8D4C` (`EDMA3_AllocRoiChannels`).

### 2.2 EDMA3 channel allocation [VERIFIED]

`EDMA3_AllocRoiChannels` (`0x811F8D4C`):

```
[0x809E0114] = handle      [0x809E0118] = 1002 (0x3EA)      [0x809E011C] = 1004 (0x3EC)
requestChannel(handle=*(0x809F0114), &0x809F011C, cb=0x811F8D20, arg 1)  → 1002→[0x809F0120], 1004→[0x809F0124]
requestChannel(handle,          &0x809E0120, cb=0x811F8D02, arg 1)
```

Two DMA channel numbers (`1002`, `1004` — LLD "any free channel" ids) with two completion callbacks:

- **`0x811F8D20` `EDMA3_Callback_RoiDone`**: `if (tcc==1) SEM_post(0x80F2B344)` (`0x8121cd80`) — the ROI-copy completion semaphore.
- **`0x811F8D02` `EDMA3_Callback_Chan2`**: `SEM_post(0x80F2B370)` [VERIFIED].

### 2.3 `EDMA3_CopyRoiJob` (`0x811F8E10`) — the 2-D ROI copy [VERIFIED with one arg-level HYPOTHESIS]

Call: `CopyRoiJob(job A4, src arg B4)`. Fields (job block `B12`):

| job field | meaning |
|---|---|
| `+0x14` | pointer `P` to the per-ROI parameter block (inside the CCDC frame packet) |
| `+0x18` | result word (written at exit, `811f8f88 STW B0,*+B12[6]`) |
| `+0x1C` | source frame base |

Geometry read from `P`: `hword[P+0x102]` (`B1`), `hword[P+0x108]` (`B11`), `hword[P+0xFC]` (`A12`), `hword[P+0x102+…]` (`B13`); pitch = `hword[0x809F010C]` = 752 (`A14`, `811f8e40 LDHU *+A4[0]` with `A4=0x809F010C`); channels `A13 = *(0x809F0114)`, `B10 = *(0x809F0118)` (`811f8e54/60`).

Source address = `frame_base + (x + y·pitch)` computed in **halfword units** (`MPYU.M1 A14,B1,A15` then `ADDAH.D1 A10,A0,A4` — ADDAH scales the halfword offset to bytes) [VERIFIED].

Sequence of LLD calls (`EDMA3_DRV_*` names from the symbol map [VERIFIED]):
`setSrcParams(0x8118f580)` → `setDestParams(0x8118ffc0)` → `setSrcIndex(0x8118f740)` → `setDestIndex(0x81190188)` → `setTransferParams(0x8118f460)` → `setOptField(0x8118fc4c)` ×4 (field args 7, 7, 3, 2 — OPT bitfields: static/TCC/interrupt config `[HYPOTHESIS]`) → `enableTransfer(0x811922a0)`.

Cache coherency [VERIFIED]: `BCACHE_wbInv(src region)` (`0x8121ba10`) before, `BCACHE_inv(dst, w×h bytes)` (`0x8121ba34`, size `MPY32 B13,B11`) after. Completion is **blocking**: `SEM_pend(0x80F2B344, timeout)` (`811f8f78`) — posted by the ROI-done callback; then the job result is stored and the function returns success flag.

### 2.4 The ROI descriptor list and the frame packet layout [VERIFIED]

Each CCDC frame packet carries a per-frame ROI state area (pointer at `pkt+0x38`). The structures involved, reconstructed from `roi_manager_sub_811D52AC` (`0x811D52AC`) and the DMA job handler (`0x811D5AD0`):

**ROI descriptor — 164 B (`0xA4`) per slot** (`MVK.S1 164` at `811d52d0`, `ADD.L1X A10,B0(164),A10` advance at `811d5458`):

| Offset | Meaning | Evidence |
|---|---|---|
| `+0x00/+0x02` | `x0`,`y0` (hwords) | `LDHU *+A10[0..3]` `811d5330-40` |
| `+0x04` | width (clamped) | `STH *+A10[2]` `811d53c8` |
| `+0x06` | top `y0'` | `STH` pair |
| `+0x08/+0x0A` | `y1` / height = `y1−y0+1` | `811d5348-811d5350` |
| `+0x60` | state word (`|= 3` when activated) | `811d53e8` |
| `+0x74` | status/version (equal-check in ROIChangeStatus) | `811d618c` |
| `+0xB0` | `y1` (copied into worker message `+0x1C`) | `811d6234-42` |
| `+0xB8/+0xB9` | status bytes (processing bits 0-1 / bit 2, hword bits 2..9) | `811d6310-38` |
| `+0x16C/+0x16E` | max width/height bounds (hwords) | `811d5340-44` |
| `+0x172` | ROI index byte | `811d5b54` |
| `+0x17C` | worker parameter word | `811d6244` |

**Per-ROI EDMA parameter blocks inside the frame packet**: the DMA job handler (`0x811D5AD0`) computes `job = srcblock + ((idx<<2)^4) + 0x154` from the index byte at `srcblock+0x172` (`811d5b54-811d5b68`) — i.e. **two interleaved 8-byte-strided banks** (`odd idx → +0x154+8k`, `even idx → +0x158+8k`): the ping-pong param pairs for the EDMA3 copy. `*(srcblock+0x124)` ∈ {1,2} selects a "no-DMA, post-done directly" path (frame already passed on) [VERIFIED arithmetic].

**Validation & alignment** (`roi_manager_sub_811D52AC`): bounds against image (`0x809F010A/0x809F010C`) and the ROI max fields; `x0` is aligned **down to a 4-pixel boundary**, width to multiples of 4/8 (`AND 3` / `AND 7` masks, `SET.S2 2,15` → `0xFFFC`, `811d53ec-811d5400`) — 16-byte-aligned bursts for the EDMA/L1D line [VERIFIED]. Then the ROI is queued: `CALLP 0x81200ac0` (register into the 84-B-slot list at `ROI+0x54`), `SEM_post(0x80F2B268)` (ROI-list-ready), slot advance `+= 164`.

### 2.5 ROI queue/semaphore map (all [VERIFIED])

| Object | Address (DP index) | Role |
|---|---|---|
| SEM | `0x80F2B268` | ROI list ready (posted by builder, pended by list builder/`ROIChangeStatus`) |
| SEM | `0x80F2B318` | ROI pipeline start/gate (posted **6×** by `TSK_ACTL_main` at `811fa680-90`; pended by DMAJobHandler, BuildRoiList, HIGH/MID/LOW) |
| SEM | `0x80F2B344` | EDMA3 ROI copy completion (callback `0x811F8D20`) |
| SEM | `0x80F2B370` | EDMA3 channel-2 completion (callback `0x811F8D02`) |
| MSGQ | `0x80A57748` (`DP[866]`) | `MQA_ROI_DMA_JOBS` — 56-B DMA job messages (pool 2) |
| MSGQ | `0x80A57744` (`DP[865]`) | ROI HIGH worker queue |
| MSGQ | `0x80A57740` (`DP[864]`) | ROI MID worker queue |
| MSGQ | `0x80A5773C` (`DP[863]`) | ROI LOW worker queue |
| MSGQ | `0x80A57738` (`DP[862]`) | worker reply/completion queue (consumed by `TSK_ROI_BuildRoiList`) |
| Global | `0x809F0110` | ROI scratch destination base — set to **`0x801C0000`** by `ROI_WorkerCommonLoop` (`811ecb30 STW.D1T1 A1,*A4[0]`) |
| Global | `0x809E42C8` | 64-entry × 40-B worker-request table (`0x1D8` offset walk, `811d55e8-811d562c`) |
| Global | `0x80A56888/8C/90/94` | per-worker statistics words (set in `ROI_WorkerCommonLoop`: `149`, `0x95<<6 = 6080`, …) |

### 2.6 The five-task pipeline [VERIFIED]

1. **`TSK_ROI_DMAJobHandler` (`0x811D5AD0`, prio 11)**: `SEM_pend(0x80F2B318, forever)` → `MSGQ_get(0x80A57748)`; validates job fields `+0x14/+0x1C/+0x24`; either posts done directly (`*(src+0x124)` ∈ {1,2}) or calls `EDMA3_CopyRoiJob` (§2.3) and then `ROI_PostDmaDone(0x811EC820)`.
2. **`ROI_PostDmaDone` (`0x811EC820`)**: builds the worker message (copies the ROI result sub-struct via `LDNDW/STNDW`, `811eca18-36`), `MSGQ_put(0x80A57744)` (HIGH) and clears the "DMA pending" bit (bit 3 of the ROI byte at `ROI+0x14+0x174`, `811ecd8-da`).
3. **`TSK_ROI_HIGH/MID/LOW` (`0x811ECE64/0x811ECD08/0x811ECDE8`, prio 4/5/2)**: startup `SEM_pend(0x80F2B318)` + a **1000-iteration init loop** (`MVK.S2 125,B0; SHL 3 → 1000`, `0x8121c980` per iteration, `811ecd44-70`, completion verified `CMPEQ 1000` else LOG `0x8110A6FB`); then loop `MSGQ_get(queue) → ROI_WorkerCommonLoop(0x811ECAAC) → MSGQ_free`.
4. **`ROI_WorkerCommonLoop` (`0x811ECAAC`)**: gates on message flags (`+0x24`, `+0x1C`, `+0x34` AND-chain), sets `[0x809F0110] = 0x801C0000` scratch base, dispatches the actual vision algorithm via the **algorithm-kind byte at `ROI+0x14+0x171`** indexing a table at `ROI+0x14+0x2A8`-area (`LDBU *(ROI+0x185)` → `ADDAW A11,A0` → `LDW *+A4[A5]` indirect, `811ecc50-60`) [VERIFIED mechanics, table layout `[HYPOTHESIS]`]; builds reply `{+0x14 frame, +0x18 counter, +0x20 dst, +0x38 y1}` and `MSGQ_put(0x80A57738)`.
5. **`TSK_ROI_BuildRoiList` (`0x811D6298`, prio 11)**: `SEM_pend(0x80F2B318)` at start, then `MSGQ_get(0x80A57738)` loop; per reply clears ROI status bits (`+0xB8` bits 0-1, `+0xB9` bit 2, hword bits 2..9), calls `ROI_BuildListCore` (`0x811D5260`), then `SEM_pend(0x80F2B268, forever)`, and finally `CALLP 0x811C9904` — the **"Imediate Frame -> Algo"** handoff (string `0x8110A74C`) that pushes the current raw frame directly into the lane-detection pipeline [VERIFIED call chain].

`ROIChangeStatus` (`roi_manager_sub_811D6170`): for `status==1` sets `ROI+0x20 = 1`, runs the list-builder core, then `SEM_pend(0x80F2B268)` and posts the 36-B worker request `{+0x14 ROI, +0x18 *(ROI+0x17C), +0x1C hword *(ROI+0xB0), +0x20 0}` to `0x80A57738` (`811d61f8-811d6254`); failure logs `"ROIChangeStatus: Failed update ROI"` (`0x8110AC7A`).

### 2.7 Priority scheduling between Lane Detection and TSR [VERIFIED mechanics, assignment HYPOTHESIS]

LD and TSR both use the same mechanism: `LD_Adapter_InitAndRegisterROI` (`0x811E3314`) and `SR_ROIDefine` (`0x811FE454`, strings `'ROIDefine failed'/'ROIUpdate failed'`). The request path (`0x811E3494` region) tags failures with error id **`0x3403`** (`811e3494 MVK.S1 0x3403`). Three worker priority classes (HIGH 4 / MID 5 / LOW 2) plus the reply queue give the scheduler its precedence; the per-ROI algorithm byte (`ROI+0x185`) selects which algorithm executes on the copied scratch. Which of LD/TSR occupies HIGH vs MID/LOW is not stated in code constants [HYPOTHESIS: LD = HIGH, TSR = LOW, based on LD's 15 Hz latency requirement].

---

## 3. Front-end vision math (`InitPreprocess` → `LDPreprocess` → Threshold → Canny → Extract → Group → `TrackLB`)

Naming caution: WS5 §C labels these stages one position earlier than the symbol map does. This report uses the symbol-map names (which the `.cpp` string evidence supports): `0x81160D00` = adaptive threshold, `0x81161F80` = Canny/edge-threshold kernel, `0x8115FB24` = Extract, `0x8115BA90` = Group, `0x8115C224` = FindLaneBounds. WS5 §C's instruction-level description of the threshold arithmetic (`trunc(float32(3·sqrt(E)))`, seed `0x0000FE01`, caps, 0.07/0.60 m Q10 bounds 71/614, 3/4–5/4 matcher) was re-verified here and is extended below with the stage-sequencer and structure layout.

### 3.1 Stage sequencer and call order [VERIFIED]

Driver function (in the `LaneDetectionAlgo` pipeline, ~`0x8114E8E0..0x8114EC00`), lane context `ctx = 0x8081F298` (A11):

1. `InitPreprocess`: gate → **`0x81137E20`** (default) or **`0x8115CAA0`** (alt) at `8114e918/8114e920` — selected by a flag computed with float `0.1f` (`0x3FB99999`) and a soft-float compare (`CALLP 0x811feca0`, `8114e8e8-98`) combined with a table word in `*(B15[18])`.
2. `LDPreprocess_Run` **tail-call** `0x811A0024` at `8114ea80` with context-array pointers: `ctx+0x8108C`, `ctx+0xE6E78` (`LDW` gate), `ctx+0xA73B4`, region descriptors `ctx+0x768/+0x76C/+0x770/+0x774`, and the gate **`ctx+0x890`** read at `8114ea2c-3c` [VERIFIED].
3. `0x8115D304` (`ThresholdPrep`): copies the per-region statistic pair `{*(ctx+0xA7958+region), *(region+0x1820)}` into `{region+0x1820, region+0x1824}` (`8115d328-40`) [VERIFIED].
4. `0x81160D00` (`LDFeatures_AdaptiveThreshold`) at `8114ebc8`.
5. `0x81161F80` (`LDFeatures_CannyEdgeDetect`) at `8114ec60`.
6. `0x8115FB24` (`LDFeatures_Extract`) at `8114ecf8`; if `*(ctx+0x890) != 0` also `0x8115FE24` (`ExtractPass2`) at `8114ed20`.
7. `0x8115BA90` (`LDFeatures_GroupFeatures`) at `8114edc0`.
8. `0x81122878` (`LaneDetectionAlgo_TrackLB`, `src\kernel\LaneDetectionAlgoTLB.cpp`, 16 KB) at `8114ee4c` — predicts/projects/associates/updates lane boundary tracks.

Stage indices and limits are managed through the region-slot count `*(ctx+0x33200)` and a 40-slot guard (`MVK.S2 0x0028` repeatedly), with an indirect jump table at `DP[870] = 0x80A57758` (`LDW *+B14[870],B4; LDW *+A13[A3],A4; B.S2 B4`) [VERIFIED].

### 3.2 Key context (`ctx = 0x8081F298`) offsets (front-end) [VERIFIED]

| Offset | Meaning |
|---|---|
| `+0x6CC..+0x6E8` | 8 adaptive-threshold words (4 pairs {lo,hi}: `+0x6DC/+0x6E0`, `+0x6E4/+0x6E8` selected by region parity) |
| `+0x6F4` | threshold cap (halved when `+0x70C` set → WS5 floors 18/9) |
| `+0x70C` | "reduce cap" flag |
| `+0x864/+0x868` | lane-mark width bounds: Q10 **71** (0.07 m) and **614** (0.60 m), from `0.07f = 0x3D8F5C29` / `0.60f = 0x3F19999A` (init `0x811554CC` route, WS5 §C) |
| `+0x890` | ExtractPass2 / LDPreprocess gate |
| `+0x1810` | per-slot scanline statistics base (stride **3388 = 0xD3C**) |
| `+0x1828` | region-struct array base (stride 0xD3C) |
| `+0x33200` | region-slot count / config gate (`>= 0` and `<= 3843 = 0xF03` in Canny) |
| `+0x454AC` | big scratch region used by Canny/Group |
| `+0x48DB8/+0x48DBC` | FindLaneBounds region-list fields |
| `+0x48CF8` | FindLaneBounds candidate array base (`0x48DB8 − 0xC8`) |
| `+0xA7958` | per-region statistic source (ThresholdPrep) |
| `+0xF19D8` | region-count gate for Canny (≤ `0x0F03`) |

### 3.3 Adaptive threshold (`0x81160D00`) — verified constants and dataflow [VERIFIED]

- Constants: **`0.4f`** (`0x3ECCCCCD`, `81160d08/18`), **`3.0f`** (`0x40400000`, `81160d54`); gate `*(ctx+0x33200) >= 0`.
- For each slot `idx` (special-cased `idx ∈ {2,4,6}` pick alternate sources `ctx+0x6C8/+0x6D4/+0x6D8`): statistic address = `ctx + idx·0xD3C + 0x1810` (`MPY32 0x0D3C·idx`, `8115d30c-81160ea4`); window bounds stepped/scaled by the `0.4f` product (`CALLP 0x8121efe0`, `81160e28`).
- Scan loop `811610d4-811610e8`: `SPLOOP 2` min-tracking (`CMPGTU.L1 A4,A3` → keep smaller maximum) over the window — **minimum of overlapping-window maxima**; accumulator seed `0x0000FE01` (65025, WS5).
- Formula chain `811611ac-811611d0`: `0x8121F0E0` (f32→f64 convert) → **`0x811FA300` (sqrt, RTS libm)** → `0x8121EE60` (f64→f32) → `0x8121ECE0` (soft-float op) → **`0x8121EFE0` (float mul, ×3.0f via B10)** → `STW` of the truncated integer into the threshold word — i.e. `T = trunc(float32(3.0f · sqrt(E)))` [VERIFIED].
- Caps: `ctx+0x6F4` cap applied at `81161244`, halved (`SHR 1`) when `ctx+0x70C` set (WS5 18/9 floor); tracked-lane path `81161340-84` raises selected thresholds to `trunc(3·contrast/8)`; two-sided clamp at `81161484`.

### 3.4 Canny/edge kernel (`0x81161F80`) [VERIFIED]

- Gate: `*(ctx+0xF19D8) ≤ 0x0F03`; if `*(ctx+0x33200) ≥ 0` a scratch-init `SPLOOPW 8` runs over slots (stride 3388) storing the `{0x454AC, idx}` pairs and clearing the statistics counters (`81162030-78`).
- Threshold pair selection (`81162168/81162170`): `LDNDW` of `{*(ctx+0x6E4), *(ctx+0x6E8)}` or `{*(ctx+0x6DC), *(ctx+0x6E0)}` by region index — A7:A6 = {hi, lo}.
- Dispatch by region index (`81162152-90`): `0 → 0x81161CC0`, `1 → 0x8116150C` (via `0x81161DD8`), `2 → 0x811616E4`, else shared kernel **`0x81161DD8`**; the kernels perform signed halfword comparisons against `±threshold` (`LDH/NEG/CMPLT/CMPGT`, e.g. `81161a08-18`) and write candidate coordinates (`STH A17,*+A12[A24]`) into the region candidate arrays. Region sub-buffers referenced: `region+0x1C/+0x38/+0x3C` (`ADDAD B11,0x7/0xf`).
- Candidate/result region fields: `+0x2490`, `+0x249C/+0x24A0` (`LDNDW B9:B8` in ExtractCore).

### 3.5 Extract (`0x8115FB24` → `ExtractCore 0x8115D344`) [VERIFIED]

- `0x8115FB24`: iterates enabled regions (`*(ctx+0x768)` gate, `+0x76C` walk, stride 3388, `ADDK 3388` at `8115fbf4`), with the `ctx+0x33200` config gate and its parity bits (`AND 1` checks at `8115fc54-64`); calls `ExtractCore(region, idx)`.
- `ExtractCore` head (`8115d344-8115d410`):
  - region scale `*(region+0x28)` and scanline count `*(region+0x2C)`; scanline geometry = 64-bit `MPYLI(1020, *(region+0x2C))` (`0x3FC` = pixels per scanline group);
  - **width bounds** (`8115d384-3c0`): `lower = *(ctx+0x864)` (Q10 71), `upper = *(ctx+0x868)` (Q10 614), each multiplied by the region scale (`MPY32 A3,A5` / `MPY32 B4,A3`) → pixel-space bounds; Q15/Q16 lane splits (`SHR 15/16` chains) feed the matcher;
  - 888-byte (`ADDK -888`) stack frame for candidate lists; `+170 (0xAA)` array offsets;
  - candidate pairing comparisons at `8115DB8C-8115DBA4` (`SUB/CMPLT/CMPGT` on coordinate separation).
- `ExtractPass2` (`0x8115FE24`) runs only when `*(ctx+0x890) != 0` — the second, gated pass with its own fixed-point block `81160044-811602E0` [VERIFIED gate; WS5 §C].

### 3.6 Group (`0x8115BA90`) [VERIFIED]

- Initializes a **46-entry × 272-byte (0x110)** table (`SPLOOPD 1`, `ILC = 46`, `ADDK 272` stride, `8115baa0-8115bae0`); float constants `2.0042f` (`0x400057D0`) / `2.0756f` (`0x40008CF0`).
- Region loop gated by `*(ctx+0x33200) ≥ 2`; region base `ctx+0x1828 + 0xD3C·(count−1)`; region fields `+0xCA0/+0xCA8` and `+0x104`; candidate walks via pointer chains (`+0x78`, `+0xF0`, `LDW *+A5[1]/*A5[0]/*-A4[1]` chained, `8115c294-8115c2b0`), the `0x454AC` scratch offset; group entries written at `region+0x3C` and flag word `+0x7C`.

### 3.7 FindLaneBounds (`0x8115C224`) and the 3/4–5/4 matcher [VERIFIED]

- Candidate struct: `+0x00/+0x04` chained pointers, `+0x78`, `+0xF0`, `+0x108` (separation, Q10: `SHL A4,0xa` at `8115c2c6`), `+0x10C` (width).
- Matcher (`8115C5C0-811638`): `B4 = |width_diff|`; lower gate `= (3·Wmin)/4` computed with `MPYLI 3` + round (`SHR 1; SHRU 0x1e; ADD; SHR 2` — signed division by 4 with rounding, `8115c5d0-5f8`); upper gate `= (5·Wmax)/4` (`MPYLI 5,A3`, `8115c618-811634`); match flags in `B12`, bit0 state via `EXTU A31,1,1`; helper `0x81200180` on pass.
- Post-pass `0x8115B770` (`LDFeatures_FindLaneBoundsPost`).

### 3.8 `InitPreprocess` variants [VERIFIED structure]

- **Default `0x81137E20`** (352 B): if `arg B4 == 3` initializes a region struct `{−1, 0, 3}` at `ctx+0x48FA8+8` area (`81137e44-90`); else walks a **14640-byte (`0x3930`) stride** array initializing slots, using float **`2.5f`** (`0x40200000`, `81137eb8`).
- **Alt `0x8115CAA0`** (2148 B): the `[!B0]` branch at `8114e920`; disabled in the stock pipeline per the symbol notes ("default branch when `ctx+0x888==0`").

The feature outputs that reach `TrackLB` (`0x81122878`) are the Group/Extract region structures (candidate lists at region offsets, `ctx+0x1828` base, stride 0xD3C) — `TrackLB` reads the same region array (its 28 callees include the boundary/association kernels; full `TrackLB` RE is out of scope here and is `DSP_LANE_TRACKER` territory).

---

## 4. System control, monitor and error tasks

### 4.1 `TSK_ACTL_main` (`0x811FA628`, DSP/BIOS prio 8) — complete start-up state machine [VERIFIED]

```
0x811FA628  prologue
  0x811fa62c  CALLP 0x81200C80   (ACTL_StartupInit1)
  0x811fa630  CALLP 0x811EFFD8
  0x811fa640  B.S2 0x811F8FA0    EDMA3_SubsystemBringup   (see §2.1)
  0x811fa658  CALLP 0x811D5658   ROI subsystem init (A4=752, B4=480)   (see §2.1)
  if (init result != 0):  0x811fa664 CALLP 0x811FF1E0; infinite loop @0x811fa668   [deliberate hang]
  A11 = 0x80F2B318
  6× SEM_post(0x80F2B318)  (0x811fa680-90)   → releases the six ROI pipeline waiters
  0x811fa692  CALLP 0x811FA5D4
loop forever:
  0x811fa694  CALLP 0x811F1704   ACTL_MainMsgLoop
```

### 4.2 `ACTL_MainMsgLoop` (`0x811F1704`) and the message dispatcher [VERIFIED]

- `MSGQ_get(queue = DP[859] = 0x80A5772C, &msg, timeout = 100 ticks)`; return code `9` (`811f1714 CMPEQ 9,A4`) skips the dispatch step (consistent with a timeout/no-message result `[HYPOTHESIS]`); otherwise `ACTL_RxDispatchTableScan(msg)` → `MSGQ_free` → processed-message counter **`DP[1002] = 0x80A57968`** incremented with XOR-carry (`811f1728-34`).
- **`ACTL_RxDispatchTableScan` (`0x811F15E0`)**: scans 12-byte entries at table base **`0x8110E250`** (`B3 = 0x8110E250`, `MPYSU 12,idx`); message id = `LDHU *(msg+0x12)`; entry `+0xA` holds the code/flag halfword, `+4` the handler (indirect tail call `LDW *B4[1]; BNOP B0`, `811f16e2-6`); a secondary masked match loads `*(0x80A56838)` and tests `1 << msgId` against entry flags; return codes 3 (masked dispatch) / 2 (no match).
- Table content (from [`WS3_ENC.md`](../dsp/WS3_ENC.md) §4 [VERIFIED dump], cross-checked here): `0x0000→0x811F13F4`, `0x0004→0x811F13E4`, `0x0104→0x811F13C4`, `0x0106→0x811F13B4`, `0x0206→0x811F13B4`, `0x0208→0x811F13B4`, `0x1000→0x811F13A8`, `0x1002→0x811F1398`, `0x2008→0x811F1368` (payload len `0x2DC`, the VDY/CAN/IC telemetry unpack `0x811F5600`), `0x2010→0x811F13B4`, `0x3000→0x811F1358`, `0x3002→0x811F134C`, `0x3010→0x811F1540`, `0x3012→0x811F13B4`.
- The VSYNC message from `TSK_ccdc` carries **id 4** at `msg+0x12` (§1.3) — the same field the dispatcher compares [VERIFIED].
- `0x3010` handler `0x811F1540` runs the provider dispatcher `0x811F1404` (41-entry `{handler,key}` table at `0x8110CE60`, provider tables `0x8110F200/0x8110F208`) and replies with **`0x3012`** (`811f15a0 MVK 0x3012,B1; STH *+B5[9]; CALLP 0x8121d2e0`) [VERIFIED, WS3_ENC/WS3_video].

### 4.3 Outbound 0x2010 [VERIFIED, WS3_ENC §6]

`ACTL_Pack_0x2010` (`0x811F5894`, 0x49C B, 9 blocks + 9 valid words + CRC-32C trailer) / `ACTL_Send_0x2010` (`0x811F6804`, allocates `0x4C0` MSGQ message, puts to HostACTL) — unchanged from the architecture doc; not repeated.

### 4.4 `TSK_MON` (`0x811E970C`, prio 7) — monitor state machine [VERIFIED]

```
init:  DP[769]=0x80A575C4 ← 8   (self-test rotation index, 8 = "start at 0 next run")
       zero 8 words @0x80A554D0 + region @0x80A554F0, STB 1 @+0x2E
       counter byte 0x80A575C0 (DP+3072)++, 0x80A575C2 (DP+3074) = 1
loop:  SEM_pend(0x80A563E4, 10 ticks)        ; monitor period semaphore
       cycle counter DP[771]=0x80A575CC++ ; 0x811FFD40(cycle, 10) → every 10th cycle:
           CALLP 0x81201020 (L2 self-test far trampoline → 0x10807540, §5)
           result PASS → selector DP[769]++ (wrap ≥6 → 0)
           result FAIL → CALLP 0x81200480 (ERR_Manager_Report) with id 0x80F
       PSC "alive" check:  *(0x01C40000) == 0x40500000?  *(0x01C40004)[15:8] == 0x400110?
           mismatch → CALLP 0x811EFF30 with id 0x811 (severity 1, extra = *(0x01C40048))
       SigMon: 46-signal plausibility (descriptor table 0x81104D40, live 0x8081DF1C)
           failure → 0x811EFF30 with id 0x80D, severity 1   (MVK 0x080d @811e9b18)
       CODE SEG CRC (function 0x811E9600, §4.4.1)
```

Id registers in TSK_MON: `A11 = 0x80E` (id base), `A15 = 0x80F` (= base+1), `A14 = 0x811` (= base+3) [VERIFIED].

#### 4.4.1 CODE SEG CRC checker (`0x811E9600`) [VERIFIED, extends WS2 §1.4]

- Runs when `DP[757] − DP[783] > 0x3A98` (15000 ticks); logs `"Before calc timestamp:%i"` / `"Checksum of CODE SEG %2x"` (`0x8110DA5B`/`0x8110DA42`/`0x8110DA73`, LOG `0x108007CC4`).
- CRC-32C over `0x81000000..` computed by `0x811E77D0(base=0x81000000, flags |= 1<<22)`; result → `DP[782] = 0x80A575F8`.
- Outcome: **match → `0x811EFD00(0x810, 0)`** (OK heartbeat; `MVK 16; SET bit11` → `16|0x800 = 0x810`, `811e96ec-811e96f0`); **mismatch → `0x811EFF30(0x810, 1, …, 4)`** (`811e96d0-811e96d4`). The reference source is the boot-time CRC at `0x10800018` (WS2 §2) [VERIFIED values, reference-plumbing HYPOTHESIS via `0x811FCAC8`].

### 4.5 `TSK_ERR` (`0x811F9C70`, prio 6) and the error-report plumbing [VERIFIED]

- Error producers: `0x811EFD00(id, severity)` and `0x811EFF30(id, severity, extra1, extra2)`:
  - gate byte `0x80A578C8` (`DP[3848]`); disabled → early-out (+ `DP[3861] = 1`);
  - id written as hword stack arg; dedup scan vs the 12-byte-entry table at `DP[963] = 0x80A578CC` (`0x811EFDA0`/`0x811EFB68`, then `0x811EFC40`/`0x811EFBA0`/`0x811EFE0C` severity split);
  - messages land on the error queue **`0x80A57728`** (`DP[858]`).
- `TSK_ERR`: `MSGQ_get(0x80A57728, timeout 2000 (first) / 6000 (then))`; timestamp via TSCL (`0x811ed580`) + LOG `0x108007CC4`; counter **`DP[1081] = 0x80A57A9C`**; severity from `msg+0x14` (0..3, flag bits 1/2); processed by `0x811F9C00`; if it yields a host-visible event → **`MSGQ_put(DP[867] = 0x80A5774C, HostACTL queue)`** — the error path onto the HPI transport; then `MSGQ_free` and archival `0x811F09B8(0x80A56948, msg, 0)`; >21 messages → LOG `0x8110F17C`.
- On the "0x0208" of the mission brief: the only `MVK 0x0208` near the error subsystem is `0x811DFABC`, where `0x208` is a **520-byte size argument** to the buffer-registration helper `0x81200AC0`. No message id `0x0208` was found in the error path; the inbound telemetry message is `0x2008` (different value, different direction). [VERIFIED negative finding]

### 4.6 DSP error-code catalog [VERIFIED constants; semantics as marked]

| Id | Severity/path | Producer | Meaning |
|---|---|---|---|
| `0x80D` | `0x811EFF30(0x80D, 1)` @`0x811E9B4C` | TSK_MON (SigMon) | live-signal plausibility failure (46-signal monitor, one descriptor slot per call) [HYPOTHESIS on exact signal mapping] |
| `0x80E` | `0x811EFD00/30` @`0x811CA974/94/0x811CAA84` | TSK_ccdc | frame-drop/latency watchdog breach (counters at `0x80A42160+8/+12`, thresholds 2000 (`125<<4`) and 2456 (`0x998`)) [VERIFIED watchdog, threshold semantics HYPOTHESIS] |
| `0x80F` | `ERR_Manager_Report 0x81200480(0x80F)` @`0x811E9828` | TSK_MON | L2 CPU self-test failure (§5); id carried in A15 = `0x80E+1` |
| `0x810` | `0x811EFD00(0x810, 0)` (OK) / `0x811EFF30(0x810, 1)` @`0x811E96D4` | CRC checker | CODE SEG CRC: severity 0 = periodic OK heartbeat, severity 1 = CRC mismatch |
| `0x811` | `0x811EFF30(0x811, 1, regvalue, 4)` @`0x811E9884` (+`0x811EFD00` @`0x811E9874`) | TSK_MON | PSC/power-state "alive" check mismatch (`0x01C40000/0x01C40004/0x01C40048` vs `0x40500000`/`0x400110`); id = A14 = `0x80E+3` |
| `0x3403` | `0x811EFF30(0x3403, 4)` @`0x811E34A0` | LD ROI adapter (`0x811E3314` region) | ROI define/update failure path (strings `ROIChangeStatus: Failed update ROI` / `ROIDefine failed`) |
| `*(0x8000014C)` | `0x811EFD00(diagword, …)` @`0x811CA974/94` | TSK_ccdc | CCDC diagnostic flag word itself reported as the error payload [HYPOTHESIS] |

---

## 5. L2 SRAM CPU instruction self-test (`0x10804A00..0x10807800`, section `.sec04_text`)

### 5.1 Dispatcher `L2_SelfTest_Dispatch` (`0x10807540`, 352 B) [VERIFIED]

```
10807568-74  copy 8 words  0x10807C0C..+0x1C → 0x10807C80..+0x1C   (ROM operands → L2 RAM staging)
1080758c-a8  load 8 operands into A4,B4,A6,B6,A8,B8,A10,B10 from 0x10807C80
108075ac     MVC.S2 CSR,B12                (save CSR)
108075b0-b8  sel = [0x80A575C4]            (DP[769], TSK_MON rotation index, init 8)
  sel==0 → 0x10807100  (T0 LoadStoreAddr)      sel==1 → 0x10804A00  (T1 AluShiftMem)
  sel==2 → 0x10805A80  (T2 MultiplierGalois)    sel==3 → 0x10806DE0  (T3 BitNorm)
  sel==4 → 0x10806A20  (T4 SatArithCSR)         sel==5 → 0x108076A0  (T5 CondBranchReg)
  sel==6 → 0x108073C0  (T6 40BitAddSub)
  other  → fall through (no test) → B0 = 0
             each target entered with B3 = 0x10807664 (dispatcher epilogue)
0x10807664:  MVC CSR restore; pop A10-A15/B10-B14; A4 = B0; B.S2 B3
```

Return convention [VERIFIED]: **the error code travels in B0** (`A4 = B0` at `0x1080767a`); `0` = pass. Every branch to a test is a tail-branch, so the test's `BNOP B3` re-enters the dispatcher's epilogue. TSK_MON reaches this code only via the DDR2 **far trampoline `0x81201020`** (branch-range shim, [VERIFIED]). An out-of-range selector (`≥7`, e.g. the initial 8) simply returns 0 without testing — so the first monitored run after boot executes test 0 without raising an error [VERIFIED].

### 5.2 The seven test routines

All seven save the **entire register file** (A0–A31, B0–B31 via `STDW` pairs — 30 `STDW` in each prologue) before testing; all operate on the operand set staged at `0x10807C80`.

| # | Name (map) | Range | Size | Distinctive verified instructions | Error exits |
|---|---|---|---|---|---|
| 0 | `L2_SelfTest_0_LoadStoreAddr` | `0x10807100..0x108073C0` | 704 B | `LDW/LDHU/LDBU/LDH/LDB` reads from the operand table, offset-address consistency checks (`8110174-81171c0`) | codes `17,18,19,20,21 (0x15)` and encoded pairs `0x2A018/0x2A019/0x2A01A`, `0x2A039/0x2A03A/0x2A03B/0x2A03C` (`MVK/MVKH 0x20000` pattern @`0x10807320-3c`) — file/line-style encodings [VERIFIED values, encoding HYPOTHESIS] |
| 1 | `L2_SelfTest_1_AluShiftMem` | `0x10804A00..0x10805A80` | 4224 B | ALU `ADD/SUB/OR/AND/NOT/XOR`, shifts `SHL/SHR`, 64-bit `LDDW/STDW` memory, `LDNDW/STNDW`, branch + `CALLP` round-trips; 85 `CMPEQ` checkpoints | 86 (map) |
| 2 | `L2_SelfTest_2_MultiplierGalois` | `0x10805A80..0x10806A20` | 4000 B | `MPY`, `MPYHL`, `MPY32/MPY32U`, `MPYU/SMPY/MPY4`, **`DOTPNRSU2`/`DOTPRSU2`** (Galois-field dot products), `NEG`; 75 `CMPEQ` checkpoints | 76 (map) |
| 3 | `L2_SelfTest_3_BitNorm` | `0x10806DE0..0x10807100` | 800 B | **`NORM` ×5**, `CLR`, `SHL`, `SUB`, `XOR` | 6 (map) |
| 4 | `L2_SelfTest_4_SatArithCSR` | `0x10806A20..0x10806DE0` | 960 B | **`SADDUS2`**, `SADD`, **`SSHL`**, `MVC CSR` saturation-bit checks ×10, `CLR`, `CMPGTU` | 4 (map) |
| 5 | `L2_SelfTest_5_CondBranchReg` | `0x108076A0..0x10807800` | 352 B | predicated-execution + branch-on-register checks (predicated `MV`, register-decrement branches) | exits `97/98` (map) |
| 6 | `L2_SelfTest_6_40BitAddSub` | `0x108073C0..0x10807540` | 384 B | **`ADDU`/`SUBU`** 40-bit carry chains, `ADD/SUB` | 4 (map) |

Error-exit mechanics (T0 exemplar, `0x10807320-3c`): each failing checkpoint loads its code into `B0` and branches to the shared epilogue at `0x108072a8`, which pops the register file and returns to `0x10807664` with `B0` intact. The instruction-count-based exit codes (e.g. 17..21, 97/98) therefore identify **which checkpoint failed**, and TSK_MON reports the whole event as error id `0x80F` (§4.4) — the per-checkpoint code is currently consumed only inside the DSP [VERIFIED plumbing; host-visible encoding not found].

### 5.3 Integration summary [VERIFIED]

TSK_MON rotates the selector `0→6` across successive "every 10th monitor cycle" runs, so a full CPU unit sweep completes every 70 monitor cycles (one routine per run), with any non-zero `B0` immediately raised as `0x80F` through `ERR_Manager_Report` (`0x81200480`) and then the TSK_ERR → HostACTL chain (§4.5).

---

## 6. Cross-cutting DP-relative global map (this workstream) [VERIFIED]

| DP[n] | Address | Meaning |
|---|---|---|
| 848 | `0x80A57700` | pinned-frame FIFO index (0..3) |
| 855 | `0x80A5771C` | CCDC frame-packet stash (`STW A10,*+B14[855]` @`811ca9f8`) |
| 858 | `0x80A57728` | DSP error queue (TSK_ERR consumer) |
| 859 | `0x80A5772C` | VSYNC/frame message queue (CCDC → ACTL) |
| 862 | `0x80A57738` | ROI worker reply queue |
| 863/864/865 | `0x80A5773C/40/44` | ROI LOW / MID / HIGH worker queues |
| 866 | `0x80A57748` | MQA_ROI_DMA_JOBS |
| 867 | `0x80A5774C` | HostACTL queue (error/0x3010 forwarding) |
| 870 | `0x80A57758` | pipeline stage jump table |
| 769/771/772 | `0x80A575C4/CC/D0` | self-test selector / monitor cycle / error counters |
| 782/783 | `0x80A575F8/FC` | CODE-SEG CRC result / last-CRC timestamp gate |
| 925 | `0x80A572A4` | published frame counter (CCDC `0x811E080C`) |
| 1002 | `0x80A57968` | ACTL processed-message counter |
| 1081 | `0x80A57A9C` | TSK_ERR error counter |
| 1082 | `0x80A57AA8` | EDMA3 driver handle |

---

## 7. Open items / explicit hypotheses

1. `0x8121b360` / `0x8121e200` / `0x8121e098` / `0x8121e040` (used in TSK_ccdc) are GIO/SEM-family BIOS helpers by behavior; exact TI names unresolved.
2. `ccdc_task_sub_811C9778` purpose (3-tap FIR over `0x80A0F768` coefficient table) — lens-shading vs AEC preprocessing unknown.
3. `ROI_WorkerCommonLoop`'s algorithm dispatch table (indexed by `ROI+0x185` byte) layout is reconstructed from mechanics only.
4. LD-vs-TSR assignment to HIGH/MID/LOW ROI workers is inferred from latency budgets, not a code constant.
5. The host-visible encoding of the self-test per-checkpoint codes (17..21, 0x2A018…) and whether `0x810` severity-0 heartbeats reach the M32R unchanged.
6. `*(0x8000014C)` reported as an error payload at `0x811CA974/94` — whole diag word vs masked id [HYPOTHESIS].
7. The exact reference-plumbing of the CODE-SEG CRC comparison (`0x811FCAC8` vs boot value `0x10800018`).

## 8. Reproduction notes

- All disassembly excerpts were produced from [`tools/dsp/dsp_full.dis`](../../tools/dsp/dsp_full.dis) with line-address queries (`grep`/`bisect`-based Python slicing of the file; no scripts were added to the repo).
- Cross-references from [`tools/dsp/refs.tsv`](../../tools/dsp/refs.tsv) (MVK/MVKH 32-bit constant reconstruction, branch/call targets), strings from [`tools/dsp/strings.tsv`](../../tools/dsp/strings.tsv).
- Symbol names and subsystem classification from [`docs/re/dsp_symbols.tsv`](dsp_symbols.tsv) (generated by `tools/re/build_dsp_symbols.py`).
