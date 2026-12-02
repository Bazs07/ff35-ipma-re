# Ford Focus Mk3.5 IPMA (`CSF2F0`) — M32R Host XCP-on-CAN & `MEAS` / `MeasFreeze` Telemetry Architecture

**Workstream:** `W1-M32R-XCP-MEAS`  
**Target ECU:** Ford Focus Mk3.5 IPMA (Continental A.D.C. GmbH `CSF2F0`, Renesas `M32192` big-endian host MCU + TI `TMS320DM6437` vision DSP)  
**Firmware:** `F1FT-14F397-AG` (`F1FT-14F397-AG.block00.0x00010000.bin`, base `0x00010000`, `937 528 B`) cross-checked against `host.lst`  
**Related:** [`m32r_uds_did_dtc_can.md`](m32r_uds_did_dtc_can.md) (CAN0 `0x63E`/`0x63F`, NVM Block `38`/`0x0026`, RTE RAM mirrors)

> **Confidence Tags:** Every address, table entry, struct offset, bitmask, and call site below is extracted directly from `F1FT-14F397-AG.block00.0x00010000.bin` and verified in `host.lst` (`[VERIFIED]`). Interpretive functional names where no ASCII string is embedded in ROM are tagged `[HYPOTHESIS]`.
>
> **Seed & Key Scope (`0xF8`/`0xF7`):** XCP `GET_SEED` / `UNLOCK` resource protection is documented factually (protocol frames, resource bitmasks, RAM state, and handler entry points only). No key material, constants, or derivation algorithms from `0x000A89D4` / `0x000A8A54` are extracted.

---

## Executive Summary & Master Subsystem Map `[VERIFIED]`

The `F1FT-14F397-AG` M32R host firmware contains **two completely independent measurement and telemetry pipelines** that share zero runtime queues or transport drivers, plus a third parallel pipeline on the TI DM6437 DSP (`MEAS_ASP`):

| Subsystem | Physical Transport | Master ROM Tables | Core Engine / Dispatcher Functions | Key RAM State | Default Production State |
|---|---|---|---|---|---|
| **1. Vector XCP-on-CAN (`XcpBasic` + `CanXcp` + `../src/xcp/xcp.c`)** | **HS-CAN (`CAN0`)** — RX `0x63F` (MB 8), TX `0x63E` (MB 3) | Event names/cycles `0x000E9EB8..0x000E9EE8`, CRC-16 CCITT `0x000E9EEC` | `0x000D07A4` (`XcpCommand`, 39 PIDs), `0x000D04D0` (`XcpEvent`), `0x000D06E0` (`XcpBackground`), `0x000CF488` (`XCP_v_Main`), `0x000CF9E4`/`0x000CFA58`/`0x000CFAF8`/`0x000CFB28` (`CanXcp`) | `0x0082F4F4..0x0082F62F` (`tXcpData`, 316 B incl. **256 B** DAQ/ODT/Queue pool), `0x0082F49C` (8×8 B RX FIFO), `0x00807DB0` (8 B TX buf), `0x0082F388` (272 B async NVM buf) | **Active at boot** (`0x000CF460` unconditional); `CONNECT` open, `ProtectionStatus = 0x1D` locks CAL/DAQ/STIM/PGM; `UPLOAD`/`SHORT_UPLOAD` unchecked |
| **2. M32R Host `MEAS` / `MeasFreeze` (Continental MTS)** | **M32192 `SIO1`** (~4 Mbps TX, 29.7 ms/frame budget) + **`SIO3`** (~460 kbps 40 B CRC-16 query) | 28-entry VA filter `0x000E2158`, 17-entry ID table `0x000E20D0`, 5-entry `.data` init `0x00011EC0` → `0x00805C4C`, 10-entry RTE table `0x000E87AC`, 64-entry DRI/HLA table `0x000E0600`, 16-entry `0x2005` table `0x000D47C0` | `0x00083088` (`MEASFreezeData`) → `0x000828D4`, `0x0008287C` (`MEASFreezeDataById`), `0x00082BD8` (`MEASFreezePriority`), `0x0008301C` (VA filter), `0x000A7FCC` (OSEK Task 3), `0x0008326C`/`0x00083360` (`SIO1` TX), `0x000835C0` (`SIO3` RX) | `0x00805124` (32-bit VA enable mask from **NVM Blk 38**), `0x0081EE68` (8×1256 B buffered ring = 10 048 B), `0x008215A8` (4×28 B zero-copy ring), `0x00821620` (`MEAS_Stats_t`, 124 B) | **Disabled by default** (NVM Blk 38 ROM default `0x000E234C` = **`0x00000000`** → all 169 `MEASFreeze` calls return `4` immediately) |
| **3. DSP `MEAS_ASP` (TI DM6437, parallel)** | **DM6437 `/MCASP`** (McASP serial MTS) + `/UART0` | DSP `MEASFreezeData` `0x811FCF40`, `TSK_MEAS_ASP` `0x811ED560` | Independent TI DSP/BIOS task & L2 rings `0x10800200..0x10804A00` (6×3 KB = 18 KB) | DSP L2 SRAM (`0x10800200..0x10804A00`) | Independent of M32R `SIO1` & XCP CAN |

---

## 1. Vector XCP-on-CAN (`0x63E` TX / `0x63F` RX) Measurement & Telemetry Architecture `[VERIFIED]`

Disassembly evidence: `0x00025650..0x000256C4` (`CanIf`↔`CanXcp` glue), `0x000CF460..0x000CFF34` (Continental `../src/xcp/xcp.c` + `CanXcp`), `0x000CFF34..0x000D14CC` (Vector `XcpBasic` core), ROM tables `0x000D4948..0x000D4D44` & `0x000E9E80..0x000EA0EC`.

### 1.1 CAN0 Hardware Mailboxes, `CanIf` Dispatch, & `CanXcp` Transport Layer `[VERIFIED]`

```mermaid
flowchart LR
    RX["CAN0 HW MB 8\nID 0x63F (DLC 8)"] --> CIF_RX["CanIf RX[2]\n0x000D4A94 -> 0x0002565C"]
    CIF_RX --> CX_RX["CanXcp_RxIndication\n0x000CF9E4\n8x8B FIFO @ 0x0082F49C"]
    CX_RX -- "SetEvent(Task 13, 0x08)" --> T13_RX["OSEK Task 13 (0x000ABFB4)\nCanXcp_RxMain (0x000CFA58)"]
    T13_RX --> XCMD["XcpCommand\n0x000D07A4\n(39 PIDs)"]
    T7["OSEK Task 7 (10 ms)\n0x000ABE2C"] -- "XCP_v_Main(10)" --> XEVT["XcpEvent(0)\n0x000D04D0"]
    XCMD --> XTX["ApplXcpSend\n0x000CFB28\n8B buf @ 0x00807DB0"]
    XEVT --> XTX
    XTX --> CIF_TX["0x000256A4 -> CanIf_Transmit\nPDU 1 (0x0002704C)"]
    CIF_TX --> MB3["CAN0 HW MB 3\nID 0x63E (DLC 8)"]
    MB3 -- "TX ISR -> CanIf TXConf[3]\n0x000D4A70 -> 0x00025650" --> CX_TX["CanXcp_TxConfirmation\n0x000CFB18\nSetEvent(Task 13, 0x10)"]
    CX_TX --> T13_TX["CanXcp_TxMain (0x000CFAF8)\n-> XcpSendCallBack (0x000D1224)"]
```

#### Hardware Mailbox & `CanIf` Table Entries (`0x000D4948`, `0x000D4A64`, `0x000D4A74`) `[VERIFIED]`

- **TX (`0x63E`):**
  - `CAN0` mailbox config table `0x000D4948` slot `3` (`0x000D4960`): `0x000303FF 0x063E0800` → **HW MB 3**, Full-CAN TX (`type=3`), Standard ID **`0x63E`**, DLC `8`.
  - `CanIf_TX[1]` (`0x000D4D2C`): `06 3E 00 03 08 03` → CAN ID `0x63E`, HTH `3`, DLC `8`, TX Confirmation upper-layer index **`3`**.
  - `CanIf` TX Confirmation table `0x000D4A64[3]` (`0x000D4A70`) = **`0x00025650`** → calls `CanXcp_TxConfirmation(0)` at **`0x000CFB18`**.
  - Transmit submitter **`0x000256A4`**: builds `PduInfoType { SduDataPtr = 0x00807DB0, SduLength = 8 }` on stack and calls `CanIf_Transmit(r4=1, r5=&pduInfo)` at **`0x0002704C`**.
- **RX (`0x63F`):**
  - `CAN0` mailbox config table `0x000D4948` slot `7` (`0x000D4980`): `0x000801FF 0x063F0800` → **HW MB 8** (MBs 6–7 are Basic-CAN RX for UDS `0x7DF`/`0x706`), Full-CAN RX (`type=1`), Standard ID **`0x63F`**, DLC `8`. *(Correction to `m32r_uds_did_dtc_can.md` §6.3 table row which listed table slot `7` as MB `7`: hardware mailbox index is `8`, matching `0x000D4B40 = 0x00080002`.)*
  - `CanIf_RX[2]` (`0x000D4C6E` = `00 00 08 04`, ID table `0x000D4CCA` = `06 3F`): upper-layer PDU `0`, DLC `8`, RX Indication callback index **`4`**.
  - `CanIf` RX Indication table `0x000D4A74[4]` (`0x000D4A94`) = **`0x0002565C`** (layout `0`) → copies 8 bytes from `CanSduPtr` onto stack, wraps `{ ?, ptr, 0 }`, and calls `CanXcp_RxIndication` at **`0x000CF9E4`**.

#### `CanXcp` Buffering & OSEK Task 13 Synchronization `[VERIFIED]`

