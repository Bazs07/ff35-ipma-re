# Ford Focus Mk3.5 IPMA (`CSF2F0`) — M32R Host UDS Diagnostics, DID, RoutineControl, DTC/DEM, NVM & HS-CAN Matrix

**Workstream:** `W1-M32R-UDS-DIAG`  
**Target ECU:** Ford Focus Mk3.5 IPMA (Continental A.D.C. GmbH `CSF2F0`, Renesas `M32192` big-endian host MCU, UDS `0x706`/`0x70E`, functional `0x7DF`, XCP `0x63F`/`0x63E`)  
**Firmware:** `F1FT-14F397-AG` (`F1FT-14F397-AG.block00.0x00010000.bin`, base `0x00010000`, `937 528 B`) cross-checked against `host.lst`  
**Machine-readable companion:** [`m32r_uds_tables.json`](m32r_uds_tables.json)

> **Confidence Tags:** Every address, table entry, bitfield, handler, and formula below is extracted directly from `F1FT-14F397-AG.block00.0x00010000.bin` and verified in `host.lst` (`[VERIFIED]`). Interpretive module/signal labels where not explicitly named in strings are tagged `[HYPOTHESIS]` or cross-referenced to CAN RX DEM fault ownership.
>
> **SecurityAccess (`0x27`) Scope:** Service `0x27` is documented factually (table slots, handler addresses, security levels, and session/state-machine transitions only). No key material, seed-key constants, or derivation algorithms are extracted.

---

## Executive Summary & Master ROM Table Map `[VERIFIED]`

| Subsystem | Master ROM Table / Entry | Count | Key Engine / Dispatcher Functions | Key RAM State |
|---|---|---:|---|---|
| **UDS Services (Vector CANdesc)** | `0x000DA829` (SID→slot), `0x000D9FA8` (services), `0x000DA038` (instances), `0x000DA86F` (subfunc bytes) | 14 SIDs / 32 instances | `0x00037060` (SID lookup), `0x00037090` (dispatch), `0x00036D68` (state check), `0x00036F10` (NRC), `0x000372F8` (finish) | `0x00808E84` (session/sec), `0x00808F8C` (NRC), `0x00808EE6..0x00808F85` (160 B shared RX/TX buf) |
| **UDS State Transitions & Timings** | `0x000D9F80` (5 transitions), `0x000DA7E0` (internal ticks), `0x000DA7F0` (P2/P2* ms) | 5 trans / 4 sessions | `0x00036CF0` (set session), `0x00036D38` (set sec), `0x00036DA0` (apply trans), `0x00036EE0` (get timing) | `0x00808E84` (`[7:4]` session mask, `[3:1]` sec mask) |
| **DID Table (`0x22` / `0x2E`)** | `0x000DA238` (Read, 16 B/entry), `0x000DA118` (Write, 16 B/entry) + `0x000DA87E` (Write DID list) | 58 Read + 10 Write (59 unique, `0xFD08` write-only) | `0x00037BC4` (`0x22` entry), `0x00037904` (binary search), `0x000378B8` (DID state check) | `0x00808EBC` (RDBI context), `0x00808F90` (queued DID indices, max 6 DIDs/req) |
| **RoutineControl (`0x31`)** | `0x000DA800` (RIDs), `0x000DA5D8` (RID states), `0x000DA8A3` (subfunc matrix), `0x000DA670` (ops) | 19 RIDs / 23 sub-ops | `0x000379C8` (`0x31` entry), `0x00037AB8` (RID lookup), `0x0003799C` (subfunc lookup) | `0x008041A8` (routine command bitmask via `0x00038644`) |
| **DTC / DEM Event Manager** | `0x000D6574` (107 group ptrs → 10 B event recs), `0x000D97A4` (44 DTCs × 6 B), `0x000D98AC` (props × 12 B) | 44 DTC slots (32 external UDS DTCs + 12 internal), 107 event groups | `0x0002CD04` (`Dem_SetEventStatus`), `0x0002C664` (lookup), `0x00038B34..0x00038D50` (`0x19` formatters) | `0x00804150` (DEM RAM), `0x00808DD0..0x00808E31` (`0x19` staging), `0x0080794C`/`0x00807988` (CAN RX DEM flags) |
| **NVM / EEPROM Manager** | `0x000E2448..0x000E3637` (16 B/block) + ROM defaults `0x000E3638+` | 287 EEPROM blocks (`0x000..0x11E`) + Flash Cal `0x2000` | `0x0008904C` (Read), `0x000896A4` (Read worker), `0x00089124` (ReadEx/Flash), `0x0008A1DC` (Write) | `0x0082D8CC..0x0082DAFF` (`DE00..DE03` mirrors/staging), `0x00805EF8..0x00805EFB` (dirty flags) |
| **HS-CAN (`CAN0` / CanIf / PduR / COM)** | `0x000D4948` (32 MBs), `0x000D4C66`/`0x000D4CC6` (CanIf RX), `0x000D4D26` (CanIf TX), `0x000D6068` (PduR), `0x000D5058` (COM), `0x000D521A` (120 signals) | 24 RX IDs (21 COM + 2 UDS + 1 XCP), 5 TX IDs (3 COM + 1 UDS + 1 XCP), 120 signals | `0x0002A888` (`PduR_CanIfRxIndication`), `0x00029DCC` (`Com_ReceiveSignal`), `0x0002A120` (`Com_SendSignal`), `0x00025AF4` (COM cyclic) | `0x00807B9C..0x00807C5B` (PDU buffers), `0x00807E74` (COM cfg ptr), `0x00804110` (PduR cfg ptr) |

---

## 1. UDS Service Dispatch (`0x706` / `0x70E` / `0x7DF`) `[VERIFIED]`

### 1.1 Vector CANdesc Architecture & Dispatch Flow

Disassembly evidence: `0x00036CE4..0x00038318` (`host.lst:39738..41150`).

1. **CAN Transport Layer (`CanTp`):** Physical request `0x706` (`CanIf_RX[1]`, `upper=0`), Functional request `0x7DF` (`CanIf_RX[0]`, `upper=1`), Physical response `0x70E` (`CanIf_TX[0]`, MB 4).
2. **Shared Request/Response Buffer:** `0x00808EE6..0x00808F85` (**160 bytes**; immediately followed by CANdesc globals including `g_descNegResCode` at `0x00808F8C`).
3. **SID → Slot Lookup (`0x00037060`):**
   - Rejects SIDs with bit 6 (`0x40`) set or `SID >= 0x86` (returns slot `15` → NRC `0x11` `serviceNotSupported`).
   - If bit 7 (`0x80`) is set (`0x85` ControlDTCSetting), subtracts `0x40` (`0x85 - 0x40 = 0x45`) before indexing `0x000DA829[idx]`.
   - Valid slots are `0..13` (14 active services); slot `14` (`0x000DA018`) is the table sentinel.
4. **Main Service Dispatcher (`0x00037090`):**
   - Loads 8-byte service descriptor from `0x000D9FA8 + slot * 8`:
     - `+0x00`: NRC map byte (`b0`)
     - `+0x01`: high nibble = `reqSubLen`, low nibble = `resSubLen`
     - `+0x02`: addressing & flags (`bits[7:6]` addressing mode vs `[0x808E96] >> 6`; bit 3 `0x08` = `suppressPosRspMsgIndicationBit` enabled; bit 2 `0x04` = subfunc table stride selector)
     - `+0x03`: high nibble = service-level allowed session bitmask (`[7:4]` ANDed with `[0x808E84] >> 4`)
     - `+0x04`: minimum request length (including SID)
     - `+0x05`: first instance index in `0x000DA038` (16 B/entry)
     - `+0x06`: byte offset into subfunction match table `0x000DA86F`
   - **NRC Priority Order (`0x000370D8..0x000372E4`):**
     1. `slot >= 15` → **NRC `0x11`** (`serviceNotSupported`, `0x000372DC`)
     2. Addressing mode mismatch (`(b2 >> 6) & (reqAddr >> 6) == 0`) → **NRC `0x22`** (`conditionsNotCorrect`, `0x000372CC`)
     3. Service-level session mismatch (`(b3 >> 4) & (state >> 4) == 0`) → **NRC `0x7F`** (`serviceNotSupportedInActiveSession`, `0x000372BC`)
     4. `reqLen < minLen` → **NRC `0x13`** (`incorrectMessageLengthOrInvalidFormat`, `0x000372AC`)
     5. Subfunction/ID match failure (`0x00036FB8` returns `>= 32`) → **NRC `0x12`** (`subFunctionNotSupported`) or **NRC `0x31`** (`requestOutOfRange`) per `b0` (`0x00037288..0x000372A8`)
     6. Instance exact length mismatch (`exactLen != 0 && reqLen != exactLen`) → **NRC `0x13`** (`0x000371E4..0x000371F4`)
     7. Instance session/security check (`0x00036D68`):
        - Session mismatch (`(stateByte >> 4) & ([0x808E84] >> 4) == 0`) → **NRC `0x7E`** (`subFunctionNotSupportedInActiveSession`), remapped to **NRC `0x31`** if service lacks bit 1 in `b2` (`0x00037274`, e.g. `0x2E` DIDs)
        - Security mismatch (`((stateByte >> 1) & 7) & (([0x808E84] >> 1) & 7) == 0`) → **NRC `0x33`** (`securityAccessDenied`, `0x00036D98`)

### 1.2 Session & Security State Machine (`0x00808E84`, `0x000D9F80`)

RAM byte `0x00808E84` encodes **both** active session (`bits[7:4]`) and active security level (`bits[3:1]`):
- **Session bits (`[7:4]`):** `0x1` = Default (`0x01`), `0x2` = Programming (`0x02`), `0x4` = Extended (`0x03`), `0x8` = Reserved/Bit 3 (never transitioned to by any `0x10` subfunction in APP).
- **Security bits (`([3:1] >> 1) & 7`):** `0x1` = Locked, `0x2` = Level 1 (`0x27 01/02`, Programming), `0x4` = Level 3 (`0x27 03/04`, Extended).

| Trans Idx | ROM Addr | Clear Mask | Set Value | Resulting State | Triggered By |
|---:|---|---:|---:|---|---|
| 0 | `0x0D9F80` | `0xFC` | `0x12` | Default (`0x01`) + Locked | `0x10 01` |
| 1 | `0x0D9F88` | `0xFC` | `0x22` | Programming (`0x02`) + Locked | `0x10 02` |
| 2 | `0x0D9F90` | `0xDC` | `0x42` | Extended (`0x03`) + Locked | `0x10 03` |
| 3 | `0x0D9F98` | `0x0A` | `0x04` | Security Level 1 Unlocked (keeps session) | `0x27 02` |
| 4 | `0x0D9FA0` | `0x06` | `0x08` | Security Level 3 Unlocked (keeps session) | `0x27 04` |

**Session Timing Parameters (`0x000DA7E0` internal ticks / `0x000DA7F0` UDS `0x50` response):**

| Session Bit | Session | Internal P2 Ticks | Internal P2* Ticks | `P2Server_max` (ms) | `P2*Server_max` (ms) |
|---|---|---:|---:|---:|---:|
| `0x01` | Default (`0x01`) | 4 | 499 | 50 | 5000 (`500` × 10 ms) |
| `0x02` | Programming (`0x02`) | 1 | 499 | 25 | 5000 (`500` × 10 ms) |
| `0x04` | Extended (`0x03`) | 4 | 499 | 50 | 5000 (`500` × 10 ms) |
| `0x08` | Reserved (`Bit3`) | 4 | 499 | 50 | 5000 (`500` × 10 ms) |

### 1.3 Complete UDS Service & Subfunction Dispatch Table (`0x000D9FA8` / `0x000DA038`) `[VERIFIED]`

| Slot | SID | Service Name | SPRMIB | Min Len | Inst | Subfunc / ID | Exact Len | State Mask | Allowed Sessions | Security | Trans | Handler |
|---:|---|---|---|---:|---:|---|---:|---|---|---|---:|---|
| 0 | `0x10` | DiagnosticSessionControl | Yes | 2 | 0 | `01` | 2 | `0xFE` | 0x01, 0x02, 0x03, Bit3 | Any | 0 | `0x037658` |
| 0 | `0x10` | DiagnosticSessionControl | Yes | 2 | 1 | `02` | 2 | `0xFE` | 0x01, 0x02, 0x03, Bit3 | Any | 1 | `0x037664` |
| 0 | `0x10` | DiagnosticSessionControl | Yes | 2 | 2 | `03` | 2 | `0xDE` | 0x01, 0x03, Bit3 | Any | 2 | `0x037670` |
| 1 | `0x11` | ECUReset | Yes | 2 | 3 | `01` | 2 | `0xFE` | 0x01, 0x02, 0x03, Bit3 | Any | 5 | `0x031EF0` |
| 2 | `0x14` | ClearDiagnosticInformation | No | 4 | 4 | `FFFFFF` | 4 | `0xDE` | 0x01, 0x03, Bit3 | Any | 5 | `0x031EFC` |
| 3 | `0x19` | ReadDTCInformation | Yes | 2 | 5 | `01` | 3 | `0xDE` | 0x01, 0x03, Bit3 | Any | 5 | `0x031F5C` |
| 3 | `0x19` | ReadDTCInformation | Yes | 2 | 6 | `02` | 3 | `0xDE` | 0x01, 0x03, Bit3 | Any | 5 | `0x032018` |
| 3 | `0x19` | ReadDTCInformation | Yes | 2 | 7 | `06` | 6 | `0xDE` | 0x01, 0x03, Bit3 | Any | 5 | `0x032228` |
| 3 | `0x19` | ReadDTCInformation | Yes | 2 | 8 | `0A` | 2 | `0xDE` | 0x01, 0x03, Bit3 | Any | 5 | `0x032410` |
| 4 | `0x22` | ReadDataByIdentifier | No | 1 | 9 | — | 0 | `0xFE` | 0x01, 0x02, 0x03, Bit3 | Any | 5 | `0x037BC4` |
| 5 | `0x27` | SecurityAccess | Yes | 2 | 10 | `01` | 2 | `0x2E` | 0x02 | Any | 5 | `0x03767C` |
| 5 | `0x27` | SecurityAccess | Yes | 2 | 11 | `02` | 5 | `0x2E` | 0x02 | Any | 3 | `0x037688` |
| 5 | `0x27` | SecurityAccess | Yes | 2 | 12 | `03` | 2 | `0xCE` | 0x03, Bit3 | Any | 5 | `0x037694` |
| 5 | `0x27` | SecurityAccess | Yes | 2 | 13 | `04` | 5 | `0xCE` | 0x03, Bit3 | Any | 4 | `0x0376A0` |
| 6 | `0x2E` | WriteDataByIdentifier | No | 4 | 14 | `D700` | 7 | `0x48` | 0x03 | Level3_0x03_0x04 | 5 | `0x0324B8` |
| 6 | `0x2E` | WriteDataByIdentifier | No | 4 | 15 | `D701` | 7 | `0x48` | 0x03 | Level3_0x03_0x04 | 5 | `0x032590` |
| 6 | `0x2E` | WriteDataByIdentifier | No | 4 | 16 | `DE00` | 11 | `0x48` | 0x03 | Level3_0x03_0x04 | 5 | `0x032668` |
| 6 | `0x2E` | WriteDataByIdentifier | No | 4 | 17 | `DE01` | 15 | `0x48` | 0x03 | Level3_0x03_0x04 | 5 | `0x032700` |
| 6 | `0x2E` | WriteDataByIdentifier | No | 4 | 18 | `DE02` | 18 | `0x48` | 0x03 | Level3_0x03_0x04 | 5 | `0x032798` |
| 6 | `0x2E` | WriteDataByIdentifier | No | 4 | 19 | `DE03` | 15 | `0x48` | 0x03 | Level3_0x03_0x04 | 5 | `0x032830` |
| 6 | `0x2E` | WriteDataByIdentifier | No | 4 | 20 | `FD05` | 23 | `0x48` | 0x03 | Level3_0x03_0x04 | 5 | `0x0328C8` |
| 6 | `0x2E` | WriteDataByIdentifier | No | 4 | 21 | `FD06` | 19 | `0x48` | 0x03 | Level3_0x03_0x04 | 5 | `0x032B08` |
| 6 | `0x2E` | WriteDataByIdentifier | No | 4 | 22 | `FD07` | 19 | `0x48` | 0x03 | Level3_0x03_0x04 | 5 | `0x032C68` |
| 6 | `0x2E` | WriteDataByIdentifier | No | 4 | 23 | `FD08` | 5 | `0x48` | 0x03 | Level3_0x03_0x04 | 5 | `0x032DC8` |
| 7 | `0x31` | RoutineControl | Yes | 1 | 24 | — | 0 | `0x7E` | 0x01, 0x02, 0x03 | Any | 5 | `0x0379C8` |
| 8 | `0x34` | RequestDownload | No | 1 | 25 | — | 0 | `0xFE` | 0x01, 0x02, 0x03, Bit3 | Any | 5 | `0x032E30` |
| 9 | `0x35` | RequestUpload | No | 1 | 26 | — | 0 | `0xFE` | 0x01, 0x02, 0x03, Bit3 | Any | 5 | `0x032E40` |
| 10 | `0x36` | TransferData | No | 1 | 27 | — | 0 | `0x2E` | 0x02 | Any | 5 | `0x032E50` |
| 11 | `0x37` | RequestTransferExit | No | 1 | 28 | — | 1 | `0x2E` | 0x02 | Any | 5 | `0x032E98` |
| 12 | `0x3E` | TesterPresent | Yes | 2 | 29 | `00` | 2 | `0xFE` | 0x01, 0x02, 0x03, Bit3 | Any | 5 | `0x0376AC` |
| 13 | `0x85` | ControlDTCSetting | Yes | 2 | 30 | `01` | 2 | `0xCE` | 0x03, Bit3 | Any | 5 | `0x032EB0` |
| 13 | `0x85` | ControlDTCSetting | Yes | 2 | 31 | `02` | 2 | `0xCE` | 0x03, Bit3 | Any | 5 | `0x032EC0` |

