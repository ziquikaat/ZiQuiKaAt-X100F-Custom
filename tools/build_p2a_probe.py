#!/usr/bin/env python3
"""Deterministic, fail-closed ARM32 P2-A Read-Only IQ Database Probe builder & decoder.

Target: Fujifilm X100F firmware 2.12 Owner Full ffboot.bin
  Size:   44,969,984 bytes
  SHA256: bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358

What this probe does (and NOTHING else):
  1. Caps stock L2 coarse page-table bump allocator at 480 slots (0x00058264:
     cmp r3, #512 -> cmp r3, #480, ceiling 0x00100000).
  2. Places the probe payload cleanly inside [0x00103200, 0x00104000) (disjoint
     from Owner Full preload gap 0x00103000..0x00103200).
  3. Installs ONLY 1 read-only function-entry hook at 0x014C9248 (menu notify):
     on the FIRST menu close (r0==2, post-FS-mount UI task context), guarded by
     once_flag, validates [0x00FD50B4] (expected 0x02C68000) and dumps:
       - A:\\ZQP2IQ.BIN  (2,097,152 B = 2 MiB full DRAM IQ Database)
       - A:\\ZQP2HDR.BIN (512 B metadata + MMU L1 entries + selector samples)
     via hardware-proven 0x014D5D18, then resumes stock 0x014C9248 untouched.

Zero NOR Flash writes. Zero NVRAM/EEPROM writes. Zero C1-C7 writes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent

OWNER_FULL_SIZE = 44_969_984
OWNER_FULL_SHA256 = (
    "bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358"
)

ADDR_L2_CAP = 0x00058264
ORIG_L2_CAP = 0xE3530C02  # cmp r3, #512
NEW_L2_CAP = 0xE3530F78   # cmp r3, #480

ADDR_NOTIFY = 0x014C9248
ORIG_NOTIFY = 0xE92D4818  # push {r3, r4, fp, lr}

PRELOAD_GAP_LO = 0x00103000
PRELOAD_GAP_HI = 0x00103200
PROBE_BASE = 0x00103200
PROBE_SIZE = 0x00001000  # 4 KiB window (0x00103200..0x00104200)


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


def generate_linker_script() -> str:
    return f"""ENTRY(zqp2a_header)
MEMORY
{{
    P2A_MEM (rwx) : ORIGIN = 0x{PROBE_BASE:08x}, LENGTH = 0x{PROBE_SIZE:08x}
}}