| Function | Address | RAM / OSEK Interface | Behavior |
|---|---|---|---|
| `CanXcp_RxIndication` | `0x000CF9E4` | `0x0082F49C` (`+0x00` `readIdx`, `+0x01` `count`, `+0x04..+0x43` `buf[8][8]`) | Drops frame if `count >= 8`; otherwise copies 8 B to slot `(readIdx + count) % 8`, increments `count`, and calls `SetEvent(Task 13, 0x08)` (`0x0008C654(13, 8)`). |
| `CanXcp_RxMainFunction` | `0x000CFA58` | `0x0082F49C`, OSEK locks `0x0008BED4`/`0x0008BF44` (`0x82635A`/`0x82635B`) | Snapshot `n = count`; loops `n` times calling **`XcpCommand(&buf[readIdx])`** (`0x000D07A4`), advancing `readIdx = (readIdx + 1) % 8` and decrementing `count` under interrupt lock. |
| `ApplXcpSend` | `0x000CFB28` | `0x00807DB0..0x00807DB7` (8 B TX buf), `0x0082F4E0` (`txPending`) | Copies 8 B CTO/DTO into `0x00807DB0`, sets `0x0082F4E0 = 1`, calls `0x000256A4` (`CanIf_Transmit(1, ...)`). Clears `0x0082F4E0 = 0` if `CanIf_Transmit` returns non-zero. |
| `CanXcp_TxConfirmation` | `0x000CFB18` | OSEK `SetEvent(13, 0x10)` | Called from CAN TX ISR via `0x00025650`; signals Task 13 event bit `0x10` (`0x0008C654(13, 16)`). |
| `CanXcp_TxMainFunction` | `0x000CFAF8` | `0x0082F4E0` (`txPending`) | If `0x0082F4E0 != 0`, clears it and invokes **`XcpSendCallBack()`** (`0x000D1224`) to drain pending CRM → EV → DTO queue → block `UPLOAD` continuation. |

---

### 1.2 Complete XCP Command Dispatch Table (`0x000D07A4`, 39 Commands) `[VERIFIED]`

`XcpCommand(const uint8 *pCmd)` (`0x000D07A4..0x000D1220`) initializes `xcp.Crm[0] = 0xFF` (`PID_RES`) and `xcp.CrmLen = 1`.
- If `pCmd[0] == 0xFF` (`CONNECT`), it executes directly regardless of connection state.
- For all other PIDs, it verifies `xcp.SessionStatus & 0x20` (`SS_CONNECTED` at `0x0082F506`; else silently returns without response) and verifies `(xcp.SendStatus & 0x11) == 0` (no CRM already pending/in-flight; else sets `SessionStatus |= 0x10` and drops).
- A compiler-generated comparison ladder (`0x000D0864..0x000D0950`) checks PIDs from `0xCA` to `0xFE`. Any unlisted PID branches to `0x000D11F4` → **`0xFE 0x20`** (`ERR_CMD_UNKNOWN`).

| PID | Command | Handler | Lock Check (`0x82F50D`) | Verified Behavior & Exact Response Payload |
|---:|---|---|---|---|
| `0xFF` | `CONNECT` | `0x000D07CC` | None | Calls `0x000CF9D8` (lock reset); if `!(SessionStatus & 0x80)` calls `XcpFreeDaq()` & clears `SendStatus`; sets `ProtectionStatus = 0x1D`, `SessionStatus = 0x20`. **8 B resp:** `FF 15 C1 08 00 08 01 01` (`RESOURCE=CAL_PAG\|DAQ\|PGM`, `COMM_MODE_BASIC=Motorola BE\|AG=1B\|SLAVE_BLOCK\|OPTIONAL`, `MAX_CTO=8`, `MAX_DTO=8`, Ver `1.1`). |
| `0xFE` | `DISCONNECT` | `0x000D09A0` | None | Calls `XcpDisconnect()` (`0x000D0784`: clears `SS_CONNECTED`, calls `XcpStopAllDaq()`, resets `ProtectionStatus = 0x1D`, calls `0x000CF9CC`). **1 B resp:** `FF`. |
| `0xFD` | `GET_STATUS` | `0x000D09B0` | None | **6 B resp:** `[0xFF, SessionStatus (0x82F506), ProtectionStatus (0x82F50D), 0x00, 0x00, 0x00]` (config ID = `0x0000`). |
| `0xFC` | `SYNCH` | `0x000D0954` | None | Returns mandatory negative response **`FE 00`** (`ERR_CMD_SYNCH`, 2 B). |
| `0xFB` | `GET_COMM_MODE_INFO` | `0x000D0968` | None | **8 B resp:** `FF 00 01 00 08 00 00 17` (`COMM_MODE_OPTIONAL=0x01` Master Block Mode, `MAX_BS=8`, `MIN_ST=0`, `QUEUE_SIZE=0`, XCP driver ver `0x17`). |
| `0xF8` | `GET_SEED` | `0x000D09DC` | None | Rejects `mode==1` or multi-bit/invalid resource (`ERR_OUT_OF_RANGE 0x22`); accepts single bit `{0x01, 0x04, 0x08, 0x10}`. If already unlocked returns `len=0`; else calls `ApplXcpGetSeed` (`0x000CF834`, 4 B seed) → **6 B resp:** `[0xFF, 0x04, s0..s3]`. |
| `0xF7` | `UNLOCK` | `0x000D0A78` | None | Requires `len < 7` (else `ERR_SEQUENCE 0x29`). Calls `ApplXcpUnlock` (`0x000CF874`, expects `len==4`, validates via `0x000A8A54`, requires level `>=1` for `CAL_PAG`/`DAQ` and `>=2` for `STIM`/`PGM`). On failure calls `XcpDisconnect()` and returns `ERR_ACCESS_LOCKED 0x25`; on success clears unlocked bit in `0x82F50D` → **2 B resp:** `[0xFF, ProtectionStatus]`. |
| `0xF6` | `SET_MTA` | `0x000D0BA0` | **None** | Calls `ApplXcpGetPointer(ext=b3, addr=be32(b4..7))` (`0x000CF664`) and stores resolved 32-bit pointer to `xcp.Mta` (`0x0082F508`). **1 B resp:** `FF`. |
| `0xF5` | `UPLOAD` | `0x000D0C34` | **None** | Reads `n = b1` bytes from `xcp.Mta` via `0x000D0130` (checks virtual EEPROM `0x00900000..0x00902000`, else direct memory read), auto-incrementing `Mta`. If `n >= 8`, sends 7 B and sets `SessionStatus \|= 0x02` + `BlockLen = n - 7` for slave block continuation in `XcpSendCallBack` (`0x000D1274`). |
| `0xF4` | `SHORT_UPLOAD` | `0x000D0C70` | **None** | Rejects `n >= 8` (`ERR_OUT_OF_RANGE 0x22`). Resolves `ApplXcpGetPointer(b3, be32(b4..7))`, updates `Mta`, reads `n` bytes via `0x000D0130` → **`n+1` B resp:** `[0xFF, data...]`. |
| `0xF3` | `BUILD_CHECKSUM` | `0x000D0CB0` | **None** | Initializes `CheckSum = 0xFFFF` (`0x82F510`), checks `blockSize = be32(b4..7) < 0x10000` (else `ERR_OUT_OF_RANGE` with max `0x0000FFFF`), stores `CheckSumSize` (`0x82F50E`) and defers CRC-16 CCITT calculation (table `0x000E9EEC`, 256 B/tick) to `XcpBackground()` (`0x000D06E0`), which sends **8 B resp:** `[0xFF, 0x08 (XCP_CRC_16_CITT), 0, 0, be32(crc16)]`. |
| `0xF1` | `USER_CMD` | `0x000D11D4` | None | Calls Continental `ApplXcpUserService` (`0x000CF904`, asserts `b0==0xF1` and 4 B alignment in `../src/xcp/xcp.c:2073/2075`): sub-cmd `0` (`0x000CFB94`: set/validate memory range `0x82F4E4`/`0x82F4E8` via `0x000AA110`), sub-cmd `1` (`0x000CFC08`: BootNfo block lookup `0x00015B54`/`0x000160E4` → `0x82F4EC`), sub-cmd `2` (`0x000CFD28`: BootNfo metadata queries `0..5` — type/len/versions/CRC/header). |
| `0xF0` | `DOWNLOAD` | `0x000D0BC8` | `0x01` (`CAL_PAG`) | Writes `min(b1, 6)` bytes from `b2..7` to `Mta` via `0x000D00D8` (virtual EEPROM `0x00900000..0x00902000` or direct RAM write); stores remaining count in `BlockLen` (`0x82F50C`) for `DOWNLOAD_NEXT`. Responds only when `BlockLen == 0`. |
| `0xEF` | `DOWNLOAD_NEXT` | `0x000D0BB8` | `0x01` (`CAL_PAG`) | Verifies `b1 == BlockLen` (else `FE 29 <expected>`, `ERR_SEQUENCE`), then falls into `DOWNLOAD` (`0x000D0BC8`). |
| `0xEB` | `SET_CAL_PAGE` | `0x000D0AC0` | None | Calls `ApplXcpSetCalPage(seg=b2, page=b3, mode=b1)` (`0x000CF60C`): segment `0` only, page `0` or `1`, stores page into **`0x0082F498`**. |
| `0xEA` | `GET_CAL_PAGE` | `0x000D0ADC` | None | Calls `ApplXcpGetCalPage(seg=b2, mode=b1)` (`0x000CF5E4`): returns `0` (XCP mode 1) or `[0x82F498]` (ECU mode 2) in `b3`. **4 B resp.** |
| `0xE9` | `GET_PAG_PROCESSOR_INFO` | `0x000D0AFC` | None | **3 B resp:** `FF 01 00` (`MAX_SEGMENT = 1`, `PAG_PROPERTIES = 0`). |
| `0xE8` | `GET_SEGMENT_INFO` | `0x000D0B18` | None | Segment `0` only (`b2 < 1`); `mode=1` returns `MAX_PAGES=2` (`FF 02 00 00 00 00 00 00`); `mode=0`/`2` returns `0x00000000` in `b4..7`. **8 B resp.** |
| `0xE7` | `GET_PAGE_INFO` | `0x000D0B7C` | None | Segment `0`, page `< 2`; **3 B resp:** `FF 00 00`. |
| `0xE2` | `SET_DAQ_PTR` | `0x000D0F00` | None | Validates `daq=b3 < DaqCount`, `odt=b4`, `entry=b5`; sets `xcp.DaqPtr` (`0x0082F62C`) to flat ODT entry index. **1 B resp:** `FF`. |
| `0xE1` | `WRITE_DAQ` | `0x000D0F78` | `0x04` (`DAQ`) | Requires `size=b2` in `1..7` (else `ERR_OUT_OF_RANGE 0x22`). Resolves `ApplXcpGetPointer(ext=b3, addr=be32(b4..7))`, stores `size` in `pOdtEntrySize[DaqPtr]` and `addr` in `pOdtEntryAddr[DaqPtr]`, increments `DaqPtr`. **1 B resp:** `FF`. |
| `0xE0` | `SET_DAQ_LIST_MODE` | `0x000D0EB4` | None | Validates `daq=b3 < DaqCount`, `event=b5 < 2`, `prescaler=b6 == 1`, `priority=b7 == 0` (else `ERR_OUT_OF_RANGE 0x22`). Stores `EventList[event] = daq` (`0x0082F616`) and `DaqList[daq].flags = b1`. **1 B resp:** `FF`. |
| `0xDF` | `GET_DAQ_LIST_MODE` | `0x000D0E6C` | None | Validates `daq=b3 < DaqCount`. **8 B resp:** `[0xFF, flags, 0x00, 0x00, 0x00, 0x00, 0x01 (prescaler), 0x00]`. |
| `0xDE` | `START_STOP_DAQ_LIST` | `0x000D0FD8` | `0x04` (`DAQ`) | `mode=b1`: `0` = stop (`0x000D03EC`), `1` = start (sets `SELECTED` bit `0x01` + starts if `b1==0x40`? Note: `0x000D1020` checks `b1==0x40` for immediate start, else selects; returns `firstPid = DaqList[daq].firstOdt` in `b1`), `2` = select (sets `SELECTED` bit `0x01`, returns `firstPid` in `b1`). **2 B resp** for mode 1/2, **1 B** for stop. |
| `0xDD` | `START_STOP_SYNCH` | `0x000D1064` | `0x04` (`DAQ`) | `mode=b1`: `0` = `XcpStopAllDaq()` (`0x000D0494`), `1` = `XcpStartAllSelectedDaq()` (`0x000D0398`), `2` = `XcpStopAllSelectedDaq()` (`0x000D0440`). **1 B resp:** `FF`. |
| `0xDA` | `GET_DAQ_PROCESSOR_INFO` | `0x000D0CF4` | None | **8 B resp:** `[0xFF, 0x41 (DAQ_PROPERTIES: DYNAMIC\|OVERLOAD_MSB), be16(DaqCount), be16(2 = MAX_EVENT_CHANNEL), 0x00 (MIN_DAQ), 0x00 (DAQ_KEY_BYTE)]`. |
| `0xD9` | `GET_DAQ_RESOLUTION_INFO` | `0x000D0D28` | None | **8 B resp:** `FF 01 07 01 07 00 00 00` (`GRANULARITY_ODT_ENTRY_SIZE_DAQ=1`, `MAX_ODT_ENTRY_SIZE_DAQ=7`, `GRANULARITY_STIM=1`, `MAX_STIM=7`, `TIMESTAMP_MODE=0` — **no DAQ timestamps**). |
| `0xD7` | `GET_DAQ_EVENT_INFO` | `0x000D0D60` | None | Validates `ch = b3 < 2`. Sets `Mta` to event name string pointer (`0x000E9EB8[ch]`). **7 B resp:** `[0xFF, 0x04 (DAQ), 0x01 (MAX_DAQ_LIST), nameLen (0x0E9EE3[ch]), cycle (0x0E9EE5[ch]), 0x06 (UNIT=1ms), 0x00 (PRIO)]`. |
| `0xD6` | `FREE_DAQ` | `0x000D0DDC` | `0x04` (`DAQ`) | Calls `XcpFreeDaq()` (`0x000D0188`: clears `SS_DAQ`, zeroes 256 B pool `0x82F512`, resets `DaqCount/OdtCount/OdtEntryCount`, fills `EventList[0..1] = 0xFF`, resets queue). **1 B resp:** `FF`. |
| `0xD5` | `ALLOC_DAQ` | `0x000D0DF0` | None* | Calls `XcpAllocDaq(b3)` (`0x000D0280` → `XcpAllocMemory` `0x000D01D8`). *Note: requires prior `FREE_DAQ` which is `RM_DAQ`-locked.* |
| `0xD4` | `ALLOC_ODT` | `0x000D0E04` | None* | Calls `XcpAllocOdt(daq=b3, odtCount=b4)` (`0x000D02AC` → `XcpAllocMemory`). |
| `0xD3` | `ALLOC_ODT_ENTRY` | `0x000D0E28` | None* | Calls `XcpAllocOdtEntry(daq=b3, odt=b4, entryCount=b5)` (`0x000D0308` → `XcpAllocMemory`). |
| `0xD2` | `PROGRAM_START` | `0x000D10C0` | `0x10` (`PGM`) | Calls `0x000CF6D0` (returns `0` in APP) → always returns **`FE 31`** (`ERR_GENERIC`) in stock application. |
| `0xD1` | `PROGRAM_CLEAR` | `0x000D1118` | `0x10` (`PGM`) | Calls `0x000CF648` (returns `0xFF` in APP) → always returns **`FE 31`** (`ERR_GENERIC`) in stock application. |
| `0xD0` | `PROGRAM` | `0x000D116C` | `0x10` (`PGM`) | Calls `0x000CF650` (returns `0xFF` in APP) → always returns **`FE 31`** (`ERR_GENERIC`) in stock application. |
| `0xCF` | `PROGRAM_RESET` | `0x000D110C` | None | Calls `XcpDisconnect()` (`0x000D0784`) + `0x000CF658` → **`0x000AAE0C(5)`** (ECU reset). |
| `0xCC` | `PROGRAM_PREPARE` | `0x000D109C` | None | Calls **`0x000CF694`** (saves 18 B XCP session snapshot via `0x000D135C(0xCC)` into **`0x0082FFB0`** via `0x00016530`/`0x00016570`, then resets ECU via **`0x000AAE0C(6)`** into bootloader). |
| `0xCB` | `PROGRAM_FORMAT` | `0x000D11C8` | None | Returns positive `FF` (1 B no-op). |
| `0xCA` | `PROGRAM_NEXT` | `0x000D1148` | `0x10` (`PGM`) | Verifies `b1 == BlockLen`, falls into `PROGRAM` (`0x000D116C`). |

