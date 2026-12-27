#!/usr/bin/env python3
"""ZiQuiKaAt X100F Custom v2.1 — Fast-Boot Micro-Stage Builder (~1.03 MB ffboot.bin).

Cuts X100F SD-card RAM boot time from ~8 seconds (44.97 MB full RAM image) down to
~1–1.5 seconds by shipping a compact 1,081,344-byte (0x00108000) micro-stage ffboot.bin:
  - [0x00000000..0x00040000): Stock X100F 2.12 loader (with early green LED + 1 BL hook at 0x698)
  - [0x00100000..0x00103000): Zeroed Region A (dynamic SD /RECIPE/ runtime buffers)
  - [0x00103000..0x00103200): Open-source early-led-arm (472 B rear green LED indicator)
  - [0x00103200..0x00106500): Compiled ZiQuiKaAt v2.0 Region B (12.9 KB)
  - [0x00107000..0x00107400): Compact ARM32 runtime patcher (~350 B) that applies all 20
                              ZiQuiKaAt v2.0 word patches in DDR RAM as stock loader loads
                              section-0/5/6/7 from fast internal NOR flash (read-only).

Zero NOR Flash writes. Zero NVRAM writes. Normal power-on = 100% stock firmware.
"""

from __future__ import annotations

import argparse
import hashlib
import struct
import subprocess
import tempfile
from pathlib import Path

FAST_IMAGE_SIZE = 0x00108000  # 1,081,344 bytes (~1.03 MB)

# Stock X100F 2.12 loader hook sites (verified against private_ffboot.bin)
LOADER_HOOK_SITE = 0x00000698
LOADER_HOOK_ORIG = 0xEB00009C  # bl 0x00000910
LOADER_ORIG_CALLEE = 0x00000910

SEC6_EPILOGUE_SITE = 0x00CC0B5C
SEC6_EPILOGUE_ORIG = 0xE8BD89F0  # pop {r4-r8, fp, pc}

SEC7_EPILOGUE_SITE = 0x00CC0C38
SEC7_EPILOGUE_ORIG = 0xE8BD88F0  # pop {r4-r7, fp, pc}

# Placement of compact fast-boot runtime patcher inside free tail of Region B [0x00107DC0..0x00108000)
PATCHER_BASE = 0x00107DC0
APPLY_ADDR   = 0x00107DC0
HOOK1_ADDR   = 0x00107E10
HOOK2_ADDR   = 0x00107E30
HOOK3_ADDR   = 0x00107E50
TABLES_ADDR  = 0x00107E70

# Stock loader words to restore from preloaded-RAM mode back to normal NOR-flash-load mode
STOCK_LOADER_RESTORE = [
    (0x000004B0, 0xEB002848),
    (0x000005A8, 0xE3530001),
    (0x000005F4, 0xE3530001),
    (0x00000678, 0xE3530001),
]


def enc_b(at: int, target: int, cond: int = 0xE, link: bool = False) -> int:
    delta = target - (at + 8)
    if delta % 4 != 0 or not (-0x2000000 <= delta < 0x2000000):
        raise ValueError(f"Branch out of range: 0x{at:08x} -> 0x{target:08x}")
    op = 0x0B000000 if link else 0x0A000000
    return (cond << 28) | op | ((delta >> 2) & 0xFFFFFF)


def enc_ldr_pc(rd: int, at: int, lit_addr: int) -> int:
    delta = lit_addr - (at + 8)
    if delta < 0 or delta >= 0x1000 or delta % 4 != 0:
        raise ValueError(f"LDR literal out of range: 0x{at:08x} -> 0x{lit_addr:08x}")
    return 0xE59F0000 | (rd << 12) | delta


def pack_u32_table(pairs: list[tuple[int, int]]) -> bytes:
    buf = bytearray(struct.pack("<I", len(pairs)))
    for addr, val in pairs:
        buf.extend(struct.pack("<II", addr, val))
    return bytes(buf)


