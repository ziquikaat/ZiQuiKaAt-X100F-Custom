#!/usr/bin/env python3
"""FujiOS font init + 50-name metrics, host Unicorn only.

Completes the lead job relayed 2026-12-23 09:59 +07 and the SP fix relayed
10:06 +07: native font init 0x25DBB9C(5) with disjoint stack, then native
measure 0x25D5228 for a stock label, controls, and the owner's 50 recipe
names encoded by native 0x25D50D4. No firmware change, no SD/camera/flash.
Metrics only: no rendering, no viewport-fit claim.
"""
import hashlib, json, re, struct, sys
from unicorn import *
from unicorn.arm_const import *

IMG_PATH = "/home/hatch/workspace/private-inputs/fujios-fj062-owner-full/sd/ffboot.bin"
DAT_PATH = "/home/hatch/workspace/private-inputs/fujios-fj086/X100F-FIXED-ACROS-OVERLAY-TRIAL/FPUPDATE.DAT"
PACK_PATH = "/home/hatch/workspace/fujios-native-effective/FujiOS-V4/build/catalog50.zqf"
IMG_SHA = "bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358"
LATIN_SHA = "66e609053533fb297898fbcc85214cc789fbc07d40da2fd3cfeac75b466ca60b"
PACK_SHA = "9b5617e46beaff2f56cb8d5779974e48b77d79d085e4797b5e09b87cf4bea269"
SP = 0x3000F000
SENT = 0x40000000
BUF, OUT = 0x30008000, 0x30009000

img = open(IMG_PATH, "rb").read()
dat = open(DAT_PATH, "rb").read()
pack = open(PACK_PATH, "rb").read()
latin = bytes(b ^ 0xFF for b in dat[0x273025C:0x277025C])
assert hashlib.sha256(img).hexdigest() == IMG_SHA
assert hashlib.sha256(latin).hexdigest() == LATIN_SHA, "Latin bank hash"
assert latin[:8] == b"FDL Font"
assert hashlib.sha256(pack).hexdigest() == PACK_SHA
assert img[0x6F0000:0x6F0008] == b"FDL Font", "FONT_ICON bank in image section2"
names = [m.group().decode() for m in re.finditer(rb"[ -~]{4,}", pack)][1:]
assert len(names) == 50, len(names)

invalid = []
writes = {"phase": "setup", "by_region": {}, "enabled": False}

def region(a):
    for lo, hi, name in [(0, 0x2000000, "image<0x2000000"),
                         (0x2000000, 0x2100000, "ui_globals_20BA000.."),
                         (0x2100000, 0x3000000, "image_rest"),
                         (0x30000000, 0x30010000, "scratch_stack"),
                         (0x31FE000, 0x32FE000, "font_workspace")]:
        if lo <= a < hi:
            return name
    return hex(a & ~0xFFFFF)

def make_uc():
    uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)  # A32; VFP/NEON enabled via native init below
    for base, size in [(0, 0x3000000), (0x31FE000, 0x100000), (0x30000000, 0x10000)]:
        uc.mem_map(base, size)
    uc.mem_write(0, img[:0x3000000])
    uc.mem_write(0x790000, latin)               # FONT_LATIN.FDL bank 5
    uc.mem_write(0x1081A48, bytes([5]))         # cache flag, ONE byte (native LDRB)
    def hook_invalid(uc, access, address, size, value, _):
        invalid.append({"access": access, "addr": hex(address), "size": size,
                        "pc": hex(uc.reg_read(UC_ARM_REG_PC)),
                        "sp": hex(uc.reg_read(UC_ARM_REG_SP)),
                        "lr": hex(uc.reg_read(UC_ARM_REG_LR)),
                        "r11": hex(uc.reg_read(UC_ARM_REG_R11))})
        return False
    uc.hook_add(UC_HOOK_MEM_INVALID, hook_invalid)
    def hook_write(uc, access, address, size, value, _):
        if not writes["enabled"]:
            return
        k = (writes["phase"], region(address))
        writes["by_region"][str(k)] = writes["by_region"].get(str(k), 0) + 1
    uc.hook_add(UC_HOOK_MEM_WRITE, hook_write)
    # native VFP init: CPACR at 0x58CCC, FPEXC.EN at 0x59228
    uc.reg_write(UC_ARM_REG_SP, SP); uc.emu_start(0x58CCC, 0x58CEC, count=20)
    uc.reg_write(UC_ARM_REG_SP, SP); uc.emu_start(0x59228, 0x59230, count=10)
    return uc

