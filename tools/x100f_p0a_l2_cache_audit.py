#!/usr/bin/env python3
"""Read-only ARM32 static auditor for X100F 2.12 P0-A / P0-B blockers.

Pure Python standard library (zero external dependencies) so it runs identically
on Linux cloud or Windows MSI directly against Owner Full ``ffboot.bin``.

Covers four bounded, fail-closed static checks:
1. Cache-maintenance entry table (0x00058F84..0x000590C0): detects whether
   0x00058F84 clobbers r2 (0xE3A02001 = mov r2, #1) and resolves exact D/I-cache
   wrapper entries and CP15 c7 instructions.
2. L2 coarse page-table allocator (0x000580D0, 0x00058748, 0x00058868 + direct
   BL callers) and 3-layer cave ownership audit (literal, movw/movt base, and
   base-below-window + offset per R15).
3. Hook ABI classification (function prologue vs mid-function) across the six
   PR #50 anchors plus clean entry candidate 0x014C9248 and open-tail callees.
4. Owner Full vs Analysis Copy persistence delta classification
   (0x00CC0B0C, 0x00CC17A8..0x00CC17F8, 0x00CC1904).

Never modifies any image, never executes firmware, never generates SD binaries.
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
ANALYSIS_COPY_SHA256 = (
    "adf69277287b837222aa29aafe463f455658a47ec22164f41d548ac30e4fdbec"
)

CACHE_TABLE_START = 0x00058F84
CACHE_TABLE_END = 0x000590C0
L2_BUILDER_ADDR = 0x000580D0
MMU_MAP_ADDR = 0x00058748
MMU_INIT_ADDR = 0x00058868
L2_POOL_BASE = 0x00088000
L1_TABLE_BASE = 0x00108000

DEFAULT_HOOK_CANDIDATES: dict[str, int] = {
    "lookup_desc": 0x00BEC034,
    "avail_provider": 0x014CA15C,
    "current_token": 0x014C8348,
    "notify_callee_candidate": 0x014C9248,
    "open_tail_mid": 0x013664E0,
    "nav_tail_mid": 0x013661DC,
    "close_tail_mid": 0x01366564,
}

DEFAULT_CAVE_WINDOWS: dict[str, tuple[int, int]] = {
    "below_ttbr0_candidate": (0x001031D8, 0x00108000),
    "xpan_v22_scheme_e_claim": (0x000E4000, 0x000F9000),
    "r15_owned_regression_control": (0x00F5A000, 0x00F5F000),
}

PERSISTENCE_DELTA_SITES = (0x00CC0B0C, 0x00CC17A8, 0x00CC1904)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def u32(buf: bytes, off: int) -> int:
    return struct.unpack_from("<I", buf, off)[0]


def sign_extend(val: int, bits: int) -> int:
    sign = 1 << (bits - 1)
    return (val & (sign - 1)) - (val & sign)


def ror32(val: int, rot: int) -> int:
    rot &= 31
    if rot == 0:
        return val & 0xFFFFFFFF
    return ((val >> rot) | (val << (32 - rot))) & 0xFFFFFFFF


def decode_branch_target(pc: int, word: int) -> tuple[str, int] | None:
    """Decode unconditional/conditional ARM B or BL instruction."""
    cond = (word >> 28) & 0xF
    if cond == 0xF:
        return None
    if ((word >> 25) & 0x7) != 0b101:
        return None
    is_bl = bool((word >> 24) & 1)
    imm24 = sign_extend(word & 0xFFFFFF, 24)
    target = (pc + 8 + (imm24 << 2)) & 0xFFFFFFFF
    kind = "BL" if is_bl else "B"
    if cond != 0xE:
        kind = f"{kind}.cond{cond:x}"
    return kind, target


def decode_movw_movt(word: int) -> tuple[str, int, int] | None:
    """Decode ARMv7 MOVW / MOVT (always or conditional)."""
    cond = (word >> 28) & 0xF
    if cond == 0xF:
        return None
    op = (word >> 20) & 0xFF
    if op == 0x30:
        kind = "MOVW"
    elif op == 0x34:
        kind = "MOVT"
    else:
        return None
    imm4 = (word >> 16) & 0xF
    rd = (word >> 12) & 0xF
    imm12 = word & 0xFFF
    return kind, rd, (imm4 << 12) | imm12


def decode_mov_imm(word: int) -> tuple[int, int] | None:
    """Decode unconditional ARM MOV Rd, #imm12."""
    if (word & 0xFFF00000) != 0xE3A00000:
        return None
    rd = (word >> 12) & 0xF
    rot = ((word >> 8) & 0xF) * 2
    imm = ror32(word & 0xFF, rot)
    return rd, imm


