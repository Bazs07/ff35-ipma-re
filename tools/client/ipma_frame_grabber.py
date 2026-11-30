#!/usr/bin/env python3
"""Focus Mk3.5 IPMA (CSF2F0, ECU 0x706/0x70E) Raw Frame Grabber v2 OBD-II / ISO-TP Client.

Talks to the patched M32R EXE (`F1FT-14F397-AG_FRAMEGRABBER.VBF`,
`F1FT-14F397-AG_TIER0_FRAMEGRABBER.VBF`, or `F1FT-14F397-AG_TIER0_FG_NV1p5x.VBF`)
over HS-CAN (500 kbps, ISO-TP):
  - TX CAN ID: 0x706 (IPMA physical UDS request)
  - RX CAN ID: 0x70E (IPMA physical UDS response)

Protocol (ISO 14229-1 single-buffer mode matching Vector CANdesc 160 B buffer):
  - 0x35 RequestUpload:  [0x35, DFI, 0x44, addr[3..0], size[3..0]]
      * DFI = 0x01: M32R RAM/Flash direct read (e.g. DRI strip 0x0081983C, 0x4000 B)
      * DFI = 0x02: DSP DDR2/L2 via HPI 0x4F3EC (e.g. CCDC frame 0x80000E00, 0x0B0400 B)
      * Positive response: [0x75, 0x20, 0x00, 0x9E] (maxBlockLen = 158 = SID + BSC + 156 B)
  - 0x36 TransferData:   [0x36, blockSequenceCounter (1..255, 0, 1, ...)]
      * Positive response: [0x76, BSC, <up to 156 payload bytes>]
      * For DFI=0x02 (DSP HPI): M32R receives 32-bit LE DSP words as BE32 words, so each
        4-byte word is byte-swapped (`bswap32`) on the host to recover exact DSP LE bytes!
  - 0x37 RequestTransferExit: [0x37] -> [0x77]

Verified DSP CCDC 7-Buffer Ring & 4-Slot Pinned FIFO (`F1FT-14F397-BE`, WS7):
  - 7 contiguous DDR2 frame buffers: 0x80000E00 + k * 0x0B0400 (k = 0..6)
  - 7 packet descriptors (64 B each): 0x80000C08 + k * 0x40 (pixel_buf @ pkt_ptr + 0x08)
  - Resolution: 752 x 480, 10-bit raw sensor data unpacked in uint16_t LE (0..1023)
  - Stride: 1504 bytes/line (752 * 2), total frame = 721,920 bytes (0x0B0400)
  - Pinned ready-frame FIFO @ 0x80000100 (4 x 12 B: {FrameCnt, lines_m1, pkt_ptr})
  - Next FIFO write index @ 0x80A57700 (u32, DP[848]); latest completed slot = (idx - 1) & 3
  - T3.0 DSP smoke-test block @ 0x80A70000 (64 B, magic = 0x54333021 "T30!")

Examples:
  # Tore-free pinned FIFO grab (reads 0x80A57700 + 0x80000100 -> pkt_ptr+8 -> 7-buf check)
  python ipma_frame_grabber.py --interface socketcan --channel can0 dsp-frame --auto-fifo --out frame0

  # Fixed buffer index or explicit DDR2 address grab
  python ipma_frame_grabber.py --interface socketcan --channel can0 dsp-frame --buf 0 --out frame0
  python ipma_frame_grabber.py --interface socketcan --channel can0 dsp-frame --addr 0x80000E00 --out frame0

  # Read & decode T3.0 DSP smoke-test signature block @ 0x80A70000 (64 B)
  python ipma_frame_grabber.py --interface socketcan --channel can0 --read-t30-smoke

  # Grab M32R 21-line DRI strip (0x81983C, 16 KiB)
  python ipma_frame_grabber.py --interface slcan --channel COM4 dri --out dri_strip.bin

  # Arbitrary memory dump (DSP DDR2/L2 or M32R RAM/Flash)
  python ipma_frame_grabber.py --interface vector --channel 0 dump --window dsp --addr 0x80000100 --size 0x30

  # Offline self-test (ISO-TP, bswap32, BSC 255->0 wrap, 7-buf FIFO + wrap 0->3, T3.0 smoke, PGM)
  python ipma_frame_grabber.py --self-test
"""

from __future__ import annotations

import argparse
import struct
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional, Tuple

TX_ID = 0x706
RX_ID = 0x70E

DFI_M32R = 0x01
DFI_DSP_HPI = 0x02
ALFI_44 = 0x44

DRI_ADDR = 0x0081983C
DRI_SIZE = 0x4000  # 16,384 bytes (21 lines)

