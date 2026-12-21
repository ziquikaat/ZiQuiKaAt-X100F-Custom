#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""FJ-041 quarantined BASE-only six-ISP source derivative.

Derived from LUJUNRU123456/x100f-xpan-mod commit
c2c7eccc37d99e5ae51885f0a03499eb556bff02 through the FJ-039 isolated
candidate. This source-only fragment is not a builder, CLI, boot image,
payload generator, installable package, or deployment candidate. Encoder
helpers are deliberately unresolved on disk. A separate host-only guard may
extract these pure functions for one synthetic in-memory qualification; that
does not qualify RAM placement, boot behavior, preview, JPEG, or hardware.
"""

import struct

# Exact selector/hook constants from pinned scripts/lut_fitter.py lines 25-35.
ACTIVE_CUSTOM_SLOT_ADDR = 0x0112307D  # u8 live bank: 0..6 custom slots, 7 BASE

HOOK_SITES = {
    "mat3x3":   (0x014E07F8, 0xE92D4FF0),
    "lv_curve": (0x014DEAF0, 0xE92D4810),
    "st_curve": (0x014E1388, 0xE92D4830),
    "chroma2":  (0x014DC758, 0xE92D4BF0),
    "luma5":    (0x014DCF94, 0xE92D4870),
    "hue_off":  (0x014DD20C, 0xE92D4FF0),
}
HUE_IDENTITY_TARGET = 0x014DD238
SEC6_RANGE = (0x0135C000, 0x01A00000)

# Single static first-color contract. These are source constants, not a
# configurable selection mechanism.
BASE_SELECTOR = 7
STATIC_FILM_ID = 0  # PROVIA in pinned FSIM_NAME_TO_CTX52
ENTRY_SIZE = 0x100
ENTRY_COUNT = 1
ENTRY_FLAGS = 0x001F
ENTRY_RESERVED_OFFSET = 0x36

# Deliberately unresolved in this quarantined source-only derivative.
encode_b = None
encode_bl = None
encode_ldr_pc = None


def synthetic_identity_hw():
    """Return a controlled identity-like test transform in host memory."""
    curve = [round(i * 0x3FFF / 27) for i in range(28)]
    return {
        "matrix": [[1024, 0, 0], [0, 1024, 0], [0, 0, 1024]],
        "chroma": [1024, 0, 0, 1024],
        "bounds": [64, 128, 192, 230],
        "bands": [[0, 1023], [0, 1023], [0, 1023], [0, 1023], [0, 1023]],
        "curves": [list(curve), list(curve), list(curve)],
    }


def _require_int(value, lo, hi, field):
    if type(value) is not int or value < lo or value > hi:
        raise ValueError(field + " out of range")


def validate_static_base_entry(slot_id, film_id, flags, hw, display_name):
    """Validate the one-entry contract before any host packing."""
    if slot_id != BASE_SELECTOR:
        raise ValueError("slot_id must be BASE selector 7")
    if film_id != STATIC_FILM_ID:
        raise ValueError("film_id must be static PROVIA id 0")
    if flags != ENTRY_FLAGS:
        raise ValueError("flags must be exactly 0x001f")
    if type(display_name) is not str or not 1 <= len(display_name) <= 15:
        raise ValueError("display_name length out of range")
    if any(ord(ch) < 0x20 or ord(ch) > 0x7E for ch in display_name):
        raise ValueError("display_name must be printable ASCII")
    if type(hw) is not dict or set(hw) != {"matrix", "chroma", "bounds", "bands", "curves"}:
        raise ValueError("hw fields mismatch")
    matrix = hw["matrix"]
    if type(matrix) is not list or len(matrix) != 3:
        raise ValueError("matrix shape mismatch")
    for row in matrix:
        if type(row) is not list or len(row) != 3:
            raise ValueError("matrix shape mismatch")
        for value in row:
            _require_int(value, -4096, 4095, "matrix")
    if type(hw["chroma"]) is not list or len(hw["chroma"]) != 4:
        raise ValueError("chroma shape mismatch")
    for value in hw["chroma"]:
        _require_int(value, -4096, 4095, "chroma")
    bounds = hw["bounds"]
    if type(bounds) is not list or len(bounds) != 4:
        raise ValueError("bounds shape mismatch")
    for value in bounds:
        _require_int(value, 0, 255, "bounds")
    if not bounds[0] < bounds[1] < bounds[2] < bounds[3]:
        raise ValueError("bounds must strictly increase")
    bands = hw["bands"]
    if type(bands) is not list or len(bands) != 5:
        raise ValueError("bands shape mismatch")
    for band in bands:
        if type(band) is not list or len(band) != 2:
            raise ValueError("bands shape mismatch")
        _require_int(band[0], -1024, 1023, "band slope")
        _require_int(band[1], 0, 1023, "band gain")
    curves = hw["curves"]
    if type(curves) is not list or len(curves) != 3:
        raise ValueError("curves shape mismatch")
    for curve in curves:
        if type(curve) is not list or len(curve) != 28:
            raise ValueError("curves shape mismatch")
        previous = -1
        for value in curve:
            _require_int(value, 0, 0x3FFF, "curve")
            if value < previous:
                raise ValueError("curve must be nondecreasing")
            previous = value
    return True


def pack_static_base_entry(hw=None, display_name="BASE TEST"):
    """Pack the fixed 256-byte entry using pinned field geometry.

    Geometry from pinned pack_entry_256: header at +0x00, matrix +0x04,
    chroma +0x16, bounds +0x1e, bands +0x22, reserved +0x36, curves
    +0x38, UTF-16LE name +0xe0. Unlike the pinned general packer, this
    derivative validates ranges instead of masking/truncating them.
    """
    if hw is None:
        hw = synthetic_identity_hw()
    validate_static_base_entry(
        BASE_SELECTOR, STATIC_FILM_ID, ENTRY_FLAGS, hw, display_name
    )
    buf = bytearray()
    buf.extend(struct.pack("<BBH", BASE_SELECTOR, STATIC_FILM_ID, ENTRY_FLAGS))
    for row in hw["matrix"]:
        for value in row:
            buf.extend(struct.pack("<h", value))
    for value in hw["chroma"]:
        buf.extend(struct.pack("<h", value))
    buf.extend(struct.pack("<4B", *hw["bounds"]))
    for slope, gain in hw["bands"]:
        buf.extend(struct.pack("<hH", slope, gain))
    buf.extend(struct.pack("<BB", 0, 0))
    for curve in hw["curves"]:
        for value in curve:
            buf.extend(struct.pack("<H", value))
    assert len(buf) == 0xE0
    name_u16 = display_name.encode("utf-16-le") + b"\x00\x00"
    assert len(name_u16) <= 32
    buf.extend(name_u16.ljust(32, b"\x00"))
    assert len(buf) == ENTRY_SIZE
    return bytes(buf)


def assemble_base_six_isp_engine(base_addr, table_addr):
    """Assemble only the bounded selector, curve helper, and six ISP hooks."""
    words = []
    lits = []
    lit_refs = []
    labels = {}
    branches = []

    def pc():
        return base_addr + len(words) * 4

    def label(name):
        labels[name] = pc()

    def emit(w):
        words.append(w & 0xFFFFFFFF)

    def emit_ldr_lit(rd, val):
        lit_refs.append((len(words), rd, val & 0xFFFFFFFF))
        words.append(0)

    def emit_b_lbl(name, cond=0xE, is_bl=False):
        branches.append((len(words), name, cond, is_bl))
        words.append(0)

    def emit_b_abs(target, cond=0xE):
        emit(encode_b(pc(), target, cond=cond))

    def emit_bl_abs(target):
        emit(encode_bl(pc(), target))

    # Bounded BASE-only selector. Every mismatch returns zero, so each hook
    # follows its original stock miss/resume path. Count is checked before
    # any entry byte is read; header fields are checked before entry return.
    label("find_custom_filter")
    emit(0xE3500000)                  # cmp r0, #0
    emit(0x012FFF1E)                  # bxeq lr
    emit(0xE5D02052)                  # ldrb r2, [r0, #0x52] ; film id
    emit(0xE3520000 | STATIC_FILM_ID) # cmp r2, #STATIC_FILM_ID
    emit_b_lbl("find_miss", cond=0x1) # bne find_miss
    emit_ldr_lit(1, ACTIVE_CUSTOM_SLOT_ADDR)
    emit(0xE5D11000)                  # ldrb r1, [r1] ; active slot
    emit(0xE3510000 | BASE_SELECTOR)  # cmp r1, #BASE_SELECTOR
    emit_b_lbl("find_miss", cond=0x1) # bne find_miss
    emit_ldr_lit(3, table_addr)       # r3 = synthetic table header
    emit(0xE493C004)                  # ldr ip, [r3], #4 ; count, entry base
    emit(0xE35C0000 | ENTRY_COUNT)    # cmp ip, #ENTRY_COUNT
    emit_b_lbl("find_miss", cond=0x1) # bne find_miss; no entry access yet
    emit(0xE5D30000)                  # ldrb r0, [r3, #0] ; entry slot
    emit(0xE3500000 | BASE_SELECTOR)  # cmp r0, #BASE_SELECTOR
    emit_b_lbl("find_miss", cond=0x1)
    emit(0xE5D30001)                  # ldrb r0, [r3, #1] ; entry film id
    emit(0xE3500000 | STATIC_FILM_ID) # cmp r0, #STATIC_FILM_ID
    emit_b_lbl("find_miss", cond=0x1)
    emit(0xE1D300B2)                  # ldrh r0, [r3, #2] ; entry flags
    emit(0xE3500000 | ENTRY_FLAGS)    # cmp r0, #ENTRY_FLAGS
    emit_b_lbl("find_miss", cond=0x1)
    emit(0xE1D303B6)                  # ldrh r0, [r3, #0x36] ; reserved
    emit(0xE3500000)                  # cmp r0, #0
    emit_b_lbl("find_miss", cond=0x1)
    emit(0xE1A00003)                  # mov r0, r3 ; the one validated entry
    emit(0xE12FFF1E)                  # bx lr

    label("find_miss")
    emit(0xE3A00000)                  # mov r0, #0
    emit(0xE12FFF1E)                  # bx lr

    # 2. copy_rgb_curves(r0 = entry*, r1 = dst_curve_r_base)
    label("copy_rgb_curves")
    emit(0xE2800038)                  # add r0, r0, #0x38
    emit(0xE3A0C003)                  # mov ip, #3
    label("curve_ch_loop")
    emit(0xE3A0201C)                  # mov r2, #28
    label("curve_pt_loop")
    emit(0xE0D030B2)                  # ldrh r3, [r0], #2
    emit(0xE0C130B2)                  # strh r3, [r1], #2
    emit(0xE2522001)                  # subs r2, r2, #1
    emit_b_lbl("curve_pt_loop", cond=0x1)
    emit(0xE3033FFF)                  # movw r3, #0x3fff
    emit(0xE0C130B2)                  # strh r3, [r1], #2
    emit(0xE3A03000)                  # mov r3, #0
    emit(0xE0C130B2)                  # strh r3, [r1], #2
    emit(0xE25CC001)                  # subs ip, ip, #1
    emit_b_lbl("curve_ch_loop", cond=0x1)
    emit(0xE12FFF1E)                  # bx lr

    # 3. hook_mat3x3 (0x014E07F8)
    label("hook_mat3x3")
    emit(0xE92D400F)
    emit(0xE1A00001)
    emit_b_lbl("find_custom_filter", is_bl=True)
    emit(0xE3500000)
    emit_b_lbl("mat3x3_miss", cond=0x0)
    emit(0xE1D020B2)
    emit(0xE3120001)
    emit_b_lbl("mat3x3_miss", cond=0x0)
    emit(0xE59D1000)
    emit(0xE3A02001)
    emit(0xE5C12000)
    emit(0xE2800004)
    emit(0xE2811002)
    emit(0xE3A02009)
    label("mat3x3_loop")
    emit(0xE0D030B2)
    emit(0xE0C130B2)
    emit(0xE2522001)
    emit_b_lbl("mat3x3_loop", cond=0x1)
    emit(0xE8BD800F)
    label("mat3x3_miss")
    emit(0xE8BD400F)
    emit(HOOK_SITES["mat3x3"][1])
    emit_b_abs(HOOK_SITES["mat3x3"][0] + 4)

    # 4. hook_lv_curve (0x014DEAF0)
    label("hook_lv_curve")
    emit(0xE92D400F)
    emit_b_lbl("find_custom_filter", is_bl=True)
    emit(0xE3500000)
    emit_b_lbl("lv_curve_miss", cond=0x0)
    emit(0xE1D020B2)
    emit(0xE3120002)
    emit_b_lbl("lv_curve_miss", cond=0x0)
    emit(0xE59D1004)
    emit(0xE281106C)
    emit_b_lbl("copy_rgb_curves", is_bl=True)
    emit(0xE8BD800F)
    label("lv_curve_miss")
    emit(0xE8BD400F)
    emit(HOOK_SITES["lv_curve"][1])
    emit_b_abs(HOOK_SITES["lv_curve"][0] + 4)

    # 5. hook_st_curve (0x014E1388)
    label("hook_st_curve")
    emit(0xE92D400F)
    emit_b_lbl("find_custom_filter", is_bl=True)
    emit(0xE3500000)
    emit_b_lbl("st_curve_miss", cond=0x0)
    emit(0xE1D020B2)
    emit(0xE3120002)
    emit_b_lbl("st_curve_miss", cond=0x0)
    emit(0xE59D1004)
    emit(0xE281104A)
    emit_b_lbl("copy_rgb_curves", is_bl=True)
    emit(0xE8BD800F)
    label("st_curve_miss")
    emit(0xE8BD400F)
    emit(HOOK_SITES["st_curve"][1])
    emit_b_abs(HOOK_SITES["st_curve"][0] + 4)

    # 6. hook_chroma2 (0x014DC758)
    label("hook_chroma2")
    emit(0xE92D400F)
    emit_b_lbl("find_custom_filter", is_bl=True)
    emit(0xE3500000)
    emit_b_lbl("chroma2_miss", cond=0x0)
    emit(0xE1D020B2)
    emit(0xE3120004)
    emit_b_lbl("chroma2_miss", cond=0x0)
    emit(0xE59D1004)
    emit(0xE3A02001)
    emit(0xE5C12002)
    emit(0xE2800016)
    emit(0xE281102A)
    emit(0xE3A02004)
    label("chroma2_loop")
    emit(0xE0D030B2)
    emit(0xE0C130B2)
    emit(0xE2522001)
    emit_b_lbl("chroma2_loop", cond=0x1)
    emit(0xE8BD800F)
    label("chroma2_miss")
    emit(0xE8BD400F)
    emit(HOOK_SITES["chroma2"][1])
    emit_b_abs(HOOK_SITES["chroma2"][0] + 4)

    # 7. hook_luma5 (0x014DCF94)
    label("hook_luma5")
    emit(0xE92D400F)
    emit_b_lbl("find_custom_filter", is_bl=True)
    emit(0xE3500000)
    emit_b_lbl("luma5_miss", cond=0x0)
    emit(0xE1D020B2)
    emit(0xE3120008)
    emit_b_lbl("luma5_miss", cond=0x0)
    emit(0xE59D1004)
    emit(0xE3A02001)
    emit(0xE5C12005)
    emit(0xE280001E)
    emit(0xE2811060)
    emit(0xE3A02004)
    label("luma5_bnd_loop")
    emit(0xE4D03001)
    emit(0xE4C13001)
    emit(0xE2522001)
    emit_b_lbl("luma5_bnd_loop", cond=0x1)
    emit(0xE3A0200A)
    label("luma5_band_loop")
    emit(0xE0D030B2)
    emit(0xE0C130B2)
    emit(0xE2522001)
    emit_b_lbl("luma5_band_loop", cond=0x1)
    emit(0xE8BD800F)
    label("luma5_miss")
    emit(0xE8BD400F)
    emit(HOOK_SITES["luma5"][1])
    emit_b_abs(HOOK_SITES["luma5"][0] + 4)

    # 8. hook_hue_off (0x014DD20C): Force Stage 5 identity OFF for custom LUTs
    label("hook_hue_off")
    emit(0xE92D400F)
    emit_b_lbl("find_custom_filter", is_bl=True)
    emit(0xE3500000)
    emit_b_lbl("hue_off_miss", cond=0x0)
    emit(0xE1D020B2)
    emit(0xE3120010)
    emit_b_lbl("hue_off_miss", cond=0x0)
    emit(0xE8BD400F)
    emit(0xE92D4FF0)
    emit(0xE28DB020)
    emit(0xE24DD0DC)
    emit(0xE1A05000)
    emit(0xE1A04001)
    emit_b_abs(HUE_IDENTITY_TARGET)
    label("hue_off_miss")
    emit(0xE8BD400F)
    emit(HOOK_SITES["hue_off"][1])
    emit_b_abs(HOOK_SITES["hue_off"][0] + 4)
    # Append literal pool and patch internal branches (retained finalization).
    # Append literal pool
    lit_start = pc()
    lit_map = {}
    for widx, rd, val in lit_refs:
        if val not in lit_map:
            lit_map[val] = lit_start + len(lits) * 4
            lits.append(val)
        words[widx] = encode_ldr_pc(rd, base_addr + widx * 4, lit_map[val])

    # Patch internal branches
    for widx, target_name, cond, is_bl in branches:
        at = base_addr + widx * 4
        tgt = labels[target_name]
        if is_bl:
            assert cond == 0xE
            words[widx] = encode_bl(at, tgt)
        else:
            words[widx] = encode_b(at, tgt, cond=cond)

    words.extend(lits)
    code_bytes = struct.pack(f"<{len(words)}I", *words)
    assert base_addr + len(code_bytes) <= table_addr, (
        "synthetic engine overlaps synthetic table"
    )
    return code_bytes, labels

def six_isp_install_plan(labels):
    """Return exactly six section-6 hook installs; no other feature edges."""
    expected = [
        ("mat3x3", "hook_mat3x3"),
        ("lv_curve", "hook_lv_curve"),
        ("st_curve", "hook_st_curve"),
        ("chroma2", "hook_chroma2"),
        ("luma5", "hook_luma5"),
        ("hue_off", "hook_hue_off"),
    ]
    if type(labels) is not dict:
        raise ValueError("labels must be a dict")
    plan = []
    manifest = {}
    for site_key, label_name in expected:
        if label_name not in labels:
            raise ValueError("missing label " + label_name)
        addr = HOOK_SITES[site_key][0]
        if not SEC6_RANGE[0] <= addr < SEC6_RANGE[1]:
            raise ValueError("hook site outside section 6")
        plan.append((addr, encode_b(addr, labels[label_name])))
        manifest[site_key] = {
            "site": "0x%08x" % addr,
            "handler": "0x%08x" % labels[label_name],
        }
    if len(plan) != 6 or len({addr for addr, _ in plan}) != 6:
        raise ValueError("six-hook plan closure failed")
    return {"sec6_u32": plan, "isp_hooks_manifest": manifest}
