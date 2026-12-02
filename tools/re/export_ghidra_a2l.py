#!/usr/bin/env python3
"""Export IPMA reverse-engineering artifacts to Ghidra import scripts and an
ASAP2 (.a2l) calibration description, with built-in cross-validation.

Target ECU
    Ford Focus Mk3.5 IPMA, Continental CSF2F0 / Smart Camera CSF2F0
    Renesas M32192 (M32R, big-endian) host MCU + TI TMS320DM6437Q vision DSP

Inputs (all optional; missing files are skipped, never fatal)
    docs/re/m32r_symbols.tsv      M32R host symbol table      (F1FT-14F397-AG)
    docs/re/dsp_symbols.tsv       DM6437 DSP symbol table     (F1FT-14F397-BE)
    docs/re/cal_schema.json       calibration record schema   (F1FT-14F398-AG)
    docs/re/m32r_uds_tables.json  UDS/DID/DTC/NVM tables      (F1FT-14F397-AG)

Outputs (written into --out-dir, default docs/re/)
    ghidra_import_m32r.py         Ghidra script: M32R symbols/labels/comments
    ghidra_import_dsp.py          Ghidra script: DM6437 symbols/labels/comments
    F1FT-14F398-AG.a2l            ASAP2 1.61 skeleton for the calibration block

Usage (run from the IPMA repo root)
    python -B tools/re/export_ghidra_a2l.py --self-test
    python -B tools/re/export_ghidra_a2l.py --stats
    python -B tools/re/export_ghidra_a2l.py
    python -B tools/re/export_ghidra_a2l.py --strict
    python -B tools/re/export_ghidra_a2l.py --a2l-records 27,28,29
    python -B tools/re/export_ghidra_a2l.py --only m32r --dry-run

Cross-validation performed on every run
    * symbols: duplicate addresses, overlapping ranges, addresses outside the
      documented flash/RAM/DSP maps;
    * calibration: 0x00902000 + record_offset + field_offset inside the block,
      record flash_addr and container size/load address against the constants
      here, field spans against their declared size/alignment;
    * calibration stock values against the real image
      (firmware/stock/extracted/F1FT-14F398-AG.block00.0x00902000.bin, big-endian);
    * UDS/DEM table anchors and all handler addresses against the M32R symbols;
    * the emitted .a2l is re-parsed and checked block-by-block against the
      address ledger produced while generating it.

Design rules
    * Read-only with respect to every input; only the three outputs are written.
    * Every parser is tolerant: known columns are looked up by name (several
      accepted spellings), unknown extra columns and extra JSON keys are kept in
      an ``extra`` mapping and never abort parsing.
    * All emitted Ghidra scripts are valid Python 2.7 *and* Python 3 source
      (Ghidra ships Jython 2.7; Ghidra 11.2+ may run CPython) so they can be
      syntax-checked with ``compile()`` during ``--self-test``.
    * Calibration addresses are always ``0x00902000 + rec_offset + field_offset``;
      any absolute address found in the schema is cross-checked against that
      formula and reported as an error when it disagrees.
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import shutil
import struct
import sys
import tempfile
from bisect import bisect_right
from dataclasses import dataclass, field as dc_field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

# --------------------------------------------------------------------------- #
# Constants
# --------------------------------------------------------------------------- #

REPO_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_M32R_SYMS = REPO_ROOT / "docs" / "re" / "m32r_symbols.tsv"
DEFAULT_DSP_SYMS = REPO_ROOT / "docs" / "re" / "dsp_symbols.tsv"
DEFAULT_CAL_SCHEMA = REPO_ROOT / "docs" / "re" / "cal_schema.json"
DEFAULT_UDS_JSON = REPO_ROOT / "docs" / "re" / "m32r_uds_tables.json"
DEFAULT_CAL_BIN = (REPO_ROOT / "firmware" / "stock" / "extracted"
                   / "F1FT-14F398-AG.block00.0x00902000.bin")
DEFAULT_OUT_DIR = REPO_ROOT / "docs" / "re"

OUT_GHIDRA_M32R = "ghidra_import_m32r.py"
OUT_GHIDRA_DSP = "ghidra_import_dsp.py"
OUT_A2L = "F1FT-14F398-AG.a2l"

EXE_FIRMWARE = "F1FT-14F397-AG"
CAL_FIRMWARE = "F1FT-14F398-AG"
DSP_FIRMWARE = "F1FT-14F397-BE"

# --- M32R (F1FT-14F397-AG) memory map -------------------------------------- #
FLASH_BASE = 0x00010000
FLASH_END = 0x000F4E38          # exclusive; image is 0x00010000..0x000F4E37
RAM_BASE = 0x00800000
RAM_END = 0x00840000            # exclusive
HPI_WINDOW_BASE = 0x00100000    # host <-> DSP peripheral window (not RAM)
HPI_WINDOW_END = 0x00100020

# --- Calibration block (F1FT-14F398-AG) ----------------------------------- #
CAL_BASE = 0x00902000
CAL_SIZE = 25613                # 0x640D bytes of payload
CAL_END = CAL_BASE + CAL_SIZE   # exclusive

# --- DM6437 DSP memory map ------------------------------------------------ #
DSP_DDR2_BASE = 0x80000000
DSP_DDR2_END = 0x82000000
DSP_L2_BASE = 0x10800000
DSP_L2_END = 0x10820000
DSP_CONST_BASE = 0x81000000     # .const (section 15)
DSP_CONST_END = 0x81110208
DSP_TEXT_BASE = 0x81110220      # .sec09_text .. .sec07_text
DSP_TEXT_END = 0x81221200
DSP_SEC00_BASE = 0x80000000     # .sec00_text reset trampoline
DSP_SEC00_END = 0x80000040

DSP_RANGES: Tuple[Tuple[str, int, int], ...] = (
    ("DDR2", DSP_DDR2_BASE, DSP_DDR2_END),
    ("L2SRAM", DSP_L2_BASE, DSP_L2_END),
    (".const", DSP_CONST_BASE, DSP_CONST_END),
    (".text", DSP_TEXT_BASE, DSP_TEXT_END),
    (".sec00_text", DSP_SEC00_BASE, DSP_SEC00_END),
)

M32R_RANGES: Tuple[Tuple[str, int, int], ...] = (
    ("FLASH", FLASH_BASE, FLASH_END),
    ("RAM", RAM_BASE, RAM_END),
    ("HPI", HPI_WINDOW_BASE, HPI_WINDOW_END),
    ("CAL", CAL_BASE, CAL_END),
)

# Engineering records proven in docs/architecture/calibration_record_selection.md
KNOWN_RECORDS: Dict[int, str] = {
    5: "LKA/LCA active record (0x624 B, cal+0x2090, flash 0x00904090)",
    27: "AHB active record (0xC8 B, cal+0x61B4, flash 0x009081B4)",
    28: "AHB variant (0xC8 B, cal+0x627C, flash 0x0090827C)",
    29: "AHB variant (0xC8 B, cal+0x6344, flash 0x00908344)",
}

EXIT_OK = 0
EXIT_FAIL = 1
EXIT_STRICT = 2


class DataError(Exception):
    """Raised when an input file exists but cannot be interpreted at all."""


# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #

_HEX_OR_DEC = re.compile(r"^\s*(?:0[xX](?P<hex>[0-9A-Fa-f_]+)|(?P<dec>\d+))\s*$")


def parse_int(value: Any) -> Optional[int]:
    """Parse ``0x...``/decimal/``int``/``None`` into an int, else ``None``."""
    if value is None:
        return None
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    text = str(value).strip()
    if not text:
        return None
    match = _HEX_OR_DEC.match(text)
    if not match:
        try:
            return int(float(text))
        except ValueError:
            return None
    try:
        if match.group("hex") is not None:
            return int(match.group("hex").replace("_", ""), 16)
        return int(match.group("dec"), 10)
    except ValueError:
        return None


def fmt_addr(value: int) -> str:
    return "0x%08X" % (value & 0xFFFFFFFF)


def fmt_size(value: int) -> str:
    return "0x%X" % value


def clean_ascii(text: Any) -> str:
    """Force ASCII (Ghidra Jython 2.7 sources and .a2l strings are safer so)."""
    if text is None:
        return ""
    out = str(text).replace("\r", " ").replace("\n", " ").replace("\t", " ")
    out = out.encode("ascii", "replace").decode("ascii")
    return re.sub(r"\s+", " ", out).strip()


def pick(mapping: Dict[str, Any], *names: str, default: Any = None) -> Any:
    """Return the first present key among ``names`` (case-insensitive)."""
    if not isinstance(mapping, dict):
        return default
    lowered = {str(key).strip().lower(): value for key, value in mapping.items()}
    for name in names:
        key = name.strip().lower()
        if key in lowered and lowered[key] not in (None, ""):
            return lowered[key]
    return default


_G_A2L_NAME = re.compile(r"[^A-Za-z0-9_]")
_A2L_KEYWORDS = frozenset(
    """VALUE CURVE MAP VAL_BLK ASCII IDENTICAL RAT_FUNC LINEAR TAB_INTP
    TAB_NOINTP TAB_VERB FORMAT""".split()
)


def a2l_ident(text: Any, fallback: str = "X") -> str:
    base = _G_A2L_NAME.sub("_", clean_ascii(text)).strip("_") or fallback
    if base[0].isdigit():
        base = "X" + base
    if base.upper() in _A2L_KEYWORDS:
        base = "_" + base
    return base


def uniquify(base: str, seen: set, max_len: int = 32) -> str:
    """Return a unique identifier, truncated to ``max_len`` characters."""
    candidate = base[:max_len]
    if candidate not in seen:
        seen.add(candidate)
        return candidate
    counter = 2
    while True:
        suffix = "_%d" % counter
        candidate = base[: max_len - len(suffix)] + suffix
        if candidate not in seen:
            seen.add(candidate)
            return candidate
        counter += 1


_G_GHIDRA_NAME = re.compile(r"[^A-Za-z0-9_.$]")


def ghidra_ident(text: Any, fallback: str) -> str:
    base = _G_GHIDRA_NAME.sub("_", clean_ascii(text)).strip("_") or fallback
    if base[0].isdigit():
        base = "_" + base
    return base[:180]


_DATA_NAME_HINTS = re.compile(
    r"(?i)(^boot_hdr|^g_|_table$|_tbl|_cfg$|_config$|_struct$|_buf\b|_buffer"
    r"|_map$|_array$|_str$|_string$|^rodata|_const$|_vec$|_vector$|_descriptor)"
)


# --------------------------------------------------------------------------- #
# Symbol model + TSV parsing
# --------------------------------------------------------------------------- #

@dataclass
class Symbol:
    addr: int
    end_addr: int
    name: str
    layer: str = ""
    subsystem: str = ""
    source_tu: str = ""
    callers: int = 0
    callees: int = 0
    confidence: str = ""
    notes: str = ""
    kind: str = "fn"          # "fn" | "data"
    extra: Dict[str, str] = dc_field(default_factory=dict)

    @property
    def size(self) -> int:
        return max(0, self.end_addr - self.addr)

    def comment(self) -> str:
        parts: List[str] = []
        if self.layer:
            tag = "%s/%s" % (self.layer, self.subsystem) if self.subsystem else self.layer
            parts.append(tag)
        if self.confidence:
            parts.append("[%s]" % self.confidence)
        parts.append("%s..%s (%s B)" % (fmt_addr(self.addr), fmt_addr(self.end_addr),
                                        fmt_size(self.size)))
        if self.source_tu:
            parts.append("TU: %s" % self.source_tu)
        if self.callers or self.callees:
            parts.append("callers=%d callees=%d" % (self.callers, self.callees))
        if self.notes:
            parts.append(self.notes)
        return clean_ascii(" | ".join(part for part in parts if part))


def read_tsv(path: Path) -> Tuple[List[str], List[Dict[str, str]], Dict[str, List[str]]]:
    """Read a TSV with a header row.

    Returns ``(header, rows, extras)``. ``rows`` maps lower-cased column name to
    value; ``extras`` holds any columns beyond the declared header (row index ->
    list of values) so unusual future layouts never break parsing.
    """
    try:
        text = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    except OSError as exc:
        raise DataError("cannot read %s: %s" % (path, exc))
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        raise DataError("%s is empty" % path)
    header = [cell.strip().lower() for cell in lines[0].split("\t")]
    if not any(name in ("addr", "address", "start", "start_addr") for name in header):
        raise DataError("%s: unexpected header %r (expected an address column)"
                        % (path, lines[0][:80]))
    rows: List[Dict[str, str]] = []
    extras: Dict[str, List[str]] = {}
    for index, line in enumerate(lines[1:]):
        cells = line.split("\t")
        extra = cells[len(header):]
        cells = cells[: len(header)] + [""] * max(0, len(header) - len(cells))
        rows.append({name: cells[pos].strip() for pos, name in enumerate(header)})
        if extra:
            extras[str(index)] = [cell.strip() for cell in extra]
    return header, rows, extras


_KNOWN_COLUMNS = frozenset(
    """addr address start start_addr end_addr end end_address size size_bytes len length
    name symbol label layer subsystem source_tu tu callers_count callees_count callers
    callees confidence notes comment kind symbol_type is_code type""".split()
)


def _symbol_kind(row: Dict[str, str], kind_hint: str, end_addr: int, addr: int) -> str:
    explicit = pick(row, "kind", "symbol_type", "is_code", "type")
    if explicit is not None:
        text = str(explicit).strip().lower()
        if text in ("data", "object", "variable", "rodata", "bss", "false", "0"):
            return "data"
        if text in ("fn", "func", "function", "code", "text", "true", "1"):
            return "fn"
    layer = str(pick(row, "layer", default="") or "").upper()
    if kind_hint == "dsp":
        if layer.startswith(("DATA_", "BSS", "CONST", "DP")):
            return "data"
    elif layer in ("BOOT_INFO", "INTEGRITY") and end_addr - addr <= 0x40:
        return "data"
    name = str(pick(row, "name", "symbol", "label", default="") or "")
    if _DATA_NAME_HINTS.search(name):
        return "data"
    return "fn"


def load_symbols(path: Path, kind_hint: str = "m32r") -> List[Symbol]:
    """Load a symbol TSV. Raises :class:`DataError` only for unusable files."""
    header, rows, extras = read_tsv(path)
    symbols: List[Symbol] = []
    for index, row in enumerate(rows):
        addr = parse_int(pick(row, "addr", "address", "start", "start_addr"))
        if addr is None:
            continue
        size = parse_int(pick(row, "size", "size_bytes", "len", "length"))
        end_addr = parse_int(pick(row, "end_addr", "end", "end_address"))
        if end_addr is None:
            end_addr = addr + (size or 0)
        name = clean_ascii(pick(row, "name", "symbol", "label", default="")) or "sub_%08X" % addr
        extra = {key: value for key, value in row.items()
                 if key not in _KNOWN_COLUMNS and value}
        if str(index) in extras:
            extra["__extra__"] = " ".join(extras[str(index)])
        symbols.append(Symbol(
            addr=addr,
            end_addr=end_addr,
            name=name,
            layer=clean_ascii(pick(row, "layer", default="")),
            subsystem=clean_ascii(pick(row, "subsystem", default="")),
            source_tu=clean_ascii(pick(row, "source_tu", "tu", default="")),
            callers=parse_int(pick(row, "callers_count", "callers")) or 0,
            callees=parse_int(pick(row, "callees_count", "callees")) or 0,
            confidence=clean_ascii(pick(row, "confidence", default="")),
            notes=clean_ascii(pick(row, "notes", "comment", default="")),
            kind=_symbol_kind(row, kind_hint, end_addr, addr),
            extra=extra,
        ))
    if not symbols:
        raise DataError("%s: no usable symbol rows" % path)
    symbols.sort(key=lambda sym: sym.addr)
    return symbols


def load_symbols_from_text(text: str, kind_hint: str) -> List[Symbol]:
    """Parse a symbol TSV from a string (used by ``--self-test``)."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "symbols.tsv"
        path.write_text(text, encoding="utf-8", newline="\n")
        return load_symbols(path, kind_hint)


