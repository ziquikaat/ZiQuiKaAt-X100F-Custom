"""Data-only X100F 2.12 seven-bank bridge; only a synthetic receiver is supported.

Not firmware. No camera, USB, card writer, boot code, or settings addresses.
"""
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass, replace
from hashlib import sha256
from itertools import combinations
from pathlib import Path
import struct
from typing import Protocol

from .sd_data_audit import State, check_blob, snapshot
from standalone.recipe_pack import DR, FILMS, GRAIN, WB

TARGET = ("X100F", "2.12")
BANK_COUNT = 7


@dataclass(frozen=True, slots=True)
class Balance:
    mode: str
    red: int
    blue: int
    kelvin: int | None


@dataclass(frozen=True, slots=True)
class Bank:
    film: str
    dr: str | int
    grain: str
    highlight: int
    shadow: int
    color: int | None
    sharpness: int
    nr: int
    wb: Balance


@dataclass(frozen=True, slots=True)
class BankSet:
    banks: tuple[Bank, ...]  # C1 through C7
    active: int            # Native bank number, NOT a library recipe ID


@dataclass(frozen=True, slots=True)
class Plan:
    generation: int
    selected: str
    source_status: str
    fingerprint: str
    recipe_ids: tuple[int, ...]
    banks: tuple[Bank, ...]
    active: int | None
    independent_required: bool


class FixtureReceiver(Protocol):
    # Exact logical suite: exclusive lease covers every read and replace;
    # replace may fail after a partial modeled write, but touches only BankSet.
    # No native implementation or authorization is implied by this interface.
    target: tuple[str, str]
    fixture_only: bool
    independent_wb: bool
    def exclusive(self) -> AbstractContextManager: ...
    def read(self) -> BankSet: ...
    def replace(self, expected: BankSet, desired: BankSet) -> bool: ...


class Refused(ValueError):
    pass


def make_plan(root: Path, data_dir: str, recipe_ids: tuple[int, ...]) -> Plan:
    if (type(recipe_ids) is not tuple or len(recipe_ids) != BANK_COUNT or
        any(type(i) is not int or not 1 <= i <= 255 for i in recipe_ids) or
        len(set(recipe_ids)) != BANK_COUNT):
        raise Refused("C1–C7 require seven distinct, explicit, populated recipe IDs")
    report, blob = snapshot(root, data_dir)
    if not blob or report["status"] not in {"paired", "single_valid_snapshot"}:
        raise Refused(report["status"])
    # Decode exactly the byte snapshot selected by the same validation read.
    if check_blob(blob)[0] is not State.VALID:
        raise Refused("snapshot not valid")
    records = {blob[offset]: blob[offset:offset+96] for offset in range(16, len(blob), 96)}
    active_id = blob[10]
    if active_id and active_id not in recipe_ids:
        raise Refused("desired recipe does not map to a bank; nothing staged")
    try:
        banks = tuple(decode(records[i]) for i in recipe_ids)
    except KeyError:
        raise Refused("a requested recipe is missing; nothing staged") from None
    needs_independent = any(a.wb.mode == b.wb.mode and a.wb != b.wb
                            for a, b in combinations(banks, 2))
    return Plan(report["generation"], report["selected"], report["status"],
                sha256(blob).hexdigest(), recipe_ids, banks,
                (recipe_ids.index(active_id) + 1) if active_id else None, needs_independent)


def decode(r: bytes) -> Bank:
    # r comes only from the canonical ZQF1 validation read above.
    _, film, mode, dr, grain, hi, sh, co, sharp, nr, red, blue = r[:12]
    kelvin = struct.unpack_from("<H", r, 12)[0]
    return Bank(FILMS[film], DR[dr], GRAIN[grain], hi-8, sh-8, None if co==255 else co-8,
                sharp-8, nr-8, Balance(WB[mode], red-8, blue-8, kelvin or None))


def complete_state(s) -> bool:
    if (type(s) is not BankSet or type(s.banks) is not tuple or len(s.banks) != BANK_COUNT
            or type(s.active) is not int or not 1 <= s.active <= BANK_COUNT):
        return False
    def integer(v, lo, hi):
        return type(v) is int and lo <= v <= hi
    return all(type(b) is Bank and b.film in FILMS and
        any(type(b.dr) is type(d) and b.dr == d for d in DR) and b.grain in GRAIN and
        integer(b.highlight,-2,4) and integer(b.shadow,-2,4) and
        (b.color is None if FILMS.index(b.film)>=6 else integer(b.color,-4,4)) and
        integer(b.sharpness,-4,4) and integer(b.nr,-4,4) and
        type(b.wb) is Balance and b.wb.mode in WB and integer(b.wb.red,-6,6) and
        integer(b.wb.blue,-6,6) and (b.wb.kelvin == 5000 and type(b.wb.kelvin) is int
                                   if b.wb.mode=="KELVIN" else b.wb.kelvin is None)
        for b in s.banks)