# Verified WS7 CCDC 7-buffer ring + 4-entry pinned ready-frame FIFO
CCDC_FIFO_ADDR = 0x80000100      # 4 x 12 B = 48 B: {u32 FrameCnt, u32 lines_m1, u32 pkt_ptr}
CCDC_FIFO_SLOTS = 4
CCDC_FIFO_ENTRY_SIZE = 12
CCDC_FIFO_SIZE = CCDC_FIFO_SLOTS * CCDC_FIFO_ENTRY_SIZE  # 0x30 (48 B)
CCDC_FIFO_IDX_ADDR = 0x80A57700  # u32 next write index (0..3, DP[848])
CCDC_PKT_BASE_ADDR = 0x80000C08  # 7 x 0x40 B descriptors (0x80000C08..0x80000DC7)
CCDC_PKT_STRIDE = 0x40
CCDC_PKT_BUF_OFF = 0x08          # *(uint32_t*)(pkt_ptr + 8) = pixel_buf
CCDC_BUF0_ADDR = 0x80000E00
CCDC_BUF_STRIDE = 0x0B0400       # 752 * 480 * 2 = 721,920 bytes
CCDC_NUM_BUFS = 7
CCDC_WIDTH = 752
CCDC_HEIGHT = 480

# Backward-compatible aliases
CCDC_STATE_ADDR = CCDC_FIFO_ADDR
CCDC_STATE_SIZE = CCDC_FIFO_SIZE

# Verified WS7 T3.0 DSP smoke-test block @ 0x80A70000 (64 B, BCACHE_wbInv'd)
T30_SMOKE_ADDR = 0x80A70000
T30_SMOKE_SIZE = 64
T30_SMOKE_MAGIC = 0x54333021  # "T30!"

NRC_NAMES = {
    0x11: "serviceNotSupported",
    0x12: "subFunctionNotSupported",
    0x13: "incorrectMessageLengthOrInvalidFormat",
    0x22: "conditionsNotCorrect",
    0x24: "requestSequenceError",
    0x31: "requestOutOfRange",
    0x33: "securityAccessDenied",
    0x73: "wrongBlockSequenceCounter",
    0x78: "responsePending",
    0x7E: "subFunctionNotSupportedInActiveSession",
    0x7F: "serviceNotSupportedInActiveSession",
}


class UdsError(RuntimeError):
    def __init__(self, sid: int, nrc: int, msg: str = "") -> None:
        name = NRC_NAMES.get(nrc, "unknown")
        super().__init__(f"UDS NRC 0x{nrc:02X} ({name}) for SID 0x{sid:02X}" + (f": {msg}" if msg else ""))
        self.sid = sid
        self.nrc = nrc


@dataclass(frozen=True)
class CcdcFifoResolution:
    next_idx: int
    slot: int
    frame_cnt: int
    lines_m1: int
    pkt_ptr: int
    pixel_buf: int
    buf_index: int


@dataclass(frozen=True)
class T30SmokeBlock:
    magic: int
    frame_cnt: int
    raw_img_ptr: int
    out_ptr: int
    valid: int
    version: int
    extra_words: Tuple[int, ...]

    @property
    def magic_ok(self) -> bool:
        return self.magic == T30_SMOKE_MAGIC

    @property
    def raw_img_buf_index(self) -> Optional[int]:
        return ccdc_buf_index(self.raw_img_ptr)


def ccdc_buf_index(addr: int) -> Optional[int]:
    """Return CCDC ring buffer index k in 0..6 iff addr == 0x80000E00 + k * 0x0B0400, else None."""
    if addr < CCDC_BUF0_ADDR:
        return None
    rel = addr - CCDC_BUF0_ADDR
    if rel % CCDC_BUF_STRIDE != 0:
        return None
    k = rel // CCDC_BUF_STRIDE
    return k if 0 <= k < CCDC_NUM_BUFS else None


def decode_t30_smoke(data: bytes) -> T30SmokeBlock:
    """Decode a 64-byte T3.0 DSP smoke-test block read from 0x80A70000 (little-endian u32 words)."""
    if len(data) < T30_SMOKE_SIZE:
        raise ValueError(f"T3.0 smoke block too short: got {len(data)} B, need {T30_SMOKE_SIZE} B")
    words = struct.unpack_from("<16I", data, 0)
    return T30SmokeBlock(
        magic=words[0],
        frame_cnt=words[1],
        raw_img_ptr=words[2],
        out_ptr=words[3],
        valid=words[4],
        version=words[5],
        extra_words=words[6:],
    )


def format_t30_smoke(blk: T30SmokeBlock) -> str:
    magic_ascii = struct.pack(">I", blk.magic).decode("ascii", errors="replace")
    status = "VALID (T30!)" if blk.magic_ok else "INVALID MAGIC"
    buf_idx = blk.raw_img_buf_index
    buf_note = f"CCDC buf[{buf_idx}]" if buf_idx is not None else "OUTSIDE 7-buf CCDC ring!"
    lines = [
        f"T3.0 DSP Smoke Block @ 0x{T30_SMOKE_ADDR:08X} ({T30_SMOKE_SIZE} B):",
        f"  magic       : 0x{blk.magic:08X} ('{magic_ascii}')  [{status}]",
        f"  frame_cnt   : {blk.frame_cnt} (0x{blk.frame_cnt:08X})",
        f"  raw_img_ptr : 0x{blk.raw_img_ptr:08X} ({buf_note})",
        f"  out_ptr     : 0x{blk.out_ptr:08X}",
        f"  valid       : {blk.valid} (0x{blk.valid:08X})",
        f"  version     : 0x{blk.version:08X} ({blk.version})",
    ]
    non_zero_extra = [(i + 6, w) for i, w in enumerate(blk.extra_words) if w != 0]
    if non_zero_extra:
        extra_str = ", ".join(f"w[{idx}]=0x{w:08X}" for idx, w in non_zero_extra)
        lines.append(f"  extra_words : {extra_str}")
    else:
        lines.append("  extra_words : w[6..15] all 0x00000000")
    return "\n".join(lines)


