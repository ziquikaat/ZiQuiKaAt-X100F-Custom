#!/usr/bin/env python3
"""Deterministic, fail-closed ARM32 P1 Active-50 Recipe Library builder for X100F 2.12.

Target: Fujifilm X100F firmware 2.12 Owner Full ffboot.bin
  Size:   44,969,984 bytes
  SHA256: bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358

Hardware prerequisites (closed in docs/P0-C-HARDWARE-RECEIPT-20261223.md):
  - E1 [0x00108004] == 0x00114C06 (1 MiB section RW + Exec + Cacheable)
  - E4 [0x0007F4F4] == 18 / 480 L2 slots used (462 slots headroom)
  - E5 DACR == 0x55555555
  - OK close reason == 0x25/0x23, BACK close reason == 0x22/0x24

Memory placement inside hardware-proven L2-excluded [0x00100000, 0x00108000):
  - Region A (ZQP1_DATA): 0x00100000 .. 0x00102FFF (12,288 B)
      .rodata.zqp1_pack (4,816 B host-extended-50.zqf)
      .rodata.zqp1_ui   (40 B desc + 51x8 B rows + 50x48 B disp + UTF-16LE names)
  - Preserved untouched Owner Full preload gap: 0x00103000 .. 0x001031FF (512 B)
  - Region B (ZQP1_CODE): 0x00103200 .. 0x00107FFF (19,968 B)
      .text.zqp1_trampolines (7 AAPCS-safe ARM32 function-entry trampolines)
      .text* + .rodata* + .data* + .bss* (freestanding ARM32, --gc-sections)

Zero NVRAM writes. Zero C1-C7 writes. Zero NOR Flash writes. Zero heap/libc.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import struct
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent

OWNER_FULL_SIZE = 44_969_984
OWNER_FULL_SHA256 = (
    "bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358"
)
PACK_PATH = REPO_ROOT / "recipe-library" / "active-50" / "host-extended-50.zqf"
JSON_PATH = (
    REPO_ROOT
    / "recipe-library"
    / "active-50"
    / "x100f_50_pink_portrait_recipes_2026.json"
)
CSV_PATH = (
    REPO_ROOT / "recipe-library" / "active-50" / "x100f_50_pink_portrait_recipes_2026.csv"
)
EXPECTED_PACK_SIZE = 4_816
EXPECTED_PACK_SHA256 = (
    "9b5617e46beaff2f56cb8d5779974e48b77d79d085e4797b5e09b87cf4bea269"
)

# Verified stock addresses & displaced prologue words in Owner Full ffboot.bin
ADDR_L2_CAP = 0x00058264
ORIG_L2_CAP = 0xE3530C02  # cmp r3, #512
NEW_L2_CAP = 0xE3530F78   # cmp r3, #480 -> ceiling 0x00100000

HOOK_SITES: list[tuple[str, int, list[int], str]] = [
    ("tramp_avail",         0x014CA15C, [0xE92D4FF0], "b"),
    ("tramp_cur_tok",       0x014C8348, [0xE92D4870], "b"),
    ("tramp_notify",        0x014C9248, [0xE92D4818], "b"),
    ("tramp_get_string",    0x025D5F94, [0xE92D4800, 0xE28DB004], "ldr_pc"),
    ("tramp_prop_apply",    0x014BE8EC, [0xE92D4FF0], "b"),
    ("tramp_guard_bb650c",  0x00BB650C, [0xE92D4810], "b"),
    ("tramp_guard_bb639c",  0x00BB639C, [0xE92D4810], "b"),
    ("tramp_back_key",      0x013F78F4, [0xE92D4818], "b"),
    ("tramp_isp_post",      0x014D81A0, [0xE8BD89F0], "b"),
    ("tramp_prop_check",    0x014C448C, [0xE92D4830], "b"),
    ("tramp_t3_fs_diff",    0x0165F5C0, [0xE1530002], "b"),
    ("tramp_lv_upload",     0x014D859C, [0xE92D4800], "b"),
]

# Stock I.Q. menu descriptor (req=0x32) at 0x00E70C20:
# +0x10 (0x00E70C30) = rows_ptr (stock 0x00E8A164, 17 rows + sentinel)
# +0x14 (0x00E70C34) = disp_ptr (stock 0x00E67544, 17 x 48 B records)
ADDR_IQ_DESC = 0x00E70C20
ADDR_IQ_ROWS_PTR = 0x00E70C30
ADDR_IQ_DISP_PTR = 0x00E70C34
ORIG_IQ_ROWS_ADDR = 0x00E8A164
ORIG_IQ_DISP_ADDR = 0x00E67544

# Stock native Film Simulation descriptors (prop=0x01D6):
# - Fn3 direct FilmSim menu: 0x00E85E94 (req=0x0D, page=11)
# - I.Q. -> [3] FILM SIMULATION: 0x00E69F1C (req=0x32, page=8)
ADDR_FN3_FS_ROWS_PTR = 0x00E85EA4
ADDR_FN3_FS_DISP_PTR = 0x00E85EA8
ORIG_FN3_FS_ROWS_ADDR = 0x00E7E9D8
ORIG_FN3_FS_DISP_ADDR = 0x00E67B44

ADDR_IQ_FS_ROWS_PTR = 0x00E69F2C
ADDR_IQ_FS_DISP_PTR = 0x00E69F30
ORIG_IQ_FS_ROWS_ADDR = 0x00E6CE48
ORIG_IQ_FS_DISP_ADDR = 0x00E83FAC

STOCK_FN3_FS_ROWS: list[tuple[int, int]] = [
    (0x00000000, 0x00000000),  # PROVIA
    (0x00000003, 0x00000000),  # Velvia
    (0x00000001, 0x00000000),  # ASTIA
    (0x0000000E, 0x00000000),  # CLASSIC CHROME
    (0x0000000D, 0x00000000),  # PRO Neg. Hi
    (0x0000000C, 0x00000000),  # PRO Neg. Std
    (0x0000000F, 0x00E915A0),  # ACROS (Fn3 submenu)
    (0x00000007, 0x00E84B88),  # MONOCHROME (Fn3 submenu)
    (0x00000005, 0x00000000),  # SEPIA
]
STOCK_IQ_FS_ROWS: list[tuple[int, int]] = [
    (0x00000000, 0x00000000),  # PROVIA
    (0x00000003, 0x00000000),  # Velvia
    (0x00000001, 0x00000000),  # ASTIA
    (0x0000000E, 0x00000000),  # CLASSIC CHROME
    (0x0000000D, 0x00000000),  # PRO Neg. Hi
    (0x0000000C, 0x00000000),  # PRO Neg. Std
    (0x0000000F, 0x00E9B5C8),  # ACROS (I.Q. submenu)
    (0x00000007, 0x00E924E4),  # MONOCHROME (I.Q. submenu)
    (0x00000005, 0x00000000),  # SEPIA
]
# First 5 words of each stock 12-word (48 B) FilmSim display record:
# (icon, iq_thumb, str_id, desc_str_id, bar_icon) — Fn3 uses iq_thumb=0
STOCK_FS_DISP_5W: list[tuple[int, int, int, int, int]] = [
    (0x044A, 0xFF00058A, 0x0475, 0x0162, 0xFF000475),  # PROVIA
    (0x044A, 0xFF00058B, 0x0476, 0x0165, 0xFF000476),  # Velvia
    (0x044A, 0xFF00058C, 0x0477, 0x0168, 0xFF000477),  # ASTIA
    (0x044A, 0xFF00058D, 0x047E, 0x0515, 0xFF000478),  # CLASSIC CHROME
    (0x044A, 0xFF00058E, 0x0478, 0x016B, 0xFF000479),  # PRO Neg. Hi
    (0x044A, 0xFF00058F, 0x0479, 0x016E, 0xFF00047A),  # PRO Neg. Std
    (0x044A, 0x00000000, 0x0000, 0x0000, 0x00000000),  # ACROS
    (0x044A, 0x00000000, 0x0000, 0x0000, 0x00000000),  # MONOCHROME
    (0x044A, 0xFF000590, 0x047F, 0x017E, 0xFF00047B),  # SEPIA
]

P2B_FS_TOK_BASE = 0x00000020
P2B_FS_STR_NAME_BASE = 0x00000A47  # 0x0A47..0x0A4B (empty/unused <= 0xAF3)
P2B_FS_STR_DESC_BASE = 0x00000A4C  # 0x0A4C..0x0A50 (empty/unused <= 0xAF3)
P2B_CUSTOM_FILMSIMS: list[tuple[int, str, str, int, int]] = [
    (0x20, "CLASSIC Neg.",   "Hard contrast, cyan shadow", 0xFF00058D, 0xFF000478),
    (0x21, "ETERNA/CINEMA",  "Soft cinema tone, subdued",  0xFF00058F, 0xFF00047A),
    (0x22, "ETERNA BLEACH",  "High contrast, low chroma",  0xFF00058D, 0xFF000478),
    (0x23, "NOSTALGIC Neg.", "Amber highs, rich shadows",  0xFF00058E, 0xFF000479),
    (0x24, "REALA ACE",      "True color, crisp tonality", 0xFF00058A, 0xFF000475),
]

STOCK_IQ_ROWS: list[tuple[int, int]] = [
    (0x0000003D, 0x00E6EB5C),  # [0]  IMAGE SIZE
    (0x0000003F, 0x00EA10F8),  # [1]  IMAGE QUALITY
    (0x000000C7, 0x00E62FAC),  # [2]  RAW RECORDING
    (0x00000018, 0x00E69F1C),  # [3]  FILM SIMULATION
    (0x000000C8, 0x00E7E734),  # [4]  GRAIN EFFECT
    (0x00000019, 0x00E8AA54),  # [5]  DYNAMIC RANGE
    (0x0000001F, 0x00E90400),  # [6]  WHITE BALANCE
    (0x0000001D, 0x00E70D24),  # [7]  HIGHLIGHT TONE
    (0x0000001E, 0x00E9D420),  # [8]  SHADOW TONE
    (0x00000003, 0x00E9A248),  # [9]  COLOR
    (0x0000001C, 0x00E8E450),  # [10] SHARPNESS
    (0x00000020, 0x00E9A8AC),  # [11] NOISE REDUCTION
    (0x0000005C, 0x00E6527C),  # [12] LONG EXPOSURE NR
    (0x0000005B, 0x00E94058),  # [13] LENS MODULATION OPTIMIZER
    (0x000000C9, 0x00E67294),  # [14] COLOR SPACE
    (0x0000005E, 0x00E70634),  # [15] SELECT CUSTOM SETTING
    (0x0000005F, 0x00E5C3E8),  # [16] EDIT/SAVE CUSTOM SETTING
]
STOCK_IQ_DISP_ICON = 0x000005A2
STOCK_IQ_DISP_STR_IDS: list[int] = [
    0x0677, 0x0681, 0x0584, 0x068B, 0x057D, 0x068C, 0x0692, 0x0694,
    0x0695, 0x0696, 0x0697, 0x0698, 0x0699, 0x069E, 0x05AF, 0x06A3,
    0x06B2,
]
IQ_RECIPE_LIB_TOKEN = 0x000001F0
IQ_RECIPE_LIB_STR_ID = 0x000004F9
IQ_RECIPE_LIB_LABEL = "RECIPE LIBRARY"

REGION_A_BASE = 0x00100000
REGION_A_SIZE = 0x00003000  # 12,288 B
PRELOAD_GAP_LO = 0x00103000
PRELOAD_GAP_HI = 0x00103200
REGION_B_BASE = 0x00103200
REGION_B_SIZE = 0x00004E00  # 19,968 B

STR_ID_BASE = 0x0475
TOKEN_BASE = 0x100
FILM_SIM_ICON_ID = 0x044A
FILM_SIM_DESC_SUB_STR_ID = 0x0162
FILM_SIM_BAR_ICON_ID = 0xFF000475

C_SOURCES = [
    "standalone/x100f_p1_active50_native.c",
    "standalone/x100f_p2_filmsim.c",
    "standalone/x100f_active50_resident_core.c",
    "standalone/x100f_recipe_projection.c",
    "standalone/x100f_recipe_ram.c",
    "standalone/recipe_apply.c",
    "standalone/recipe_compact.c",
    "standalone/recipe_core.c",
]
ASM_SOURCES = [
    "standalone/x100f_p1_trampolines.S",
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def encode_b(pc: int, target: int) -> int:
    diff = target - (pc + 8)
    if (diff & 3) != 0:
        raise ValueError(f"Unaligned branch 0x{pc:08x} -> 0x{target:08x}")
    imm24 = diff >> 2
    if not (-0x800000 <= imm24 <= 0x7FFFFF):
        raise ValueError(f"Branch out of +-32 MiB range: 0x{pc:08x} -> 0x{target:08x}")
    return 0xEA000000 | (imm24 & 0xFFFFFF)


def _to_x100f_ascii(text: str, max_len: int = 19) -> str:
    s = text.replace("đ", "d").replace("Đ", "D")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = " ".join(s.split()).strip()
    if len(s) > max_len:
        s = s[:max_len].rstrip(" /,-")
    return s


def load_active50_inputs() -> tuple[bytes, list[str], list[str]]:
    pack = PACK_PATH.read_bytes()
    if len(pack) != EXPECTED_PACK_SIZE:
        raise RuntimeError(
            f"Unexpected pack size: {len(pack)} != {EXPECTED_PACK_SIZE}"
        )
    got_sha = sha256_bytes(pack)
    if got_sha != EXPECTED_PACK_SHA256:
        raise RuntimeError(
            f"Pack SHA-256 mismatch: {got_sha} != {EXPECTED_PACK_SHA256}"
        )

    names: list[str] = []
    with CSV_PATH.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for idx, row in enumerate(reader, start=1):
            row_id = int(row["ID"])
            if row_id != idx:
                raise RuntimeError(f"CSV ID sequence mismatch at row {idx}: {row_id}")
            name = row["Name"].strip()
            if not name or not name.isascii():
                raise RuntimeError(f"Recipe #{idx} name must be non-empty ASCII: {name!r}")
            # Prefix with 2-digit recipe number for crisp LCD/EVF readability.
            label = f"{idx:02d} {name}"
            if len(label) > 28:
                label = label[:28]
            names.append(label)
    if len(names) != 50:
        raise RuntimeError(f"Expected 50 recipes in CSV, found {len(names)}")

    jdata = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    jrec = jdata["recipes"] if isinstance(jdata, dict) else jdata
    if len(jrec) != 50:
        raise RuntimeError(f"Expected 50 recipes in JSON, found {len(jrec)}")
    descs: list[str] = []
    for idx, rec in enumerate(jrec, start=1):
        if int(rec["id"]) != idx:
            raise RuntimeError(f"JSON ID mismatch at row {idx}: {rec['id']}")
        desc = _to_x100f_ascii(str(rec.get("style_vi", "")), max_len=19)
        if not desc:
            desc = "X100F Recipe"
        descs.append(desc)
    return pack, names, descs


def generate_ui_data_c(pack: bytes, names: list[str], descs: list[str]) -> str:
    lines: list[str] = [
        "#include <stdint.h>",
        '#include "x100f_p1_active50_native.h"',
        "",
        "/* Auto-generated immutable Active-50 pack & native UI descriptor tables. */",
        "",
        '__attribute__((section(".rodata.zqp1_pack"), aligned(4), used))',
        f"const uint8_t g_zqp1_pack_bytes[{len(pack)}] = {{",
    ]
    for i in range(0, len(pack), 16):
        chunk = ", ".join(f"0x{b:02x}u" for b in pack[i : i + 16])
        lines.append(f"    {chunk},")
    lines.append("};")
    lines.append("")

    # UTF-16LE string literals for GetString(0x0475..0x04A6 names, 0x04A7..0x04D8 descs)
    for idx, label in enumerate(names):
        u16s = [ord(ch) for ch in label] + [0]
        arr = ", ".join(f"0x{c:04x}u" for c in u16s)
        lines.append(
            f'__attribute__((section(".rodata.zqp1_ui"), aligned(2), used)) '
            f"static const uint16_t zqp1_name_{idx:02d}[{len(u16s)}] = {{ {arr} }};"
        )
    for idx, desc in enumerate(descs):
        u16s = [ord(ch) for ch in desc] + [0]
        arr = ", ".join(f"0x{c:04x}u" for c in u16s)
        lines.append(
            f'__attribute__((section(".rodata.zqp1_ui"), aligned(2), used)) '
            f"static const uint16_t zqp1_desc_{idx:02d}[{len(u16s)}] = {{ {arr} }};"
        )
    lines.append("")

    lines.append('__attribute__((section(".rodata.zqp1_ui"), aligned(4), used))')
    lines.append(f"const uint16_t *const g_zqp1_utf16_ptrs[{len(names) * 2}] = {{")
    for idx in range(len(names)):
        lines.append(f"    zqp1_name_{idx:02d},")
    for idx in range(len(descs)):
        lines.append(f"    zqp1_desc_{idx:02d},")
    lines.append("};")
    lines.append("")

    # Row table: 50 rows {token, 0} + terminator {0x7FFFFFFE, 0}
    lines.append('__attribute__((section(".rodata.zqp1_ui"), aligned(4), used))')
    lines.append(f"static const uint32_t g_zqp1_row_tbl[{(len(names) + 1) * 2}] = {{")
    for idx in range(len(names)):
        tok = TOKEN_BASE + idx
        lines.append(f"    0x{tok:08x}u, 0x00000000u,")
    lines.append("    0x7ffffffeu, 0x00000000u,")
    lines.append("};")
    lines.append("")

    # Display table: 50 x 48 B (12 uint32_t per row), matching stock 0x00E67B44 layout:
    #   +0x00 icon (0x044A), +0x04 0, +0x08 str_id (0x0475+i, <= 0xAF3),
    #   +0x0C sub_str_id (0x04A7+i, <= 0xAF3), +0x10 bar bitmap (0xFF000475), +0x14..+0x2C zeros
    lines.append('__attribute__((section(".rodata.zqp1_ui"), aligned(4), used))')
    lines.append(f"static const uint32_t g_zqp1_disp_tbl[{len(names) * 12}] = {{")
    for idx in range(len(names)):
        sid = STR_ID_BASE + idx
        sub_sid = STR_ID_BASE + len(names) + idx
        lines.append(
            f"    0x{FILM_SIM_ICON_ID:08x}u, 0x00000000u, "
            f"0x{sid:08x}u, 0x{sub_sid:08x}u, "
            f"0x{FILM_SIM_BAR_ICON_ID:08x}u, 0x00000000u, "
            f"0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u,"
        )
    lines.append("};")
    lines.append("")

    # 40-byte Menu Descriptor for I.Q. -> [17] RECIPE LIBRARY (private prop 0x07FE):
    #   +0x00: 0x07FE0332 (req=0x32, style=0x03 2-line title+desc, prop=0x07FE)
    #   +0x04: 0x00000008 (page_size = 8 -> 7 pages for 50 recipes, matches stock I.Q.)
    #   +0x08: 0
    #   +0x0C: 0x00E70C20 (parent = stock I.Q. menu descriptor)
    #   +0x10: &g_zqp1_row_tbl[0]
    #   +0x14: &g_zqp1_disp_tbl[0]
    #   +0x18: 0x00000032 (screen ID), +0x1C..+0x24: zeros
    lines.append('__attribute__((section(".rodata.zqp1_ui"), aligned(4), used))')
    lines.append("const uint32_t g_zqp1_menu_desc[10] = {")
    lines.append("    0x07fe0332u,")
    lines.append("    0x00000008u,")
    lines.append("    0x00000000u,")
    lines.append(f"    0x{ADDR_IQ_DESC:08x}u,")
    lines.append("#ifdef ZQP1_HOST_TEST")
    lines.append("    0x00000000u,")
    lines.append("    0x00000000u,")
    lines.append("#else")
    lines.append("    (uint32_t)(uintptr_t)&g_zqp1_row_tbl[0],")
    lines.append("    (uint32_t)(uintptr_t)&g_zqp1_disp_tbl[0],")
    lines.append("#endif")
    lines.append("    0x00000032u,")
    lines.append("    0x00000000u,")
    lines.append("    0x00000000u,")
    lines.append("    0x00000000u,")
    lines.append("};")
    lines.append("")

    # UTF-16LE label for I.Q. row [17] (str_id = 0x04F9 -> "RECIPE LIBRARY")
    iq_u16 = [ord(ch) for ch in IQ_RECIPE_LIB_LABEL] + [0]
    iq_arr = ", ".join(f"0x{c:04x}u" for c in iq_u16)
    lines.append('__attribute__((section(".rodata.zqp1_iq"), aligned(2), used))')
    lines.append(f"const uint16_t g_zqp1_iq_label_utf16[{len(iq_u16)}] = {{ {iq_arr} }};")
    lines.append("")

    # Extended I.Q. row table (17 stock rows + row [17] RECIPE LIBRARY + sentinel)
    lines.append('__attribute__((section(".rodata.zqp1_iq"), aligned(4), used))')
    lines.append(f"const uint32_t g_zqp1_iq_rows[{(len(STOCK_IQ_ROWS) + 2) * 2}] = {{")
    for tok, child in STOCK_IQ_ROWS:
        lines.append(f"    0x{tok:08x}u, 0x{child:08x}u,")
    lines.append("#ifdef ZQP1_HOST_TEST")
    lines.append(f"    0x{IQ_RECIPE_LIB_TOKEN:08x}u, 0x00000000u,")
    lines.append("#else")
    lines.append(
        f"    0x{IQ_RECIPE_LIB_TOKEN:08x}u, (uint32_t)(uintptr_t)&g_zqp1_menu_desc[0],"
    )
    lines.append("#endif")
    lines.append("    0x7ffffffeu, 0x00000000u,")
    lines.append("};")
    lines.append("")

    # Extended I.Q. display table (17 stock records + row [17] RECIPE LIBRARY)
    lines.append('__attribute__((section(".rodata.zqp1_iq"), aligned(4), used))')
    lines.append(
        f"const uint32_t g_zqp1_iq_disp[{(len(STOCK_IQ_DISP_STR_IDS) + 1) * 12}] = {{"
    )
    for sid in STOCK_IQ_DISP_STR_IDS + [IQ_RECIPE_LIB_STR_ID]:
        lines.append(
            f"    0x{STOCK_IQ_DISP_ICON:08x}u, 0x{sid:08x}u, "
            "0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u, "
            "0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u, "
            "0x00000000u, 0x00000000u,"
        )
    lines.append("};")
    lines.append("")

    # P2-B: 5 custom hardware Film Simulation UTF-16LE names & descriptions
    # (str_id 0x0A47..0x0A4B names, 0x0A4C..0x0A50 descriptions; empty/unused <= 0xAF3)
    for idx, (_tok, name, desc, _thumb, _bar) in enumerate(P2B_CUSTOM_FILMSIMS):
        u_name = [ord(ch) for ch in name] + [0]
        u_desc = [ord(ch) for ch in desc] + [0]
        lines.append(
            '__attribute__((section(".rodata.zqp1_iq"), aligned(2), used)) '
            f"static const uint16_t zqp2_fs_name_{idx}[{len(u_name)}] = {{ "
            + ", ".join(f"0x{c:04x}u" for c in u_name)
            + " };"
        )
        lines.append(
            '__attribute__((section(".rodata.zqp1_iq"), aligned(2), used)) '
            f"static const uint16_t zqp2_fs_desc_{idx}[{len(u_desc)}] = {{ "
            + ", ".join(f"0x{c:04x}u" for c in u_desc)
            + " };"
        )
    lines.append('__attribute__((section(".rodata.zqp1_iq"), aligned(4), used))')
    lines.append(
        f"const uint16_t *const g_zqp2_fs_utf16_ptrs[{len(P2B_CUSTOM_FILMSIMS) * 2}] = {{"
    )
    for idx in range(len(P2B_CUSTOM_FILMSIMS)):
        lines.append(f"    zqp2_fs_name_{idx},")
    for idx in range(len(P2B_CUSTOM_FILMSIMS)):
        lines.append(f"    zqp2_fs_desc_{idx},")
    lines.append("};")
    lines.append("")

    # Extended Fn3 FilmSim rows (9 stock + 5 custom + sentinel = 15 entries)
    total_fs = len(STOCK_FN3_FS_ROWS) + len(P2B_CUSTOM_FILMSIMS)
    lines.append('__attribute__((section(".rodata.zqp1_iq"), aligned(4), used))')
    lines.append(f"const uint32_t g_zqp2_fn3_fs_rows[{(total_fs + 1) * 2}] = {{")
    for tok, sub in STOCK_FN3_FS_ROWS:
        lines.append(f"    0x{tok:08x}u, 0x{sub:08x}u,")
    for tok, _n, _d, _t, _b in P2B_CUSTOM_FILMSIMS:
        lines.append(f"    0x{tok:08x}u, 0x00000000u,")
    lines.append("    0x7ffffffeu, 0x00000000u,")
    lines.append("};")
    lines.append("")

    # Extended I.Q. FilmSim rows (9 stock + 5 custom + sentinel = 15 entries)
    lines.append('__attribute__((section(".rodata.zqp1_iq"), aligned(4), used))')
    lines.append(f"const uint32_t g_zqp2_iq_fs_rows[{(total_fs + 1) * 2}] = {{")
    for tok, sub in STOCK_IQ_FS_ROWS:
        lines.append(f"    0x{tok:08x}u, 0x{sub:08x}u,")
    for tok, _n, _d, _t, _b in P2B_CUSTOM_FILMSIMS:
        lines.append(f"    0x{tok:08x}u, 0x00000000u,")
    lines.append("    0x7ffffffeu, 0x00000000u,")
    lines.append("};")
    lines.append("")

    # Extended Fn3 FilmSim display table (14 x 48 B; thumb word = 0 matching stock Fn3)
    lines.append('__attribute__((section(".rodata.zqp1_iq"), aligned(4), used))')
    lines.append(f"const uint32_t g_zqp2_fn3_fs_disp[{total_fs * 12}] = {{")
    for icon, _thumb, sid, dsid, bar in STOCK_FS_DISP_5W:
        lines.append(
            f"    0x{icon:08x}u, 0x00000000u, 0x{sid:08x}u, 0x{dsid:08x}u, 0x{bar:08x}u, "
            "0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u, "
            "0x00000000u, 0x00000000u,"
        )
    for idx, (_tok, _n, _d, _thumb, bar) in enumerate(P2B_CUSTOM_FILMSIMS):
        sid = P2B_FS_STR_NAME_BASE + idx
        dsid = P2B_FS_STR_DESC_BASE + idx
        lines.append(
            f"    0x{FILM_SIM_ICON_ID:08x}u, 0x00000000u, 0x{sid:08x}u, 0x{dsid:08x}u, 0x{bar:08x}u, "
            "0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u, "
            "0x00000000u, 0x00000000u,"
        )
    lines.append("};")
    lines.append("")

    # Extended I.Q. FilmSim display table (14 x 48 B; keeps stock thumb canister icons)
    lines.append('__attribute__((section(".rodata.zqp1_iq"), aligned(4), used))')
    lines.append(f"const uint32_t g_zqp2_iq_fs_disp[{total_fs * 12}] = {{")
    for icon, thumb, sid, dsid, bar in STOCK_FS_DISP_5W:
        lines.append(
            f"    0x{icon:08x}u, 0x{thumb:08x}u, 0x{sid:08x}u, 0x{dsid:08x}u, 0x{bar:08x}u, "
            "0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u, "
            "0x00000000u, 0x00000000u,"
        )
    for idx, (_tok, _n, _d, thumb, bar) in enumerate(P2B_CUSTOM_FILMSIMS):
        sid = P2B_FS_STR_NAME_BASE + idx
        dsid = P2B_FS_STR_DESC_BASE + idx
        lines.append(
            f"    0x{FILM_SIM_ICON_ID:08x}u, 0x{thumb:08x}u, 0x{sid:08x}u, 0x{dsid:08x}u, 0x{bar:08x}u, "
            "0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u, "
            "0x00000000u, 0x00000000u,"
        )
    lines.append("};")
    lines.append("")
    return "\n".join(lines)


def generate_linker_script() -> str:
    return f"""ENTRY(zqp1_header)
