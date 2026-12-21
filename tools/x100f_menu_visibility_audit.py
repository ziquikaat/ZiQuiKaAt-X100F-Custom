"""Exact X100F 2.12 visibility orchestration audit in a synthetic CPU arena.
The stateful per-row visibility policy is intercepted, NOT executed.
No physical input, display, ISP, persistent writes or boot integration.
"""
import argparse
import itertools
import json
import struct
import sys
from pathlib import Path

from tools.x100f_memory_ownership_audit import DAT_SHA, IMAGE_SHA, digest, memory_map, require
from tools.x100f_menu_table_audit import SECTION5, CAT_SHA, descriptor
from tools.x100f_fn_route_audit import static_check, run as emit
from tools.x100f_menu_consumer_audit import Consumer, RAM, ROOT, SP, STACK, PREPARED_STOP
from tools.x100f_menu_initial_audit import FILM_STATE, FLAG, RANGES as GETTER_RANGES, expected_value
from tools.x100f_property_dispatch_audit import conversion_rows

RETURN = PREPARED_STOP + 4
VISIBILITY_POLICY = 0x14ca15c
STATUS_BASE = ROOT + 0x20
STATUS_CAP = 1000
NROWS = 9
LIMIT = 16000
VIS_RANGES = ((PREPARED_STOP, RETURN), (0x13669dc, 0x1366d58),
              (0x136557c, 0x13657ec), (0x13658a8, 0x13659ac)) + GETTER_RANGES
UI_WORDS = {ROOT + i for i in (8, 12, 16, 20, 24, 28, 0x408, 0x40c, 0x410, 0x414)}
PAGES = RAM + ((0xfae000, 0xfaf000),)


def oracle(values, status, active, remembered):
    """Independent bounded selection/count oracle, not a native policy."""
    require(len(values) == NROWS and len(set(values)) == NROWS, "row domain")
    require(len(status) == NROWS and all(type(s) is int and 0 <= s <= 3 for s in status),
            "visibility status domain")
    require(0 <= remembered < NROWS, "remembered row domain")
    displayed = sum(s != 3 for s in status)
    eligible = [i for i, s in enumerate(status) if s < 2]
    if not eligible:
        return 0, remembered, displayed, None
    original = values.index(active) if active in values else 0
    chosen = original if original in eligible else eligible[0]
    compressed = sum(s != 3 for s in status[:chosen])
    return 1, chosen, displayed, compressed


def bounded_write(address, size):
    if type(address) is not int or type(size) is not int or size not in (1, 2, 4, 8):
        return False
    return ((STACK <= address and address + size <= SP)
            or (size == 1 and STATUS_BASE <= address < STATUS_BASE + STATUS_CAP)
            or (size == 1 and address == FLAG)
            or (size == 4 and address in UI_WORDS))