#### Key Service Handler Notes `[VERIFIED]`
- **`0x10` DiagnosticSessionControl:** Wrappers `0x037658`/`0x037664`/`0x037670` call `0x037F78(ctx, sessionBit)` which appends 4-byte P2/P2* timing from `0x0DA7F0` and calls application callback `0x032EE4`. Session change callback `0x031E50` resets routine flags `0x804196..0x8041A5` on return to Default.
- **`0x11 01` ECUReset (HardReset):** `0x031EF0` sends positive response (`0x51 01`); post-response callback `0x032ED0` (slot in `0x0DA030`) triggers reset via `0x0AAE0C(7)` once TX completes.
- **`0x14 FF FF FF` ClearDiagnosticInformation:** `0x031EFC` calls `0x02B2B8` + `0x02FB30(5, 1)` (DEM clear) and `0x0123E0`; maps DEM errors to NRC `0x22` or `0x31`. Only group `FF FF FF` is matched in `0x0DA86F`.
- **`0x19` ReadDTCInformation:** Supports 4 subfunctions: `0x01` (`0x031F5C`, reportNumberOfDTCByStatusMask), `0x02` (`0x032018`, reportDTCByStatusMask, availability mask `0xCA`), `0x06` (`0x032228`, reportDTCExtDataRecordByDTCNumber), `0x0A` (`0x032410`, reportSupportedDTC).
- **`0x27` SecurityAccess (factual state machine only):** Two levels — **Level 1 (`0x01`/`0x02`)** in Programming session (`0x02`, state trans `3`, handlers `0x03767C`/`0x037688`) and **Level 3 (`0x03`/`0x04`)** in Extended session (`0x03`, state trans `4`, handlers `0x037694`/`0x0376A0`). Both route through `0x037F28` (RequestSeed: 3-byte seed; returns all-zero seed if already unlocked at requested level, otherwise sets `0x808EA8 = 1` and calls `0x032F2C`) and `0x037ED4` (SendKey: verifies `0x808EA8 != 0` and level matches `[0x808EAC]`, else NRC `0x24` `requestSequenceError`; validates via `0x032FE0`, returning NRC `0x35` on invalid key, and clears `0x808EA8 = 0`).
- **`0x2E` WriteDataByIdentifier:** Exactly 10 writable DIDs (`D700`, `D701`, `DE00..DE03`, `FD05..FD08`), all requiring **Extended session (`0x03`) + Security Level 3 (`0x48`)**.
- **`0x34`/`0x35`/`0x36`/`0x37` (Download/Upload/Transfer):** In the stock application (`F1FT-14F397-AG`), `0x34` (`0x032E30`) and `0x35` (`0x032E40`) unconditionally return **NRC `0x7F`**; `0x36` (`0x032E50`, Prog-only `0x2E`) and `0x37` (`0x032E98`, Prog-only `0x2E`) are placeholder stubs (real flash download runs in the RAM SBL `F1FT-14F399-AD`).
- **`0x85` ControlDTCSetting:** `0x01` ON (`0x032EB0` → `0x038674(1)`) and `0x02` OFF (`0x032EC0` → `0x038674(0)`), Extended session only.
- **Unsupported standard UDS services:** `0x23` (ReadMemoryByAddress), `0x28` (CommunicationControl), `0x2F` (IOControlByID), `0x3D` (WriteMemoryByAddress) are **NOT** present in `0x000DA829` (return NRC `0x11`).

---

## 2. Complete DID Table (`0x22` ReadDataByIdentifier / `0x2E` WriteDataByIdentifier) `[VERIFIED]`

- **Read table:** `0x000DA238..0x000DA5D7` (**58 entries** × 16 B, sorted ascending by DID for binary search in `0x00037904`). Up to **6 DIDs** may be requested in one `0x22` frame (`0x00037BDC: cmpi r1, #6`, else NRC `0x31`; odd/short length → NRC `0x13`).
- **Write table:** `0x000DA118..0x000DA1B7` (**10 entries** × 16 B, matched against `0x000DA87E`). Note `0xFD08` is **write-only** (`58 + 1 = 59` unique DIDs).

| # | DID | Len | Read Sessions (Mask) | Read Handler | Write (Mask / Handler) | Purpose & Verified Backing / Scaling |
|---:|---|---:|---|---|---|---|
| 0 | `0x0202` | 1 | 0x01, 0x03 (`0x5E`) | `0x033038` | — | **On-Demand Self-Test Status** — RAM u16[0x804196] low byte (set by Routine 0x0202) |
| 1 | `0x41B5` | 10 | 0x01, 0x03, Bit3 (`0xDE`) | `0x033058` | — | **Camera / Lane / Alignment Telemetry (10B)** — RTE 0x0B0584 -> RAM 0x82CAE0 (2x u32 + 2x u8) |
| 2 | `0x41BA` | 8 | 0x01, 0x03 (`0x5E`) | `0x033100` | — | **Camera Alignment Results (4x u16)** — NVM Blk 79 (0x04F) offsets +0x12/+0x16/+0x1A/+0x1E |
| 3 | `0x41BB` | 2 | 0x01, 0x03 (`0x5E`) | `0x03319C` | — | **Camera Alignment Status & Progress** — RAM 0x8064E8 state (2->1,3->3,4->2,else 0) + 0x82D0E4 progress bucket 0..5 (20% steps) |
| 4 | `0xD100` | 1 | 0x01, 0x02, 0x03 (`0x7E`) | `0x037768` | — | **Active Diagnostic Session** — CANdesc 0x808E84 session nibble -> session ID via 0x036E88 |
| 5 | `0xD700` | 4 | 0x01, 0x03 (`0x5E`) | `0x033260` | Ext+L3 (`0x48`) / `0x0324B8` | **Feature / Function Configuration A (4B)** — NVM Blk 282 (0x11A) bytes 0..3; write requires Ext+L3, each byte <= 1 |
| 6 | `0xD701` | 4 | 0x01, 0x03 (`0x5E`) | `0x0332C0` | Ext+L3 (`0x48`) / `0x032590` | **Feature / Function Configuration B (4B)** — NVM Blk 282 (0x11A) bytes 4..7; write requires Ext+L3, each byte <= 1 |
| 7 | `0xDE00` | 8 | 0x01, 0x03 (`0x5E`) | `0x033320` | Ext+L3 (`0x48`) / `0x032668` | **As-Built Configuration Block DE00 (8B)** — NVM Blk 279 (0x117) + Blk 286 (0x11E); RAM 0x82D910 / staging 0x82DACA (flag 0x805EF8); keys cal record selection |
| 8 | `0xDE01` | 12 | 0x01, 0x03 (`0x5E`) | `0x033378` | Ext+L3 (`0x48`) / `0x032700` | **As-Built Configuration Block DE01 (12B)** — NVM Blk 280 (0x118) + Blk 279 status; RAM 0x82D8CC / staging 0x82DAD6 (flag 0x805EF9) |
| 9 | `0xDE02` | 15 | 0x01, 0x03 (`0x5E`) | `0x0333D0` | Ext+L3 (`0x48`) / `0x032798` | **As-Built Configuration Block DE02 (15B)** — NVM Blk 281 (0x119) + Blk 279 status; RAM 0x82D8DC / staging 0x82DAE5 (flag 0x805EFA); DE02[13] selects AHB Rec 27/28/29 |
| 10 | `0xDE03` | 12 | 0x01, 0x03 (`0x5E`) | `0x033428` | Ext+L3 (`0x48`) / `0x032830` | **As-Built Configuration Block DE03 (12B)** — NVM Blk 276 (0x114) + Blk 279 status; RAM 0x82D8F3 / staging 0x82DAF4 (flag 0x805EFB) |
| 11 | `0xF109` | 3 | 0x01, 0x02, 0x03 (`0x7E`) | `0x033480` | — | **Bootloader Software Version (3B)** — BootNfo block 11 via 0x015B54/0x016114/0x016390 |
| 12 | `0xF110` | 24 | 0x01, 0x03 (`0x5E`) | `0x033508` | — | **On-line Diagnostic Database Reference Number** — ROM 0x0D9F65 ASCII "DS-F1FT-19H406-AE" (null-padded to 24B) |
| 13 | `0xF111` | 24 | 0x01, 0x02, 0x03 (`0x7E`) | `0x03355C` | — | **ECU Core Assembly Number (Hardware P/N)** — NVM Blk 204 (0x0CC, 15B formatted to 24B) |
| 14 | `0xF113` | 24 | 0x01, 0x03 (`0x5E`) | `0x0335F0` | — | **ECU Delivery Assembly Number** — BootNfo block 21 via 0x015B54/0x016390 (formatted XXXX-19XXXX-XX) |
| 15 | `0xF120` | 24 | 0x01, 0x03, Bit3 (`0xDE`) | `0x033738` | — | **ECU Software Assembly Number (NVM)** — NVM Blk 278 (0x116, 15B; ROM default "BM5T-14F397-BA") |
| 16 | `0xF124` | 24 | 0x01, 0x03 (`0x5E`) | `0x0337CC` | — | **ECU Calibration Data #1 Identification** — Flash Calibration BootNfo via NVM special Blk 0x2000 (0x902000, 116B) formatted XXXX-XXXXXX-XX |
| 17 | `0xF15F` | 10 | 0x01, 0x03 (`0x5E`) | `0x03778C` | — | **NOS / Diagnostic Specification ID (10B)** — ROM 0x0D6104 = 08 06 00 00 81 01 15 02 00 00 |
| 18 | `0xF162` | 1 | 0x02 (`0x2E`) | `0x0377B4` | — | **Software Download Specification Version** — ROM constant 0x04 |
| 19 | `0xF163` | 1 | 0x01, 0x03 (`0x5E`) | `0x0377CC` | — | **Diagnostic Specification Version** — ROM constant 0x03 |
| 20 | `0xF166` | 4 | 0x01, 0x03 (`0x5E`) | `0x0377E4` | — | **NOS / Generation Version (4B)** — ROM 0x0D610E = 11 05 06 00 |
| 21 | `0xF180` | 25 | 0x01, 0x02, 0x03 (`0x7E`) | `0x03393C` | — | **Boot Software Identification (25B)** — 0x01 + BootNfo block 11 formatted XXXX-XXXXXX-XX |
| 22 | `0xF188` | 24 | 0x01, 0x03 (`0x5E`) | `0x033A7C` | — | **Vehicle Manufacturer ECU Software Number** — BootNfo block 20 ("F1FT-14F397-AG") formatted to 24B |
| 23 | `0xF18C` | 16 | 0x01, 0x02, 0x03 (`0x7E`) | `0x033BB0` | — | **ECU Serial Number (16B)** — OTP/Manufacturing flash via 0x04CCE0(7, 0x30001000, 0) +10 |
| 24 | `0xFD00` | 50 | 0x01, 0x03 (`0x5E`) | `0x033C1C` | — | **Error/Event Internal Trace Buffer (50B)** — 0x086AD0(dst, 25 entries x 2B), padded 0xFFFF |
| 25 | `0xFD01` | 8 | 0x01, 0x03 (`0x5E`) | `0x033C9C` | — | **Internal Sensor/Supply Readings (8B)** — 0x084C7C (0x821838) & 0x084C74 (0x821830) * 10.0f |
| 26 | `0xFD02` | 12 | 0x01, 0x03 (`0x5E`) | `0x033D0C` | — | **AHB/LDW Operational Counters #1 (12B)** — RTE 0x0AF844 (RAM 0x82C8F0) + NVM Blk 34 (0x022); reset by Routine 0xF004 |
| 27 | `0xFD03` | 12 | 0x01, 0x03 (`0x5E`) | `0x033DDC` | — | **TSR/SR Operational Counters #2 (12B)** — RTE 0x0B2070 (RAM 0x82D32C) + NVM Blk 35 (0x023); reset by Routine 0xF005 |
| 28 | `0xFD04` | 12 | 0x01, 0x03 (`0x5E`) | `0x033E94` | — | **VDY/System Operational Counters #3 (12B)** — RTE 0x0AC8C4 (RAM 0x82C104) + NVM Blk 36 (0x024); reset by Routine 0xF006 |
| 29 | `0xFD05` | 20 | 0x01, 0x03 (`0x5E`) | `0x033F4C` | Ext+L3 (`0x48`) / `0x0328C8` | **Static Camera Mounting Geometry (20B)** — NVM Blks 40 (0x028) & 42 (0x02A): 3x f32 angles (deg, +/-5.0, stored rad) + 3x i16 pos (mm: X 0..2000, Y +/-200, Z 500..2000, stored m) |
| 30 | `0xFD06` | 16 | 0x01, 0x03 (`0x5E`) | `0x034110` | Ext+L3 (`0x48`) / `0x032B08` | **LDW Online Calibration Angles (16B)** — NVM Blk 62 (0x03E): 3x f32 angles (deg, +/-5.0, stored rad) + u32 status |
| 31 | `0xFD07` | 16 | 0x01, 0x03 (`0x5E`) | `0x0341BC` | Ext+L3 (`0x48`) / `0x032C68` | **AHBC Online Calibration Angles (16B)** — NVM Blk 78 (0x04E): 3x f32 angles (deg, +/-5.0, stored rad) + u32 status |
| 32 | `0xFD09` | 1 | 0x01, 0x03 (`0x5E`) | `0x034268` | — | **Reserved / Constant Zero (1B)** — Returns constant 0x00 |
| 33 | `0xFD0A` | 8 | 0x01, 0x03 (`0x5E`) | `0x034280` | — | **Reserved / Zeroed Buffer (8B)** — Returns 8 zero bytes via 0x0366E4 |
| 34 | `0xFD0B` | 8 | 0x01, 0x03 (`0x5E`) | `0x0342A4` | — | **VDY / Vehicle Dynamics Live State (8B)** — 0x0B4864 / 0x0B48B0 / 0x0B4920 scaled floats |
| 35 | `0xFD0C` | 3 | 0x02 (`0x2E`) | `0x034400` | — | **Programming Session Marker (3B)** — Programming-only (0x2E); returns 0xFF 0x00 0x00 |
| 36 | `0xFD0D` | 1 | 0x01, 0x03 (`0x5E`) | `0x034418` | — | **Camera Feature/Variant Flag A (1B)** — 0x0B3ED0 -> bit 0x80000 of 0x0A74AC -> 1 or 0 |
| 37 | `0xFD0E` | 1 | 0x01, 0x03 (`0x5E`) | `0x034458` | — | **Camera Feature/Variant Flag B (1B)** — 0x0B3ED0 -> status byte |
| 38 | `0xFD0F` | 2 | 0x01, 0x03 (`0x5E`) | `0x034488` | — | **Camera Alignment Validity & Status (2B)** — 0x0AD110 (CALI) + NVM Blk 79 (0x04F) |
| 39 | `0xFD11` | 4 | 0x01, 0x02, 0x03 (`0x7E`) | `0x034518` | — | **ECU Flash / Boot Flags (4B)** — NVM Blks 201 (0x0C9, 1B) & 202 (0x0CA, 1B) + 2 zero bytes |
| 40 | `0xFD13` | 3 | 0x01, 0x02, 0x03 (`0x7E`) | `0x034594` | — | **Host Software Internal Version (3B)** — ROM 0x0D4700 via 0x016390 |
| 41 | `0xFD14` | 3 | 0x01, 0x02, 0x03 (`0x7E`) | `0x0345EC` | — | **DSP / Delivery Software Version (3B)** — BootNfo block 21 via 0x015B54/0x016114/0x016390 |
| 42 | `0xFD15` | 8 | 0x01, 0x03 (`0x5E`) | `0x03467C` | — | **Vehicle Speed / Yaw / Wheel Dynamics (8B)** — 0x0B493C / 0x0B4638 / 0x0B466C scaled by 1000.0f (0x447A0000) |
| 43 | `0xFD16` | 21 | 0x01, 0x03 (`0x5E`) | `0x0347F0` | — | **Extended Online Alignment Data (21B)** — NVM Blk 79 (0x04F): 4x u16 + flags/counters |
| 44 | `0xFD17` | 12 | 0x01, 0x03 (`0x5E`) | `0x0348E8` | — | **Lane Detection Live Output A (12B)** — RTE 0x0B16A8 -> RAM 0x82CFF8 (24B struct) |
| 45 | `0xFD18` | 12 | 0x01, 0x03 (`0x5E`) | `0x0349AC` | — | **Lane Detection Live Output B (12B)** — RTE 0x0B16D0 -> RAM 0x82D010 (24B struct) |
| 46 | `0xFD19` | 10 | 0x01, 0x03 (`0x5E`) | `0x034A70` | — | **Lane Detection Live Output C (10B)** — RTE 0x0B16F8 -> RAM 0x82D028 (24B struct) |
| 47 | `0xFD1A` | 12 | 0x01, 0x03 (`0x5E`) | `0x034B18` | — | **AHB / Headlight Live Output (12B)** — RTE 0x0B0638 -> RAM 0x82CAEC (12B struct) |
| 48 | `0xFD1B` | 8 | 0x01, 0x03 (`0x5E`) | `0x034BDC` | — | **Lane Assist Controller Output (8B)** — RTE 0x0ADCFC -> RAM 0x82C6C0 (8B struct) |
| 49 | `0xFD1C` | 4 | 0x01, 0x03 (`0x5E`) | `0x034C68` | — | **Navigation / TSR Input Status (4B)** — RTE 0x0B22D0 -> RAM 0x82D2B0 (+0x10..+0x70) |
| 50 | `0xFD1D` | 4 | 0x01, 0x03 (`0x5E`) | `0x034D00` | — | **AHB / System Status Word (4B)** — RTE 0x0B05E4 -> RAM 0x82CAF8 (4B) |
| 51 | `0xFD1E` | 20 | 0x01, 0x03 (`0x5E`) | `0x034D5C` | — | **CAN RX Timeout Flag Bank 0 (20B)** — Direct RAM copy 0x80794C..0x80795F (9x u16 CAN timeout DEM flags) |
| 52 | `0xFD1F` | 20 | 0x01, 0x03 (`0x5E`) | `0x034D84` | — | **CAN RX Status/Flag Bank 1 (20B)** — Direct RAM copy 0x807960..0x807973 |
| 53 | `0xFD20` | 20 | 0x01, 0x03 (`0x5E`) | `0x034DAC` | — | **CAN RX Flag Bank 2 (20B)** — Direct RAM copy 0x807974..0x807987 |
| 54 | `0xFD21` | 6 | 0x01, 0x02, 0x03, Bit3 (`0xFE`) | `0x034DD4` | — | **Optical Intrinsic Factory Parameters (6B)** — OTP/Manufacturing flash via 0x04CCE0(7, 0x30000000, 0), 3x scaled u16 (*0.001f) |
| 55 | `0xFD22` | 12 | 0x01, 0x02, 0x03, Bit3 (`0xFE`) | `0x034F2C` | — | **Firmware CRC32 Fingerprints (12B)** — 3x u32 CRC: AG Host BootNfo(20) + Cal Flash Blk 0x2000 + DSP BE CRC @ 0x808F98 |
| 56 | `0xFD23` | 16 | 0x01, 0x03 (`0x5E`) | `0x037808` | — | **System Runtime/Diagnostic Counters (16B)** — 8x u16 from RAM 0x804140..0x80414E via 0x035134..0x03516C |
| 57 | `0xFD24` | 40 | 0x01, 0x02, 0x03, Bit3 (`0xFE`) | `0x035010` | — | **Active DEM Internal Event Table (40B)** — 20x u16 internal DEM event IDs via 0x02B14C/0x02B164 (filters 0x0C08/0x0C09) |
| WO | `0xFD08` | 2 | Write-Only | — | Ext+L3 (`0x48`) / `0x032DC8` | **Write-Only Mode/Flag Control (2B)** — Write-only (0x32DC8): validates 2 bytes each in {0, 1}, else NRC 0x12 |