class SymbolIndex:
    """Address -> symbol lookup with exact and containing queries."""

    def __init__(self, symbols: Sequence[Symbol]):
        self.symbols = sorted(symbols, key=lambda sym: sym.addr)
        self._addrs = [sym.addr for sym in self.symbols]
        self._by_addr = {sym.addr: sym for sym in self.symbols}

    def __len__(self) -> int:
        return len(self.symbols)

    def exact(self, addr: int) -> Optional[Symbol]:
        return self._by_addr.get(addr)

    def containing(self, addr: int) -> Optional[Symbol]:
        pos = bisect_right(self._addrs, addr) - 1
        if pos < 0:
            return None
        sym = self.symbols[pos]
        return sym if sym.addr <= addr < sym.end_addr else None

    def label(self, addr: int) -> str:
        sym = self.exact(addr)
        if sym is not None:
            return sym.name
        sym = self.containing(addr)
        if sym is not None:
            return "%s+0x%X" % (sym.name, addr - sym.addr)
        return fmt_addr(addr)


# --------------------------------------------------------------------------- #
# Calibration schema model + parsing
# --------------------------------------------------------------------------- #

_ASAP2_TYPES: Dict[str, Tuple[str, str, int]] = {
    # alias: (ASAP2 datatype, FORMAT string, size in bytes)
    "u8": ("UBYTE", "%5.0", 1), "uint8": ("UBYTE", "%5.0", 1),
    "ubyte": ("UBYTE", "%5.0", 1), "byte": ("UBYTE", "%5.0", 1),
    "bool": ("UBYTE", "%5.0", 1),
    "s8": ("SBYTE", "%5.0", 1), "int8": ("SBYTE", "%5.0", 1),
    "sbyte": ("SBYTE", "%5.0", 1),
    "u16": ("UWORD", "%6.0", 2), "uint16": ("UWORD", "%6.0", 2),
    "uword": ("UWORD", "%6.0", 2), "word": ("UWORD", "%6.0", 2),
    "s16": ("SWORD", "%6.0", 2), "int16": ("SWORD", "%6.0", 2),
    "sword": ("SWORD", "%6.0", 2),
    "u32": ("ULONG", "%8.0", 4), "uint32": ("ULONG", "%8.0", 4),
    "ulong": ("ULONG", "%8.0", 4),
    "s32": ("SLONG", "%8.0", 4), "int32": ("SLONG", "%8.0", 4),
    "slong": ("SLONG", "%8.0", 4),
    "u64": ("A_UINT64", "%10.0", 8), "uint64": ("A_UINT64", "%10.0", 8),
    "s64": ("A_INT64", "%10.0", 8), "int64": ("A_INT64", "%10.0", 8),
    "f32": ("FLOAT32_IEEE", "%8.4", 4), "float": ("FLOAT32_IEEE", "%8.4", 4),
    "float32": ("FLOAT32_IEEE", "%8.4", 4), "single": ("FLOAT32_IEEE", "%8.4", 4),
    "f64": ("FLOAT64_IEEE", "%12.6", 8), "double": ("FLOAT64_IEEE", "%12.6", 8),
    "float64": ("FLOAT64_IEEE", "%12.6", 8),
}

_RAW_ASAP2_TYPES = {
    "UBYTE": ("%5.0", 1), "SBYTE": ("%5.0", 1),
    "UWORD": ("%6.0", 2), "SWORD": ("%6.0", 2),
    "ULONG": ("%8.0", 4), "SLONG": ("%8.0", 4),
    "A_UINT64": ("%10.0", 8), "A_INT64": ("%10.0", 8),
    "FLOAT32_IEEE": ("%8.4", 4), "FLOAT64_IEEE": ("%12.6", 8),
}

# Physical unit -> (conversion type, display unit, COEFFS or None)
_UNIT_CONVERSIONS: Dict[str, Tuple[str, str, Optional[str]]] = {
    "m/s": ("RAT_FUNC", "km/h", "COEFFS 0 3.6 0 0 0 1"),
    "km/h": ("IDENTICAL", "km/h", None),
    "m": ("IDENTICAL", "m", None),
    "s": ("IDENTICAL", "s", None),
    "ms": ("IDENTICAL", "ms", None),
    "": ("IDENTICAL", "", None),
}


@dataclass
class CalField:
    name: str
    field_offset: int
    type_text: str
    datatype: str = "FLOAT32_IEEE"
    format_text: str = "%8.4"
    size: int = 4
    elem_size: int = 4
    count: int = 1
    unit: str = ""
    lower: float = 0.0
    upper: float = 0.0
    factor: Optional[float] = None
    description: str = ""
    absolute_address: Optional[int] = None
    stock_map: Dict[str, Any] = dc_field(default_factory=dict)
    extra: Dict[str, Any] = dc_field(default_factory=dict)


@dataclass
class CalRecord:
    index: int
    offset: int
    size: int
    name: str = ""
    flash_addr: Optional[int] = None
    fields: List[CalField] = dc_field(default_factory=list)
    extra: Dict[str, Any] = dc_field(default_factory=dict)


@dataclass
class CalSchema:
    records: List[CalRecord] = dc_field(default_factory=list)
    metadata: Dict[str, Any] = dc_field(default_factory=dict)
    source: str = ""
    extra: Dict[str, Any] = dc_field(default_factory=dict)


_CAL_FIELD_KEYS = frozenset(
    """name field symbol label offset field_offset rel_offset rec_offset byte_offset pos
    address ecu_address abs_address flash_address type data_type datatype ctype elem_type
    size size_bytes width byte_size count array_size elements number len min minimum
    raw_min lower max maximum raw_max upper unit units phys_unit factor scale description
    notes comment meaning ram_addr stock_rec_values varies_across_records consumers
    status endian offset_hex""".split()
)

_CAL_RECORD_KEYS = frozenset(
    """index rec record number id offset rec_offset record_offset byte_offset
    relative_offset address ecu_address abs_address flash_address flash_addr size
    size_bytes length len name record_name label title fields entries params parameters
    items family record_family desc_offset desc_offset_hex end_offset end_offset_hex
    size_hex flags jamcrc32 selector_field selector_index ram_dest variant_rows""".split()
)

# Field types that carry no calibration meaning and get no CHARACTERISTIC.
_SKIP_FIELD_TYPES = frozenset(("pad", "padding", "reserved", "align", "undefined"))

# Uninterpreted byte blobs: exported as UBYTE arrays so the span stays exact.
_BLOB_TYPES = frozenset(("bytes", "byte_array", "bytearray", "raw", "blob", "opaque"))

# Units that are not physical units and must not become PHYS_UNIT strings.
_NON_PHYSICAL_UNITS = frozenset(("", "-", "--", "n/a", "na", "none", "bool", "enum",
                                 "binary", "flag", "flags"))

_TYPE_WITH_COUNT = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s*(?:\[\s*(\d+)\s*\])?$")


def _split_type(type_text: str) -> Tuple[str, int]:
    """Split ``f32[5]`` into ``("f32", 5)``; unknown shapes fall back to f32/1."""
    match = _TYPE_WITH_COUNT.match((type_text or "").strip())
    if not match:
        return ("f32", 1)
    base = match.group(1)
    return (base, int(match.group(2)) if match.group(2) else 0)


def _normalize_unit(unit: str) -> str:
    text = clean_ascii(unit)
    return "" if text.lower() in _NON_PHYSICAL_UNITS else text


def _cal_field_from_dict(raw: Dict[str, Any], rec: CalRecord) -> Optional[CalField]:
    if not isinstance(raw, dict):
        return None
    offset = parse_int(pick(raw, "offset", "field_offset", "rel_offset", "rec_offset",
                            "byte_offset", "pos"))
    name = clean_ascii(pick(raw, "name", "field", "symbol", "label", default=""))
    abs_addr = parse_int(pick(raw, "address", "ecu_address", "abs_address", "flash_address"))
    if offset is None and abs_addr is not None:
        offset = abs_addr - (CAL_BASE + rec.offset)
    if offset is None:
        return None
    if not name:
        name = "field_%02X" % offset
    type_text = clean_ascii(pick(raw, "type", "data_type", "datatype", "ctype",
                                 "elem_type", default="f32"))
    base_type, bracket_count = _split_type(type_text)
    if base_type.strip().lower() in _SKIP_FIELD_TYPES:
        return None
    alias = base_type.strip().lower()
    raw_blob = alias in _BLOB_TYPES
    if raw_blob:
        datatype, form, elem_size = ("UBYTE", "%5.0", 1)
    elif alias in _ASAP2_TYPES:
        datatype, form, elem_size = _ASAP2_TYPES[alias]
    elif base_type.strip().upper() in _RAW_ASAP2_TYPES:
        datatype = base_type.strip().upper()
        form, elem_size = _RAW_ASAP2_TYPES[datatype]
    else:
        datatype, form, elem_size = ("FLOAT32_IEEE", "%8.4", 4)
    count = bracket_count or parse_int(pick(raw, "count", "array_size", "elements",
                                            "number", "len")) or 1
    count = max(1, count)
    declared_size = parse_int(pick(raw, "size", "size_bytes", "width", "byte_size"))
    if raw_blob and declared_size:
        count = max(1, declared_size)
    span = declared_size if declared_size else elem_size * count
    raw_min = pick(raw, "min", "minimum", "raw_min", "lower")
    raw_max = pick(raw, "max", "maximum", "raw_max", "upper")
    lower = float(raw_min) if isinstance(raw_min, (int, float)) else 0.0
    upper = float(raw_max) if isinstance(raw_max, (int, float)) else 0.0
    if upper == 0.0:
        if datatype.startswith("FLOAT"):
            upper = 1.0e6
        elif datatype == "UBYTE":
            upper = 255.0
        elif datatype == "UWORD":
            upper = 65535.0
        else:
            upper = 1.0e9
    description = clean_ascii(pick(raw, "description", "notes", "comment", "meaning",
                                  default=""))
    stock = pick(raw, "stock_rec_values", "stock_value")
    stock_map: Dict[str, Any] = {}
    if isinstance(stock, dict):
        stock_map = {str(key): value for key, value in stock.items()}
    elif isinstance(stock, (int, float)):
        stock_map = {"all": stock}
    if "all" in stock_map:
        description = clean_ascii("%s stock=%s" % (description, stock_map["all"]))
    factor = pick(raw, "factor", "scale")
    return CalField(
        name=name,
        field_offset=offset,
        type_text=type_text,
        datatype=datatype,
        format_text=form,
        size=span,
        elem_size=elem_size,
        count=count,
        unit=_normalize_unit(pick(raw, "unit", "units", "phys_unit", default="")),
        lower=lower,
        upper=upper,
        factor=float(factor) if isinstance(factor, (int, float)) else None,
        description=description,
        absolute_address=abs_addr,
        stock_map=stock_map,
        extra={key: value for key, value in raw.items()
               if str(key).strip().lower() not in _CAL_FIELD_KEYS},
    )


def load_cal_schema(path: Path) -> Optional[CalSchema]:
    """Load ``cal_schema.json``; return ``None`` when the file does not exist."""
    path = Path(path)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig", errors="replace"))
    except (OSError, ValueError) as exc:
        raise DataError("cannot parse %s: %s" % (path, exc))
    metadata: Dict[str, Any] = {}
    records_raw: Optional[Sequence[Any]] = None
    if isinstance(data, dict):
        metadata = data.get("metadata") or {}
        records_raw = pick(data, "records", "cal_records", "record_list")
        if records_raw is None and isinstance(data.get("calibration"), dict):
            calibration = data["calibration"]
            metadata = metadata or (calibration.get("metadata") or {})
            records_raw = pick(calibration, "records", "cal_records")
    elif isinstance(data, list):
        records_raw = data
    if not records_raw or not isinstance(records_raw, (list, tuple)):
        return None
    if isinstance(data, dict) and not metadata:
        metadata = data.get("target") or {}
    family_fields: Dict[str, List[Dict[str, Any]]] = {}
    if isinstance(data, dict) and isinstance(data.get("families"), dict):
        for family_name, family in data["families"].items():
            if not isinstance(family, dict):
                continue
            raw_family_fields = family.get("fields")
            if isinstance(raw_family_fields, list):
                family_fields[str(family_name)] = raw_family_fields
    schema = CalSchema(
        metadata=metadata if isinstance(metadata, dict) else {},
        source=str(path),
        extra={key: value for key, value in data.items()
               if key not in ("metadata", "records", "target", "families")}
        if isinstance(data, dict) else {},
    )
    schema.extra["_families"] = len(family_fields)
    ordinal = 0
    for raw in records_raw:
        if not isinstance(raw, dict):
            continue
        rec_offset = parse_int(pick(raw, "offset", "rec_offset", "record_offset",
                                    "byte_offset", "relative_offset"))
        rec_abs = parse_int(pick(raw, "flash_addr", "address", "ecu_address", "abs_address",
                                 "flash_address"))
        if rec_offset is None and rec_abs is not None:
            rec_offset = rec_abs - CAL_BASE
        if rec_offset is None:
            continue
        rec_index = parse_int(pick(raw, "index", "rec", "record", "number", "id"))
        if rec_index is None:
            rec_index = ordinal
        ordinal += 1
        rec = CalRecord(
            index=rec_index,
            offset=rec_offset,
            size=parse_int(pick(raw, "size", "size_bytes", "length", "len")) or 0,
            name=clean_ascii(pick(raw, "name", "record_name", "label", "title", default="")),
            flash_addr=rec_abs,
            extra={key: value for key, value in raw.items()
                   if str(key).strip().lower() not in _CAL_RECORD_KEYS},
        )
        fields_raw = pick(raw, "fields", "entries", "params", "parameters", "items") or []
        if isinstance(fields_raw, dict):
            fields_iter: Iterable[Any] = [
                dict(value, name=key) if isinstance(value, dict) else {"name": key, "offset": value}
                for key, value in fields_raw.items()
            ]
        else:
            fields_iter = fields_raw if isinstance(fields_raw, list) else []
        if not fields_iter:
            family_name = clean_ascii(pick(raw, "family", "record_family", default=""))
            fields_iter = family_fields.get(family_name, [])
            if family_name:
                rec.extra["family"] = family_name
        for field_raw in fields_iter:
            field = _cal_field_from_dict(field_raw, rec)
            if field is not None:
                rec.fields.append(field)
        schema.records.append(rec)
    if not schema.records:
        return None
    schema.records.sort(key=lambda rec: rec.offset)
    return schema