**Notable Unsupported XCP Commands** (return `0xFE 0x20` `ERR_CMD_UNKNOWN`): `GET_ID` (`0xFA`), `SET_REQUEST` (`0xF9`), `TRANSPORT_LAYER_CMD` (`0xF2`), `DOWNLOAD_MAX` (`0xEE`), `SHORT_DOWNLOAD` (`0xED`), `MODIFY_BITS` (`0xEC`), `CLEAR_DAQ_LIST` (`0xE3`), `GET_DAQ_CLOCK` (`0xDC`), `READ_DAQ` (`0xDB`), `GET_DAQ_LIST_INFO` (`0xD8`), `GET_PGM_PROCESSOR_INFO` (`0xCE`), `GET_SECTOR_INFO` (`0xCD`).

---

### 1.3 XCP Runtime State Variables & 256-Byte Dynamic DAQ/ODT RAM Pool `[VERIFIED]`

All core Vector `XcpBasic` state lives in a single **316-byte (`0x13C`)** `tXcpData` structure at **`0x0082F4F4..0x0082F62F`** (zeroed in `XcpInit` @ `0x000D12A4`), surrounded by `CanXcp` and Continental `xcp.c` globals:

| RAM Address | Offset (`xcp+`) | Size | Symbol / Purpose |
|---|---:|---:|---|
| `0x00807DB0` | — | 8 B | `CanXcp` TX PDU staging buffer passed to `CanIf_Transmit(1, ...)` (`0x000256A4`, `0x000CFB28`) |
| `0x0082F388` | — | 272 B | Continental async XCP-EEPROM worker struct (`+0x00` flags [bit 7=write, bit 6=internal], `+0x02` len, `+0x04` EE offset, `+0x06..0x105` 256 B buf, `+0x106` staged len, `+0x108` timestamp, `+0x10C` timeout count) |
| `0x0082F498` | — | 1 B | `g_xcpCalPage` (`0` = working RAM, `1` = reference ROM remap for `0x80612C..0x80612F` → `0x0EC408`) |
| `0x0082F499` | — | 1 B | `g_xcpPendingUnlockRes` (resource bit saved by `ApplXcpGetSeed` `0x000CF834`, checked & cleared by `ApplXcpUnlock` `0x000CF874`) |
| `0x0082F49C` | — | 68 B | `CanXcp` RX FIFO (`+0x00` `readIdx`, `+0x01` `count`, `+0x04..+0x43` `buf[8][8]`) |
| `0x0082F4E0` | — | 1 B | `CanXcp` TX in-flight flag (`1` while CAN MB 3 TX pending, cleared in `0x000CFAF8`) |
| `0x0082F4E4..F0` | — | 13 B | `USER_CMD` (`0xF1`) state: `0x82F4E4` start ptr, `0x82F4E8` end ptr, `0x82F4EC` BootNfo ptr, `0x82F4F0` valid flag |
| `0x0082F4F4` | `+0x000` | 8 B | `xcp.Crm[8]` — CTO positive/negative response payload |
| `0x0082F4FC` | `+0x008` | 1 B | `xcp.CrmLen` — CTO response byte count (`1..8`) |
| `0x0082F4FD` | `+0x009` | 8 B | `xcp.Ev[8]` — Event packet payload (`PID 0xFD`, `XcpSendEvent` `0x000D12C0`) |
| `0x0082F505` | `+0x011` | 1 B | `xcp.EvLen` — Event packet byte count |
| `0x0082F506` | `+0x012` | 1 B | **`xcp.SessionStatus`**: `0x20`=`SS_CONNECTED`, `0x40`=`SS_DAQ`, `0x10`=`SS_ERROR`/collision, `0x02`=block `UPLOAD` active, `0x80`=`SS_RESUME` |
| `0x0082F508` | `+0x014` | 4 B | **`xcp.Mta`** — current 32-bit Memory Transfer Address |
| `0x0082F50C` | `+0x018` | 1 B | `xcp.BlockLen` — remaining bytes in block `UPLOAD`/`DOWNLOAD`/`PROGRAM` |
| `0x0082F50D` | `+0x019` | 1 B | **`xcp.ProtectionStatus`** — locked resources bitmask (default **`0x1D`** = `CAL_PAG\|DAQ\|STIM\|PGM`) |
| `0x0082F50E` | `+0x01A` | 2 B | `xcp.CheckSumSize` — remaining bytes for `XcpBackground` CRC-16 |
| `0x0082F510` | `+0x01C` | 2 B | `xcp.CheckSum` — running CRC-16 CCITT value |
| **`0x0082F512`** | **`+0x01E`** | **256 B** | **`xcp.Daq.u.b[256]` — Dynamic DAQ / ODT / Send Queue RAM Pool** (`0x0082F512..0x0082F611`) |
| `0x0082F612` | `+0x11E` | 1 B | `xcp.Daq.DaqCount` — allocated DAQ lists |
| `0x0082F613` | `+0x11F` | 1 B | `xcp.Daq.OdtCount` — total allocated ODTs |
| `0x0082F614` | `+0x120` | 2 B | `xcp.Daq.OdtEntryCount` — total allocated ODT entries |
| `0x0082F616` | `+0x122` | 2 B | `xcp.Daq.EventList[2]` — DAQ list bound to Event 0 (`0x82F616`) and Event 1 (`0x82F617`), `0xFF` = unbound |
| `0x0082F618` | `+0x124` | 4 B | `xcp.Daq.pOdt` — pointer to ODT table (`4 B/ODT`: `u16 firstEntry, u16 lastEntry`) |
| `0x0082F61C` | `+0x128` | 4 B | `xcp.Daq.pOdtEntryAddr` — pointer to entry address table (`4 B/entry`: `u32 addr`) |
| `0x0082F620` | `+0x12C` | 4 B | `xcp.Daq.pOdtEntrySize` — pointer to entry size table (`1 B/entry`: `u8 size`) |
| `0x0082F624` | `+0x130` | 4 B | `xcp.pQueue` — pointer to DTO send queue (`9 B/slot`: `u8 len, u8 dto[8]`) |
| `0x0082F628` | `+0x134` | 1 B | `xcp.QueueSize` — DTO send queue capacity (`1..127`) |
| `0x0082F629` | `+0x135` | 1 B | `xcp.QueueLen` — DTOs currently queued |
| `0x0082F62A` | `+0x136` | 1 B | `xcp.QueueRp` — DTO send queue read pointer |
| `0x0082F62B` | `+0x137` | 1 B | `xcp.SendStatus` — `0x01` CRM_PEND, `0x04` EV_PEND, `0x10` CRM_REQ, `0x20` DTO_REQ, `0x40` EV_REQ |
| `0x0082F62C` | `+0x138` | 2 B | `xcp.DaqPtr` — active flat ODT entry cursor (`SET_DAQ_PTR`/`WRITE_DAQ`) |
| `0x0082FFB0` | — | 18 B | Bootloader warm-reset XCP session handoff buffer (`PROGRAM_PREPARE` `0x000CF694` → `0x000D135C`) |

