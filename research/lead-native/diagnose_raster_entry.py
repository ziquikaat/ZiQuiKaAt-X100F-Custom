#!/usr/bin/env python3
"""Lead-owned read-only raster diagnostic for X100F 2.12 Owner Full.
Not a stock caller replay, not a firmware build, not a hardware test.
Isolates correct native descriptor ordering and records actual branch/write
evidence for A with zero/nonzero output prefill. No recipe sweep.
"""
import argparse
import collections
import hashlib
import json
import struct
from pathlib import Path
from unicorn import *
from unicorn.arm_const import *

IMAGE_SHA = "bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358"
LATIN_SHA = "66e609053533fb297898fbcc85214cc789fbc07d40da2fd3cfeac75b466ca60b"
SP, SENT = 0x3000F000, 0x40000000
BUF, TEXT = 0x30008000, 0x30009000
DESC, DST = BUF + 0x500, 0x31001000
RASTER, LOWER = 0x25DB90C, 0x25DBDF8
KEYS = {RASTER, 0x25DB978, 0x25DB9C8, 0x25DB9D0, 0x25DB9D8,
        0x25DB9E0, 0x25DB9E8, 0x25DB9EC, 0x25DB9F0, 0x25DBA90, LOWER}
REGS = [UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3,
        UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_R7,
        UC_ARM_REG_R8, UC_ARM_REG_R9, UC_ARM_REG_R10, UC_ARM_REG_R11,
        UC_ARM_REG_R12, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC,
        UC_ARM_REG_CPSR]
NAMES = [f"r{i}" for i in range(13)] + ["sp", "lr", "pc", "cpsr"]

def sha(data):
    return hashlib.sha256(data).hexdigest()

def u32(data):
    return struct.unpack("<I", data)[0]

def hx(x):
    return f"0x{x:08x}"

def regs(uc):
    return dict(zip(NAMES, (hx(uc.reg_read(r)) for r in REGS)))

def state(uc, addr, n):
    try:
        return bytes(uc.mem_read(addr, n)).hex()
    except UcError:
        return None

def call(uc, start, args, sp=SP, limit=5_000_000):
    for r, x in zip(REGS[:4], args):
        uc.reg_write(r, x)
    uc.reg_write(UC_ARM_REG_SP, sp)
    uc.reg_write(UC_ARM_REG_LR, SENT)
    uc.emu_start(start, SENT, count=limit)
    assert uc.reg_read(UC_ARM_REG_PC) == SENT, (hex(start), regs(uc))
    assert uc.reg_read(UC_ARM_REG_SP) == sp, (hex(start), regs(uc))
    return uc.reg_read(UC_ARM_REG_R0)

def prepare(img, latin):
    uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    # Prior accepted host-only fixture. These allocations are NOT proposals
    # for camera RAM ownership or image placement.
    for start, size in [(0, 0x3000000), (0x31FE000, 0x100000),
                        (0x30000000, 0x10000), (0x31000000, 0x20000)]:
        uc.mem_map(start, size)
    uc.mem_write(0, img[:0x3000000])
    uc.mem_write(0x790000, latin)
    uc.mem_write(0x1081A48, b"\x05")
    uc.reg_write(UC_ARM_REG_SP, SP)
    uc.emu_start(0x58CCC, 0x58CEC, count=20)
    uc.emu_start(0x59228, 0x59230, count=10)
    assert call(uc, 0x25DBB9C, [5]) == 1
    handle = u32(uc.mem_read(0x20BACC4, 4))
    assert handle != 0
    uc.mem_write(BUF, b"A\0")
    uc.mem_write(TEXT, b"\xEE" * 256)
    assert call(uc, 0x25D50D4, [BUF, TEXT]) == 1
    assert bytes(uc.mem_read(TEXT, 4)) == bytes.fromhex("41e10000")
    result = BUF + 0x400
    uc.mem_write(result, b"\xee" * 16)
    msp = SP - 0x40
    uc.mem_write(msp, struct.pack("<9I", 0, 0, 0, 0, 0, 0,
                                   result, result+2, result+4))
    assert call(uc, 0x25D5228, [0, TEXT, 36, 36], msp, 2_000_000) == 1
    al, w, h = struct.unpack("<HHH", uc.mem_read(result, 6))
    assert (w, h) == (20, 36), (al, w, h)
    return uc, handle, w, h