---

## 3. Complete RoutineControl (`0x31`) Table `[VERIFIED]`

Dispatcher `0x000379C8` looks up the 16-bit Routine ID in `0x000DA800` (19 entries via `0x00037AB8`), validates RID-level state in `0x000DA5D8` (19 × 8 B), maps subfunction (`01`→col 0, `02`→col 1, `03`→col 2 via `0x000DA89F`) through `0x000DA8A3` (19 × 3 B; `0x17` = unsupported → NRC `0x12`), and invokes one of **23 operation descriptors** at `0x000DA670` (16 B each).

| # | RID | RID Sessions (Mask) | Start (`0x01`) | Stop (`0x02`) | Results (`0x03`) | Purpose, Parameters & Verified Behavior |
|---:|---|---|---|---|---|---|
| 0 | `0x0202` | 0x03 (`0x4E`) | `0x035174` (var) | `0x035210` (var) | `0x035264` (exact=3) | **On-Demand Self-Test** — Start: var<4096B (calls DEM 0x2B2B8/0x2FB30, sets 0x804198/9F/A0/A1); Stop: sets abort; Results: 0B in, returns status @0x804196 + DTC list @0x808DD6 |
| 1 | `0x0301` | 0x02 (`0x2E`) | `0x035424` (var) | — | — | **SBL / Flash Download Prep Stub #1** — Prog-only APP stub: accepts len<4096 & b0<0xFF -> returns 1B 0xFF (real routine in SBL) |
| 2 | `0x0304` | 0x02 (`0x2E`) | `0x03546C` (var) | — | — | **SBL / Flash Download Prep Stub #2** — Prog-only APP stub: accepts len<4096 & b0<0xFF -> returns 1B 0xFF (real routine in SBL) |
| 3 | `0x201B` | 0x01, 0x03 (`0x5E`) | `0x0354B4` (var) | — | — | **Diagnostic Active Command / Check Stub** — 2B in (must be 00 00, else NRC 0x31), returns 3B: 10 00 00 |
| 4 | `0x204E` | 0x03 (`0x4E`) | `0x035514` (var) | — | `0x0356E4` (exact=3) | **Dynamic Camera Alignment / Calibration** — Start: 21B in (target/vehicle params <=1000, sets 0x8041A8 via 0x38644, calls 0xACFE4/ACE94/ACE20); Results: 0B in -> returns alignment status/error bitmask via 0xAD018 |
| 5 | `0x204F` | 0x03 (`0x4E`) | `0x03596C` (var) | — | — | **Reset Camera Alignment** — 0B in; sets bit 0x40 in 0x8041A8 via 0x38644 -> returns 1B 0x10 |
| 6 | `0x2050` | 0x03 (`0x4E`) | `0x035CA8` (var) | — | — | **Commit / Save Camera Calibration** — 8B in; calls 0x38630/0x38668/0x38644(0x40)/0xACE94, checks 0x8041A6 -> returns status |
| 7 | `0xDC00` | 0x03 (`0x4E`) | `0x035D88` (var) | — | — | **Camera / Alignment Mode Control** — 1B in: 0x00 -> 0x38644(0x10), 0x01 -> 0x38644(0x20), else NRC 0x12 -> returns 1B 0x10 |
| 8 | `0xDC01` | 0x03 (`0x4E`) | `0x035DE0` (var) | — | — | **Hardware Subsystem Self-Test Bitmask** — 1B bitmask in: runs 0x7C788/0x7C804/0xA3C30/0x3B08C/0x7CB08/0x45B4C per bit -> returns 2B [0x10, result_mask] |
| 9 | `0xF002` | 0x03 (`0x4E`) | `0x035ED4` (var) | — | — | **Reset Internal Trace / Error Log (FD00)** — Calls 0x86A44 + 0x86A74 (clears FD00 buffer) |
| 10 | `0xF003` | 0x03 (`0x4E`) | `0x035F20` (var) | — | — | **Reset Camera / Alignment Runtime State** — Calls 0x12FA4 |
| 11 | `0xF004` | 0x03 (`0x4E`) | `0x035F5C` (var) | — | — | **Reset FD02 Operational Counters (Blk 34)** — Checks RTE 0xAF844 -> calls 0x1539C -> returns 1B 0x10 (OK) or 0x11 (fail) |
| 12 | `0xF005` | 0x03 (`0x4E`) | `0x035FFC` (var) | — | — | **Reset FD03 Operational Counters (Blk 35)** — Checks RTE 0xB2070 -> calls 0x1539C -> returns 1B 0x10 (OK) or 0x11 (fail) |
| 13 | `0xF006` | 0x03 (`0x4E`) | `0x036084` (var) | — | — | **Reset FD04 Operational Counters (Blk 36)** — Checks RTE 0xAC8C4 -> calls 0x1539C(1) -> returns 1B 0x10 (OK) or 0x11 (fail) |
| 14 | `0xF007` | 0x03 (`0x4E`) | `0x03610C` (var) | — | — | **Diagnostic No-Op Stub** — 0B in -> returns 1B 0x10 (NRC 0x13 if len != 0) |
| 15 | `0xF008` | 0x03 (`0x4E`) | `0x03613C` (var) | — | `0x036370` (exact=3) | **EOL Static Target Camera Calibration** — Start: 13B in (calls 0xACF14/0xACE20/0xACFE4/0x38644(2)); Results: 0B in -> returns EOL calibration status & error code via 0xAD018 |
| 16 | `0xF009` | 0x03 (`0x4E`) | `0x0359C0` (var) | — | — | **EOL Calibration Commit & NVM Write** — 8B in; calls 0xACE94 + NVM Write 0x8A1DC (Blks 284/285) + 0x38644(0x40) |
| 17 | `0xFF00` | 0x02 (`0x2E`) | `0x036574` (var) | — | — | **Erase Memory (Bootloader/SBL Stub)** — Prog-only APP stub: accepts len<4096 & b0<0xFF -> returns 1B 0xFF (real routine in SBL) |
| 18 | `0xFF01` | 0x02 (`0x2E`) | `0x0365D4` (var) | — | — | **Check Programming Dependencies (SBL Stub)** — Prog-only APP stub: accepts len<4096 & b0<0xFF -> returns 1B 0xFF (real routine in SBL) |

---

## 4. Complete DTC / DEM Event Table `[VERIFIED]`

### 4.1 Continental DEM / FIM Event-to-DTC Architecture

Disassembly evidence: `0x0002C548..0x0002D0B0` and `0x00038B34..0x00038D50`.

- **Event ID Encoding (16-bit):** `group = event_id >> 9` (`0..106`, indexing `0x000D6574[group]`), `sub = event_id & 0x1FF`. Each event descriptor is **10 bytes** at `0x000D6574[group] + sub * 10`:
  - `+0x00 (u8)`: event type/flags (`0x02` = standard, `0x03` = severe/internal)
  - `+0x02 (u16)`: **DTC table index** (`0..43` into `0x000D97A4`; `0x03FF` = unmapped/internal only)
  - `+0x04 (u8)`: debounce fail step/threshold (`b4`, e.g., `0x0A`, `0x02`, `0xFF` immediate)
  - `+0x05 (u8)`: debounce pass/heal step (`b5`, e.g., `0x01`, `0x02`, `0x04`, `0x80`)
  - `+0x08 (u16)`: internal DEM RAM event slot index (`0..343+`)
- **DTC Table (`0x000D97A4`, 44 entries × 6 B):** `[u16 dtc_hi16, u8 ftb, u8 0xFF, u16 prop_idx]`.
  - Slots `0..11`: `dtc_hi16 = 0x0000` (**internal-only DEM buckets**, not reported as external 3-byte UDS DTCs; includes **camera blockage `0x1E1C..0x1E1E`** in slots `5..7` and DSP/power monitors in slots `4, 8..11`).
  - Slots `12..43`: **32 external Ford/UDS 3-byte DTCs** (status availability mask **`0xCA`** @ `0x00038C70`).
- **DTC Property Table (`0x000D98AC`, 12 B/entry):** `+0x01` = aging counter threshold (`0x28` = **40 cycles** for standard CAN/camera DTCs; `0x00` for immediate/config DTCs `U2100/U2101/U1000/B115E`), `+0x02` = priority/class, `+0x04` = enable condition mask, `+0x0A` = debounce config nibbles (`0x0002C6A4`, `0x0002C718`).
- **Event Setter API:** **`0x0002CD04(r4=event_id, r5=status)`** (`r5 = 0` PASSED, `r5 = 1` FAILED) — **263 total call sites** across `F1FT-14F397-AG` (246 static immediate event IDs + 17 table/dynamic callers including CAN RX monitors `0x024560` / `0x0245D0`).

### 4.2 Complete 44-Slot DTC & Internal Event Mapping (`0x000D97A4`) `[VERIFIED]`

