"""
build.py -- lane 3 (DSP TSR plausibility filter) full build + verification.

Steps (all offline, nothing is flashed):
  1. cl6x compile+link src/tpf_dsp.c -> build/tpf_dsp.out (cave @0x81300000),
     dis6x listing build/tpf_dsp.dis, static checks of the cave code
  2. gcc host DLL of the same core (host/tpf_host.dll)
  3. hook words: stock CALLP words at the 3 publisher call sites are decoded
     (must target 0x811BDCC0) and re-encoded to target 0x81300000
  4. tools/dsp/build_dsp_vbf.py selftest + build + verify (6 integrity layers,
     dis6x read-back of hook sites and cave)
  5. INDEPENDENT stock-vs-mod diff with its own VBF/zlib/boot-table parser:
     only the 3 hook words + the new cave sections may differ
  6. model/run_tests.py (3-way bit-exact) + model/mutation_check.py
Logs -> logs/*.txt ; VBF -> out/F1FT-14F397-BE_TPF_LANE3.VBF
"""
from __future__ import annotations

import hashlib
import pathlib
import re
import struct
import subprocess
import sys
import zlib

LANE = pathlib.Path(__file__).resolve().parent
IPMA = LANE.parents[1]
TI = pathlib.Path(r"D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12")
BUILDER = IPMA / "tools" / "dsp" / "build_dsp_vbf.py"
STOCK_VBF = IPMA / "firmware" / "stock" / "F1FT-14F397-BE.VBF"
STOCK_SHA = "fb592c083fdb396880116f612ef0faa694c249f9de545646313283697475f777"
OUT_VBF = LANE / "out" / "F1FT-14F397-BE_TPF_LANE3.VBF"
CAVE_LO, CAVE_HI = 0x81300000, 0x81304000
HOOK_ENTRY = 0x81300000
PUBLISHER = 0x811BDCC0
HOOK_SITES = {0x811F9F70: 0x1F87AC13, 0x811FA028: 0x1F879413, 0x811FA090: 0x1F878813}
CL6X_FLAGS = ["-mv6400+", "--abi=eabi", "--mem_model:data=far", "--mem_model:const=far", "--no_compress",
              "--disable_software_pipeline", "-O2"]
ALLOWED_DDR = [(0x80C80000, 0x36C), (0x80C80400, 272), (0x80C80800, 64)]

LOG = []


def log(s=""):
    print(s)
    LOG.append(str(s))


def run(cmd, **kw):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **kw)
    if r.returncode != 0:
        log(r.stdout + r.stderr)
        raise SystemExit(f"command failed: {cmd[0]}")
    return r.stdout + r.stderr


# ---------------------------------------------------------------- CALLP codec
def callp_decode(word: int, addr: int) -> int:
    assert word & 0x7F == 0x13 and (word >> 28) == 0x1, f"not a CALLP.S2 word 0x{word:08X}"
    cst = (word >> 7) & 0x1FFFFF
    if cst & 0x100000:
        cst -= 0x200000
    return ((addr & ~0x1F) + cst * 4) & 0xFFFFFFFF


def callp_encode(target: int, addr: int, template: int) -> int:
    disp = (target - (addr & ~0x1F)) // 4
    assert (target - (addr & ~0x1F)) % 4 == 0 and -(1 << 20) <= disp < (1 << 20)
    return (template & ~(0x1FFFFF << 7)) | ((disp & 0x1FFFFF) << 7)


# ---------------------------------------------------------------- independent VBF parse
def parse_vbf(path: pathlib.Path):
    raw = path.read_bytes()
    m = re.search(rb"file_checksum\s*=\s*0x([0-9A-Fa-f]+)\s*;", raw)
    hdr_end = raw.index(b"}", m.end()) + 1
    header, body = raw[:hdr_end], raw[hdr_end:]
    blocks, pos = [], 0
    while pos < len(body):
        addr, ln = struct.unpack_from(">II", body, pos)
        blocks.append((addr, body[pos + 8:pos + 8 + ln], struct.unpack_from(">H", body, pos + 8 + ln)[0]))
        pos += 10 + ln
    b0 = blocks[0][1]
    magic, clen, ulen, crc_c, crc_u = struct.unpack_from("<5I", b0, 0)
    comp = b0[0x20:0x20 + clen]
    d = zlib.decompressobj(wbits=11)
    infl = d.decompress(comp) + d.flush()
    assert d.eof and len(infl) == ulen and magic == 0xADC0C119
    secs, off = [], 4
    while True:
        sz = struct.unpack_from("<I", infl, off)[0]
        if sz == 0:
            assert off == len(infl) - 4
            break
        a = struct.unpack_from("<I", infl, off + 4)[0]
        secs.append((a, infl[off + 8:off + 8 + sz]))
        off += 8 + ((sz + 3) & ~3)
    return dict(raw=raw, header=header, blocks=blocks, infl=infl, secs=secs, entry=struct.unpack_from("<I", infl, 0)[0],
                clen=clen, crc_c=crc_c, crc_u=crc_u, tail=b0[len(b0) - 0x100:])