# --------------------------------------------------------------------------- #
# UDS table parsing
# --------------------------------------------------------------------------- #

def load_uds_json(path: Path) -> Optional[Dict[str, Any]]:
    path = Path(path)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig", errors="replace"))
    except (OSError, ValueError) as exc:
        raise DataError("cannot parse %s: %s" % (path, exc))
    return data if isinstance(data, dict) else None


def iter_uds_symbol_anchors(uds: Dict[str, Any]) -> Iterable[Tuple[str, int]]:
    """Yield ``(label, address)`` pairs for named ROM tables in the UDS JSON."""
    metadata = uds.get("metadata") if isinstance(uds.get("metadata"), dict) else {}
    shared = metadata.get("candesc_shared_buffer")
    if isinstance(shared, dict):
        addr = parse_int(pick(shared, "address", "addr"))
        if addr is not None:
            yield ("UDS_CANDESC_SHARED_BUFFER", addr)
    dispatch = uds.get("uds_dispatch")
    if isinstance(dispatch, dict):
        for key, value in dispatch.items():
            if key.endswith("_table") or key in ("state_ram_byte", "nrc_ram_byte"):
                addr = parse_int(value)
                if addr is not None:
                    yield ("UDS_%s" % key.upper(), addr)
    dids = uds.get("dids")
    if isinstance(dids, dict):
        for key in ("read_table_addr", "write_table_addr"):
            addr = parse_int(pick(dids, key))
            if addr is not None:
                yield ("UDS_DID_%s" % key.upper(), addr)
    routines = uds.get("routines")
    if isinstance(routines, dict):
        for key in ("rid_list_addr", "rid_state_table_addr", "subfunc_matrix_addr",
                    "operation_table_addr"):
            addr = parse_int(pick(routines, key))
            if addr is not None:
                yield ("UDS_RID_%s" % key.upper(), addr)
    dem = uds.get("dtc_dem")
    if isinstance(dem, dict):
        for key in ("event_group_ptr_table", "dtc_table_addr", "dtc_property_table_addr",
                    "event_setter_func"):
            addr = parse_int(pick(dem, key))
            if addr is not None:
                yield ("DEM_%s" % key.upper(), addr)
        for key in ("can_rx_timeout_event_table", "can_rx_invalid_event_table"):
            block = dem.get(key)
            if isinstance(block, dict):
                addr = parse_int(pick(block, "rom_addr", "address"))
                if addr is not None:
                    yield ("DEM_%s" % key.upper(), addr)


def iter_cal_anchors(schema: Optional[CalSchema]) -> Iterable[Tuple[str, int]]:
    """Yield ``(label, address)`` for every calibration record base address.

    These land in the ``0x00902000`` calibration block (``F1FT-14F398-AG``), so the
    M32R Ghidra program carries both the EXE symbols and the CAL record labels.
    """
    if schema is None:
        return
    for rec in schema.records:
        family = a2l_ident(str(rec.extra.get("family", "") or rec.name or "REC"), "REC").upper()
        yield ("CAL_REC%02d_%s" % (rec.index, family), CAL_BASE + rec.offset)


def iter_uds_handlers(uds: Dict[str, Any]) -> Iterable[Tuple[str, int]]:
    """Yield ``(context, handler_address)`` for every UDS handler referenced."""
    dispatch = uds.get("uds_dispatch")
    if isinstance(dispatch, dict):
        for service in dispatch.get("services") or []:
            if not isinstance(service, dict):
                continue
            sid = clean_ascii(pick(service, "sid", default="??"))
            name = clean_ascii(pick(service, "name", default=""))
            for instance in service.get("instances") or []:
                if not isinstance(instance, dict):
                    continue
                handler = parse_int(pick(instance, "handler", "handler_addr"))
                if handler is not None:
                    yield ("SID %s %s instance %s" % (
                        sid, name,
                        clean_ascii(pick(instance, "subfunction_or_id_hex", default="?"))), handler)
    dids = uds.get("dids")
    if isinstance(dids, dict):
        for entry in dids.get("entries") or []:
            if not isinstance(entry, dict):
                continue
            did = clean_ascii(pick(entry, "did", default="??"))
            for key in ("read_handler", "write_handler"):
                handler = parse_int(pick(entry, key))
                if handler is not None:
                    yield ("DID %s %s" % (did, key), handler)
    routines = uds.get("routines")
    if isinstance(routines, dict):
        for entry in routines.get("entries") or []:
            if not isinstance(entry, dict):
                continue
            rid = clean_ascii(pick(entry, "rid", default="??"))
            subfunctions = entry.get("subfunctions")
            if isinstance(subfunctions, dict):
                for sub_name, sub in subfunctions.items():
                    if isinstance(sub, dict):
                        handler = parse_int(pick(sub, "handler", "handler_addr"))
                        if handler is not None:
                            yield ("RID %s %s" % (rid, sub_name), handler)


# --------------------------------------------------------------------------- #
# Validation report
# --------------------------------------------------------------------------- #

@dataclass
class Issue:
    severity: str          # "error" | "warning" | "info"
    code: str
    message: str


class Report:
    def __init__(self) -> None:
        self.issues: List[Issue] = []
        self.counters: Dict[str, Any] = {}

    def error(self, code: str, message: str) -> None:
        self.issues.append(Issue("error", code, message))

    def warning(self, code: str, message: str) -> None:
        self.issues.append(Issue("warning", code, message))

    def info(self, code: str, message: str) -> None:
        self.issues.append(Issue("info", code, message))

    def count(self, key: str, value: Any = 1) -> None:
        self.counters[key] = self.counters.get(key, 0) + value

    @property
    def errors(self) -> List[Issue]:
        return [issue for issue in self.issues if issue.severity == "error"]

    @property
    def warnings(self) -> List[Issue]:
        return [issue for issue in self.issues if issue.severity == "warning"]

    def merge(self, other: "Report") -> None:
        self.issues.extend(other.issues)
        for key, value in other.counters.items():
            self.counters[key] = self.counters.get(key, 0) + value

    def lines(self, limit: int = 400) -> List[str]:
        out = ["[%s] %-24s %s" % (issue.severity.upper(), issue.code, issue.message)
               for issue in self.issues[:limit]]
        if len(self.issues) > limit:
            out.append("... %d more issues" % (len(self.issues) - limit))
        return out


def validate_symbols(symbols: Sequence[Symbol], kind: str, report: Report) -> None:
    """Check ranges, duplicates and overlaps of a symbol table."""
    label = "M32R" if kind == "m32r" else "DSP"
    ranges = M32R_RANGES if kind == "m32r" else DSP_RANGES
    report.count("%s_symbols" % kind, len(symbols))
    seen_addr: Dict[int, str] = {}
    outside = 0
    for sym in symbols:
        if sym.end_addr < sym.addr:
            report.error("%s_RANGE" % kind, "%s: end 0x%X < start 0x%X"
                         % (sym.name, sym.end_addr, sym.addr))
        if sym.end_addr == sym.addr:
            report.warning("%s_ZERO" % kind, "%s at %s has zero size"
                           % (sym.name, fmt_addr(sym.addr)))
        if sym.addr in seen_addr:
            report.error("%s_DUP_ADDR" % kind, "duplicate address %s: %r vs %r"
                         % (fmt_addr(sym.addr), seen_addr[sym.addr], sym.name))
        else:
            seen_addr[sym.addr] = sym.name
        if not any(low <= sym.addr < high for _, low, high in ranges):
            outside += 1
            report.error("%s_OUTSIDE" % kind, "%s at %s is outside every %s memory range"
                         % (sym.name, fmt_addr(sym.addr), label))
        if sym.kind == "fn" and sym.size > 0x40000:
            report.warning("%s_HUGE" % kind, "%s spans %s bytes (suspicious for a function)"
                           % (sym.name, fmt_size(sym.size)))
    if outside == 0:
        report.info("%s_OUTSIDE" % kind, "all %s symbols fall inside known memory ranges" % label)
    overlaps = 0
    previous: Optional[Symbol] = None
    for sym in sorted(symbols, key=lambda item: item.addr):
        if previous is not None and sym.addr < previous.end_addr:
            overlaps += 1
            if overlaps <= 10:
                report.warning("%s_OVERLAP" % kind, "%s overlaps %s (%s < %s)"
                               % (sym.name, previous.name, fmt_addr(sym.addr),
                                  fmt_addr(previous.end_addr)))
        if previous is None or sym.end_addr > previous.end_addr:
            previous = sym
    report.count("%s_overlaps" % kind, overlaps)
    report.count("%s_coverage_bytes" % kind, sum(sym.size for sym in symbols))


def validate_cal_schema(schema: CalSchema, report: Report) -> None:
    """Check every record/field against the calibration flash block geometry."""
    metadata = schema.metadata if isinstance(schema.metadata, dict) else {}
    declared_load = parse_int(pick(metadata, "load_address", "base_address", "cal_base"))
    if declared_load is not None and declared_load != CAL_BASE:
        report.error("CAL_BASE_MISMATCH", "schema load_address %s != 0x%X"
                     % (fmt_addr(declared_load), CAL_BASE))
    declared_size = parse_int(pick(metadata, "total_size_bytes", "size_bytes", "size"))
    if declared_size is not None and declared_size != CAL_SIZE:
        report.error("CAL_SIZE_MISMATCH", "schema total_size_bytes %d != %d"
                     % (declared_size, CAL_SIZE))
    for rec in schema.records:
        report.count("cal_records")
        rec_addr = CAL_BASE + rec.offset
        if rec.offset < 0:
            report.error("CAL_REC_OFFSET", "record %d has negative offset %d"
                         % (rec.index, rec.offset))
            continue
        if rec.size and rec.offset + rec.size > CAL_SIZE:
            report.error("CAL_REC_RANGE", "record %d (0x%X + 0x%X) exceeds calibration "
                         "block (0x%X)" % (rec.index, rec.offset, rec.size, CAL_SIZE))
        if rec.size == 0:
            report.warning("CAL_REC_SIZE", "record %d at %s has unknown size"
                           % (rec.index, fmt_addr(rec_addr)))
        if not rec.fields:
            report.warning("CAL_REC_EMPTY", "record %d at %s has no fields"
                           % (rec.index, fmt_addr(rec_addr)))
        if rec.index not in KNOWN_RECORDS and rec.index >= 30:
            report.warning("CAL_REC_INDEX", "record index %d outside the documented 0..29 range"
                           % rec.index)
        if rec.flash_addr is not None and rec.flash_addr != rec_addr:
            report.error("CAL_REC_ADDR_MISMATCH",
                         "record %d: schema flash_addr %s, formula 0x902000+0x%X gives %s"
                         % (rec.index, fmt_addr(rec.flash_addr), rec.offset, fmt_addr(rec_addr)))
        if rec.extra.get("family"):
            report.count("cal_families_used")
        seen_names: Dict[str, str] = {}
        occupied: List[Tuple[int, int, str]] = []
        for field in rec.fields:
            report.count("cal_fields")
            addr = CAL_BASE + rec.offset + field.field_offset
            # field.size is the declared total span; never multiply it by count again.
            span = field.size or max(field.elem_size, 1) * max(field.count, 1)
            if field.field_offset < 0:
                report.error("CAL_FIELD_OFFSET", "record %d field %s has negative offset %d"
                             % (rec.index, field.name, field.field_offset))
                continue
            if rec.size and field.field_offset + span > rec.size:
                report.error("CAL_FIELD_RANGE", "record %d field %s (0x%X + 0x%X) exceeds "
                             "record size 0x%X" % (rec.index, field.name, field.field_offset,
                                                   span, rec.size))
            if not (CAL_BASE <= addr and addr + span <= CAL_END):
                report.error("CAL_FIELD_FLASH", "record %d field %s lands at %s outside the "
                             "calibration block %s..%s"
                             % (rec.index, field.name, fmt_addr(addr), fmt_addr(CAL_BASE),
                                fmt_addr(CAL_END)))
            if field.absolute_address is not None and field.absolute_address != addr:
                report.error("CAL_FIELD_ADDR_MISMATCH",
                             "record %d field %s: schema says %s, formula 0x902000+0x%X+0x%X "
                             "gives %s" % (rec.index, field.name,
                                           fmt_addr(field.absolute_address), rec.offset,
                                           field.field_offset, fmt_addr(addr)))
            if field.elem_size and field.size != field.elem_size * field.count:
                report.warning("CAL_FIELD_SIZE",
                               "record %d field %s declares %d bytes but %s x %d = %d"
                               % (rec.index, field.name, field.size, field.datatype,
                                  field.count, field.elem_size * field.count))
            if field.count > 1 and field.field_offset % max(1, field.elem_size) != 0:
                report.warning("CAL_FIELD_ALIGN", "record %d field %s array start +0x%X is not "
                               "%d-byte aligned" % (rec.index, field.name,
                                                    field.field_offset, field.elem_size))
            key = field.name.upper()
            if key in seen_names:
                report.error("CAL_FIELD_DUP", "duplicate field name %r within record %d"
                             % (field.name, rec.index))
            else:
                seen_names[key] = "record %d" % rec.index
            for start, end, other in occupied:
                if field.field_offset < end and start < field.field_offset + span:
                    report.warning("CAL_FIELD_OVERLAP", "record %d: %s (+0x%X) overlaps %s (+0x%X)"
                                   % (rec.index, field.name, field.field_offset, other, start))
            occupied.append((field.field_offset, field.field_offset + span, field.name))
        if rec.index in KNOWN_RECORDS:
            report.info("CAL_REC_KNOWN", "record %d: %s" % (rec.index, KNOWN_RECORDS[rec.index]))
    report.count("cal_known_records", sum(1 for rec in schema.records if rec.index in KNOWN_RECORDS))