| Idx | UDS DTC | Raw 3B | Aging | Prop Raw (12B) | Mapped Internal Event IDs & Verified Setter Call Sites | Description |
|---:|---|---|---:|---|---|---|
| 0 | `INTERNAL_ONLY` | `000000` | 0 | `0000000000FF000000001264` | **862 events:** `0x0001`, `0x0002`, `0x0003`, `0x0004`, `0x0005`, `0x0006`, `0x0007`, `0x0008`, `0x0009`, `0x000A`, `0x000B`, `0x000C`, `0x000D`, `0x000E`, `0x000F`, `0x0010`, `0x0011`, `0x0012`, `0x0013`, `0x0014`, `0x0015`, `0x0016`, `0x0017`, `0x0018`, `0x0019`, `0x001A`, `0x001C`, `0x001D`, `0x001E`, `0x001F`, `0x0020`, `0x0021`, `0x0022`, `0x0200`, `0x0201`, `0x0207`, `0x0208`, `0x0209`, `0x020A`, `0x020C`, `0x020E`, `0x0215`, `0x0241`, `0x0242`, `0x0243`, `0x0244`, `0x0246`, `0x0248`, `0x0249`, `0x024A`, `0x024B`, `0x024C`, `0x024D`, `0x024E`, `0x024F`, `0x0250`, `0x0251`, `0x0252`, `0x0254`, `0x0255`, `0x0256`, `0x0257`, `0x0258`, `0x0259`, `0x025A`, `0x025B`, `0x025C`, `0x025D`, `0x025E`, `0x025F`, `0x0260`, `0x0261`, `0x0262`, `0x0267`, `0x0269`, `0x026A`, `0x026B`, `0x026C`, `0x026F`, `0x0270`, `0x0271`, `0x0272`, `0x0273`, `0x0274`, `0x0275`, `0x0276`, `0x0277`, `0x0278`, `0x0279`, `0x027A`, `0x027B`, `0x027C`, `0x027E`, `0x027F`, `0x0280`, `0x0281`, `0x0282`, `0x0285`, `0x0286`, `0x0287`, `0x0288`, `0x0289`, `0x028A`, `0x028B`, `0x028C`, `0x02B7`, `0x02B8`, `0x02B9`, `0x02BA`, `0x02BD`, `0x02BE`, `0x02BF`, `0x02C0`, `0x02C1`, `0x02C2`, `0x02C3`, `0x02C4`, `0x02C5`, `0x02C6`, `0x02C7`, `0x02C8`, `0x02C9`, `0x02CA`, `0x02CB`, `0x02CC`, `0x02CD`, `0x02CE`, `0x02CF`, `0x02D0`, `0x02D1`, `0x02D2`, `0x02D3`, `0x02D4`, `0x02D5`, `0x02D6`, `0x02D7`, `0x02D8`, `0x02D9`, `0x02DA`, `0x02DB`, `0x02DC`, `0x02DD`, `0x02DE`, `0x02DF`, `0x02E0`, `0x02E1`, `0x02E2`, `0x02E3`, `0x02E4`, `0x02E5`, `0x02E6`, `0x02E7`, `0x02E8`, `0x02E9`, `0x02EA`, `0x02EB`, `0x02EC`, `0x02ED`, `0x02EE`, `0x02EF`, `0x02F6`, `0x02F7`, `0x02F8`, `0x02F9`, `0x02FA`, `0x02FB`, `0x02FC`, `0x02FD`, `0x02FE`, `0x02FF`, `0x0300`, `0x0301`, `0x0302`, `0x0303`, `0x0304`, `0x0305`, `0x0306`, `0x0307`, `0x0308`, `0x0309`, `0x030A`, `0x030B`, `0x030C`, `0x030D`, `0x030E`, `0x030F`, `0x0310`, `0x0311`, `0x0312`, `0x0313`, `0x0314`, `0x0315`, `0x0316`, `0x0317`, `0x0318`, `0x0319`, `0x031A`, `0x031B`, `0x031C`, `0x031D`, `0x031E`, `0x031F`, `0x0320`, `0x0321`, `0x0322`, `0x0323`, `0x0324`, `0x0325`, `0x0326`, `0x0327`, `0x0328`, `0x0329`, `0x032A`, `0x032B`, `0x032C`, `0x032D`, `0x032E`, `0x032F`, `0x0330`, `0x0331`, `0x0332`, `0x0333`, `0x0334`, `0x0335`, `0x0336`, `0x0337`, `0x0338`, `0x0339`, `0x033A`, `0x033B`, `0x033C`, `0x033D`, `0x033E`, `0x033F`, `0x0340`, `0x0341`, `0x0342`, `0x0343`, `0x0344`, `0x0345`, `0x0346`, `0x0347`, `0x0348`, `0x0349`, `0x034A`, `0x034B`, `0x034C`, `0x034D`, `0x034E`, `0x034F`, `0x0350`, `0x0351`, `0x0352`, `0x0353`, `0x0354`, `0x0355`, `0x0356`, `0x0357`, `0x0358`, `0x0359`, `0x035A`, `0x035B`, `0x035C`, `0x035D`, `0x035E`, `0x035F`, `0x0360`, `0x0361`, `0x0362`, `0x0364`, `0x0365`, `0x0366`, `0x0367`, `0x0369`, `0x036A`, `0x036B`, `0x036C`, `0x036D`, `0x036E`, `0x036F`, `0x0370`, `0x0371`, `0x0372`, `0x0373`, `0x0374`, `0x0376`, `0x0377`, `0x0378`, `0x0379`, `0x037A`, `0x037B`, `0x037C`, `0x037D`, `0x037E`, `0x037F`, `0x0380`, `0x0381`, `0x0385`, `0x0386`, `0x0387`, `0x0388`, `0x0389`, `0x038A`, `0x038B`, `0x038C`, `0x038D`, `0x038E`, `0x038F`, `0x0390`, `0x0391`, `0x0392`, `0x0393`, `0x0394`, `0x0395`, `0x0396`, `0x0397`, `0x039B`, `0x039C`, `0x039D`, `0x039E`, `0x039F`, `0x03A0`, `0x03A1`, `0x03A2`, `0x03A3`, `0x03A4`, `0x03A5`, `0x03A6`, `0x03A7`, `0x03A8`, `0x03A9`, `0x03AA`, `0x03AB`, `0x03AC`, `0x03AD`, `0x03AE`, `0x03AF`, `0x03B0`, `0x03B1`, `0x03B2`, `0x03B3`, `0x03B4`, `0x03B5`, `0x03B6`, `0x03B7`, `0x03B8`, `0x03BA`, `0x03BB`, `0x03BC`, `0x03BD`, `0x03BE`, `0x03BF`, `0x0400`, `0x0401`, `0x0402`, `0x0600`, `0x0601`, `0x0602`, `0x0604`, `0x0605`, `0x0607`, `0x0608`, `0x060B`, `0x060C`, `0x060D`, `0x060E`, `0x0C00`, `0x0C01`, `0x0C03`, `0x0C05`, `0x0C06`, `0x0C07`, `0x0C14`, `0x0C15`, `0x0C16`, `0x0C17`, `0x0C18`, `0x0C19`, `0x0C1A`, `0x0C1B`, `0x0C1C`, `0x0C1D`, `0x0C76`, `0x0C77`, `0x0C79`, `0x0C7A`, `0x0C7B`, `0x0C7C`, `0x0C7D`, `0x0C7E`, `0x0C7F`, `0x0C80`, `0x0C81`, `0x0C82`, `0x0C83`, `0x0C84`, `0x0C85`, `0x0C86`, `0x0C87`, `0x0C88`, `0x0C89`, `0x0C8A`, `0x0C8B`, `0x0C8C`, `0x0C8D`, `0x0C8E`, `0x0C8F`, `0x0C92`, `0x0C93`, `0x0C94`, `0x0C95`, `0x0C96`, `0x0C97`, `0x0C98`, `0x0C9C`, `0x0C9D`, `0x0C9E`, `0x0C9F`, `0x0E02`, `0x1000`, `0x1001`, `0x1002`, `0x1003`, `0x1004`, `0x1200`, `0x1201`, `0x1202`, `0x1203`, `0x1204`, `0x1205`, `0x1206`, `0x1207`, `0x1208`, `0x1209`, `0x120A`, `0x120B`, `0x120C`, `0x120D`, `0x120E`, `0x120F`, `0x1210`, `0x1211`, `0x1212`, `0x1213`, `0x1214`, `0x1405`, `0x1406`, `0x1407`, `0x1408`, `0x1409`, `0x140A`, `0x140B`, `0x140C`, `0x140D`, `0x140E`, `0x140F`, `0x1410`, `0x1411`, `0x1412`, `0x1413`, `0x1414`, `0x1415`, `0x1416`, `0x141C`, `0x141D`, `0x141E`, `0x141F`, `0x1420`, `0x1421`, `0x1422`, `0x1446`, `0x1600`, `0x1601`, `0x1603`, `0x1604`, `0x1605`, `0x1606`, `0x1607`, `0x1608`, `0x1609`, `0x160A`, `0x160B`, `0x160C`, `0x160D`, `0x160E`, `0x160F`, `0x1E00`, `0x1E01`, `0x1E02`, `0x1E03`, `0x1E04`, `0x1E05`, `0x1E08`, `0x1E09`, `0x1E0A`, `0x1E0B`, `0x1E0C`, `0x1E0D`, `0x1E0E`, `0x1E0F`, `0x1E10`, `0x1E11`, `0x1E12`, `0x1E13`, `0x1E14`, `0x1E15`, `0x1E16`, `0x1E17`, `0x1E18`, `0x1E19`, `0x1E1A`, `0x1E1B`, `0x1E1F`, `0x1E20`, `0x1E21`, `0x1E22`, `0x1E23`, `0x1E24`, `0x1E25`, `0x1E26`, `0x1E27`, `0x1E28`, `0x1E29`, `0x1E2A`, `0x1E2B`, `0x1E2C`, `0x1E2D`, `0x1E2E`, `0x1E2F`, `0x1E30`, `0x1E32`, `0x1E33`, `0x1E34`, `0x1E35`, `0x1E36`, `0x1E37`, `0x1E38`, `0x1E39`, `0x1E3A`, `0x1E3B`, `0x1E3C`, `0x1E3D`, `0x1E3E`, `0x1E3F`, `0x1E40`, `0x1E41`, `0x1E42`, `0x1E43`, `0x1E44`, `0x2603`, `0x2604`, `0x2E06`, `0x3000`, `0x3001`, `0x3002`, `0x3003`, `0x3004`, `0x3005`, `0x3006`, `0x3007`, `0x3008`, `0x3009`, `0x3409`, `0x8600`, `0x8601`, `0x8602`, `0x8603`, `0x8604`, `0x8605`, `0x8606`, `0x8802`, `0x8803`, `0x8804`, `0x8805`, `0x8806`, `0x8807`, `0x8808`, `0x8809`, `0x880A`, `0x880B`, `0x880C`, `0x880E`, `0x880F`, `0x8810`, `0x8811`, `0x8812`, `0x8813`, `0x8814`, `0x8815`, `0x8816`, `0x8817`, `0x8818`, `0x8819`, `0x881A`, `0x881B`, `0x881C`, `0x881D`, `0x881E`, `0x881F`, `0x8820`, `0x8821`, `0x8822`, `0x8823`, `0x8824`, `0x8825`, `0x8826`, `0x8827`, `0x8828`, `0x8829`, `0x882A`, `0x882B`, `0x882C`, `0x882D`, `0x882E`, `0x882F`, `0x8830`, `0x8831`, `0x8832`, `0x8833`, `0x8834`, `0x8835`, `0x8836`, `0x8837`, `0x8838`, `0x8839`, `0x883A`, `0x883B`, `0x883C`, `0x883D`, `0x883E`, `0x883F`, `0x8840`, `0x8841`, `0x8842`, `0x8843`, `0x8844`, `0x8845`, `0x8846`, `0x8847`, `0x8848`, `0x8849`, `0x884A`, `0x884B`, `0x884C`, `0x884D`, `0x884E`, `0x884F`, `0x8850`, `0x8851`, `0x8852`, `0x8853`, `0x8854`, `0x8855`, `0x8856`, `0x8857`, `0x8858`, `0x8859`, `0x885A`, `0x885B`, `0x885C`, `0x885D`, `0x885E`, `0x885F`, `0x8860`, `0x8861`, `0x8862`, `0x8863`, `0x8864`, `0x8865`, `0x8866`, `0x8867`, `0x8868`, `0x8869`, `0x886A`, `0x886B`, `0x886C`, `0x886D`, `0x886E`, `0x886F`, `0x8870`, `0x8871`, `0x8872`, `0x8873`, `0x8874`, `0x8875`, `0x8876`, `0x8877`, `0x8878`, `0x8879`, `0x887A`, `0x887B`, `0x887C`, `0x887D`, `0x887E`, `0x887F`, `0x8880`, `0x8881`, `0x8C00`, `0x8C01`, `0x8C02`, `0x8C03`, `0x8C04`, `0x8C05`, `0x8C06`, `0x8C07`, `0x8C08`, `0x8C09`, `0x8C0A`, `0x8C0B`, `0x8C0C`, `0x8C0D`, `0x8C0E`, `0x8C0F`, `0x8C10`, `0x8C11`, `0x8C12`, `0x8C13`, `0x8C14`, `0x8E00`, `0x8E01`, `0x8E02`, `0x8E03`, `0x8E04`, `0x8E05`, `0x8E06`, `0x8E07`, `0x8E08`, `0x8E09`, `0x8E0A`, `0x8E0B`, `0x8E12`, `0x9A00`, `0x9A01`, `0x9A02`, `0x9C00`, `0x9C01`, `0x9C02`, `0x9C03`, `0x9C04`, `0x9C05`, `0x9C06`, `0x9C07`, `0x9C08`, `0x9C09`, `0x9C0A`, `0x9C0B`, `0x9C0C`, `0x9C0D`, `0x9C0E`, `0x9C0F`, `0x9C10`, `0x9C11`, `0x9C12`, `0x9C13`, `0x9C14`, `0x9C15`, `0x9C16`, `0x9C17`, `0x9C18`, `0x9C19`, `0x9C1A`, `0x9C1B`, `0x9C1C`, `0x9C1D`, `0x9C1E`, `0x9C1F`, `0x9C20`, `0x9C21`, `0x9C22`, `0x9C23`, `0x9C24`, `0x9C25`, `0x9C26`, `0x9C27`, `0x9C28`, `0x9C29`, `0x9C2A`, `0x9C2B`, `0x9C2C`, `0x9C2D`, `0x9C2E`, `0x9C2F`, `0x9C30`, `0x9C31`, `0x9C32`, `0x9C33`, `0x9C34`, `0x9C35`, `0x9C36`, `0x9C37`, `0x9C38`, `0x9C39`, `0x9C3A`, `0x9C3B`, `0x9C3C`, `0x9C3D`, `0x9C3E`, `0x9C3F`, `0x9C40`, `0x9C41`, `0x9C42`, `0x9C43`, `0x9C44`, `0x9C45`, `0x9C46`, `0x9C47`, `0x9C48`, `0x9C49`, `0x9C4A`, `0x9C4B`, `0x9C4C`, `0x9C4D`, `0x9C4E`, `0x9C4F`, `0x9C50`, `0x9C51`, `0x9C52`, `0x9C53`, `0x9C54`, `0x9C55`, `0x9C56`, `0x9C57`, `0x9C58`, `0x9C59`, `0x9C5A`, `0x9C5B`, `0x9C5C`, `0x9C5D`, `0x9C5E`, `0x9C5F`, `0x9C60`, `0x9C61`, `0x9C62`, `0x9C63`, `0x9C64`, `0x9C65`, `0x9C66`, `0x9C67`, `0x9C68`, `0x9C69`, `0x9C6A`, `0x9C6B`, `0x9C6C`, `0x9C6D`, `0x9C6E`, `0x9C6F`, `0x9C70`, `0x9C71`, `0x9C72`, `0x9C73`, `0x9C74`, `0x9C75`, `0x9C76`, `0x9C77`, `0x9C78`, `0x9C79`, `0x9C7A`, `0x9C7B`, `0x9C7C`, `0x9C7D`, `0x9C7E`, `0x9C7F` | Internal DEM/FIM event bucket (no external UDS DTC) |
| 1 | `INTERNAL_ONLY` | `000000` | 0 | `0000040000FF0000000030A0` | `0x141B` | Internal DEM/FIM event bucket (no external UDS DTC) |
| 2 | `INTERNAL_ONLY` | `000000` | 0 | `0000040000FF00000000A080` | `0x0C02` (0x0A7488, 0x0ABCF8); `0x0C13`; `0x8800`; `0x8801`; `0x880D` | Internal DEM/FIM event bucket (no external UDS DTC) |
| 3 | `INTERNAL_ONLY` | `000000` | 0 | `0000040000FF000000009070` | `0x0C08`; `0x0C09`; `0x0C0A`; `0x0C0B`; `0x0C0C`; `0x0C0D`; `0x0C0E`; `0x0C0F`; `0x0C10`; `0x0C11` | Internal DEM/FIM event bucket (no external UDS DTC) |
| 4 | `INTERNAL_ONLY` | `000000` | 0 | `00000000F7FF7F8000001264` | `0x2E00` (0x015960, 0x0159AC, 0x0159F8 (+2)) | Internal DEM/FIM event bucket (no external UDS DTC) |
| 5 | `INTERNAL_ONLY` | `000000` | 0 | `0000000000FF7F8000001264` | `0x1E1C` (0x01291C) | Internal DEM/FIM event bucket (no external UDS DTC) |
| 6 | `INTERNAL_ONLY` | `000000` | 0 | `0000000000FF7F8000001264` | `0x1E1D` (0x012934) | Internal DEM/FIM event bucket (no external UDS DTC) |
| 7 | `INTERNAL_ONLY` | `000000` | 0 | `0000000000FF7F8000001264` | `0x1E1E` (0x012904) | Internal DEM/FIM event bucket (no external UDS DTC) |
| 8 | `INTERNAL_ONLY` | `000000` | 0 | `0000040000FF7F8000004010` | `0x1402`; `0x1403` | Internal DEM/FIM event bucket (no external UDS DTC) |
| 9 | `INTERNAL_ONLY` | `000000` | 40 | `0028050000FF7F8000009070` | `0x0C26`; `0x0C27`; `0x0C28`; `0x0C29`; `0x0C2A`; `0x0C2B` | Internal DEM/FIM event bucket (no external UDS DTC) |
| 10 | `INTERNAL_ONLY` | `000000` | 40 | `00280100EFFF7F8000001264` | `0x1400` (0x084B90, 0x084BAC); `0x1401` (0x084B68, 0x084B84, 0x084BA0) | Internal DEM/FIM event bucket (no external UDS DTC) |
| 11 | `INTERNAL_ONLY` | `000000` | 40 | `00280100E7FF7F8000001264` | `0x143A` (0x0A87E4, 0x0A8810) | Internal DEM/FIM event bucket (no external UDS DTC) |
| 12 | `B1304-82` | `930482` | 40 | `00280100C0FF7F8000001264` | `0x0240` | Electronic Power Assisted Steering / Steering Alive Counter Incorrect |
| 13 | `B1385-67` | `938567` | 40 | `00280100C1FF7F8000001264` | `0x02B4` (0x0457E8, 0x0457F8) | Ignition / Power Supply Signal Incorrect After Event |
| 14 | `U3000-00` | `F00000` | 40 | `00280100EFFF7F8000001264` | **48 events:** `0x0403`, `0x0603`, `0x0606`, `0x0609`, `0x060A`, `0x0E0E`, `0x1215`, `0x1216`, `0x1423`, `0x1424`, `0x1425`, `0x1426`, `0x1427`, `0x1428`, `0x1429`, `0x142A`, `0x142B`, `0x142C`, `0x142D`, `0x142E`, `0x142F`, `0x1430`, `0x1431`, `0x1432`, `0x1433`, `0x1434`, `0x1435`, `0x1436`, `0x1437`, `0x1438`, `0x1439`, `0x1E06`, `0x1E07`, `0x1E31`, `0x1E4D`, `0x2600`, `0x2601`, `0x2605`, `0x2606`, `0x2609`, `0x2E02`, `0x2E03`, `0x2E04`, `0x2E05`, `0x8E0C`, `0x8E0D`, `0x8E10`, `0x8E11` | Control Module Internal Failure (48 internal HW/DSP/Imager/NVM/SW events) |
| 15 | `C1001-78` | `500178` | 40 | `00280100E7FF7F8000001264` | `0x0CA0` (0x0A82C0, 0x0A82D0); `0x1602` | Vision System Camera - Alignment or Adjustment Incorrect |
| 16 | `U0001-88` | `C00188` | 40 | `00280100E7FF7F8000001264` | `0x020B` (0x0255B0, 0x0255D4) | High Speed CAN Communication Bus - Bus Off |
| 17 | `U0100-82` | `C10082` | 40 | `0028010000FF7F8000001264` | `0x020F` (0x0245D0(via_0xD488C[0]_flag_0x80794C)) | Lost Communication With ECM/PCM A - Alive/Sequence Counter |
| 18 | `U0121-00` | `C12100` | 40 | `00280100E7FF7F8000001264` | `0x0218` (0x0245D0(via_0xD488C[1]_flag_0x80794E)) | Lost Communication With ABS |
| 19 | `U0121-82` | `C12182` | 40 | `0028010000FF7F8000001264` | `0x0217` (0x0245D0(via_0xD488C[2]_flag_0x807950)) | Lost Communication With ABS - Alive/Sequence Counter |
| 20 | `U0126-00` | `C12600` | 40 | `00280100E7FF7F8000001264` | `0x0221` (0x0245D0(via_0xD488C[3]_flag_0x807952)) | Lost Communication With Steering Angle Sensor Module (SASM) |
| 21 | `U0131-87` | `C13187` | 40 | `00280100C1FF7F8000001264` | `0x0222` (0x0245D0(via_0xD488C[4]_flag_0x807954)) | Lost Communication With Power Steering Control Module (PSCM) - Missing Message |
| 22 | `U0140-00` | `C14000` | 40 | `00280100E7FF7F8000001264` | `0x0223` (0x0245D0(via_0xD488C[5]_flag_0x807956)) | Lost Communication With Body Control Module (BCM) |
| 23 | `U0140-82` | `C14082` | 40 | `0028010000FF7F8000001264` | `0x023F` (0x0245D0(via_0xD488C[6]_flag_0x807958)) | Lost Communication With BCM - Alive/Sequence Counter |
| 24 | `U0151-00` | `C15100` | 40 | `00280100E7FF7F8000001264` | `0x022A` (0x0245D0(via_0xD488C[7]_flag_0x80795A)) | Lost Communication With Restraints Control Module (RCM) |
| 25 | `U0401-81` | `C40181` | 40 | `0028010000FF028000001264` | `0x028D` (0x024560(via_0xD489E[0]_flag_0x807988)) | Invalid Data Received From ECM/PCM A |
| 26 | `U0402-81` | `C40281` | 40 | `0028010000FF028000001264` | `0x02B5` (0x024560(via_0xD489E[1]_flag_0x80798A)) | Invalid Data Received From TCM |
| 27 | `U0415-00` | `C41500` | 40 | `00280100E7FF028000001264` | `0x028E` (0x024560(via_0xD489E[10]_flag_0x80799C)) | Invalid Data Received From ABS |
| 28 | `U0423-00` | `C42300` | 40 | `00280100E7FF028000001264` | `0x0298` (0x024560(via_0xD489E[4]_flag_0x807990)) | Invalid Data Received From Instrument Panel Cluster (IPC) |
| 29 | `U0423-81` | `C42381` | 40 | `0028010000FF028000001264` | `0x0299` (0x024560(via_0xD489E[5]_flag_0x807992)) | Invalid Data Received From IPC - Invalid Serial Data |
| 30 | `U0428-00` | `C42800` | 40 | `00280100E7FF028000001264` | `0x029A` (0x024560(via_0xD489E[6]_flag_0x807994)) | Invalid Data Received From SASM |
| 31 | `U0428-83` | `C42883` | 40 | `00280100E7FF028000001264` | `0x0264` (0x024560(via_0xD489E[7]_flag_0x807996)) | Invalid Data Received From SASM - Signal Protection/Checksum |
| 32 | `U0429-00` | `C42900` | 40 | `00280100E7FF028000001264` | `0x02B6` (0x024560(via_0xD489E[8]_flag_0x807998)) | Invalid Data Received From Steering Column Control Module (SCCM) |
| 33 | `U0422-00` | `C42200` | 40 | `00280100E7FF028000001264` | `0x02B3` (0x024560(via_0xD489E[2]_flag_0x80798C)) | Invalid Data Received From BCM |
| 34 | `U0422-81` | `C42281` | 40 | `0028010000FF028000001264` | `0x029B` (0x024560(via_0xD489E[3]_flag_0x80798E)) | Invalid Data Received From BCM - Invalid Serial Data |
| 35 | `U0452-00` | `C45200` | 40 | `00280100E7FF028000001264` | `0x029C` (0x024560(via_0xD489E[9]_flag_0x80799A)) | Invalid Data Received From RCM |
| 36 | `U2100-00` | `E10000` | 0 | `00000100E7FF7F8000001264` | `0x1E4C` (0x0B2E30, 0x0B2E40, 0x0B339C (+3)) | Initial Configuration Not Complete (As-Built DE00..DE03) |
| 37 | `U2101-00` | `E10100` | 0 | `00000100E7FF7F8000001264` | `0x0E08` (0x0AD928, 0x0AD938, 0x0ADAB0 (+3)); `0x1E4E` (0x0B33B4, 0x0B33C4, 0x0B37DC (+1)) | Control Module Configuration Incompatible (Cal JAMCRC 0x0E08 or As-Built 0x1E4E) |
| 38 | `B13A7-11` | `93A711` | 40 | `0028010000FF7F8000001264` | `0x2400` | Camera Windshield Heater - Circuit Short To Ground |
| 39 | `B13A7-12` | `93A712` | 40 | `0028010000FF7F8000001264` | `0x2402` | Camera Windshield Heater - Circuit Short To Battery |
| 40 | `B13A7-13` | `93A713` | 40 | `0028010000FF7F8000001264` | `0x2401` | Camera Windshield Heater - Circuit Open |
| 41 | `U1000-11` | `D00011` | 0 | `00000100C1FF7F8000001264` | `0x143D`; `0x143E` | Solid State Driver / Internal Power Protection - Short To Ground |
| 42 | `U1000-49` | `D00049` | 0 | `00000100C1FF7F8000001264` | `0x143B`; `0x143C` | Solid State Driver / Internal Electronic Failure |
| 43 | `B115E-54` | `915E54` | 0 | `00000100E7FF7F8000001264` | `0x2200` (0x012440, 0x012458) | Camera Module - Missing Calibration |