#### Exact Dynamic DAQ Pool Sizing Formula (`XcpAllocMemory` @ `0x000D01D8`) `[VERIFIED]`

The entire DAQ configuration **plus** the DTO transmit queue shares a single **`256`-byte** pool (`0x0082F512..0x0082F611`):
$$\text{MetaBytes} = 3 \cdot N_{\text{DAQ}} + 4 \cdot N_{\text{ODT}} + 5 \cdot N_{\text{Entry}} + 3 \quad (\text{must be } < 256)$$
$$\text{QueueSize} = \min\!\left(127,\; \left\lfloor \frac{256 - \text{MetaBytes}}{9} \right\rfloor\right) \quad (\text{must be } \ge 1, \text{ else } \texttt{ERR\_MEMORY\_OVERFLOW = 0x30})$$

- Each **DAQ list descriptor** is **3 B** at `0x0082F512 + 3*daq`: `+0` = `lastOdt`, `+1` = `firstOdt`, `+2` = `flags` (`0x40` RUNNING, `0x01` SELECTED, `0x08` OVERLOAD → sets MSB `0x80` on next DTO PID at `0x000D05E8`).
- Each **ODT** is **4 B** (`u16 firstEntry, u16 lastEntry`, 2-byte aligned).
- Each **ODT entry** consumes **5 B** (`4 B` address at `pOdtEntryAddr`, 4-byte aligned + `1 B` size at `pOdtEntrySize`).
- **Practical ceiling:** With 1 DAQ list and 1 ODT (`3 + 4 + 3 = 10 B`) + minimum 1 send-queue slot (`9 B`), at most **`47` ODT entries** fit (`10 + 47×5 = 245 B`, leaving 11 B → `QueueSize = 1`). With 4 ODTs (28 B/cycle, 4 queue slots = 36 B), up to **`39` entries** fit.
- **No timestamps:** `GET_DAQ_RESOLUTION_INFO` reports `TIMESTAMP_MODE = 0`; DTO payload is `[PID (1 B), signal bytes (up to 7 B)]` packed by `XcpEvent` (`0x000D04D0`).

---

### 1.4 DAQ Event Channels, OS Scheduling, & `LowRateEvent50ms` Finding `[VERIFIED]`

ROM event tables at **`0x000E9EB8..0x000E9EE8`**:

| Channel | Name Ptr (`0x0E9EB8`) | Name String | Name Len (`0x0E9EE3`) | Cycle (`0x0E9EE5`) | Unit (`0x0D0D9C`) | Props (`0x0E9EE7`) | Runtime Trigger in `F1FT-14F397-AG` |
|---:|---|---|---:|---:|---|---|---|
| **0** | `0x000E9EC0` | `"HighRateEvent10ms"` | `17` (`0x11`) | `10` (`0x0A`) | `0x06` (1 ms) → **10 ms** | `0x04` (DAQ) | **ACTIVE:** OSEK Task 7 (`0x000ABE2C` → `0x000ABE58`) calls `XCP_v_Main(10)` (`0x000CF488`) every 10 ms → calls `XcpEvent(0)` (`0x000D04D0`) |
| **1** | `0x000E9ED2` | `"LowRateEvent50ms"` | `16` (`0x10`) | `50` (`0x32`) | `0x06` (1 ms) → **50 ms** | `0x04` (DAQ) | **NEVER TRIGGERED:** No caller in `F1FT-14F397-AG` ever invokes `XCP_v_Main(50)` or `XcpEvent(1)`! |

**Verification of all callers of `XcpEvent` (`0x000D04D0`) and `XCP_v_Main` (`0x000CF488`):**
- `XcpEvent` (`0x000D04D0`) has **1 caller** total: `0x000CF5C4` inside `XCP_v_Main` (`0x000CF488`), which loops `ch = 0..1` and fires `XcpEvent(ch)` only when `0x000E9EE5[ch] == r4`.
- `XCP_v_Main` (`0x000CF488`) has **3 callers** total:
  1. `0x000A952C` (OSEK Task 13 `0x000A9510`, `r4 = 1`): async virtual-EEPROM read/write worker (`0x0082F388`, 1000 ms timeout via `0x000AC2DC`).
  2. `0x000ABE58` (OSEK Task 7 `0x000ABE2C`, `r4 = 10`): triggers **`XcpEvent(0)` (`HighRateEvent10ms`)** every 10 ms alongside COM/UDS cyclic `0x000385F8`.
  3. `0x000ABFDC` (OSEK Task 13 `0x000ABFB4`, `r4 = 0`): calls **`XcpBackground()`** (`0x000D06E0`, incremental CRC-16 CCITT for `BUILD_CHECKSUM`).
- Consequently, although `GET_DAQ_EVENT_INFO(1)` and `SET_DAQ_LIST_MODE(..., event=1)` both succeed, **only Event Channel 0 (`10 ms`) actually emits DAQ frames at runtime** (`[VERIFIED]`). (There are no 20 ms or 60 ms XCP DAQ channels; 20 ms and 60 ms are `MEAS`/MTS cycle rates — see §2.1.)

---

### 1.5 Activation Conditions, Virtual EEPROM Window, & Calibration Page Remap `[VERIFIED]`

1. **No Feature/As-Built/UDS Session Gate:** `XCP_v_Init` (`0x000CF460`) is called unconditionally during startup (`0x000AB5C8` → `0x000A7908` → `0x000CF460`), and `CAN0` MB 8 (`0x63F`) / MB 3 (`0x63E`) are always active whenever HS-CAN is awake (`CanIf` normal mode).
2. **Resource Protection (`0x0082F50D`):** On `CONNECT` (`0xFF`) and `DISCONNECT` (`0xFE`), `ProtectionStatus` is forced to **`0x1D`** (`RM_CAL_PAG | RM_DAQ | RM_STIM | RM_PGM`).
   - **Locked behind `UNLOCK` (`0xF7`):** `DOWNLOAD` (`0xF0`), `DOWNLOAD_NEXT` (`0xEF`) [require `RM_CAL_PAG` cleared]; `FREE_DAQ` (`0xD6`), `WRITE_DAQ` (`0xE1`), `START_STOP_DAQ_LIST` (`0xDE`), `START_STOP_SYNCH` (`0xDD`) [require `RM_DAQ` cleared]; `PROGRAM_START`/`CLEAR`/`PROGRAM`/`PROGRAM_NEXT` [require `RM_PGM` cleared].
   - **Not checked against `ProtectionStatus`:** `CONNECT`, `DISCONNECT`, `GET_STATUS`, `GET_COMM_MODE_INFO`, `SET_MTA`, `UPLOAD`, `SHORT_UPLOAD`, `BUILD_CHECKSUM`, `USER_CMD`, `GET/SET_CAL_PAGE`, `GET_DAQ_PROCESSOR/RESOLUTION/EVENT_INFO`.