MEMORY
{{
    ZQP1_DATA (r)   : ORIGIN = 0x{REGION_A_BASE:08x}, LENGTH = 0x{REGION_A_SIZE:08x}
    ZQP1_CODE (rwx) : ORIGIN = 0x{REGION_B_BASE:08x}, LENGTH = 0x{REGION_B_SIZE:08x}
}}

SECTIONS
{{
    .zqp1_data : ALIGN(4)
    {{
        __zqp1_data_start = .;
        KEEP(*(.rodata.zqp1_pack))
        KEEP(*(.rodata.zqp1_ui))
        . = ALIGN(4);
        __zqp1_data_end = .;
    }} > ZQP1_DATA

    .zqp1_code : ALIGN(4)
    {{
        __zqp1_code_start = .;
        KEEP(*(.text.zqp1_trampolines))
        KEEP(*(.rodata.zqp1_iq))
        *(.text .text.*)
        *(.rodata .rodata.*)
        . = ALIGN(4);
        *(.data .data.*)
        . = ALIGN(4);
        __zqp1_code_end = .;
    }} > ZQP1_CODE

    .zqp1_bss (NOLOAD) : ALIGN(4)
    {{
        __zqp1_bss_start = .;
        *(.bss .bss.* COMMON)
        . = ALIGN(4);
        __zqp1_bss_end = .;
    }} > ZQP1_CODE

    /DISCARD/ :
    {{
        *(.ARM.exidx* .ARM.extab* .ARM.attributes .comment .note*)
    }}
}}
"""


def compile_and_link(work_dir: Path) -> dict[str, Any]:
    pack, names, descs = load_active50_inputs()
    gen_c = work_dir / "zqp1_ui_data.c"
    gen_c.write_text(generate_ui_data_c(pack, names, descs), encoding="utf-8")

    ld_script = work_dir / "zqp1.ld"
    ld_script.write_text(generate_linker_script(), encoding="utf-8")

    cflags = [
        "clang",
        "--target=armv7a-none-eabi",
        "-mcpu=cortex-a7",
        "-mthumb",
        "-mfloat-abi=soft",
        "-Oz",
        "-std=c99",
        "-ffreestanding",
        "-fno-builtin",
        "-fno-stack-protector",
        "-ffunction-sections",
        "-fdata-sections",
        "-Wall",
        "-Wextra",
        "-Werror",
        "-DZQ_EXTENDED_FORMAT=1",
        f"-I{REPO_ROOT / 'standalone'}",
        "-c",
    ]

    objs: list[Path] = []
    for rel in C_SOURCES:
        src = REPO_ROOT / rel
        obj = work_dir / (src.stem + ".o")
        subprocess.run(cflags + [str(src), "-o", str(obj)], check=True)
        objs.append(obj)

    gen_obj = work_dir / "zqp1_ui_data.o"
    subprocess.run(cflags + [str(gen_c), "-o", str(gen_obj)], check=True)
    objs.append(gen_obj)

    for rel in ASM_SOURCES:
        src = REPO_ROOT / rel
        obj = work_dir / (src.stem + ".o")
        subprocess.run(
            [
                "arm-none-eabi-as",
                "-march=armv7-a",
                "-mcpu=cortex-a7",
                str(src),
                "-o",
                str(obj),
            ],
            check=True,
        )
        objs.append(obj)

    elf_path = work_dir / "zqp1_active50.elf"
    map_path = work_dir / "zqp1_active50.map"
    subprocess.run(
        [
            "arm-none-eabi-ld",
            "-T",
            str(ld_script),
            "--gc-sections",
            "--no-undefined",
            "-Map",
            str(map_path),
            "-o",
            str(elf_path),
        ]
        + [str(o) for o in objs],
        check=True,
    )

    # Extract symbols
    nm_out = subprocess.run(
        ["arm-none-eabi-nm", "-n", str(elf_path)],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    syms: dict[str, int] = {}
    for line in nm_out.splitlines():
        parts = line.split()
        if len(parts) == 3:
            if parts[1] == "U":
                raise RuntimeError(f"Undefined symbol in linked ELF: {parts[2]}")
            syms[parts[2]] = int(parts[0], 16)

    # Extract raw section binaries
    reg_a_bin = work_dir / "region_a.bin"
    reg_b_bin = work_dir / "region_b.bin"
    subprocess.run(
        [
            "arm-none-eabi-objcopy",
            "-O",
            "binary",
            "--only-section=.zqp1_data",
            str(elf_path),
            str(reg_a_bin),
        ],
        check=True,
    )
    subprocess.run(
        [
            "arm-none-eabi-objcopy",
            "-O",
            "binary",
            "--only-section=.zqp1_code",
            str(elf_path),
            str(reg_b_bin),
        ],
        check=True,
    )

    data_bytes = reg_a_bin.read_bytes()
    code_bytes = reg_b_bin.read_bytes()

    data_start = syms["__zqp1_data_start"]
    data_end = syms["__zqp1_data_end"]
    code_start = syms["__zqp1_code_start"]
    code_end = syms["__zqp1_code_end"]
    bss_start = syms["__zqp1_bss_start"]
    bss_end = syms["__zqp1_bss_end"]

    # Strict bounds & non-overlap validation
    assert data_start == REGION_A_BASE
    assert data_end <= PRELOAD_GAP_LO
    assert len(data_bytes) == data_end - data_start
    assert code_start == REGION_B_BASE
    assert code_end <= bss_start
    assert bss_end <= REGION_B_BASE + REGION_B_SIZE
    assert len(code_bytes) == code_end - code_start

    # Verify trampolines & header match linked symbols
    tramp_addrs = {name: syms[name] for name, _, _, _ in HOOK_SITES}
    if code_bytes[:8] != b"ZQP2FS5\x00":
        raise RuntimeError("Missing ZQP2FS5 header magic at Region B start")

    # Fail-closed ARM/Thumb interworking & zero-VFP audit on linked ELF
    dis_out = subprocess.run(
        ["arm-none-eabi-objdump", "-d", str(elf_path)],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    if re.search(
        r"\b(vldr|vstr|vmov|vadd|vsub|vmul|vmla|vdiv|vcvt|vpush|vpop|fld|fst|fadd|fmul)\b",
        dis_out,
    ):
        raise RuntimeError("VFP/NEON instruction found in linked ELF (forbidden)")

    sym_isa: dict[str, str] = {}
    cur_sym: str | None = None
    dis_lines = dis_out.splitlines()
    for line in dis_lines:
        m_sym = re.match(r"^([0-9a-f]{8}) <([^>]+)>:", line)
        if m_sym:
            cur_sym = m_sym.group(2)
            continue
        m_ins = re.match(r"^\s+([0-9a-f]+):\s+([0-9a-f]+(?:\s+[0-9a-f]+)?)\s+(\S+)", line)
        if m_ins and cur_sym and cur_sym not in sym_isa:
            enc = m_ins.group(2).strip()
            sym_isa[cur_sym] = "ARM" if (len(enc) == 8 and " " not in enc) else "THUMB"

    for line in dis_lines:
        m_call = re.match(
            r"^\s+([0-9a-f]+):\s+([0-9a-f]+(?:\s+[0-9a-f]+)?)\s+(blx|bl)\s+([0-9a-f]+)\s+<([^>+]+)>",
            line,
        )
        if not m_call:
            continue
        addr_hex, enc, op, _tgt, callee = m_call.groups()
        caller_isa = "ARM" if (len(enc.strip()) == 8 and " " not in enc.strip()) else "THUMB"
        callee_isa = sym_isa.get(callee)
        if callee_isa is None:
            raise RuntimeError(f"Unknown callee ISA for {callee} at 0x{addr_hex}")
        need_blx = caller_isa != callee_isa
        if need_blx != (op == "blx"):
            raise RuntimeError(
                f"ARM/Thumb interworking bug at 0x{addr_hex}: "
                f"{caller_isa} `{op}` -> {callee_isa} <{callee}>"
            )

    return {
        "elf_path": elf_path,
        "map_path": map_path,
        "data_bytes": data_bytes,
        "code_bytes": code_bytes,
        "symbols": syms,
        "tramp_addrs": tramp_addrs,
        "layout": {
            "region_a_base": f"0x{data_start:08x}",
            "region_a_end": f"0x{data_end:08x}",
            "region_a_used_bytes": data_end - data_start,
            "region_a_free_bytes": (REGION_A_BASE + REGION_A_SIZE) - data_end,
            "preload_gap_preserved": f"0x{PRELOAD_GAP_LO:08x}..0x{PRELOAD_GAP_HI:08x}",
            "region_b_code_base": f"0x{code_start:08x}",
            "region_b_code_end": f"0x{code_end:08x}",
            "region_b_code_bytes": code_end - code_start,
            "region_b_bss_base": f"0x{bss_start:08x}",
            "region_b_bss_end": f"0x{bss_end:08x}",
            "region_b_bss_bytes": bss_end - bss_start,
            "region_b_free_bytes": (REGION_B_BASE + REGION_B_SIZE) - bss_end,
            "total_used_bytes": (data_end - data_start) + (bss_end - code_start),
            "total_window_usable_bytes": REGION_A_SIZE + REGION_B_SIZE,
            "total_free_bytes": (REGION_A_SIZE + REGION_B_SIZE)
            - ((data_end - data_start) + (bss_end - code_start)),
        },
        "pack_sha256": EXPECTED_PACK_SHA256,
        "recipe_count": len(names),
        "first_recipe": names[0],
        "last_recipe": names[-1],
        "custom_filmsims": [n for _t, n, _d, _th, _b in P2B_CUSTOM_FILMSIMS],
    }


def patch_firmware(
    in_path: Path, out_path: Path, manifest_path: Path | None, save_elf: Path | None
) -> dict[str, Any]:
    raw = in_path.read_bytes()
    if len(raw) != OWNER_FULL_SIZE:
        raise RuntimeError(f"Expected {OWNER_FULL_SIZE} bytes, got {len(raw)}")
    in_sha = sha256_bytes(raw)
    if in_sha != OWNER_FULL_SHA256:
        raise RuntimeError(
            f"Input SHA-256 mismatch: {in_sha} != {OWNER_FULL_SHA256}"
        )

    with tempfile.TemporaryDirectory(prefix="zqp1_build_") as td:
        work = Path(td)
        res = compile_and_link(work)
        if save_elf is not None:
            save_elf.parent.mkdir(parents=True, exist_ok=True)
            save_elf.write_bytes(res["elf_path"].read_bytes())

        buf = bytearray(raw)

        # 1. Verify all target zero caves (Region A, Region B code + BSS) are 100% 0x00
        data_bytes: bytes = res["data_bytes"]
        code_bytes: bytes = res["code_bytes"]
        bss_end = res["symbols"]["__zqp1_bss_end"]

        if any(b != 0 for b in buf[REGION_A_BASE : REGION_A_BASE + len(data_bytes)]):
            raise RuntimeError("Region A target range in ffboot.bin is NOT all-zero")
        if any(b != 0 for b in buf[REGION_B_BASE : bss_end]):
            raise RuntimeError("Region B target range in ffboot.bin is NOT all-zero")

        # 2. Verify and patch L2 allocator cap (0x00058264: cmp r3, #512 -> #480)
        orig_l2 = struct.unpack_from("<I", buf, ADDR_L2_CAP)[0]
        if orig_l2 != ORIG_L2_CAP:
            raise RuntimeError(
                f"L2 cap word mismatch at 0x{ADDR_L2_CAP:08x}: "
                f"0x{orig_l2:08x} != 0x{ORIG_L2_CAP:08x}"
            )
        struct.pack_into("<I", buf, ADDR_L2_CAP, NEW_L2_CAP)

        # 3a. Verify stock I.Q. tables bit-for-bit and patch 0x00E70C30/0x00E70C34
        expected_iq_rows = b"".join(
            struct.pack("<2I", tok, child) for tok, child in STOCK_IQ_ROWS
        ) + struct.pack("<2I", 0x7FFFFFFE, 0)
        if raw[ORIG_IQ_ROWS_ADDR : ORIG_IQ_ROWS_ADDR + len(expected_iq_rows)] != expected_iq_rows:
            raise RuntimeError("Stock I.Q. row table at 0x00E8A164 mismatch!")
        expected_iq_disp = b"".join(
            struct.pack("<12I", STOCK_IQ_DISP_ICON, sid, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
            for sid in STOCK_IQ_DISP_STR_IDS
        )
        if raw[ORIG_IQ_DISP_ADDR : ORIG_IQ_DISP_ADDR + len(expected_iq_disp)] != expected_iq_disp:
            raise RuntimeError("Stock I.Q. display table at 0x00E67544 mismatch!")

        orig_iq_rows_ptr = struct.unpack_from("<I", buf, ADDR_IQ_ROWS_PTR)[0]
        orig_iq_disp_ptr = struct.unpack_from("<I", buf, ADDR_IQ_DISP_PTR)[0]
        if orig_iq_rows_ptr != ORIG_IQ_ROWS_ADDR or orig_iq_disp_ptr != ORIG_IQ_DISP_ADDR:
            raise RuntimeError(
                f"Stock I.Q. descriptor ptr mismatch: "
                f"rows=0x{orig_iq_rows_ptr:08x}, disp=0x{orig_iq_disp_ptr:08x}"
            )
        new_iq_rows_ptr = res["symbols"]["g_zqp1_iq_rows"]
        new_iq_disp_ptr = res["symbols"]["g_zqp1_iq_disp"]
        struct.pack_into("<I", buf, ADDR_IQ_ROWS_PTR, new_iq_rows_ptr)
        struct.pack_into("<I", buf, ADDR_IQ_DISP_PTR, new_iq_disp_ptr)

        # 3b. Verify stock Fn3 & I.Q. Film Simulation tables bit-for-bit and patch ptrs
        exp_fn3_rows = b"".join(
            struct.pack("<2I", tok, sub) for tok, sub in STOCK_FN3_FS_ROWS
        ) + struct.pack("<2I", 0x7FFFFFFE, 0)
        if raw[ORIG_FN3_FS_ROWS_ADDR : ORIG_FN3_FS_ROWS_ADDR + len(exp_fn3_rows)] != exp_fn3_rows:
            raise RuntimeError("Stock Fn3 FilmSim row table at 0x00E7E9D8 mismatch!")
        exp_fn3_disp = b"".join(
            struct.pack("<12I", icon, 0, sid, dsid, bar, 0, 0, 0, 0, 0, 0, 0)
            for icon, _th, sid, dsid, bar in STOCK_FS_DISP_5W
        )
        if raw[ORIG_FN3_FS_DISP_ADDR : ORIG_FN3_FS_DISP_ADDR + len(exp_fn3_disp)] != exp_fn3_disp:
            raise RuntimeError("Stock Fn3 FilmSim disp table at 0x00E67B44 mismatch!")

        exp_iq_fs_rows = b"".join(
            struct.pack("<2I", tok, sub) for tok, sub in STOCK_IQ_FS_ROWS
        ) + struct.pack("<2I", 0x7FFFFFFE, 0)
        if raw[ORIG_IQ_FS_ROWS_ADDR : ORIG_IQ_FS_ROWS_ADDR + len(exp_iq_fs_rows)] != exp_iq_fs_rows:
            raise RuntimeError("Stock I.Q. FilmSim row table at 0x00E6CE48 mismatch!")
        exp_iq_fs_disp = b"".join(
            struct.pack("<12I", icon, th, sid, dsid, bar, 0, 0, 0, 0, 0, 0, 0)
            for icon, th, sid, dsid, bar in STOCK_FS_DISP_5W
        )
        if raw[ORIG_IQ_FS_DISP_ADDR : ORIG_IQ_FS_DISP_ADDR + len(exp_iq_fs_disp)] != exp_iq_fs_disp:
            raise RuntimeError("Stock I.Q. FilmSim disp table at 0x00E83FAC mismatch!")

        menu_ptr_patches: list[tuple[str, int, int, int]] = [
            ("iq_rows_ptr",     ADDR_IQ_ROWS_PTR,     ORIG_IQ_ROWS_ADDR,     new_iq_rows_ptr),
            ("iq_disp_ptr",     ADDR_IQ_DISP_PTR,     ORIG_IQ_DISP_ADDR,     new_iq_disp_ptr),
            ("fn3_fs_rows_ptr", ADDR_FN3_FS_ROWS_PTR, ORIG_FN3_FS_ROWS_ADDR, res["symbols"]["g_zqp2_fn3_fs_rows"]),
            ("fn3_fs_disp_ptr", ADDR_FN3_FS_DISP_PTR, ORIG_FN3_FS_DISP_ADDR, res["symbols"]["g_zqp2_fn3_fs_disp"]),
            ("iq_fs_rows_ptr",  ADDR_IQ_FS_ROWS_PTR,  ORIG_IQ_FS_ROWS_ADDR,  res["symbols"]["g_zqp2_iq_fs_rows"]),
            ("iq_fs_disp_ptr",  ADDR_IQ_FS_DISP_PTR,  ORIG_IQ_FS_DISP_ADDR,  res["symbols"]["g_zqp2_iq_fs_disp"]),
        ]
        for label, site, expect, new_val in menu_ptr_patches[2:]:
            got = struct.unpack_from("<I", buf, site)[0]
            if got != expect:
                raise RuntimeError(
                    f"Descriptor ptr mismatch for {label} at 0x{site:08x}: "
                    f"0x{got:08x} != 0x{expect:08x}"
                )
            struct.pack_into("<I", buf, site, new_val)

        # 4. Verify and patch all 9 clean function hooks
        hook_records = []
        for sym_name, addr, expected_words, mode in HOOK_SITES:
            target = res["tramp_addrs"][sym_name]
            actual = [
                struct.unpack_from("<I", buf, addr + 4 * i)[0]
                for i in range(len(expected_words))
            ]
            if actual != expected_words:
                raise RuntimeError(
                    f"Prologue mismatch at 0x{addr:08x} ({sym_name}): "
                    f"{[hex(x) for x in actual]} != {[hex(x) for x in expected_words]}"
                )
            if mode == "b":
                patched = [encode_b(addr, target)]
            elif mode == "ldr_pc":
                patched = [0xE51FF004, target]  # ldr pc, [pc, #-4]; .word target
            else:
                raise ValueError(f"Unknown hook mode: {mode}")
            for i, w in enumerate(patched):
                struct.pack_into("<I", buf, addr + 4 * i, w)
            hook_records.append(
                {
                    "symbol": sym_name,
                    "site": f"0x{addr:08x}",
                    "target": f"0x{target:08x}",
                    "mode": mode,
                    "original_words": [f"0x{w:08x}" for w in expected_words],
                    "patched_words": [f"0x{w:08x}" for w in patched],
                }
            )

        # 5. Copy linked Region A (.zqp1_data) and Region B (.zqp1_code) into zero caves
        buf[REGION_A_BASE : REGION_A_BASE + len(data_bytes)] = data_bytes
        buf[REGION_B_BASE : REGION_B_BASE + len(code_bytes)] = code_bytes

        # 6. Double-check Owner Full preload gap [0x103000..0x103200) and Fn3 button dispatch untouched
        if buf[PRELOAD_GAP_LO:PRELOAD_GAP_HI] != raw[PRELOAD_GAP_LO:PRELOAD_GAP_HI]:
            raise RuntimeError("Owner Full preload gap was unexpectedly modified!")
        for fn3_addr in (0x00BEDC2C, 0x014AD610, 0x00BEC034):
            if buf[fn3_addr : fn3_addr + 4] != raw[fn3_addr : fn3_addr + 4]:
                raise RuntimeError(f"Stock Fn3 dispatch site 0x{fn3_addr:08x} was modified!")

        out_bytes = bytes(buf)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(out_bytes)
        out_sha = sha256_bytes(out_bytes)

        manifest = {
            "build_type": "x100f_212_p1_iq_menu_p2b_native_filmsims",
            "entry_points": [
                "Fn3 & I.Q. -> FILM SIMULATION (9 stock + 5 P2-B hardware ISP FilmSims)",
                "I.Q. -> Page 3 -> [17] RECIPE LIBRARY (50 resident recipes)",
            ],
            "custom_filmsims": res["custom_filmsims"],
            "input_size": len(raw),
            "input_sha256": in_sha,
            "output_size": len(out_bytes),
            "output_sha256": out_sha,
            "pack_sha256": res["pack_sha256"],
            "recipe_count": res["recipe_count"],
            "first_recipe": res["first_recipe"],
            "last_recipe": res["last_recipe"],
            "l2_cap_patch": {
                "site": f"0x{ADDR_L2_CAP:08x}",
                "original": f"0x{ORIG_L2_CAP:08x}",
                "patched": f"0x{NEW_L2_CAP:08x}",
            },
            "menu_descriptor_patches": [
                {
                    "field": label,
                    "site": f"0x{site:08x}",
                    "original": f"0x{expect:08x}",
                    "patched": f"0x{new_val:08x}",
                }
                for label, site, expect, new_val in menu_ptr_patches
            ],
            "hooks": hook_records,
            "layout": res["layout"],
            "region_a_sha256": sha256_bytes(data_bytes),
            "region_b_code_sha256": sha256_bytes(code_bytes),
            "safety_invariants": {
                "nvram_writes": 0,
                "c1_c7_writes": 0,
                "nor_flash_writes": 0,
                "iq_db_ram_mutated": False,
                "custom_wb_writes": 0,
                "fn3_dispatch_stock_untouched": True,
                "preload_gap_preserved": True,
                "hardware_tested": False,
            },
        }
        if manifest_path is not None:
            manifest_path.parent.mkdir(parents=True, exist_ok=True)
            manifest_path.write_text(
                json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
            )
        return manifest


def cmd_check_link(args: argparse.Namespace) -> int:
    with tempfile.TemporaryDirectory(prefix="zqp1_check_") as td:
        res = compile_and_link(Path(td))
        out = {
            "status": "LINK_OK",
            "layout": res["layout"],
            "trampolines": {k: f"0x{v:08x}" for k, v in res["tramp_addrs"].items()},
            "pack_sha256": res["pack_sha256"],
            "recipe_count": res["recipe_count"],
            "first_recipe": res["first_recipe"],
            "last_recipe": res["last_recipe"],
        }
        print(json.dumps(out, indent=2))
    return 0


def cmd_build(args: argparse.Namespace) -> int:
    manifest = patch_firmware(
        Path(args.in_fw),
        Path(args.out_fw),
        Path(args.manifest) if args.manifest else None,
        Path(args.save_elf) if args.save_elf else None,
    )
    print(json.dumps(manifest, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Deterministic ARM32 P1 Active-50 builder for X100F 2.12"
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_chk = sub.add_parser(
        "check-link",
        help="Compile and link ARM32 payload into 32 KiB window without needing firmware",
    )
    p_chk.set_defaults(func=cmd_check_link)

    p_bld = sub.add_parser(
        "build",
        help="Build private P1 Active-50 ffboot binary from verified Owner Full ffboot.bin",
    )
    p_bld.add_argument("--in", dest="in_fw", required=True, help="Owner Full ffboot.bin")
    p_bld.add_argument("--out", dest="out_fw", required=True, help="Output P1 ffboot.bin")
    p_bld.add_argument("--manifest", help="Optional JSON manifest output path")
    p_bld.add_argument("--save-elf", help="Optional linked ELF output for objdump audit")
    p_bld.set_defaults(func=cmd_build)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