def bswap32_bytes(data: bytes) -> bytes:
    """Undo M32R BE32 <-> TI C64x+ LE32 word transfer swap on a 4-byte-aligned buffer."""
    if len(data) % 4 != 0:
        raise ValueError(f"bswap32 requires multiple of 4 bytes, got {len(data)}")
    out = bytearray(len(data))
    for i in range(0, len(data), 4):
        out[i] = data[i + 3]
        out[i + 1] = data[i + 2]
        out[i + 2] = data[i + 1]
        out[i + 3] = data[i]
    return bytes(out)


def save_ccdc_pgm(raw_le16: bytes, stem: Path, width: int = CCDC_WIDTH, height: int = CCDC_HEIGHT) -> tuple[Path, Path]:
    """Save 10-bit unpacked uint16_t LE frame as 16-bit PGM (0..1023) and 8-bit preview PGM."""
    expected = width * height * 2
    if len(raw_le16) < expected:
        raise ValueError(f"frame too short: got {len(raw_le16)} B, need {expected} B")

    pixels = struct.unpack_from(f"<{width * height}H", raw_le16, 0)
    masked = [p & 0x03FF for p in pixels]

    # 16-bit binary PGM (maxval=1023, big-endian per Netpbm spec)
    pgm16 = stem.with_suffix(".10bit.pgm")
    header16 = f"P5\n{width} {height}\n1023\n".encode("ascii")
    body16 = struct.pack(f">{width * height}H", *masked)
    pgm16.write_bytes(header16 + body16)

    # 8-bit preview PGM (shift 10-bit >> 2)
    pgm8 = stem.with_suffix(".preview.pgm")
    header8 = f"P5\n{width} {height}\n255\n".encode("ascii")
    body8 = bytes((p >> 2) & 0xFF for p in masked)
    pgm8.write_bytes(header8 + body8)
    return pgm16, pgm8


class IsoTpTransport:
    """Minimal ISO 15765-2 (ISO-TP) single-channel transport over python-can."""

    def __init__(self, bus, tx_id: int = TX_ID, rx_id: int = RX_ID, timeout: float = 2.0) -> None:
        import can  # type: ignore

        self._can = can
        self.bus = bus
        self.tx_id = tx_id
        self.rx_id = rx_id
        self.timeout = timeout

    def _send_frame(self, payload: bytes) -> None:
        padded = payload.ljust(8, b"\x00")
        msg = self._can.Message(arbitration_id=self.tx_id, data=padded, is_extended_id=False)
        self.bus.send(msg)

    def _recv_frame(self, deadline: float) -> bytes:
        while True:
            rem = deadline - time.monotonic()
            if rem <= 0:
                raise TimeoutError(f"ISO-TP RX timeout waiting for CAN 0x{self.rx_id:03X}")
            msg = self.bus.recv(timeout=rem)
            if msg is None:
                raise TimeoutError(f"ISO-TP RX timeout waiting for CAN 0x{self.rx_id:03X}")
            if msg.arbitration_id == self.rx_id:
                return bytes(msg.data)

    def request(self, req: bytes) -> bytes:
        deadline = time.monotonic() + self.timeout
        # Transmit request (SF <= 7 bytes, or FF + CF for 0x35 11-byte request)
        if len(req) <= 7:
            self._send_frame(bytes([len(req)]) + req)
        else:
            total = len(req)
            ff = bytes([0x10 | ((total >> 8) & 0x0F), total & 0xFF]) + req[:6]
            self._send_frame(ff)
            # Wait for FlowControl (0x30)
            while True:
                fc = self._recv_frame(deadline)
                pci = fc[0] >> 4
                if pci == 0x3:
                    fs = fc[0] & 0x0F
                    if fs == 0x0:
                        st_min = fc[2]
                        break
                    elif fs == 0x1:
                        continue  # WAIT
                    else:
                        raise RuntimeError(f"ISO-TP FC overflow/error: {fc.hex()}")
            offset = 6
            sn = 1
            while offset < total:
                chunk = req[offset : offset + 7]
                self._send_frame(bytes([0x20 | (sn & 0x0F)]) + chunk)
                offset += len(chunk)
                sn = (sn + 1) & 0x0F
                if 0 < st_min <= 0x7F:
                    time.sleep(st_min / 1000.0)

        # Receive response (handle NRC 0x78 responsePending transparently)
        while True:
            resp = self._recv_pdu(deadline)
            if len(resp) >= 3 and resp[0] == 0x7F and resp[2] == 0x78:
                deadline = time.monotonic() + 5.0
                continue
            return resp

    def _recv_pdu(self, deadline: float) -> bytes:
        first = self._recv_frame(deadline)
        pci = first[0] >> 4
        if pci == 0x0:
            length = first[0] & 0x0F
            return first[1 : 1 + length]
        if pci != 0x1:
            raise RuntimeError(f"Unexpected ISO-TP frame PCI=0x{pci:X}: {first.hex()}")

        total = ((first[0] & 0x0F) << 8) | first[1]
        buf = bytearray(first[2:8])
        # Send FlowControl: CTS, BS=0, STmin=0
        self._send_frame(b"\x30\x00\x00")
        expected_sn = 1
        while len(buf) < total:
            cf = self._recv_frame(deadline)
            if (cf[0] >> 4) != 0x2:
                raise RuntimeError(f"Expected ISO-TP CF, got {cf.hex()}")
            sn = cf[0] & 0x0F
            if sn != expected_sn:
                raise RuntimeError(f"ISO-TP CF sequence mismatch: got {sn}, expected {expected_sn}")
            need = total - len(buf)
            buf.extend(cf[1 : 1 + min(7, need)])
            expected_sn = (expected_sn + 1) & 0x0F
        return bytes(buf[:total])