class VisibilityConsumer(Consumer):
    def __init__(self, image, u, arm):
        self.visibility_phase = False
        super().__init__(image, u, arm, prepare_rows=True)
        self.m.mem_map(0xfae000, 0x1000, u.UC_PROT_READ | u.UC_PROT_WRITE)
        d = descriptor(image, SECTION5, self.reg[13])
        self.values = tuple(v for v, _ in d["entries"])
        require(d["parent"] == 0 and d["property"] == 470
                and len(self.values) == NROWS and d["header_word1"] >= NROWS
                and image[d["address"] + 8] == 0, "exact Film shortcut shape")
        self.tables = {p: conversion_rows(image, p)[1] for p in (470, 471, 472)}

    def on_write(self, uc, access, address, size, value, data):
        if not self.visibility_phase:
            return super().on_write(uc, access, address, size, value, data)
        require(bounded_write(address, size), "unapproved visibility write " + hex(address))
        if not STACK <= address < SP:
            self.vis_writes.append((address, size, value))

    def on_code(self, uc, address, size, data):
        if not self.visibility_phase:
            return super().on_code(uc, address, size, data)
        self.vis_steps += 1
        require(self.vis_steps <= LIMIT and size == 4, "visibility instruction bound")
        if address == VISIBILITY_POLICY:
            # Deliberately do not invoke the stateful stock policy. The actual
            # caller must present each exact descriptor value in original order.
            i = len(self.policy_calls)
            require(i < NROWS and self.args()[:2] == (470, self.values[i]),
                    "unexpected per-row policy request")
            self.policy_calls.append(self.values[i])
            uc.reg_write(self.arm.UC_ARM_REG_R0, self.status[i])
            uc.reg_write(self.arm.UC_ARM_REG_PC, uc.reg_read(self.arm.UC_ARM_REG_LR))
            return
        require(any(lo <= address < hi for lo, hi in VIS_RANGES),
                "unapproved visibility execution " + hex(address))

    def prepare(self, packet):
        # Actual stock-emitted Fn3 packet; reuse already-tested root preparation.
        super().run(packet, 0, 0, 0)
        self.saved_context = self.m.context_save()
        self.saved_pages = {lo: bytes(self.m.mem_read(lo, hi - lo)) for lo, hi in PAGES}
        self.prepared = bytes(self.m.mem_read(ROOT, 0x830))
        require(self.args() == (1, 1, 13, 0x1d), "prepared command mismatch")

    def exercise(self, status, raw):
        active, error = expected_value(self.tables, raw, 1, 13)
        require(not error, "only exact convertible active values in this audit")
        remembered = struct.unpack_from("<I", self.prepared, 8)[0]
        rc, selected, displayed, compressed = oracle(self.values, status, active, remembered)
        self.status = status
        self.vis_steps = 0
        self.vis_writes = []
        self.policy_calls = []
        for lo, data in self.saved_pages.items():
            self.m.mem_write(lo, data)
        self.m.context_restore(self.saved_context)
        self.m.mem_write(FILM_STATE, bytes([raw]))
        self.m.mem_write(FLAG, b"\xa5")
        self.visibility_phase = True
        try:
            self.m.emu_start(PREPARED_STOP, RETURN, count=LIMIT)
        finally:
            self.visibility_phase = False
        require(self.m.reg_read(self.arm.UC_ARM_REG_PC) == RETURN, "visibility return")
        require(self.m.reg_read(self.arm.UC_ARM_REG_R0) == rc, "visibility result mismatch")
        require(tuple(self.policy_calls) == self.values, "per-row coverage")
        want = bytearray(self.prepared)
        want[0x20:0x408] = bytes(status) + bytes(STATUS_CAP - NROWS)
        struct.pack_into("<II", want, 0x18, NROWS, displayed)
        if rc:
            struct.pack_into("<IIII", want, 8, selected, compressed, displayed, 0)
            original = self.values.index(active) if active in self.values else 0
            adjusted = status[original] >= 2 and selected < NROWS - 1
            snapshot_c = compressed if adjusted or original == selected else (
                sum(s != 3 for s in status[:original]) if active in self.values else 0)
            snapshot_count = displayed if adjusted else struct.unpack_from("<I", self.prepared, 16)[0]
            struct.pack_into("<IIII", want, 0x408, selected, snapshot_c, snapshot_count, 0)
        got = bytes(self.m.mem_read(ROOT, 0x830))
        differences = [(hex(i), x, y) for i, (x, y) in enumerate(zip(got, want)) if x != y]
        require(not differences, f"visibility root/canary mismatch raw={raw} status={status} differences={differences[:20]}")
        # Full non-stack synthetic memory comparison, beyond the root canary.
        for lo, hi in PAGES:
            if lo == STACK:
                continue
            expected = bytearray(self.saved_pages[lo])
            if lo <= ROOT < hi:
                expected[ROOT-lo:ROOT-lo+len(want)] = want
            if lo <= FILM_STATE < hi:
                expected[FILM_STATE-lo] = raw
            if lo <= FLAG < hi:
                expected[FLAG-lo] = 0 if rc else 0xa5
            require(bytes(self.m.mem_read(lo, hi-lo)) == expected, "non-stack canary mismatch")
        require(self.m.reg_read(self.arm.UC_ARM_REG_SP) ==
                self.saved_sp, "visibility stack mismatch")
        return rc, selected, displayed, self.vis_steps


