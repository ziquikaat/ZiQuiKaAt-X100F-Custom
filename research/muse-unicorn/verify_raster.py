#!/usr/bin/env python3
"""FujiOS native raster 0x25DB90C, host Unicorn only.

Lead job relayed 2026-12-23 10:30 +07. The 10:30 report (return 1, canary
intact, 0 changed pixels for A/W and all 50 names) followed the lead text's
literal `25DB90C(OUT,desc,0)`, but the same text defines r0 as the native
UTF16 units pointer and descriptor[1] as bufferPtr. Passing the zeroed
output buffer as r0 makes the text an empty string, so 0 pixels is the
expected result of that call, not a raster verdict. This harness calls
25DB90C(text_units, desc{capacity, OUT, 0, 0}, 0) after measure 0x25D5228
immediately before each raster, per the lead contract.
No firmware change, no SD/camera/flash/merge.
"""
import hashlib, json, re, struct, sys
sys.path.insert(0, "/home/hatch/workspace/fujios-fj086/deps")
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
BUF, OUT = 0x30008000, 0x30009000          # scratch / code units
RASTER_BASE, RASTER_OUT = 0x31000000, 0x31001000
DESC = BUF + 0x500
FG, BG, OUTLINE = 0xFFFFFFFF, 0xFF000000, 0xFF00FF00
PREFILL = 0xEE

img = open(IMG_PATH, "rb").read()
dat = open(DAT_PATH, "rb").read()
pack = open(PACK_PATH, "rb").read()
latin = bytes(b ^ 0xFF for b in dat[0x273025C:0x277025C])
assert hashlib.sha256(img).hexdigest() == IMG_SHA
assert hashlib.sha256(latin).hexdigest() == LATIN_SHA
assert hashlib.sha256(pack).hexdigest() == PACK_SHA
names = [m.group().decode() for m in re.finditer(rb"[ -~]{4,}", pack)][1:]
assert len(names) == 50, len(names)

invalid = []
write_log = {"phase": "setup", "enabled": False, "events": []}

def make_uc():
    uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    for base, size in [(0, 0x3000000), (0x31FE000, 0x100000),
                       (0x30000000, 0x10000), (RASTER_BASE, 0x20000)]:
        uc.mem_map(base, size)
    uc.mem_write(0, img[:0x3000000])
    uc.mem_write(0x790000, latin)
    uc.mem_write(0x1081A48, bytes([5]))
    def hook_invalid(uc, access, address, size, value, _):
        invalid.append({"access": access, "addr": hex(address), "size": size,
                        "pc": hex(uc.reg_read(UC_ARM_REG_PC)),
                        "sp": hex(uc.reg_read(UC_ARM_REG_SP)),
                        "lr": hex(uc.reg_read(UC_ARM_REG_LR))})
        return False
    uc.hook_add(UC_HOOK_MEM_INVALID, hook_invalid)
    def hook_write(uc, access, address, size, value, _):
        if write_log["enabled"]:
            write_log["events"].append(
                (write_log["phase"], address, size,
                 uc.reg_read(UC_ARM_REG_PC)))
    uc.hook_add(UC_HOOK_MEM_WRITE, hook_write)
    uc.reg_write(UC_ARM_REG_SP, SP); uc.emu_start(0x58CCC, 0x58CEC, count=20)
    uc.reg_write(UC_ARM_REG_SP, SP); uc.emu_start(0x59228, 0x59230, count=10)
    return uc

uc = make_uc()
uc.reg_write(UC_ARM_REG_R0, 5)
uc.reg_write(UC_ARM_REG_SP, SP)
uc.reg_write(UC_ARM_REG_LR, SENT)
uc.emu_start(0x25DBB9C, SENT, count=5000000)
init = {"pc": hex(uc.reg_read(UC_ARM_REG_PC)), "r0": uc.reg_read(UC_ARM_REG_R0),
        "handle_20BACC4": hex(struct.unpack("<I", uc.mem_read(0x20BACC4, 4))[0])}
assert init["pc"] == hex(SENT) and init["r0"] == 1, init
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

def measure(units, colors=True):
    uc.mem_write(OUT, b"".join(struct.pack("<H", u) for u in units) + b"\0\0")
    uc.mem_write(BUF + 0x400, b"\xEE" * 16)
    sp = SP - 0x40
    # optional ptr1/2/3 -> config +0x10/+0x14/+0x18 (25D5228 25D52E8..25D5338);
    # stock caller 25D5710 forwards its own stack args there. Null ptrs leave
    # fg/bg = 0, so raster writes 0x00000000 everywhere (invisible on zero fill).
    uc.mem_write(BUF + 0x600, struct.pack('<III', FG, BG, OUTLINE))
    ptrs = [BUF+0x600, BUF+0x604, BUF+0x608] if colors else [0, 0, 0]
    for i, a in enumerate([0, 0, 0] + ptrs + [BUF + 0x400, BUF + 0x402, BUF + 0x404]):
        uc.mem_write(sp + 4 * i, struct.pack("<i", a))
    uc.reg_write(UC_ARM_REG_R0, 0); uc.reg_write(UC_ARM_REG_R1, OUT)
    uc.reg_write(UC_ARM_REG_R2, 36); uc.reg_write(UC_ARM_REG_R3, 36)
    uc.reg_write(UC_ARM_REG_SP, sp); uc.reg_write(UC_ARM_REG_LR, SENT)
    uc.emu_start(0x25D5228, SENT, count=2000000)
    al, w, h = struct.unpack("<HHH", uc.mem_read(BUF + 0x400, 6))
    return {"return": uc.reg_read(UC_ARM_REG_R0), "width": w, "height": h}