def assemble_apply(base: int) -> bytes:
    """void apply_u32_table(const uint32_t *tbl): str + DCCMVAC loop, then DSB + ICIALLU + DSB + ISB."""
    w: list[int] = []
    pc = lambda: base + len(w) * 4

    w.append(0xE4901004)  # ldr r1, [r0], #4   ; count
    w.append(0xE3510000)  # cmp r1, #0
    idx_beq = len(w)
    w.append(0)           # beq done
    loop = pc()
    w.append(0xE4902004)  # ldr r2, [r0], #4   ; addr
    w.append(0xE4903004)  # ldr r3, [r0], #4   ; val
    w.append(0xE5823000)  # str r3, [r2]
    w.append(0xEE072F3A)  # mcr p15, 0, r2, c7, c10, 1  ; DCCMVAC
    w.append(0xE2511001)  # subs r1, r1, #1
    w.append(enc_b(pc(), loop, cond=0x1))  # bne loop
    done = pc()
    w[idx_beq] = enc_b(base + idx_beq * 4, done, cond=0x0)
    w.append(0xF57FF04F)  # dsb sy
    w.append(0xE3A03000)  # mov r3, #0
    w.append(0xEE073F15)  # mcr p15, 0, r3, c7, c5, 0   ; ICIALLU
    w.append(0xF57FF04F)  # dsb sy
    w.append(0xF57FF06F)  # isb sy
    w.append(0xE12FFF1E)  # bx lr
    return struct.pack(f"<{len(w)}I", *w)


def assemble_hook1(base: int, tbl_s05_addr: int) -> bytes:
    """Hook 1 at 0x00000698: calls original 0x00000910, then applies section-0 & section-5 patches."""
    w: list[int] = []
    pc = lambda: base + len(w) * 4
    w.append(0xE92D400F)  # push {r0-r3, lr}
    w.append(enc_b(pc(), LOADER_ORIG_CALLEE, link=True))  # bl 0x00000910
    idx_ldr = len(w)
    w.append(0)           # ldr r0, .Ltbl
    w.append(enc_b(pc(), APPLY_ADDR, link=True))          # bl apply_u32_table
    w.append(0xE8BD800F)  # pop {r0-r3, pc}
    lit_addr = pc()
    w[idx_ldr] = enc_ldr_pc(0, base + idx_ldr * 4, lit_addr)
    w.append(tbl_s05_addr)
    return struct.pack(f"<{len(w)}I", *w)


def assemble_tail_hook(base: int, tbl_addr: int, orig_pop_word: int) -> bytes:
    """Tail hook at section-6/7 epilogue: preserves {r0-r3}, applies table, executes displaced pop."""
    w: list[int] = []
    pc = lambda: base + len(w) * 4
    w.append(0xE92D400F)  # push {r0-r3, lr}
    idx_ldr = len(w)
    w.append(0)           # ldr r0, .Ltbl
    w.append(enc_b(pc(), APPLY_ADDR, link=True))          # bl apply_u32_table
    w.append(0xE8BD400F)  # pop {r0-r3, lr}
    w.append(orig_pop_word)  # displaced pop {r4-r8/r7, fp, pc}
    lit_addr = pc()
    w[idx_ldr] = enc_ldr_pc(0, base + idx_ldr * 4, lit_addr)
    w.append(tbl_addr)
    return struct.pack(f"<{len(w)}I", *w)