> **Note on `U3000-00` (48 events):** Full per-event call sites for all 48 `U3000-00` events are in [`m32r_uds_tables.json`](m32r_uds_tables.json). Major subsystems feeding `U3000-00`: DSP/HPI (`0x0403` @ `0x0B0F5C`, `0x1215/1216` @ `0x0914E4..0x091520`, `0x2E02..0x2E05` @ `0x015954..0x015A10` / `0x090FEC` / `0x0A8868..0x0A88B4`, `0x8E0D/8E10/8E11` DSP-forwarded), Watchdog/OS (`0x0603/0606/0609/060A` @ `0x086E0C..0x0871E0`), NVM/OTP (`0x0E0E` @ `0x04C5D4`), Power/HW monitors (`0x1423..0x1439` @ `0x084868..0x085CBC`), Imager `MT9V024`/DRI (`0x2600/2601/2605/2606/2609` @ `0x07CE08..0x08E490`), App supervision (`0x1E06/1E07/1E31/1E4D`).

### 4.3 CAN RX Timeout & Invalid-Data DEM Flag Tables (`0x000D488C` / `0x000D489E`) `[VERIFIED]`

Two periodic functions (`0x00024598` for timeouts, `0x00024528` for invalid/CRC data) scan 16-bit flag arrays in RAM (`0x0080794C` [exposed via DID `0xFD1E`!] and `0x00807988`) and call `0x0002CD04(evt, flag != 0)`:

| Timeout Flag RAM | Event ID | UDS DTC | Associated Module | Invalid Flag RAM | Event ID | UDS DTC | Associated Module |
|---|---|---|---|---|---|---|---|
| `0x0080794C` | `0x020F` | `U0100-82` | ECM/PCM | `0x00807988` | `0x028D` | `U0401-81` | ECM/PCM |
| `0x0080794E` | `0x0218` | `U0121-00` | ABS | `0x0080798A` | `0x02B5` | `U0402-81` | TCM |
| `0x00807950` | `0x0217` | `U0121-82` | ABS | `0x0080798C` | `0x02B3` | `U0422-00` | BCM |
| `0x00807952` | `0x0221` | `U0126-00` | SASM | `0x0080798E` | `0x029B` | `U0422-81` | BCM |
| `0x00807954` | `0x0222` | `U0131-87` | PSCM | `0x00807990` | `0x0298` | `U0423-00` | IPC |
| `0x00807956` | `0x0223` | `U0140-00` | BCM | `0x00807992` | `0x0299` | `U0423-81` | IPC |
| `0x00807958` | `0x023F` | `U0140-82` | BCM | `0x00807994` | `0x029A` | `U0428-00` | SASM |
| `0x0080795A` | `0x022A` | `U0151-00` | RCM | `0x00807996` | `0x0264` | `U0428-83` | SASM |
| `0x0080795C` | `0x0000` | None | APIM/GPS (`0x17E`) | `0x00807998` | `0x02B6` | `U0429-00` | SCCM |
| — | — | — | — | `0x0080799A` | `0x029C` | `U0452-00` | RCM |
| — | — | — | — | `0x0080799C` | `0x028E` | `U0415-00` | ABS |

---

## 5. NVM / EEPROM Block Table (`0x000E2448`, 287 Blocks) `[VERIFIED]`

### 5.1 Descriptor Layout & Integrity/Redundancy Rules

Disassembly evidence: `0x0008904C` (Read), `0x000896A4` (`cmpui r12, #287` bounds check), `0x000892C8..0x0008936C` (CRC/backup logic), `0x0008A1DC` (Write).

Each of the **287 EEPROM blocks (`0..286`, `0x000..0x11E`)** has a **16-byte ROM descriptor** at `0x000E2448 + block_id * 16` targeting an **8 KB (`0x0000..0x1FFF`)** EEPROM address space:
- `+0x00 (u16)`: Primary EEPROM byte address
- `+0x02 (u16)`: Redundant/Backup EEPROM byte address (when `backup != primary` and `!(flags & 0x0001)`, manager maintains/falls back to redundant copy)
- `+0x04 (u16)`: Payload size in bytes (excluding checksum/CRC bytes)
- `+0x06 (u16)`: Reserved/marker (`0xFFFF`)
- `+0x08 (u32)`: **ROM default data pointer** (`0x000E3638+`) — copied on uninitialized/corrupt EEPROM or when NVM manager is not ready (`0x000890A0..0x000890B4`)
- `+0x0C (u16)`: **Attribute flags:**
  - `0x0200` (bit 9): append **16-bit CRC (+2 B)** (`0x00089300`)
  - `0x0020` (bit 5, `btst #0x2`): append **8-bit checksum (+1 B)** (`0x00089324`)
  - `0x0001` (bit 0, `btst #0x7`): single/backup control flag (`0x000892D8`)
- `+0x0E (u16)`: EEPROM layout version / compatibility tag
- **Special Flash Calibration Block `0x2000` (`0x00089124`):** Direct flash read from `0x00902000` (`F1FT-14F398-AG` calibration `BootNfo`, used by DIDs `0xF124` & `0xFD22`).

### 5.2 Key Mapped NVM Blocks (As-Built `DE00..DE03`, `CALI`, Part Numbers, DEM, Counters) `[VERIFIED]`

*(All 287 blocks with primary/backup addresses, sizes, ROM defaults, and callers are in [`m32r_uds_tables.json`](m32r_uds_tables.json).)*

