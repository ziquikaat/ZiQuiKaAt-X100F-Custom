#!/usr/bin/env python3
"""FN3 slot dispatch host proof. Fixtures: gate/getter/147515C/14AD934, cand2 byte. Lab stub != resident; endpoint non-rendering."""
import hashlib, json, struct, sys
from pathlib import Path
sys.path.insert(0, str(Path.home()/"workspace/fujios-fj086/deps"))
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import *
IMG = Path.home()/"workspace/private-inputs/fujios-fj062-owner-full/sd/ffboot.bin"
raw = IMG.read_bytes(); assert hashlib.sha256(raw).hexdigest() == \
 "bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358"
W = lambda a: struct.unpack_from("<I", raw, a)[0]
RES, GATE, GETTER, MAPPER, POST = 0x1477d28, 0x145ddf8, 0xb510b8, 0x14ad610, 0x14a93c4
BYTE, LAB, SENT = 0x11a8e84, 0x2400000, 0x40000000
MARK = LAB + 0x100
def bl_tgt(a, w):
    if w >> 24 != 0xeb: return None
    i = w & 0xffffff;  return a + 8 + (i - 0x1000000 if i & 0x800000 else i) * 4
def branch(cond, link, pc, tgt):
    return (cond << 28) | (0x0b000000 if link else 0x0a000000) | (((tgt - pc - 8)//4) & 0xffffff)
callers = []
for a in range(0, len(raw)-3, 4):
    if bl_tgt(a, W(a)) == RES:
        p = W(a-4); slot = (p & 0xff) if p >> 12 == 0xe3a00 else \
            (((p >> 16) & 0xf) << 12 | (p & 0xfff)) if p >> 12 == 0xe3000 else None
        callers.append({"site": hex(a), "slot_imm": slot})
slot4 = [c["site"] for c in callers if c["slot_imm"] == 4]
assert slot4 == ["0x13d5630", "0x13d6e7c"], slot4
mapper_callers = [hex(a) for a in range(0, len(raw)-3, 4) if bl_tgt(a, W(a)) == MAPPER]
stub = [0xe92d4010,0xe1a04000,0xe3500004,None,0xe3083e84,0xe340311a,0xe5d30000,
        0xe3500002,None,None,0xe3500009,None,0xe3003100,0xe3403240,0xe3a02001,
        0xe5832000,0xe3a00003,0xe8bd8010,0xe1a00004,0xe8bd4010,None]
stock = LAB + 18*4
for i in (3, 8, 11): stub[i] = branch(1, 0, LAB+i*4, stock)      # bne stock
stub[9]  = branch(0xe, 1, LAB+36, 0xbedc2c)                      # bl assignment getter
stub[20] = branch(0xe, 0, LAB+80, RES)                           # b stock resolver
stub_b = struct.pack("<21I", *stub)
def run(start, gate=1, assign=9, preset=None, mux_site=None, r0=0, stops=()):
    uc = Uc(UC_ARCH_ARM, UC_MODE_ARM); uc.mem_map(0, 0x2c00000); uc.mem_write(0, raw)
    uc.mem_write(LAB, stub_b); uc.mem_write(MARK, bytes(4))
    if preset is not None: uc.mem_write(BYTE, bytes([preset]))
    if mux_site: uc.mem_write(mux_site, struct.pack("<I", branch(0xe,1,mux_site,LAB)))
    writes, hits = [], []
    def code(u, a, s, d):
        if a in (GATE, GETTER, 0x147515c, 0x14ad934):
            u.reg_write(UC_ARM_REG_R0, gate if a == GATE else assign if a == GETTER else 0)
            u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR)); hits.append(hex(a))
        elif a in stops or a == SENT: hits.append(hex(a)); u.emu_stop()
    uc.hook_add(UC_HOOK_CODE, code)
    uc.hook_add(UC_HOOK_MEM_WRITE, lambda u,ac,a,s,v,d: writes.append([hex(a),s,v]))
    sp = LAB + 0x4000; uc.reg_write(UC_ARM_REG_SP, sp-8)
    uc.mem_write(sp-8, struct.pack("<II", 0, SENT)); uc.reg_write(UC_ARM_REG_LR, SENT)
    uc.reg_write(UC_ARM_REG_R0, r0); uc.emu_start(start, SENT, count=200000)
    return {"pc": hex(uc.reg_read(UC_ARM_REG_PC)), "r0": uc.reg_read(UC_ARM_REG_R0),
            "byte": uc.mem_read(BYTE,1)[0], "marker": struct.unpack("<I",uc.mem_read(MARK,4))[0],
            "hits": hits, "writes_nonstack": [w for w in writes if int(w[0],16) < LAB or int(w[0],16) == MARK]}