class Session:
    """An uncertainty lock is deliberately not reset by retrying restore()."""
    def __init__(self):
        self.locked = False

    def restore(self, root: Path, data_dir: str, recipe_ids: tuple[int, ...],
                receiver: FixtureReceiver) -> str:
        if self.locked:
            return "locked_after_unverified_state"
        if receiver.target != TARGET or receiver.fixture_only is not True:
            return "receiver_out_of_scope"
        return self._restore_plan(make_plan(root, data_dir, recipe_ids), receiver)

    def _restore_plan(self, plan: Plan, receiver: FixtureReceiver) -> str:
        if self.locked:
            return "locked_after_unverified_state"
        if receiver.target != TARGET or receiver.fixture_only is not True:
            return "receiver_out_of_scope"
        if plan.independent_required and receiver.independent_wb is not True:
            return "receiver_has_shared_wb_only"
        phase = "precheck"
        try:
            with receiver.exclusive():
                before = receiver.read()
                if not complete_state(before):
                    return "precheck_failed"
                proposed = BankSet(plan.banks, before.active if plan.active is None else plan.active)
                if before == proposed:
                    return "already_verified"
                phase = "mutation_attempted"
                try:
                    reported = receiver.replace(before, proposed) is True
                except Exception:
                    reported = False
                try:
                    observed = receiver.read()
                except Exception:
                    # No overwrite with unknown expected state.
                    self.locked = True
                    return "apply_uncertain"
                if not complete_state(observed):
                    self.locked = True
                    return "apply_uncertain"
                if reported and observed == proposed:
                    return "applied_verified"
                if observed == before:
                    return "not_applied_verified"
                # Rollback touch only a complete state observed in the same lease.
                try:
                    rolled = receiver.replace(observed, before) is True
                    verified = receiver.read() == before
                except Exception:
                    rolled = verified = False
                if rolled and verified:
                    return "rolled_back_verified"
                self.locked = True
                return "apply_uncertain"
        except Exception:
            if phase == "mutation_attempted":
                self.locked = True
                return "apply_uncertain"
            return "precheck_failed"


class _SimulatedBankReceiver:
    # A pure in-memory reference adapter, never exposed as a native writer.
    target = TARGET
    fixture_only = True
    independent_wb = True

    def __init__(self, state: BankSet):
        self._state, self._held = state, False

    @contextmanager
    def exclusive(self):
        if self._held:
            raise RuntimeError("simulated receiver already leased")
        self._held = True
        try:
            yield
        finally:
            self._held = False

    def read(self) -> BankSet:
        if not self._held:
            raise RuntimeError("simulated receiver read outside lease")
        return self._state

    def replace(self, expected: BankSet, desired: BankSet) -> bool:
        if not self._held or self._state != expected:
            return False
        self._state = desired
        return True


def simulate_restart(plan: Plan) -> dict:
    # Use one validated immutable snapshot. Simulate the observed reset:
    # all shifts zero, C2-C4 WB mode becomes AUTO, films/other colors retained.
    reset_banks = tuple(
        replace(b, wb=(Balance("AUTO",0,0,None) if 2 <= i <= 4 else
                       replace(b.wb, red=0, blue=0)))
        for i,b in enumerate(plan.banks,1)
    )
    after_loss = BankSet(reset_banks, 1)  # C1 is chosen for this fixture only.
    receiver = _SimulatedBankReceiver(after_loss)
    s = Session()
    first = s._restore_plan(plan, receiver)
    replay = s._restore_plan(plan, receiver)
    with receiver.exclusive():
        observed = receiver.read()
    expected = BankSet(plan.banks, after_loss.active if plan.active is None else plan.active)
    confirmed = observed == expected and first in {"applied_verified","already_verified"} and replay == "already_verified"
    return {"kind":"host_in_memory_fixture","seed_active_bank":1,
            "result":first,"replay":replay,"all_seven_banks_verified":confirmed,
            "receiver_started_different":after_loss != expected}