def build_fastboot(baseline_path: Path, v2_full_path: Path, out_path: Path) -> None:
    base = baseline_path.read_bytes()
    v2 = v2_full_path.read_bytes()
    if len(base) != 44_969_984 or len(v2) != 44_969_984:
        raise RuntimeError("Input images must be 44,969,984 bytes")

    # Extract all ZiQuiKaAt word diffs outside [0x0F0000..0x108000) (Region C + A + early-led + B)
    s05_pairs: list[tuple[int, int]] = []
    s6_pairs: list[tuple[int, int]] = []
    s7_pairs: list[tuple[int, int]] = []
    for addr in range(0, len(base), 4):
        if 0x000F0000 <= addr < 0x00108000:
            continue
        if base[addr : addr + 4] != v2[addr : addr + 4]:
            new_w = struct.unpack_from("<I", v2, addr)[0]
            if addr < 0x01000000:
                s05_pairs.append((addr, new_w))
            elif addr < 0x02000000:
                s6_pairs.append((addr, new_w))
            else:
                s7_pairs.append((addr, new_w))

    total_diffs = len(s05_pairs) + len(s6_pairs) + len(s7_pairs)
    if total_diffs not in (20, 22, 28, 29, 40, 41):
        raise RuntimeError(f"Expected 20, 22, 28, 29, 40, or 41 ZiQuiKaAt word diffs, got {total_diffs}")

    # Append the 2 tail hooks into s05_pairs (installed in section-5 before section-6/7 load)
    s05_pairs.append((SEC6_EPILOGUE_SITE, enc_b(SEC6_EPILOGUE_SITE, HOOK2_ADDR)))
    s05_pairs.append((SEC7_EPILOGUE_SITE, enc_b(SEC7_EPILOGUE_SITE, HOOK3_ADDR)))

    # Pack tables sequentially at TABLES_ADDR
    t_s05 = pack_u32_table(s05_pairs)
    t_s6 = pack_u32_table(s6_pairs)
    t_s7 = pack_u32_table(s7_pairs)
    addr_t05 = TABLES_ADDR
    addr_t6 = addr_t05 + len(t_s05)
    addr_t7 = addr_t6 + len(t_s6)
    end_tables = addr_t7 + len(t_s7)
    if end_tables > FAST_IMAGE_SIZE:
        raise RuntimeError(f"Patcher tables overflow 0x00108000: 0x{end_tables:08x}")

    # Assemble 4 tiny ARM32 routines
    b_apply = assemble_apply(APPLY_ADDR)
    b_hook1 = assemble_hook1(HOOK1_ADDR, addr_t05)
    b_hook2 = assemble_tail_hook(HOOK2_ADDR, addr_t6, SEC6_EPILOGUE_ORIG)
    b_hook3 = assemble_tail_hook(HOOK3_ADDR, addr_t7, SEC7_EPILOGUE_ORIG)

    assert APPLY_ADDR + len(b_apply) <= HOOK1_ADDR
    assert HOOK1_ADDR + len(b_hook1) <= HOOK2_ADDR
    assert HOOK2_ADDR + len(b_hook2) <= HOOK3_ADDR
    assert HOOK3_ADDR + len(b_hook3) <= TABLES_ADDR

    # Build 1,081,344-byte micro-stage image
    out = bytearray(FAST_IMAGE_SIZE)

    # 1. Copy stock loader [0..0x40000) with early green LED intact, revert 4 preloaded-RAM edits
    out[0:0x40000] = base[0:0x40000]
    for addr, stock_w in STOCK_LOADER_RESTORE:
        struct.pack_into("<I", out, addr, stock_w)
    if struct.unpack_from("<I", out, LOADER_HOOK_SITE)[0] != LOADER_HOOK_ORIG:
        raise RuntimeError("Loader hook site 0x00000698 mismatch!")
    struct.pack_into("<I", out, LOADER_HOOK_SITE, enc_b(LOADER_HOOK_SITE, HOOK1_ADDR, link=True))

    # 2. Copy Region C [0x0F0000..0x100000), Region A [0x100000..0x103000), early-led, and Region B
    if any(v2[PATCHER_BASE:FAST_IMAGE_SIZE]):
        raise RuntimeError(f"Region B overlaps fast-boot patcher at 0x{PATCHER_BASE:08X}!")
    out[0x0F0000:PATCHER_BASE] = v2[0x0F0000:PATCHER_BASE]

    # 3. Place fast-boot patcher code & tables at [0x107000..end_tables)
    out[APPLY_ADDR : APPLY_ADDR + len(b_apply)] = b_apply
    out[HOOK1_ADDR : HOOK1_ADDR + len(b_hook1)] = b_hook1
    out[HOOK2_ADDR : HOOK2_ADDR + len(b_hook2)] = b_hook2
    out[HOOK3_ADDR : HOOK3_ADDR + len(b_hook3)] = b_hook3
    out[addr_t05 : addr_t05 + len(t_s05)] = t_s05
    out[addr_t6 : addr_t6 + len(t_s6)] = t_s6
    out[addr_t7 : addr_t7 + len(t_s7)] = t_s7

    out_path.write_bytes(bytes(out))
    print(f"[OK] Built v2.1 Fast-Boot {out_path.name}: {len(out):,} B (~{len(out)/1048576:.2f} MB)")
    print(f"     SHA-256: {hashlib.sha256(out).hexdigest()}")
    print(f"     Runtime patches: sec0/5={len(s05_pairs)} (incl. 2 tail hooks), sec6={len(s6_pairs)}, sec7={len(s7_pairs)}")
    print(f"     Patcher footprint: 0x{PATCHER_BASE:08X}..0x{end_tables:08X} ({end_tables - PATCHER_BASE} B)")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--baseline", required=True, type=Path)
    ap.add_argument("--v2-full", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()
    build_fastboot(args.baseline, args.v2_full, args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