SECTIONS
{{
    .p2a_code : ALIGN(4)
    {{
        __p2a_start = .;
        KEEP(*(.text.zqp2a_tramp))
        *(.text .text.*)
        *(.rodata .rodata.*)
        . = ALIGN(4);
        *(.data .data.*)
        . = ALIGN(4);
        __p2a_data_end = .;
    }} > P2A_MEM

    .p2a_bss (NOLOAD) : ALIGN(64)
    {{
        __p2a_bss_start = .;
        *(.bss .bss.* COMMON)
        . = ALIGN(4);
        __p2a_end = .;
    }} > P2A_MEM

    /DISCARD/ :
    {{
        *(.ARM.exidx* .ARM.extab* .ARM.attributes .comment .note*)
    }}
}}
"""


def compile_and_link(work_dir: Path) -> dict[str, Any]:
    ld_script = work_dir / "p2a.ld"
    ld_script.write_text(generate_linker_script(), encoding="utf-8")

    c_obj = work_dir / "x100f_p2a_iq_probe.o"
    asm_obj = work_dir / "x100f_p2a_trampoline.o"
    elf_path = work_dir / "zqp2a_probe.elf"
    bin_path = work_dir / "zqp2a_probe.bin"

    subprocess.run(
        [
            "clang",
            "--target=armv7a-none-eabi",
            "-mcpu=cortex-a7",
            "-marm",
            "-mfloat-abi=soft",
            "-Os",
            "-std=c99",
            "-ffreestanding",
            "-fno-builtin",
            "-fno-stack-protector",
            "-ffunction-sections",
            "-fdata-sections",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-c",
            str(REPO_ROOT / "standalone" / "x100f_p2a_iq_probe.c"),
            "-o",
            str(c_obj),
        ],
        check=True,
    )
    subprocess.run(
        [
            "arm-none-eabi-as",
            "-march=armv7-a",
            "-mcpu=cortex-a7",
            str(REPO_ROOT / "standalone" / "x100f_p2a_trampoline.S"),
            "-o",
            str(asm_obj),
        ],
        check=True,
    )
    subprocess.run(
        [
            "arm-none-eabi-ld",
            "-T",
            str(ld_script),
            "--gc-sections",
            "--no-undefined",
            "-o",
            str(elf_path),
            str(asm_obj),
            str(c_obj),
        ],
        check=True,
    )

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
                raise RuntimeError(f"Undefined symbol: {parts[2]}")
            syms[parts[2]] = int(parts[0], 16)

    subprocess.run(
        [
            "arm-none-eabi-objcopy",
            "-O",
            "binary",
            "--only-section=.p2a_code",
            str(elf_path),
            str(bin_path),
        ],
        check=True,
    )
    payload = bin_path.read_bytes()

    start = syms["__p2a_start"]
    data_end = syms["__p2a_data_end"]
    bss_start = syms["__p2a_bss_start"]
    end = syms["__p2a_end"]

    assert start == PROBE_BASE
    assert len(payload) == data_end - start
    assert data_end <= bss_start <= end <= PROBE_BASE + PROBE_SIZE
    assert payload[:8] == b"ZQP2A01\x00"

    return {
        "elf_path": elf_path,
        "payload": payload,
        "symbols": syms,
        "tramp_addr": syms["tramp_p2a_notify"],
        "layout": {
            "base": f"0x{start:08x}",
            "code_data_end": f"0x{data_end:08x}",
            "code_data_bytes": data_end - start,
            "bss_start": f"0x{bss_start:08x}",
            "end": f"0x{end:08x}",
            "total_used_bytes": end - start,
            "window_bytes": PROBE_SIZE,
        },
    }


def patch_firmware(
    in_path: Path, out_path: Path, manifest_path: Path | None, save_elf: Path | None
) -> dict[str, Any]:
    raw = in_path.read_bytes()
    if len(raw) != OWNER_FULL_SIZE:
        raise RuntimeError(f"Expected {OWNER_FULL_SIZE} bytes, got {len(raw)}")
    in_sha = sha256_bytes(raw)
    if in_sha != OWNER_FULL_SHA256:
        raise RuntimeError(f"Input SHA-256 mismatch: {in_sha} != {OWNER_FULL_SHA256}")

    with tempfile.TemporaryDirectory(prefix="zqp2a_") as td:
        res = compile_and_link(Path(td))
        if save_elf is not None:
            save_elf.parent.mkdir(parents=True, exist_ok=True)
            save_elf.write_bytes(res["elf_path"].read_bytes())

        buf = bytearray(raw)
        end_addr = res["symbols"]["__p2a_end"]
        if any(b != 0 for b in buf[PROBE_BASE:end_addr]):
            raise RuntimeError("Target zero-cave [0x103200..__p2a_end) is NOT all-zero")

        # 1. Patch L2 cap 512 -> 480
        orig_l2 = struct.unpack_from("<I", buf, ADDR_L2_CAP)[0]
        if orig_l2 != ORIG_L2_CAP:
            raise RuntimeError(f"L2 cap mismatch: 0x{orig_l2:08x} != 0x{ORIG_L2_CAP:08x}")
        struct.pack_into("<I", buf, ADDR_L2_CAP, NEW_L2_CAP)

        # 2. Patch single hook at 0x014C9248
        orig_n = struct.unpack_from("<I", buf, ADDR_NOTIFY)[0]
        if orig_n != ORIG_NOTIFY:
            raise RuntimeError(f"Notify prologue mismatch: 0x{orig_n:08x} != 0x{ORIG_NOTIFY:08x}")
        branch_word = encode_b(ADDR_NOTIFY, res["tramp_addr"])
        struct.pack_into("<I", buf, ADDR_NOTIFY, branch_word)

        # 3. Copy payload into zero cave
        payload: bytes = res["payload"]
        buf[PROBE_BASE : PROBE_BASE + len(payload)] = payload

        # 4. Verify preload gap preserved
        if buf[PRELOAD_GAP_LO:PRELOAD_GAP_HI] != raw[PRELOAD_GAP_LO:PRELOAD_GAP_HI]:
            raise RuntimeError("Owner Full preload gap was modified!")

        out_bytes = bytes(buf)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(out_bytes)

        manifest = {
            "build_type": "x100f_212_p2a_readonly_iq_db_probe",
            "input_size": len(raw),
            "input_sha256": in_sha,
            "output_size": len(out_bytes),
            "output_sha256": sha256_bytes(out_bytes),
            "l2_cap_patch": {
                "site": f"0x{ADDR_L2_CAP:08x}",
                "original": f"0x{ORIG_L2_CAP:08x}",
                "patched": f"0x{NEW_L2_CAP:08x}",
            },
            "hook": {
                "symbol": "tramp_p2a_notify",
                "site": f"0x{ADDR_NOTIFY:08x}",
                "target": f"0x{res['tramp_addr']:08x}",
                "original_word": f"0x{ORIG_NOTIFY:08x}",
                "patched_word": f"0x{branch_word:08x}",
            },
            "expected_sd_outputs": [
                {"path": "ZQP2IQ.BIN", "size_bytes": 0x00200000},
                {"path": "ZQP2HDR.BIN", "size_bytes": 512},
            ],
            "layout": res["layout"],
            "safety_invariants": {
                "read_only_camera_state": True,
                "nvram_writes": 0,
                "c1_c7_writes": 0,
                "nor_flash_writes": 0,
                "preload_gap_preserved": True,
                "hardware_tested": False,
            },
        }
        if manifest_path is not None:
            manifest_path.parent.mkdir(parents=True, exist_ok=True)
            manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        return manifest


def decode_header(hdr_bytes: bytes) -> dict[str, Any]:
    if len(hdr_bytes) != 512:
        raise ValueError(f"Expected 512-byte ZQP2HDR.BIN, got {len(hdr_bytes)}")
    magic = hdr_bytes[0:8]
    if magic != b"ZQP2A1\x00\x00":
        raise ValueError(f"Bad magic: {magic!r}")
    fields = struct.unpack_from("<14I", hdr_bytes, 8)
    end_marker = hdr_bytes[0x1F0:0x1FA]
    return {
        "magic": magic.rstrip(b"\x00").decode("ascii"),
        "end_marker": end_marker.rstrip(b"\x00").decode("ascii", errors="replace"),
        "iq_base": f"0x{fields[0]:08x}",
        "iq_len": fields[1],
        "iq_dump_rc": fields[2],
        "hdr_dump_rc_before_write": f"0x{fields[3]:08x}",
        "ttbr0": f"0x{fields[4]:08x}",
        "l2_count": fields[5],
        "l1_sec1": f"0x{fields[6]:08x}",
        "l1_02c": f"0x{fields[7]:08x}",
        "l1_02d": f"0x{fields[8]:08x}",
        "l1_02e": f"0x{fields[9]:08x}",
        "isp_filmsim": fields[10],
        "trigger_lr": f"0x{fields[11]:08x}",
        "trigger_cmd": fields[12],
        "trigger_reason": f"0x{fields[13]:02x}",
        "sample_0000_hex": hdr_bytes[0x40:0x60].hex(),
        "sample_4a30_hex": hdr_bytes[0x80:0xA0].hex(),
        "sample_65c0_hex": hdr_bytes[0xA0:0xC0].hex(),
        "sample_68d0_hex": hdr_bytes[0xC0:0xE0].hex(),
        "sample_69a0_hex": hdr_bytes[0xE0:0x100].hex(),
        "sample_13800_hex": hdr_bytes[0x100:0x120].hex(),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="X100F 2.12 P2-A Read-Only IQ DB Probe builder")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("check-link")

    p_b = sub.add_parser("build")
    p_b.add_argument("--in", dest="in_fw", required=True)
    p_b.add_argument("--out", dest="out_fw", required=True)
    p_b.add_argument("--manifest")
    p_b.add_argument("--save-elf")

    p_d = sub.add_parser("decode")
    p_d.add_argument("--hdr", required=True)

    args = ap.parse_args(argv)
    if args.cmd == "check-link":
        with tempfile.TemporaryDirectory(prefix="zqp2a_chk_") as td:
            res = compile_and_link(Path(td))
            print(json.dumps({"status": "LINK_OK", "tramp_addr": f"0x{res['tramp_addr']:08x}", "layout": res["layout"]}, indent=2))
        return 0
    if args.cmd == "build":
        m = patch_firmware(
            Path(args.in_fw),
            Path(args.out_fw),
            Path(args.manifest) if args.manifest else None,
            Path(args.save_elf) if args.save_elf else None,
        )
        print(json.dumps(m, indent=2))
        return 0
    if args.cmd == "decode":
        print(json.dumps(decode_header(Path(args.hdr).read_bytes()), indent=2))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
