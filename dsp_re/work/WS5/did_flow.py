"""Direct-control-flow audit of stock ReadDataByIdentifier handlers.

Input host.lst is produced by PSMC/analysis/m32r_disasm.py. This is a
word-level listing audit and leaves indirect jumps/calls unresolved.
"""
import re
import struct
from collections import deque
from pathlib import Path
import host_scan as host

word_line = re.compile(r"^0x([\dA-F]+)\s+(?:[\da-f]{2} ){3}[\da-f]{2}\s+(.+)$")
target_pattern = re.compile(r"0x([\dA-F]{8})$")
stop_ops = {"jmp", "rte", "trap", ".word"}
conditional = {"bc", "bnc", "beq", "bne", "beqz", "bnez", "bgez", "bgtz", "blez", "bltz"}
watched_targets = {
    0xB195C, 0xB1A40, 0xB1C7C, 0x3A948, 0x44388, 0xA5B94, 0xACB14,
    0x3AE20, 0x7B358, 0x12898, 0xA83D0,
}
watched_ram = re.compile(r"#0x(?:82D0[4-9A-C][\dA-F]|82A4[6-9A][\dA-F]|80998[\dA-F]|8099AC|82C12[458]|8193F0)\b")

def load_instructions():
    code = {}
    listing = Path(__file__).with_name("host.lst")
    for line in listing.read_text(encoding="ascii").splitlines():
        match = word_line.fullmatch(line)
        if match:
            code[int(match[1], 16)] = re.split(r" -> | \|\| ", match[2])
    return code

def trace(code, entry):
    queue = deque([entry])
    previous = {entry: None}
    indirect = set()
    hits = {}
    while queue:
        address = queue.popleft()
        if address not in code or not 0x10228 <= address < 0xD4500:
            continue
        insns = code[address]
        go_next = True
        for insn in insns:
            op = insn.split(maxsplit=1)[0].split(".")[0]
            target = target_pattern.search(insn)
            if address in watched_targets or watched_ram.search(insn):
                hits[address] = insn
            if op == "jl":
                indirect.add(address)
            if op in stop_ops and op != ".word":
                go_next = False
                if op == "jmp" and insn != "jmp lr":
                    indirect.add(address)
            if op == "bra" or op == "bl" or op in conditional:
                if target:
                    destination = int(target[1], 16)
                    if destination not in previous:
                        previous[destination] = address
                        queue.append(destination)
                if op == "bra":
                    go_next = False
        if go_next and address + 4 not in previous:
            previous[address + 4] = address
            queue.append(address + 4)
    return len(previous), indirect, hits

if __name__ == "__main__":
    code = load_instructions()
    for row in range(0xDA238, 0xDA5D8, 16):
        did, _, _, _, entry = struct.unpack(">HHIII", host.read(row, 16))
        count, indirect, hits = trace(code, entry)
        out = ", ".join(f"{addr:X} {insn}" for addr, insn in sorted(hits.items()))
        print(f"{did:04X} entry {entry:05X}, {count:4} words, {len(indirect)} indirect sites" + (f" | {out}" if out else ""))