def probe_policy_prefix(image, u, arm, values, enter_film_branch=False):
    """Execute stock policy entry and converter only; stop before any subsystem
    call or shared continuation. No policy return value is manufactured."""
    from tools.x100f_menu_consumer_audit import CODE
    m = u.Uc(u.UC_ARCH_ARM, u.UC_MODE_ARM)
    for lo, hi in CODE:
        m.mem_map(lo, hi-lo)
        m.mem_write(lo, image[lo:hi])
        m.mem_protect(lo, hi-lo, u.UC_PROT_READ | u.UC_PROT_EXEC)
    for lo, hi in PAGES:
        m.mem_map(lo, hi-lo, u.UC_PROT_READ | u.UC_PROT_WRITE)
    boundaries = {0xb51fd8: "subsystem_a", 0xb52064: "subsystem_b",
                  0xc1446c: "subsystem_c", 0x14d3350: "shared_continuation",
                  0x14cdf70: "film_policy_branch"}
    ranges = ((VISIBILITY_POLICY, 0x14cacdc), (0xb524d8, 0xb524e8),
              (0xbebe64, 0xbebfe0))
    if enter_film_branch:
        del boundaries[0x14cdf70]
        boundaries.update({0x14c991c: "film_branch_gate_a", 0xc0fa48: "film_branch_gate_b"})
        ranges += ((0x14cdf70, 0x14ce024),)
    trace = []
    flags = []
    stops = []
    def on_code(uc, address, size, data):
        require(size == 4 and len(trace) < 1500, "policy prefix instruction bound")
        trace.append(address)
        if address in boundaries:
            stops.append(boundaries[address])
            uc.emu_stop()
            return
        require(any(lo <= address < hi for lo, hi in ranges),
                "unqualified policy prefix execution " + hex(address))
    def on_write(uc, access, address, size, value, data):
        if STACK <= address and address + size <= SP:
            return
        require((address, size) == (FLAG, 1), "unqualified policy prefix write")
        flags.append(value)
    m.hook_add(u.UC_HOOK_CODE, on_code)
    m.hook_add(u.UC_HOOK_MEM_WRITE, on_write)
    counts = {}
    maximum = 0
    ret = 0x60000000
    for value in values:
        for pattern in (0, 0xa5):
            trace.clear()
            stops.clear()
            flags.clear()
            baseline = {lo: bytes([pattern])*(hi-lo) for lo, hi in PAGES}
            for lo, data in baseline.items():
                m.mem_write(lo, data)
            for r in (arm.UC_ARM_REG_R0, arm.UC_ARM_REG_R1, arm.UC_ARM_REG_R2,
                      arm.UC_ARM_REG_R3, arm.UC_ARM_REG_R4, arm.UC_ARM_REG_R5,
                      arm.UC_ARM_REG_R6, arm.UC_ARM_REG_R7, arm.UC_ARM_REG_R8,
                      arm.UC_ARM_REG_R9, arm.UC_ARM_REG_R10, arm.UC_ARM_REG_R11,
                      arm.UC_ARM_REG_R12):
                m.reg_write(r, 0)
            m.reg_write(arm.UC_ARM_REG_R0, 470)
            m.reg_write(arm.UC_ARM_REG_R1, value)
            m.reg_write(arm.UC_ARM_REG_SP, SP)
            m.reg_write(arm.UC_ARM_REG_LR, ret)
            m.emu_start(VISIBILITY_POLICY, ret, count=1500)
            require(len(stops) == 1 and trace[-1] in boundaries, "policy did not reach a known boundary")
            require(0xb524d8 in trace and 1 <= len(flags) <= 2, f"native converter not observed: calls={trace.count(0xb524d8)}, scratch_write_count={len(flags)}")
            for lo, hi in PAGES:
                if lo == STACK:
                    continue
                want = bytearray(baseline[lo])
                if lo <= FLAG < hi:
                    want[FLAG-lo] = flags[-1]
                require(bytes(m.mem_read(lo, hi-lo)) == want, "policy prefix canary mismatch")
            stop = stops[0]
            counts[stop] = counts.get(stop, 0) + 1
            maximum = max(maximum, len(trace))
    if enter_film_branch:
        require(sum(counts.values()) == NROWS*2 and set(counts) <= {"film_branch_gate_a", "film_branch_gate_b"},
                "unexpected Film branch boundary")
    else:
        require(counts == {"film_policy_branch": NROWS*2}, "exact Film policy boundary mismatch")
    return dict(cases=sum(counts.values()), first_unexecuted_boundaries=counts,
                max_instructions=maximum, stock_policy_entry_and_converter=True,
                stock_policy_completed=False, subsystem_calls_executed=False)