R = {}
R["cand1_stock"] = run(0x13d55e8, stops=(RES,))
R["cand1_gate0"] = run(0x13d55e8, gate=0, stops=(0x13d5620, RES))  # ineligible: no resolver
R["cand2_stock"] = run(0x13d6e60, preset=2, stops=(RES,))          # byte preset: fixture
R["stock_route_0d"] = run(RES, preset=2, r0=4, stops=(POST,))
R["mux_cand1"] = run(0x13d55e8, mux_site=0x13d5630, stops=(0x13d5634, RES))
R["mux_cand2"] = run(0x13d6e60, preset=2, mux_site=0x13d6e7c, stops=(0x13d6e80, RES))
R["mux_alt_assign"] = run(0x13d55e8, assign=8, mux_site=0x13d5630, stops=(0x13d5634, RES))
for s in (2, 3, 5): R[f"mux_slot{s}"] = run(LAB, preset=2, r0=s, stops=(RES,))
assert R["cand1_stock"]["pc"] == hex(RES) and R["cand1_stock"]["r0"] == 4 and R["cand1_stock"]["byte"] == 2
assert R["cand1_gate0"]["pc"] == "0x13d5620"
assert R["cand2_stock"]["pc"] == hex(RES) and R["cand2_stock"]["r0"] == 4
assert R["stock_route_0d"]["pc"] == hex(POST) and R["stock_route_0d"]["r0"] == 0x0d
for k, cont in (("mux_cand1","0x13d5634"), ("mux_cand2","0x13d6e80")):
    assert R[k]["pc"] == cont and R[k]["r0"] == 3 and R[k]["marker"] == 1, R[k]
assert R["mux_alt_assign"]["pc"] == hex(RES) and R["mux_alt_assign"]["r0"] == 4 \
    and R["mux_alt_assign"]["marker"] == 0
for s in (2, 3, 5):
    assert R[f"mux_slot{s}"]["pc"] == hex(RES) and R[f"mux_slot{s}"]["r0"] == s \
        and R[f"mux_slot{s}"]["marker"] == 0
out = {"verdict": "FN3_SLOT_SCOPED_DISPATCH_HOST_PASS",
 "scope": "routing boundary only; non-rendering private endpoint; lab placement only",
 "image_sha256": hashlib.sha256(raw).hexdigest(),
 "resolver_callers_total": len(callers), "slot4_sites": slot4,
 "other_slot_sites": [c for c in callers if c["slot_imm"] != 4],
 "mapper_callers": mapper_callers, "stub_sha256": hashlib.sha256(stub_b).hexdigest(),
 "stub_words": [hex(x) for x in stub], "runs": R,
 "not_proven": ["physical Fn3 key", "Live View context identity of either candidate",
   "candidate-2 slot-byte producer", "renderer/viewport/framebuffer", "recipe selection",
   "resident placement", "camera/JPEG"]}
Path(__file__).with_name("fn3-slot-dispatch-results.json").write_text(json.dumps(out, indent=1)+"\n")
print(json.dumps({"verdict": out["verdict"], "slot4_sites": slot4,
  "resolver_callers": len(callers), "stock_route_r0": R["stock_route_0d"]["r0"]}, indent=1))