def independent_diff(stock, mod, elf_secs):
    ok = True
    hs = re.sub(rb"file_checksum\s*=\s*0x[0-9A-Fa-f]+", b"FC", stock["header"])
    hm = re.sub(rb"file_checksum\s*=\s*0x[0-9A-Fa-f]+", b"FC", mod["header"])
    log(f"  header (ex. file_checksum) identical: {hs == hm}")
    ok &= hs == hm
    for i in (1, 2):
        same = stock["blocks"][i] == mod["blocks"][i]
        log(f"  VBF block {i} @0x{stock['blocks'][i][0]:08X} byte-identical: {same}")
        ok &= same
    ts, tm = bytearray(stock["tail"]), bytearray(mod["tail"])
    bn = ts.rindex(b"BootNfo\x00")
    ts[bn + 0x24:bn + 0x28] = tm[bn + 0x24:bn + 0x28] = b"\0\0\0\0"
    log(f"  block0 0x100-B tail identical except BootNfo CRC: {ts == tm}")
    ok &= ts == tm
    log(f"  entry 0x{mod['entry']:08X} == stock 0x{stock['entry']:08X}: {mod['entry'] == stock['entry']}")
    ok &= mod["entry"] == stock["entry"]
    n = len(stock["secs"])
    diffs = []
    for i, ((a, d), (a2, d2)) in enumerate(zip(stock["secs"], mod["secs"][:n])):
        if a != a2 or len(d) != len(d2):
            log(f"  section {i} header changed!")
            ok = False
            continue
        for k in range(0, len(d), 4):
            if d[k:k + 4] != d2[k:k + 4]:
                diffs.append((a + k, struct.unpack_from("<I", d, k)[0], struct.unpack_from("<I", d2, k)[0]))
    want = {va for va in HOOK_SITES}
    got = {va for va, _, _ in diffs}
    log(f"  differing words in the {n} stock sections: {len(diffs)}")
    for va, o, nw in diffs:
        log(f"    0x{va:08X}: 0x{o:08X} -> 0x{nw:08X}")
    ok &= got == want and len(diffs) == 3
    extra = mod["secs"][n:]
    log(f"  added sections: {len(extra)}")
    exp = {(a, d) for _, a, d in elf_secs}
    for a, d in extra:
        inside = CAVE_LO <= a and a + len(d) <= CAVE_HI
        log(f"    0x{a:08X}..0x{a + len(d) - 1:08X} ({len(d)} B) in cave: {inside}, == ELF: {(a, d) in exp}")
        ok &= inside and (a, d) in exp
    ok &= len(extra) == len(elf_secs)
    return ok


def elf_load_sections(path: pathlib.Path):
    blob = path.read_bytes()
    e_shoff = struct.unpack_from("<I", blob, 32)[0]
    esz, enum, estr = struct.unpack_from("<HHH", blob, 46)
    so, _ = struct.unpack_from("<II", blob, e_shoff + estr * esz + 16)
    out = []
    for i in range(enum):
        nm, typ, flg, addr, off, sz = struct.unpack_from("<6I", blob, e_shoff + i * esz)
        name = blob[so + nm:blob.index(b"\0", so + nm)].decode()
        if flg & 2 and sz:
            out.append((name, addr, blob[off:off + sz], typ, flg))
    return out