def run(image, u, arm):
    packets = []
    def on_request(event, index, assignment, request, packet):
        if index == 2 and assignment == 9 and request == 13:
            require(event == 4, "Fn3 logical event mismatch")
            packets.append(packet)
    emit(image, u, arm, on_request=on_request)
    require(len(packets) == 1, "one stock-emitted Fn3 mailbox required")
    c = VisibilityConsumer(image, u, arm)
    c.prepare(packets[0])
    c.saved_sp = c.m.reg_read(arm.UC_ARM_REG_SP)
    valid_raw = [r for r in range(256) if not expected_value(c.tables, r, 1, 13)[1]]
    require(len(valid_raw) == 18, "exact convertible domain")
    cases = []
    for mask in range(1 << NROWS):
        status = tuple(0 if mask & (1 << i) else 3 for i in range(NROWS))
        cases.append(("binary", status, valid_raw[mask % len(valid_raw)]))
    for a, b in itertools.product(range(4), repeat=2):
        for raw in (0, 5, 7, 14):
            cases.append(("mixed", (a, b, 2, 3, 1, 0, 3, 2, 1), raw))
    for status in (0, 1, 2, 3):
        for raw in valid_raw:
            cases.append(("uniform", (status,) * NROWS, raw))
    counts = {}
    no_selectable = missing_active = 0
    max_steps = 0
    for group, status, raw in cases:
        rc, chosen, displayed, steps = c.exercise(status, raw)
        counts[group] = counts.get(group, 0) + 1
        no_selectable += int(not rc)
        missing_active += int(expected_value(c.tables, raw, 1, 13)[0] not in c.values)
        max_steps = max(max_steps, steps)
    prefix = probe_policy_prefix(image, u, arm, c.values)
    branch = probe_policy_prefix(image, u, arm, c.values, enter_film_branch=True)
    return dict(model="X100F", version="2.12", stock_emitted_fn3_mailboxes=1,
                policy_prefix=prefix, policy_prefix_extended_same_cases=branch,
                visibility_orchestration_cases=len(cases), by_group=counts,
                per_row_modeled_policy_calls=NROWS*len(cases), no_selectable_cases=no_selectable,
                convertible_active_without_row_cases=missing_active, native_rows=NROWS,
                max_instructions=max_steps, actual_stock_visibility_orchestration=True,
                actual_stock_selection_adjustment=True, actual_stock_active_getter=True,
                no_active_setting_mutation=True, visibility_policy_modeled=True,
                synthetic_context=True, physical_key_verified=False,
                native_visibility_policy_qualified=False, renderer_started=False,
                physical_camera=False, camera_jpeg=False, firmware_modified=False,
                boot_authorized=False, image_sha256=IMAGE_SHA, source_sha256=DAT_SHA)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("image", "dat", "recipe", "locator", "catalog", "deps", "out"):
        p.add_argument("--"+k, type=Path, required=True)
    a = p.parse_args()
    require(digest(a.dat) == DAT_SHA and digest(a.catalog) == CAT_SHA, "input identity")
    image = a.image.read_bytes()
    m = memory_map(image, json.loads(a.recipe.read_text()), json.loads(a.locator.read_text()))
    require(SECTION5 in m["initialized_intervals"], "section identity")
    static_check(image)
    sys.path.insert(0, str(a.deps))
    import unicorn as u
    from unicorn import arm_const
    result = run(image, u, arm_const)
    with a.out.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
        f.write("\n")
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