| Blk ID | Hex | EE Primary | EE Backup | Size | Integrity | Attr / Ver | ROM Default Ptr | Static Callers & Verified Purpose / RAM Mirror |
|---:|---|---|---|---:|---|---|---|---|
| 0 | `0x0000` | `0x0000` | `0x0000` | 7 | Checksum8_1B | `0x0020`/`0x0000` | `0x0E373A` | **EEPROM magic/signature ("ADCGmbH")** (READ@0x0A77FC) |
| 1 | `0x0001` | `0x0008` | `0x1FFD` | 2 | Checksum8_1B | `0x0022`/`0x0106` | `0x0E3638` | **EEPROM layout version header (0x0106)** (READ@0x0A7828) |
| 6 | `0x0006` | `0x044E` | `0x044E` | 1 | Checksum8_1B | `0x0029`/`0x0084` | `0x0E3748` | **Application NVM block** (READ@0x088254, WRITE@0x088278) |
| 34 | `0x0022` | `0x00C3` | `0x1F72` | 12 | Checksum8_1B | `0x0020`/`0x0082` | `0x0E3755` | **DID 0xFD02 / Routine 0xF004 operational counters** (WRITE@0x015314, WRITE@0x015400, READ@0x015468, READ@0x033D6C) |
| 35 | `0x0023` | `0x00D0` | `0x1F65` | 12 | Checksum8_1B | `0x0020`/`0x0082` | `0x0E3755` | **DID 0xFD03 / Routine 0xF005 operational counters** (WRITE@0x01534C, WRITE@0x01541C, READ@0x0155D8, READ@0x033E24) |
| 36 | `0x0024` | `0x01A0` | `0x1EA3` | 12 | Checksum8_1B | `0x0020`/`0x0100` | `0x0E3755` | **DID 0xFD04 / Routine 0xF006 operational counters** (WRITE@0x0152EC, WRITE@0x0153E4, READ@0x015758, READ@0x033EDC) |
| 37 | `0x0025` | `0x00EA` | `0x1F53` | 4 | Checksum8_1B | `0x0020`/`0x0082` | `0x0E3755` | **Application NVM block** (READ@0x015198, WRITE@0x0152C8) |
| 38 | `0x0026` | `0x00EF` | `0x00EF` | 4 | Checksum8_1B | `0x0029`/`0x005C` | `0x0E234C` | **Application NVM block** (READ@0x08283C) |
| 39 | `0x0027` | `0x00F4` | `0x00F4` | 4 | Checksum8_1B | `0x0021`/`0x0007` | `0x0E2350` | **Application NVM block** (READ@0x014994) |
| 40 | `0x0028` | `0x01AD` | `0x1F45` | 13 | Checksum8_1B | `0x0023`/`0x005E` | `0x0E2354` | **DID 0xFD05 Static Camera Mounting CALI block A (angles/pos)** (WRITE@0x032AD0, READ@0x033F74, READ@0x0A7888) |
| 42 | `0x002A` | `0x0109` | `0x1E71` | 13 | Checksum8_1B | `0x002B`/`0x005D` | `0x0E2364` | **DID 0xFD05 Static Camera Mounting CALI block B (angles/pos)** (WRITE@0x032AE0, READ@0x033F84, READ@0x0A784C) |
| 52 | `0x0034` | `0x00E0` | `0x1E60` | 8 | Checksum8_1B | `0x0029`/`0x0000` | `0x0E3660` | **Application NVM block** (WRITE@0x0CE414, READ@0x0CE8CC) |
| 53 | `0x0035` | `0x01E4` | `0x1E57` | 8 | Checksum8_1B | `0x0029`/`0x0000` | `0x0E3668` | **Application NVM block** (WRITE@0x0CE49C, READ@0x0CE92C) |
| 57 | `0x0039` | `0x01C0` | `0x1E25` | 16 | Checksum8_1B | `0x002B`/`0x0100` | `0x0E367A` | **Application NVM block** (READ@0x0B3A44) |
| 62 | `0x003E` | `0x030B` | `0x1E0E` | 16 | Checksum8_1B | `0x002B`/`0x005F` | `0x0E3755` | **DID 0xFD06 LDW Online Calibration (angles + status)** (WRITE@0x013230, WRITE@0x032C3C, READ@0x03413C) |
| 63 | `0x003F` | `0x0341` | `0x1D00` | 76 | Checksum8_1B | `0x0029`/`0x0060` | `0x0E3755` | **Application NVM block** (WRITE@0x0B22A0) |
| 77 | `0x004D` | `0x03F3` | `0x03F3` | 4 | Checksum8_1B | `0x0029`/`0x0062` | `0x0E2388` | **Application NVM block** (READ@0x0B3AA4) |
| 78 | `0x004E` | `0x0240` | `0x1CC6` | 16 | Checksum8_1B | `0x0029`/`0x0080` | `0x0E3755` | **DID 0xFD07 AHBC Online Calibration (angles + status)** (WRITE@0x013148, WRITE@0x032D9C, READ@0x0341E8) |
| 79 | `0x004F` | `0x040E` | `0x1CA2` | 35 | Checksum8_1B | `0x0029`/`0x0082` | `0x0E238C` | **DID 0x41BA / 0xFD0F / 0xFD16 Online Camera Alignment data** (READ@0x0125C4, WRITE@0x0125EC, READ@0x012770, WRITE@0x0127F0 (+4)) |
| 80 | `0x0050` | `0x04D4` | `0x04D4` | 4 | Checksum8_1B | `0x0029`/`0xFFFF` | `0x0E368E` | **Application NVM block** (READ@0x07CE14, WRITE@0x07CE4C) |
| 182 | `0x00B6` | `0x04C5` | `0x143A` | 4 | Checksum8_1B | `0x0029`/`0x0086` | `0x0E23F8` | **Application NVM block** (READ@0x0B1E70) |
| 186 | `0x00BA` | `0x0E09` | `0x1E84` | 8 | Checksum8_1B | `0x0028`/`0x008B` | `0x0E23FC` | **Application NVM block** (WRITE@0x0A9EC4) |
| 187 | `0x00BB` | `0x0E12` | `0x1419` | 1 | Checksum8_1B | `0x0029`/`0x008B` | `0x0E37D5` | **Application NVM block** (WRITE@0x0A9EDC) |
| 188 | `0x00BC` | `0x0200` | `0x1410` | 8 | Checksum8_1B | `0x002A`/`0x008D` | `0x0E36DA` | **Application NVM block** (READ@0x080EF8, WRITE@0x08174C) |
| 189 | `0x00BD` | `0x0060` | `0x1E8D` | 17 | Checksum8_1B | `0x002B`/`0xFFFF` | `0x0E3755` | **Application NVM block** (READ@0x0A90D4, READ@0x0A92C4) |
| 190 | `0x00BE` | `0x04AB` | `0x1D92` | 12 | Checksum8_1B | `0x0029`/`0x0105` | `0x0E2404` | **Application NVM block** (WRITE@0x0A7C90) |
| 191 | `0x00BF` | `0x0BC0` | `0x1C02` | 28 | Checksum8_1B | `0x0029`/`0x0105` | `0x0E2410` | **Application NVM block** (WRITE@0x0A7CD8) |
| 192 | `0x00C0` | `0x0BE0` | `0x1BA2` | 28 | Checksum8_1B | `0x0029`/`0x0105` | `0x0E242C` | **Application NVM block** (WRITE@0x0A7D20) |
| 194 | `0x00C2` | `0x0432` | `0x1E36` | 10 | Checksum8_1B | `0x0021`/`0x0104` | `0x0E3755` | **Application NVM block** (READ@0x07C410) |
| 195 | `0x00C3` | `0x01D1` | `0x1FED` | 4 | Checksum8_1B | `0x0021`/`0x0104` | `0x0E3755` | **Application NVM block** (READ@0x07C638, WRITE@0x07C840) |
| 196 | `0x00C4` | `0x0300` | `0x1E43` | 8 | Checksum8_1B | `0x0021`/`0x0104` | `0x0E3755` | **Application NVM block** (READ@0x03B1A4) |
| 197 | `0x00C5` | `0x0CA0` | `0x1C80` | 12 | Checksum8_1B | `0x0021`/`0x0106` | `0x0E3755` | **Application NVM block** (WRITE@0x04ADE0, READ@0x04B2F8, WRITE@0x04B4A0) |
| 198 | `0x00C6` | `0x0CAD` | `0x1C22` | 12 | Checksum8_1B | `0x0021`/`0x0106` | `0x0E3755` | **Application NVM block** (WRITE@0x04AE38, READ@0x04B0F8, WRITE@0x04B2B0) |
| 199 | `0x00C7` | `0x0CC0` | `0x1B8F` | 10 | Checksum8_1B | `0x0021`/`0x0106` | `0x0E3755` | **Application NVM block** (WRITE@0x04AE90, READ@0x04AEEC, WRITE@0x04B0B4) |
| 200 | `0x00C8` | `0x0CCB` | `0x1B6F` | 12 | Checksum8_1B | `0x0021`/`0x0106` | `0x0E3755` | **Application NVM block** (READ@0x07C894) |
| 201 | `0x00C9` | `0x0017` | `0x0017` | 1 | Checksum8_1B | `0x0028`/`0x0001` | `0x0E37D6` | **DID 0xFD11 Boot/Flash flag byte 0** (READ@0x034538) |
| 202 | `0x00CA` | `0x0019` | `0x1FFB` | 1 | Checksum8_1B | `0x0028`/`0x0001` | `0x0E37D7` | **DID 0xFD11 Boot/Flash flag byte 1** (READ@0x03454C) |
| 204 | `0x00CC` | `0x0030` | `0x1FD0` | 15 | Checksum8_1B | `0x0029`/`0x0102` | `0x0E37E7` | **DID 0xF111 ECU Core Assembly P/N (15B)** (READ@0x033578) |
| 206 | `0x00CE` | `0x0210` | `0x1ECF` | 9 | Checksum8_1B | `0x0021`/`0x0092` | `0x0E37F7` | **Application NVM block** (READ@0x0A78C8) |
| 207 | `0x00CF` | `0x04D1` | `0x1B7E` | 1 | Checksum8_1B | `0x0029`/`0xFFFF` | `0x0E3800` | **DEM Fault Memory control/index byte** (READ@0x02E340) |
| 269 | `0x010D` | `0x08C0` | `0x1360` | 30 | Checksum8_1B | `0x0029`/`0xFFFF` | `0x0E3755` | **DEM Fault Memory summary / aging block (30B)** () |
| 271 | `0x010F` | `0x0E31` | `0x13C3` | 70 | Checksum8_1B | `0x0029`/`0xFFFF` | `0x0E3801` | **DEM Fault Memory status bitmap (70B, 0x2E194/0x2E288)** (WRITE@0x02E194, READ@0x02E288) |
| 272 | `0x0110` | `0x0220` | `0x1DE0` | 30 | Checksum8_1B | `0x00A9`/`0x0100` | `0x0E3755` | **Application NVM block** (READ@0x084D90, WRITE@0x084E14) |
| 275 | `0x0113` | `0x0139` | `0x0139` | 100 | Checksum8_1B | `0x0028`/`0x0093` | `0x0E3755` | **Application NVM block** (WRITE@0x0A87C0) |
| 276 | `0x0114` | `0x0260` | `0x1C65` | 25 | Checksum8_1B | `0x0021`/`0x0102` | `0x0E3755` | **DID 0xDE03 As-Built block (RAM 0x82D8F3 / staging 0x82DAF4)** (WRITE@0x0B3274, READ@0x0B385C) |
| 277 | `0x0115` | `0x04A0` | `0x1DD4` | 10 | Checksum8_1B | `0x0021`/`0x0104` | `0x0E3847` | **Application NVM block** (WRITE@0x049B18, READ@0x049B44) |
| 278 | `0x0116` | `0x0048` | `0x1EB0` | 15 | Checksum8_1B | `0x0039`/`0x0102` | `0x0E3851` | **DID 0xF120 ECU Software Assembly P/N (default "BM5T-14F397-BA")** (READ@0x033754) |
| 279 | `0x0117` | `0x0251` | `0x1E01` | 12 | Checksum8_1B | `0x0021`/`0x0101` | `0x0E3755` | **DID 0xDE00 As-Built block + DE00..DE03 validity status (RAM 0x82D910 / staging 0x82DACA)** (READ@0x0B2C34, READ@0x0B2E7C, WRITE@0x0B2EE0, READ@0x0B2FC4 (+6)) |
| 280 | `0x0118` | `0x0320` | `0x1C4F` | 15 | Checksum8_1B | `0x0021`/`0x0102` | `0x0E3755` | **DID 0xDE01 As-Built block (RAM 0x82D8CC / staging 0x82DAD6)** (READ@0x0B2D9C, READ@0x0B2FB4, WRITE@0x0B303C) |
| 281 | `0x0119` | `0x0330` | `0x1C2F` | 15 | Checksum8_1B | `0x0021`/`0x0102` | `0x0E3755` | **DID 0xDE02 As-Built block (RAM 0x82D8DC / staging 0x82DAE5)** (READ@0x0B2C5C, WRITE@0x0B3140, WRITE@0x0B369C, READ@0x0B36F8 (+1)) |
| 282 | `0x011A` | `0x02B1` | `0x1FF2` | 8 | Checksum8_1B | `0x0021`/`0x0103` | `0x0E3860` | **DID 0xD700 (b0..3) & 0xD701 (b4..7) Feature Config (default all 0x01)** (READ@0x03252C, WRITE@0x032574, READ@0x032604, WRITE@0x03264C (+4)) |
| 284 | `0x011C` | `0x001B` | `0x1FE0` | 1 | Checksum8_1B | `0x002B`/`0x008D` | `0x0E3868` | **Routine 0xF009 EOL calibration status flag (1B)** (WRITE@0x035A9C, READ@0x035B34, WRITE@0x035BE0, WRITE@0x035C10 (+1)) |
| 285 | `0x011D` | `0x01DB` | `0x1F3C` | 8 | Checksum8_1B | `0x002B`/`0x008E` | `0x0E3726` | **Routine 0xF009 EOL calibration parameters (8B)** (WRITE@0x035A88, READ@0x035B5C) |
| 286 | `0x011E` | `0x001D` | `0x1FCE` | 1 | Checksum8_1B | `0x002B`/`0x0106` | `0x0E3869` | **DID 0xDE00 As-Built commit/initialized flag (1B)** (WRITE@0x0AF97C, READ@0x0B2C44, WRITE@0x0B2F18) |

**Summary of Grouped NVM Ranges:**
- **Blocks `9..33` (`0x009..0x021`):** 2 B blocks (`def 0x0000`) — calibration/NVM table slots.
- **Blocks `64..74` (`0x040..0x04A`):** 11 × 4 B blocks read at `0x086128..0x08652C` (system/trace counters).
- **Blocks `208..268` (`0x0D0..0x10C`):** **61 DEM Fault Memory storage blocks** (6 B each, `attr=0x0029`, `ver=0xFFFF`) backing persistent DTC records, paired with `Blk 207` (1 B), `Blk 269` (30 B), and `Blk 271` (70 B status bitmap).
- **As-Built `DE00..DE03` Dual-Buffer Flow (`0x0B2E54..0x0B385C`):** Writes via `0x2E DE00..DE03` stage data into RAM (`0x82DACA`/`0x82DAD6`/`0x82DAE5`/`0x82DAF4`), set dirty flags (`0x805EF8..0x805EFB`), and commit via `0x08A1DC` to Blocks `279` (`DE00` + status), `280` (`DE01`), `281` (`DE02`), `276` (`DE03`), and `286` (init flag); active runtime mirrors live at `0x82D910`, `0x82D8CC`, `0x82D8DC`, `0x82D8F3`.

---

## 6. Complete HS-CAN (`CAN0` / CanIf / PduR / Vector COM) RX & TX Matrix `[VERIFIED]`

### 6.1 Routing Chain & Timing Base

- **CAN0 Hardware (`0x000D4948`, 32 mailboxes × 8 B):**
  - **MB 0..4:** Full-CAN TX (`0x0A5`, `0x1B5`, `0x298`, `0x63E` XCP, `0x70E` UDS)
  - **MB 5:** Basic-CAN TX (unused)
  - **MB 6..7:** Basic-CAN RX (`0x7DF` UDS Functional + `0x706` UDS Physical)
  - **MB 8..29:** 22 Full-CAN RX (`0x63F` XCP + 21 HS-CAN vehicle frames `0x010..0x360`)
  - **MB 30..31:** Unused
- **Routing Chain:** `CAN0 MB` → `CanIf` (`0x000D4C66`/`0x000D4CC6` RX, `0x000D4D26` TX) → `PduR` (`0x000D6068` magic `0xCAFE`, RX map `0x000D6084`, TX map `0x000D60F4`, bridge `0x0002A888`) → `Vector COM` (`0x000D5058`, 120 signals @ `0x000D521A`: RX `0..69`, TX `70..119`).
- **Cyclic Base (`0x00025AF4` → `0x0002A6B0` / `0x00029ADC` / `0x000297E0`):** 10 ms Vector COM tick (`HighRateEvent10ms`). RX timeouts `51` = **500 ms** (`50×10 ms + 1`), `501` = **5000 ms** (`500×10 ms + 1`); TX cycle ticks (`0x000D5210` via `0x000D5CC2`/`0x000D5CC8`) = `1` (**10 ms / 100 Hz** for `0x0A5`) and `2` (**20 ms / 50 Hz** for `0x298` and `0x1B5`).