def run_init(uc, stop_first_clear=False):
    state = {}
    if stop_first_clear:
        def hook_code(uc, address, size, _):
            if address == 0x25DBBC8 and "hit" not in state:
                state["hit"] = {
                    "r4": uc.reg_read(UC_ARM_REG_R4),
                    "r11": hex(uc.reg_read(UC_ARM_REG_R11)),
                    "saved_lr": hex(struct.unpack("<I", uc.mem_read(0x3000EFFC, 4))[0]),
                }
                uc.emu_stop()
        uc.hook_add(UC_HOOK_CODE, hook_code)
    uc.reg_write(UC_ARM_REG_R0, 5)
    uc.reg_write(UC_ARM_REG_SP, SP)
    uc.reg_write(UC_ARM_REG_LR, SENT)
    writes["enabled"] = True
    try:
        uc.emu_start(0x25DBB9C, SENT, count=5000000)
    finally:
        writes["enabled"] = False
    return state

# 1) first-clear assertion run (lead SP-fix check), then fresh full init
probe = make_uc()
writes["phase"] = "probe_first_clear"
clear = run_init(probe, stop_first_clear=True)["hit"]
assert clear == {"r4": 5, "r11": "0x3000effc", "saved_lr": "0x40000000"}, clear

uc = make_uc()
writes["phase"] = "init"
run_init(uc)
init = {"pc": hex(uc.reg_read(UC_ARM_REG_PC)), "r0": uc.reg_read(UC_ARM_REG_R0),
        "sp": hex(uc.reg_read(UC_ARM_REG_SP)),
        "handle_20BACC4": hex(struct.unpack("<I", uc.mem_read(0x20BACC4, 4))[0])}
assert init["pc"] == hex(SENT) and init["r0"] == 1 and init["sp"] == hex(SP), init
assert int(init["handle_20BACC4"], 16) != 0, init

def convert(s):
    uc.mem_write(BUF, s.encode() + b"\0")
    uc.mem_write(OUT, b"\xEE" * 256)
    uc.reg_write(UC_ARM_REG_R0, BUF); uc.reg_write(UC_ARM_REG_R1, OUT)
    uc.reg_write(UC_ARM_REG_SP, SP); uc.reg_write(UC_ARM_REG_LR, SENT)
    uc.emu_start(0x25D50D4, SENT, count=10000)
    assert uc.reg_read(UC_ARM_REG_PC) == SENT
    units = []
    for i in range(64):
        u = struct.unpack("<H", uc.mem_read(OUT + 2 * i, 2))[0]
        if u == 0:
            break
        units.append(u)
    return units

def measure(units, typ=0, style=0, d1=36, d2=36):
    """0x25D5228(type, code_units, dim1, dim2; alignment, extent, style,
    ptr1, ptr2, ptr3, alignment_out, width_out, height_out).
    Raw ASCII path 0x25D5434 sets dims 36/36, alignment/extent 0."""
    uc.mem_write(OUT, b"".join(struct.pack("<H", u) for u in units) + b"\0\0")
    uc.mem_write(BUF + 0x400, b"\xEE" * 16)
    sp = SP - 0x40
    for i, a in enumerate([0, 0, style, 0, 0, 0, BUF + 0x400, BUF + 0x402, BUF + 0x404]):
        uc.mem_write(sp + 4 * i, struct.pack("<i", a))
    uc.reg_write(UC_ARM_REG_R0, typ); uc.reg_write(UC_ARM_REG_R1, OUT)
    uc.reg_write(UC_ARM_REG_R2, d1); uc.reg_write(UC_ARM_REG_R3, d2)
    uc.reg_write(UC_ARM_REG_SP, sp); uc.reg_write(UC_ARM_REG_LR, SENT)
    writes["phase"] = "measure"; writes["enabled"] = True
    try:
        uc.emu_start(0x25D5228, SENT, count=2000000)
    finally:
        writes["enabled"] = False
    al, w, h = struct.unpack("<HHH", uc.mem_read(BUF + 0x400, 6))
    return {"return": uc.reg_read(UC_ARM_REG_R0),
            "pc": hex(uc.reg_read(UC_ARM_REG_PC)),
            "alignment": al, "width": w, "height": h}

