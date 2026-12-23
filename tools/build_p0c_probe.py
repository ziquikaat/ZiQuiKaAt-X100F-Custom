#!/usr/bin/env python3
"""Deterministic, fail-closed P0-C read-only observation probe builder & decoder.

Target: Fujifilm X100F firmware 2.12 Owner Full ffboot.bin
  Size:   44,969,984 bytes
  SHA256: bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358

What this probe does (and NOTHING else):
  1. Caps stock L2 coarse page-table bump allocator at 480 slots (0x00058264:
     cmp r3, #512 -> cmp r3, #480, ceiling 0x00100000) so [0x00100000,0x00108000)
     is structurally excluded from L2 allocation.
  2. Places a 512-byte log buffer at 0x00103200..0x001033FF and pure ARM32
     read-only hook code at 0x00103400..0x001037FF (disjoint from Owner Full
     preload blocks 0x103000..0x1030EF and 0x103198..0x1031D7).
  3. Installs three clean function-entry read-only hooks (preserving r0-r12,
     lr, sp, and APSR bit-for-bit, then executing displaced prologue + b orig+4):
       - 0x01477D28 (Fn dispatcher, logs tag=1 + slot byte [0x011A8E84])
       - 0x00BEDC2C (Fn slot map, logs tag=2 + r0=slot)
       - 0x014C9248 (Menu notify, logs tag=3 + cmd/req/reason/prop)
  4. On the 2nd menu close (r0==2 inside 0x014C9248, guaranteed post-FS-mount UI
     task context), guarded by a strict once_flag:
       - Captures E1 ([0x108004] + coarse L2 entry if applicable), E2 (SCTLR),
         E3 ([0x5BACC], [0x5BAC8]), E4 ([0x7F4F4] peak L2 count, [0x7F4F0]),
         and E5 (DACR).
       - Cleans+invalidates D-cache on the 512-byte buffer via 0x00058F84 + DSB.
       - Calls stock 0x014D5D18("A:\\ZQP0C.BIN", mode=1, buf, 512) ONCE.
       - Stores return code into dump_rc and resumes stock 0x014C9248 untouched.

Zero NVRAM writes. Zero C1-C7 writes. Zero Flash writes. Zero preload SD calls.
Includes a built-in bit-exact ARM32 emulator self-test run on every build.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any

OWNER_FULL_SIZE = 44_969_984
OWNER_FULL_SHA256 = (
    "bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358"
)

# Verified stock addresses & displaced words in Owner Full ffboot.bin
ADDR_L2_CAP = 0x00058264
ORIG_L2_CAP = 0xE3530C02  # cmp r3, #512
NEW_L2_CAP = 0xE3530F78   # cmp r3, #480 -> ceiling 0x00100000

ADDR_FN_DISP = 0x01477D28
ORIG_FN_DISP = 0xE92D4830  # push {r4, r5, fp, lr}

ADDR_FN_SLOT = 0x00BEDC2C
ORIG_FN_SLOT = 0xE92D4800  # push {fp, lr}

ADDR_NOTIFY = 0x014C9248
ORIG_NOTIFY = 0xE92D4818   # push {r3, r4, fp, lr}

ADDR_SLOT_BYTE = 0x011A8E84    # 0x0119D998 + 0xB4EC
ADDR_L1_SEC1 = 0x00108004
ADDR_TTBR0_VAR = 0x0005BACC
ADDR_CORE_GATE = 0x0005BAC8
ADDR_L2_COUNT = 0x0007F4F4
ADDR_L2_FREELIST = 0x0007F4F0
ADDR_DCACHE_CLEAN_INV = 0x00058F84
ADDR_SD_RW_FILE = 0x014D5D18

# P0-C probe placement inside [0x00103200, 0x00103800)
DUMP_BUF_ADDR = 0x00103200
DUMP_BUF_SIZE = 512
CODE_BASE_ADDR = 0x00103400
CODE_LIMIT_ADDR = 0x00103800
DUMP_PATH_OFF = 0x1C0
DUMP_PATH_BYTES = b"A:\\ZQP0C.BIN\x00"
DUMP_MAGIC = b"ZQP0C1\x00\x00"
DUMP_END_MARKER = b"ZQP0C_END\x00\x00\x00"


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def encode_b(pc: int, target: int, cond: int = 0xE, is_bl: bool = False) -> int:
    diff = target - (pc + 8)
    if (diff & 3) != 0:
        raise ValueError(f"Unaligned branch 0x{pc:08x} -> 0x{target:08x}")
    imm24 = diff >> 2
    if not (-0x800000 <= imm24 <= 0x7FFFFF):
        raise ValueError(f"Branch out of ±32MiB range: 0x{pc:08x} -> 0x{target:08x}")
    op = 0x0B000000 if is_bl else 0x0A000000
    return (cond << 28) | op | (imm24 & 0xFFFFFF)


def enc_ldr_imm(rd: int, rn: int, imm12: int, byte: bool = False, cond: int = 0xE) -> int:
    assert 0 <= imm12 < 0x1000
    b_bit = (1 << 22) if byte else 0
    return (cond << 28) | 0x05900000 | b_bit | (rn << 16) | (rd << 12) | imm12


def enc_str_imm(rd: int, rn: int, imm12: int, byte: bool = False, cond: int = 0xE) -> int:
    assert 0 <= imm12 < 0x1000
    b_bit = (1 << 22) if byte else 0
    return (cond << 28) | 0x05800000 | b_bit | (rn << 16) | (rd << 12) | imm12


def enc_mov_imm(rd: int, imm8: int, rot4: int = 0, cond: int = 0xE) -> int:
    return (cond << 28) | 0x03A00000 | (rd << 12) | (rot4 << 8) | (imm8 & 0xFF)


def enc_mov_reg(rd: int, rm: int, cond: int = 0xE) -> int:
    return (cond << 28) | 0x01A00000 | (rd << 12) | rm


def enc_add_imm(rd: int, rn: int, imm8: int, rot4: int = 0, cond: int = 0xE) -> int:
    return (cond << 28) | 0x02800000 | (rn << 16) | (rd << 12) | (rot4 << 8) | (imm8 & 0xFF)


def enc_cmp_imm(rn: int, imm8: int, rot4: int = 0, cond: int = 0xE) -> int:
    return (cond << 28) | 0x03500000 | (rn << 16) | (rot4 << 8) | (imm8 & 0xFF)


def enc_and_imm(rd: int, rn: int, imm8: int, cond: int = 0xE) -> int:
    return (cond << 28) | 0x02000000 | (rn << 16) | (rd << 12) | (imm8 & 0xFF)


def build_initial_dump_buf() -> bytes:
    buf = bytearray(DUMP_BUF_SIZE)
    buf[0:8] = DUMP_MAGIC
    struct.pack_into("<I", buf, 0x30, 0xFFFFFFFF)  # dump_rc sentinel
    buf[DUMP_PATH_OFF : DUMP_PATH_OFF + len(DUMP_PATH_BYTES)] = DUMP_PATH_BYTES
    buf[0x1F4 : 0x1F4 + len(DUMP_END_MARKER)] = DUMP_END_MARKER
    return bytes(buf)


def assemble_p0c_code(base_addr: int = CODE_BASE_ADDR) -> tuple[bytes, dict[str, int]]:
    """Assemble pure ARM32 P0-C probe handlers with literal pool at the end."""
    words: list[int] = []
    labels: dict[str, int] = {}
    branches: list[tuple[int, str, int, bool]] = []
    lit_refs: list[tuple[int, int, int]] = []  # (word_idx, rd, value)

    def pc() -> int:
        return base_addr + len(words) * 4

    def label(name: str) -> None:
        labels[name] = pc()

    def emit(w: int) -> None:
        words.append(w & 0xFFFFFFFF)

    def emit_b_lbl(name: str, cond: int = 0xE, is_bl: bool = False) -> None:
        branches.append((len(words), name, cond, is_bl))
        words.append(0)

    def emit_ldr_lit(rd: int, val: int) -> None:
        lit_refs.append((len(words), rd, val & 0xFFFFFFFF))
        words.append(0)

    def emit_b_abs(target: int, is_bl: bool = False) -> None:
        emit(encode_b(pc(), target, is_bl=is_bl))

    # ------------------------------------------------------------------
    # Common helper: log_ring_entry
    #   Input: r4 = tag (1/2/3), r5 = r0_val, r6 = r1_val, r7 = r2_val,
    #          r8 = r3_val, r9 = orig_lr
    #   Clobbers: r0, r1, r2, r3, ip
    # ------------------------------------------------------------------
    label("log_ring_entry")
    emit_ldr_lit(0, DUMP_BUF_ADDR)
    emit(enc_ldr_imm(1, 0, 0x24))          # r1 = ring_count
    emit(enc_add_imm(2, 1, 1))             # r2 = ring_count + 1
    emit(enc_str_imm(2, 0, 0x24))          # store ring_count
    emit(enc_and_imm(1, 1, 15))            # idx = old_count & 15
    # offset = 0x40 + idx * 24 = 0x40 + (idx + (idx << 1)) << 3
    emit(0xE0812081)                       # add r2, r1, r1, lsl #1  (r2 = idx*3)
    emit(0xE0803182)                       # add r3, r0, r2, lsl #3  (r3 = buf + idx*24)
    emit(enc_add_imm(3, 3, 0x40))          # r3 = &ring[idx]
    emit(enc_str_imm(4, 3, 0x00))          # tag
    emit(enc_str_imm(9, 3, 0x04))          # lr
    emit(enc_str_imm(5, 3, 0x08))          # r0
    emit(enc_str_imm(6, 3, 0x0C))          # r1
    emit(enc_str_imm(7, 3, 0x10))          # r2
    emit(enc_str_imm(8, 3, 0x14))          # r3
    emit(0xE12FFF1E)                       # bx lr

    # ------------------------------------------------------------------
    # Helper: capture_e1_to_e5_and_dump_once
    #   Runs ONLY on 2nd close (r0==2 in 0x014C9248) when once_flag==0.
    #   Clobbers: r0..r3, r4, r5, r6, ip, lr (caller saved full r0-r12,lr,cpsr).
    # ------------------------------------------------------------------
    label("capture_and_dump_once")
    emit(0xE92D4070)                       # push {r4, r5, r6, lr} (16B -> 8B aligned)
    emit_ldr_lit(4, DUMP_BUF_ADDR)         # r4 = DUMP_BUF

    # Increment close_count at +0x28
    emit(enc_ldr_imm(1, 4, 0x28))
    emit(enc_add_imm(1, 1, 1))
    emit(enc_str_imm(1, 4, 0x28))
    emit(enc_cmp_imm(1, 2))                # wait until 2nd close
    emit_b_lbl("dump_exit", cond=0x3)      # blo dump_exit (if close_count < 2)

    # Check once_flag at +0x2C
    emit(enc_ldr_imm(2, 4, 0x2C))
    emit(enc_cmp_imm(2, 0))
    emit_b_lbl("dump_exit", cond=0x1)      # bne dump_exit
    emit(enc_mov_imm(2, 1))
    emit(enc_str_imm(2, 4, 0x2C))          # once_flag = 1 immediately

    # E1: [0x00108004]
    emit_ldr_lit(3, ADDR_L1_SEC1)
    emit(enc_ldr_imm(0, 3, 0))
    emit(enc_str_imm(0, 4, 0x08))
    # If (E1 & 3) == 1 (coarse L2 table), also read L2 entry #3 for 0x00103000
    emit(enc_and_imm(1, 0, 3))
    emit(enc_cmp_imm(1, 1))
    emit(enc_mov_imm(2, 0))
    emit_b_lbl("e1_no_l2", cond=0x1)       # bne e1_no_l2
    emit(0xE3C01C03)                       # bic r1, r0, #0x300
    emit(0xE3C110FF)                       # bic r1, r1, #0xFF  (r1 = L2 base)
    emit(enc_ldr_imm(2, 1, 12))            # L2[3]
    label("e1_no_l2")
    emit(enc_str_imm(2, 4, 0x34))

    # E2: SCTLR = mrc p15, 0, r0, c1, c0, 0
    emit(0xEE110F10)                       # mrc 15, 0, r0, cr1, cr0, {0}
    emit(enc_str_imm(0, 4, 0x0C))

    # E3: [0x0005BACC] and [0x0005BAC8]
    emit_ldr_lit(3, ADDR_TTBR0_VAR)
    emit(enc_ldr_imm(0, 3, 0))
    emit(enc_str_imm(0, 4, 0x10))
    emit_ldr_lit(3, ADDR_CORE_GATE)
    emit(enc_ldr_imm(0, 3, 0))
    emit(enc_str_imm(0, 4, 0x14))

    # E4: [0x0007F4F4] (L2 bump high-water-mark) and [0x0007F4F0] (free-list)
    emit_ldr_lit(3, ADDR_L2_COUNT)
    emit(enc_ldr_imm(0, 3, 0))
    emit(enc_str_imm(0, 4, 0x18))
    emit_ldr_lit(3, ADDR_L2_FREELIST)
    emit(enc_ldr_imm(0, 3, 0))
    emit(enc_str_imm(0, 4, 0x1C))

    # E5: DACR = mrc p15, 0, r0, c3, c0, 0
    emit(0xEE130F10)                       # mrc 15, 0, r0, cr3, cr0, {0}
    emit(enc_str_imm(0, 4, 0x20))

    # Clean+Inv D-cache on 512B buffer before DMA SD write: 0x00058F84(buf, 512)
    emit(0xF57FF04F)                       # dsb sy
    emit(enc_mov_reg(0, 4))                # r0 = DUMP_BUF_ADDR
    emit(enc_mov_imm(1, 2, rot4=12))       # r1 = 512 (2 ror 24 == 2 << 8 == 512)
    emit_b_abs(ADDR_DCACHE_CLEAN_INV, is_bl=True)
    emit(0xF57FF04F)                       # dsb sy

    # Call 0x014D5D18(path=buf+0x1C0, mode=1, buf=buf, len=512)
    emit(enc_add_imm(0, 4, 7, rot4=13))    # 7 ror 26 == 7 << 6 == 0x1C0!
    emit(enc_mov_imm(1, 1))                # mode = 1 (create/write)
    emit(enc_mov_reg(2, 4))                # buf = DUMP_BUF_ADDR
    emit(enc_mov_imm(3, 2, rot4=12))       # len = 512
    emit_b_abs(ADDR_SD_RW_FILE, is_bl=True)
    emit(enc_str_imm(0, 4, 0x30))          # store dump_rc

    label("dump_exit")
    emit(0xE8BD8070)                       # pop {r4, r5, r6, pc}

    # ------------------------------------------------------------------
    # Hook 1: 0x01477D28 (Fn dispatcher) -> tag=1, r1=[0x011A8E84] (slot)
    # ------------------------------------------------------------------
    label("hook_fn_dispatch")
    emit(0xE92D5FFF)                       # push {r0-r12, lr} (56B = 8B aligned)
    emit(0xE10F4000)                       # mrs r4, cpsr
    emit(0xE92D0030)                       # push {r4, r5} (8B -> 64B = 8B aligned)
    emit(enc_mov_reg(5, 0))                # r5 = orig r0
    emit_ldr_lit(6, ADDR_SLOT_BYTE)
    emit(enc_ldr_imm(6, 6, 0, byte=True))  # r6 = *(uint8_t *)0x011A8E84 (Fn slot!)
    emit(enc_mov_reg(7, 2))                # r7 = orig r2
    emit(enc_mov_reg(8, 3))                # r8 = orig r3
    emit(enc_mov_reg(9, 14))               # r9 = orig lr
    emit(enc_mov_imm(4, 1))                # tag = 1
    emit_b_lbl("log_ring_entry", is_bl=True)
    emit(0xE8BD0030)                       # pop {r4, r5}
    emit(0xE128F004)                       # msr cpsr_f, r4 (restore APSR flags)
    emit(0xE8BD5FFF)                       # pop {r0-r12, lr}
    emit(ORIG_FN_DISP)                     # displaced push {r4, r5, fp, lr}
    emit_b_abs(ADDR_FN_DISP + 4)

    # ------------------------------------------------------------------
    # Hook 2: 0x00BEDC2C (Fn slot map) -> tag=2, r0=slot
    # ------------------------------------------------------------------
    label("hook_fn_slot")
    emit(0xE92D5FFF)                       # push {r0-r12, lr}
    emit(0xE10F4000)                       # mrs r4, cpsr
    emit(0xE92D0030)                       # push {r4, r5}
    emit(enc_mov_reg(5, 0))                # r5 = slot (r0)
    emit(enc_mov_reg(6, 1))
    emit(enc_mov_reg(7, 2))
    emit(enc_mov_reg(8, 3))
    emit(enc_mov_reg(9, 14))
    emit(enc_mov_imm(4, 2))                # tag = 2
    emit_b_lbl("log_ring_entry", is_bl=True)
    emit(0xE8BD0030)                       # pop {r4, r5}
    emit(0xE128F004)                       # msr cpsr_f, r4
    emit(0xE8BD5FFF)                       # pop {r0-r12, lr}
    emit(ORIG_FN_SLOT)                     # displaced push {fp, lr}
    emit_b_abs(ADDR_FN_SLOT + 4)

    # ------------------------------------------------------------------
    # Hook 3: 0x014C9248 (Menu notify) -> tag=3, cmd/req/reason/prop
    #   If r0 == 2 (CLOSE), calls capture_and_dump_once (fires on 2nd close).
    # ------------------------------------------------------------------
    label("hook_notify")
    emit(0xE92D5FFF)                       # push {r0-r12, lr}
    emit(0xE10F4000)                       # mrs r4, cpsr
    emit(0xE92D0030)                       # push {r4, r5}
    emit(enc_mov_reg(5, 0))                # r5 = cmd (r0)
    emit(enc_mov_reg(6, 1))                # r6 = req (r1)
    emit(enc_mov_reg(7, 2))                # r7 = reason (r2)
    emit(enc_mov_reg(8, 3))                # r8 = prop (r3)
    emit(enc_mov_reg(9, 14))               # r9 = orig lr
    emit(enc_mov_imm(4, 3))                # tag = 3
    emit_b_lbl("log_ring_entry", is_bl=True)
    emit(enc_cmp_imm(5, 2))                # if cmd == 2 (CLOSE)
    emit_b_lbl("capture_and_dump_once", cond=0x0, is_bl=True)  # bleq
    emit(0xE8BD0030)                       # pop {r4, r5}
    emit(0xE128F004)                       # msr cpsr_f, r4
    emit(0xE8BD5FFF)                       # pop {r0-r12, lr}
    emit(ORIG_NOTIFY)                      # displaced push {r3, r4, fp, lr}
    emit_b_abs(ADDR_NOTIFY + 4)

    # Append deduplicated literal pool
    lit_pool: dict[int, int] = {}
    for w_idx, rd, val in lit_refs:
        if val not in lit_pool:
            lit_pool[val] = pc()
            emit(val)
        lit_pc = lit_pool[val]
        inst_pc = base_addr + w_idx * 4
        off = lit_pc - (inst_pc + 8)
        if not (0 <= off < 0x1000):
            raise ValueError(f"Literal pool offset out of range: {off}")
        words[w_idx] = enc_ldr_imm(rd, 15, off)

    # Patch internal label branches
    for w_idx, name, cond, is_bl in branches:
        inst_pc = base_addr + w_idx * 4
        words[w_idx] = encode_b(inst_pc, labels[name], cond=cond, is_bl=is_bl)

    code_bytes = struct.pack(f"<{len(words)}I", *words)
    if base_addr + len(code_bytes) > CODE_LIMIT_ADDR:
        raise ValueError(f"P0-C code overflow: {len(code_bytes)} B")
    return code_bytes, labels


def parse_zqp0c_bin(data: bytes) -> dict[str, Any]:
    """Decode a 512-byte ZQP0C.BIN dump returned from the camera."""
    if len(data) != DUMP_BUF_SIZE:
        raise ValueError(f"Expected 512 bytes, got {len(data)}")
    if data[0:8] != DUMP_MAGIC:
        raise ValueError(f"Bad magic: {data[0:8]!r}")
    e1, e2, e3_ttbr, e3_gate, e4_cnt, e4_fl, e5, rcnt, ccnt, once, drc, e1_l2 = (
        struct.unpack_from("<12I", data, 0x08)
    )
    ring = []
    n = min(rcnt, 16)
    for i in range(n):
        tag, lr, r0, r1, r2, r3 = struct.unpack_from("<6I", data, 0x40 + i * 24)
        ring.append(
            {
                "slot": i,
                "tag": tag,
                "lr": f"0x{lr:08x}",
                "r0": f"0x{r0:08x}",
                "r1": f"0x{r1:08x}",
                "r2": f"0x{r2:08x}",
                "r3": f"0x{r3:08x}",
            }
        )
    path_raw = data[DUMP_PATH_OFF : DUMP_PATH_OFF + 16].split(b"\x00", 1)[0]
    return {
        "magic": data[0:6].decode("ascii"),
        "E1_l1_sec1_0x108004": f"0x{e1:08x}",
        "E1_l2_entry3_if_coarse": f"0x{e1_l2:08x}",
        "E2_sctlr": f"0x{e2:08x}",
        "E3_ttbr0_0x5bacc": f"0x{e3_ttbr:08x}",
        "E3_core_gate_0x5bac8": e3_gate,
        "E4_l2_peak_count_0x7f4f4": e4_cnt,
        "E4_l2_freelist_0x7f4f0": f"0x{e4_fl:08x}",
        "E5_dacr": f"0x{e5:08x}",
        "ring_count": rcnt,
        "close_count": ccnt,
        "once_flag": once,
        "dump_rc": f"0x{drc:08x}",
        "path_in_ram": path_raw.decode("ascii", errors="replace"),
        "end_marker_ok": data[0x1F4 : 0x1F4 + len(DUMP_END_MARKER)] == DUMP_END_MARKER,
        "ring": ring,
    }


def self_test_arm32_probe(code_bytes: bytes, labels: dict[str, int]) -> dict[str, Any]:
    """Bit-exact ARM32 mini-emulator verifying every probe instruction & invariant."""
    mem: dict[int, int] = {}

    def write_bytes(addr: int, b: bytes) -> None:
        for i, byte in enumerate(b):
            mem[addr + i] = byte

    def read_u32(addr: int) -> int:
        return sum(mem.get(addr + i, 0) << (8 * i) for i in range(4))

    def write_u32(addr: int, val: int) -> None:
        val &= 0xFFFFFFFF
        for i in range(4):
            mem[addr + i] = (val >> (8 * i)) & 0xFF

    def read_bytes(addr: int, n: int) -> bytes:
        return bytes(mem.get(addr + i, 0) for i in range(n))

    write_bytes(DUMP_BUF_ADDR, build_initial_dump_buf())
    write_bytes(CODE_BASE_ADDR, code_bytes)
    # Seed simulated hardware RAM values matching Zaka Round 2 predictions
    write_u32(ADDR_L1_SEC1, 0x00114C06)
    write_u32(ADDR_TTBR0_VAR, 0x00108000)
    write_u32(ADDR_CORE_GATE, 2)
    write_u32(ADDR_L2_COUNT, 17)
    write_u32(ADDR_L2_FREELIST, 0)
    mem[ADDR_SLOT_BYTE] = 2  # Fn3 slot=2

    cache_calls: list[tuple[int, int]] = []
    sd_calls: list[tuple[bytes, int, bytes]] = []

    def run_hook(entry: int, orig_resume: int, displaced: int, init_regs: list[int], init_cpsr: int) -> tuple[list[int], int]:
        regs = list(init_regs)
        cpsr = init_cpsr
        pc = entry
        steps = 0
        saw_displaced = False
        while pc != orig_resume:
            steps += 1
            if steps > 5000:
                raise RuntimeError(f"Step limit exceeded at pc=0x{pc:08x}")
            if pc == ADDR_DCACHE_CLEAN_INV:
                assert (regs[13] & 7) == 0, f"Unaligned SP at cache call: 0x{regs[13]:08x}"
                cache_calls.append((regs[0], regs[1]))
                pc = regs[14]
                continue
            if pc == ADDR_SD_RW_FILE:
                assert (regs[13] & 7) == 0, f"Unaligned SP at SD call: 0x{regs[13]:08x}"
                # Simulate 0x14D5D40 overwriting drive letter 'A' into writable RAM path
                mem[regs[0]] = ord("A")
                path_b = read_bytes(regs[0], 16).split(b"\x00", 1)[0]
                buf_b = read_bytes(regs[2], regs[3])
                sd_calls.append((path_b, regs[1], buf_b))
                regs[0] = 0  # E_OK
                pc = regs[14]
                continue

            w = read_u32(pc)
            if w == displaced:
                # Verify original displaced prologue executes with original registers/SP/flags!
                assert regs[:13] == init_regs[:13], f"Reg clobber before displaced: {regs[:13]} != {init_regs[:13]}"
                assert regs[14] == init_regs[14], "LR clobber"
                assert regs[13] == init_regs[13], "SP clobber"
                assert (cpsr & 0xF0000000) == (init_cpsr & 0xF0000000), "APSR clobber"
                saw_displaced = True
                # Execute next word (must be b orig_resume)
                pc += 4
                continue

            cond = (w >> 28) & 0xF
            N, Z, C, V = (cpsr >> 31) & 1, (cpsr >> 30) & 1, (cpsr >> 29) & 1, (cpsr >> 28) & 1
            take = {
                0x0: Z == 1,
                0x1: Z == 0,
                0x2: C == 1,
                0x3: C == 0,
                0xE: True,
                0xF: True,
            }.get(cond)
            if take is None:
                raise RuntimeError(f"Unsupported cond 0x{cond:x} at 0x{pc:08x}")
            if not take:
                pc += 4
                continue

            # DSB SY
            if w == 0xF57FF04F:
                pc += 4
                continue
            # MRC p15 SCTLR / DACR
            if w == 0xEE110F10:
                regs[0] = 0x10C5387D
                pc += 4
                continue
            if w == 0xEE130F10:
                regs[0] = 0x55555555
                pc += 4
                continue
            # MRS r4, cpsr
            if w == 0xE10F4000:
                regs[4] = cpsr
                pc += 4
                continue
            # MSR cpsr_f, r4
            if w == 0xE128F004:
                cpsr = (cpsr & 0x0FFFFFFF) | (regs[4] & 0xF0000000)
                pc += 4
                continue
            # BX LR
            if w == 0xE12FFF1E:
                pc = regs[14]
                continue
            # B / BL
            if (w & 0x0E000000) == 0x0A000000:
                is_bl = bool((w >> 24) & 1)
                imm24 = w & 0xFFFFFF
                if imm24 & 0x800000:
                    imm24 -= 0x1000000
                if is_bl:
                    regs[14] = pc + 4
                pc = (pc + 8 + (imm24 << 2)) & 0xFFFFFFFF
                continue
            # PUSH (stmdb sp!)
            if (w & 0x0FFF0000) == 0x092D0000:
                mask = w & 0xFFFF
                cnt = bin(mask).count("1")
                regs[13] = (regs[13] - cnt * 4) & 0xFFFFFFFF
                p = regs[13]
                for r in range(16):
                    if mask & (1 << r):
                        write_u32(p, regs[r])
                        p += 4
                pc += 4
                continue
            # POP (ldmia sp!)
            if (w & 0x0FFF0000) == 0x08BD0000:
                mask = w & 0xFFFF
                p = regs[13]
                new_pc = None
                for r in range(16):
                    if mask & (1 << r):
                        v = read_u32(p)
                        p += 4
                        if r == 15:
                            new_pc = v
                        else:
                            regs[r] = v
                regs[13] = p & 0xFFFFFFFF
                pc = new_pc if new_pc is not None else pc + 4
                continue
            # LDR / STR imm
            if (w & 0x0E000000) == 0x04000000:
                load = bool((w >> 20) & 1)
                byte = bool((w >> 22) & 1)
                rn = (w >> 16) & 0xF
                rd = (w >> 12) & 0xF
                imm12 = w & 0xFFF
                base = (pc + 8) if rn == 15 else regs[rn]
                addr = (base + imm12) & 0xFFFFFFFF
                if load:
                    regs[rd] = mem.get(addr, 0) if byte else read_u32(addr)
                else:
                    if byte:
                        mem[addr] = regs[rd] & 0xFF
                    else:
                        write_u32(addr, regs[rd])
                pc += 4
                continue
            # Data processing
            if (w & 0x0C000000) == 0x00000000:
                is_imm = bool((w >> 25) & 1)
                op = (w >> 21) & 0xF
                s_bit = bool((w >> 20) & 1)
                rn = (w >> 16) & 0xF
                rd = (w >> 12) & 0xF
                if is_imm:
                    rot = ((w >> 8) & 0xF) * 2
                    imm8 = w & 0xFF
                    op2 = ((imm8 >> rot) | (imm8 << (32 - rot))) & 0xFFFFFFFF if rot else imm8
                else:
                    rm = w & 0xF
                    sh_i = (w >> 7) & 31
                    sh_t = (w >> 5) & 3
                    v = regs[rm] & 0xFFFFFFFF
                    assert sh_t == 0
                    op2 = (v << sh_i) & 0xFFFFFFFF
                a = regs[rn] & 0xFFFFFFFF
                if op == 0x0:
                    res = a & op2
                elif op == 0x4:
                    res = (a + op2) & 0xFFFFFFFF
                elif op == 0xA:  # CMP
                    full = a - op2
                    res = full & 0xFFFFFFFF
                    c_out = 1 if a >= op2 else 0
                    v_out = 1 if (((a ^ op2) & (a ^ res)) >> 31) else 0
                    cpsr = (cpsr & 0x0FFFFFFF) | (((res >> 31) & 1) << 31) | ((1 if res == 0 else 0) << 30) | (c_out << 29) | (v_out << 28)
                    pc += 4
                    continue
                elif op == 0xD:
                    res = op2
                elif op == 0xE:
                    res = a & (~op2 & 0xFFFFFFFF)
                else:
                    raise RuntimeError(f"Unsupported DP op {op} at 0x{pc:08x}: 0x{w:08x}")
                assert not s_bit
                regs[rd] = res
                pc += 4
                continue
            raise RuntimeError(f"Unhandled ARM insn at 0x{pc:08x}: 0x{w:08x}")

        assert saw_displaced, "Displaced instruction did not run"
        return regs, cpsr

    def make_regs(r0: int, r1: int, r2: int, r3: int, lr: int) -> list[int]:
        return [r0, r1, r2, r3, 0x4444, 0x5555, 0x6666, 0x7777, 0x8888, 0x9999, 0xAAAA, 0xBBBB, 0xCCCC, 0x00107F00, lr, 0]

    # 1. Fn3 press -> 0x01477D28 & 0x00BEDC2C
    run_hook(labels["hook_fn_dispatch"], ADDR_FN_DISP + 4, ORIG_FN_DISP, make_regs(0x11, 0, 0, 0, 0x013CA990), 0xA0000010)
    run_hook(labels["hook_fn_slot"], ADDR_FN_SLOT + 4, ORIG_FN_SLOT, make_regs(2, 0, 0, 0, 0x01477D4C), 0x50000010)
    # 2. Menu OPEN, NAV, CLOSE #1 (BACK r2=0x23) -> must NOT dump yet
    run_hook(labels["hook_notify"], ADDR_NOTIFY + 4, ORIG_NOTIFY, make_regs(1, 0x0D, 0x25, 0x1D6, 0x013664FC), 0x60000010)
    run_hook(labels["hook_notify"], ADDR_NOTIFY + 4, ORIG_NOTIFY, make_regs(4, 0x0D, 0x25, 0x1D6, 0x013661F0), 0x60000010)
    run_hook(labels["hook_notify"], ADDR_NOTIFY + 4, ORIG_NOTIFY, make_regs(2, 0x0D, 0x23, 0x1D6, 0x01366568), 0x60000010)
    assert len(sd_calls) == 0, "Should not dump on 1st close"
    # 3. CLOSE #2 (OK r2=0x22) -> MUST dump ONCE!
    run_hook(labels["hook_notify"], ADDR_NOTIFY + 4, ORIG_NOTIFY, make_regs(2, 0x0D, 0x22, 0x1D6, 0x01366568), 0xF0000010)
    assert len(sd_calls) == 1, f"Expected 1 SD dump, got {len(sd_calls)}"
    assert len(cache_calls) == 1 and cache_calls[0] == (DUMP_BUF_ADDR, 512)
    # 4. CLOSE #3 -> once_flag prevents duplicate dump!
    run_hook(labels["hook_notify"], ADDR_NOTIFY + 4, ORIG_NOTIFY, make_regs(2, 0x0D, 0x22, 0x1D6, 0x01366568), 0x10000010)
    assert len(sd_calls) == 1, "once_flag failed to prevent 2nd dump"

    path_b, mode, dumped = sd_calls[0]
    assert path_b == b"A:\\ZQP0C.BIN", path_b
    assert mode == 1
    parsed = parse_zqp0c_bin(dumped)
    assert parsed["E1_l1_sec1_0x108004"] == "0x00114c06"
    assert parsed["E2_sctlr"] == "0x10c5387d"
    assert parsed["E3_ttbr0_0x5bacc"] == "0x00108000"
    assert parsed["E3_core_gate_0x5bac8"] == 2
    assert parsed["E4_l2_peak_count_0x7f4f4"] == 17
    assert parsed["E5_dacr"] == "0x55555555"
    assert parsed["ring_count"] == 6
    assert parsed["close_count"] == 2
    assert parsed["once_flag"] == 1
    assert parsed["end_marker_ok"] is True
    assert parsed["ring"][0]["tag"] == 1 and parsed["ring"][0]["r1"] == "0x00000002"
    assert parsed["ring"][1]["tag"] == 2 and parsed["ring"][1]["r0"] == "0x00000002"
    assert parsed["ring"][4]["tag"] == 3 and parsed["ring"][4]["r2"] == "0x00000023"
    assert parsed["ring"][5]["tag"] == 3 and parsed["ring"][5]["r2"] == "0x00000022"
    return parsed


def build_p0c_image(src_path: Path, out_path: Path, manifest_path: Path) -> dict[str, Any]:
    if out_path.exists() or manifest_path.exists():
        raise FileExistsError("Refusing to overwrite existing output/manifest")
    raw = src_path.read_bytes()
    src_sha = sha256_bytes(raw)
    if len(raw) != OWNER_FULL_SIZE or src_sha != OWNER_FULL_SHA256:
        raise ValueError(f"Source identity mismatch: size={len(raw)}, sha256={src_sha}")

    # Verify all four stock words and clean zero target span before patching
    checks = [
        (ADDR_L2_CAP, ORIG_L2_CAP, "L2_CAP"),
        (ADDR_FN_DISP, ORIG_FN_DISP, "FN_DISP"),
        (ADDR_FN_SLOT, ORIG_FN_SLOT, "FN_SLOT"),
        (ADDR_NOTIFY, ORIG_NOTIFY, "NOTIFY"),
    ]
    for addr, exp, name in checks:
        got = struct.unpack_from("<I", raw, addr)[0]
        if got != exp:
            raise ValueError(f"Stock word mismatch at {name} 0x{addr:08x}: got 0x{got:08x}, exp 0x{exp:08x}")
    if raw[DUMP_BUF_ADDR:CODE_LIMIT_ADDR] != bytes(CODE_LIMIT_ADDR - DUMP_BUF_ADDR):
        raise ValueError("Target span [0x00103200,0x00103800) is not clean zero in source image")

    code_bytes, labels = assemble_p0c_code(CODE_BASE_ADDR)
    emu_parsed = self_test_arm32_probe(code_bytes, labels)
    init_buf = build_initial_dump_buf()

    img = bytearray(raw)
    struct.pack_into("<I", img, ADDR_L2_CAP, NEW_L2_CAP)
    struct.pack_into("<I", img, ADDR_FN_DISP, encode_b(ADDR_FN_DISP, labels["hook_fn_dispatch"]))
    struct.pack_into("<I", img, ADDR_FN_SLOT, encode_b(ADDR_FN_SLOT, labels["hook_fn_slot"]))
    struct.pack_into("<I", img, ADDR_NOTIFY, encode_b(ADDR_NOTIFY, labels["hook_notify"]))
    img[DUMP_BUF_ADDR : DUMP_BUF_ADDR + DUMP_BUF_SIZE] = init_buf
    img[CODE_BASE_ADDR : CODE_BASE_ADDR + len(code_bytes)] = code_bytes

    out_bytes = bytes(img)
    out_sha = sha256_bytes(out_bytes)

    # Independent whole-file diff verification
    diff_ranges: list[tuple[int, int]] = []
    i = 0
    while i < len(raw):
        if raw[i] != out_bytes[i]:
            start = i
            while i < len(raw) and raw[i] != out_bytes[i]:
                i += 1
            diff_ranges.append((start, i))
        else:
            i += 1
    for lo, hi in diff_ranges:
        allowed = (
            (lo >= ADDR_L2_CAP and hi <= ADDR_L2_CAP + 4)
            or (lo >= ADDR_FN_DISP and hi <= ADDR_FN_DISP + 4)
            or (lo >= ADDR_FN_SLOT and hi <= ADDR_FN_SLOT + 4)
            or (lo >= ADDR_NOTIFY and hi <= ADDR_NOTIFY + 4)
            or (lo >= DUMP_BUF_ADDR and hi <= CODE_BASE_ADDR + len(code_bytes))
        )
        if not allowed:
            raise AssertionError(f"Unexpected modified byte range [0x{lo:08x}, 0x{hi:08x})")

    out_path.write_bytes(out_bytes)
    manifest = {
        "name": "X100F-2.12-P0-C-ReadOnly-Observation-Probe",
        "source_ffboot_size": len(raw),
        "source_ffboot_sha256": src_sha,
        "output_ffboot_size": len(out_bytes),
        "output_ffboot_sha256": out_sha,
        "dump_buf_range": [f"0x{DUMP_BUF_ADDR:08x}", f"0x{DUMP_BUF_ADDR + DUMP_BUF_SIZE:08x}"],
        "code_range": [f"0x{CODE_BASE_ADDR:08x}", f"0x{CODE_BASE_ADDR + len(code_bytes):08x}"],
        "code_size_bytes": len(code_bytes),
        "labels": {k: f"0x{v:08x}" for k, v in labels.items()},
        "patches": [
            {"site": f"0x{ADDR_L2_CAP:08x}", "old": f"0x{ORIG_L2_CAP:08x}", "new": f"0x{NEW_L2_CAP:08x}", "purpose": "L2 cap 512->480 (ceiling 0x00100000)"},
            {"site": f"0x{ADDR_FN_DISP:08x}", "old": f"0x{ORIG_FN_DISP:08x}", "new": f"0x{encode_b(ADDR_FN_DISP, labels['hook_fn_dispatch']):08x}", "purpose": "read-only Fn dispatch log"},
            {"site": f"0x{ADDR_FN_SLOT:08x}", "old": f"0x{ORIG_FN_SLOT:08x}", "new": f"0x{encode_b(ADDR_FN_SLOT, labels['hook_fn_slot']):08x}", "purpose": "read-only Fn slot log"},
            {"site": f"0x{ADDR_NOTIFY:08x}", "old": f"0x{ORIG_NOTIFY:08x}", "new": f"0x{encode_b(ADDR_NOTIFY, labels['hook_notify']):08x}", "purpose": "read-only menu notify log + once_flag dump on 2nd close"},
        ],
        "diff_ranges": [[f"0x{lo:08x}", f"0x{hi:08x}"] for lo, hi in diff_ranges],
        "arm32_emulator_self_test": "PASS",
        "emu_sample": emu_parsed,
        "output_sd_file": "A:\\ZQP0C.BIN",
        "safety": {
            "nvram_writes": 0,
            "c1_c7_writes": 0,
            "flash_writes": 0,
            "preload_sd_calls": 0,
            "hardware_tested": False,
        },
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build or parse X100F 2.12 P0-C read-only observation probe.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_selftest = sub.add_parser("selftest", help="Assemble probe and run bit-exact ARM32 emulator self-test")
    p_build = sub.add_parser("build", help="Build private ffboot_p0c.bin + manifest from verified Owner Full")
    p_build.add_argument("--image", required=True, type=Path)
    p_build.add_argument("--out", required=True, type=Path)
    p_build.add_argument("--manifest", required=True, type=Path)
    p_parse = sub.add_parser("parse", help="Decode 512-byte ZQP0C.BIN captured from camera")
    p_parse.add_argument("dump", type=Path)

    args = ap.parse_args(argv)
    if args.cmd == "selftest":
        code, labels = assemble_p0c_code()
        parsed = self_test_arm32_probe(code, labels)
        print(json.dumps({"selftest": "PASS", "code_bytes": len(code), "labels": {k: hex(v) for k, v in labels.items()}, "parsed": parsed}, indent=2))
        return 0
    if args.cmd == "build":
        m = build_p0c_image(args.image, args.out, args.manifest)
        print(json.dumps({k: m[k] for k in ("output_ffboot_size", "output_ffboot_sha256", "code_size_bytes", "arm32_emulator_self_test", "output_sd_file")}, indent=2))
        return 0
    if args.cmd == "parse":
        print(json.dumps(parse_zqp0c_bin(args.dump.read_bytes()), indent=2))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