_BIN_FORMATS: Dict[str, Tuple[str, int]] = {
    "UBYTE": (">B", 1), "SBYTE": (">b", 1),
    "UWORD": (">H", 2), "SWORD": (">h", 2),
    "ULONG": (">I", 4), "SLONG": (">i", 4),
    "A_UINT64": (">Q", 8), "A_INT64": (">q", 8),
    "FLOAT32_IEEE": (">f", 4), "FLOAT64_IEEE": (">d", 8),
}


def cross_check_cal_bin(schema: CalSchema, image: bytes, report: Report) -> None:
    """Verify ``stock_rec_values`` against the raw calibration image.

    ``image`` must be the ``0x00902000`` block, so a field at
    ``record.offset + field.offset`` is read directly. Big-endian, like the M32R.
    """
    if len(image) < CAL_SIZE:
        report.error("CAL_BIN_SIZE", "calibration image is %d bytes, expected %d"
                     % (len(image), CAL_SIZE))
        return
    checked = 0
    mismatches = 0
    for rec in schema.records:
        for field in rec.fields:
            expected = field.stock_map.get("all", field.stock_map.get(str(rec.index)))
            if not isinstance(expected, (int, float)):
                continue
            fmt_size = _BIN_FORMATS.get(field.datatype)
            if fmt_size is None:
                continue
            fmt, width = fmt_size
            offset = rec.offset + field.field_offset
            if offset < 0 or offset + width > len(image):
                report.error("CAL_BIN_RANGE", "record %d field %s reads past the image"
                             % (rec.index, field.name))
                continue
            actual = struct.unpack_from(fmt, image, offset)[0]
            checked += 1
            tolerance = max(1e-3, abs(float(expected)) * 1e-4)
            if abs(float(actual) - float(expected)) > tolerance:
                mismatches += 1
                if mismatches <= 20:
                    report.warning("CAL_STOCK_MISMATCH",
                                   "record %d field %s at %s: schema %s, flash %s"
                                   % (rec.index, field.name,
                                      fmt_addr(CAL_BASE + offset), expected, actual))
    report.count("cal_stock_checked", checked)
    report.count("cal_stock_mismatches", mismatches)
    if checked and not mismatches:
        report.info("CAL_STOCK_OK", "%d stock value(s) match the calibration image" % checked)


def cross_check_uds(uds: Dict[str, Any], index: Optional[SymbolIndex], report: Report) -> None:
    """Verify every UDS/DEM ROM table and handler address against the M32R symbols."""
    anchors = list(iter_uds_symbol_anchors(uds))
    handlers = list(iter_uds_handlers(uds))
    report.count("uds_anchors", len(anchors))
    report.count("uds_handlers", len(handlers))
    if index is None:
        report.warning("UDS_NO_SYMBOLS", "no M32R symbol table; UDS handlers cannot be cross-checked")
        return
    unresolved = 0
    for label, addr in anchors:
        if index.exact(addr) is None and index.containing(addr) is None:
            unresolved += 1
            report.warning("UDS_ANCHOR_ORPHAN", "%s at %s is not covered by any symbol"
                           % (label, fmt_addr(addr)))
    orphan_handlers = 0
    for label, addr in handlers:
        if index.exact(addr) is not None:
            report.count("uds_handler_exact")
            continue
        containing = index.containing(addr)
        if containing is not None:
            report.count("uds_handler_in_func")
            if addr != containing.addr:
                report.warning("UDS_HANDLER_UNALIGNED", "%s -> %s lands inside %s (%s)"
                               % (label, fmt_addr(addr), containing.name,
                                  fmt_addr(containing.addr)))
            continue
        unresolved += 1
        orphan_handlers += 1
        if orphan_handlers <= 25:
            report.warning("UDS_HANDLER_ORPHAN", "%s -> %s is not inside any known M32R function"
                           % (label, fmt_addr(addr)))
    report.count("uds_unresolved", unresolved)
    report.count("uds_handler_orphans", orphan_handlers)
    if not unresolved:
        report.info("UDS_RESOLVED", "every UDS anchor/handler resolves to an M32R symbol")


# --------------------------------------------------------------------------- #
# Ghidra script emitter (valid Python 2.7 + 3.x)
# --------------------------------------------------------------------------- #

_GHIDRA_PRELUDE = '''\
# -*- coding: utf-8 -*-
#@category IPMA.RE
#
# Auto-generated by tools/re/export_ghidra_a2l.py -- DO NOT HAND-EDIT.
#
#   target      : {target}
#   source      : {source}
#   symbols     : {count} ({fn_count} functions, {data_count} labels)
#
# How to run
#   1. Import the raw block as a raw binary ({endian}) at base {base}
#      Ghidra: File > Import File... > Format: Raw Binary
#              Language: {language}
#   2. Run this script from the Script Manager, or headless:
#        analyzeHeadless <proj> <name> -import <blob> -processor {processor}
#            -loader BinaryLoader -loader-baseAddr {base}
#            -postScript {script_name}
#
# The script only adds functions, names and comments; it never patches bytes.

from __future__ import print_function

import re

TARGET = '{target}'
BASE_ADDRESS = {base}
MAKE_FUNCTIONS = {make_functions}

# (address, ghidra_name, comment, kind)
SYMBOLS = (
{table}
)

_STALE = re.compile(r'[^A-Za-z0-9_.$]')


def _clean(name, addr):
    text = _STALE.sub('_', name or '').strip('_')
    if not text:
        text = 'sym_%08X' % addr
    if text[0].isdigit():
        text = '_' + text
    return text[:180]


def _comment(addr, comment):
    if not comment:
        return
    try:
        setPlateComment(addr, comment)
    except Exception:
        pass
    try:
        setEOLComment(addr, comment[:200])
    except Exception:
        pass


def _apply(addr_value, raw_name, comment, make_function, used, stats):
    addr = toAddr(addr_value)
    name = _clean(raw_name, addr_value)
    if name in used:
        name = '%s_%08X' % (name, addr_value)
    used.add(name)
    if make_function:
        try:
            createFunction(addr, name)
            stats['functions'] = stats['functions'] + 1
            _comment(addr, comment)
            return
        except Exception:
            pass
    try:
        createLabel(addr, name, True)
        stats['labels'] = stats['labels'] + 1
    except Exception:
        stats['failures'] = stats['failures'] + 1
        return
    _comment(addr, comment)


def main():
    stats = {{'functions': 0, 'labels': 0, 'failures': 0}}
    used = set()
    for entry in SYMBOLS:
        _apply(entry[0], entry[1], entry[2], MAKE_FUNCTIONS and entry[3] == 'fn', used, stats)
    print('[ipma-re] %s: base=%s functions=%d labels=%d failures=%d' % (
        TARGET, hex(BASE_ADDRESS), stats['functions'], stats['labels'], stats['failures']))
    return stats['failures']


main()
'''

_GHIDRA_TARGETS = {
    "m32r": {
        "target": "Renesas M32192 (M32R) host MCU -- " + EXE_FIRMWARE,
        "endian": "big-endian / M32R BE",
        "base": "0x00010000",
        "language": "M32R:BE:32:default (M32192; pick the FPU variant if offered)",
        "processor": "M32R:BE:32:default",
        "make_functions": "True",
    },
    "dsp": {
        "target": "TI TMS320DM6437Q C64x+ vision DSP -- " + DSP_FIRMWARE,
        "endian": "little-endian / C64x+ LE",
        "base": "0x80000000",
        "language": "TI_C64x+:LE:32:default (or the DM6437 variant)",
        "processor": "TI_C64x+:LE:32:default",
        "make_functions": "True",
    },
}


_ANCHOR_COMMENTS = {
    "CAL_REC": "F1FT-14F398-AG calibration record base (cal_schema.json)",
    "UDS_": "IPMA UDS/DEM ROM table (m32r_uds_tables.json)",
    "DEM_": "IPMA DEM event/DTC table (m32r_uds_tables.json)",
}


def _anchor_comment(label: str) -> str:
    for prefix, text in _ANCHOR_COMMENTS.items():
        if label.startswith(prefix):
            return text
    return "IPMA ROM table anchor"


def emit_ghidra_script(kind: str, symbols: Sequence[Symbol],
                       anchors: Sequence[Tuple[str, int]] = (),
                       source: str = "") -> str:
    """Render a Ghidra import script for ``kind`` ('m32r' or 'dsp')."""
    config = dict(_GHIDRA_TARGETS[kind])
    seen_names: set = set()
    entries: List[Tuple[int, str, str, str]] = []
    fn_count = 0
    data_count = 0
    for sym in sorted(symbols, key=lambda item: item.addr):
        name = ghidra_ident(sym.name, "sym_%08X" % sym.addr)
        if name in seen_names:
            name = "%s_%08X" % (name, sym.addr)
        seen_names.add(name)
        entries.append((sym.addr, name, sym.comment(), sym.kind))
        if sym.kind == "fn":
            fn_count += 1
        else:
            data_count += 1
    for label, addr in anchors:
        name = ghidra_ident(label, "tbl_%08X" % addr)
        if name in seen_names:
            name = "%s_%08X" % (name, addr)
        seen_names.add(name)
        entries.append((addr, name, _anchor_comment(label), "data"))
        data_count += 1
    entries.sort(key=lambda item: (item[0], item[1]))
    rows = []
    for addr, name, comment, entry_kind in entries:
        rows.append("    (%s, '%s', '%s', '%s')," % (
            fmt_addr(addr),
            name.replace("\\", "\\\\").replace("'", "\\'"),
            comment.replace("\\", "\\\\").replace("'", "\\'"),
            entry_kind,
        ))
    config.update({
        "source": source or "(unspecified)",
        "count": len(entries),
        "fn_count": fn_count,
        "data_count": data_count,
        "table": "\n".join(rows),
        "script_name": OUT_GHIDRA_M32R if kind == "m32r" else OUT_GHIDRA_DSP,
    })
    return _GHIDRA_PRELUDE.format(**config)


# --------------------------------------------------------------------------- #
# ASAP2 (.a2l) emitter
# --------------------------------------------------------------------------- #

@dataclass
class A2LEntry:
    name: str
    address: int
    rec_index: int
    rec_offset: int
    field_offset: int
    datatype: str
    format_text: str
    compu: str
    layout: str
    count: int
    unit: str
    lower: float
    upper: float
    maxdiff: float
    description: str


def _a2l_str(text: Any) -> str:
    return '"' + clean_ascii(text).replace('"', "'") + '"'


def _unit_slug(unit: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9]", "_", clean_ascii(unit)).strip("_").upper()
    return slug or "NONE"


def _num(value: float) -> str:
    if value == int(value) and abs(value) < 1e15:
        return "%d" % int(value)
    return "%.6g" % value