def static_words(img):
    # Both call sites and gate are pinned to the prior independent native audit.
    # Include a bounded window, not a claim that this is the enclosing function.
    cases = {}
    try:
        from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM
        decoder = Cs(CS_ARCH_ARM, CS_MODE_ARM)
    except ImportError:
        decoder = None
    def fmt(pc):
        raw = img[pc:pc+4]
        rec = {"pc": hx(pc), "word": hx(u32(raw))}
        if decoder:
            ins = next(decoder.disasm(raw, pc), None)
            if ins:
                rec["asm"] = ins.mnemonic + " " + ins.op_str
        return rec
    for pc, dest in [(0x25D5834, RASTER), (0x25D9950, RASTER),
                     (0x25DBA90, LOWER)]:
        word = u32(img[pc:pc+4])
        imm = word & 0xffffff
        if imm & 0x800000:
            imm -= 1 << 24
        assert word >> 24 == 0xeb and pc + 8 + 4*imm == dest
        cases[hx(pc)] = [fmt(p) for p in range(pc-0x80, pc+0x24, 4)]
    assert u32(img[0x25DB978:0x25DB97C]) == 0xe5913004   # LDR r3,[r1,#4]
    assert u32(img[0x25DB9EC:0x25DB9F0]) == 0xe5953000   # LDR r3,[r5]
    assert u32(img[0x25DB9F0:0x25DB9F4]) == 0xe1530102   # gate
    return cases

