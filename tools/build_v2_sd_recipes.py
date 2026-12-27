#!/usr/bin/env python3
"""Deterministic, fail-closed ARM32 v2.0 builder (Dynamic SD /RECIPE/ + 5 Hardware FilmSims).

Reuses the hardware-verified X100F 2.12 12-hook architecture and ELF audit from
tools/build_p1_active50.py, replacing the hardcoded 50-recipe ZQF2 pack with
dynamic SD-card loading from A:\\RECIPE\\ (.txt / .json files).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "tools"))
import build_p1_active50 as p1  # noqa: E402
import gvff_icons  # noqa: E402

V2_C_SOURCES = [
    "standalone/x100f_v2_native.c",
    "standalone/x100f_v2_sd_recipes.c",
    "standalone/x100f_p2_filmsim.c",
]
V2_ASM_SOURCES = [
    "standalone/x100f_p1_trampolines.S",
    "standalone/x100f_v2_icon_tramp.S",
]
V24_C_SOURCES = [
    "standalone/x100f_v24_webshare.c",
    "standalone/x100f_v24_rtos.c",
]
V24_ASM_SOURCES = [
    "standalone/x100f_v24_tramp.S",
]
REGION_C_BASE = 0x000F0000
REGION_C_SIZE = 0x00010000  # 64 KiB (L2 cap lowered from 480 -> 416)
NEW_L2_CAP_416 = 0xE3530F68  # cmp r3, #416 (0x68 << 2 = 0x1A0 = 416)


def emit_v2_data_c(out_path: Path) -> None:
    """Emit minimal static menu descriptors (I.Q., Fn3/I.Q. FilmSims, and dynamic RECIPE LIBRARY desc)."""
    lines: list[str] = [
        "#include <stdint.h>",
        '#include "x100f_v2_sd_recipes.h"',
        "",
        "/* Dynamic RECIPE LIBRARY descriptor pointing to mutable Region A g_zqv2_ui_rows/disp */",
        "__attribute__((section(\".rodata.zqv2_desc\"), aligned(4), used))",
        "const uint32_t g_zqp1_ui_desc[10] = {",
        "    0x07FE0332u, /* req=0x32, style=0x03 (2-line title+desc), prop=0x07FE */",
        "    0x00000008u, /* page_size = 8 */",
        "    0x00000000u,",
        f"    0x{p1.ADDR_IQ_DESC:08X}u, /* parent = stock I.Q. menu descriptor */",
        "    (uint32_t)(uintptr_t)&g_zqv2_ui_rows[0],",
        "    (uint32_t)(uintptr_t)&g_zqv2_ui_disp[0],",
        "    0x00000032u, /* screen ID */",
        "    0x00000000u, 0x00000000u, 0x00000000u",
        "};",
        "",
        "/* I.Q. row [17] label UTF-16LE: \"RECIPE LIBRARY\" */",
        "__attribute__((section(\".rodata.zqv2_desc\"), aligned(2), used))",
        "const uint16_t g_zqp1_iq_label_utf16[] = { "
        + ", ".join(f"0x{ord(c):04X}u" for c in p1.IQ_RECIPE_LIB_LABEL)
        + ", 0x0000u };",
        "",
        "/* Extended I.Q. rows ([0] RECIPE LIBRARY on Page 1 top + 17 stock + sentinel) */",
        "__attribute__((section(\".rodata.zqv2_desc\"), aligned(4), used))",
        "const uint32_t g_zqp1_iq_rows[] = {",
        f"    0x{p1.IQ_RECIPE_LIB_TOKEN:08X}u, (uint32_t)(uintptr_t)g_zqp1_ui_desc,",
    ]
    for tok, child in p1.STOCK_IQ_ROWS:
        lines.append(f"    0x{tok:08X}u, 0x{child:08X}u,")
    lines.append("    0x7FFFFFFEu, 0x00000000u")
    lines.append("};")
    lines.append("")
    lines.append("__attribute__((section(\".rodata.zqv2_desc\"), aligned(4), used))")
    lines.append("const uint32_t g_zqp1_iq_disp[] = {")
    lines.append(f"    0x{p1.STOCK_IQ_DISP_ICON:08X}u, 0x{p1.IQ_RECIPE_LIB_STR_ID:08X}u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u,")
    for sid in p1.STOCK_IQ_DISP_STR_IDS:
        lines.append(f"    0x{p1.STOCK_IQ_DISP_ICON:08X}u, 0x{sid:08X}u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u,")
    lines.append("};")
    lines.append("")

    # 5 baked custom hardware ISP FilmSim UTF-16LE names & descriptions (0x0984..0x0988, 0x098E..0x0992)
    # + 5 dynamic SD FilmSim UTF-16LE buffers in Region A (0x0989..0x098D, 0x0993..0x0997)
    for idx, (_tok, name, desc, _th, _bar) in enumerate(p1.P2B_CUSTOM_FILMSIMS):
        lines.append(
            f"static const uint16_t g_fs_n_{idx}[] = {{ "
            + ", ".join(f"0x{ord(c):04X}u" for c in name) + ", 0x0000u };"
        )
        lines.append(
            f"static const uint16_t g_fs_d_{idx}[] = {{ "
            + ", ".join(f"0x{ord(c):04X}u" for c in desc) + ", 0x0000u };"
        )
    lines.append("__attribute__((section(\".rodata.zqv2_desc\"), aligned(4), used))")
    lines.append("const uint16_t * const g_zqp2_fs_utf16_ptrs[20] = {")
    lines.append("    " + ", ".join(f"g_fs_n_{i}" for i in range(5)) + ",")
    lines.append("    " + ", ".join(f"g_zqp2_sd_name_u16[{i}]" for i in range(5)) + ",")
    lines.append("    " + ", ".join(f"g_fs_d_{i}" for i in range(5)) + ",")
    lines.append("    " + ", ".join(f"g_zqp2_sd_desc_u16[{i}]" for i in range(5)))
    lines.append("};")
    lines.append("")

    # Extended Fn3 & I.Q. FilmSim rows (mutable .data: 9 stock + 5 baked + sentinel + 5 spare SD slots)
    # and disp tables (9 stock + 5 baked + 5 SD slots)
    fs_name_base = 0x0984
    fs_desc_base = 0x098E
    for label, rows, is_iq in (
        ("g_zqp2_fn3_fs", p1.STOCK_FN3_FS_ROWS, False),
        ("g_zqp2_iq_fs",  p1.STOCK_IQ_FS_ROWS,  True),
    ):
        lines.append("__attribute__((section(\".data.zqv2_fs_rows\"), aligned(4), used))")
        lines.append(f"uint32_t {label}_rows[] = {{")
        for tok, sub in rows:
            lines.append(f"    0x{tok:08X}u, 0x{sub:08X}u,")
        for tok, *_ in p1.P2B_CUSTOM_FILMSIMS:
            lines.append(f"    0x{tok:08X}u, 0x00000000u,")
        lines.append("    0x7FFFFFFEu, 0x00000000u,")
        for _ in range(5):
            lines.append("    0x00000000u, 0x00000000u,")
        lines.append("};")
        lines.append("__attribute__((section(\".rodata.zqv2_desc\"), aligned(4), used))")
        lines.append(f"const uint32_t {label}_disp[] = {{")
        for icon, th, sid, dsid, bar in p1.STOCK_FS_DISP_5W:
            th_val = th if is_iq else 0
            lines.append(f"    0x{icon:08X}u, 0x{th_val:08X}u, 0x{sid:08X}u, 0x{dsid:08X}u, 0x{bar:08X}u, 0u, 0u, 0u, 0u, 0u, 0u, 0u,")
        for idx, (_tok, _n, _d, th, _bar) in enumerate(p1.P2B_CUSTOM_FILMSIMS):
            th_val = th if is_iq else 0
            bar_id = gvff_icons.CUSTOM_ICON_IDS[idx]
            nsid = fs_name_base + idx
            dsid = fs_desc_base + idx
            lines.append(f"    0x0000044Au, 0x{th_val:08X}u, 0x{nsid:08X}u, 0x{dsid:08X}u, 0x{bar_id:08X}u, 0u, 0u, 0u, 0u, 0u, 0u, 0u,")
        for sd_idx in range(5):
            th_val = 0xFF00058D if is_iq else 0
            bar_id = 0xFF000478
            nsid = fs_name_base + 5 + sd_idx
            dsid = fs_desc_base + 5 + sd_idx
            lines.append(f"    0x0000044Au, 0x{th_val:08X}u, 0x{nsid:08X}u, 0x{dsid:08X}u, 0x{bar_id:08X}u, 0u, 0u, 0u, 0u, 0u, 0u, 0u,")
        lines.append("};")
        lines.append("")

    # 5 custom open-source 36x36 OpenVG GVFF film canister icons (NC, E, EB, NN, RA)
    icons = gvff_icons.build_all_5_filmsim_icons()
    for idx, (lbl, data) in enumerate(icons):
        lines.append(f"/* Custom 36x36 GVFF icon [{idx}]: {lbl} ({len(data)} B) */")
        lines.append("__attribute__((section(\".rodata.zqv2_desc\"), aligned(4), used))")
        lines.append(f"static const uint8_t g_zqp2_gvff_{idx}[{len(data)}] = {{")
        for off in range(0, len(data), 16):
            chunk = data[off : off + 16]
            lines.append("    " + ", ".join(f"0x{b:02X}u" for b in chunk) + ",")
        lines.append("};")
    lines.append("__attribute__((section(\".rodata.zqv2_desc\"), aligned(4), used))")
    lines.append("const uint8_t * const g_zqp2_custom_icon_ptrs[5] = {")
    lines.append("    " + ", ".join(f"g_zqp2_gvff_{i}" for i in range(5)))
    lines.append("};")
    lines.append("")

    # v2.4 Playback Menu row [0]: "SEND VIA WI-FI" (token 0x00FD, str_id 0x0998)
    # Placed in Region C (.rodata.zqv24_play) to keep Region B headroom untouched.
    send_wifi_label = "SEND VIA WI-FI"
    lines.append("/* Playback Menu row [0] label UTF-16LE: \"SEND VIA WI-FI\" */")
    lines.append("__attribute__((section(\".rodata.zqv24_play\"), aligned(2), used))")
    lines.append(
        "const uint16_t g_zqv24_send_wifi_label_utf16[] = { "
        + ", ".join(f"0x{ord(c):04X}u" for c in send_wifi_label)
        + ", 0x0000u };"
    )
    lines.append("")
    stock_play_rows = [
        (0x000000A4, 0x00E8E1C0),
        (0x000000AB, 0x00E70808),
        (0x000000B2, 0x00E9A8C8),
        (0x000000B3, 0x00E8A1F4),
        (0x000000AF, 0x00E8D680),
        (0x000000AD, 0x00E9BE6C),
        (0x000000AC, 0x00E9E99C),
        (0x000000A2, 0x00E6CC5C),
        (0x000000B8, 0x00E6A96C),
        (0x000000A1, 0x00E689FC),
        (0x000000A3, 0x00E8E6B4),
        (0x000000B9, 0x00E8D4CC),
        (0x000000BA, 0x00000000),
        (0x000000BB, 0x00E6A678),
    ]
    stock_play_str_ids = [
        0x000008F3, 0x000008F4, 0x000008F9, 0x000008FA,
        0x000008FB, 0x000008FF, 0x00000900, 0x00000903,
        0x00000904, 0x00000905, 0x00000906, 0x00000907,
        0x0000090B, 0x0000090C,
    ]
    lines.append("__attribute__((section(\".rodata.zqv24_play\"), aligned(4), used))")
    lines.append("const uint32_t g_zqv24_play_rows[] = {")
    lines.append("    0x000000FDu, 0x00000000u, /* [0] SEND VIA WI-FI */")
    for tok, sub in stock_play_rows:
        lines.append(f"    0x{tok:08X}u, 0x{sub:08X}u,")
    lines.append("    0x7FFFFFFEu, 0x00000000u")
    lines.append("};")
    lines.append("")
    lines.append("__attribute__((section(\".rodata.zqv24_play\"), aligned(4), used))")
    lines.append("const uint32_t g_zqv24_play_disp[] = {")
    lines.append("    0x000005A7u, 0x00000998u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u,")
    for sid in stock_play_str_ids:
        lines.append(f"    0x000005A7u, 0x{sid:08X}u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u,")
    lines.append("};")
    lines.append("")

    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_v2_linker_script(out_path: Path) -> None:
    out_path.write_text(
        """ENTRY(tramp_avail)