CANARY = b"\xA5" * 64

def raster(units, capacity=None, r0_mode="text", colors=True, prefill=PREFILL):
    """Measure immediately before, then 25DB90C(r0, desc, 0)."""
    m = measure(units, colors=colors)
    w, h = m["width"], m["height"]
    cap = 4 * w * h if capacity is None else capacity
    # text units at OUT (measure already wrote them there)
    uc.mem_write(OUT, b"".join(struct.pack("<H", u) for u in units) + b"\0\0")
    uc.mem_write(RASTER_OUT - 64, CANARY)
    uc.mem_write(RASTER_OUT, bytes([prefill]) * max(cap, 4))
    uc.mem_write(RASTER_OUT + max(cap, 0), CANARY)
    uc.mem_write(DESC, struct.pack("<IIII", cap, RASTER_OUT, 0, 0))
    r0 = OUT if r0_mode == "text" else RASTER_OUT
    write_log["events"] = []
    write_log["phase"] = "raster"; write_log["enabled"] = True
    uc.reg_write(UC_ARM_REG_R0, r0); uc.reg_write(UC_ARM_REG_R1, DESC)
    uc.reg_write(UC_ARM_REG_R2, 0)
    uc.reg_write(UC_ARM_REG_SP, SP); uc.reg_write(UC_ARM_REG_LR, SENT)
    try:
        uc.emu_start(0x25DB90C, SENT, count=5000000)
    finally:
        write_log["enabled"] = False
    ret = uc.reg_read(UC_ARM_REG_R0)
    pc = uc.reg_read(UC_ARM_REG_PC)
    sp_after = uc.reg_read(UC_ARM_REG_SP)
    buf = bytes(uc.mem_read(RASTER_OUT, cap)) if cap else b""
    canary_before = bytes(uc.mem_read(RASTER_OUT - 64, 64)) == CANARY
    canary_after = bytes(uc.mem_read(RASTER_OUT + cap, 64)) == CANARY
    words = struct.unpack("<%dI" % (len(buf) // 4), buf[:len(buf) // 4 * 4]) if buf else ()
    changed_words = sum(1 for x in words if x != 0x000000FF)  # byteswapped BG in output word
    changed_bytes = sum(1 for b in buf if b != (BG & 0xFF))
    # precise write classification
    ev = write_log["events"]
    def in_range(a, lo, hi): return lo <= a < hi
    out_writes = [e for e in ev if in_range(e[1], RASTER_OUT, RASTER_OUT + cap)]
    guard_writes = [e for e in ev if in_range(e[1], RASTER_OUT - 64, RASTER_OUT)
                    or in_range(e[1], RASTER_OUT + cap, RASTER_OUT + cap + 64)]
    other = [e for e in ev if e not in out_writes and e not in guard_writes]
    def region(a):
        for lo, hi, nm in [(0x30000000, 0x30010000, "scratch_stack"),
                           (0x31FE000, 0x32FE000, "font_workspace"),
                           (0x20B0000, 0x20C0000, "ui_font_globals")]:
            if lo <= a < hi:
                return nm
        return "OTHER:" + hex(a & ~0xFFFF)
    other_ranges = {}
    for _, a, s_, p in other:
        k = region(a)
        other_ranges[k] = other_ranges.get(k, 0) + 1
    return {
        "measure": m, "capacity": cap, "return": ret,
        "pc": hex(pc), "sp_restored": sp_after == SP,
        "changed_bytes": changed_bytes, "changed_words": changed_words,
        "word_value_counts": {hex(k): words.count(k) for k in sorted(set(words))},
        "distinct_words": len(set(words)),
        "bitmap_sha256": hashlib.sha256(buf).hexdigest(),
        "canary_before_ok": canary_before, "canary_after_ok": canary_after,
        "writes_in_output": len(out_writes),
        "writes_in_guards": len(guard_writes),
        "writes_other_by_region": other_ranges,
        "write_addr_min": hex(min((e[1] for e in ev), default=0)),
        "write_addr_max": hex(max((e[1] for e in ev), default=0)),
    }

if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "probe":
    # ascii glyph check for A (byte1 = gray level, stride = width words)
    u = convert("A"); r = raster(u)
    buf = bytes(uc.mem_read(RASTER_OUT, r["capacity"]))
    w = r["measure"]["width"]
    for row in range(r["measure"]["height"]):
        print("".join("#" if buf[(row * w + c) * 4 + 1] > 0x80 else
                      ("+" if buf[(row * w + c) * 4 + 1] else ".")
                      for c in range(w)))
    for label in ["A", "W", "AUTO"]:
        u = convert(label)
        print(label, "units", [hex(x) for x in u])
        print(" text-r0:", json.dumps(raster(u)))
        print(" out-r0 (10:30 literal):", json.dumps(raster(u, r0_mode="out")))
    sys.exit(0)

controls = {}
for label in ["A", "W", "", "AUTO"]:
    controls[label or "empty"] = raster(convert(label))
controls["A_repeat"] = raster(convert("A"))
controls["invalid_0xFFFF"] = raster([0xFFFF])
# undersized capacity: A measured 20x36 -> cap 2880; give 4 bytes
controls["A_undersized_cap4"] = raster(convert("A"), capacity=4)
controls["A_out_as_r0_repro"] = raster(convert("A"), r0_mode="out", prefill=0)
controls["A_null_colors_zero_prefill_repro"] = raster(convert("A"), colors=False, prefill=0)
controls["A_zero_prefill"] = raster(convert("A"), prefill=0)

rows = []
sheet_rows = []
for i, name in enumerate(names, 1):
    r = raster(convert(name))
    rows.append({"index": i, "name": name, **r})
    buf = bytes(uc.mem_read(RASTER_OUT, r["capacity"]))
    w = r["measure"]["width"]
    for row in range(r["measure"]["height"]):
        sheet_rows.append(bytes(buf[(row * w + c) * 4 + 1] for c in range(w))
                          .ljust(500, b"\0"))
# grayscale PNG contact sheet (byte1 = gray level, stride = width words)
import zlib
raw = b"".join(b"\0" + r for r in sheet_rows)
def chunk(tag, data):
    c = tag + data
    return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)
png = (b"\x89PNG\r\n\x1a\n"
       + chunk(b"IHDR", struct.pack(">IIBBBBB", 500, len(sheet_rows), 8, 0, 0, 0, 0))
       + chunk(b"IDAT", zlib.compress(raw))
       + chunk(b"IEND", b""))
open("raster-contact-sheet.png", "wb").write(png)

result = {
    "verdict": None,  # filled below
    "changed_words_definition": "words != background word 0x000000FF; in the two zero repro controls all 720 words are 0x00000000, so changed_words=720 there is not glyph count",
    "scope": "host Unicorn only; native raster into host buffer; no framebuffer, picker integration, SD, camera, flash or merge claim",
    "fixtures": {"image_sha256": IMG_SHA, "latin_bank_sha256": LATIN_SHA,
                 "pack_sha256": PACK_SHA, "stack": hex(SP),
                 "raster_out": hex(RASTER_OUT), "descriptor": hex(DESC),
                 "call": "25DB90C(text_units, desc{4*w*h, OUT, 0, 0}, 0) after 25D5228 measure dims 36/36 type0 style0"},
    "init": init,
    "controls": controls,
    "names": rows,
    "invalid_memory_events": invalid,
}
ok = (controls["A"]["changed_words"] > 0 and controls["W"]["changed_words"] > 0
      and controls["A"]["bitmap_sha256"] != controls["W"]["bitmap_sha256"]
      and controls["A_repeat"]["bitmap_sha256"] == controls["A"]["bitmap_sha256"]
      and all(r["return"] == 1 and r["changed_words"] > 0
              and r["canary_before_ok"] and r["canary_after_ok"]
              and r["writes_in_guards"] == 0 for r in rows))
result["verdict"] = ("NATIVE_RASTER_HOST_PASS_50" if ok
                     else "NATIVE_RASTER_NOT_PROVEN")
result["summary"] = {
    "names_glyph_words_min": min(r["changed_words"] for r in rows),
    "names_glyph_words_max": max(r["changed_words"] for r in rows),
    "all_canaries_ok": all(r["canary_before_ok"] and r["canary_after_ok"] for r in rows),
    "all_guard_writes_zero": all(r["writes_in_guards"] == 0 for r in rows),
}
out = sys.argv[1] if len(sys.argv) > 1 else "raster-results.json"
json.dump(result, open(out, "w"), indent=1, ensure_ascii=False)
print(json.dumps({"verdict": result["verdict"], "init": init,
                  "controls": {k: {kk: v[kk] for kk in
                                    ("return", "changed_words", "distinct_words",
                                     "canary_before_ok", "canary_after_ok",
                                     "writes_in_guards")}
                               for k, v in controls.items()},
                  "summary": result["summary"], "invalid": invalid}, indent=1))