### 6.2 Complete CAN0 TX Matrix (5 TX CAN IDs) `[VERIFIED]`

| CAN ID | MB | DLC | Layer | COM PDU | Cycle | RAM PDU Buf | Builder / Callout | Init Bytes | Post-TX UB Mask | Purpose |
|---|---:|---:|---|---:|---:|---|---|---|---|---|
| `0x0A5` | 0 | 8 | Vector COM | TX 2 | 10 ms (100 Hz) | `0x00807C54` | `0x024660` → `0x024D98` (conf `0x02467C`) | `0002FF0FFFFF0FFF` | `FFF3FFFFFFFFFFFF` | **LKA Steering Torque / Curvature Request** (9 signals) |
| `0x1B5` | 1 | 8 | Vector COM | TX 1 | 20 ms (50 Hz) | `0x00807C4C` | `0x024670` → `0x024698` | `000010400010FFFF` | `FFFFFF7FFF7FFFFF` | **TSR & Lane Assist IPC Display** (29 signals) |
| `0x298` | 2 | 8 | Vector COM | TX 0 | 20 ms (50 Hz) | `0x00807C44` | `0x024650` → `0x0250D0` | `0000000018080C66` | `FFFFFFE6BFFFFFFF` | **AHB & Lane Assist Status** (12 signals; `b0..b2` unused in stock) |
| `0x63E` | 3 | 8 | XCP | — | Event | — | `Xcp` (`CanIf_TX[1]`) | — | — | **Continental XCP Measurement/Calibration TX** |
| `0x70E` | 4 | 8 | CanTp / UDS | — | Event | `0x00808EE6` | `CanDesc` (`CanIf_TX[0]`) | — | — | **UDS Physical Response (`0x706` + 8)** |

#### Detailed TX Signal Map (All 50 TX Signals `70..119` @ `0x000D521A`) `[VERIFIED]`

**`0x298` (COM TX PDU 0, 20 ms, builder `0x0250D0`, RAM `0x807C44`):**

| Sig ID | Byte[Bit] | BitLen | Flags | Call Site | Meaning / Backing RAM |
|---:|---|---:|---|---|---|
| 72 | `b3[1]` | 2 | `0x0102` | `0x0251D4` | AHB / Camera Availability (`[0x82CAB8]`) |
| 76 | `b4[2]` | 1 | `0x0101` | `0x025120` | AHB / System Mode Bit (`[0x82C938]`/`[0x82C864]`) |
| 70 | `b4[3]` | 2 | `0x0102` | `0x0251AC` | AHB High-Beam Request (`[0x82C88C]`, `0/1` valid, `3` inactive) |
| 71 | `b4[7]` | 1 | `0x0101` | `0x025164` | AHB System / Feature Status (`[0x82C8FC]`, valid `[0x82C900]`) |
| 80 | `b5[0]` | 1 | `0x0101` | `0x025278` | Lane Assist Active Bit (`[0x82C6A4]`) |
| 79 | `b5[1]` | 2 | `0x0102` | `0x0252F4` | Lane Assist Warning / Direction (`[0x82C6A4]`) |
| 78 | `b5[3]` | 3 | `0x0102` | `0x02531C` | Lane Assist Status (`[0x82C6A4]`, Block B Rec 14–16) |
| 81 | `b5[6]` | 2 | `0x0102` | `0x025344` | Lane Assist State (`[0x82C6A4]`) |
| 74 | `b6[0]` | 2 | `0x0102` | `0x025428` | AHB Target State / Qualifier (`[0x82C8B4]`: `1`=no-target, `2`=active) |
| 73 | `b6[2]` | 2 | `0x0102` | `0x025488` | AHB Target Class (`[0x82C8B8]`: `0`=C1, `1`=C2, `2`=no-target) |
| 77 | `b6[5]` | 2 | `0x0102` | `0x025364` | AHB / Camera Status (`[0x82CAC0]`) |
| 75 | `b7[0]` | 8 | `0x4202` | `0x0253D0` | AHB Target Distance (`round([0x82C8B0]/2.5f)`, 2.5 m/LSB, `0xF0`=600 m) |

**`0x1B5` (COM TX PDU 1, 20 ms, builder `0x024698`, RAM `0x807C4C`):**

| Sig ID | Byte[Bit] | BitLen | Flags | Call Site | Meaning / Backing RAM |
|---:|---|---:|---|---|---|
| 87 | `b0[0]` | 2 | `0x0102` | `0x02470C` | Packed in `0x024698` (RTE `0x82CF88`/`0x82D33C`/`0x82D34C`/`0x82D38C`/`0x82D728`) |
| 104 | `b0[2]` | 1 | `0x0101` | `0x024740` | Packed in `0x024698` (RTE `0x82CF88`/`0x82D33C`/`0x82D34C`/`0x82D38C`/`0x82D728`) |
| 96 | `b0[3]` | 1 | `0x0101` | `0x024774` | Packed in `0x024698` (RTE `0x82CF88`/`0x82D33C`/`0x82D34C`/`0x82D38C`/`0x82D728`) |
| 110 | `b0[4]` | 4 | `0x0102` | `0x0247A8` | Packed in `0x024698` (RTE `0x82CF88`/`0x82D33C`/`0x82D34C`/`0x82D38C`/`0x82D728`) |
| 105 | `b1[0]` | 5 | `0x0102` | `0x0247DC` | Packed in `0x024698` (RTE `0x82CF88`/`0x82D33C`/`0x82D34C`/`0x82D38C`/`0x82D728`) |
| 91 | `b1[5]` | 2 | `0x0102` | `0x024C0C` | Packed in `0x024698` (RTE `0x82CF88`/`0x82D33C`/`0x82D34C`/`0x82D38C`/`0x82D728`) |
| 101 | `b1[7]` | 1 | `0x0101` | `0x024C40` | Packed in `0x024698` (RTE `0x82CF88`/`0x82D33C`/`0x82D34C`/`0x82D38C`/`0x82D728`) |
| 106 | `b2[0]` | 3 | `0x0102` | `0x024870` | Packed in `0x024698` (RTE `0x82CF88`/`0x82D33C`/`0x82D34C`/`0x82D38C`/`0x82D728`) |
| 119 | `b2[3]` | 2 | `0x0102` | `0x0248D8` | Packed in `0x024698` (RTE `0x82CF88`/`0x82D33C`/`0x82D34C`/`0x82D38C`/`0x82D728`) |
| 85 | `b2[5]` | 1 | `0x0101` | `0x024C90` | Packed in `0x024698` (RTE `0x82CF88`/`0x82D33C`/`0x82D34C`/`0x82D38C`/`0x82D728`) |
| 86 | `b2[6]` | 2 | `0x0102` | `0x024918` | Packed in `0x024698` (RTE `0x82CF88`/`0x82D33C`/`0x82D34C`/`0x82D38C`/`0x82D728`) |
| 89 | `b3[0]` | 1 | `0x0101` | `0x024CDC` | Packed in `0x024698` (RTE `0x82CF88`/`0x82D33C`/`0x82D34C`/`0x82D38C`/`0x82D728`) |
| 88 | `b3[1]` | 1 | `0x0101` | `0x024D04` | Packed in `0x024698` (RTE `0x82CF88`/`0x82D33C`/`0x82D34C`/`0x82D38C`/`0x82D728`) |
| 113 | `b3[2]` | 1 | `0x0101` | `0x02494C` | Packed in `0x024698` (RTE `0x82CF88`/`0x82D33C`/`0x82D34C`/`0x82D38C`/`0x82D728`) |
| 112 | `b3[3]` | 1 | `0x0101` | `0x024980` | Packed in `0x024698` (RTE `0x82CF88`/`0x82D33C`/`0x82D34C`/`0x82D38C`/`0x82D728`) |
| 117 | `b3[4]` | 1 | `0x0101` | `0x0249B4` | Packed in `0x024698` (RTE `0x82CF88`/`0x82D33C`/`0x82D34C`/`0x82D38C`/`0x82D728`) |
| 116 | `b3[5]` | 1 | `0x0101` | `0x0249E8` | Packed in `0x024698` (RTE `0x82CF88`/`0x82D33C`/`0x82D34C`/`0x82D38C`/`0x82D728`) |
| 109 | `b3[6]` | 1 | `0x0101` | `0x024A1C` | Packed in `0x024698` (RTE `0x82CF88`/`0x82D33C`/`0x82D34C`/`0x82D38C`/`0x82D728`) |
| 115 | `b4[0]` | 2 | `0x0102` | `0x024A50` | Packed in `0x024698` (RTE `0x82CF88`/`0x82D33C`/`0x82D34C`/`0x82D38C`/`0x82D728`) |
| 107 | `b4[2]` | 2 | `0x0102` | `0x024A84` | TSR No-Overtaking Lifecycle (`b4[3:2]`) |
| 95 | `b4[4]` | 1 | `0x0101` | `0x024AB8` | Packed in `0x024698` (RTE `0x82CF88`/`0x82D33C`/`0x82D34C`/`0x82D38C`/`0x82D728`) |
| 103 | `b4[5]` | 1 | `0x0101` | `0x024AEC` | Packed in `0x024698` (RTE `0x82CF88`/`0x82D33C`/`0x82D34C`/`0x82D38C`/`0x82D728`) |
| 100 | `b4[6]` | 1 | `0x0101` | `0x024D38` | Packed in `0x024698` (RTE `0x82CF88`/`0x82D33C`/`0x82D34C`/`0x82D38C`/`0x82D728`) |
| 90 | `b4[7]` | 1 | `0x0101` | `0x024D60` | Packed in `0x024698` (RTE `0x82CF88`/`0x82D33C`/`0x82D34C`/`0x82D38C`/`0x82D728`) |
| 108 | `b5[0]` | 3 | `0x0102` | `0x024B20` | TSR No-Overtaking Sign Code (`b5[2:0]`, `0..3`) |
| 99 | `b5[3]` | 2 | `0x0102` | `0x024D88` | Packed in `0x024698` (RTE `0x82CF88`/`0x82D33C`/`0x82D34C`/`0x82D38C`/`0x82D728`) |
| 111 | `b5[5]` | 2 | `0x0102` | `0x024B54` | TSR Main Speed Limit Lifecycle (`b5[6:5]`) |
| 114 | `b6[0]` | 8 | `0x4202` | `0x024B9C` | TSR Primary Speed Limit (`b6`, 1 km/h, `0xFB`=cancel, `0xFF`=none) |
| 118 | `b7[0]` | 8 | `0x4202` | `0x024BE4` | TSR Secondary Speed Limit (`b7`, 1 km/h, `0xFC`=none) |

**`0x0A5` (COM TX PDU 2, 10 ms, builder `0x024D98`, RAM `0x807C54`):**

| Sig ID | Byte[Bit] | BitLen | Flags | Call Site | Meaning / Backing RAM |
|---:|---|---:|---|---|---|
| 97 | `b1[0]` | 2 | `0x0102` | `0x024E14` | LKA Control Mode (`[0x82CF50]`) |
| 98 | `b1[4]` | 3 | `0x0102` | `0x024E50` | LKA Intervention / Intensity (`[0x82CF50]`) |
| 94 | `b2[0]` | 8 | `0x4202` | `0x025044` | LKA Torque / Ramp / Rate (`[0x82CF50]`) |
| 102 | `b3[4]` | 3 | `0x0102` | `0x024E9C` | LKA Request State (`[0x82CF50]`) |
| 92 | `b3[7]` | 1 | `0x0101` | `0x024EC8` | LKA / Curvature Valid Flag (`[0x82CF50]`) |
| 93 | `b4[0]` | 12 | `0x1008` | `0x024F68` | LKA Heading / Angle / Offset (`-102.4..+102.35`, `0.05/LSB`, offset `0x800`) |
| 83 | `b5[0]` | 8 | `0x4202` | `0x02508C` | 8-bit Message Checksum (`0x025048..0x02508C`) |
| 82 | `b6[4]` | 4 | `0x0102` | `0x024E64` | 4-bit Alive Counter (`0x8040DC`, inc in `0x02467C`) |
| 84 | `b7[0]` | 12 | `0x1008` | `0x02500C` | Lane Curvature (`-0.01024..+0.010235 m^-1`, `5e-6/LSB`, offset `0x800`) |

### 6.3 Complete CAN0 RX Matrix (24 RX CAN IDs: 21 Vector COM + 2 UDS + 1 XCP) `[VERIFIED]`

| CAN ID | MB | DLC | Layer | COM PDU | Timeout | RAM PDU Buf | Sig Count | Source Module & Function |
|---|---:|---:|---|---:|---:|---|---:|---|
| `0x010` | 28 | 8 | Vector COM | RX 19 | 5000 ms | `0x807C34` | 7 | SASM — Steering Wheel Angle, Rate, Counter & Checksum (`U0126`/`U0428`) `[VERIFIED]` |
| `0x030` | 27 | 8 | Vector COM | RX 6 | 500 ms | `0x807BCC` | 7 | BCM — Power/Ignition Mode, Lighting, Turn Indicators, Status (`U0140`) `[VERIFIED]` |
| `0x080` | 26 | 8 | Vector COM | RX 13 | 500 ms | `0x807C04` | 4 | PSCM / EPAS — Steering Torque / Hands-On / Status (`U0100`/`U0401`) `[VERIFIED]` |
| `0x0C8` | 25 | 8 | Vector COM | RX 7 | 500 ms | `0x807BD4` | 13 | BCM / IPC — High-Beam Stalk, Wiper, Driver Assist Switches, Country/Config (`U0140`) `[VERIFIED]` |
| `0x0D0` | 24 | 3 | Vector COM | RX 20 | 500 ms | `0x807C3C` | 1 | ABS / Gear / Park Status (`0x82C6C8`/`0x82C874`) `[HYPOTHESIS]` |
| `0x138` | 23 | 7 | Vector COM | RX 15 | 5000 ms | `0x807C14` | 2 | ABS / ESC — Stability / Traction Intervention (`sig 8, 16`) `[HYPOTHESIS]` |
| `0x140` | 22 | 8 | Vector COM | RX 17 | 500 ms | `0x807C24` | 3 | PSCM — EPAS / LKA Feedback Status (`U0131`, `0x82CEA8`) `[VERIFIED]` |
| `0x160` | 21 | 8 | Vector COM | RX 0 | None | `0x807B9C` | 2 | ABS / Brake / Yaw Status (`U0121`, `0x82C84C`) `[VERIFIED]` |
| `0x17E` | 20 | 8 | Vector COM | RX 11 | 500 ms | `0x807BF4` | 4 | APIM / GPS — Navigation Speed Limit / Road Class / Country (`0x82D2B0`, DID `FD1C`) `[VERIFIED]` |
| `0x180` | 19 | 6 | Vector COM | RX 1 | 500 ms | `0x807BA4` | 3 | ABS / RCM — Yaw Rate / Accel / Dynamics (`U0121`, `0x82C6C8`/`0x82C884`) `[VERIFIED]` |
| `0x190` | 18 | 8 | Vector COM | RX 2 | 500 ms | `0x807BAC` | 4 | ABS — 4× 15-bit Wheel Speeds FL/FR/RL/RR (`U0121`, `0x82C6C8`) `[VERIFIED]` |
| `0x1A8` | 17 | 7 | Vector COM | RX 12 | 5000 ms | `0x807BFC` | 1 | BCM / TCM — Vehicle / Gear State (`0x82CF40`) `[HYPOTHESIS]` |
| `0x1C0` | 16 | 2 | Vector COM | RX 4 | 500 ms | `0x807BBC` | 1 | ABS / Engine — Trailer / Mode Flag (`U0121`, `0x82C818`) `[VERIFIED]` |
| `0x1E0` | 15 | 7 | Vector COM | RX 3 | None | `0x807BB4` | 6 | ABS — 4× Wheel Pulse Counters + 16-bit Vehicle Speed + Dir (`U0121`, `0x82C700`/`0x82C734`) `[VERIFIED]` |
| `0x208` | 14 | 3 | Vector COM | RX 18 | 5000 ms | `0x807C2C` | 1 | RCM — Yaw Rate / Inertial Sensor 16-bit (`U0151`, `0x82C6C8`) `[VERIFIED]` |
| `0x218` | 13 | 8 | Vector COM | RX 5 | 500 ms | `0x807BC4` | 2 | PCM / ABS — Wheel Direction / Driveline Status (`U0100`, `0x82C6C8`) `[VERIFIED]` |
| `0x260` | 12 | 6 | Vector COM | RX 8 | 500 ms | `0x807BDC` | 2 | BCM / IPC — Wiper / Ambient / Lamp Status (`U0140`, `0x82C798`) `[VERIFIED]` |
| `0x270` | 11 | 1 | Vector COM | RX 14 | 500 ms | `0x807C0C` | 1 | SCCM / BCM — Stalk / Switch Status (`sig 3`) `[HYPOTHESIS]` |
| `0x310` | 10 | 4 | Vector COM | RX 9 | 500 ms | `0x807BE4` | 2 | BCM / IPC — Lighting / Headlight / Country (`U0140`, `0x82CED0`/`0x82C788`) `[VERIFIED]` |
| `0x340` | 9 | 8 | Vector COM | RX 16 | None | `0x807C1C` | 1 | PCM / BCM — Ambient / Engine 10-bit (`sig 4`) `[HYPOTHESIS]` |
| `0x360` | 8 | 7 | Vector COM | RX 10 | 500 ms | `0x807BEC` | 3 | IPC / BCM — 24-bit Odometer + Units + Status (`U0140`, `0x82C8C0`/`0x82C694`) `[VERIFIED]` |
| `0x63F` | 7 | 8 | Xcp | — | — | — | — | Continental XCP RX `[VERIFIED]` |
| `0x706` | 6–7 | 8 | CanTp(UDS_Phys) | — | — | — | — | UDS Physical Request (`CanTp`) `[VERIFIED]` |
| `0x7DF` | 6–7 | 8 | CanTp(UDS_Func) | — | — | — | — | UDS Functional Broadcast (`CanTp`) `[VERIFIED]` |