# ---------------------------------------------------------------- static code checks
def static_checks(dis_text: str, elf_secs) -> bool:
    ok = True
    for name, addr, data, typ, flg in elf_secs:
        w = bool(flg & 1)
        log(f"  ELF section {name:12s} 0x{addr:08X} {len(data):5d} B type={typ} write={w}")
        if typ != 1 or w or not (CAVE_LO <= addr and addr + len(data) <= CAVE_HI):
            log("    -> VIOLATION (must be read-only PROGBITS inside the cave)")
            ok = False
    calls = re.findall(r"CALLP?\S*\s+(0x[0-9a-f]+|\w+)", dis_text)
    bad_ops = re.findall(r"\b(SPLOOP\w*|DINT|RINT|MVC|IDLE|SWE|SWENR)\b", dis_text)
    b14 = re.findall(r"\*\+?B14|B14\[", dis_text)
    abs_tgts = sorted(set(int(x, 16) for x in re.findall(r"MVKH\.\S+\s+0x(8[0-9a-f]{7})", dis_text)))
    log(f"  CALLP instructions in cave: {calls}")
    log(f"  forbidden ops (SPLOOP/DINT/RINT/MVC/IDLE/SWE): {bad_ops or 'none'}")
    log(f"  B14 (DP) relative accesses: {b14 or 'none'}")
    log(f"  MVKH high halves of absolute addresses: {[hex(x) for x in abs_tgts]}")
    ok &= not calls and not bad_ops and not b14
    # stock table/ts/aux, own DDR buffers, v_ego mirror, publisher, BCACHE, own .const (read-only)
    allowed_hi = {0x80800000, 0x80C80000, 0x80A50000, 0x811B0000, 0x81210000, 0x81300000}
    extra = [x for x in abs_tgts if x not in allowed_hi]
    if extra:
        log(f"  unexpected absolute address bases: {[hex(x) for x in extra]}")
        ok = False
    return ok