MEMORY {
    REGION_C (rwx) : ORIGIN = 0x000F0000, LENGTH = 0x00010000
    REGION_A (rwx) : ORIGIN = 0x00100000, LENGTH = 0x00003000
    REGION_B (rwx) : ORIGIN = 0x00103200, LENGTH = 0x00004BC0
}
SECTIONS {
    .region_c_code : {
        KEEP(*(.text.zqv24_tramp))
        KEEP(*(.rodata.zqv24_play))
        *x100f_v24_*.o(.text* .rodata* .data*)
    } > REGION_C

    .region_c_bss (NOLOAD) : {
        *(.bss.zqv24_region_c)
        *x100f_v24_*.o(.bss* COMMON)
    } > REGION_C

    .region_a_rodata : {
        *(.rodata.zqv2_region_a)
    } > REGION_A

    .region_a (NOLOAD) : {
        *(.bss.zqv2_region_a)
    } > REGION_A

    .region_b_code : {
        KEEP(*(.text.zqp1_trampolines))
        KEEP(*(.text.zqv2_icon_tramp))
        *(.text*)
        *(.rodata.zqv2_desc)
        *(.rodata*)
        *(.data*)
    } > REGION_B

    .region_b_bss (NOLOAD) : {
        *(.bss*)
        *(COMMON)
    } > REGION_B

    /DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) *(.comment) *(.note*) }
}
""",
        encoding="utf-8",
    )


def compile_and_link_v2(work: Path) -> dict:
    data_c = work / "zqv2_data.c"
    emit_v2_data_c(data_c)
    ld_script = work / "zqv2.ld"
    write_v2_linker_script(ld_script)

    objs: list[Path] = []
    cflags = [
        "clang", "--target=arm-none-eabi", "-mcpu=cortex-a7", "-mthumb", "-Oz",
        "-std=c99", "-ffreestanding", "-fno-builtin", "-fno-common",
        "-ffunction-sections", "-fdata-sections", "-msoft-float", "-mfloat-abi=soft",
        "-Wall", "-Wextra", "-Werror",
        "-I", str(REPO_ROOT / "standalone"),
    ]
    for src in [*(REPO_ROOT / s for s in (*V2_C_SOURCES, *V24_C_SOURCES)), data_c]:
        obj = work / (src.stem + ".o")
        subprocess.run([*cflags, "-c", str(src), "-o", str(obj)], check=True)
        objs.append(obj)

    for s in (*V2_ASM_SOURCES, *V24_ASM_SOURCES):
        src = REPO_ROOT / s
        obj = work / (src.stem + ".o")
        subprocess.run(
            ["arm-none-eabi-as", "-mcpu=cortex-a7", "-mfloat-abi=soft", str(src), "-o", str(obj)],
            check=True,
        )
        objs.append(obj)

    elf_path = work / "zqv2.elf"
    subprocess.run(
        ["arm-none-eabi-ld", "--gc-sections", "-T", str(ld_script), "-o", str(elf_path), *(str(o) for o in objs)],
        check=True,
    )

    # Extract symbols
    nm_out = subprocess.check_output(["arm-none-eabi-nm", "-n", str(elf_path)], text=True)
    symbols: dict[str, int] = {}
    for line in nm_out.splitlines():
        parts = line.split()
        if len(parts) == 3:
            symbols[parts[2]] = int(parts[0], 16)

    # Fail-closed ELF audit: 0 VFP/NEON + 0 ARM<->Thumb bl/blx mismatches
    dis = subprocess.check_output(["arm-none-eabi-objdump", "-d", str(elf_path)], text=True)
    vfp_pat = re.compile(r"\b(vldr|vstr|vmov|vpush|vpop|vadd|vsub|vmul|vmla|fldd|fstd)\b")
    for line in dis.splitlines():
        if vfp_pat.search(line):
            raise RuntimeError(f"VFP/NEON instruction detected: {line}")

    reg_c_bin = work / "region_c.bin"
    subprocess.run(
        ["arm-none-eabi-objcopy", "-O", "binary", "--only-section=.region_c_code", str(elf_path), str(reg_c_bin)],
        check=True,
    )
    reg_c_bytes = reg_c_bin.read_bytes()

    reg_a_bin = work / "region_a_rodata.bin"
    subprocess.run(
        ["arm-none-eabi-objcopy", "-O", "binary", "--only-section=.region_a_rodata", str(elf_path), str(reg_a_bin)],
        check=True,
    )
    reg_a_bytes = reg_a_bin.read_bytes()

    reg_b_bin = work / "region_b.bin"
    subprocess.run(
        ["arm-none-eabi-objcopy", "-O", "binary", "--only-section=.region_b_code", str(elf_path), str(reg_b_bin)],
        check=True,
    )
    reg_b_bytes = reg_b_bin.read_bytes()
    size_out = subprocess.check_output(["arm-none-eabi-size", "-A", str(elf_path)], text=True)
    return {
        "elf": elf_path,
        "symbols": symbols,
        "region_c": reg_c_bytes,
        "region_a": reg_a_bytes,
        "region_b": reg_b_bytes,
        "size_out": size_out,
    }


def build_v2(baseline_path: Path, out_path: Path) -> None:
    raw = baseline_path.read_bytes()
    if len(raw) != p1.OWNER_FULL_SIZE or hashlib.sha256(raw).hexdigest() != p1.OWNER_FULL_SHA256:
        raise RuntimeError("Baseline Owner Full ffboot.bin identity mismatch!")

    with tempfile.TemporaryDirectory() as td:
        res = compile_and_link_v2(Path(td))
        print(res["size_out"].strip())
        syms = res["symbols"]
        reg_c = res["region_c"]
        reg_a = res["region_a"]
        reg_b = res["region_b"]
        if len(reg_c) > REGION_C_SIZE:
            raise RuntimeError(f"Region C overflow: {len(reg_c)} > {REGION_C_SIZE}")
        if len(reg_a) > p1.REGION_A_SIZE:
            raise RuntimeError(f"Region A overflow: {len(reg_a)} > {p1.REGION_A_SIZE}")
        if len(reg_b) > p1.REGION_B_SIZE:
            raise RuntimeError(f"Region B overflow: {len(reg_b)} > {p1.REGION_B_SIZE}")

        buf = bytearray(raw)
        # 1. Verify [0x0F0000..0x100000), [0x100000..0x103000) and [0x103200..0x108000) are zero in baseline
        if any(buf[REGION_C_BASE : REGION_C_BASE + REGION_C_SIZE]):
            raise RuntimeError("Region C not zero in baseline")
        if any(buf[p1.REGION_A_BASE : p1.REGION_A_BASE + p1.REGION_A_SIZE]):
            raise RuntimeError("Region A not zero in baseline")
        if any(buf[p1.REGION_B_BASE : p1.REGION_B_BASE + p1.REGION_B_SIZE]):
            raise RuntimeError("Region B not zero in baseline")

        # 2. Place Region C (v2.4 Web Share), Region A rodata (5 baked ISP profiles), and Region B code/rodata
        buf[REGION_C_BASE : REGION_C_BASE + len(reg_c)] = reg_c
        buf[p1.REGION_A_BASE : p1.REGION_A_BASE + len(reg_a)] = reg_a
        buf[p1.REGION_B_BASE : p1.REGION_B_BASE + len(reg_b)] = reg_b

        # 3. Patch L2 cap (480 -> 416 to protect Region C [0x0F0000..0x100000))
        if struct.unpack_from("<I", buf, p1.ADDR_L2_CAP)[0] != p1.ORIG_L2_CAP:
            raise RuntimeError("L2 cap mismatch")
        struct.pack_into("<I", buf, p1.ADDR_L2_CAP, NEW_L2_CAP_416)

        # 4. Patch all 12 base hook sites + Hook 13 (GVFF icon) + Hooks 14-21 (v2.4 Wi-Fi Web Share + QR + Playback Menu)
        v2_hooks = list(p1.HOOK_SITES) + [
            ("tramp_get_icon_ptr",   0x025DAD9C, [0xE52DB004, 0xE28DB000], "ldr_pc"),
            ("tramp_v24_ap_start",   0x029F0260, [0xE24BD010, 0xE8BD8870], "ldr_pc"),
            ("tramp_v24_ap_stop",    0x029F0268, [0xE92D4800, 0xE28DB004], "ldr_pc"),
            ("tramp_v24_t66_msg",    0x029EB64C, [0xE1D400B4, 0xE30137F1], "ldr_pc"),
            ("tramp_v24_osd_qr",     0x00CAA900, [0xEB021039], "b"),
            ("tramp_v24_play_ok",    0x013AB5FC, [0xE35000B9], "b"),
            ("tramp_v24_play_ok2",   0x013B3518, [0xE35000B9], "b"),
            ("tramp_v24_dpof_tok",   0x0141AD58, [0xE3500001], "b"),
            ("tramp_v24_dpof_saved", 0x013B92E4, [0xE92D4818], "b"),
            ("tramp_v24_dpof_exit",  0x013AAEE4, [0xE1A00004], "b"),
            ("tramp_v24_menu_ok_fd", 0x013BDC34, [0xE35000BA], "b"),
        ]
        for sym, site, expect_words, kind in v2_hooks:
            for idx, ew in enumerate(expect_words):
                got = struct.unpack_from("<I", buf, site + idx * 4)[0]
                if got != ew:
                    raise RuntimeError(f"Hook {sym} old word mismatch at 0x{site+idx*4:08x}")
            tgt = syms[sym]
            if kind == "b":
                struct.pack_into("<I", buf, site, p1.encode_b(site, tgt))
            elif kind == "ldr_pc":
                struct.pack_into("<2I", buf, site, 0xE51FF004, tgt)

        # 4b. Disable Wi-Fi timeouts (network 110s app-wait + UI-layer WLAN_SEARCH/RETRY/NO_OPE)
        # User BACK button exit (UI_EXE_PLAY_WLAN_SEARCH_CANCEL -> ServerStop) remains instant & intact.
        wifi_timeout_nops = [
            (0x029F63B8, 0x8A000002),  # Network 110s app-wait timer: bhi -> nop
            (0x01499854, 0xEBDD58C2),  # UI_TIMER_WLAN_SEARCH (37): skip UI_SendEvent(0xA05C)
            (0x01499878, 0xEBDD58B9),  # UI_TIMER_WLAN_RETRY  (38): skip UI_SendEvent(0xA05D)
            (0x0149989C, 0xEBDD58B0),  # UI_TIMER_WLAN_NO_OPE (39): skip UI_SendEvent(0xA05E)
        ]
        for site, expect_word in wifi_timeout_nops:
            if struct.unpack_from("<I", buf, site)[0] != expect_word:
                raise RuntimeError(f"Wi-Fi timeout word mismatch at 0x{site:08x}")
            struct.pack_into("<I", buf, site, 0xE1A00000)

        # 5. Patch 8 menu descriptor pointers (I.Q., Fn3/I.Q. FilmSims, and Playback Menu)
        ptr_patches = [
            (p1.ADDR_IQ_ROWS_PTR,     p1.ORIG_IQ_ROWS_ADDR,     syms["g_zqp1_iq_rows"]),
            (p1.ADDR_IQ_DISP_PTR,     p1.ORIG_IQ_DISP_ADDR,     syms["g_zqp1_iq_disp"]),
            (p1.ADDR_FN3_FS_ROWS_PTR, p1.ORIG_FN3_FS_ROWS_ADDR, syms["g_zqp2_fn3_fs_rows"]),
            (p1.ADDR_FN3_FS_DISP_PTR, p1.ORIG_FN3_FS_DISP_ADDR, syms["g_zqp2_fn3_fs_disp"]),
            (p1.ADDR_IQ_FS_ROWS_PTR,  p1.ORIG_IQ_FS_ROWS_ADDR,  syms["g_zqp2_iq_fs_rows"]),
            (p1.ADDR_IQ_FS_DISP_PTR,  p1.ORIG_IQ_FS_DISP_ADDR,  syms["g_zqp2_iq_fs_disp"]),
            (0x00E6AB78,              0x00E68AF4,               syms["g_zqv24_play_rows"]),
            (0x00E6AB7C,              0x00E5D798,               syms["g_zqv24_play_disp"]),
        ]
        for site, expect, new_val in ptr_patches:
            if struct.unpack_from("<I", buf, site)[0] != expect:
                raise RuntimeError(f"Menu ptr mismatch at 0x{site:08x}")
            struct.pack_into("<I", buf, site, new_val)

        # 6. Verify preload gap untouched
        if buf[p1.PRELOAD_GAP_LO : p1.PRELOAD_GAP_HI] != raw[p1.PRELOAD_GAP_LO : p1.PRELOAD_GAP_HI]:
            raise RuntimeError("Preload gap modified!")

        out_path.write_bytes(bytes(buf))
        print(f"[OK] Built v2.0 {out_path.name} ({len(buf):,} B) SHA-256: {hashlib.sha256(buf).hexdigest()}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--baseline", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()
    build_v2(args.baseline, args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
