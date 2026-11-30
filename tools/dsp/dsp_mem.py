import pathlib
import struct
import capstone

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
BIN_PATH = str(REPO_ROOT / "firmware" / "stock" / "extracted" / "F1FT-14F397-BE.dsp_inflated.bin")

class DSPImage:
    def __init__(self, path=BIN_PATH, apply_cinit=True):
        with open(path, "rb") as f:
            self.raw = f.read()
        self.entry = struct.unpack_from("<I", self.raw, 0)[0]
        self.sections = []
        pos = 4
        idx = 0
        while pos + 8 <= len(self.raw):
            sz, addr = struct.unpack_from("<II", self.raw, pos)
            if sz == 0:
                break
            pay_off = pos + 8
            pay = self.raw[pay_off:pay_off + sz]
            self.sections.append({
                "idx": idx,
                "hdr_off": pos,
                "file_off": pay_off,
                "addr": addr,
                "end": addr + sz,
                "size": sz,
                "data": pay,
            })
            pos = pay_off + ((sz + 3) & ~3)
            idx += 1

        self.l2 = bytearray(0x20000)       # 0x10800000 .. 0x10820000 (128 KB)
        self.ddr = bytearray(0x2000000)    # 0x80000000 .. 0x82000000 (32 MB)

        for s in self.sections:
            self.write_bytes(s["addr"], s["data"])

        self.cinit_records = []
        sec10 = self.sections[10]["data"]
        p = 0
        while p + 4 <= len(sec10):
            rsz = struct.unpack_from("<I", sec10, p)[0]
            if rsz == 0:
                break
            raddr = struct.unpack_from("<I", sec10, p + 4)[0]
            rdata = sec10[p+8:p+8+rsz]
            self.cinit_records.append((raddr, rsz, rdata))
            if apply_cinit:
                self.write_bytes(raddr, rdata)
            p += 8 + ((rsz + 7) & ~7)

        self.md = capstone.Cs(capstone.CS_ARCH_TMS320C64X, capstone.CS_MODE_LITTLE_ENDIAN)
        self.md.detail = True

    def write_bytes(self, addr, data):
        if 0x10800000 <= addr and addr + len(data) <= 0x10820000:
            off = addr - 0x10800000
            self.l2[off:off+len(data)] = data
        elif 0x80000000 <= addr and addr + len(data) <= 0x82000000:
            off = addr - 0x80000000
            self.ddr[off:off+len(data)] = data
        else:
            raise ValueError(f"Address out of mapped range: 0x{addr:08X} len=0x{len(data):X}")

    def read_bytes(self, addr, n):
        if 0x10800000 <= addr and addr + n <= 0x10820000:
            off = addr - 0x10800000
            return bytes(self.l2[off:off+n])
        elif 0x80000000 <= addr and addr + n <= 0x82000000:
            off = addr - 0x80000000
            return bytes(self.ddr[off:off+n])
        return None

    def u32(self, addr):
        b = self.read_bytes(addr, 4)
        return struct.unpack("<I", b)[0] if b else None

    def s32(self, addr):
        b = self.read_bytes(addr, 4)
        return struct.unpack("<i", b)[0] if b else None

    def u16(self, addr):
        b = self.read_bytes(addr, 2)
        return struct.unpack("<H", b)[0] if b else None

    def f32(self, addr):
        b = self.read_bytes(addr, 4)
        return struct.unpack("<f", b)[0] if b else None

    def cstr(self, addr, maxlen=160):
        b = self.read_bytes(addr, maxlen)
        if not b:
            return None
        nul = b.find(0)
        if nul != -1:
            b = b[:nul]
        if all(32 <= c < 127 or c in (9, 10, 13) for c in b) and len(b) > 0:
            return b.decode("ascii")
        return None

    def find_str(self, needle):
        if isinstance(needle, str):
            needle = needle.encode("ascii")
        res = []
        for base, buf in [(0x80000000, self.ddr), (0x10800000, self.l2)]:
            start = 0
            while True:
                idx = buf.find(needle, start)
                if idx == -1:
                    break
                res.append(base + idx)
                start = idx + 1
        return res

    def decode_compact16(self, hw, hdr, addr):
        """Partial C64x+ compact 16-bit decoder covering common control/stack/load/store/ALU ops."""
        rs = (hdr >> 19) & 1
        dsz = (hdr >> 16) & 7
        br = (hdr >> 15) & 1
        sat = (hdr >> 14) & 1
        s = (hw >> 1) & 1
        sd = "B" if s else "A"
        base = 16 if rs else 0
        # Common exact/mask patterns (SPRU732J):
        if hw == 0x0000:
            return "NOP"
        if (hw & 0x1FFF) == 0x0C6E:
            n = ((hw >> 13) & 7) + 1
            return f"NOP {n}"
        if (hw & 0x1FFF) == 0x0C66:
            n = ((hw >> 13) & 7) + 1
            return f"NOP {n}"
        # Sbs7 / Sbu8 / Sbs7c / Sbu8c / Sb3:
        # Sb3 / Sbnop (B/BNOP reg): bits[6:2] = 11011 (0x6C) or 0x6E
        if (hw & 0x007D) == 0x006D: # bit0=1, bits[6:2]=11011 -> Sbs7 / B reg?
            reg = ((hw >> 7) & 7) + base
            return f"B.S{1+s} {sd}{reg} (c16=0x{hw:04X})"
        if hw == 0x006F:
            return "B.S2 B0"
        if hw == 0x006D:
            return "B.S1 A0"
        if (hw & 0x0FFF) == 0x0362:
            return f"B.S2 (0x{hw:04X})"
        # Check BNOP B3, uconst3 (S3i / return!): in C64x+ compact:
        # S3i: bits[6:0] = 0110011 (0x33) or S2sh / Sx1b (B.S2 B3 / BNOP.S2 B3, n)
        # In SPRU732J: Scs / Sx1b: bits [12:0] == 0_0000_0110_1111? No, B3 return is Sx1b!
        # Let's check: Sx1b = bits[15:13]=uconst3(nop), bits[12:7]=000110? Let's keep raw hex visible too.
        return f"c16(0x{hw:04X})"

    def disasm_range(self, start, end, show_raw=True, dp=0x80A569C0):
        """Disassemble C64x+ range with correct FP header bits [27:21] layout and CALLP annotation."""
        lines = []
        addr = start & ~3
        # Track recent MVK/MVKH per register for inline address annotations
        reg_lo = {}
        reg_hi = {}
        while addr < end:
            fp_base = addr & ~0x1F
            fp_hdr = self.u32(fp_base + 28)
            is_compact_fp = ((fp_hdr & 0xF0000000) == 0xE0000000)
            layout = (fp_hdr >> 21) & 0x7F if is_compact_fp else 0
            pbits = (fp_hdr & 0x3FFF) if is_compact_fp else 0

            if is_compact_fp and addr == fp_base + 28:
                prot = (fp_hdr >> 20) & 1
                rs = (fp_hdr >> 19) & 1
                dsz = (fp_hdr >> 16) & 7
                br = (fp_hdr >> 15) & 1
                sat = (fp_hdr >> 14) & 1
                lines.append(f"  0x{addr:08X}: {fp_hdr:08X}  ; [FP_HDR layout=0b{layout:07b} rs={rs} dsz={dsz} br={br} sat={sat} p=0x{pbits:04X}]")
                addr += 4
                continue

            slot = (addr - fp_base) // 4
            if is_compact_fp and ((layout >> slot) & 1):
                w = self.u32(addr)
                lo = w & 0xFFFF
                hi = (w >> 16) & 0xFFFF
                p0 = "||" if ((pbits >> (2*slot)) & 1) else "  "
                p1 = "||" if ((pbits >> (2*slot + 1)) & 1) else "  "
                d0 = self.decode_compact16(lo, fp_hdr, addr)
                d1 = self.decode_compact16(hi, fp_hdr, addr + 2)
                lines.append(f"  0x{addr:08X}: {w:08X}  {p0} {d0:24s} ; {p1} {d1}")
                addr += 4
                continue

            w = self.u32(addr)
            pbit = "||" if (w & 1) else "  "
            # Check CALLP .S2 disp21, B3: bits[31:28]==1 and (w & 0x7E)==0x12
            if ((w >> 28) & 0xF) == 1 and (w & 0x7E) == 0x12:
                disp21 = (w >> 7) & 0x1FFFFF
                if disp21 & 0x100000:
                    disp21 -= 0x200000
                target = (fp_base + disp21 * 4) & 0xFFFFFFFF
                raw_s = f"{w:08X} " if show_raw else ""
                lines.append(f"  0x{addr:08X}: {raw_s}{pbit} {'CALLP.S2':12s} 0x{target:08X}, b3")
                addr += 4
                continue

            b = struct.pack("<I", w)
            insns = list(self.md.disasm(b, addr))
            note = ""
            # Check MVK / MVKH for 32-bit constant reconstruction
            if (w & 0x7C) == 0x28: # MVK/MVKL .S
                reg = f"{'B' if ((w>>1)&1) else 'A'}{(w>>23)&0x1F}"
                reg_lo[reg] = (w >> 7) & 0xFFFF
                if reg in reg_hi:
                    val = (reg_hi[reg] << 16) | reg_lo[reg]
                    s = self.cstr(val) if (0x81000000 <= val < 0x81110207) else None
                    note = f"  ; {reg}=0x{val:08X}" + (f' "{s[:48]}"' if s else "")
            elif (w & 0x7C) == 0x68: # MVKH .S
                reg = f"{'B' if ((w>>1)&1) else 'A'}{(w>>23)&0x1F}"
                reg_hi[reg] = (w >> 7) & 0xFFFF
                if reg in reg_lo:
                    val = (reg_hi[reg] << 16) | reg_lo[reg]
                    s = self.cstr(val) if (0x81000000 <= val < 0x81110207) else None
                    note = f"  ; {reg}=0x{val:08X}" + (f' "{s[:48]}"' if s else "")

            if insns:
                i = insns[0]
                op_s = i.op_str
                # Annotate B14 DP-relative accesses
                if "*+b14[" in op_s:
                    try:
                        off_s = op_s.split("*+b14[")[1].split("]")[0]
                        idx_v = int(off_s, 0)
                        scale = 4 if any(x in i.mnemonic for x in ("ldw", "stw")) else (2 if any(x in i.mnemonic for x in ("ldh", "sth")) else (8 if any(x in i.mnemonic for x in ("lddw", "stdw")) else 1))
                        ea = dp + idx_v * scale
                        note += f"  ; [0x{ea:08X}]"
                        v32 = self.u32(ea)
                        if v32 is not None and scale == 4:
                            note += f" (init=0x{v32:08X})"
                    except Exception:
                        pass
                raw_s = f"{w:08X} " if show_raw else ""
                lines.append(f"  0x{addr:08X}: {raw_s}{pbit} {i.mnemonic:12s} {op_s}{note}")
            else:
                lines.append(f"  0x{addr:08X}: {w:08X} {pbit} .word 0x{w:08X}")
            addr += 4
        return "\n".join(lines)

    def find_mvk_mvkh_refs(self, target_addr, search_ranges=None):
        lo16 = target_addr & 0xFFFF
        hi16 = (target_addr >> 16) & 0xFFFF
        if search_ranges is None:
            search_ranges = [
                (0x10804A00, 0x10807800),
                (0x81110220, 0x81201040),
                (0x81217A80, 0x81220820),
            ]
        hits = []
        for s_start, s_end in search_ranges:
            blob = self.read_bytes(s_start, s_end - s_start)
            n = len(blob) // 4
            words = struct.unpack(f"<{n}I", blob)
            for i, w in enumerate(words):
                if (w & 0x7C) == 0x68 and ((w >> 7) & 0xFFFF) == hi16:
                    reg = ((w >> 23) & 0x1F) | (((w >> 1) & 1) << 5)
                    j0 = max(0, i - 16)
                    j1 = min(n, i + 16)
                    for j in range(j0, j1):
                        wj = words[j]
                        if (wj & 0x7C) == 0x28 and ((wj >> 7) & 0xFFFF) == lo16:
                            regj = ((wj >> 23) & 0x1F) | (((wj >> 1) & 1) << 5)
                            if regj == reg:
                                hits.append((s_start + i*4, s_start + j*4, f"{'B' if reg>=32 else 'A'}{reg&31}"))
                                break
        return hits

    def find_u32_refs(self, target_addr):
        pat = struct.pack("<I", target_addr)
        hits = []
        for base, buf in [(0x80000000, self.ddr), (0x10800000, self.l2)]:
            pos = 0
            while True:
                idx = buf.find(pat, pos)
                if idx == -1:
                    break
                if (idx & 3) == 0:
                    hits.append(base + idx)
                pos = idx + 1
        return hits

    def find_callp_refs(self, target_addr, search_ranges=None):
        """Find CALLP / B disp21 calls targeting target_addr."""
        if search_ranges is None:
            search_ranges = [
                (0x10804A00, 0x10807800),
                (0x81110220, 0x81201040),
                (0x81217A80, 0x81220820),
            ]
        hits = []
        for s_start, s_end in search_ranges:
            blob = self.read_bytes(s_start, s_end - s_start)
            n = len(blob) // 4
            words = struct.unpack(f"<{n}I", blob)
            for i, w in enumerate(words):
                # Check B or CALLP: (w & 0x7C) == 0x10 and creg in (0, 1)
                if (w & 0x7C) == 0x10 and ((w >> 28) & 0xF) in (0, 1):
                    addr = s_start + i * 4
                    fp_base = addr & ~0x1F
                    # skip if slot is compact16
                    fp_hdr = words[((fp_base - s_start)//4) + 7] if (fp_base + 28 < s_end and fp_base >= s_start) else 0
                    if (fp_hdr & 0xF0000000) == 0xE0000000:
                        slot = (addr - fp_base) // 4
                        if slot == 7 or ((fp_hdr >> (21 + slot)) & 1):
                            continue
                    disp21 = (w >> 7) & 0x1FFFFF
                    if disp21 & 0x100000:
                        disp21 -= 0x200000
                    tgt = (fp_base + disp21 * 4) & 0xFFFFFFFF
                    if tgt == target_addr:
                        kind = "CALLP" if ((w >> 28) & 0xF) == 1 else "B"
                        hits.append((addr, kind))
        return hits
