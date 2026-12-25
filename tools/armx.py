#!/usr/bin/env python3
"""Disassemble ELF executable sections (thumb or arm), find PC-relative literal loads,
resolve them to strings/values, print xrefs."""
import sys
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_ARM
from capstone.arm import ARM_OP_MEM, ARM_OP_IMM, ARM_REG_PC
from elftools.elf.elffile import ELFFile

def main(path, mode="thumb"):
    f = open(path, "rb"); elf = ELFFile(f)
    segs = []
    for seg in elf.iter_segments():
        if seg["p_type"] == "PT_LOAD":
            segs.append((seg["p_vaddr"], seg["p_filesz"], seg.data()))
    def read(addr, n):
        for va, sz, data in segs:
            if va <= addr < va + sz:
                o = addr - va
                return data[o:o+n]
        return b""
    def cstr(addr, maxn=160):
        b = read(addr, maxn)
        e = b.find(b"\0")
        if e < 0: e = len(b)
        s = b[:e]
        if len(s) >= 3 and all(32 <= c < 127 or c in (9,10,13) for c in s):
            return s.decode("ascii", "replace")
        return None
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB if mode == "thumb" else CS_MODE_ARM)
    md.detail = True
    md.skipdata = True
    for sec in elf.iter_sections():
        if not (sec["sh_flags"] & 4) or sec["sh_type"] != "SHT_PROGBITS":
            continue
        va = sec["sh_addr"]; data = sec.data()
        print(f"== {sec.name} @ {va:#x} size {len(data):#x} mode={mode}")
        n = 0
        for ins in md.disasm(data, va):
            n += 1
            if ins.id == 0:
                continue
            for op in ins.operands:
                if op.type == ARM_OP_MEM and op.mem.base == ARM_REG_PC:
                    target = ((ins.address + 4) & ~3) + op.mem.disp
                    if mode == "arm":
                        target = ins.address + 8 + op.mem.disp
                    val = read(target, 4)
                    s = cstr(target)
                    if s and len(s) >= 2:
                        print(f"  {ins.address:06x}: {ins.mnemonic} {ins.op_str}  -> @{target:#x} \"{s}\"")
                    else:
                        print(f"  {ins.address:06x}: {ins.mnemonic} {ins.op_str}  -> @{target:#x} = {val.hex()}")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "thumb")