#### Complete RX Signal Layout & M32R RAM Backing (All 70 RX Signals `0..69`) `[VERIFIED]`

| CAN ID | COM PDU | Sig ID | Byte[Bit] | Len | Flags | RX Callback | RAM Backing (RTE Target) | Status Flag RAM |
|---|---:|---:|---|---:|---|---|---|---|
| `0x010` | 19 | 42 | `b0[0]` | 4 | `0x0102` | `0x0233D0` | `0x807A22`, `0x804104`, `0x8079EC` | `0x807952`, `0x807994` |
| `0x010` | 19 | 44 | `b0[4]` | 2 | `0x0102` | `0x0233D0` | `0x807A22`, `0x804104`, `0x8079EC` | `0x807952`, `0x807994` |
| `0x010` | 19 | 41 | `b1[0]` | 8 | `0x4202` | `0x0233D0` | `0x807A22`, `0x804104`, `0x8079EC` | `0x807952`, `0x807994` |
| `0x010` | 19 | 40 | `b2[7]` | 1 | `0x0101` | `0x0233D0` | `0x807A22`, `0x804104`, `0x8079EC` | `0x807952`, `0x807994` |
| `0x010` | 19 | 43 | `b4[7]` | 1 | `0x0101` | `0x0233D0` | `0x807A22`, `0x804104`, `0x8079EC` | `0x807952`, `0x807994` |
| `0x010` | 19 | 39 | `b5[0]` | 15 | `0x1008` | `0x0233D0` | `0x807A22`, `0x804104`, `0x8079EC` | `0x807952`, `0x807994` |
| `0x010` | 19 | 45 | `b7[0]` | 15 | `0x1008` | `0x0233D0` | `0x807A22`, `0x804104`, `0x8079EC` | `0x807952`, `0x807994` |
| `0x030` | 6 | 2 | `b1[1]` | 2 | `0x0102` | `0x021D20` | `0x82C88C` | `0x807956` |
| `0x030` | 6 | 22 | `b2[0]` | 4 | `0x0102` | `0x021FEC` | `0x82C810`, `0x82C814`, `0x82C87C`, `0x82C880` | `0x807958`, `0x807992`, `0x8040DA` |
| `0x030` | 6 | 19 | `b2[4]` | 1 | `0x0101` | `0x023150` | `0x82C82C`, `0x82C830` | `0x807958` |
| `0x030` | 6 | 1 | `b2[7]` | 1 | `0x0101` | `0x023614` | `0x82C8FC`, `0x82C88C` | `0x807956` |
| `0x030` | 6 | 46 | `b3[0]` | 5 | `0x0102` | Polled / Unused | — | — |
| `0x030` | 6 | 38 | `b3[6]` | 1 | `0x0101` | `0x023180` | `0x82C834`, `0x82C838` | `0x807958` |
| `0x030` | 6 | 51 | `b4[5]` | 1 | `0x0101` | `0x022B94` | `0x82D2B0` | `0x807956` |
| `0x080` | 13 | 21 | `b0[5]` | 2 | `0x0102` | `0x023260` | `0x82C6C8`, `0x82C83C`, `0x82C840` | `0x80794C`, `0x807988`, `0x8040D4` |
| `0x080` | 13 | 7 | `b1[0]` | 10 | `0x1008` | Polled / Unused | — | — |
| `0x080` | 13 | 6 | `b2[0]` | 8 | `0x4202` | Polled / Unused | — | — |
| `0x080` | 13 | 5 | `b7[5]` | 2 | `0x0102` | Polled / Unused | — | — |
| `0x0C8` | 7 | 36 | `b1[1]` | 2 | `0x0102` | `0x02268C` | `0x82CED0`, `0x8080B7`, `0x8080B6`, `0x807E74`, `0x807CC8`, `0x807A94`, `0x807AE4`, `0x807D4A`, `0x82C810`, `0x82C814` | `0x807988`, `0x807956`, `0x8040D8` |
| `0x0C8` | 7 | 10 | `b1[3]` | 4 | `0x0102` | `0x021DBC` | `0x82CED0`, `0x8080BC` | `0x807958`, `0x80798E`, `0x8040D9` |
| `0x0C8` | 7 | 35 | `b3[0]` | 1 | `0x0101` | Polled / Unused | — | — |
| `0x0C8` | 7 | 12 | `b3[1]` | 1 | `0x0101` | `0x021ED4` | `0x82C694` | `0x807956` |
| `0x0C8` | 7 | 26 | `b4[0]` | 1 | `0x0101` | `0x022244` | `0x82CED0` | `0x807956` |
| `0x0C8` | 7 | 27 | `b4[1]` | 1 | `0x0101` | `0x022290` | `0x82CED0` | `0x807956` |
| `0x0C8` | 7 | 28 | `b4[2]` | 1 | `0x0101` | `0x0222DC` | `0x82CED0` | `0x807956` |
| `0x0C8` | 7 | 29 | `b4[3]` | 1 | `0x0101` | `0x022328` | `0x82CED0`, `0x82C87C`, `0x82C880`, `0x82D8CC`, `0x82D8D8` | `0x807956` |
| `0x0C8` | 7 | 30 | `b4[4]` | 2 | `0x0102` | `0x0223E4` | `0x82CED0` | `0x807956`, `0x807990` |
| `0x0C8` | 7 | 31 | `b4[6]` | 1 | `0x0101` | `0x022478` | `0x82CED0`, `0x82C87C`, `0x82C880`, `0x82D8CC`, `0x82D8D8` | `0x807956` |
| `0x0C8` | 7 | 32 | `b4[7]` | 1 | `0x0101` | `0x022534` | `0x82CED0`, `0x82C87C`, `0x82C880`, `0x82D8CC`, `0x82D8D8` | `0x807956` |
| `0x0C8` | 7 | 37 | `b5[3]` | 5 | `0x0102` | `0x02268C` | `0x82CED0`, `0x8080B7`, `0x8080B6`, `0x807E74`, `0x807CC8`, `0x807A94`, `0x807AE4`, `0x807D4A`, `0x82C810`, `0x82C814` | `0x807988`, `0x807956`, `0x8040D8` |
| `0x0C8` | 7 | 18 | `b7[0]` | 2 | `0x0102` | Polled / Unused | — | — |
| `0x0D0` | 20 | 20 | `b2[4]` | 4 | `0x0102` | `0x0236D0` | `0x82C6C8`, `0x82C874`, `0x82C878` | `0x807988`, `0x8040D4` |
| `0x138` | 15 | 8 | `b2[2]` | 2 | `0x0102` | Polled / Unused | — | — |
| `0x138` | 15 | 16 | `b4[5]` | 2 | `0x0102` | Polled / Unused | — | — |
| `0x140` | 17 | 23 | `b7[2]` | 2 | `0x0102` | `0x022134` | `0x82CEA8` | `0x807954` |
| `0x140` | 17 | 24 | `b7[4]` | 1 | `0x0101` | `0x0221B0` | `0x82CEA8` | `0x807954` |
| `0x140` | 17 | 25 | `b7[5]` | 1 | `0x0101` | `0x0221FC` | `0x82CEA8` | `0x807954` |
| `0x160` | 0 | 0 | `b4[3]` | 1 | `0x0101` | `0x021CF0` | `0x82C84C`, `0x82C850` | `0x807950` |
| `0x160` | 0 | 53 | `b7[0]` | 10 | `0x1008` | Polled / Unused | — | — |
| `0x17E` | 11 | 47 | `b6[0]` | 2 | `0x0102` | `0x022AD4` | `0x82D2B0` | `0x80795C` |
| `0x17E` | 11 | 50 | `b6[2]` | 5 | `0x0102` | `0x022B34` | `0x82D2B0` | `0x80795C` |
| `0x17E` | 11 | 48 | `b7[0]` | 6 | `0x0102` | `0x022B04` | `0x82D2B0` | `0x80795C` |
| `0x17E` | 11 | 49 | `b7[6]` | 2 | `0x0102` | `0x022B64` | `0x82D2B0` | `0x80795C` |
| `0x180` | 1 | 69 | `b1[0]` | 9 | `0x1008` | `0x02367C` | `0x82C884`, `0x82C888` | `0x807950` |
| `0x180` | 1 | 52 | `b3[0]` | 10 | `0x1008` | `0x022A34` | `0x82C6C8`, `0x805EB6` | `0x80794E`, `0x80799C` |
| `0x180` | 1 | 55 | `b5[0]` | 12 | `0x1008` | Polled / Unused | — | — |
| `0x190` | 2 | 64 | `b1[0]` | 15 | `0x1008` | `0x022BC4` | `0x82C6C8` | `0x80794E`, `0x80799C` |
| `0x190` | 2 | 65 | `b3[0]` | 15 | `0x1008` | `0x022D88` | `0x82C6C8` | `0x80794E`, `0x80799C` |
| `0x190` | 2 | 66 | `b5[0]` | 15 | `0x1008` | `0x022E80` | `0x82C6C8` | `0x80794E`, `0x80799C` |
| `0x190` | 2 | 67 | `b7[0]` | 15 | `0x1008` | `0x022F58` | `0x82C6C8` | `0x80794E`, `0x80799C` |
| `0x1A8` | 12 | 11 | `b6[5]` | 2 | `0x0102` | `0x0231E0` | `0x82CF40` | — |
| `0x1C0` | 4 | 17 | `b1[0]` | 2 | `0x0102` | `0x0230F4` | `0x82C818`, `0x82C81C` | `0x80794E` |
| `0x1E0` | 3 | 58 | `b0[0]` | 8 | `0x4202` | `0x022880` | `0x82C700`, `0x82C6C8` | `0x80794E` |
| `0x1E0` | 3 | 59 | `b1[0]` | 8 | `0x4202` | `0x0228D8` | `0x82C700`, `0x82C6C8` | `0x80794E` |
| `0x1E0` | 3 | 60 | `b2[0]` | 8 | `0x4202` | `0x022930` | `0x82C70C`, `0x82C6C8` | `0x80794E` |
| `0x1E0` | 3 | 61 | `b3[0]` | 8 | `0x4202` | `0x022988` | `0x82C70C`, `0x82C6C8` | `0x80794E` |
| `0x1E0` | 3 | 57 | `b5[0]` | 16 | `0x4408` | `0x023044` | `0x82C738`, `0x82C754`, `0x805EBA`, `0x82C734`, `0x82C750` | `0x80794E`, `0x80799C` |
| `0x1E0` | 3 | 54 | `b6[4]` | 2 | `0x0102` | `0x023044` | `0x82C738`, `0x82C754`, `0x805EBA`, `0x82C734`, `0x82C750` | `0x80794E`, `0x80799C` |
| `0x208` | 18 | 56 | `b1[0]` | 16 | `0x4408` | `0x023320` | `0x82C6C8`, `0x805EB8` | `0x80795A`, `0x807988` |
| `0x218` | 5 | 63 | `b7[2]` | 2 | `0x0102` | `0x022CC0` | `0x82C6C8` | `0x80794C`, `0x8040D4` |
| `0x218` | 5 | 62 | `b7[5]` | 2 | `0x0102` | `0x022CC0` | `0x82C6C8` | `0x80794C`, `0x8040D4` |
| `0x260` | 8 | 13 | `b3[4]` | 2 | `0x0102` | `0x021F04` | `0x82C798`, `0x82C79C` | `0x807988`, `0x807956` |
| `0x260` | 8 | 14 | `b5[5]` | 2 | `0x0102` | `0x021F04` | `0x82C798`, `0x82C79C` | `0x807988`, `0x807956` |
| `0x270` | 14 | 3 | `b0[2]` | 2 | `0x0102` | Polled / Unused | — | — |
| `0x310` | 9 | 9 | `b1[5]` | 1 | `0x0101` | `0x021D70` | `0x82CED0` | `0x807956` |
| `0x310` | 9 | 68 | `b3[0]` | 5 | `0x0102` | `0x0229E0` | `0x82C788`, `0x82C78C`, `0x82C790`, `0x82C794` | `0x807958` |
| `0x340` | 16 | 4 | `b7[0]` | 10 | `0x1008` | Polled / Unused | — | — |
| `0x360` | 10 | 33 | `b0[5]` | 1 | `0x0101` | `0x0225F0` | `0x82C8C0`, `0x82C88C` | `0x807956` |
| `0x360` | 10 | 34 | `b5[0]` | 24 | `0x1020` | Polled / Unused | — | — |
| `0x360` | 10 | 15 | `b6[6]` | 1 | `0x0101` | `0x0231B0` | `0x82C694`, `0x82C69C` | `0x807958` |

---

## 7. Verification Summary & Cross-Check Notes `[VERIFIED]`

1. **100% Binary/Disassembly Cross-Check:** All 14 UDS services (32 instances), 59 unique DIDs (58 Read + 10 Write, `0xFD08` write-only), 19 RoutineControl IDs (23 sub-handlers), 44 DTC slots (32 external Ford/UDS DTCs + 12 internal DEM buckets), 287 NVM/EEPROM blocks (`0x000..0x11E` + Flash Cal `0x2000`), 32 CAN0 hardware mailboxes, 24 RX / 5 TX CanIf IDs, 21 COM RX / 3 COM TX PDUs, and all 120 Vector COM signals were extracted programmatically from `F1FT-14F397-AG.block00.0x00010000.bin` and verified against `host.lst`.
2. **PduR Routing Verification:** Every one of the 21 Vector COM RX PDUs was routed through `PduR` (`0x000D6068` → `0x000D6084`) and passed 21/21 DLC boundary checks (`max_byte < DLC` across all 70 RX signals).
3. **Correction to Early Notes:** Prior exploratory notes assumed `0x000DA038` was directly indexed by SID; full disassembly of `0x00037060`/`0x00037090` confirms the 3-level Vector CANdesc indirection: `SID → 0x000DA829 (slot 0..13) → 0x000D9FA8 (service desc) → 0x000DA038 (instance 0..31)`.