3. **Virtual EEPROM Window (`0x00900000..0x00902000`):**
   - `ApplXcpWrite` (`0x000CF6D4`, called by `0x000D00D8`) and `ApplXcpRead` (`0x000CF7D0`, called by `0x000D0130`) intercept any XCP address in `[0x00900000, 0x00902000]` (8 KB virtual EEPROM space = `addr - 0x00900000`, up to 256 B staged in `0x0082F388`).
   - Returns `2` (`XCP_CMD_PENDING`) to defer the response; Task 13 (`0x000CF488(1)`) executes NVM write (`0x0008A368`) or read (`0x00089124`) with a 1000 ms timeout (`0x3E8`), then sends the deferred CRM (`0x000D1480`) or error `0x24` (`0x000D145C`).
   - **Link to `MEAS`:** This virtual EEPROM window spans the exact 8 KB EEPROM containing **NVM Block 38 (`0x0026` @ EE `0x00EF`, 4 B)** — the `MEAS` enable bitmask!
4. **Calibration Page Remap (`0x000CF664`):** When `g_xcpCalPage` (`0x0082F498`) is set to `1` via `SET_CAL_PAGE(seg=0, page=1)`, addresses in `[0x0080612C, 0x00806130)` are remapped to ROM `0x000EC408 + (addr - 0x0080612C)`. All other addresses pass through verbatim.

---

## 2. M32R Host `MEAS` / `MeasFreeze` Internal Telemetry Registry `[VERIFIED]`

Disassembly evidence: `0x00082820..0x00083888` (`MEAS` core, rings, VA filter, `SIO1`/`SIO3` transport), `0x000A7FCC..0x000A8054` (OSEK Task 3), `0x000A9560..0x000A959C` (5-entry descriptor lookup), and all **169 `MEASFreeze` call sites across 45 functions**.

### 2.1 `MEASFreeze` Core Architecture, Packet Format, & `SIO1`/`SIO3` Transport `[VERIFIED]`

```mermaid
flowchart TD
    APP["45 M32R App Modules\n169 call sites\n(VDY, Lane 0x82A464, AHB/DRI,\nLKA, TSR, CALI, RTE, DEM, HPI)"] --> API["MEASFreezeData (0x00083088)\n-> 0x000828D4(pInfo, pData, cb, ext=0)"]
    ID_API["MEASFreezeDataById (0x0008287C)\nROM Table 0x000E20D0 (17 entries)\n(0 direct callers in stock)"] --> API
    API --> FILT{"VA Filter (0x0008301C)\n28-entry ROM table 0x000E2158\nvs RAM mask 0x00805124\n(NVM Blk 38, def 0x00000000)"}
    FILT -- "Disabled (Stock)" --> RET4["Return 4 (No-Op)"]
    FILT -- "Enabled (Bench/MTS)" --> ALIGN["4-Byte Align Check (0x00083004)\nLength Pad <<2 (0x00082FE4)"]
    ALIGN --> RING1["Buffered Ring @ 0x0081EE68\n8 slots x 1256 B (10 048 B)\nOSEK Res 6 | Event 0x01"]
    PRIO["MEASFreezePriority (0x00082BD8)\nStats 0x80050000 & Sync 0xFFFFFFFF"] --> RING2["Zero-Copy Ring @ 0x008215A8\n4 slots x 28 B\nOSEK Res 6 | Event 0x08"]
    FSYNC["Frame Sync (0x000136F8 / 0x0007D368)\nMEAS_CycleStart (0x00082DA8)\nEvent 0x04"] --> T3["OSEK Task 3 (0x000A7FCC)\nDrains Rings within 29.7 ms Window"]
    RING1 --> T3
    RING2 --> T3
    T3 --> SIO1["M32192 SIO1 TX (0x00800128)\n0x0008326C / 0x00083360\n~4 Mbps (2 us/byte, 29.7 ms budget)"]
    SIO3["M32192 SIO3 RX/TX\n0x000835C0 -> 0x00083204\n40 B CRC-16 Frames (~460 kbps)"] -. "Aux Query Channel" .-> T3
```

#### `MEASInfo_t` Input Struct (10 Bytes, Big-Endian) `[VERIFIED]`
- `+0x00 (u32)`: `VirtualAddress` — 32-bit Continental MTS virtual address (e.g., `0x20041500`).
- `+0x04 (u32)`: `Length` — payload length in bytes (rounded up to 4-byte multiple by `0x00082FE4`).
- `+0x08 (u8)`: `FuncID` — functional component ID (e.g., `2`=VDY, `5`=LDW/Lane, `7`=DRI/HLA, `9`=LKA, `139`=RTE).
- `+0x09 (u8)`: `FuncChannelID` — sub-channel index (`0..5`).

#### Continental MTS Packet Header Emitted into `0x0081EE68` (`0x00082948..0x00082A50`) `[VERIFIED]`
Each frozen block is prefixed by a **16-byte** standard header (or **24-byte** extended header if `r7 != 0`, unused by `0x00083088`):
- `+0x00 (u32)`: `VirtualAddress` (from `pInfo->VirtualAddress`)
- `+0x04 (u32)`: `PaddedLength` (4-byte aligned payload size)
- `+0x08 (u8)`: `0x00`
- `+0x09 (u8)`: **Hardcoded Cycle Rate (ms)** derived purely from `VirtualAddress & 0xFFFF0000` (`0x00082958..0x000829CC`):
  - `0x2001xxxx` (VDY) → **`20` ms** (`0x14`), cycle counter from `0x00805142` (`0x00082984`)
  - `0x2004xxxx` (Lane Model / LDW) → **`60` ms** (`0x3C`), cycle counter from `0x0080512E` (`0x000829B0`)
  - All other prefixes → **`30` ms** (`0x1E`), cycle counter from `0x0080512E` (`0x000829C0`)
- `+0x0A (u8)`: `0x00`
- `+0x0B (u8)`: `CycleCounter` (`[0x805142]` for `0x2001xxxx`, else `[0x80512E]`)
- `+0x0C (i16)`: `DeltaTimestamp` in 100 µs ticks (`0x000831AC`: `(now - t0) / ticksPerUs / 100`, re-baselined at every frame sync in `0x00082DD0`)
- `+0x0E (u8)`: `0x00`
- `+0x0F (u8)`: `ExtHdrLen` (`0` for 16 B header; `8` for 24 B header)
- *(Followed immediately by 32-bit word copy of `pData` at `0x00082A94..0x00082AB4`, then optional `pCallback()` invoked synchronously at `0x00082ABC`!)*

#### Error Return Codes & DEM Faults (`0x000828D4`) `[VERIFIED]`
- `0`: Success (`MEAS_OK`)
- `1`: Ring full (`MEAS_FULL_BUFFER` — increments drop counter `0x00821626`, logs DEM event **`0x1002`** via `0x0002D2F4`)
- `2`: Invalid ID `>= 17` in `MEASFreezeDataById` (`0x000828C0` — logs DEM event **`0x1001`**)
- `3`: `pData` not 4-byte aligned (`0x00083004` fails — logs DEM event **`0x1004`**)
- `4`: VirtualAddress not enabled in `0x00805124` (silent no-op, no DEM event)

#### Physical Transport & Frame-Budget Scheduler (`0x00083094..0x00083888`) `[VERIFIED]`
- **Startup Init (`MEAS_v_Init` @ `0x00082820`, called at start of OSEK Task 3 `0x000A7FD4`):**
  - Calls `0x0008350C` (`SIO3` init), reads **NVM Block 38 (`0x0026`, 4 B)** via `0x0008904C` into **`0x00805124`**.
  - Calls `0x00083094([0x805124])`: if non-zero, configures GPIO/SIO pins `0x802, 0x801, 0x800` + pin `54` (`0x00050BDC`), and if hardware/variant bit `0x0800` of `0x000A74AC()` is set, also pins `0x703, 0x702`.
  - If `[0x805124] != 0`, forcibly ORs in **`0x02000C00`** (auto-enabling `0x800Dxxxx`, `0x800Exxxx`, `0x800Fxxxx`).
- **High-Speed Data Link (`SIO1` @ `0x00800128`, channel `r4=1` in `0x000512CC`/`0x00051758`):**
  - Opened per frame by `0x00082DC4` → `0x000830F0`, setting a **`29 800 µs` (`0x7468`)** one-shot timer (`0x0004EBA4`) with expiry callback `0x000834C0` (closes `SIO1`, re-arms `SIO3` RX).
  - `0x00082DA8` (`MEAS_CycleStart`, called at camera frame sync `0x000136F8` and `0x0007D368`) transitions `0x00805230` (`1→2`), captures frame-start timestamp `0x0082169C`, and signals Task 3 Event `0x04`.
  - `0x0008326C` (buffered ring) and `0x00083360` (zero-copy ring) check `elapsed_us + len * 2 < 29 700 µs` (**2 µs/byte = 4 Mbps**). On budget overrun, returns `5` and Task 3 sleeps until next frame sync (`Event 0x04`).