def decode_cp15_c7(word: int) -> dict[str, Any] | None:
    """Decode ARM MCR p15, 0, Rt, c7, CRm, op2 cache/barrier instructions."""
    if word == 0xF57FF04F:
        return {"mnemonic": "DSB SY"}
    if word == 0xF57FF06F:
        return {"mnemonic": "ISB SY"}
    if (word & 0x0FF00F10) != 0x0E000F10:
        return None
    crn = (word >> 16) & 0xF
    rt = (word >> 12) & 0xF
    op2 = (word >> 5) & 0x7
    crm = word & 0xF
    op1 = (word >> 21) & 0x7
    if op1 != 0:
        return None
    known = {
        (7, 5, 0): "ICIALLU",
        (7, 5, 1): "ICIMVAU",
        (7, 5, 6): "BPIALL",
        (7, 1, 0): "ICIALLUIS",
        (7, 6, 1): "DCIMVAC",
        (7, 10, 1): "DCCMVAC",
        (7, 10, 4): "CP15DSB",
        (7, 5, 4): "CP15ISB",
        (7, 14, 1): "DCCIMVAC",
        (2, 0, 0): "TTBR0_WRITE",
        (3, 0, 0): "DACR_WRITE",
    }
    return {
        "mnemonic": known.get((crn, crm, op2), f"MCR_p15_c{crn}_c{crm}_{op2}"),
        "rt": rt,
        "crn": crn,
        "crm": crm,
        "op2": op2,
    }


def is_arm_prologue(word: int) -> tuple[bool, str]:
    """Classify whether an ARM32 instruction is a standard function prologue."""
    # push {...} / stmdb sp!, {...} (including lr or fp)
    if (word & 0xFFFF0000) == 0xE92D0000:
        reglist = word & 0xFFFF
        if reglist & ((1 << 14) | (1 << 11)):
            return True, f"push_regmask_0x{reglist:04x}"
    # str fp, [sp, #-4]! or str lr, [sp, #-4]!
    if word == 0xE52DB004:
        return True, "str_fp_predec_sp"
    if word == 0xE52DE004:
        return True, "str_lr_predec_sp"
    return False, f"non_prologue_0x{word:08x}"


def is_arm_return(word: int) -> bool:
    if word == 0xE12FFF1E:  # bx lr
        return True
    if (word & 0xFFFF8000) == 0xE8BD8000:  # pop {..., pc}
        return True
    if word == 0xE49DF004:  # ldr pc, [sp], #4
        return True
    return False


def audit_cache_table(
    buf: bytes,
    start: int = CACHE_TABLE_START,
    end: int = CACHE_TABLE_END,
) -> dict[str, Any]:
    """Decode cache wrappers and detect the 0x00058F84 mov r2, #1 clobber bug."""
    if end > len(buf) or start < 0 or start >= end or (start & 3) or (end & 3):
        raise ValueError(f"Invalid cache table span: 0x{start:08x}..0x{end:08x}")

    entries: list[dict[str, Any]] = []
    cp15_ops: list[dict[str, Any]] = []
    first_word = u32(buf, start)
    first_mov = decode_mov_imm(first_word)
    clobbers_r2_to_1 = first_mov == (2, 1)

    for pc in range(start, end, 4):
        w = u32(buf, pc)
        mov = decode_mov_imm(w)
        if mov is not None and mov[0] == 2:
            nxt = u32(buf, pc + 4) if pc + 4 < end else 0
            br = decode_branch_target(pc + 4, nxt) if pc + 4 < end else None
            entries.append(
                {
                    "entry_addr": f"0x{pc:08x}",
                    "word": f"0x{w:08x}",
                    "sets_r2_op": mov[1],
                    "next_branch": (
                        {"kind": br[0], "target": f"0x{br[1]:08x}"} if br else None
                    ),
                }
            )
        cp = decode_cp15_c7(w)
        if cp is not None:
            cp15_ops.append({"pc": f"0x{pc:08x}", "word": f"0x{w:08x}", **cp})

    return {
        "span": [f"0x{start:08x}", f"0x{end:08x}"],
        "first_word_at_0x00058f84": f"0x{first_word:08x}",
        "clobbers_r2_to_1": clobbers_r2_to_1,
        "bug_warning": (
            "0x00058F84 starts with MOV r2, #1 (0xE3A02001): passing r2=4 to "
            "0x00058F84 silently executes D-cache op=1 and NEVER invalidates I-cache."
            if clobbers_r2_to_1
            else None
        ),
        "r2_wrapper_entries": entries,
        "cp15_ops": cp15_ops,
    }