def emit_a2l(schema: CalSchema, source: str = "") -> Tuple[str, List[A2LEntry]]:
    """Render the ASAP2 skeleton for ``schema``; returns (text, address ledger)."""
    entries: List[A2LEntry] = []
    seen_names: set = set()
    compu_methods: Dict[str, Tuple[str, str, str, Optional[str]]] = {}
    layouts: Dict[str, str] = {}

    for rec in schema.records:
        for field in rec.fields:
            address = CAL_BASE + rec.offset + field.field_offset
            name = uniquify("REC%02d_%s" % (rec.index, a2l_ident(field.name,
                                                                "F%02X" % field.field_offset)),
                            seen_names)
            unit = clean_ascii(field.unit)
            conversion, display_unit, coeffs = _UNIT_CONVERSIONS.get(
                unit.lower(), ("IDENTICAL", unit, None))
            if field.factor is not None and conversion == "IDENTICAL":
                conversion = "RAT_FUNC"
                coeffs = "COEFFS 0 %s 0 0 0 1" % _num(float(field.factor))
            compu_name = "CM_%s_%s" % ("FLOAT" if field.datatype.startswith("FLOAT") else "INT",
                                       _unit_slug(unit))
            if field.factor is not None:
                compu_name += "_X" + _num(float(field.factor)).replace("-", "N").replace(".", "P")
            compu_methods.setdefault(compu_name, (conversion, field.format_text,
                                                  display_unit, coeffs))
            layout = "RL_%s" % field.datatype
            layouts[layout] = field.datatype
            entries.append(A2LEntry(
                name=name,
                address=address,
                rec_index=rec.index,
                rec_offset=rec.offset,
                field_offset=field.field_offset,
                datatype=field.datatype,
                format_text=field.format_text,
                compu=compu_name,
                layout=layout,
                count=max(1, field.count),
                unit=unit,
                lower=field.lower,
                upper=field.upper,
                maxdiff=0.0,
                description=field.description or "record %d field %s (+0x%X)" % (
                    rec.index, field.name, field.field_offset),
            ))
    entries.sort(key=lambda item: (item.address, item.name))

    out: List[str] = []
    out.append("/*")
    out.append(" * Ford Focus Mk3.5 IPMA (Continental CSF2F0) calibration description")
    out.append(" * Firmware: %s -- calibration block @ %s, %s bytes"
               % (CAL_FIRMWARE, fmt_addr(CAL_BASE), fmt_size(CAL_SIZE)))
    out.append(" * Host MCU: Renesas M32192 (M32R, big-endian) -- all values are MSB_FIRST")
    out.append(" *")
    out.append(" * GENERATED FILE -- produced by tools/re/export_ghidra_a2l.py")
    out.append(" *   source : %s" % clean_ascii(source or "(in-memory schema)"))
    out.append(" *   records: %d, calibration fields: %d" % (len(schema.records), len(entries)))
    out.append(" *")
    out.append(" * Every ECU address below equals 0x00902000 + record_offset + field_offset and")
    out.append(" * is verified against the calibration image geometry by the generator.")
    out.append(" */")
    out.append("")
    out.append("ASAP2_VERSION 1 61")
    out.append("")
    out.append("/begin PROJECT Focus_Mk35_IPMA_CSF2F0 %s" % _a2l_str(
        "Ford Focus Mk3.5 IPMA / CSF2F0: %s EXE + %s CAL" % (EXE_FIRMWARE, CAL_FIRMWARE)))
    out.append("  /begin HEADER %s" % _a2l_str("IPMA " + CAL_FIRMWARE + " calibration skeleton"))
    out.append('    VERSION "1.0"')
    out.append("    PROJECT_NO IPMA_A2L_0001")
    out.append("  /end HEADER")
    out.append("")
    out.append("  /begin MODULE IPMA_CSF2F0 %s" % _a2l_str(
        "IPMA ECU module: M32192 host + DM6437 vision DSP, calibration " + CAL_FIRMWARE))
    out.append("    /begin A2ML")
    out.append("      /* Minimal ASAP2 meta-language stub: no IF_DATA extensions are declared,")
    out.append("         so tool chains fall back to their built-in IF_DATA schemas. */")
    out.append("    /end A2ML")
    out.append("")
    out.append("    /begin MOD_COMMON %s" % _a2l_str("M32R big-endian host MCU"))
    out.append("      BYTE_ORDER MSB_FIRST")
    out.append("      ALIGNMENT_BYTE 1")
    out.append("      ALIGNMENT_WORD 2")
    out.append("      ALIGNMENT_LONG 4")
    out.append("      ALIGNMENT_FLOAT32_IEEE 4")
    out.append("      ALIGNMENT_FLOAT64_IEEE 8")
    out.append("    /end MOD_COMMON")
    out.append("")
    out.append("    /begin MOD_PAR %s" % _a2l_str("IPMA calibration parameters"))
    out.append('      ECU "Ford Focus Mk3.5 IPMA"')
    out.append('      CPU_TYPE "Renesas M32192 (M32R, big-endian)"')
    out.append('      CUSTOMER "Ford Motor Company"')
    out.append('      SUPPLIER "Continental Automotive (CSF2F0)"')
    for seg_name, seg_desc, seg_type, seg_mem, seg_addr, seg_size in (
        ("CAL_FLASH", "%s calibration block" % CAL_FIRMWARE, "CALIBRATION_VARIABLE",
         "FLASH", CAL_BASE, CAL_SIZE),
        ("M32R_FLASH", "M32R host application flash", "CODE", "FLASH",
         FLASH_BASE, FLASH_END - FLASH_BASE),
        ("M32R_RAM", "M32R host RAM", "DATA", "RAM", RAM_BASE, RAM_END - RAM_BASE),
    ):
        out.append("      /begin MEMORY_SEGMENT")
        out.append("        %s" % seg_name)
        out.append("        %s" % _a2l_str(seg_desc))
        out.append("        %s" % seg_type)
        out.append("        %s" % seg_mem)
        out.append("        INTERN")
        out.append("        DIRECT")
        out.append("        %s" % fmt_addr(seg_addr))
        out.append("        %s" % fmt_size(seg_size))
        out.append("        -1 -1 -1 -1 -1 -1")
        out.append("      /end MEMORY_SEGMENT")
    out.append("    /end MOD_PAR")
    out.append("")
    out.append("    /begin CALIBRATION_METHOD %s" % _a2l_str(
        "UDS 0x34/0x36/0x37 download with 4-layer JAMCRC reseal"))
    out.append("      CALIBRATION_HANDLE %s" % fmt_addr(0x000AD1B4))
    out.append("    /end CALIBRATION_METHOD")
    out.append("")
    for name, (conversion, form, unit, coeffs) in sorted(compu_methods.items()):
        out.append("    /begin COMPU_METHOD")
        out.append("      %s" % name)
        out.append("      %s" % _a2l_str("%s conversion%s" % (
            conversion, (" -> " + unit) if unit else "")))
        out.append("      %s" % conversion)
        out.append("      %s" % _a2l_str(form))
        out.append("      %s" % _a2l_str(unit))
        if coeffs:
            out.append("      %s" % coeffs)
        out.append("    /end COMPU_METHOD")
        out.append("")
    for name, datatype in sorted(layouts.items()):
        out.append("    /begin RECORD_LAYOUT")
        out.append("      %s" % name)
        out.append("      %s" % _a2l_str("single %s value, MSB_FIRST" % datatype.lower()))
        out.append("      FNC_VALUES 1 %s ROW_DIR DIRECT" % datatype)
        out.append("    /end RECORD_LAYOUT")
        out.append("")
    for entry in entries:
        out.append("    /begin CHARACTERISTIC")
        out.append("      %s" % entry.name)
        out.append("      %s" % _a2l_str("%s [rec %d +0x%X] %s" % (
            entry.name, entry.rec_index, entry.field_offset, entry.description)))
        out.append("      %s" % ("VALUE" if entry.count == 1 else "VAL_BLK"))
        out.append("      %s" % fmt_addr(entry.address))
        out.append("      %s" % entry.layout)
        out.append("      %s" % _num(entry.maxdiff))
        out.append("      %s" % entry.compu)
        out.append("      %s" % _num(entry.lower))
        out.append("      %s" % _num(entry.upper))
        out.append("      FORMAT %s" % _a2l_str(entry.format_text))
        out.append("      BYTE_ORDER MSB_FIRST")
        if entry.unit:
            out.append("      PHYS_UNIT %s" % _a2l_str(entry.unit))
        out.append("      NUMBER %d" % entry.count)
        out.append("      SYMBOL_LINK %s 0" % _a2l_str(entry.name))
        out.append("    /end CHARACTERISTIC")
        out.append("")
    out.append("  /end MODULE")
    out.append("/end PROJECT")
    out.append("")
    return "\n".join(out), entries


# --------------------------------------------------------------------------- #
# ASAP2 structural validator
# --------------------------------------------------------------------------- #

_A2L_TOKEN = re.compile(
    r'"(?:[^"\\]|\\.)*"'             # quoted string
    r"|/[A-Za-z_]+"                  # /begin, /end, /include
    r"|0[xX][0-9A-Fa-f]+"            # hex
    r"|-?\d+\.\d*(?:[eE][-+]?\d+)?"  # float
    r"|-?\d+(?:[eE][-+]?\d+)?"       # int
    r"|[A-Za-z_][A-Za-z0-9_.\[\]]*"  # identifier
)


def tokenize_a2l(text: str) -> List[str]:
    """Tokenize ASAP2 text, dropping /* */ and // comments."""
    stripped = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    stripped = re.sub(r"//[^\n]*", " ", stripped)
    return _A2L_TOKEN.findall(stripped)


def validate_a2l(text: str, ledger: Sequence[A2LEntry],
                 schema: Optional[CalSchema] = None) -> Report:
    """Structurally validate generated ASAP2 text against its address ledger."""
    report = Report()
    tokens = tokenize_a2l(text)
    if not tokens:
        report.error("A2L_EMPTY", "no tokens found")
        return report
    if tokens[0] != "ASAP2_VERSION":
        report.error("A2L_VERSION", "first token is %r, expected ASAP2_VERSION" % tokens[0])
    else:
        numbers = [tok for tok in tokens[1:3] if tok.lstrip("-").isdigit()]
        if len(numbers) != 2:
            report.error("A2L_VERSION", "ASAP2_VERSION needs two integers, got %r" % tokens[1:3])

    stack: List[str] = []
    blocks: Dict[str, int] = {}
    characteristics: List[List[str]] = []
    current: Optional[List[str]] = None
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token in ("/begin", "/end"):
            name = tokens[index + 1] if index + 1 < len(tokens) else ""
            if token == "/begin":
                stack.append(name)
                blocks[name] = blocks.get(name, 0) + 1
                if name == "CHARACTERISTIC":
                    current = []
            else:
                if not stack:
                    report.error("A2L_END_UNBALANCED", "/end %s without matching /begin" % name)
                elif stack[-1] != name:
                    report.error("A2L_END_MISMATCH", "/end %s closes /begin %s"
                                 % (name, stack[-1]))
                    while stack and stack.pop() != name:
                        pass
                else:
                    stack.pop()
                if name == "CHARACTERISTIC" and current is not None:
                    characteristics.append(current)
                    current = None
            index += 2
            continue
        if current is not None:
            current.append(token)
        index += 1

    if stack:
        report.error("A2L_UNCLOSED", "unexpected end of file: %s left open" % ", ".join(stack))
    required_blocks = ["PROJECT", "MODULE", "MOD_COMMON", "MOD_PAR", "A2ML"]
    if ledger:
        required_blocks.extend(("CHARACTERISTIC", "RECORD_LAYOUT", "COMPU_METHOD"))
    for required in required_blocks:
        if blocks.get(required, 0) < 1:
            report.error("A2L_MISSING_BLOCK", "required block /begin %s missing" % required)
    if "BYTE_ORDER MSB_FIRST" not in re.sub(r"\s+", " ", text):
        report.error("A2L_BYTE_ORDER", "BYTE_ORDER MSB_FIRST not declared")

    layouts_defined = set(re.findall(r"/begin\s+RECORD_LAYOUT\s+([A-Za-z_][A-Za-z0-9_.]*)", text))
    compu_defined = set(re.findall(r"/begin\s+COMPU_METHOD\s+([A-Za-z_][A-Za-z0-9_.]*)", text))
    ledger_by_name = {entry.name: entry for entry in ledger}
    seen_addresses: Dict[int, str] = {}
    report.count("a2l_characteristics", len(characteristics))
    for body in characteristics:
        # name, "long identifier", type, address, layout, maxdiff, conversion, lower, upper
        if len(body) < 9:
            report.error("A2L_CHAR_SHORT", "CHARACTERISTIC has only %d positional tokens: %r"
                         % (len(body), body[:6]))
            continue
        name = body[0]
        if not body[1].startswith('"'):
            report.error("A2L_CHAR_STRING", "%s: second field must be a quoted long identifier" % name)
        if body[2] not in ("VALUE", "CURVE", "MAP", "VAL_BLK", "ASCII"):
            report.error("A2L_CHAR_TYPE", "%s: invalid characteristic type %r" % (name, body[2]))
        address = parse_int(body[3])
        if address is None:
            report.error("A2L_CHAR_ADDR", "%s: unparsable address %r" % (name, body[3]))
            continue
        if body[4] not in layouts_defined:
            report.error("A2L_LAYOUT_REF", "%s references undefined RECORD_LAYOUT %s"
                         % (name, body[4]))
        if body[6] not in compu_defined:
            report.error("A2L_COMPU_REF", "%s references undefined COMPU_METHOD %s"
                         % (name, body[6]))
        for number in (body[5], body[7], body[8]):
            try:
                float(number)
            except ValueError:
                report.error("A2L_CHAR_NUM", "%s: %r is not numeric" % (name, number))
        if not (CAL_BASE <= address < CAL_END):
            report.error("A2L_CHAR_ADDR_RANGE", "%s at %s is outside the calibration block %s..%s"
                         % (name, fmt_addr(address), fmt_addr(CAL_BASE), fmt_addr(CAL_END)))
        entry = ledger_by_name.get(name)
        if entry is None:
            report.error("A2L_LEDGER", "%s has no ledger entry (unexpected characteristic)" % name)
        else:
            expected = CAL_BASE + entry.rec_offset + entry.field_offset
            if address != expected:
                report.error("A2L_ADDR_FORMULA", "%s at %s, formula 0x902000+0x%X+0x%X gives %s"
                             % (name, fmt_addr(address), entry.rec_offset, entry.field_offset,
                                fmt_addr(expected)))
            if address != entry.address:
                report.error("A2L_ADDR_LEDGER", "%s at %s but ledger says %s"
                             % (name, fmt_addr(address), fmt_addr(entry.address)))
        if address in seen_addresses:
            report.error("A2L_ADDR_DUP", "%s and %s share address %s"
                         % (name, seen_addresses[address], fmt_addr(address)))
        else:
            seen_addresses[address] = name
        if "FORMAT" not in body:
            report.warning("A2L_FORMAT", "%s has no FORMAT keyword" % name)
        if "MSB_FIRST" not in body:
            report.warning("A2L_CHAR_ENDIAN", "%s does not declare BYTE_ORDER MSB_FIRST inline" % name)
    if ledger and len(characteristics) != len(ledger):
        report.error("A2L_COUNT", "%d characteristics emitted for %d ledger entries"
                     % (len(characteristics), len(ledger)))
    if schema is not None:
        expected_fields = sum(len(rec.fields) for rec in schema.records)
        if expected_fields and expected_fields != len(characteristics):
            report.error("A2L_COVERAGE", "%d schema fields but %d characteristics"
                         % (expected_fields, len(characteristics)))
    report.count("a2l_record_layouts", len(layouts_defined))
    report.count("a2l_compu_methods", len(compu_defined))
    return report


# --------------------------------------------------------------------------- #
# Output writing
# --------------------------------------------------------------------------- #