controls = {}
for label in ["AUTO", "", "A", "AA", "i", "W", "100%", "DYNAMIC RANGE"]:
    u = convert(label)
    controls[label] = {"code_units": [hex(x) for x in u], **measure(u)}
controls["invalid_0xFFFF"] = {"code_units": ["0xffff"], **measure([0xFFFF])}
controls["mixed_valid_invalid"] = {"code_units": ["0xe141", "0xffff", "0xe141"],
                                   **measure([0xE141, 0xFFFF, 0xE141])}
assert controls["AUTO"]["width"] == 80 and controls["AUTO"]["height"] == 36
assert controls[""]["width"] == 0 and controls[""]["height"] == 0
assert controls["A"]["width"] < controls["AA"]["width"]
assert controls["invalid_0xFFFF"]["width"] == 0  # no error return; zero advance

sensitivity = {f"type{t}_style{s}": measure(convert("AUTO"), t, s)
               for t in (0, 1, 2) for s in (0, 1)}

rows = []
for i, name in enumerate(names, 1):
    u = convert(name)
    m = measure(u)
    rows.append({"index": i, "name": name, "chars": len(name),
                 "code_units": [hex(x) for x in u], **m,
                 "all_glyphs_advance": m["width"] == 20 * len(name)})
assert all(r["return"] == 1 and r["pc"] == hex(SENT) for r in rows)
assert all(r["all_glyphs_advance"] for r in rows), "a name has a zero-advance glyph"

result = {
    "verdict": "FONT_INIT_AND_50_NAME_METRICS_HOST_PASS",
    "scope": "host Unicorn only; metrics, not rendering; no viewport-fit, Live View, JPEG, SD or camera claim",
    "fixtures": {"image_sha256": IMG_SHA, "latin_bank_sha256": LATIN_SHA,
                 "latin_bank": "XOR FF DAT[0x273025C:0x277025C] -> 0x790000",
                 "icon_bank": "image[0x6F0000] FDL Font (section2)",
                 "cache_flag": "0x1081A48 = 5 (one byte, already-loaded fixture, not loader proof)",
                 "stack": hex(SP), "workspace": "0x31FE000 len 0x100000",
                 "pack_sha256": PACK_SHA, "names_source": "catalog50.zqf records in order"},
    "first_clear_assert": clear,
    "init": init,
    "measure_config": {"entry": "0x25D5228", "type": 0, "style": 0, "dims": [36, 36],
                       "alignment": 0, "extent": 0,
                       "note": "dims/alignment/extent from raw ASCII path 0x25D5434; type/style caller values not proven, sensitivity below"},
    "controls": controls,
    "auto_sensitivity": sensitivity,
    "names": rows,
    "summary": {"count": len(rows),
                "width_min": min(r["width"] for r in rows),
                "width_max": max(r["width"] for r in rows),
                "height_set": sorted({r["height"] for r in rows}),
                "advance_per_char": 20,
                "longest": max(rows, key=lambda r: r["width"])["name"]},
    "invalid_memory_events": invalid,
    "writes_by_phase_region": writes["by_region"],
}
out = sys.argv[1] if len(sys.argv) > 1 else "font-metrics-results.json"
json.dump(result, open(out, "w"), indent=1, ensure_ascii=False)
print(json.dumps({"verdict": result["verdict"], "init": init,
                  "summary": result["summary"], "invalid": invalid}, indent=1))