def scan_bl_callers(
    buf: bytes, targets: set[int], lo: int = 0, hi: int | None = None
) -> dict[str, list[str]]:
    """Bounded aligned ARM BL scan across [lo, hi)."""
    hi_eff = len(buf) if hi is None else min(hi, len(buf))
    hits: dict[int, list[str]] = {t: [] for t in targets}
    for pc in range(lo & ~3, hi_eff & ~3, 4):
        w = u32(buf, pc)
        if (w & 0x0F000000) != 0x0B000000:
            continue
        if (w >> 28) == 0xF:
            continue
        imm24 = sign_extend(w & 0xFFFFFF, 24)
        tgt = (pc + 8 + (imm24 << 2)) & 0xFFFFFFFF
        if tgt in hits:
            hits[tgt].append(f"0x{pc:08x}")
    return {f"0x{t:08x}": v for t, v in hits.items()}


def inspect_function_refs(
    buf: bytes, entry: int, max_insns: int = 160
) -> dict[str, Any]:
    """Decode bounded function body for literals, movw/movt pairs, and BL targets."""
    if entry < 0 or entry + 4 > len(buf) or (entry & 3):
        raise ValueError(f"Invalid function entry 0x{entry:08x}")

    first_word = u32(buf, entry)
    prologue_ok, prologue_detail = is_arm_prologue(first_word)
    pending_movw: dict[int, tuple[int, int]] = {}
    mov_pairs: list[dict[str, Any]] = []
    literal_loads: list[dict[str, Any]] = []
    bl_calls: list[dict[str, Any]] = []
    stopped_on = "max_insns"
    end_pc = entry

    for idx in range(max_insns):
        pc = entry + idx * 4
        if pc + 4 > len(buf):
            stopped_on = "eof"
            break
        w = u32(buf, pc)
        end_pc = pc + 4

        mt = decode_movw_movt(w)
        if mt is not None:
            kind, rd, imm16 = mt
            if kind == "MOVW":
                pending_movw[rd] = (pc, imm16)
            elif rd in pending_movw:
                w_pc, lo16 = pending_movw.pop(rd)
                val = (imm16 << 16) | lo16
                mov_pairs.append(
                    {
                        "rd": f"r{rd}",
                        "movw_pc": f"0x{w_pc:08x}",
                        "movt_pc": f"0x{pc:08x}",
                        "value": f"0x{val:08x}",
                    }
                )
        else:
            # LDR Rd, [pc, #±imm12]
            if (w & 0x0F7F0000) == 0x051F0000 and (w >> 28) != 0xF:
                up = bool((w >> 23) & 1)
                rd = (w >> 12) & 0xF
                imm12 = w & 0xFFF
                pool_addr = (pc + 8 + (imm12 if up else -imm12)) & 0xFFFFFFFF
                val = u32(buf, pool_addr) if pool_addr + 4 <= len(buf) else None
                literal_loads.append(
                    {
                        "pc": f"0x{pc:08x}",
                        "rd": f"r{rd}",
                        "pool_addr": f"0x{pool_addr:08x}",
                        "value": f"0x{val:08x}" if val is not None else None,
                    }
                )
            br = decode_branch_target(pc, w)
            if br is not None and br[0].startswith("BL"):
                bl_calls.append(
                    {"pc": f"0x{pc:08x}", "kind": br[0], "target": f"0x{br[1]:08x}"}
                )

        if idx > 0 and is_arm_return(w):
            stopped_on = "return"
            break

    return {
        "entry": f"0x{entry:08x}",
        "end": f"0x{end_pc:08x}",
        "first_word": f"0x{first_word:08x}",
        "is_function_prologue": prologue_ok,
        "prologue_detail": prologue_detail,
        "stopped_on": stopped_on,
        "movw_movt_pairs": mov_pairs,
        "literal_loads": literal_loads,
        "bl_calls": bl_calls,
    }


