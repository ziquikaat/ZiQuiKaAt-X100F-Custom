"""Use real project packer for records and a fake logical receiver."""
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
import struct
import json
import subprocess
import sys
import tempfile
import unittest
import zlib

from tools.bank_bridge import BankSet, Refused, Session, TARGET, make_plan
from standalone.recipe_pack import pack

IDS = (7, 11, 55, 100, 4, 27, 255)


def recipe(i, red, blue, mode="AUTO", film="Classic Chrome"):
    return {"id":i,"name":f"Fixture {i}",
        "settings":{"schema":"ziquikaat.x100f.recipe.v1","portable_complete":True,
                    "unresolved_fields":[],"camera_apply_authorized":False,
                    "film_simulation":film,"white_balance":{"mode":mode,"kelvin":5000 if mode=="KELVIN" else None,
                    "R":red,"B":blue},"dynamic_range":100,"grain_effect":"OFF",
                    "highlight_tone":0,"shadow_tone":1,"color":2,"sharpness":-1,"noise_reduction":-2}}


def slot(recipes, generation, active):
    b = bytearray(pack(recipes, active))
    struct.pack_into("<I",b,4,generation)
    struct.pack_into("<I",b,12,zlib.crc32(b[:12]+b[16:]))
    return b


class Model:
    fixture_only = True
    target = TARGET
    independent_wb = True

    def __init__(self, state):
        self.state, self.calls, self.leased = state, 0, False
        self.fail = {}
        self.read_fail_at = 0
        self.reads = 0

    @contextmanager
    def exclusive(self):
        if self.leased:
            raise RuntimeError("busy")
        self.leased = True
        try:
            yield
        finally:
            self.leased = False

    def read(self):
        assert self.leased
        self.reads += 1
        if self.reads == self.read_fail_at:
            raise OSError("unreadable")
        return self.state

    def replace(self, expected, desired):
        assert self.leased and expected == self.state
        self.calls += 1
        v = self.fail.get(self.calls)
        if v == "partial":
            self.state = BankSet((desired.banks[0],) + self.state.banks[1:], self.state.active)
            return False
        if v == "silent":
            self.state = BankSet((desired.banks[0],) + self.state.banks[1:], self.state.active)
            return True
        if v == "full_but_unproven":
            self.state = desired
            raise OSError("unconfirmed")
        if v == "refuse":
            return False
        self.state = desired
        return True