def experiment(img, latin, fill, limit):
    uc, handle, w, h = prepare(img, latin)
    cap = 4*w*h
    uc.mem_write(DST-64, b"\x5a"*64)
    uc.mem_write(DST, bytes([fill])*cap)
    uc.mem_write(DST+cap, b"\x5a"*64)
    # Exact order supported by audit: [descriptor+0] capacity bytes,
    # [descriptor+4] destination pointer; +8/+12 padding.
    uc.mem_write(DESC, struct.pack("<4I", cap, DST, 0, 0))
    uc.reg_write(UC_ARM_REG_R0, TEXT)
    uc.reg_write(UC_ARM_REG_R1, DESC)
    uc.reg_write(UC_ARM_REG_R2, 0)
    uc.reg_write(UC_ARM_REG_SP, SP)
    uc.reg_write(UC_ARM_REG_LR, SENT)
    pre = regs(uc)
    before = bytes(uc.mem_read(DST, cap))
    invalid, key_hits, branch_first = [], [], []
    branch_last = collections.deque(maxlen=128)
    last_insns = collections.deque(maxlen=64)
    write_sites, reads = {}, []
    read_total = write_total = executed = branch_total = 0
    prev_arm_branch = None
    branch_counts = collections.Counter()
    key_counts = collections.Counter()

    def on_code(uc, pc, size, _):
        nonlocal executed, prev_arm_branch, branch_total
        executed += 1
        # A32 callsite trace: branch records include actual next PC, even
        # when the conditional branch was not taken. Log compact counts
        # plus first/last events; do not pretend this decodes Thumb paths.
        raw = bytes(uc.mem_read(pc, size))
        word = u32(raw) if size == 4 else None
        if prev_arm_branch is not None:
            evt = dict(prev_arm_branch, next_pc=hx(pc))
            branch_counts[(evt["pc"], evt["next_pc"])] += 1
            branch_total += 1
            if len(branch_first) < 256:
                branch_first.append(evt)
            branch_last.append(evt)
        prev_arm_branch = None
        last_insns.append({"pc": hx(pc), "raw": raw.hex()})
        if pc in KEYS:
            key_counts[hx(pc)] += 1
            if len(key_hits) < 128:
                key_hits.append({"pc": hx(pc), "raw":raw.hex(), "regs": regs(uc),
                                 "desc": state(uc, DESC, 16),
                                 "font_handle": state(uc, 0x20BACC4, 4)})
        if word is not None and not (uc.reg_read(UC_ARM_REG_CPSR) & 0x20):
            # B/BL immediate or BX/BLX register.
            if (word & 0x0e000000) == 0x0a000000 or (
                    word & 0x0ffffff0) in (0x012fff10, 0x012fff30):
                prev_arm_branch = {"pc":hx(pc), "word":hx(word),
                                   "regs":regs(uc)}

    def bucket(addr, size):
        if DST <= addr and addr+size <= DST+cap:
            return "output"
        if addr < DST+cap+64 and addr+size > DST-64:
            return "guard_or_cross_boundary"
        if 0x30000000 <= addr and addr+size <= 0x30010000:
            return "scratch_fixture"
        if 0x31FE000 <= addr and addr+size <= 0x32FE000:
            return "font_workspace_fixture"
        return "OTHER"

    def on_write(uc, access, addr, size, value, _):
        nonlocal write_total
        write_total += 1
        pc = hx(uc.reg_read(UC_ARM_REG_PC))
        kind = bucket(addr,size)
        key = pc + ":" + kind
        x = write_sites.setdefault(key, {"count":0, "min_addr":addr,
                                          "max_end":addr+size, "samples":[]})
        x["count"] += 1
        x["min_addr"] = min(x["min_addr"], addr)
        x["max_end"] = max(x["max_end"], addr+size)
        if len(x["samples"]) < 8:
            x["samples"].append({"addr":hx(addr),"size":size,"value":hex(value)})

    def on_desc_read(uc, access, addr, size, value, _):
        nonlocal read_total
        read_total += 1
        if len(reads) < 128:
            reads.append({"pc":hx(uc.reg_read(UC_ARM_REG_PC)), "addr":hx(addr),
                          "size":size, "raw":state(uc,addr,size)})

    def on_invalid(uc, access, addr, size, value, _):
        invalid.append({"access":access,"addr":hx(addr),"size":size,
                        "value":hex(value),"regs":regs(uc)})
        return False

    uc.hook_add(UC_HOOK_CODE, on_code)
    uc.hook_add(UC_HOOK_MEM_WRITE, on_write)
    uc.hook_add(UC_HOOK_MEM_READ, on_desc_read, begin=DESC, end=DESC+15)
    uc.hook_add(UC_HOOK_MEM_INVALID, on_invalid)
    error = None
    try:
        uc.emu_start(RASTER, SENT, count=limit)
    except UcError as e:
        error = str(e)
    after = bytes(uc.mem_read(DST,cap))
    output_stores = sum(v["count"] for k,v in write_sites.items() if k.endswith(":output"))
    touched = sum(a != b for a,b in zip(before,after))
    guard = (bytes(uc.mem_read(DST-64,64)) == b"\x5a"*64 and
             bytes(uc.mem_read(DST+cap,64)) == b"\x5a"*64)
    return {
        "prefill":hex(fill), "font_handle":hx(handle), "size":[w,h],
        "descriptor": {"addr":hx(DESC),"words":[cap,hx(DST),0,0]},
        "entry":pre, "exit":regs(uc), "error":error,
        "sentinel":uc.reg_read(UC_ARM_REG_PC)==SENT,
        "balanced_sp":uc.reg_read(UC_ARM_REG_SP)==SP,
        "instructions":executed,"guard_intact":guard,
        "before_sha256":sha(before),"after_sha256":sha(after),
        "changed_bytes":touched,"output_store_events":output_stores,
        "write_event_total":write_total, "write_sites":write_sites,
        "desc_read_total":read_total,"desc_reads":reads,
        "key_counts":dict(key_counts),"key_hits":key_hits,
        "branch_event_total":branch_total,"branch_first":branch_first,
        "branch_last":list(branch_last),
        "branch_edge_counts":[{"from":a,"to":b,"count":n}
                              for (a,b),n in branch_counts.items()],
        "last_instructions":list(last_insns),"invalid_events":invalid,
        "interpretation":"No pixel-format claim. Report changed bytes and observed stores separately.",
    }

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--image", required=True, type=Path)
    p.add_argument("--dat", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--limit",type=int,default=5_000_000)
    a = p.parse_args()
    img = a.image.read_bytes()
    dat = a.dat.read_bytes()
    latin = bytes(x ^ 0xff for x in dat[0x273025C:0x277025C])
    assert sha(img)==IMAGE_SHA
    assert sha(latin)==LATIN_SHA and latin.startswith(b"FDL Font")
    assert img[0x6F0000:0x6F0008]==b"FDL Font"
    report={"scope":"HOST_DIAGNOSTIC_ONLY; not raster qualification or stock caller replay",
            "hashes":{"image":sha(img),"dat":sha(dat),"latin":sha(latin)},
            "static_caller_windows":static_words(img),
            "control":[experiment(img,latin,fill,a.limit) for fill in (0,0xa5)]}
    a.out.write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps([{"prefill":x["prefill"],"sentinel":x["sentinel"],
                       "exit":x["exit"],"writes":x["output_store_events"],
                       "changed_bytes":x["changed_bytes"],"guard":x["guard_intact"],
                       "key_counts":x["key_counts"],"error":x["error"]}
                      for x in report["control"]],indent=2))

if __name__ == "__main__":
    main()