def cave_audit_window(
    buf: bytes,
    lo: int,
    hi: int,
    max_base_below: int = 0x10000,
    scan_lo: int = 0,
    scan_hi: int | None = None,
) -> dict[str, Any]:
    """3-layer R15 cave ownership check (literal, movw/movt in window, base+offset).

    Layer A: aligned 32-bit literal words falling inside [lo, hi) (informational).
    Layer B: exact MOVW+MOVT pairs whose value falls inside [lo, hi).
    Layer C: MOVW+MOVT base in [lo - max_base_below, lo) combined with an
             immediate or MOVW-loaded offset register inside a 24-instruction
             forward window landing in [lo, hi) via LDR/STR/LDRB/STRB.
    """
    hi_scan = len(buf) if scan_hi is None else min(scan_hi, len(buf))
    layer_a_count = 0
    layer_b_hits: list[dict[str, Any]] = []
    layer_c_hits: list[dict[str, Any]] = []

    pending_movw: dict[int, tuple[int, int]] = {}
    reg_vals: dict[int, tuple[int, int]] = {}  # rd -> (pc_set, val)

    for pc in range(scan_lo & ~3, hi_scan & ~3, 4):
        w = u32(buf, pc)
        if lo <= w < hi:
            layer_a_count += 1

        mt = decode_movw_movt(w)
        if mt is not None:
            kind, rd, imm16 = mt
            if kind == "MOVW":
                pending_movw[rd] = (pc, imm16)
                reg_vals[rd] = (pc, imm16)
            else:
                if rd in pending_movw:
                    w_pc, lo16 = pending_movw.pop(rd)
                    if pc - w_pc <= 96:
                        val = (imm16 << 16) | lo16
                        reg_vals[rd] = (pc, val)
                        if lo <= val < hi:
                            layer_b_hits.append(
                                {
                                    "movw_pc": f"0x{w_pc:08x}",
                                    "movt_pc": f"0x{pc:08x}",
                                    "rd": f"r{rd}",
                                    "addr": f"0x{val:08x}",
                                }
                            )
            continue

        # Check register-offset LDR/STR/LDRB/STRB: [Rn, Rm] (bit25=1, bits[27:26]=01)
        if (w & 0x0E000010) == 0x06000000 and (w >> 28) != 0xF:
            up = bool((w >> 23) & 1)
            rn = (w >> 16) & 0xF
            rm = w & 0xF
            shift_imm = (w >> 7) & 0x1F
            shift_type = (w >> 5) & 0x3
            if shift_imm == 0 and shift_type == 0 and rn in reg_vals and rm in reg_vals:
                b_pc, base = reg_vals[rn]
                o_pc, off = reg_vals[rm]
                if pc - b_pc <= 96 and pc - o_pc <= 96:
                    eff = (base + off) if up else (base - off)
                    if (lo - max_base_below) <= base < lo and lo <= eff < hi:
                        layer_c_hits.append(
                            {
                                "pc": f"0x{pc:08x}",
                                "kind": "reg_offset",
                                "base_reg": f"r{rn}",
                                "base": f"0x{base:08x}",
                                "offset_reg": f"r{rm}",
                                "offset": f"0x{off:x}",
                                "effective": f"0x{eff:08x}",
                                "is_write": not bool((w >> 20) & 1),
                            }
                        )
        # Check immediate-offset LDR/STR/LDRB/STRB: [Rn, #imm12]
        elif (w & 0x0C000000) == 0x04000000 and (w >> 28) != 0xF:
            up = bool((w >> 23) & 1)
            rn = (w >> 16) & 0xF
            imm12 = w & 0xFFF
            if rn in reg_vals:
                b_pc, base = reg_vals[rn]
                if pc - b_pc <= 96:
                    eff = (base + imm12) if up else (base - imm12)
                    if (lo - max_base_below) <= base < lo and lo <= eff < hi:
                        layer_c_hits.append(
                            {
                                "pc": f"0x{pc:08x}",
                                "kind": "imm_offset",
                                "base_reg": f"r{rn}",
                                "base": f"0x{base:08x}",
                                "offset": f"0x{imm12:x}",
                                "effective": f"0x{eff:08x}",
                                "is_write": not bool((w >> 20) & 1),
                            }
                        )

    zero_run = buf[lo:hi] == bytes(hi - lo) if hi <= len(buf) else False
    has_owner = bool(layer_b_hits or layer_c_hits)
    in_l2_arena = lo < L1_TABLE_BASE and hi > L2_POOL_BASE
    if has_owner:
        verdict = "FAIL_OWNED_BY_FIRMWARE"
    elif in_l2_arena:
        verdict = "NEEDS_L2_EXCLUSION_PROOF"
    else:
        verdict = "NO_STATIC_OWNER_FOUND_STILL_UNPROVEN"

    return {
        "window": [f"0x{lo:08x}", f"0x{hi:08x}"],
        "size_bytes": hi - lo,
        "all_zero_in_image": zero_run,
        "overlaps_l2_arena": in_l2_arena,
        "layer_a_literal_word_hits": layer_a_count,
        "layer_b_movw_movt_hits": layer_b_hits[:32],
        "layer_b_total": len(layer_b_hits),
        "layer_c_base_plus_offset_hits": layer_c_hits[:32],
        "layer_c_total": len(layer_c_hits),
        "verdict": verdict,
    }