class Bridge(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.data = self.root / "ZQPRESET"
        self.data.mkdir()
        self.dcim = self.root / "DCIM"
        self.dcim.mkdir()
        (self.dcim / "fixture.jpg").write_bytes(b"This is a fixture, not a real photo")
        self.recs = [recipe(i, a-3, 3-a, "KELVIN" if a == 2 else "AUTO")
                     for a,i in enumerate(IDS)]
        self.a = self.data/"recipe-a.zqf"
        self.b = self.data/"recipe-b.zqf"
        self.a.write_bytes(slot(self.recs, 4, 11))
        self.b.write_bytes(slot(self.recs[::-1], 5, 55))
        self.want = self.plan()
        bas = tuple(replace(b,wb=replace(b.wb, red=0, blue=0)) for b in self.want.banks)
        self.volatile = Model(BankSet(bas, 4))

    def plan(self, ids=IDS):
        return make_plan(self.root, self.data.name, ids)

    def run_restore(self, s=None):
        return (s or Session()).restore(self.root, self.data.name, IDS, self.volatile)

    def test_real_packer_explicit_signed_and_kelvin_mapping(self):
        self.assertEqual(self.want.generation,5)
        self.assertEqual(self.want.selected,"recipe-b.zqf")
        self.assertEqual(self.want.recipe_ids,IDS)
        self.assertEqual(self.want.active,3)
        self.assertEqual(self.want.banks[0].wb.mode,self.want.banks[1].wb.mode)
        self.assertEqual((self.want.banks[0].wb.red,self.want.banks[0].wb.blue),(-3,3))
        self.assertEqual((self.want.banks[1].wb.red,self.want.banks[1].wb.blue),(-2,2))
        self.assertEqual(self.want.banks[2].wb.kelvin,5000)
        self.assertTrue(self.want.independent_required)

    def test_shared_register_alias_refused_before_any_receiver_read(self):
        self.volatile.independent_wb = False
        self.assertEqual(self.run_restore(),"receiver_has_shared_wb_only")
        self.assertEqual((self.volatile.calls,self.volatile.reads),(0,0))

    def test_receiver_falsely_claims_independence_detected_and_rolled_back(self):
        class Collapsing(Model):
            def replace(self, expected, desired):
                result = super().replace(expected, desired)
                # Mimic a single setting register shared by WB mode.
                mode_values = {b.wb.mode: b.wb for b in self.state.banks}
                self.state = BankSet(tuple(replace(b, wb=mode_values[b.wb.mode])
                                          for b in self.state.banks), self.state.active)
                return result

        before = self.volatile.state
        self.volatile = Collapsing(before)
        self.assertTrue(self.volatile.independent_wb)
        self.assertEqual(self.run_restore(),"rolled_back_verified")
        self.assertEqual(self.volatile.state,before)
        self.assertEqual(self.volatile.calls,2)

    def test_retention_failure_recovery_reopened_data_and_unchanged_photo(self):
        initial = self.volatile.state
        paths = [self.a,self.b,self.dcim/"fixture.jpg"]
        before = [f.read_bytes() for f in paths]
        s = Session()
        self.assertEqual(self.run_restore(s),"applied_verified")
        self.assertEqual(self.volatile.state,BankSet(self.want.banks,3))
        self.assertEqual(self.run_restore(s),"already_verified")
        self.volatile = Model(initial)  # Reboot losing internally kept values.
        self.assertEqual(self.run_restore(Session()),"applied_verified")
        self.assertEqual(self.volatile.state,BankSet(self.want.banks,3))
        self.assertEqual([f.read_bytes() for f in paths],before)

    def test_torn_newer_slot_restore_from_older(self):
        self.b.write_bytes(self.b.read_bytes()[:-3])
        p = self.plan()
        self.assertEqual((p.selected,p.active,p.source_status),("recipe-a.zqf",2,"single_valid_snapshot"))
        self.assertEqual(self.run_restore(),"applied_verified")
        self.assertEqual(self.volatile.state,BankSet(self.want.banks,2))

    def test_no_desired_preserves_active(self):
        self.b.write_bytes(slot(self.recs,6,0))
        self.assertEqual(self.run_restore(),"applied_verified")
        self.assertEqual(self.volatile.state.active,4)

    def test_pin_mismatch_refused(self):
        self.volatile.target=("X100F","2.11")
        self.assertEqual(self.run_restore(),"receiver_out_of_scope")
        self.volatile.target=TARGET
        self.volatile.fixture_only=False
        self.assertEqual(self.run_restore(),"receiver_out_of_scope")
        self.assertEqual(self.volatile.calls,0)

    def test_missing_mapped_bank_and_unmapped_desired_refuse_entire_set(self):
        with self.assertRaisesRegex(Refused,"missing"):
            self.plan(IDS[:6]+(243,))
        self.b.write_bytes(slot(self.recs+[recipe(90,0,0)], 6, 90))
        with self.assertRaisesRegex(Refused,"does not map"):
            self.run_restore()
        self.assertEqual(self.volatile.calls,0)

    def test_duplicate_and_bool_map_disallowed(self):
        for ids in (IDS[:-1]+(7,), (True,)+IDS[1:], IDS[:-1]):
            with self.subTest(ids=ids),self.assertRaises(Refused):
                self.plan(ids)

    def test_conflicting_generations_rejected(self):
        self.a.write_bytes(slot(self.recs,5,11))
        with self.assertRaisesRegex(Refused,"generation_conflict"):
            self.run_restore()
        self.assertEqual(self.volatile.calls,0)

    def test_foreign_snapshot_rejected_even_with_valid_other_slot(self):
        self.b.write_bytes(b"ZQF2"+bytes(12))
        with self.assertRaisesRegex(Refused,"incompatible"):
            self.run_restore()

    def test_layout_executable_rejected_without_touching_it(self):
        bogus=self.root/"foreign.bin"
        bogus.write_bytes(b"synthetic marker only")
        with self.assertRaisesRegex(Refused,"layout_needs_review"):
            self.run_restore()
        self.assertEqual(bogus.read_bytes(),b"synthetic marker only")

    def test_partial_and_silent_mutations_rollback_completely(self):
        for kind in ("partial","silent","full_but_unproven"):
            with self.subTest(kind=kind):
                initial = self.volatile.state
                self.volatile = Model(initial)
                self.volatile.fail[1]=kind
                self.assertEqual(self.run_restore(),"rolled_back_verified")
                self.assertEqual(self.volatile.state,initial)
                self.assertEqual(self.volatile.calls,2)

    def test_rollback_failure_locks_and_prevents_blind_retry(self):
        self.volatile.fail={1:"partial",2:"refuse"}
        s=Session()
        self.assertEqual(self.run_restore(s),"apply_uncertain")
        self.assertTrue(s.locked)
        self.assertEqual(self.run_restore(s),"locked_after_unverified_state")
        self.assertEqual(self.volatile.calls,2)

    def test_missing_post_readback_never_blindly_rolls_back(self):
        self.volatile.read_fail_at = 2
        self.assertEqual(self.run_restore(),"apply_uncertain")
        self.assertEqual(self.volatile.calls,1)

    def test_no_write_if_precheck_busy_or_incomplete(self):
        self.volatile.leased = True
        self.assertEqual(self.run_restore(),"precheck_failed")
        self.volatile.leased = False
        self.volatile.state=BankSet(self.volatile.state.banks[:6],4)
        self.assertEqual(self.run_restore(),"precheck_failed")
        self.assertEqual(self.volatile.calls,0)

    def cli(self, *extra, module=False):
        repo=Path(__file__).resolve().parents[1]
        entry=["-m","tools.preset_vault"] if module else [str(repo/"tools"/"preset_vault.py")]
        return subprocess.run([sys.executable,"-B",*entry,"sd-plan",str(self.root),
                               "--banks",*map(str,IDS),*extra],
                              cwd=repo if module else self.root, text=True, capture_output=True)

    def test_cli_readonly_metadata_direct_script_and_module(self):
        before={str(p):p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        direct=self.cli()
        as_module=self.cli(module=True)
        self.assertEqual((direct.returncode,as_module.returncode),(0,0),direct.stderr+as_module.stderr)
        a,b=map(json.loads,(direct.stdout,as_module.stdout))
        self.assertEqual(a,b)
        self.assertEqual(a["recipe_ids_c1_to_c7"],list(IDS))
        self.assertTrue(a["requires_independent_wb"])
        self.assertGreater(a["desired_bank"],0)
        self.assertFalse(any(a[k] for k in ("camera_write","sd_write","sd_boot_verified")))
        self.assertNotIn("simulation",a)
        self.assertNotIn("Fixture",direct.stdout)
        self.assertEqual({str(p):p.read_bytes() for p in self.root.rglob("*") if p.is_file()},before)

    def test_cli_fallback_and_simulated_restart(self):
        self.b.write_bytes(self.b.read_bytes()[:-3])
        out=self.cli("--simulate-restart")
        self.assertEqual(out.returncode,0,out.stderr)
        a=json.loads(out.stdout)
        self.assertEqual(a["source_slot"],"recipe-a.zqf")
        self.assertEqual(a["snapshot_status"],"single_valid_snapshot")
        self.assertEqual(a["desired_bank"],2)
        self.assertTrue(a["simulation"]["all_seven_banks_verified"])
        self.assertTrue(a["simulation"]["receiver_started_different"])
        self.assertEqual(a["simulation"]["replay"],"already_verified")

    def test_cli_conflict_and_native_switch_refused(self):
        self.b.write_bytes(slot(self.recs,4,55))
        conflict=self.cli("--simulate-restart")
        self.assertNotEqual(conflict.returncode,0)
        self.assertIn("generation_conflict",conflict.stderr)
        self.assertEqual(conflict.stdout,"")
        native=self.cli("--apply-to-camera")
        self.assertNotEqual(native.returncode,0)
        self.assertIn("unrecognized arguments",native.stderr)

    def test_no_change_after_refusal_not_treated_as_success(self):
        self.volatile.fail[1]="refuse"
        self.assertEqual(self.run_restore(),"not_applied_verified")
        self.assertEqual(self.volatile.calls,1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
