#!/usr/bin/env python3
"""Fail-closed P0-B resident layout, MMU permission, cache-publish, and hook ABI enforcer.

Encodes every statically proven X100F 2.12 hardware constraint from:
- Zaka Round 2 (2aada526): TTBR0=0x00108000, V9 4 GiB boot MMU attributes,
  0x40000000..0x7FFFFFFF RO+XN, Owner Full preload blocks at 0x103000/0x103198.
- Zaka R15 (22d32d09): 0x00F598FC..0x00F5F948 owned global object, mid-function
  anchor rejections (0x013664E0, 0x013661DC, 0x01366564).
- Deep Audit (4578292c): 0x014D5D18 blocked in preload/early-boot; requires
  post-FS-mount task context and writable RAM path buffer.
- XPan v2.2 cross-audit: 0x00058F84 starts with MOV r2, #1 (0xE3A02001) and
  cannot be used with op=4 for I-cache invalidation.

Host-only contract validator. Never authorizes hardware execution by itself.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

# Verified V9 boot MMU ranges: (lo, hi, readable, writable, executable, label)
BOOT_MMU_REGIONS: tuple[tuple[int, int, bool, bool, bool, str], ...] = (
    (0x00000000, 0x40000000, True, True, True, "DRAM_RW_EXEC_CACHEABLE"),
    (0x40000000, 0x80000000, True, False, False, "RO_XN_NONCACHEABLE"),
    (0x80000000, 0xF0000000, False, False, False, "UNMAPPED_FAULT"),
    (0xF0000000, 0x100000000, True, True, True, "DEVICE_MMIO_FORBIDDEN_FOR_RESIDENT"),
)

# Hard-forbidden intervals (must never overlap resident code/data)
FORBIDDEN_INTERVALS: tuple[tuple[int, int, str], ...] = (
    (0x00108000, 0x0010C000, "L1_TTBR0_PAGE_TABLE_16K"),
    (0x00103000, 0x001030F0, "OWNER_FULL_PRELOAD_BLOCK_A"),
    (0x00103198, 0x001031D8, "OWNER_FULL_PRELOAD_BLOCK_B"),
    (0x00F598FC, 0x00F5F948, "R15_PROVEN_STOCK_GLOBAL_OBJECT"),
)

L2_ARENA = (0x00088000, 0x00108000)

# Known mid-function sites rejected by R15 §5
KNOWN_MID_FUNCTION_SITES: frozenset[int] = frozenset(
    {0x013664E0, 0x013661DC, 0x01366564}
)

# Verified clean function entries (R15 §5 + exact BL target of 0x13661EC & 0x1366564)
CLEAN_ENTRY_CANDIDATES: dict[int, str] = {
    0x00BEC034: "descriptor_lookup_entry",
    0x014CA15C: "availability_provider_entry",
    0x014C8348: "current_token_provider_entry",
    0x014C9248: "notify_callee_entry_for_nav_0x13661f0_and_close_0x1366568",
}

CACHE_CLOBBER_ADDR = 0x00058F84
SD_WRAPPER_ADDR = 0x014D5D18


def intervals_overlap(a_lo: int, a_hi: int, b_lo: int, b_hi: int) -> bool:
    return a_lo < b_hi and b_lo < a_hi


def lookup_mmu_region(addr: int, size: int) -> tuple[bool, bool, bool, str]:
    if size <= 0 or addr < 0 or addr + size > 0x100000000:
        return False, False, False, "OUT_OF_32BIT_ADDRESS_SPACE"
    end = addr + size
    for lo, hi, r, w, x, label in BOOT_MMU_REGIONS:
        if lo <= addr and end <= hi:
            return r, w, x, label
    return False, False, False, "SPANS_MULTIPLE_MMU_REGIONS"


@dataclass(frozen=True)
class HookSpec:
    name: str
    addr: int
    is_function_entry: bool
    stack_8byte_aligned: bool
    preserves_r4_r11: bool
    touches_nvram_or_c_banks: bool = False
    scoped_lr_callers: tuple[int, ...] = ()


@dataclass(frozen=True)
class CachePublishSpec:
    dcache_clean_addr: int
    icache_inv_addr: int
    uses_dsb_before_and_after: bool
    uses_isb_after: bool


@dataclass(frozen=True)
class SdCallSpec:
    wrapper_addr: int
    execution_context: str  # "post_fs_mount_task_context" only
    writable_ram_path: bool
    dcache_maintenance: bool
    checks_return_zero: bool
    once_or_locked: bool


def validate_resident_placement(
    base: int,
    size: int,
    needs_exec: bool = True,
    l2_exclusion_proven: bool = False,
) -> dict[str, Any]:
    """Validate resident base/size against V9 MMU map and proven ownership rules."""
    errors: list[str] = []
    blockers: list[str] = []

    if (base & 3) != 0:
        errors.append(f"UNALIGNED_BASE: 0x{base:08x} is not 4-byte aligned")

    r, w, x, mmu_label = lookup_mmu_region(base, size)
    if mmu_label == "DEVICE_MMIO_FORBIDDEN_FOR_RESIDENT":
        errors.append(f"MMIO_REGION_FORBIDDEN: 0x{base:08x}..0x{base+size:08x}")
    elif not (r and w):
        errors.append(
            f"MMU_NOT_WRITABLE: 0x{base:08x}..0x{base+size:08x} in {mmu_label}"
        )
    if needs_exec and not x:
        errors.append(
            f"MMU_EXECUTE_NEVER: 0x{base:08x}..0x{base+size:08x} in {mmu_label}"
        )

    for f_lo, f_hi, f_name in FORBIDDEN_INTERVALS:
        if intervals_overlap(base, base + size, f_lo, f_hi):
            errors.append(
                f"OVERLAPS_{f_name}: [0x{base:08x},0x{base+size:08x}) vs "
                f"[0x{f_lo:08x},0x{f_hi:08x})"
            )

    if intervals_overlap(base, base + size, L2_ARENA[0], L2_ARENA[1]):
        if not l2_exclusion_proven:
            blockers.append(
                "BLOCKER_L2_EXCLUSION_UNPROVEN: range overlaps stock L2 arena "
                "[0x00088000,0x00108000); P0-A/P0-C exclusion proof required"
            )

    if errors:
        verdict = "REJECT_HARD_VIOLATION"
    elif blockers:
        verdict = "BLOCKED_PENDING_L2_EXCLUSION"
    else:
        verdict = "HOST_CONTRACT_PASS_HARDWARE_NOT_RUN"

    return {
        "range": [f"0x{base:08x}", f"0x{base+size:08x}"],
        "size_bytes": size,
        "mmu_region": mmu_label,
        "errors": errors,
        "blockers": blockers,
        "verdict": verdict,
    }


def validate_hooks(hooks: list[HookSpec]) -> dict[str, Any]:
    """Enforce function-entry-only ABI, stack alignment, and zero C1-C7/NVRAM writes."""
    errors: list[str] = []
    for h in hooks:
        if h.addr in KNOWN_MID_FUNCTION_SITES:
            errors.append(
                f"MID_FUNCTION_ANCHOR_FORBIDDEN: {h.name} at 0x{h.addr:08x} "
                "(rejected by R15 §5; replace with function entry)"
            )
        if not h.is_function_entry:
            errors.append(f"NON_ENTRY_HOOK: {h.name} at 0x{h.addr:08x}")
        if not h.stack_8byte_aligned:
            errors.append(f"STACK_ALIGNMENT_UNPROVEN: {h.name} at 0x{h.addr:08x}")
        if not h.preserves_r4_r11:
            errors.append(f"CALLEE_SAVED_CLOBBER: {h.name} at 0x{h.addr:08x}")
        if h.touches_nvram_or_c_banks:
            errors.append(f"NVRAM_OR_CBANK_VIOLATION: {h.name} at 0x{h.addr:08x}")
    return {
        "hook_count": len(hooks),
        "errors": errors,
        "verdict": "PASS" if not errors else "REJECT",
    }


def validate_cache_publish(spec: CachePublishSpec) -> dict[str, Any]:
    """Prevent the 0x00058F84 mov r2,#1 I-cache invalidation clobber bug."""
    errors: list[str] = []
    if spec.icache_inv_addr == CACHE_CLOBBER_ADDR:
        errors.append(
            "CACHE_CLOBBER_BUG: 0x00058F84 begins with MOV r2, #1 (0xE3A02001) "
            "and cannot be used for I-cache invalidation (op=4)"
        )
    if spec.icache_inv_addr == spec.dcache_clean_addr:
        errors.append(
            "IDENTICAL_DCACHE_AND_ICACHE_ENTRY: separate verified D-clean and "
            "I-invalidate entry addresses required"
        )
    if not spec.uses_dsb_before_and_after:
        errors.append("MISSING_DSB_BARRIER")
    if not spec.uses_isb_after:
        errors.append("MISSING_ISB_BARRIER")
    return {"errors": errors, "verdict": "PASS" if not errors else "REJECT"}