def audit_hook_candidates(
    buf: bytes, candidates: dict[str, int] | None = None
) -> dict[str, Any]:
    """Classify hook candidates as clean entry-point prologues vs mid-function."""
    cands = DEFAULT_HOOK_CANDIDATES if candidates is None else candidates
    out: dict[str, Any] = {}
    for name, addr in cands.items():
        if addr + 4 > len(buf):
            out[name] = {"addr": f"0x{addr:08x}", "error": "out_of_bounds"}
            continue
        w = u32(buf, addr)
        ok, detail = is_arm_prologue(w)
        br = decode_branch_target(addr, w)
        out[name] = {
            "addr": f"0x{addr:08x}",
            "word": f"0x{w:08x}",
            "is_function_entry": ok,
            "classification": "FUNCTION_ENTRY_PROLOGUE" if ok else "MID_FUNCTION_REJECTED",
            "detail": detail,
            "instruction_branch": (
                {"kind": br[0], "target": f"0x{br[1]:08x}"} if br else None
            ),
        }
    return out


def run_full_audit(
    image_path: Path,
    analysis_path: Path | None = None,
    allow_synthetic: bool = False,
) -> dict[str, Any]:
    buf = image_path.read_bytes()
    digest = sha256_bytes(buf)
    if not allow_synthetic:
        if len(buf) != OWNER_FULL_SIZE or digest != OWNER_FULL_SHA256:
            raise ValueError(
                f"Image identity mismatch: size={len(buf)} (expected {OWNER_FULL_SIZE}), "
                f"sha256={digest} (expected {OWNER_FULL_SHA256})"
            )

    bl_callers = scan_bl_callers(
        buf,
        {L2_BUILDER_ADDR, MMU_MAP_ADDR, MMU_INIT_ADDR, 0x014C9248},
    )
    caves = {
        name: cave_audit_window(buf, lo, hi)
        for name, (lo, hi) in DEFAULT_CAVE_WINDOWS.items()
    }

    delta_info: dict[str, Any] = {}
    if analysis_path is not None:
        abuf = analysis_path.read_bytes()
        adigest = sha256_bytes(abuf)
        if not allow_synthetic and adigest != ANALYSIS_COPY_SHA256:
            raise ValueError(
                f"Analysis copy hash mismatch: {adigest} != {ANALYSIS_COPY_SHA256}"
            )
        sites = {}
        for s in PERSISTENCE_DELTA_SITES:
            ow = u32(buf, s)
            aw = u32(abuf, s)
            sites[f"0x{s:08x}"] = {
                "owner_word": f"0x{ow:08x}",
                "analysis_word": f"0x{aw:08x}",
                "owner_branch": decode_branch_target(s, ow),
                "analysis_branch": decode_branch_target(s, aw),
                "differs": ow != aw,
            }
        delta_info = {"analysis_sha256": adigest, "persistence_sites": sites}

    return {
        "image_size": len(buf),
        "image_sha256": digest,
        "cache_table": audit_cache_table(buf),
        "mmu_l2_functions": {
            "l2_builder_0x000580d0": inspect_function_refs(buf, L2_BUILDER_ADDR),
            "mmu_map_0x00058748": inspect_function_refs(buf, MMU_MAP_ADDR),
            "mmu_init_0x00058868": inspect_function_refs(buf, MMU_INIT_ADDR),
        },
        "direct_bl_callers": bl_callers,
        "cave_audits": caves,
        "hook_candidates": audit_hook_candidates(buf),
        "open_tail_window": inspect_function_refs(buf, 0x013664E0, max_insns=24),
        "notify_callee_0x014c9248": inspect_function_refs(buf, 0x014C9248, max_insns=64),
        "persistence_delta": delta_info,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Read-only X100F 2.12 P0-A/P0-B static auditor (no binary writes)."
    )
    ap.add_argument("--image", required=True, type=Path, help="Path to Owner Full ffboot.bin")
    ap.add_argument("--analysis-copy", type=Path, default=None, help="Optional analysis flat copy")
    ap.add_argument("--out", type=Path, default=None, help="Optional new JSON report path")
    ap.add_argument(
        "--allow-synthetic",
        action="store_true",
        help="Allow non-owner synthetic fixture (host unit tests only)",
    )
    args = ap.parse_args(argv)
    if args.out is not None and args.out.exists():
        print(f"ERROR: refusing to overwrite existing output {args.out}", file=sys.stderr)
        return 2
    report = run_full_audit(
        args.image, analysis_path=args.analysis_copy, allow_synthetic=args.allow_synthetic
    )
    rendered = json.dumps(report, indent=2) + "\n"
    if args.out is not None:
        args.out.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