class IpmaFrameGrabber:
    """High-level UDS 0x35/0x36/0x37 client for Focus Mk3.5 IPMA."""

    def __init__(self, xfer: Callable[[bytes], bytes]) -> None:
        self.xfer = xfer

    def uds(self, req: bytes) -> bytes:
        resp = self.xfer(req)
        if not resp:
            raise RuntimeError("Empty UDS response")
        if resp[0] == 0x7F:
            nrc = resp[2] if len(resp) >= 3 else 0x00
            raise UdsError(req[0], nrc)
        if resp[0] != ((req[0] + 0x40) & 0xFF):
            raise RuntimeError(f"Unexpected UDS response SID 0x{resp[0]:02X} for req 0x{req[0]:02X}")
        return resp

    def extended_session(self) -> None:
        self.uds(b"\x10\x03")

    def tester_present(self) -> None:
        self.uds(b"\x3E\x00")

    def upload_memory(
        self,
        dfi: int,
        addr: int,
        size: int,
        *,
        swap_words: bool = False,
        progress_cb: Optional[Callable[[int, int], None]] = None,
    ) -> bytes:
        if (addr & 3) != 0 or (size & 3) != 0 or size == 0:
            raise ValueError(f"addr (0x{addr:08X}) and size (0x{size:X}) must be non-zero multiples of 4")

        req35 = struct.pack(">BBBII", 0x35, dfi, ALFI_44, addr, size)
        resp35 = self.uds(req35)
        if len(resp35) < 4 or resp35[1] != 0x20:
            raise RuntimeError(f"Unexpected 0x75 response: {resp35.hex()}")
        max_block_len = struct.unpack_from(">H", resp35, 2)[0]
        max_payload = max_block_len - 2  # minus SID (0x76) and BSC
        if max_payload <= 0:
            raise RuntimeError(f"Invalid maxNumberOfBlockLength={max_block_len}")

        out = bytearray()
        seq = 1
        blocks = 0
        try:
            while len(out) < size:
                resp36 = self.uds(bytes([0x36, seq]))
                if len(resp36) < 2 or resp36[1] != seq:
                    raise RuntimeError(f"0x76 sequence mismatch: expected 0x{seq:02X}, got {resp36[:4].hex()}")
                chunk = resp36[2:]
                if not chunk:
                    raise RuntimeError("Empty 0x76 payload before transfer finished")
                out.extend(chunk)
                seq = (seq + 1) & 0xFF
                blocks += 1
                if progress_cb:
                    progress_cb(len(out), size)
                # Keep Extended session alive every 128 blocks (~2 seconds)
                if (blocks & 0x7F) == 0 and len(out) < size:
                    self.tester_present()
        finally:
            try:
                self.uds(b"\x37")
            except Exception:
                pass

        raw = bytes(out[:size])
        return bswap32_bytes(raw) if swap_words else raw

    def resolve_ccdc_fifo_frame(self) -> CcdcFifoResolution:
        """Tore-free CCDC FIFO pointer resolution (WS7 §2.1):

        1. DFI 0x02 read 0x80A57700 (4 B)  -> next FIFO write index (`next_idx`)
        2. DFI 0x02 read 0x80000100 (48 B) -> 4-slot pinned FIFO `{FrameCnt, lines_m1, pkt_ptr}`
        3. `slot = (next_idx - 1) & 3` (wraps 0 -> 3 cleanly)
        4. DFI 0x02 read `pkt_ptr + 8` (4 B) -> `pixel_buf`
        5. Verify `pixel_buf == 0x80000E00 + k * 0x0B0400` for `k in 0..6`.
        """
        idx_raw = self.upload_memory(DFI_DSP_HPI, CCDC_FIFO_IDX_ADDR, 4, swap_words=True)
        next_idx = struct.unpack("<I", idx_raw)[0]
        slot = (next_idx - 1) & 3

        fifo_raw = self.upload_memory(DFI_DSP_HPI, CCDC_FIFO_ADDR, CCDC_FIFO_SIZE, swap_words=True)
        frame_cnt, lines_m1, pkt_ptr = struct.unpack_from("<3I", fifo_raw, slot * CCDC_FIFO_ENTRY_SIZE)

        if (pkt_ptr & 3) != 0 or not (0x80000000 <= pkt_ptr < 0x81FFFFF4):
            raise RuntimeError(
                f"CCDC FIFO slot {slot} has invalid pkt_ptr=0x{pkt_ptr:08X} "
                f"(next_idx={next_idx}, FrameCnt={frame_cnt}, lines_m1={lines_m1})"
            )

        buf_raw = self.upload_memory(DFI_DSP_HPI, pkt_ptr + CCDC_PKT_BUF_OFF, 4, swap_words=True)
        pixel_buf = struct.unpack("<I", buf_raw)[0]
        buf_idx = ccdc_buf_index(pixel_buf)
        if buf_idx is None:
            raise RuntimeError(
                f"CCDC FIFO slot {slot} resolved pixel_buf=0x{pixel_buf:08X} (from pkt_ptr=0x{pkt_ptr:08X}+8), "
                f"which is NOT in the 7-buffer CCDC ring (0x{CCDC_BUF0_ADDR:08X} + k*0x{CCDC_BUF_STRIDE:X}, k=0..6)"
            )

        return CcdcFifoResolution(
            next_idx=next_idx,
            slot=slot,
            frame_cnt=frame_cnt,
            lines_m1=lines_m1,
            pkt_ptr=pkt_ptr,
            pixel_buf=pixel_buf,
            buf_index=buf_idx,
        )

    def read_t30_smoke(self) -> T30SmokeBlock:
        """Read and decode the 64-byte T3.0 DSP smoke-test block at 0x80A70000 via DFI 0x02."""
        raw = self.upload_memory(DFI_DSP_HPI, T30_SMOKE_ADDR, T30_SMOKE_SIZE, swap_words=True)
        return decode_t30_smoke(raw)

    def pick_idle_ccdc_buffer(self) -> int:
        """Legacy helper: read DSP CCDC state at 0x80000100 and return a valid CCDC buffer."""
        state = self.upload_memory(DFI_DSP_HPI, CCDC_STATE_ADDR, CCDC_STATE_SIZE, swap_words=True)
        words = struct.unpack(f"<{len(state) // 4}I", state)
        valid_bufs = [CCDC_BUF0_ADDR + k * CCDC_BUF_STRIDE for k in range(CCDC_NUM_BUFS)]
        active = {w for w in words if w in valid_bufs}
        for buf in valid_bufs:
            if buf not in active:
                return buf
        return CCDC_BUF0_ADDR