- **Auxiliary Control/Telemetry Link (`SIO3` @ `0x00800148`, channel `r4=3`, `0x000835C0` → `0x00083204`):**
  - On 1-byte RX opcode (`0xA0`, `0xA1`, `0xA2`, `0xB0..0xB5`, `0xC0`, `0xC1`, `0xD1`, `0xDB`), packs up to 37 bytes (live VDY/dynamics via `0x000B49D8`/`0x000B4920` and RAM `0x008216EC..0x0082170C`), computes 16-bit CRC (`0x000A8C00`, seed `0x5555`), and transmits a **40-byte frame** over `SIO3` within a `5 600 µs` budget at `22 µs/byte` (~460 kbps).

---

### 2.2 Activation Gate & Complete 28-Entry Virtual-Address Filter Table (`0x000E2158`) `[VERIFIED]`

Checked by `0x0008301C(vaddr)` against RAM bitmask **`0x00805124`** (loaded from **NVM Block 38 / `0x0026`**, EEPROM `0x00EF`, ROM default `0x000E234C` = **`0x00000000`**).
- Addresses with `(vaddr & 0xFFFF0000) == 0x800A0000` are matched at **4 KB (`0xFFFFF000`)** granularity (entries `[15..25]`).
- All other addresses are matched at **64 KB (`0xFFFF0000`)** granularity.
- Each matched freeze increments its dedicated 32-bit byte counter in `MEAS_Stats_t` (`0x0082162C + idx * 4`, frozen at `0x80050000` and cleared by `0x00082BA4`).

| Idx | VA Prefix | Granularity | Bitmask (`0x805124`) | Auto-ON? | Active M32R Call Sites | Owning Subsystem / Module |
|---:|---|---|---|---:|---:|---|
| 0 | `0x20060000` | 64 KB | `0x00002000` (bit 13) | — | 67 | **DRI / HLA Light-Source & Bright-Spot Pipeline** (`0x00072394`, `0x00072A48`, `0x00072C14`) `[VERIFIED]` |
| 1 | `0x20010000` | 64 KB | `0x00000002` (bit 1) | — | 14 | **VDY Vehicle Dynamics Estimator (20 ms cycle)** (`0x000CDC9C`, `0x000CE18C`, `0x000CE6BC`) `[VERIFIED]` |
| 2 | `0x20020000` | 64 KB | `0x00000004` (bit 2) | — | 5 | **System / Power / Driver-Assist Supervisor** (`0x00045954`) `[HYPOTHESIS]` |
| 3 | `0x20050000` | 64 KB | `0x00000010` (bit 4) | — | 16 | **Camera Alignment / Calibration / TSR-Adjacent Pipeline** (`0x00017E28`) `[HYPOTHESIS]` |
| 4 | `0x20040000` | 64 KB | `0x00000008` (bit 3) | — | 10 | **Lane Model / LDW (60 ms cycle, incl. `0x82A464`)** (`0x0009A280`) `[VERIFIED]` |
| 5 | `0x80110000` | 64 KB | `0x00001000` (bit 12) | — | 5 | **Imager `MT9V024` Exposure / Histogram / Register Ctrl** (`0x0007CBF0`, `0x0007F238`) `[VERIFIED]` |
| 6 | `0x80000000` | 64 KB | `0x00000020` (bit 5) | — | 2 | **OS / Scheduler / Task Runtime Telemetry** (`0x000ABCAC`, `0x000A9AD4`) `[VERIFIED]` |
| 7 | `0x800E0000` | 64 KB | `0x00000800` (bit 11) | **Yes** | 1 | **Component Software Version Table (27 components @ `0x0E85AC`)** (`0x000ABC6C`) `[VERIFIED]` |
| 8 | `0x800F0000` | 64 KB | `0x02000000` (bit 25) | **Yes** | 1 | **Calibration / NVM Status Mirror (`0x82BBFC`)** (`0x000A7928`) `[VERIFIED]` |
| 9 | `0x800C0000` | 64 KB | `0x00000200` (bit 9) | — | 12 | **DEM / CAN / I2C / Cal-CRC Diagnostics** (`0x02AB08`..`0x0308E8`, `0x04B6E4`, `0x0A8F08`) `[VERIFIED]` |
| 10 | `0x80070000` | 64 KB | `0x00000100` (bit 8) | — | 0 | Reserved / unused on M32R host in `F1FT-14F397-AG` `[VERIFIED]` |
| 11 | `0x800D0000` | 64 KB | `0x00000400` (bit 10) | **Yes** | 2 | **Power / Supply / ADC (`0x821800`) & App Mode (`0x8064CC`)** (`0x00084694`, `0x00013EC4`) `[VERIFIED]` |
| 12 | `0x80120000` | 64 KB | `0x00000080` (bit 7) | — | 0 | Reserved / unused on M32R host in `F1FT-14F397-AG` `[VERIFIED]` |
| 13 | `0x80020000` | 64 KB | `0x00000040` (bit 6) | — | 2 | **Watchdog / Reset / Error Trace (`0x00087AD8`)** `[VERIFIED]` |
| 14 | `0x80130000` | 64 KB | `0x01000000` (bit 24) | — | 3 | **HPI / DSP IPC / Frame Sync Driver** (`0x0008E7B8`, `0x0008F40C`) `[VERIFIED]` |
| 15 | `0x800A0000` | **4 KB** | `0x00000001` (bit 0) | — | 1 | **RTE Shared Block 0 (`0x82D768`, 4×216 B rolling chunks)** (`0x000B4A70`) `[VERIFIED]` |
| 16 | `0x800A1000` | **4 KB** | `0x00004000` (bit 14) | — | 1 | **RTE AHB / System Output (`0x82CAFC`, 112 B)** (`0x000B0B44`) `[VERIFIED]` |
| 17 | `0x800A2000` | **4 KB** | `0x00008000` (bit 15) | — | 1 | **RTE Lane Output / VDY (`0x82C0DC`, 156 B)** (`0x000ACCCC`) `[VERIFIED]` |
| 18 | `0x800A3000` | **4 KB** | `0x00010000` (bit 16) | — | 1 | **RTE Camera Alignment / CALI (`0x82C178`, 152 B)** (`0x000AD1A0`) `[VERIFIED]` |
| 19 | `0x800A4000` | **4 KB** | `0x00020000` (bit 17) | — | 1 | **RTE Vehicle CAN / VDY Inputs (`0x82C6C8`, 452 B)** (`0x000AF3EC`) `[VERIFIED]` |
| 20 | `0x800A5000` | **4 KB** | `0x00040000` (bit 18) | — | 1 | **RTE AHB / Headlight State (`0x82C88C`, 564 B)** (`0x000B0344`) `[VERIFIED]` |
| 21 | `0x800A6000` | **4 KB** | `0x00080000` (bit 19) | — | 1 | **RTE HPI / DSP Status (`0x82CE44`, 20 B @ `0x800A6200`)** (`0x000B0F80`) `[VERIFIED]` |
| 22 | `0x800A7000` | **4 KB** | `0x00100000` (bit 20) | — | 1 | **RTE HPI Lane Consumer (`0x82D040`, 176 B)** (`0x000B1C88`) `[VERIFIED]` |
| 23 | `0x800A8000` | **4 KB** | `0x00200000` (bit 21) | — | 1 | **RTE HPI Lane / Alignment Staging (`0x82D0F0`, 392 B)** (`0x000B1E18`) `[VERIFIED]` |
| 24 | `0x800A9000` | **4 KB** | `0x00400000` (bit 22) | — | 1 | **RTE Navigation / TSR Input (`0x82D2B0`, 248 B)** (`0x000B2464`) `[VERIFIED]` |
| 25 | `0x800AA000` | **4 KB** | `0x00800000` (bit 23) | — | 1 | **RTE TSR Result Consumer (`0x82D3A8`, 4 B)** (`0x000B29D8`) `[VERIFIED]` |
| 26 | `0x20080000` | 64 KB | `0x04000000` (bit 26) | — | 9 | **LKA / LCA Lane Control (`0x0003AE20`)** `[VERIFIED]` |
| 27 | `0x20090000` | 64 KB | `0x08000000` (bit 27) | — | 5 | **AHB / Optical Self-Test & Function State (`0x0007AF30`)** `[VERIFIED]` |

*(Plus 2 priority/unfiltered `MEASFreezePriority` packets in `0x00082DD0`: `0x80050000` [`MEAS_Stats_t`, 124 B @ `0x00821620`] and `0xFFFFFFFF` [cycle sync, 4 B @ `0x00805128`]; 1 unreferenced `0xFFFF0000` call in `0x0007CC04` [4 B @ `0x008050B4`, rejected by `0x0008301C`]; and 1 wrapper call inside `MEASFreezeDataById` `0x0008287C` → total = **169** `bl` sites.)*

---

### 2.3 Static ROM & RAM `MEASInfo_t` Registry Tables `[VERIFIED]`

#### A. 17-Entry `MEASFreezeDataById` Table (`0x000E20D0`, 8 B/entry, `0x0008287C`) `[VERIFIED]`
Entry format: `[u32 VirtualAddress, u16 WordCount (bytes = words * 4), u8 FuncID, u8 FuncChannelID]`. Has 0 direct callers in stock `F1FT-14F397-AG` (VDY freezes its structs directly via `0x00083088`), documenting the canonical VDY virtual-address map:

| ID | VirtualAddress | Bytes (Words) | FuncID | Ch | Notes |
|---:|---|---:|---:|---:|---|
| 0 | `0x20010000` | 400 (100) | 0 | 20 | VDY Input / Control (direct freeze uses 440 B @ `0x82EF94`) |
| 1 | `0x20011000` | 152 (38) | 0 | 20 | VDY Output A (direct freeze uses 188 B @ `0x82F14C`) |
| 2 | `0x20012000` | 188 (47) | 0 | 20 | VDY Output B (`0x82F208`, 188 B) |
| 3 | `0x20013000` | 376 (94) | 0 | 20 | VDY Sub-filter 1 (`0x82DB10` via `0x000B6010`) |
| 4 | `0x20014000` | 376 (94) | 0 | 20 | VDY Sub-filter 2 (`0x82DF7C` via `0x000BA51C`, direct 392 B) |
| 5 | `0x20015000` | 316 (79) | 0 | 20 | VDY Sub-filter 3 (`0x82ECC8` via `0x000C4904`, direct 324 B) |
| 6 | `0x20016000` | 432 (108) | 0 | 20 | VDY Sub-filter 4 (`0x82DC88` via `0x000B6018`) |
| 7 | `0x20017000` | 92 (23) | 0 | 20 | VDY Internal block 7 |
| 8 | `0x20017400` | 192 (48) | 0 | 20 | VDY Internal block 8 |
| 9 | `0x2001A000` | 88 (22) | 0 | 20 | VDY Internal block 9 (`0x82EE50` via `0x000CD240`, direct 108 B) |
| 10 | `0x2001B000` | 0 (0) | 0 | 20 | Unused sentinel |
| 11 | `0x2001C000` | 720 (180) | 0 | 20 | VDY Internal block 11 |
| 12 | `0x2001C800` | 128 (32) | 0 | 20 | VDY NVM/Offsets (`0x82F2C4`, direct 172 B) |
| 13 | `0x2001E000` | 300 (75) | 0 | 20 | VDY Internal block 13 (`0x82DE38`, direct 324 B) |
| 14 | `0x2001E800` | 64 (16) | 0 | 20 | VDY Internal block 14 (`0x82E9AC`, direct 59 B) |
| 15 | `0x2001E900` | 48 (12) | 0 | 20 | VDY Internal block 15 |
| 16 | `0x20053000` | 1024 (256) | 0 | 30 | `0x2005` large block (`0x80731C`, 1024 B) |

#### B. 5-Entry Dynamic Lookup Table (`0x00805C4C`, initialized from ROM `.data` `0x00011EC0`, searched by `0x000A9560`) `[VERIFIED]`

| Slot | RAM Addr | ROM Init | VirtualAddress | Bytes | FuncID | Caller | Source Pointer (`pData`) |
|---:|---|---|---|---:|---:|---|---|
| 0 | `0x00805C4C` | `0x00011EC0` | `0x80000000` | 440 | 128 | `0x000ABCE0` (`0x000ABCAC`) | `0x0082BCE4` (via `0x000A9590`, OS/system status) |
| 1 | `0x00805C58` | `0x00011ECC` | `0x80008000` | 12 | 128 | `0x000A9B74` (`0x000A9AD4`) | `0x0082BFB0` (system/task heartbeat) |
| 2 | `0x00805C64` | `0x00011ED8` | `0x800E1000` | 160 | 128 | `0x000ABC94` (`0x000ABC6C`) | **ROM `0x000E85AC`** (27-component SW version table `01..1B`) |
| 3 | `0x00805C70` | `0x00011EE4` | `0x800C2008` | 216 | 128 | `0x000A8F38` (`0x000A8F08`) | `0x00805B3C` (calibration/CRC diagnostics) |
| 4 | `0x00805C7C` | `0x00011EF0` | `0x800F3000` | 124 | 128 | `0x000A7954` (`0x000A7928`) | `0x0082BBFC` (via `0x000A7920`, NVM/cal status) |

---

### 2.4 Complete Module-by-Module `MeasFreeze` Publishing Catalog (All 169 Call Sites) `[VERIFIED]`

#### 1. Lane Model / LDW (`0x2004xxxx`, `FuncID = 5`, 60 ms Cycle — `0x0009A280` called from `0x0009A150`) `[VERIFIED]`
All 10 lane-model measurement structs are frozen sequentially by `0x0009A280` (`r4..r7` + 6 stack pointers from `0x00099DD0..0x0009A150`), including the primary lane model struct at **`0x0082A464`**:

| Call Site | VirtualAddress | Bytes | FuncID | Ch | Source RAM (`pData`) | Notes |
|---|---|---:|---:|---:|---|---|
| `0x0009A2C0` | `0x20040000` | 176 | 5 | 0 | `0x0082A010` (`r12`) | Lane model input/context A |
| `0x0009A2D8` | `0x20040100` | 32 | 5 | 0 | `*(sp+0x58)` (caller `r5`) | Lane model input/context B |
| `0x0009A2F0` | `0x20040200` | 24 | 5 | 0 | `0x0082A0E0` | Lane geometry / config header |
| `0x0009A30C` | `0x20041000` | 88 | 5 | 1 | `0x0082AABC` (`r10`) | Lane tracker internal state A |
| `0x0009A32C` | `0x20041100` | 532 | 5 | 2 | `0x0082AC64` (`r8`) | Lane tracker full state buffer |
| `0x0009A34C` | `0x20041200` | 140 | 5 | 1 | `0x0082AE78` | Lane model output/staging A (copied from `r9` + `0x82AEB0`) |
| `0x0009A368` | `0x20041300` | 40 | 5 | 2 | `0x0082AF04` | Lane model output/staging B (populated by `0x0009A3D0`) |
| `0x0009A388` | `0x20041400` | 196 | 5 | 1 | `0x0082AA94` | Lane boundary / corridor state |
| **`0x0009A3A0`** | **`0x20041500`** | **72** | **5** | **1** | **`0x0082A464`** | **Primary M32R Lane Model Struct (`0x82A464`)** |
| `0x0009A3B8` | `0x20041600` | 20 | 5 | 1 | `*(0x0082AFC4)` (ret of `0x00096B00`) | Lane model status / summary |

#### 2. VDY Vehicle Dynamics Estimator (`0x2001xxxx`, `FuncID = 2`, 20 ms Cycle — `0x000CDC9C`, `0x000CE18C`, `0x000CE6BC`) `[VERIFIED]`
Note: `0x000CDC9C` also logs cycle start/end via `0x000E9E84` (`0x000CDFDC` / `0x000CDFEC` → `0x0008414C(14, 0x20010001/2)`).

| Call Site(s) | VirtualAddress | Bytes | FuncID | Ch | Source RAM (`pData`) | Callback |
|---|---|---:|---:|---:|---|---|
| `0x0CDD38`, `0x0CE208` | `0x20010000` | 440 | 2 | 0 | `0x0082EF94` | `0` / `0x000CE6A4` |
| `0x0CDDB4`, `0x0CE270` | `0x20011000` | 188 | 2 | 0 | `0x0082F14C` | `0` / `0x000CE6A4` |
| `0x0CDD88`, `0x0CE23C` | `0x20012000` | 188 | 2 | 0 | `0x0082F208` | `0x000CE6A4` |
| `0x0CE76C` | `0x20013000` | 376 | 2 | 0 | `0x0082DB10` (`0x000B6010`) | `0x000CE6A4` |
| `0x0CE808` | `0x20014000` | 392 | 2 | 0 | `0x0082DF7C` (`0x000BA51C`) | `0x000CE6A4` |
| `0x0CE7D4` | `0x20015000` | 324 | 2 | 0 | `0x0082ECC8` (`0x000C4904`) | `0x000CE6A4` |
| `0x0CE7A0` | `0x20016000` | 432 | 2 | 0 | `0x0082DC88` (`0x000B6018`) | `0x000CE6A4` |
| `0x0CE838` | `0x2001A000` | 108 | 2 | 0 | `0x0082EE50` (`0x000CD240`) | `0x000CE6A4` |
| `0x0CE738` | `0x2001C800` | 172 | 2 | 0 | `0x0082F2C4` (magic `0x697DA4B5`) | `0` |
| `0x0CE86C` | `0x2001E000` | 324 | 2 | 0 | `0x0082DE38` | `0x000CE6A4` |
| `0x0CE89C` | `0x2001E800` | 59 | 2 | 0 | `0x0082E9AC` | `0x000CE6A4` |

#### 3. RTE Inter-Component Shared State (`0x800Axxxx`, `FuncID = 139`, ROM Table `0x000E87AC..0x000E8823`) `[VERIFIED]`
This is the primary bridge publishing **AHB, VDY, Lane/LDW, CALI, HPI, and TSR** shared RAM structs (the same structs read by UDS DIDs `0x41B5`, `0xFD02..FD04`, `0xFD17..FD1D` and CAN builders `0x0A5`/`0x1B5`/`0x298`):

| Call Site | ROM Desc | VirtualAddress | Bytes | FuncID | Source RAM (`pData`) | Subsystem (Cross-Ref `m32r_uds_did_dtc_can.md`) |
|---|---|---|---:|---:|---|---|
| `0x000B4ABC` | Stack (`0x0B4A70`) | `0x800A0000..+0x288` | 4×216 | 0 | `0x0082D768` (864 B, rolling) | RTE Calibration/Config mirror (`cb=0x000B4A6C`) |
| `0x000B0B50` | `0x000E87DC` | `0x800A1000` | 112 | 139 | `0x0082CAFC` | AHB / System RTE Output (adjacent to `0x82CAE0`/`0x82CAEC`) |
| `0x000ACCD8` | `0x000E87AC` | `0x800A2000` | 156 | 139 | `0x0082C0DC` | VDY / Lane Operational Counters (`0x82C104`, DID `0xFD04`) |
| `0x000AD1AC` | `0x000E87B8` | `0x800A3000` | 152 | 139 | `0x0082C178` | Camera Alignment / CALI RTE state |
| `0x000AF3F8` | `0x000E87C4` | `0x800A4000` | 452 | 139 | `0x0082C6C8` | Vehicle Dynamics / Wheel Speed / Yaw CAN RX RTE (`0x180`/`0x190`/`0x1E0`/`0x208`) |
| `0x000B0350` | `0x000E87D0` | `0x800A5000` | 564 | 139 | `0x0082C88C` | **AHB / Headlight Live State** (`0x298` TX signals, DID `0xFD02`) |
| `0x000B0F8C` | `0x000E87E8` | `0x800A6200` | 20 | 139 | `0x0082CE44` | HPI / DSP IPC Status RTE |
| `0x000B1C88` | `0x000E87F4` | `0x800A7000` | 176 | 139 | `0x0082D040` | **HPI Lane Consumer** (`0x000B1C88`, adjacent to DID `0xFD17..FD19`) |
| `0x000B1E24` | `0x000E8800` | `0x800A8000` | 392 | 139 | `0x0082D0F0` | HPI Alignment / Camera Output Staging (`0x82D0E4`, DID `0x41BB`) |
| `0x000B2470` | `0x000E880C` | `0x800A9000` | 248 | 139 | `0x0082D2B0` | **Navigation / TSR Input State** (`0x17E` GPS, DID `0xFD1C`) |
| `0x000B29E4` | `0x000E8818` | `0x800AA000` | 4 | 139 | `0x0082D3A8` | **TSR Result Consumer Header** (`TSR_result_consumer` `0x000D291C`) |

