"""Synthetic-only test cases; no camera identity, private file or PTP I/O."""
import copy
import json
import tempfile
import unittest
from pathlib import Path

from tools import x100f_backup_inspect as x
from tools import x100f_recipe_export as ex
from tools.preset_vault import Vault
from test_x100f_backup_inspect import fixture


class RecipeExportTests(unittest.TestCase):
    def test_seven_slots_shared_wb_becomes_independent_snapshot(self):
        d = fixture()
        for offset, value in {408:11,409:8,416:13,417:5,418:7,419:12}.items():
            d[offset] = value
        bank2 = x.ANCHOR + x.STRIDE
        d[bank2 - 33] = 8
        d[bank2 - 32] = 10
        bank3 = bank2 + x.STRIDE
        d[bank3 - 33] = 1
        recipes = ex.convert_backup(bytes(d), start_id=11, category="Test")
        self.assertEqual([r["id"] for r in recipes], list(range(11,18)))
        self.assertEqual(recipes[1]["settings"]["white_balance"],
                         {"mode":"KELVIN","kelvin":5000,"R":-4,"B":4})
        self.assertEqual(recipes[2]["settings"]["white_balance"],
                         {"mode":"DAYLIGHT","kelvin":None,"R":2,"B":-3})
        self.assertEqual(recipes[0]["settings"]["white_balance"],
                         {"mode":"AUTO","kelvin":None,"R":-2,"B":1})
        recipes[0]["settings"]["white_balance"]["R"] = 3
        self.assertEqual(recipes[3]["settings"]["white_balance"]["R"], -2)
        self.assertTrue(all(r["settings"]["portable_complete"] for r in recipes))
        self.assertTrue(all(not r["settings"]["camera_apply_authorized"] for r in recipes))

    def test_unknown_fields_remain_incomplete_without_invention(self):
        d = fixture()
        d[x.ANCHOR] = 255
        # Invalid film, an unknown Kelvin temperature, and WB shift outside evidence.
        d[x.ANCHOR - 33] = 8
        d[x.ANCHOR - 32] = 5
        d[416] = 255
        r = ex.convert_backup(bytes(d))[0]["settings"]
        self.assertIsNone(r["film_simulation"])
        self.assertIsNone(r["white_balance"]["kelvin"])
        self.assertIsNone(r["white_balance"]["R"])
        self.assertIn("film_simulation", r["unresolved_fields"])
        self.assertIn("white_balance.kelvin", r["unresolved_fields"])
        self.assertIn("white_balance.R", r["unresolved_fields"])
        self.assertFalse(r["portable_complete"])
        self.assertFalse(r["camera_apply_authorized"])

    def test_shade_recipe_is_complete_with_measured_axes(self):
        d=fixture()
        d[x.ANCHOR-33]=2
        d[420]=8
        d[421]=10
        r=ex.convert_backup(bytes(d))[0]["settings"]
        self.assertEqual(r["white_balance"],{"mode":"SHADE","kelvin":None,"R":1,"B":-1})
        self.assertTrue(r["portable_complete"])
        self.assertFalse(r["camera_apply_authorized"])

    def test_monochrome_color_is_inactive(self):
        d = fixture(); d[x.ANCHOR] = 14; d[x.ANCHOR + 7] = 255
        r = ex.convert_backup(bytes(d))[0]["settings"]
        self.assertIsNone(r["color"])
        self.assertIn("color",r["inactive_fields"])
        self.assertNotIn("color",r["unresolved_fields"])

    def test_bad_model_id_range_and_no_overwrite(self):
        with self.assertRaises(ValueError):
            ex.convert_backup(bytes(x.SIZE))
        for v in (0, 250, True):
            with self.assertRaises(ValueError):
                ex.convert_backup(bytes(fixture()),start_id=v)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); src=p/"camera.DAT"; src.write_bytes(fixture())
            original=src.read_bytes()
            out=p/"recipes.json"; out.write_text("preserve me",encoding="utf-8")
            with self.assertRaises(FileExistsError):
                ex.export_file(src,out)
            self.assertEqual(out.read_text(encoding="utf-8"),"preserve me")
            with self.assertRaises(ValueError):
                ex.export_file(src,src)
            self.assertEqual(src.read_bytes(),original)

    def test_strict_export_refuses_incomplete_without_creating_file(self):
        d=fixture(); d[x.ANCHOR - 33]=255
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); src=p/"camera.DAT"; src.write_bytes(d)
            out=p/"recipes.json"
            with self.assertRaises(ValueError):
                ex.export_file(src,out,require_complete=True)
            self.assertFalse(out.exists())

    def test_export_vault_roundtrip_255_independent(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); src=p/"camera.DAT"; src.write_bytes(fixture())
            out=p/"recipes.json"
            report=ex.export_file(src,out,require_complete=True)
            self.assertEqual(report["recipes"],7)
            recipes=json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(len(recipes),7)
            full=[]
            for n in range(1,256):
                r=copy.deepcopy(recipes[(n-1)%7]); r["id"]=n; r["name"]=f"Recipe {n}"
                full.append(r)
            full[0]["settings"]["white_balance"]["R"]=2
            vault=Vault(p/"vault"); vault.save(full)
            loaded=vault.load()["recipes"]
            self.assertEqual(len(loaded),255)
            self.assertEqual(vault.status()["state"],"redundant")
            self.assertEqual(loaded[0]["settings"]["white_balance"]["R"],2)
            self.assertEqual(loaded[7]["settings"]["white_balance"]["R"],0)


if __name__=="__main__":
    unittest.main()