def validate_sd_call(spec: SdCallSpec) -> dict[str, Any]:
    """Enforce DEEP-AUDIT.md (4578292c) post-FS task-context rules for 0x014D5D18."""
    errors: list[str] = []
    if spec.wrapper_addr != SD_WRAPPER_ADDR:
        errors.append(f"UNQUALIFIED_SD_WRAPPER: 0x{spec.wrapper_addr:08x}")
    if spec.execution_context != "post_fs_mount_task_context":
        errors.append(
            f"FORBIDDEN_SD_CONTEXT: {spec.execution_context} "
            "(early-boot/preload risks semaphore 0x1011 deadlock and 0xCC9044 self-loop)"
        )
    if not spec.writable_ram_path:
        errors.append("PATH_MUST_BE_WRITABLE_RAM_COPY (0x14D5D40 overwrites drive byte 'A')")
    if not spec.dcache_maintenance:
        errors.append("MISSING_DMA_DCACHE_MAINTENANCE")
    if not spec.checks_return_zero:
        errors.append("MUST_CHECK_RETURN_ZERO")
    if not spec.once_or_locked:
        errors.append("MISSING_REENTRANCY_GUARD_OR_ONCE_FLAG")
    return {"errors": errors, "verdict": "PASS" if not errors else "REJECT"}