#### 4. LKA / LCA Lane Control (`0x2008xxxx`, `FuncID = 9`, `0x0003AE20`, 9 Calls) `[VERIFIED]`
- `0x20080000` (36 B @ `0x008098C4`), `0x20081000` (40 B @ `0x008098E8`), `0x20082000` (1220 B @ `0x008041BC`), `0x20083000` (1 B @ `0x008041B8`), `0x20084000` (1128 B @ `0x00808FF8`), `0x20085000` (1124 B @ `0x00809460`), `0x20086000` (12 B @ `0x00809910`), `0x20087000` (32 B @ `0x0080991C`), `0x20088000` (4 B @ `0x008041B4`); last 7 use completion callback `0x0003B074`.

#### 5. AHB / HLA / DRI Light-Source Pipeline (`0x2006xxxx`, `FuncID = 7`, 67 Calls; `0x2009xxxx`, `FuncID = 10`, 5 Calls) `[VERIFIED]`
- **`0x2006xxxx` (`0x00072394` [63 calls], `0x00072A48` [2], `0x00072C14` [2], ROM table `0x000E0600..0x000E0903`):** 64 unique VAs spanning `0x20060000..0x2006F52C` (from `0x008050A0`, `0x0080B968..0x0080E267`, plus 3 dynamic 1028 B image-row/ROI buffers `0x20066000`/`0x20066500`/`0x20066A00` dereferenced from `*(0x0080E19C+0x20)`, `*(0x0080E1E0+0x20)`, `*(0x0080E224+0x20)` with `-2` alignment fixup for 4-byte alignment).
- **`0x2009xxxx` (`0x0007AF30`, called from `0x0007B340` / `0x0007CBA4`, AHB/Optical):** `0x20090000` (56 B @ `0x008193EC`), `0x20091000` (28 B @ `0x00819424`), `0x20092000` (180 B @ `0x00819440`), `0x20093000` (28 B @ `0x008194F4`), `0x20095000` (40 B @ `0x00819510`).

#### 6. Remaining Application & BSW Modules (`0x2005`, `0x2002`, `0x800C`, `0x800D`, `0x8011`, `0x8013`, `0x8002`) `[VERIFIED]`
- **`0x2005xxxx` (`0x00017E28`, `FuncID = 6`, ROM `0x000D47C0..0x000D487F`, 16 calls):** `0x20050100` (24 B @ `0x807908`), `0x20051000` (1228 B @ `0x8069D0`), `0x20052000` (36 B @ `0x806E9C`), `0x20053000` (1024 B @ `0x80731C`), `0x20054000..0x20054900` (10 structs @ `0x806940..0x807060`), `0x20055000` (600 B @ `0x80707C`), `0x20055500` (72 B @ `0x8072D4`).
- **`0x2002xxxx` (`0x00045954`, `FuncID = 3`, ROM `0x000DA994..0x000DA9CF`, 5 calls):** `0x20025000` (88 B @ `0x80997C`, ch 1), `0x20025100` (244 B @ `0x8099D4`, ch 2), `0x20025200` (88 B @ `0x809AC8`, ch 3), `0x20025300` (12 B @ `0x809B20`, ch 4), `0x20029900` (64 B @ `0x80993C`, ch 5).
- **`0x800Cxxxx` (DEM / CAN / I2C, `FuncID = 140/141`, 11 calls + `0x800C2008` above):** `0x800C0000` (560 B @ `0x807E80`, `0x02AB08`/`0x02AB5C`), `0x800C1000` (240 B @ `0x808C78`, `0x030894`/`0x0308E8`), `0x800C2000` (4 B stack, `0x0308E8`), `0x800C3000` (4 B stack, `0x02D3D0`), `0x800C4000` (2800 B @ `0x8080D0`, `0x02D3D0`), `0x800C5000` (72 B @ `0x808BCC`, `0x02E0D8`), `0x800C6000` (8 B @ `0x8080B8`, `0x02BF78`), `0x800C8000` (16 B stack, `0x04B6E4`), `0x800C8100` (36 B @ `0x809B4C`, `0x04B6E4`).
- **`0x800Dxxxx` (Power / System Mode, `FuncID = 142/143`, 2 calls):** `0x800D0000` (40 B @ `0x821800`, `0x084694` ADC/supply monitor), `0x800D1000` (96 B @ `0x8064CC`, `0x013EC4` app mode).
- **`0x8011xxxx` (Imager `MT9V024`, `FuncID = 148`, 5 calls):** `0x80110000` (96 B @ `0x81EA94`), `0x80110080` (12 B @ `0x81EC54`), `0x80110100` (88 B @ `0x81EB34`, priority `0x00082BD8`), `0x80110200` (512 B @ `0x81953C`), `0x80110400` (64 B @ `0x81EAF4`).
- **`0x8013xxxx` (HPI / DSP IPC, `FuncID = 150`, 3 calls):** `0x80130000` (48 B @ `0x829170`), `0x80130080` (84 B @ `0x8291A0`), `0x80130200` (1220 B @ `0x828CAC`).
- **`0x8002xxxx` (Watchdog / Error Trace, `FuncID = 130`, 2 calls):** `0x80020000` (144 B stack, `0x087AD8`), `0x80022000` (16 B stack, `0x087AD8`).

---

### 2.5 Cross-Subsystem Relationship: XCP-on-CAN vs M32R `MEAS` vs DSP `MEAS_ASP` `[VERIFIED]`

1. **M32R `MEAS` ↔ Vector XCP-on-CAN:**
   - **No runtime data path between them:** `MEASFreezeData` (`0x00083088`) never writes into XCP DAQ/DTO buffers, and `XcpEvent` (`0x000D04D0`) reads raw M32R memory directly via `pOdtEntryAddr[]` rather than through `MEAS` virtual addresses.
   - **Two indirect bridges exist:**
     1. *Same underlying RAM structs:* Because XCP `UPLOAD`/`SHORT_UPLOAD` and DAQ `WRITE_DAQ` take raw 32-bit M32R addresses, an XCP master can directly inspect any of the RAM structs published to `MEAS` (e.g., lane model `0x0082A464`, AHB RTE `0x0082C88C`, VDY `0x0082EF94`, TSR `0x0082D2B0`, `MEAS` mask `0x00805124`).
     2. *`MEAS` activation via XCP virtual EEPROM:* XCP's virtual EEPROM window (`0x00900000..0x00902000`, `0x000CF6D4`/`0x000CF7D0`) maps directly onto the 8 KB EEPROM containing **NVM Block 38 (`0x0026` @ `0x00EF`)**, which supplies the `0x00805124` `MEAS` enable mask on boot.
2. **M32R `MEAS` ↔ TI DM6437 DSP `MEAS_ASP`:**
   - Both CPUs run independent instances of Continental's `MEASFreezeData` MTS protocol (M32R `0x00083088` → M32192 `SIO1` 4 Mbps; DSP `0x811FCF40` → `TSK_MEAS_ASP` `0x811ED560` → 6×3 KB L2 rings `0x10800200..0x10804A00` → DM6437 `/MCASP`), synchronized to the same camera frame boundary (`0x000136F8`/`0x0007D368` on M32R) so an external Continental MTS/XCP bench harness can merge both serial streams using their disjoint VirtualAddress spaces (`[VERIFIED]` for architecture & peripherals; `[HYPOTHESIS]` for external MTS combiner harness).

---

## 3. Verification Summary `[VERIFIED]`

1. **100% XCP Disassembly Coverage:** All 39 XCP command handlers (`0x000D07A4..0x000D1220`), `CanIf` callback tables (`0x000D4A64[3]`, `0x000D4A74[4]`), `CAN0` mailboxes (MB 3 = `0x63E`, MB 8 = `0x63F`), `tXcpData` (316 B @ `0x0082F4F4`, 256 B DAQ/ODT/Queue pool @ `0x0082F512`), ROM event tables (`0x000E9EB8..0x000E9EE8`), and OSEK Task 7 / Task 13 call sites were verified directly in `host.lst` and `F1FT-14F397-AG.block00.0x00010000.bin`.
2. **100% `MEASFreeze` Call-Site Coverage:** All **169** `bl` sites to `0x00083088` (`MEASFreezeData`) and `0x00082BD8` (`MEASFreezePriority`) across **45 functions**, all **28** filter table entries (`0x000E2158`), all **17** ID-table entries (`0x000E20D0`), all **5** `.data` lookup entries (`0x00011EC0` → `0x00805C4C`), and all **10** RTE descriptors (`0x000E87AC`) were extracted and cross-checked.
3. **Key Architectural Findings Highlighted:**
   - XCP `LowRateEvent50ms` (Event 1) is advertised in ROM but **never triggered** in stock `F1FT-14F397-AG` (only `HighRateEvent10ms` fires via Task 7).
   - M32R `MEAS` is completely disabled in production by **NVM Block 38 (`0x0026`) = `0x00000000`** and outputs over **M32192 `SIO1`** (~4 Mbps), completely separate from XCP-on-CAN and DSP `/MCASP` `MEAS_ASP`.
