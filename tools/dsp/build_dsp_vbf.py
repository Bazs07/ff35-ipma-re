#!/usr/bin/env python3
"""Universal TI DM6437 DSP VBF Builder & Independent Round-Trip Verifier
for Ford Focus Mk3.5 IPMA (F1FT-14F397-BE).

Capabilities:
  - Stock VBF full verification (VBF file_checksum CRC32, 3x block CRC16,
    DSP wrapper crc_comp/crc_uncomp, zlib wbits<=11 check, BootNfo CRC32,
    exact stage-1 loader 0x81C06210 boot-table walk).
  - In-place 32-bit word patching with mandatory expected-word verification.
  - Appending new C64x+ boot-table sections (from raw .bin or TI cl6x ELF .out)
    strictly before the 0x00000000 boot-table terminator, with 4-byte padding
    and stage-1 address-range enforcement.
  - Recompression strictly with zlib.compressobj(level=9, DEFLATED, wbits=11).
  - Fixed-length block 0 resealing (preserving stock 0x17707C length, erase
    range, and 0x100-byte tail layout) with all checksum layers updated.
  - Independent read-back verification + TI dis6x disassembly verification.
  - Self-test mode: stock exact round-trip (0-byte VBF diff) + wbits=11
    recompression round-trip (0-byte inflated boot-table diff).
"""

from __future__ import annotations

import argparse
import hashlib
import os
import pathlib
import re
import struct
import subprocess
import sys
import tempfile
import zlib
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

IPMA_ROOT = pathlib.Path(__file__).resolve().parents[2]
DEFAULT_STOCK_VBF = IPMA_ROOT / "firmware" / "stock" / "F1FT-14F397-BE.VBF"
DEFAULT_TI_BIN = pathlib.Path(r"D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\bin")

WRAPPER_MAGIC_ZLIB = 0xADC0C119
STAGE1_MAX_COMP_PLUS_HDR = 0x200000
STAGE1_MAX_UNCOMP = 0x600000
STAGE1_FORBIDDEN_LO = 0x81400000
STAGE1_FORBIDDEN_HI = 0x81FFFFFF
BOOTNFO_MAGIC = bytes.fromhex("aa5aa555")

# .c6xabi.attributes from TI cl6x -mv6400+ --abi=eabi (Tag_ISA = C64x+)
C6X_EABI_ATTR = bytes.fromhex(
    "412f000000544900012800000005417373656d626c65720008090a040c0d8002"
    "078202028402028e020290020396020114000000633678616269000109000000"
    "04070601"
)
STOCK_CODE_SECS = {0, 4, 5, 7, 8, 9, 13, 14}