def run_self_test() -> int:
    """Offline mock-ECU self-test covering 0x35/0x36/0x37, BSC 255->0 wrap, bswap32,
    7-buffer CCDC FIFO tore-free pointer resolution (including wrap 0->3), T3.0 smoke decode,
    and 10-bit/8-bit PGM export.
    """
    import tempfile

    dsp_w, dsp_h = 64, 32
    wrap_size = 42_000  # 270 blocks of 156 B -> crosses BSC 0xFF -> 0x00 -> 0x0E!
    dsp_mem = bytes(((i * 73 + 19) & 0xFF) for i in range(wrap_size))
    dri_mem = bytes(((i * 37 + 5) & 0xFF) for i in range(DRI_SIZE))

    # Synthetic DSP memory map for sparse regions (FIFO index, FIFO table, 7 descriptors, T3.0 smoke, frame buf)
    dsp_regions: dict[int, bytearray] = {}

    def put_dsp(addr: int, data: bytes) -> None:
        dsp_regions[addr] = bytearray(data)

    def read_dsp(addr: int, size: int) -> bytes:
        for base, buf in dsp_regions.items():
            if base <= addr and addr + size <= base + len(buf):
                off = addr - base
                return bytes(buf[off : off + size])
        raise KeyError(f"Unmapped mock DSP read 0x{addr:08X} len={size}")

    # Populate all 7 CCDC packet descriptors (0x80000C08 + k * 0x40 -> pixel_buf @ +8)
    pkt_table = bytearray(CCDC_NUM_BUFS * CCDC_PKT_STRIDE)
    for k in range(CCDC_NUM_BUFS):
        buf_addr = CCDC_BUF0_ADDR + k * CCDC_BUF_STRIDE
        struct.pack_into("<I", pkt_table, k * CCDC_PKT_STRIDE + CCDC_PKT_BUF_OFF, buf_addr)
    put_dsp(CCDC_PKT_BASE_ADDR, bytes(pkt_table))
    put_dsp(CCDC_BUF0_ADDR, dsp_mem)

    # Populate 4-slot CCDC FIFO @ 0x80000100:
    #   slot 0 -> pkt[2] (buf 2 = 0x80161600), FrameCnt=1001
    #   slot 1 -> pkt[5] (buf 5 = 0x80372200), FrameCnt=1002
    #   slot 2 -> pkt[0] (buf 0 = 0x80000E00), FrameCnt=1003
    #   slot 3 -> pkt[6] (buf 6 = 0x80422600), FrameCnt=1004  <-- tested on wrap next_idx=0!
    fifo_bytes = bytearray(CCDC_FIFO_SIZE)
    fifo_spec = [
        (1001, 479, CCDC_PKT_BASE_ADDR + 2 * CCDC_PKT_STRIDE),
        (1002, 479, CCDC_PKT_BASE_ADDR + 5 * CCDC_PKT_STRIDE),
        (1003, 479, CCDC_PKT_BASE_ADDR + 0 * CCDC_PKT_STRIDE),
        (1004, 479, CCDC_PKT_BASE_ADDR + 6 * CCDC_PKT_STRIDE),
    ]
    for slot_i, (fc, lm1, p_ptr) in enumerate(fifo_spec):
        struct.pack_into("<3I", fifo_bytes, slot_i * CCDC_FIFO_ENTRY_SIZE, fc, lm1, p_ptr)
    put_dsp(CCDC_FIFO_ADDR, bytes(fifo_bytes))
    put_dsp(CCDC_FIFO_IDX_ADDR, struct.pack("<I", 2))  # next_idx=2 -> latest completed slot=1

    # Populate T3.0 DSP smoke-test block @ 0x80A70000 (64 B)
    smoke_words = [
        T30_SMOKE_MAGIC,                         # w[0] magic = "T30!"
        420,                                     # w[1] frame_cnt
        CCDC_BUF0_ADDR + 3 * CCDC_BUF_STRIDE,    # w[2] raw_img_ptr = CCDC buf[3] (0x80211A00)
        0x80A52610,                              # w[3] out_ptr
        1,                                       # w[4] valid
        0x00030000,                              # w[5] version
        0xDEADBEEF,                              # w[6] extra word
    ] + [0] * 9
    put_dsp(T30_SMOKE_ADDR, struct.pack("<16I", *smoke_words))

    state = {"active": False, "dfi": 0, "seq": 1, "addr": 0, "rem": 0}

    def mock_ecu(req: bytes) -> bytes:
        sid = req[0]
        if sid == 0x10:
            return b"\x50\x03\x00\x32\x01\xF4"
        if sid == 0x3E:
            return b"\x7E\x00"
        if sid == 0x35:
            if len(req) != 11:
                return b"\x7F\x35\x13"
            _, dfi, alfi, addr, size = struct.unpack(">BBBII", req)
            if alfi != ALFI_44 or (addr & 3) or (size & 3) or size == 0:
                return b"\x7F\x35\x31"
            state.update(active=True, dfi=dfi, seq=1, addr=addr, rem=size)
            return b"\x75\x20\x00\x9E"
        if sid == 0x36:
            if len(req) != 2:
                return b"\x7F\x36\x13"
            if not state["active"] or state["rem"] == 0:
                return b"\x7F\x36\x24"
            if req[1] != state["seq"]:
                return b"\x7F\x36\x73"
            chunk_len = min(state["rem"], 156)
            if state["dfi"] == DFI_M32R:
                off = state["addr"] - DRI_ADDR
                payload = dri_mem[off : off + chunk_len]
            else:
                raw_le = read_dsp(state["addr"], chunk_len)
                # Emulate M32R BE32 read of DSP LE32 words
                payload = bswap32_bytes(raw_le)
            seq = state["seq"]
            state["addr"] += chunk_len
            state["rem"] -= chunk_len
            state["seq"] = (seq + 1) & 0xFF
            return bytes([0x76, seq]) + payload
        if sid == 0x37:
            if not state["active"]:
                return b"\x7F\x37\x24"
            state["active"] = False
            state["rem"] = 0
            return b"\x77"
        return bytes([0x7F, sid, 0x11])

    client = IpmaFrameGrabber(mock_ecu)
    client.extended_session()

    # 1. DRI 16 KiB + DSP 42,000 B (BSC 255->0 wrap + bswap32)
    got_dri = client.upload_memory(DFI_M32R, DRI_ADDR, DRI_SIZE, swap_words=False)
    assert got_dri == dri_mem, "DRI round-trip mismatch"

    got_dsp = client.upload_memory(DFI_DSP_HPI, CCDC_BUF0_ADDR, wrap_size, swap_words=True)
    assert got_dsp == dsp_mem, "DSP HPI bswap32 + BSC wrap round-trip mismatch"

    # 2. Tore-free CCDC 7-buffer FIFO resolution: normal index (next_idx=2 -> slot 1 -> buf[5])
    res1 = client.resolve_ccdc_fifo_frame()
    assert res1.next_idx == 2 and res1.slot == 1, f"unexpected slot: {res1}"
    assert res1.frame_cnt == 1002 and res1.lines_m1 == 479
    assert res1.pkt_ptr == CCDC_PKT_BASE_ADDR + 5 * CCDC_PKT_STRIDE
    assert res1.pixel_buf == CCDC_BUF0_ADDR + 5 * CCDC_BUF_STRIDE
    assert res1.buf_index == 5

    # 3. Tore-free CCDC FIFO index wrap test: next_idx=0 -> slot 3 -> buf[6] (0x80422600)!
    put_dsp(CCDC_FIFO_IDX_ADDR, struct.pack("<I", 0))
    res_wrap = client.resolve_ccdc_fifo_frame()
    assert res_wrap.next_idx == 0 and res_wrap.slot == 3, f"index wrap 0->3 failed: {res_wrap}"
    assert res_wrap.frame_cnt == 1004 and res_wrap.lines_m1 == 479
    assert res_wrap.pkt_ptr == CCDC_PKT_BASE_ADDR + 6 * CCDC_PKT_STRIDE
    assert res_wrap.pixel_buf == CCDC_BUF0_ADDR + 6 * CCDC_BUF_STRIDE
    assert res_wrap.buf_index == 6

    # 4. Reject out-of-ring pixel_buf in FIFO descriptor (k=7 -> 0x804D2A00 invalid!)
    struct.pack_into(
        "<I",
        dsp_regions[CCDC_PKT_BASE_ADDR],
        6 * CCDC_PKT_STRIDE + CCDC_PKT_BUF_OFF,
        CCDC_BUF0_ADDR + 7 * CCDC_BUF_STRIDE,
    )
    try:
        client.resolve_ccdc_fifo_frame()
        raise AssertionError("Expected RuntimeError for out-of-ring CCDC buffer k=7")
    except RuntimeError as exc:
        assert "NOT in the 7-buffer CCDC ring" in str(exc)

    # 5. T3.0 DSP smoke-test block @ 0x80A70000 (64 B) decode & validation
    smoke = client.read_t30_smoke()
    assert smoke.magic == T30_SMOKE_MAGIC and smoke.magic_ok
    assert smoke.frame_cnt == 420
    assert smoke.raw_img_ptr == CCDC_BUF0_ADDR + 3 * CCDC_BUF_STRIDE
    assert smoke.raw_img_buf_index == 3
    assert smoke.out_ptr == 0x80A52610
    assert smoke.valid == 1
    assert smoke.version == 0x00030000
    assert smoke.extra_words[0] == 0xDEADBEEF
    formatted = format_t30_smoke(smoke)
    assert "VALID (T30!)" in formatted and "CCDC buf[3]" in formatted

    # Also verify bad magic detection
    bad_smoke = decode_t30_smoke(struct.pack("<16I", 0x11223344, *([0] * 15)))
    assert not bad_smoke.magic_ok

    # 6. Verify PGM export on synthetic 64x32 10-bit frame
    frame_le = struct.pack(f"<{dsp_w * dsp_h}H", *[(i * 3) & 0x03FF for i in range(dsp_w * dsp_h)])
    with tempfile.TemporaryDirectory() as td:
        p16, p8 = save_ccdc_pgm(frame_le, Path(td) / "test", width=dsp_w, height=dsp_h)
        assert p16.read_bytes().startswith(b"P5\n64 32\n1023\n")
        assert len(p16.read_bytes()) == len(b"P5\n64 32\n1023\n") + dsp_w * dsp_h * 2
        assert p8.read_bytes().startswith(b"P5\n64 32\n255\n")
        assert len(p8.read_bytes()) == len(b"P5\n64 32\n255\n") + dsp_w * dsp_h

    print(
        f"SELF-TEST PASS: DRI {len(got_dri)} B + DSP HPI {len(got_dsp)} B "
        f"(270 blocks, BSC 255->0 wrap + bswap32) + 7-buf CCDC FIFO (slot 1 & wrap 0->3, "
        f"invalid k=7 rejected) + T3.0 smoke (0x{T30_SMOKE_MAGIC:08X}, 64 B) + PGM export OK."
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Focus Mk3.5 IPMA Raw Frame Grabber v2 OBD-II Client")
    parser.add_argument("--self-test", action="store_true", help="Run offline protocol, FIFO, T3.0 smoke & PGM self-test")
    parser.add_argument(
        "--read-t30-smoke",
        action="store_true",
        help="Read & decode 64-byte T3.0 DSP smoke-test block at 0x80A70000 via DFI 0x02",
    )
    parser.add_argument(
        "--auto-fifo",
        action="store_true",
        help="Shortcut for tore-free CCDC FIFO frame capture (same as `dsp-frame --auto-fifo`)",
    )
    parser.add_argument("--out", type=Path, default=Path("ipma_ccdc_frame"), help="Output path stem for top-level --auto-fifo")
    parser.add_argument("--interface", default="socketcan", help="python-can interface (socketcan, slcan, vector, pcan, ...)")
    parser.add_argument("--channel", default="can0", help="CAN channel (can0, COM4, 0, ...)")
    parser.add_argument("--bitrate", type=int, default=500000, help="HS-CAN bitrate (default 500000)")
    parser.add_argument("--no-extended", action="store_true", help="Skip 10 03 ExtendedDiagnosticSession")

    sub = parser.add_subparsers(dest="cmd")

    p_dri = sub.add_parser("dri", help="Dump 16 KiB M32R DRI strip (0x81983C)")
    p_dri.add_argument("--out", type=Path, default=Path("ipma_dri_0x81983C.bin"))

    p_dsp = sub.add_parser("dsp-frame", help="Dump 752x480 10-bit DSP CCDC frame via HPI")
    p_dsp.add_argument(
        "--auto-fifo",
        action="store_true",
        help="Tore-free CCDC FIFO mode: resolve latest pinned buffer via 0x80A57700 + 0x80000100 -> pkt_ptr+8",
    )
    p_dsp.add_argument("--addr", type=lambda s: int(s, 0), default=None, help="Explicit fixed DSP DDR2 frame address")
    p_dsp.add_argument("--buf", type=int, default=-1, help="CCDC buffer index 0..6 (-1 = auto-pick idle from 0x80000100)")
    p_dsp.add_argument("--out", type=Path, default=Path("ipma_ccdc_frame"))

    sub.add_parser("t30-smoke", help="Read & decode 64-byte T3.0 DSP smoke-test block at 0x80A70000")

    p_dump = sub.add_parser("dump", help="Dump arbitrary aligned memory window")
    p_dump.add_argument("--window", choices=["m32r", "dsp"], required=True)
    p_dump.add_argument("--addr", type=lambda s: int(s, 0), required=True)
    p_dump.add_argument("--size", type=lambda s: int(s, 0), required=True)
    p_dump.add_argument("--no-swap", action="store_true", help="Disable bswap32 on DSP HPI dump")
    p_dump.add_argument("--out", type=Path, default=Path("ipma_dump.bin"))

    args = parser.parse_args()
    if args.self_test:
        return run_self_test()
    if not args.cmd and not args.read_t30_smoke and not args.auto_fifo:
        parser.print_help()
        return 1

    import can  # type: ignore

    with can.Bus(interface=args.interface, channel=args.channel, bitrate=args.bitrate) as bus:
        tp = IsoTpTransport(bus)
        client = IpmaFrameGrabber(tp.request)
        if not args.no_extended:
            client.extended_session()

        t0 = time.monotonic()

        def show_progress(done: int, total: int) -> None:
            pct = 100.0 * done / total
            dt = max(time.monotonic() - t0, 1e-3)
            kbps = (done / 1024.0) / dt
            sys.stdout.write(f"\r  {done:7d} / {total:7d} B ({pct:5.1f}%)  {kbps:5.1f} KiB/s")
            sys.stdout.flush()

        if args.read_t30_smoke or args.cmd == "t30-smoke":
            blk = client.read_t30_smoke()
            print(format_t30_smoke(blk))
            return 0 if blk.magic_ok else 2

        if args.cmd == "dri":
            print(f"Reading M32R DRI strip 0x{DRI_ADDR:08X} ({DRI_SIZE} B)...")
            data = client.upload_memory(DFI_M32R, DRI_ADDR, DRI_SIZE, swap_words=False, progress_cb=show_progress)
            print()
            args.out.write_bytes(data)
            print(f"Saved {len(data)} bytes -> {args.out}")
        elif args.cmd == "dsp-frame" or args.auto_fifo:
            use_fifo = bool(getattr(args, "auto_fifo", False))
            explicit_addr = getattr(args, "addr", None)
            buf_idx = getattr(args, "buf", -1)
            if use_fifo:
                res = client.resolve_ccdc_fifo_frame()
                addr = res.pixel_buf
                print(
                    f"Tore-free CCDC FIFO resolved: next_idx={res.next_idx} -> slot={res.slot} "
                    f"(FrameCnt={res.frame_cnt}, lines={res.lines_m1 + 1}, pkt=0x{res.pkt_ptr:08X}) "
                    f"-> CCDC buf[{res.buf_index}] @ 0x{addr:08X}"
                )
            elif explicit_addr is not None:
                addr = explicit_addr
            elif 0 <= buf_idx < CCDC_NUM_BUFS:
                addr = CCDC_BUF0_ADDR + buf_idx * CCDC_BUF_STRIDE
            else:
                addr = client.pick_idle_ccdc_buffer()
            print(f"Reading DSP CCDC 752x480 10-bit frame at 0x{addr:08X} ({CCDC_BUF_STRIDE} B)...")
            raw = client.upload_memory(DFI_DSP_HPI, addr, CCDC_BUF_STRIDE, swap_words=True, progress_cb=show_progress)
            print()
            raw_path = args.out.with_suffix(".raw")
            raw_path.write_bytes(raw)
            p16, p8 = save_ccdc_pgm(raw, args.out)
            print(f"Saved raw -> {raw_path}\nSaved 10-bit PGM -> {p16}\nSaved 8-bit preview -> {p8}")
        elif args.cmd == "dump":
            dfi = DFI_M32R if args.window == "m32r" else DFI_DSP_HPI
            swap = (dfi == DFI_DSP_HPI) and not args.no_swap
            print(f"Dumping {args.window.upper()} 0x{args.addr:08X} ({args.size} B, swap={swap})...")
            data = client.upload_memory(dfi, args.addr, args.size, swap_words=swap, progress_cb=show_progress)
            print()
            args.out.write_bytes(data)
            print(f"Saved {len(data)} bytes -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