def main() -> int:
    (LANE / "build").mkdir(exist_ok=True)
    (LANE / "out").mkdir(exist_ok=True)
    (LANE / "logs").mkdir(exist_ok=True)
    sha = hashlib.sha256(STOCK_VBF.read_bytes()).hexdigest()
    log(f"stock VBF {STOCK_VBF.name} sha256 {sha} -> {'OK' if sha == STOCK_SHA else 'MISMATCH'}")
    if sha != STOCK_SHA:
        return 1

    log("\n== 1. cl6x build ==")
    b = LANE / "build"
    out = run([TI / "bin" / "cl6x", *CL6X_FLAGS, "-k", f"--include_path={TI / 'include'}",
               f"--include_path={LANE / 'src'}", f"--obj_directory={b}", f"--asm_directory={b}",
               LANE / "src" / "tpf_dsp.c", "-z", LANE / "src" / "tpf_dsp.cmd",
               "-o", b / "tpf_dsp.out", "-m", b / "tpf_dsp.map"], cwd=b)
    warn = [l for l in out.splitlines() if "warning" in l.lower() and "entry-point" not in l]
    log(f"  cl6x warnings (excluding expected entry-point note): {warn or 'none'}")
    dis = run([TI / "bin" / "dis6x", b / "tpf_dsp.out"])
    (b / "tpf_dsp.dis").write_text(dis, encoding="utf-8")
    elf = elf_load_sections(b / "tpf_dsp.out")
    entry = struct.unpack_from("<I", (b / "tpf_dsp.out").read_bytes(), 24)[0]
    log(f"  ELF entry 0x{entry:08X} (expect 0x{HOOK_ENTRY:08X}): {entry == HOOK_ENTRY}")
    cave_bin = bytearray(max(a + len(d) for _, a, d, _, _ in elf) - CAVE_LO)
    for _, a, d, _, _ in elf:
        cave_bin[a - CAVE_LO:a - CAVE_LO + len(d)] = d
    (LANE / "out" / "tpf_cave_0x81300000.bin").write_bytes(bytes(cave_bin))
    log(f"  cave image out/tpf_cave_0x81300000.bin: {len(cave_bin)} B, sha256 "
        f"{hashlib.sha256(cave_bin).hexdigest()}")
    if not (static_checks(dis, elf) and entry == HOOK_ENTRY and not warn):
        log("STATIC CHECKS FAILED")
        return 1

    log("\n== 2. host DLL (gcc -Wall -Wextra -Werror) ==")
    run(["gcc", "-Wall", "-Wextra", "-Werror", "-O2", "-std=c99", "-shared", "-o",
         LANE / "host" / "tpf_host.dll", LANE / "host" / "tpf_host_shim.c"])
    log("  OK")

    log("\n== 3. hook words ==")
    stock = parse_vbf(STOCK_VBF)
    s9 = next((a, d) for a, d in stock["secs"] if a == 0x81110220)
    patches = []
    for va, sw in HOOK_SITES.items():
        actual = struct.unpack_from("<I", s9[1], va - s9[0])[0]
        tgt = callp_decode(actual, va)
        new = callp_encode(HOOK_ENTRY, va, actual)
        back = callp_decode(new, va)
        log(f"  0x{va:08X}: stock 0x{actual:08X} (== expected 0x{sw:08X}: {actual == sw}) -> CALLP 0x{tgt:08X}"
            f" | new 0x{new:08X} -> CALLP 0x{back:08X} | p-bit kept: {(new & 1) == (actual & 1)}")
        if actual != sw or tgt != PUBLISHER or back != HOOK_ENTRY or (new & 1) != (actual & 1):
            return 1
        patches.append(f"0x{va:08X}:0x{sw:08X}:0x{new:08X}")

    log("\n== 4. builder selftest / build / verify ==")
    st = run([sys.executable, "-B", BUILDER, "selftest"])
    (LANE / "logs" / "builder_selftest.txt").write_text(st, encoding="utf-8")
    log("  selftest: " + ("PASS" if "FAIL" not in st.upper() else "FAIL") + " (logs/builder_selftest.txt)")
    cmd = [sys.executable, "-B", BUILDER, "build", "--out", OUT_VBF, "--add-elf", b / "tpf_dsp.out",
           "--expect-entry", f"0x{HOOK_ENTRY:08X}", "--dis6x-log", LANE / "logs" / "builder_dis6x.txt"]
    for p in patches:
        cmd += ["--patch-word", p]
    bo = run(cmd)
    (LANE / "logs" / "builder_build.txt").write_text(bo, encoding="utf-8")
    log("  build: OK (logs/builder_build.txt)")
    vo = run([sys.executable, "-B", BUILDER, "verify", OUT_VBF, "--dis6x-addrs",
              ",".join(f"0x{v:08X}" for v in HOOK_SITES), "--dis6x-secs", f"0x{HOOK_ENTRY:08X}"])
    (LANE / "logs" / "builder_verify.txt").write_text(vo, encoding="utf-8")
    log("  verify: OK (logs/builder_verify.txt)")
    for va in HOOK_SITES:
        m = re.search(rf"{va:08x}\s+[0-9a-f]{{8}}\s+(?:\|\|)?\s*CALLP\.S2\s+0x([0-9a-f]+),B3", vo)
        log(f"  dis6x read-back 0x{va:08X}: CALLP.S2 0x{m.group(1) if m else '??'},B3")
        if not m or int(m.group(1), 16) != HOOK_ENTRY:
            return 1

    log("\n== 5. independent stock-vs-mod diff ==")
    mod = parse_vbf(OUT_VBF)
    dok = independent_diff(stock, mod, [(n, a, d) for n, a, d, _, _ in elf])
    msha = hashlib.sha256(mod["raw"]).hexdigest()
    log(f"  mod VBF size {len(mod['raw'])} (stock {len(stock['raw'])}), sha256 {msha}")
    log(f"  crc_comp (UDS 22 FD22 word 2 after flash) 0x{mod['crc_c']:08X} (stock 0x{stock['crc_c']:08X}); "
        f"crc_uncomp 0x{mod['crc_u']:08X}; comp_len {mod['clen']} (stock {stock['clen']})")
    if not dok:
        log("DIFF CHECK FAILED")
        return 1

    log("\n== 6. model tests + mutation tests ==")
    for script in ("run_tests.py", "mutation_check.py"):
        r = subprocess.run([sys.executable, "-B", str(LANE / "model" / script)], capture_output=True, text=True)
        last = (r.stdout.strip().splitlines() or ["?"])[-1]
        log(f"  {script}: rc={r.returncode} {last}")
        if r.returncode:
            log(r.stdout[-3000:] + r.stderr[-3000:])
            return 1
    log("\nLANE3 BUILD: ALL CHECKS PASS")
    return 0


if __name__ == "__main__":
    rc = main()
    (LANE / "logs" / "build_log.txt").write_text("\n".join(LOG) + "\n", encoding="utf-8")
    sys.exit(rc)