def crc16_ccitt_false(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


def crc32_ieee(data: bytes) -> int:
    return zlib.crc32(data) & 0xFFFFFFFF


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass
class VbfBlock:
    addr: int
    data: bytes
    crc16: int
    body_offset: int


@dataclass
class BootSection:
    idx: int
    addr: int
    size: int
    data: bytes
    hdr_off: int
    data_off: int
    padded_size: int


@dataclass
class ParsedVbf:
    header: bytes
    file_checksum_stored: int
    blocks: List[VbfBlock]
    body: bytes
    comp_len: int
    uncomp_len: int
    crc_comp_stored: int
    crc_uncomp_stored: int
    comp_stream: bytes
    tail: bytes
    bootnfo_off: int
    bootnfo_start: int
    bootnfo_end: int
    bootnfo_crc_stored: int
    inflated: bytes
    entry: int
    sections: List[BootSection]


def parse_vbf_header_and_blocks(raw: bytes) -> Tuple[bytes, int, bytes, List[VbfBlock]]:
    m = re.search(rb"file_checksum\s*=\s*0x([0-9A-Fa-f]+)\s*;", raw)
    if not m:
        raise ValueError("file_checksum not found in VBF header")
    stored_fc = int(m.group(1), 16)
    hdr_end = raw.index(b"}", m.end()) + 1
    header = raw[:hdr_end]
    body = raw[hdr_end:]

    blocks: List[VbfBlock] = []
    pos = 0
    while pos < len(body):
        if pos + 10 > len(body):
            raise ValueError(f"Truncated VBF block header at body+0x{pos:X}")
        addr, ln = struct.unpack_from(">II", body, pos)
        if pos + 8 + ln + 2 > len(body):
            raise ValueError(f"Truncated VBF block payload @0x{addr:08X} len=0x{ln:X}")
        data = body[pos + 8 : pos + 8 + ln]
        crc = struct.unpack_from(">H", body, pos + 8 + ln)[0]
        blocks.append(VbfBlock(addr=addr, data=data, crc16=crc, body_offset=pos))
        pos += 8 + ln + 2
    if pos != len(body):
        raise ValueError(f"Trailing {len(body) - pos} bytes after VBF blocks")
    return header, stored_fc, body, blocks


def check_stage1_addr_valid(addr: int, size: int) -> bool:
    """Exact mirror of DSP stage-1 loader 0x81C06296..0x81C062EC."""
    if size <= 0:
        return False
    end_incl = addr + size - 1
    if end_incl > 0xFFFFFFFF:
        return False
    below = (addr < STAGE1_FORBIDDEN_LO) and (end_incl < STAGE1_FORBIDDEN_LO)
    above = (addr > STAGE1_FORBIDDEN_HI) and (end_incl > STAGE1_FORBIDDEN_HI)
    return below or above


def parse_and_validate_boot_table(raw: bytes) -> Tuple[int, List[BootSection]]:
    """Exact mirror of DSP stage-1 loader boot-table walker at 0x81C06210."""
    if len(raw) < 8 or (len(raw) & 3) != 0:
        raise ValueError(f"Invalid boot table length: 0x{len(raw):X}")
    if len(raw) > STAGE1_MAX_UNCOMP:
        raise ValueError(f"uncomp_len 0x{len(raw):X} exceeds stage-1 limit 0x{STAGE1_MAX_UNCOMP:X}")

    entry = struct.unpack_from("<I", raw, 0)[0]
    end_word_off = len(raw) - 4
    pos = 4
    idx = 0
    sections: List[BootSection] = []

    while True:
        if pos > end_word_off:
            raise ValueError(f"Boot table cursor 0x{pos:X} overran end_word 0x{end_word_off:X}")
        sz = struct.unpack_from("<I", raw, pos)[0]
        if sz == 0:
            break
        if pos + 8 > end_word_off:
            raise ValueError(f"Boot section {idx} header truncated at 0x{pos:X}")
        addr = struct.unpack_from("<I", raw, pos + 4)[0]
        padded = (sz + 3) & ~3
        next_pos = pos + 8 + padded
        if next_pos > end_word_off:
            raise ValueError(
                f"Boot section {idx} @0x{addr:08X} sz=0x{sz:X} next=0x{next_pos:X} > end_word=0x{end_word_off:X}"
            )
        if not check_stage1_addr_valid(addr, sz):
            raise ValueError(
                f"Boot section {idx} @0x{addr:08X}..0x{addr+sz-1:08X} violates stage-1 forbidden range "
                f"[0x{STAGE1_FORBIDDEN_LO:08X}..0x{STAGE1_FORBIDDEN_HI:08X}]"
            )
        data = raw[pos + 8 : pos + 8 + sz]
        sections.append(
            BootSection(
                idx=idx,
                addr=addr,
                size=sz,
                data=data,
                hdr_off=pos,
                data_off=pos + 8,
                padded_size=padded,
            )
        )
        pos = next_pos
        idx += 1

    # Stage-1 loader 0x81C0632C: CMPEQ cur_ptr, end_word_ptr
    if pos != end_word_off:
        raise ValueError(
            f"Boot table terminator at 0x{pos:X} != exact end_word 0x{end_word_off:X}"
        )

    # Overlap check across all sections
    ordered = sorted(sections, key=lambda s: s.addr)
    for a, b in zip(ordered, ordered[1:]):
        if a.addr + a.size > b.addr:
            raise ValueError(
                f"Overlapping boot sections: sec {a.idx} [0x{a.addr:08X}..0x{a.addr+a.size:08X}) "
                f"and sec {b.idx} [0x{b.addr:08X}..0x{b.addr+b.size:08X})"
            )

    return entry, sections


def parse_and_verify_vbf(vbf_path: pathlib.Path, verbose: bool = True) -> ParsedVbf:
    raw = vbf_path.read_bytes()
    header, stored_fc, body, blocks = parse_vbf_header_and_blocks(raw)

    calc_fc = crc32_ieee(body)
    if calc_fc != stored_fc:
        raise ValueError(f"VBF file_checksum mismatch: calc=0x{calc_fc:08X} stored=0x{stored_fc:08X}")

    if len(blocks) != 3:
        raise ValueError(f"Expected 3 VBF blocks, found {len(blocks)}")

    for b in blocks:
        c16 = crc16_ccitt_false(b.data)
        if c16 != b.crc16:
            raise ValueError(
                f"Block @0x{b.addr:08X} CRC16 mismatch: calc=0x{c16:04X} stored=0x{b.crc16:04X}"
            )

    blk0 = blocks[0].data
    if blocks[0].addr != 0x00200000:
        raise ValueError(f"Unexpected block 0 addr: 0x{blocks[0].addr:08X}")

    magic, clen, ulen, crc_c, crc_u = struct.unpack_from("<5I", blk0, 0)
    if magic != WRAPPER_MAGIC_ZLIB:
        raise ValueError(f"Bad DSP wrapper magic: 0x{magic:08X}")
    if blk0[0x14:0x20] != b"\x00" * 12:
        raise ValueError(f"Non-zero reserved wrapper bytes 0x14..0x1F: {blk0[0x14:0x20].hex()}")
    if clen + 0x20 > STAGE1_MAX_COMP_PLUS_HDR:
        raise ValueError(f"comp_len+0x20 (0x{clen+0x20:X}) > stage-1 limit 0x{STAGE1_MAX_COMP_PLUS_HDR:X}")
    if clen + 0x20 > len(blk0) - 0x100:
        raise ValueError(
            f"comp_len (0x{clen:X}) overlaps trailing 0x100-byte tail in block0 (len 0x{len(blk0):X})"
        )
    if ulen > STAGE1_MAX_UNCOMP:
        raise ValueError(f"uncomp_len (0x{ulen:X}) > stage-1 limit 0x{STAGE1_MAX_UNCOMP:X}")

    comp = blk0[0x20 : 0x20 + clen]
    tail = blk0[0x20 + clen :]

    # Strict zlib wbits<=11 header validation (matching stage-1 inflateInit2_(strm, 11))
    cmf, flg = comp[0], comp[1]
    cm = cmf & 0x0F
    cinfo = (cmf >> 4) & 0x0F
    fdict = (flg >> 5) & 1
    if cm != 8:
        raise ValueError(f"Invalid zlib CM={cm} (expected 8)")
    if cinfo > 3:
        raise ValueError(
            f"Invalid zlib CINFO={cinfo} (window={1 << (cinfo+8)} B > 2048 B stage-1 wbits=11 limit!)"
        )
    if ((cmf << 8) | flg) % 31 != 0:
        raise ValueError(f"Invalid zlib FCHECK header: {comp[:2].hex()}")
    if fdict != 0:
        raise ValueError("Unexpected zlib preset dictionary (FDICT=1)")

    calc_crc_c = crc32_ieee(comp)
    if calc_crc_c != crc_c:
        raise ValueError(f"crc_comp mismatch: calc=0x{calc_crc_c:08X} stored=0x{crc_c:08X}")

    # Decompress strictly with wbits=11 (just like DSP stage-1 loader!)
    do = zlib.decompressobj(wbits=11)
    inflated = do.decompress(comp) + do.flush()
    if not do.eof or do.unused_data:
        raise ValueError(f"Incomplete zlib stream or trailing unused_data={len(do.unused_data)}")
    if len(inflated) != ulen:
        raise ValueError(f"Inflated len 0x{len(inflated):X} != wrapper uncomp_len 0x{ulen:X}")
    stored_adler = struct.unpack(">I", comp[-4:])[0]
    calc_adler = zlib.adler32(inflated) & 0xFFFFFFFF
    if stored_adler != calc_adler:
        raise ValueError(f"Adler32 mismatch: calc=0x{calc_adler:08X} stored=0x{stored_adler:08X}")

    calc_crc_u = crc32_ieee(inflated)
    if calc_crc_u != crc_u:
        raise ValueError(f"crc_uncomp mismatch: calc=0x{calc_crc_u:08X} stored=0x{crc_u:08X}")

    # Trailing BootNfo validation
    bn = blk0.rindex(b"BootNfo\x00")
    if blk0[bn + 0x0C : bn + 0x10] != BOOTNFO_MAGIC:
        raise ValueError(f"Bad BootNfo magic at 0x{bn:X}")
    bn_start, bn_end, bn_crc = struct.unpack_from(">3I", blk0, bn + 0x1C)
    expected_end = blocks[0].addr + len(blk0) - 1
    if bn_start != blocks[0].addr or bn_end != expected_end:
        raise ValueError(
            f"BootNfo range [0x{bn_start:08X}..0x{bn_end:08X}] != expected [0x{blocks[0].addr:08X}..0x{expected_end:08X}]"
        )
    calc_bn_crc = crc32_ieee(blk0[: bn + 0x24] + blk0[bn + 0x28 :])
    if calc_bn_crc != bn_crc:
        raise ValueError(f"BootNfo+0x24 CRC32 mismatch: calc=0x{calc_bn_crc:08X} stored=0x{bn_crc:08X}")

    # Exact stage-1 boot-table walk
    entry, sections = parse_and_validate_boot_table(inflated)

    if verbose:
        print(f"[VERIFY OK] {vbf_path.name} ({len(raw):,} B, SHA256={sha256_hex(raw)[:16]}...)")
        print(f"  VBF file_checksum : 0x{stored_fc:08X} (MATCH)")
        for i, b in enumerate(blocks):
            print(f"  VBF block[{i}]      : @0x{b.addr:08X} len=0x{len(b.data):X} CRC16=0x{b.crc16:04X} (MATCH)")
        print(
            f"  DSP wrapper       : comp_len=0x{clen:X} ({clen:,} B) uncomp_len=0x{ulen:X} ({ulen:,} B) "
            f"zlib={comp[:2].hex()} (CINFO={cinfo}, win={1<<(cinfo+8)} B)"
        )
        print(f"  crc_comp          : 0x{crc_c:08X} (MATCH)")
        print(f"  crc_uncomp        : 0x{crc_u:08X} (MATCH)")
        print(f"  BootNfo @0x{bn:X} : [0x{bn_start:08X}..0x{bn_end:08X}] CRC32=0x{bn_crc:08X} (MATCH)")
        print(f"  Boot table        : entry=0x{entry:08X}, {len(sections)} sections, terminator @0x{len(inflated)-4:X} (EXACT)")

    return ParsedVbf(
        header=header,
        file_checksum_stored=stored_fc,
        blocks=blocks,
        body=body,
        comp_len=clen,
        uncomp_len=ulen,
        crc_comp_stored=crc_c,
        crc_uncomp_stored=crc_u,
        comp_stream=comp,
        tail=tail,
        bootnfo_off=bn,
        bootnfo_start=bn_start,
        bootnfo_end=bn_end,
        bootnfo_crc_stored=bn_crc,
        inflated=inflated,
        entry=entry,
        sections=sections,
    )


def find_va_in_sections(sections: Sequence[BootSection], va: int, size: int = 4) -> Tuple[BootSection, int]:
    for s in sections:
        if s.addr <= va and va + size <= s.addr + s.size:
            return s, s.data_off + (va - s.addr)
    raise ValueError(f"DSP VA 0x{va:08X} (size {size}) not found in any boot-table section")


def extract_elf_load_sections(
    elf_path: pathlib.Path, section_filter: Optional[Sequence[str]] = None
) -> List[Tuple[str, int, bytes, bool]]:
    """Parse a 32-bit little-endian C6000 ELF (.out) and extract PROGBITS+ALLOC sections."""
    blob = elf_path.read_bytes()
    if blob[:4] != b"\x7fELF" or blob[4] != 1 or blob[5] != 1:
        raise ValueError(f"{elf_path} is not a 32-bit little-endian ELF")
    e_machine = struct.unpack_from("<H", blob, 18)[0]
    if e_machine != 140:  # EM_TI_C6000
        raise ValueError(f"{elf_path}: unexpected e_machine={e_machine} (expected 140 EM_TI_C6000)")

    e_shoff = struct.unpack_from("<I", blob, 32)[0]
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHH", blob, 46)

    shstr_hdr_off = e_shoff + e_shstrndx * e_shentsize
    shstr_off, shstr_sz = struct.unpack_from("<II", blob, shstr_hdr_off + 16)
    shstr = blob[shstr_off : shstr_off + shstr_sz]

    def get_name(off: int) -> str:
        end = shstr.index(0, off)
        return shstr[off:end].decode("ascii", errors="replace")

    out: List[Tuple[str, int, bytes, bool]] = []
    for i in range(e_shnum):
        off = e_shoff + i * e_shentsize
        sh_name, sh_type, sh_flags, sh_addr, sh_offset, sh_size = struct.unpack_from("<6I", blob, off)
        name = get_name(sh_name)
        is_alloc = bool(sh_flags & 0x2)
        is_exec = bool(sh_flags & 0x4)
        is_write = bool(sh_flags & 0x1)
        if not is_alloc or sh_size == 0:
            continue
        if sh_type == 8:  # SHT_NOBITS (.bss / .far)
            if 0x81000000 <= sh_addr < 0x81400000:
                raise ValueError(
                    f"Writable NOBITS section {name} @0x{sh_addr:08X} lies inside CODE SEG CRC range!"
                )
            continue
        if sh_type != 1:  # SHT_PROGBITS
            continue
        if section_filter and name not in section_filter:
            continue
        if is_write and 0x81000000 <= sh_addr < 0x81400000:
            raise ValueError(
                f"Writable section {name} @0x{sh_addr:08X} lies inside runtime CODE SEG CRC range!"
            )
        sec_data = blob[sh_offset : sh_offset + sh_size]
        out.append((name, sh_addr, sec_data, is_exec))

    if not out:
        raise ValueError(f"No matching PROGBITS+ALLOC sections found in {elf_path}")
    return out


def build_inflated_image(
    parsed_stock: ParsedVbf,
    word_patches: Sequence[Tuple[int, int, int]],
    extra_sections: Sequence[Tuple[str, int, bytes]],
) -> bytes:
    """Apply in-place word patches and append new boot sections before the 0x00000000 terminator."""
    buf = bytearray(parsed_stock.inflated)

    # 1. In-place 32-bit word patches with mandatory stock-word check
    for va, expected_word, new_word in word_patches:
        sec, fo = find_va_in_sections(parsed_stock.sections, va, 4)
        actual = struct.unpack_from("<I", buf, fo)[0]
        if actual != expected_word:
            raise ValueError(
                f"Stock word mismatch at VA 0x{va:08X} (sec {sec.idx}, fo 0x{fo:X}): "
                f"actual=0x{actual:08X}, expected=0x{expected_word:08X}"
            )
        struct.pack_into("<I", buf, fo, new_word)
        print(
            f"  [PATCH WORD] VA 0x{va:08X} (sec {sec.idx:02d}, fo 0x{fo:X}): "
            f"0x{expected_word:08X} -> 0x{new_word:08X}"
        )

    # 2. Append new boot-table sections strictly before the 0x00000000 terminator
    if extra_sections:
        term_off = len(buf) - 4
        if struct.unpack_from("<I", buf, term_off)[0] != 0:
            raise ValueError("Missing 0x00000000 terminator at end of stock boot table")
        del buf[term_off:]  # strip trailing terminator

        for name, addr, data in extra_sections:
            sz = len(data)
            if not check_stage1_addr_valid(addr, sz):
                raise ValueError(
                    f"Extra section {name} @0x{addr:08X} (sz=0x{sz:X}) violates stage-1 range limits"
                )
            padded = (sz + 3) & ~3
            pad_len = padded - sz
            hdr_off = len(buf)
            buf += struct.pack("<II", sz, addr)
            buf += data
            if pad_len:
                buf += b"\x00" * pad_len
            print(
                f"  [ADD SEC]    {name:16s} @0x{addr:08X}..0x{addr+sz-1:08X} "
                f"sz=0x{sz:X} ({sz} B, pad={pad_len}) boot_off=0x{hdr_off:X}"
            )

        buf += struct.pack("<I", 0)  # re-append exact 0x00000000 terminator

    # Validate the assembled boot table immediately
    parse_and_validate_boot_table(bytes(buf))
    return bytes(buf)


def reseal_vbf(
    parsed_stock: ParsedVbf,
    new_inflated: bytes,
    preserve_comp_stream: Optional[bytes] = None,
) -> bytes:
    """Recompress (zlib level=9, wbits=11), rebuild block 0 with stock length/tail,
    recompute all 6 checksum layers, and return complete VBF bytes."""
    stock_blk0 = parsed_stock.blocks[0].data
    stock_blk0_len = len(stock_blk0)
    stock_tail_len = 0x100  # 0x80 Sec1 copy + 0x7C BootNfo + 4 zero bytes
    stock_tail = stock_blk0[stock_blk0_len - stock_tail_len :]
    max_comp_len = stock_blk0_len - 0x20 - stock_tail_len  # == stock comp_len (0x176F5C)

    if preserve_comp_stream is not None:
        new_comp = preserve_comp_stream
    else:
        co = zlib.compressobj(level=9, method=zlib.DEFLATED, wbits=11)
        new_comp = co.compress(new_inflated) + co.flush()

    if len(new_comp) > max_comp_len:
        raise ValueError(
            f"Compressed stream ({len(new_comp)} B) exceeds fixed block0 budget ({max_comp_len} B)!"
        )
    if len(new_comp) + 0x20 > STAGE1_MAX_COMP_PLUS_HDR:
        raise ValueError("Compressed stream exceeds stage-1 2 MB flash limit!")

    crc_c = crc32_ieee(new_comp)
    crc_u = crc32_ieee(new_inflated)

    # Assemble block 0 keeping exact stock length (0x17707C) and exact BootNfo offset (0x176FFC)
    pad_len = max_comp_len - len(new_comp)
    blk0 = bytearray()
    blk0 += struct.pack("<5I", WRAPPER_MAGIC_ZLIB, len(new_comp), len(new_inflated), crc_c, crc_u)
    blk0 += b"\x00" * 12
    blk0 += new_comp
    blk0 += b"\x00" * pad_len
    blk0 += stock_tail
    assert len(blk0) == stock_blk0_len

    # Update BootNfo+0x24 CRC32 (BE)
    bn = blk0.rindex(b"BootNfo\x00")
    bn_crc = crc32_ieee(bytes(blk0[: bn + 0x24]) + bytes(blk0[bn + 0x28 :]))
    struct.pack_into(">I", blk0, bn + 0x24, bn_crc)

    # Reassemble VBF body (blocks 0, 1, 2 with CRC16)
    new_body = bytearray()
    for i, b in enumerate(parsed_stock.blocks):
        bdata = bytes(blk0) if i == 0 else b.data
        c16 = crc16_ccitt_false(bdata)
        new_body += struct.pack(">II", b.addr, len(bdata))
        new_body += bdata
        new_body += struct.pack(">H", c16)

    # Update ASCII file_checksum in VBF header (preserve exact formatting)
    new_fc = crc32_ieee(bytes(new_body))
    m = re.search(rb"(file_checksum\s*=\s*0x)([0-9A-Fa-f]+)(\s*;)", parsed_stock.header)
    if not m:
        raise ValueError("Could not locate file_checksum in header")
    fc_hex = f"{new_fc:08X}".encode("ascii")
    new_header = (
        parsed_stock.header[: m.start(2)] + fc_hex + parsed_stock.header[m.end(2) :]
    )
    assert len(new_header) == len(parsed_stock.header)
    return new_header + bytes(new_body)


def write_boot_table_elf(entry: int, sections: Sequence[BootSection], elf_out: pathlib.Path) -> None:
    """Wrap a parsed boot table into a minimal C64x+ ELF for TI dis6x verification."""
    secs = []
    for s in sections:
        is_code = (s.idx in STOCK_CODE_SECS) or (s.addr >= 0x81221200 and s.addr < 0x81400000)
        name = f".sec{s.idx:02d}_{'text' if is_code else 'data'}"
        secs.append((name, s.addr, s.data, is_code))

    shstr = b"\x00"
    names = []
    for n, *_ in secs:
        names.append(len(shstr))
        shstr += n.encode("ascii") + b"\x00"
    attr_name = len(shstr)
    shstr += b".c6xabi.attributes\x00"
    shstr_name = len(shstr)
    shstr += b".shstrtab\x00"

    off = 52
    offs = []
    blobs = []
    for _, _, d, _ in secs:
        off = (off + 31) & ~31
        offs.append(off)
        blobs.append(d)
        off += len(d)
    attr_off = off
    off += len(C6X_EABI_ATTR)
    shstr_off = off
    off += len(shstr)
    off = (off + 3) & ~3
    shoff = off
    nsec = len(secs) + 3

    ehdr = b"\x7fELF" + bytes([1, 1, 1, 0]) + b"\x00" * 8
    ehdr += struct.pack(
        "<HHIIIIIHHHHHH", 2, 140, 1, entry, 0, shoff, 0, 52, 0, 0, 40, nsec, nsec - 1
    )
    out_b = bytearray(ehdr)
    for o, d in zip(offs, blobs):
        out_b += b"\x00" * (o - len(out_b))
        out_b += d
    out_b += C6X_EABI_ATTR
    out_b += shstr
    out_b += b"\x00" * (shoff - len(out_b))
    out_b += b"\x00" * 40
    for (n, a, d, code), ni, o in zip(secs, names, offs):
        flags = 0x2 | (0x4 if code else 0x1)
        out_b += struct.pack("<IIIIIIIIII", ni, 1, flags, a, o, len(d), 0, 0, 32, 0)
    out_b += struct.pack("<IIIIIIIIII", attr_name, 0x70000003, 0, 0, attr_off, len(C6X_EABI_ATTR), 0, 0, 1, 0)
    out_b += struct.pack("<IIIIIIIIII", shstr_name, 3, 0, 0, shstr_off, len(shstr), 0, 0, 1, 0)
    elf_out.write_bytes(bytes(out_b))


def dis6x_inspect(
    parsed: ParsedVbf,
    addrs: Sequence[int],
    ti_bin: pathlib.Path = DEFAULT_TI_BIN,
    context_lines: int = 3,
    dump_sec_addrs: Sequence[int] = (),
) -> str:
    """Disassemble patched sites and/or added code-cave sections using TI dis6x."""
    dis6x = ti_bin / "dis6x.exe"
    if not dis6x.exists():
        raise FileNotFoundError(f"TI dis6x not found at {dis6x}")

    with tempfile.TemporaryDirectory(prefix="dsp_vbf_dis_") as td:
        elf_path = pathlib.Path(td) / "verify.elf"
        write_boot_table_elf(parsed.entry, parsed.sections, elf_path)
        proc = subprocess.run(
            [str(dis6x), str(elf_path)],
            capture_output=True,
            text=True,
            check=True,
        )
        lines = proc.stdout.splitlines()

    addr_re = re.compile(r"^([0-9a-f]{8})\s+")
    addr_idx: Dict[int, int] = {}
    for i, ln in enumerate(lines):
        m = addr_re.match(ln)
        if m:
            addr_idx[int(m.group(1), 16)] = i

    out_chunks: List[str] = []
    for a in addrs:
        idx = addr_idx.get(a)
        if idx is None:
            raise ValueError(f"dis6x output missing expected address 0x{a:08X}")
        lo = max(0, idx - context_lines)
        hi = min(len(lines), idx + context_lines + 1)
        out_chunks.append(f"--- dis6x @ 0x{a:08X} ---")
        out_chunks.extend(lines[lo:hi])

    for sa in dump_sec_addrs:
        sec = next((s for s in parsed.sections if s.addr == sa), None)
        if sec is None:
            raise ValueError(f"No boot section starts at 0x{sa:08X}")
        out_chunks.append(f"--- dis6x section @ 0x{sa:08X} ({sec.size} B) ---")
        for ln in lines:
            m = addr_re.match(ln)
            if m:
                v = int(m.group(1), 16)
                if sec.addr <= v < sec.addr + sec.size:
                    out_chunks.append(ln)

    return "\n".join(out_chunks)


def parse_word_patch_spec(spec: str) -> Tuple[int, int, int]:
    parts = spec.split(":")
    if len(parts) != 3:
        raise argparse.ArgumentTypeError(
            f"Invalid --patch-word '{spec}'; expected addr:expected:new (hex)"
        )
    return int(parts[0], 0), int(parts[1], 0), int(parts[2], 0)


def parse_bin_spec(spec: str) -> Tuple[int, pathlib.Path]:
    parts = spec.split(":", 1)
    if len(parts) != 2:
        raise argparse.ArgumentTypeError(f"Invalid --add-bin '{spec}'; expected addr:path")
    return int(parts[0], 0), pathlib.Path(parts[1])


def cmd_selftest(args: argparse.Namespace) -> int:
    stock_path = pathlib.Path(args.stock)
    print("=== SELF-TEST 1: Stock VBF full verification ===")
    stock_raw = stock_path.read_bytes()
    parsed = parse_and_verify_vbf(stock_path, verbose=True)

    print("\n=== SELF-TEST 2: Exact stream round-trip (zero-diff VBF check) ===")
    rt_exact = reseal_vbf(parsed, parsed.inflated, preserve_comp_stream=parsed.comp_stream)
    if rt_exact != stock_raw:
        diffs = sum(1 for a, b in zip(rt_exact, stock_raw) if a != b)
        raise AssertionError(
            f"Exact round-trip mismatch! len {len(rt_exact)} vs {len(stock_raw)}, diffs={diffs}"
        )
    print(f"  [PASS] Exact round-trip is BYTE-IDENTICAL to stock ({len(rt_exact):,} B, SHA256={sha256_hex(rt_exact)})")

    print("\n=== SELF-TEST 3: zlib(level=9, wbits=11) recompress round-trip ===")
    rt_recomp = reseal_vbf(parsed, parsed.inflated)
    with tempfile.TemporaryDirectory(prefix="dsp_vbf_st_") as td:
        tmp_vbf = pathlib.Path(td) / "stock_recomp.vbf"
        tmp_vbf.write_bytes(rt_recomp)
        parsed_recomp = parse_and_verify_vbf(tmp_vbf, verbose=True)
        if parsed_recomp.inflated != parsed.inflated:
            raise AssertionError("Recompressed inflated boot table differs from stock!")
        saved = parsed.comp_len - parsed_recomp.comp_len
        print(
            f"  [PASS] Inflated boot table is BYTE-IDENTICAL ({len(parsed.inflated):,} B); "
            f"compressed saved {saved:,} B ({parsed.comp_len:,} -> {parsed_recomp.comp_len:,} B)"
        )
    print("\nALL SELF-TESTS PASSED!")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    vbf_path = pathlib.Path(args.vbf)
    parsed = parse_and_verify_vbf(vbf_path, verbose=True)
    if args.dis6x_addrs or args.dis6x_secs:
        addrs = [int(x, 0) for x in args.dis6x_addrs.split(",") if x] if args.dis6x_addrs else []
        secs = [int(x, 0) for x in args.dis6x_secs.split(",") if x] if args.dis6x_secs else []
        out = dis6x_inspect(parsed, addrs=addrs, ti_bin=pathlib.Path(args.ti_bin), dump_sec_addrs=secs)
        print("\n" + out)
    return 0


def cmd_build(args: argparse.Namespace) -> int:
    stock_path = pathlib.Path(args.stock)
    out_path = pathlib.Path(args.out)

    print(f"=== Loading & verifying stock VBF: {stock_path} ===")
    parsed_stock = parse_and_verify_vbf(stock_path, verbose=True)

    word_patches = [parse_word_patch_spec(s) for s in (args.patch_word or [])]
    extra_sections: List[Tuple[str, int, bytes]] = []

    if args.add_elf:
        sec_filter = [s.strip() for s in args.elf_sections.split(",") if s.strip()] if args.elf_sections else None
        for elf_p in args.add_elf:
            ep = pathlib.Path(elf_p)
            if args.expect_entry:
                want_e = int(args.expect_entry, 0)
                elf_entry = struct.unpack_from("<I", ep.read_bytes(), 24)[0]
                if elf_entry != want_e:
                    raise ValueError(
                        f"ELF {ep.name} entry 0x{elf_entry:08X} != expected 0x{want_e:08X}!"
                    )
                print(f"  [ELF ENTRY]  {ep.name}: 0x{elf_entry:08X} (MATCH)")
            for name, addr, data, _ in extract_elf_load_sections(ep, sec_filter):
                extra_sections.append((name, addr, data))

    for bin_spec in args.add_bin or []:
        addr, bp = parse_bin_spec(bin_spec)
        extra_sections.append((bp.name, addr, bp.read_bytes()))

    print("\n=== Applying patches to inflated DSP boot table ===")
    new_inflated = build_inflated_image(parsed_stock, word_patches, extra_sections)

    print("\n=== Recompressing (zlib level=9, wbits=11) & resealing all CRC layers ===")
    new_vbf_bytes = reseal_vbf(parsed_stock, new_inflated)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(new_vbf_bytes)

    print("\n=== Independent read-back verification ===")
    parsed_out = parse_and_verify_vbf(out_path, verbose=True)
    saved = parsed_stock.comp_len - parsed_out.comp_len
    print(
        f"  Compressed delta  : {parsed_out.comp_len - parsed_stock.comp_len:+,d} B "
        f"(saved {saved:,d} B; pad before tail = {parsed_stock.comp_len - parsed_out.comp_len:,d} B)"
    )

    # Confirm all word patches in read-back image
    for va, _, new_word in word_patches:
        _, fo = find_va_in_sections(parsed_out.sections, va, 4)
        actual = struct.unpack_from("<I", parsed_out.inflated, fo)[0]
        if actual != new_word:
            raise AssertionError(f"Read-back word check failed at 0x{va:08X}")
    # Confirm all added sections in read-back image
    for name, addr, data in extra_sections:
        sec = next((s for s in parsed_out.sections if s.addr == addr), None)
        if sec is None or sec.data != data:
            raise AssertionError(f"Read-back section check failed for {name} @0x{addr:08X}")

    # Run dis6x check if requested or automatically on patched sites + added sections
    dis_addrs = [va for va, _, _ in word_patches]
    dis_secs = [addr for _, addr, _ in extra_sections if 0x81000000 <= addr < 0x81400000]
    if args.dis6x_addrs:
        dis_addrs.extend(int(x, 0) for x in args.dis6x_addrs.split(",") if x)
    if (dis_addrs or dis_secs) and not args.no_dis6x:
        print("\n=== TI dis6x verification ===")
        dis_txt = dis6x_inspect(
            parsed_out,
            addrs=dis_addrs,
            ti_bin=pathlib.Path(args.ti_bin),
            dump_sec_addrs=dis_secs,
        )
        print(dis_txt)
        if args.dis6x_log:
            pathlib.Path(args.dis6x_log).write_text(dis_txt + "\n", encoding="utf-8")

    print(f"\n[SUCCESS] Built & verified: {out_path} ({len(new_vbf_bytes):,} B)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="TI DM6437 DSP VBF Builder & Verifier (F1FT-14F397-BE)")
    ap.add_argument("--ti-bin", default=str(DEFAULT_TI_BIN), help="Path to TI C6000 CGT bin directory")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_st = sub.add_parser("selftest", help="Run stock round-trip & zero-diff self-tests")
    p_st.add_argument("--stock", default=str(DEFAULT_STOCK_VBF))
    p_st.set_defaults(func=cmd_selftest)

    p_vf = sub.add_parser("verify", help="Independently verify any DSP VBF")
    p_vf.add_argument("vbf")
    p_vf.add_argument("--dis6x-addrs", default="")
    p_vf.add_argument("--dis6x-secs", default="")
    p_vf.set_defaults(func=cmd_verify)

    p_bd = sub.add_parser("build", help="Patch, reseal, and verify a DSP VBF")
    p_bd.add_argument("--stock", default=str(DEFAULT_STOCK_VBF))
    p_bd.add_argument("--out", required=True)
    p_bd.add_argument("--patch-word", action="append", help="VA:expected_stock:new_word (hex)")
    p_bd.add_argument("--add-elf", action="append", help="TI cl6x linked ELF (.out) to inject")
    p_bd.add_argument("--expect-entry", default="", help="Assert ELF e_entry matches this VA (hex)")
    p_bd.add_argument("--elf-sections", default="", help="Optional comma-separated ELF section names")
    p_bd.add_argument("--add-bin", action="append", help="VA:raw_bin_path to inject as boot section")
    p_bd.add_argument("--dis6x-addrs", default="", help="Extra VAs to disassemble with dis6x")
    p_bd.add_argument("--dis6x-log", default="", help="Save dis6x verification output to file")
    p_bd.add_argument("--no-dis6x", action="store_true")
    p_bd.set_defaults(func=cmd_build)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