def write_outputs(out_dir: Path, artifacts: Dict[str, str]) -> List[Path]:
    """Write ``artifacts`` (name -> text) into ``out_dir`` with LF endings."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    written: List[Path] = []
    for name, text in artifacts.items():
        target = out_dir / name
        target.write_text(text, encoding="utf-8", newline="\n")
        written.append(target)
    return written


# --------------------------------------------------------------------------- #
# Self-test fixtures
# --------------------------------------------------------------------------- #

MOCK_M32R_TSV = """\
addr\tend_addr\tsize\tname\tlayer\tsubsystem\tcallers_count\tcallees_count\tconfidence\tnotes
0x00010080\t0x00010084\t4\tboot_hdr_00010080\tRTOS_OSEK\tBOOT_HEADER\t0\t0\tINFERRED\t
0x00010084\t0x00010088\t4\tboot_hdr_00010084\tRTOS_OSEK\tBOOT_HEADER\t0\t0\tINFERRED\trefs table: CPU vector table (23 bra.l slots)
0x0002CD04\t0x0002CD80\t124\tdtc_fault_reporter\tRTOS_OSEK\tDEM\t12\t2\tVERIFIED\tDTC fault reporter (dtc_id, state); sets 0x0E08
0x000AD110\t0x000AD1B4\t164\tnvm_cal_provider\tAPP_CAL_LOAD\tAPP_SERVICE\t2\t1\tVERIFIED\tDSP provider table idx 0x2B NVM cal pointer
0x000AD1B4\t0x000AD400\t588\tcal_verify_jamcrc\tAPP_CAL_LOAD\tAPP_SERVICE\t3\t7\tVERIFIED\tFull calibration loader + 2-stage JAMCRC verifier; DTC 0x0E08 on mismatch
0x000D9FA8\t0x000DA20F\t615\tuds_service_dispatch_tbl\tVECTOR_UDS\tVECTOR_UDS_DCM\t0\t0\tVERIFIED\tUDS service dispatch table (14 slots)
"""

MOCK_DSP_TSV = """\
addr\tend_addr\tsize\tname\tlayer\tsubsystem\tsource_tu\tcallers_count\tcallees_count\tconfidence\tnotes
0x10800000\t0x10800080\t128\tg_L2_HPI_BootHeader\tDATA_L2\tDSP_ACTL_HPI_MSGQ\tl2_boot_hdr.c\t6\t0\tVERIFIED\tHPI boot/status header (+00 mode, +04 ready 0x12345670)
0x81110220\t0x81110300\t224\t_start\tC64X_APP\tSEC09_TEXT\tstartup.asm\t0\t3\tVERIFIED\treset entry into _c_int00
0x8114B430\t0x8114B5C0\t400\tLaneDetectionAlgo_AutoCalibrate\tCONT_APP\tDSP_AUTOCAL_BLOCKAGE\tsrc\\kernel\\LaneDetectionAlgo.cpp\t2\t5\tVERIFIED\tPipeline stage 19 (AutoCalibrate); gated by ctx+0x880=1
"""

MOCK_CAL_SCHEMA: Dict[str, Any] = {
    "metadata": {
        "firmware": CAL_FIRMWARE,
        "load_address": fmt_addr(CAL_BASE),
        "byte_order": "MSB_FIRST",
        "record_count": 2,
        "generator": "contract fixture",
    },
    "unknown_top_level_key": {"ignored": True},
    "records": [
        {
            "index": 27,
            "name": "AHB",
            "offset": 0x61B4,
            "size": 0xC8,
            "documented_at": "docs/architecture/m32r_csf2f0_architecture.md",
            "fields": [
                {"name": "V_ON", "offset": 0x00, "type": "f32", "unit": "m/s",
                 "min": 0.0, "max": 60.0,
                 "description": "AHB enable speed (11.11 m/s = 40 km/h)"},
                {"name": "V_OFF", "offset": 0x04, "type": "f32", "unit": "m/s",
                 "min": 0.0, "max": 60.0,
                 "description": "AHB disable speed (8.61 m/s = 31 km/h)"},
                {"name": "DARK_HI", "offset": 0x10, "type": "u16", "unit": "",
                 "min": 0.0, "max": 65535.0,
                 "description": "camera brightness hysteresis upper (10000)"},
                {"name": "DARK_LO", "offset": 0x14, "type": "u16", "unit": "",
                 "min": 0.0, "max": 65535.0,
                 "description": "camera brightness hysteresis lower (4000)"},
                {"name": "P1_HOLD_S", "offset": 0x74, "address": 0x00908228, "type": "f32",
                 "unit": "s", "min": 0.0, "max": 30.0,
                 "description": "P1 default recovery delay (4.0 s)",
                 "unknown_field_key": "tolerated"},
            ],
        },
        {
            "index": 5,
            "name": "LKA_LCA",
            "offset": 0x2090,
            "size": 0x624,
            "fields": [
                {"name": "LKA_ARM_LO", "offset": 0x080, "type": "f32", "unit": "km/h",
                 "min": 0.0, "max": 250.0, "description": "LKA arm speed lower gate"},
                {"name": "LKA_HOLD_S", "offset": 0x4AC, "type": "f32", "unit": "s",
                 "min": 0.0, "max": 60.0, "description": "LKA hold timer"},
                {"name": "LMAX_M", "offset": 0x600, "type": "f32", "unit": "m",
                 "min": 0.0, "max": 200.0, "description": "L_max max lookahead distance (60.0)"},
            ],
        },
    ],
}

# Mirrors the real docs/re/cal_schema.json contract: per-family field layouts,
# array types ("f32[5]"), pad entries, "-" units and absolute flash_addr values.
MOCK_CAL_SCHEMA_FAMILIES: Dict[str, Any] = {
    "schema_version": "1.0.0",
    "target": {
        "ecu": "Ford Focus Mk3.5 IPMA (Continental CSF2F0, Renesas M32192)",
        "calibration_part": CAL_FIRMWARE,
        "load_address": fmt_addr(CAL_BASE),
        "end_address": "0x0090840C",
        "total_size_bytes": CAL_SIZE,
        "endian": "big",
    },
    "container": {"descriptor_count": 30, "descriptor_entry_size": 12},
    "records": [
        {"index": 27, "offset": 0x61B4, "size": 0xC8, "flash_addr": "0x009081B4",
         "family": "AHB_HLA", "jamcrc32": "0x00000000"},
        {"index": 28, "offset": 0x627C, "size": 0xC8, "flash_addr": "0x0090827C",
         "family": "AHB_HLA", "jamcrc32": "0x00000000"},
    ],
    "families": {
        "AHB_HLA": {
            "description": "Automatic high beam calibration",
            "record_size": 200,
            "record_indices": [27, 28],
            "fields": [
                {"offset": 0x00, "size": 4, "type": "f32", "elem_type": "f32", "count": 1,
                 "endian": "big", "name": "v_on_ms", "units": "m/s", "scale": "x1",
                 "ram_addr": "0x0080BCC0", "stock_rec_values": {"all": 11.11},
                 "status": "VERIFIED", "description": "AHB enable speed"},
                {"offset": 0x10, "size": 5 * 4, "type": "f32[5]", "elem_type": "f32",
                 "count": 5, "endian": "big", "name": "lut_x_lane_width_m", "units": "m",
                 "scale": "x1", "status": "VERIFIED", "description": "lane width LUT"},
                {"offset": 0x18, "size": 0x40, "type": "pad", "elem_type": "pad",
                 "count": 1, "name": "reserved_0x018", "units": "-"},
                {"offset": 0x58, "size": 1, "type": "u8", "elem_type": "u8", "count": 1,
                 "endian": "big", "name": "bright_lo_byte", "units": "-",
                 "stock_rec_values": {"all": 0}, "status": "VERIFIED",
                 "description": "brightness hysteresis low byte"},
            ],
        }
    },
}

MOCK_UDS_JSON: Dict[str, Any] = {
    "metadata": {
        "ecu": "Ford Focus Mk3.5 IPMA (Continental CSF2F0)",
        "uds_physical_req_id": "0x706",
        "candesc_shared_buffer": {"address": "0x00808EE6", "size_bytes": 160},
    },
    "uds_dispatch": {
        "service_table": "0x000D9FA8",
        "state_ram_byte": "0x00808E84",
        "services": [
            {
                "sid": "0x10", "name": "DiagnosticSessionControl", "rom_addr": "0x0D9FA8",
                "instances": [
                    {"instance_index": 0, "subfunction_or_id_hex": "01", "handler": "0x0000AD1B4"},
                    {"instance_index": 1, "subfunction_or_id_hex": "03", "handler": "0x0002CD04"},
                    {"instance_index": 2, "subfunction_or_id_hex": "05", "handler": "0x00099999"},
                ],
            }
        ],
    },
    "dids": {
        "read_table_addr": "0x000DA238",
        "entries": [{"did": "0x0202", "read_handler": "0x000AD110",
                     "name": "On-Demand Self-Test Status"}],
    },
}


class _SelfTest:
    def __init__(self) -> None:
        self.passed = 0
        self.failed: List[str] = []
        self.notes: List[str] = []

    def check(self, name: str, condition: bool, detail: str = "") -> None:
        if condition:
            self.passed += 1
        else:
            self.failed.append("%s%s" % (name, (": " + detail) if detail else ""))

    def note(self, text: str) -> None:
        self.notes.append(text)

    def summary(self) -> str:
        lines = ["self-test: %d/%d checks passed" % (self.passed, self.passed + len(self.failed))]
        for item in self.notes:
            lines.append("  note: %s" % item)
        for item in self.failed:
            lines.append("  FAIL: %s" % item)
        if not self.failed:
            lines.append("result: OK -- parsers, emitters and validators agree with the "
                         "Wave 1 artifact contract")
        return "\n".join(lines)


def _run_self_test() -> Tuple[int, str]:
    """Exercise parsers, emitters and validators against mock and live data."""
    suite = _SelfTest()

    # --- 1. Symbol TSV parsing ----------------------------------------- #
    m32r_symbols = load_symbols_from_text(MOCK_M32R_TSV, "m32r")
    suite.check("m32r row count", len(m32r_symbols) == 6, "got %d" % len(m32r_symbols))
    suite.check("m32r sorted", [sym.addr for sym in m32r_symbols]
                == sorted(sym.addr for sym in m32r_symbols))
    cal_fn = next(sym for sym in m32r_symbols if sym.name == "cal_verify_jamcrc")
    suite.check("m32r size derived from end_addr", cal_fn.size == 588, str(cal_fn.size))
    suite.check("m32r notes preserved", "JAMCRC" in cal_fn.notes and "0x0E08" in cal_fn.notes)
    suite.check("function symbol classified",
                cal_fn.kind == "fn", cal_fn.kind)
    suite.check("data symbol classified",
                next(sym for sym in m32r_symbols
                     if sym.name == "uds_service_dispatch_tbl").kind == "data")

    tolerant_tsv = MOCK_M32R_TSV.replace(
        "0x0002CD04\t0x0002CD80\t124\tdtc_fault_reporter\tRTOS_OSEK\tDEM\t12\t2\tVERIFIED\t"
        "DTC fault reporter (dtc_id, state); sets 0x0E08",
        "0x0002CD04\t0x0002CD80\t124\tdtc_fault_reporter\tRTOS_OSEK\tDEM\t12\t2\tVERIFIED\t"
        "DTC fault reporter\tEXTRA_A\tEXTRA_B",
    )
    extra_symbol = next(sym for sym in load_symbols_from_text(tolerant_tsv, "m32r")
                        if sym.name == "dtc_fault_reporter")
    suite.check("extra TSV columns tolerated",
                "EXTRA_A" in str(extra_symbol.extra), str(extra_symbol.extra))
    suite.check("extra columns keep known fields intact", extra_symbol.callers == 12,
                str(extra_symbol.callers))
    reordered = load_symbols_from_text(
        "notes\taddr\tsize\tname\nhello\t0x000BF000\t16\tweird_order_fn\n", "m32r")
    suite.check("column order independence",
                reordered[0].addr == 0x000BF000 and reordered[0].notes == "hello")
    named = load_symbols_from_text(
        "addr\tname\tsymbol_type\n0x000C0000\tsome_var\tdata\n", "m32r")
    suite.check("explicit kind column honoured", named[0].kind == "data", named[0].kind)

    dsp_symbols = load_symbols_from_text(MOCK_DSP_TSV, "dsp")
    suite.check("dsp row count", len(dsp_symbols) == 3, "got %d" % len(dsp_symbols))
    dsp_fn = next(sym for sym in dsp_symbols if sym.name == "LaneDetectionAlgo_AutoCalibrate")
    suite.check("dsp source_tu preserved", "kernel" in dsp_fn.source_tu, dsp_fn.source_tu)
    suite.check("dsp data layer classified", dsp_symbols[0].kind == "data", dsp_symbols[0].kind)

    # --- 2. Symbol index ---------------------------------------------- #
    index = SymbolIndex(m32r_symbols)
    suite.check("index exact hit", index.exact(0x000AD1B4) is not None)
    suite.check("index containing hit",
                (index.containing(0x000AD200) or Symbol(0, 0, "")).name == "cal_verify_jamcrc")
    suite.check("index miss", index.containing(0x00050000) is None)
    suite.check("index label formats offset",
                index.label(0x000AD1B8) == "cal_verify_jamcrc+0x4", index.label(0x000AD1B8))

    # --- 3. Symbol validation ----------------------------------------- #
    report = Report()
    validate_symbols(m32r_symbols, "m32r", report)
    suite.check("clean symbols produce no errors", not report.errors,
                "; ".join(issue.message for issue in report.errors))
    poison = list(m32r_symbols) + [
        Symbol(addr=0x000AD1B4, end_addr=0x000AD200, name="dup_of_cal_verify"),
        Symbol(addr=0x0FFFFFF0, end_addr=0x0FFFFFF4, name="outside_flash"),
    ]
    poison.sort(key=lambda sym: sym.addr)
    report = Report()
    validate_symbols(poison, "m32r", report)
    codes = {issue.code for issue in report.errors}
    suite.check("duplicate address detected", "m32r_DUP_ADDR" in codes, str(sorted(codes)))
    suite.check("out-of-range symbol detected", "m32r_OUTSIDE" in codes, str(sorted(codes)))
    report = Report()
    validate_symbols(m32r_symbols, "dsp", report)
    suite.check("host symbols rejected as DSP symbols", bool(report.errors))

    # --- 4. Calibration schema ---------------------------------------- #
    with tempfile.TemporaryDirectory() as tmp:
        cal_path = Path(tmp) / "cal_schema.json"
        cal_path.write_text(json.dumps(MOCK_CAL_SCHEMA), encoding="utf-8")
        schema = load_cal_schema(cal_path)
    suite.check("cal schema loaded", schema is not None and len(schema.records) == 2)
    assert schema is not None
    suite.check("cal records sorted by offset",
                [rec.offset for rec in schema.records] == [0x2090, 0x61B4],
                str([hex(rec.offset) for rec in schema.records]))
    suite.check("cal record indices parsed",
                [rec.index for rec in schema.records] == [5, 27],
                str([rec.index for rec in schema.records]))
    suite.check("cal field count", sum(len(rec.fields) for rec in schema.records) == 8)
    report = Report()
    validate_cal_schema(schema, report)
    suite.check("clean cal schema produces no errors", not report.errors,
                "; ".join(issue.message for issue in report.errors))
    suite.check("documented records recognised",
                report.counters.get("cal_known_records") == 2,
                str(report.counters.get("cal_known_records")))
    suite.check("address formula 0x902000+0x61B4+0x00 = 0x009081B4",
                CAL_BASE + 0x61B4 == 0x009081B4)

    bad_schema = CalSchema(records=[CalRecord(
        index=27, offset=0x61B4, size=0xC8, name="AHB",
        fields=[
            CalField(name="BAD_ADDR", field_offset=0x10, type_text="f32",
                     absolute_address=0x00909999),
            CalField(name="BAD_RANGE", field_offset=0xC8, type_text="f32", size=4),
        ])])
    report = Report()
    validate_cal_schema(bad_schema, report)
    codes = {issue.code for issue in report.errors}
    suite.check("absolute-address mismatch detected",
                "CAL_FIELD_ADDR_MISMATCH" in codes, str(sorted(codes)))
    suite.check("field beyond record size detected", "CAL_FIELD_RANGE" in codes, str(sorted(codes)))
    past_end = CalSchema(records=[CalRecord(
        index=29, offset=0x63F0, size=0x40, name="AHB29",
        fields=[CalField(name="PAST_END", field_offset=0x30, type_text="f32", size=4)])])
    report = Report()
    validate_cal_schema(past_end, report)
    suite.check("field past calibration block detected",
                "CAL_FIELD_FLASH" in {issue.code for issue in report.errors},
                str(sorted({issue.code for issue in report.errors})))
    suite.check("missing cal schema returns None",
                load_cal_schema(REPO_ROOT / "docs" / "re" / "__no_such_cal_schema.json") is None)
    suite.check("empty cal schema returns None",
                _schema_from_text("{}") is None)
    suite.check("record without offset skipped", _schema_from_text(
        json.dumps({"records": [{"index": 1, "size": 4, "fields": []}]})) is None)

    # --- 4b. Family-style schema (the real docs/re/cal_schema.json shape) --- #
    family_schema = _schema_from_text(json.dumps(MOCK_CAL_SCHEMA_FAMILIES))
    suite.check("family schema loads",
                family_schema is not None and len(family_schema.records) == 2)
    assert family_schema is not None
    suite.check("family metadata read from the target block",
                family_schema.metadata.get("load_address") == fmt_addr(CAL_BASE),
                str(family_schema.metadata.get("load_address")))
    suite.check("family layout applied to every record",
                all(len(rec.fields) == 3 for rec in family_schema.records),
                str([len(rec.fields) for rec in family_schema.records]))
    suite.check("pad field skipped",
                all(not any("reserved" in field.name for field in rec.fields)
                    for rec in family_schema.records))
    array_field = next(field for field in family_schema.records[0].fields
                       if field.name == "lut_x_lane_width_m")
    suite.check("array type f32[5] parsed",
                array_field.count == 5 and array_field.datatype == "FLOAT32_IEEE"
                and array_field.size == 20 and array_field.elem_size == 4,
                "%s/%s/%s" % (array_field.count, array_field.datatype, array_field.size))
    suite.check("dash unit normalised away",
                next(field for field in family_schema.records[0].fields
                     if field.name == "bright_lo_byte").unit == "")
    suite.check("m/s unit preserved",
                next(field for field in family_schema.records[0].fields
                     if field.name == "v_on_ms").unit == "m/s")
    suite.check("stock value carried into the description",
                "stock=11.11" in next(field for field in family_schema.records[0].fields
                                      if field.name == "v_on_ms").description)
    report = Report()
    validate_cal_schema(family_schema, report)
    suite.check("family schema validates cleanly", not report.errors,
                "; ".join(issue.message for issue in report.errors))
    suite.check("family membership counted",
                report.counters.get("cal_families_used") == 2,
                str(report.counters.get("cal_families_used")))
    family_a2l, family_ledger = emit_a2l(family_schema, source="family fixture")
    suite.check("family a2l emits one characteristic per field per record",
                len(family_ledger) == 6, "got %d" % len(family_ledger))
    suite.check("family a2l uses VAL_BLK for arrays",
                "VAL_BLK" in family_a2l and "NUMBER 5" in family_a2l)
    suite.check("family a2l rec27 v_on at 0x009081B4",
                any(entry.address == 0x009081B4 for entry in family_ledger))
    suite.check("family a2l rec28 v_on at 0x0090827C",
                any(entry.address == 0x0090827C for entry in family_ledger))
    report = validate_a2l(family_a2l, family_ledger, family_schema)
    suite.check("family a2l validates cleanly", not report.errors,
                "; ".join(issue.message for issue in report.errors[:4]))

    wrong_addr = copy.deepcopy(MOCK_CAL_SCHEMA_FAMILIES)
    wrong_addr["records"][0]["flash_addr"] = "0x009081C0"
    report = Report()
    validate_cal_schema(_schema_from_text(json.dumps(wrong_addr)), report)
    suite.check("record flash_addr mismatch detected",
                "CAL_REC_ADDR_MISMATCH" in {issue.code for issue in report.errors},
                str(sorted({issue.code for issue in report.errors})))
    wrong_base = copy.deepcopy(MOCK_CAL_SCHEMA_FAMILIES)
    wrong_base["target"]["load_address"] = "0x00900000"
    report = Report()
    validate_cal_schema(_schema_from_text(json.dumps(wrong_base)), report)
    suite.check("schema load_address mismatch detected",
                "CAL_BASE_MISMATCH" in {issue.code for issue in report.errors},
                str(sorted({issue.code for issue in report.errors})))
    wrong_size = copy.deepcopy(MOCK_CAL_SCHEMA_FAMILIES)
    wrong_size["target"]["total_size_bytes"] = 1234
    report = Report()
    validate_cal_schema(_schema_from_text(json.dumps(wrong_size)), report)
    suite.check("schema total_size mismatch detected",
                "CAL_SIZE_MISMATCH" in {issue.code for issue in report.errors},
                str(sorted({issue.code for issue in report.errors})))

    blob_schema = _schema_from_text(json.dumps({
        "records": [{"index": 26, "offset": 0x61B4, "size": 0x40, "fields": [
            {"name": "raw_block", "offset": 0x1A, "type": "bytes", "size": 8,
             "count": 8, "units": "-"}]}]}))
    assert blob_schema is not None
    blob_field = blob_schema.records[0].fields[0]
    suite.check("blob type becomes UBYTE array",
                blob_field.datatype == "UBYTE" and blob_field.count == 8
                and blob_field.size == 8,
                "%s/%s/%s" % (blob_field.datatype, blob_field.count, blob_field.size))
    report = Report()
    validate_cal_schema(blob_schema, report)
    suite.check("blob field has no size or alignment warning",
                not any(issue.code in ("CAL_FIELD_SIZE", "CAL_FIELD_ALIGN")
                        for issue in report.warnings),
                str(sorted({issue.code for issue in report.warnings})))

    # --- 4c. Stock-value cross-check against a raw calibration image --- #
    image = bytearray(CAL_SIZE)
    for record_offset in (0x61B4, 0x627C):
        struct.pack_into(">f", image, record_offset + 0x00, 11.11)
    report = Report()
    cross_check_cal_bin(family_schema, bytes(image), report)
    suite.check("stock values verified against the image",
                report.counters.get("cal_stock_checked", 0) == 4,
                str(report.counters.get("cal_stock_checked")))
    suite.check("matching image produces no mismatch warnings",
                report.counters.get("cal_stock_mismatches") == 0
                and not any(issue.code == "CAL_STOCK_MISMATCH" for issue in report.warnings),
                str(sorted({issue.code for issue in report.warnings})))
    tampered_image = bytearray(image)
    struct.pack_into(">f", tampered_image, 0x61B4 + 0x00, 22.22)
    report = Report()
    cross_check_cal_bin(family_schema, bytes(tampered_image), report)
    suite.check("stock mismatch detected",
                any(issue.code == "CAL_STOCK_MISMATCH" for issue in report.warnings),
                str(sorted({issue.code for issue in report.warnings})))
    report = Report()
    cross_check_cal_bin(family_schema, bytes(image[:1024]), report)
    suite.check("short calibration image rejected",
                "CAL_BIN_SIZE" in {issue.code for issue in report.errors},
                str(sorted({issue.code for issue in report.errors})))

    # --- 5. Ghidra emitters ------------------------------------------- #
    ghidra_m32r = emit_ghidra_script(
        "m32r", m32r_symbols,
        list(iter_uds_symbol_anchors(MOCK_UDS_JSON)) + list(iter_cal_anchors(family_schema)),
        source="mock m32r_symbols.tsv")
    ghidra_dsp = emit_ghidra_script("dsp", dsp_symbols, source="mock dsp_symbols.tsv")
    for name, text in (("ghidra_m32r", ghidra_m32r), ("ghidra_dsp", ghidra_dsp)):
        try:
            compile(text, name + ".py", "exec")
            ok, detail = True, ""
        except SyntaxError as exc:
            ok, detail = False, "%s (line %s)" % (exc.msg, exc.lineno)
        suite.check("%s is valid python" % name, ok, detail)
    suite.check("ghidra script imports print_function",
                "from __future__ import print_function" in ghidra_m32r)
    suite.check("ghidra script encodes cal verifier address", "0x000AD1B4" in ghidra_m32r)
    suite.check("ghidra script encodes symbol name", "cal_verify_jamcrc" in ghidra_m32r)
    suite.check("ghidra script encodes UDS anchor", "UDS_SERVICE_TABLE" in ghidra_m32r)
    suite.check("ghidra script carries function/data kinds",
                "'fn'" in ghidra_m32r and "'data'" in ghidra_m32r)
    suite.check("ghidra script declares base address", "BASE_ADDRESS = 0x00010000" in ghidra_m32r)
    suite.check("ghidra script labels calibration records",
                "CAL_REC27_AHB_HLA" in ghidra_m32r and "0x009081B4" in ghidra_m32r,
                "missing CAL record anchor")
    suite.check("dsp script encodes DSP symbol and base",
                "LaneDetectionAlgo_AutoCalibrate" in ghidra_dsp
                and "0x8114B430" in ghidra_dsp
                and "BASE_ADDRESS = 0x80000000" in ghidra_dsp)
    suite.check("ghidra script avoids f-strings",
                "f'" not in ghidra_m32r and 'f"' not in ghidra_m32r)
    tricky = [Symbol(addr=0x000B0000, end_addr=0x000B0010,
                     name="weird name's \\ value",
                     notes="quote ' and backslash \\ and unicode \u00d6")]
    tricky_script = emit_ghidra_script("m32r", tricky)
    try:
        compile(tricky_script, "tricky.py", "exec")
        tricky_ok = True
    except SyntaxError:
        tricky_ok = False
    suite.check("ghidra script escapes quotes and backslashes", tricky_ok)
    suite.check("ghidra script is ascii only", all(ord(ch) < 128 for ch in tricky_script))
    suite.check("duplicate names disambiguated",
                emit_ghidra_script("m32r", [
                    Symbol(addr=0x000B0000, end_addr=0x000B0004, name="same_name"),
                    Symbol(addr=0x000B0100, end_addr=0x000B0104, name="same_name"),
                ]).count("'same_name'") >= 1)

    # --- 6. ASAP2 emitter --------------------------------------------- #
    a2l_text, ledger = emit_a2l(schema, source="mock cal_schema.json")
    suite.check("a2l ledger has every field", len(ledger) == 8, "got %d" % len(ledger))
    suite.check("a2l declares ASAP2_VERSION",
                a2l_text.lstrip().startswith("/*") and "ASAP2_VERSION 1 61" in a2l_text)
    suite.check("a2l declares MSB_FIRST", "BYTE_ORDER MSB_FIRST" in a2l_text)
    suite.check("a2l puts Rec27 V_ON at 0x009081B4",
                any(entry.address == 0x009081B4 and "V_ON" in entry.name for entry in ledger))
    suite.check("a2l puts Rec5 L_max at 0x00904690",
                any(entry.address == 0x00904690 for entry in ledger),
                str([fmt_addr(entry.address) for entry in ledger]))
    suite.check("a2l emits m/s -> km/h RAT_FUNC",
                "RAT_FUNC" in a2l_text and "COEFFS 0 3.6 0 0 0 1" in a2l_text)
    suite.check("a2l addresses always from the formula",
                all(entry.address == CAL_BASE + entry.rec_offset + entry.field_offset
                    for entry in ledger))
    report = validate_a2l(a2l_text, ledger, schema)
    suite.check("generated a2l validates cleanly", not report.errors,
                "; ".join(issue.message for issue in report.errors[:4]))
    suite.check("a2l validator counted every characteristic",
                report.counters.get("a2l_characteristics") == 8,
                str(report.counters.get("a2l_characteristics")))
    suite.check("a2l validator counted layouts and conversions",
                report.counters.get("a2l_record_layouts", 0) >= 2
                and report.counters.get("a2l_compu_methods", 0) >= 2,
                str(report.counters))

    report = validate_a2l(a2l_text.replace("  /end MODULE", "", 1), ledger)
    suite.check("a2l validator rejects unclosed blocks", bool(report.errors))
    tampered = re.sub(r"VALUE\n      0x009081B4", "VALUE\n      0x009081C0", a2l_text)
    report = validate_a2l(tampered, ledger, schema)
    suite.check("a2l validator rejects wrong address",
                "A2L_ADDR_FORMULA" in {issue.code for issue in report.errors},
                str(sorted({issue.code for issue in report.errors})))
    report = validate_a2l(a2l_text, ledger[:-1], schema)
    suite.check("a2l validator rejects count mismatch",
                "A2L_COUNT" in {issue.code for issue in report.errors},
                str(sorted({issue.code for issue in report.errors})))
    report = validate_a2l(a2l_text.replace("BYTE_ORDER MSB_FIRST", "BYTE_ORDER LSB_FIRST"), ledger)
    suite.check("a2l validator rejects wrong byte order",
                "A2L_BYTE_ORDER" in {issue.code for issue in report.errors})

    # --- 7. UDS cross-check ------------------------------------------- #
    report = Report()
    cross_check_uds(MOCK_UDS_JSON, SymbolIndex(m32r_symbols), report)
    codes = {issue.code for issue in report.issues}
    suite.check("uds cross-check finds dangling handler",
                "UDS_HANDLER_ORPHAN" in codes, str(sorted(codes)))
    suite.check("uds cross-check resolves known handler",
                report.counters.get("uds_handler_exact", 0) >= 1, str(report.counters))
    suite.check("uds anchors enumerated", report.counters.get("uds_anchors", 0) >= 2,
                str(report.counters))
    suite.check("uds cross-check finds RAM anchors without symbols",
                "UDS_ANCHOR_ORPHAN" in codes, str(sorted(codes)))
    suite.check("uds cross-check reports unresolved total",
                report.counters.get("uds_unresolved", 0) >= 1, str(report.counters))
    report = Report()
    cross_check_uds(MOCK_UDS_JSON, None, report)
    suite.check("uds cross-check without symbols warns",
                any(issue.code == "UDS_NO_SYMBOLS" for issue in report.issues))

    # --- 8. Writer round-trip in a temp dir --------------------------- #
    tmp_dir = Path(tempfile.mkdtemp(prefix="ipma_a2l_selftest_"))
    try:
        artifacts = {OUT_GHIDRA_M32R: ghidra_m32r, OUT_GHIDRA_DSP: ghidra_dsp,
                     OUT_A2L: a2l_text}
        written = write_outputs(tmp_dir, artifacts)
        suite.check("writer produced three files", len(written) == 3, str(written))
        for path, (name, text) in zip(written, artifacts.items()):
            suite.check("round-trip %s" % name,
                        path.exists() and path.read_text(encoding="utf-8") == text)
            suite.check("non-empty %s" % name, path.stat().st_size > 256)
        suite.check("a2l uses LF endings",
                    "\r\n" not in (tmp_dir / OUT_A2L).read_text(encoding="utf-8"))
        leftovers = sorted(item.name for item in tmp_dir.iterdir())
        suite.check("only expected files written",
                    leftovers == sorted([OUT_GHIDRA_M32R, OUT_GHIDRA_DSP, OUT_A2L]),
                    str(leftovers))
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    suite.check("temp dir cleaned up", not tmp_dir.exists())

    # --- 9. Live artifacts when present (read-only) ------------------- #
    live_index: Optional[SymbolIndex] = None
    if DEFAULT_M32R_SYMS.exists():
        try:
            live_m32r = load_symbols(DEFAULT_M32R_SYMS, "m32r")
            addrs = [sym.addr for sym in live_m32r]
            live_index = SymbolIndex(live_m32r)
            report = Report()
            validate_symbols(live_m32r, "m32r", report)
            suite.check("live m32r symbols load", len(live_m32r) > 1000,
                        "got %d" % len(live_m32r))
            suite.check("live m32r symbols sorted and unique",
                        addrs == sorted(addrs) and len(addrs) == len(set(addrs)))
            suite.check("live m32r symbols start inside flash",
                        FLASH_BASE <= addrs[0] < FLASH_END)
            suite.check("live m32r symbols validate without errors", not report.errors,
                        "; ".join(issue.message for issue in report.errors[:3]))
            live_script = emit_ghidra_script("m32r", live_m32r, source=str(DEFAULT_M32R_SYMS))
            try:
                compile(live_script, "live_m32r.py", "exec")
                live_ok = True
            except SyntaxError:
                live_ok = False
            suite.check("live m32r ghidra script compiles", live_ok)
            suite.note("live m32r: %d symbols -> ghidra script %d KiB"
                       % (len(live_m32r), len(live_script) // 1024))
        except DataError as exc:
            suite.check("live m32r symbols load", False, str(exc))
    else:
        suite.note("live m32r_symbols.tsv absent, live checks skipped")

    if DEFAULT_DSP_SYMS.exists():
        try:
            live_dsp = load_symbols(DEFAULT_DSP_SYMS, "dsp")
            report = Report()
            validate_symbols(live_dsp, "dsp", report)
            suite.check("live dsp symbols load", len(live_dsp) > 100, "got %d" % len(live_dsp))
            suite.check("live dsp symbols validate without errors", not report.errors,
                        "; ".join(issue.message for issue in report.errors[:3]))
            live_script = emit_ghidra_script("dsp", live_dsp, source=str(DEFAULT_DSP_SYMS))
            try:
                compile(live_script, "live_dsp.py", "exec")
                live_ok = True
            except SyntaxError:
                live_ok = False
            suite.check("live dsp ghidra script compiles", live_ok)
            suite.note("live dsp: %d symbols -> ghidra script %d KiB"
                       % (len(live_dsp), len(live_script) // 1024))
        except DataError as exc:
            suite.check("live dsp symbols load", False, str(exc))
    else:
        suite.note("live dsp_symbols.tsv absent, live checks skipped")

    try:
        uds = load_uds_json(DEFAULT_UDS_JSON)
    except DataError as exc:
        uds = None
        suite.check("live uds tables parse", False, str(exc))
    if uds is not None:
        report = Report()
        cross_check_uds(uds, live_index, report)
        suite.check("live uds tables parse", bool(uds))
        suite.check("live uds anchors enumerated", report.counters.get("uds_anchors", 0) >= 3,
                    str(report.counters))
        suite.check("live uds cross-check has no errors", not report.errors,
                    "; ".join(issue.message for issue in report.errors[:3]))
        suite.note("live uds: %s anchors, %s handlers, %s unresolved, %s orphaned"
                   % (report.counters.get("uds_anchors"), report.counters.get("uds_handlers"),
                      report.counters.get("uds_unresolved"),
                      report.counters.get("uds_handler_orphans")))
    else:
        suite.note("live m32r_uds_tables.json absent, live checks skipped")

    if DEFAULT_CAL_SCHEMA.exists():
        try:
            live_schema = load_cal_schema(DEFAULT_CAL_SCHEMA)
            if live_schema is None or not live_schema.records:
                suite.note("cal_schema.json has no records yet, live checks skipped")
            elif not any(rec.fields for rec in live_schema.records):
                report = Report()
                validate_cal_schema(live_schema, report)
                suite.check("live cal records validate without errors", not report.errors,
                            "; ".join(issue.message for issue in report.errors[:3]))
                suite.note("cal_schema.json has %d records but no fields yet; A2L skipped"
                           % len(live_schema.records))
            else:
                report = Report()
                validate_cal_schema(live_schema, report)
                suite.check("live cal schema validates", not report.errors,
                            "; ".join(issue.message for issue in report.errors[:3]))
                live_a2l, live_ledger = emit_a2l(live_schema, source=str(DEFAULT_CAL_SCHEMA))
                report = validate_a2l(live_a2l, live_ledger, live_schema)
                suite.check("live a2l validates", not report.errors,
                            "; ".join(issue.message for issue in report.errors[:3]))
                suite.note("live cal: %d records -> %d characteristics"
                           % (len(live_schema.records), len(live_ledger)))
        except DataError as exc:
            suite.check("live cal schema parses", False, str(exc))
    else:
        suite.note("live cal_schema.json absent, live checks skipped")

    return (EXIT_OK if not suite.failed else EXIT_FAIL), suite.summary()


def _schema_from_text(text: str) -> Optional[CalSchema]:
    """Parse a calibration schema from JSON text (test helper)."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "cal_schema.json"
        path.write_text(text, encoding="utf-8")
        return load_cal_schema(path)


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #

def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="export_ghidra_a2l.py",
        description="Export IPMA RE symbols to Ghidra import scripts and an ASAP2 "
                    "calibration skeleton, with cross-validation.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Run `python -B tools/re/export_ghidra_a2l.py --self-test` before "
               "trusting the generated artifacts.",
    )
    parser.add_argument("--self-test", action="store_true",
                        help="run the built-in test suite (mock + live data; writes "
                             "nothing outside a temporary directory)")
    parser.add_argument("--m32r-syms", type=Path, default=DEFAULT_M32R_SYMS,
                        help="M32R symbol TSV (default: docs/re/m32r_symbols.tsv)")
    parser.add_argument("--dsp-syms", type=Path, default=DEFAULT_DSP_SYMS,
                        help="DM6437 symbol TSV (default: docs/re/dsp_symbols.tsv)")
    parser.add_argument("--cal-schema", type=Path, default=DEFAULT_CAL_SCHEMA,
                        help="calibration schema JSON (default: docs/re/cal_schema.json)")
    parser.add_argument("--cal-bin", type=Path, default=DEFAULT_CAL_BIN,
                        help="raw calibration image for stock-value cross-checking "
                             "(default: firmware/stock/extracted/"
                             "F1FT-14F398-AG.block00.0x00902000.bin)")
    parser.add_argument("--uds-json", type=Path, default=DEFAULT_UDS_JSON,
                        help="UDS/DEM table JSON (default: docs/re/m32r_uds_tables.json)")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR,
                        help="output directory (default: docs/re)")
    parser.add_argument("--a2l-records", default="",
                        help="comma list of calibration record indices to export "
                             "(default: every record)")
    parser.add_argument("--only", default="",
                        help="comma list of targets: m32r,dsp,a2l (default: all available)")
    parser.add_argument("--stats", action="store_true",
                        help="print input statistics and exit without writing")
    parser.add_argument("--dry-run", action="store_true",
                        help="validate and report, write nothing")
    parser.add_argument("--strict", action="store_true",
                        help="exit non-zero on warnings as well as errors")
    parser.add_argument("--require-cal", action="store_true",
                        help="treat a missing or empty cal_schema.json as an error")
    parser.add_argument("-q", "--quiet", action="store_true",
                        help="suppress per-target progress lines")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _build_arg_parser().parse_args(argv)

    if args.self_test:
        code, summary = _run_self_test()
        print(summary, file=sys.stdout if code == EXIT_OK else sys.stderr)
        return code

    targets = [item.strip().lower() for item in args.only.split(",") if item.strip()]
    if not targets:
        targets = ["m32r", "dsp", "a2l"]
    unknown = [item for item in targets if item not in ("m32r", "dsp", "a2l")]
    if unknown:
        print("unknown --only target(s): %s" % ", ".join(unknown), file=sys.stderr)
        return EXIT_FAIL

    def say(message: str) -> None:
        if not args.quiet:
            print(message)

    report = Report()
    artifacts: Dict[str, str] = {}
    m32r_symbols: Optional[List[Symbol]] = None
    dsp_symbols: Optional[List[Symbol]] = None
    schema: Optional[CalSchema] = None

    # --- inputs -------------------------------------------------------- #
    if args.m32r_syms.exists():
        try:
            m32r_symbols = load_symbols(args.m32r_syms, "m32r")
            validate_symbols(m32r_symbols, "m32r", report)
            say("M32R  : %d symbols from %s" % (len(m32r_symbols), args.m32r_syms))
        except DataError as exc:
            report.error("M32R_LOAD", str(exc))
    else:
        report.warning("M32R_MISSING", "%s not found" % args.m32r_syms)

    if args.dsp_syms.exists():
        try:
            dsp_symbols = load_symbols(args.dsp_syms, "dsp")
            validate_symbols(dsp_symbols, "dsp", report)
            say("DSP   : %d symbols from %s" % (len(dsp_symbols), args.dsp_syms))
        except DataError as exc:
            report.error("DSP_LOAD", str(exc))
    else:
        report.warning("DSP_MISSING", "%s not found" % args.dsp_syms)

    try:
        uds = load_uds_json(args.uds_json)
    except DataError as exc:
        uds = None
        report.error("UDS_LOAD", str(exc))
    if uds is None:
        report.warning("UDS_MISSING", "%s not found; UDS cross-check skipped" % args.uds_json)
    else:
        say("UDS   : %d anchors, %d handlers from %s"
            % (len(list(iter_uds_symbol_anchors(uds))),
               len(list(iter_uds_handlers(uds))), args.uds_json))

    try:
        schema = load_cal_schema(args.cal_schema)
    except DataError as exc:
        report.error("CAL_LOAD", str(exc))
    if schema is not None and schema.records and args.a2l_records:
        wanted = {parse_int(item) for item in args.a2l_records.split(",")}
        wanted = {item for item in wanted if item is not None}
        if not wanted:
            print("--a2l-records needs at least one record index", file=sys.stderr)
            return EXIT_FAIL
        kept = [rec for rec in schema.records if rec.index in wanted]
        missing = sorted(wanted - {rec.index for rec in kept})
        if missing:
            report.warning("CAL_RECORD_FILTER", "record(s) %s not present in the schema"
                           % ", ".join(str(item) for item in missing))
        schema = CalSchema(records=kept, metadata=schema.metadata,
                           source=schema.source, extra=schema.extra)
    if schema is None or not schema.records:
        message = "%s missing or has no records; A2L export skipped" % args.cal_schema
        if args.require_cal:
            report.error("CAL_MISSING", message)
        else:
            report.warning("CAL_MISSING", message)
    elif not any(rec.fields for rec in schema.records):
        report.warning("CAL_NO_FIELDS",
                       "%s has %d records but no fields yet; A2L export skipped"
                       % (args.cal_schema, len(schema.records)))
        schema = None
    else:
        validate_cal_schema(schema, report)
        if args.cal_bin.exists():
            try:
                image = args.cal_bin.read_bytes()
            except OSError as exc:
                report.warning("CAL_BIN_READ", "cannot read %s: %s" % (args.cal_bin, exc))
            else:
                cross_check_cal_bin(schema, image, report)
                say("CALBIN: %d stock value(s) checked against %s"
                    % (report.counters.get("cal_stock_checked", 0), args.cal_bin.name))
        else:
            report.warning("CAL_BIN_MISSING",
                           "%s not found; stock values not verified" % args.cal_bin)
        say("CAL   : %d records, %d fields from %s"
            % (len(schema.records), sum(len(rec.fields) for rec in schema.records),
               args.cal_schema))

    if m32r_symbols is not None and uds is not None:
        before = len(report.issues)
        cross_check_uds(uds, SymbolIndex(m32r_symbols), report)
        say("XREF  : %d UDS-related findings" % (len(report.issues) - before))

    if args.stats:
        print("")
        print("statistics")
        for key in sorted(report.counters):
            print("  %-24s %s" % (key, report.counters[key]))
        print("  %-24s %d" % ("errors", len(report.errors)))
        print("  %-24s %d" % ("warnings", len(report.warnings)))
        return EXIT_OK if not report.errors else EXIT_FAIL

    # --- emit ---------------------------------------------------------- #
    if "m32r" in targets and m32r_symbols is not None:
        anchors = list(iter_uds_symbol_anchors(uds)) if uds else []
        anchors.extend(iter_cal_anchors(schema))
        artifacts[OUT_GHIDRA_M32R] = emit_ghidra_script("m32r", m32r_symbols, anchors,
                                                        source=str(args.m32r_syms))
    if "dsp" in targets and dsp_symbols is not None:
        artifacts[OUT_GHIDRA_DSP] = emit_ghidra_script("dsp", dsp_symbols,
                                                       source=str(args.dsp_syms))
    if "a2l" in targets and schema is not None and schema.records:
        a2l_text, ledger = emit_a2l(schema, source=str(args.cal_schema))
        report.merge(validate_a2l(a2l_text, ledger, schema))
        artifacts[OUT_A2L] = a2l_text

    for name, text in sorted(artifacts.items()):
        if name.endswith(".py"):
            try:
                compile(text, name, "exec")
            except SyntaxError as exc:
                report.error("EMIT_SYNTAX", "%s is not valid python: %s (line %s)"
                             % (name, exc.msg, exc.lineno))

    if args.dry_run:
        say("dry-run: %d artifact(s) validated, nothing written" % len(artifacts))
    elif artifacts:
        for path in write_outputs(args.out_dir, artifacts):
            say("wrote %s (%d B)" % (path, path.stat().st_size))
    else:
        report.warning("NO_OUTPUT", "no artifact could be generated from the available inputs")

    for line in report.lines(limit=60):
        print(line, file=sys.stderr if line.startswith("[ERROR]") else sys.stdout)
    print("")
    print("result: %d error(s), %d warning(s), %d artifact(s)"
          % (len(report.errors), len(report.warnings), len(artifacts)))
    if report.errors:
        return EXIT_FAIL
    if args.strict and report.warnings:
        return EXIT_STRICT
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())



