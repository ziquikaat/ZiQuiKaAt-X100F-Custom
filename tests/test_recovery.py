import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.preset_vault import MAX_BYTES, SCHEMA, Vault, canonical, decode
from tools.verify_firmware import catalog_summary, verify_inputs


def signed(data):
    return canonical({"data": data, "sha256": hashlib.sha256(canonical(data)).hexdigest()})


def recipe(recipe_id=1):
    return {"id": recipe_id, "name": "Phố đêm", "settings": {"example": recipe_id}}


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.vault = Vault(self.root / "vault")

    def test_first_save_survives_damage_to_either_slot(self):
        self.assertEqual(self.vault.status()["state"], "empty")
        for damaged_index in range(2):
            with self.subTest(slot=damaged_index):
                vault = Vault(self.root / str(damaged_index))
                saved = vault.save([recipe()])
                damaged = vault.paths[damaged_index]
                good = vault.paths[1 - damaged_index]
                good_bytes = good.read_bytes()
                damaged.write_bytes(b"truncated")
                self.assertEqual(Vault(vault.root).load(), saved)
                self.assertEqual(vault.status()["state"], "degraded")
                self.assertEqual(vault.repair()["state"], "redundant")
                self.assertEqual(damaged.read_bytes(), good_bytes)
                self.assertEqual(good.read_bytes(), good_bytes)

    def test_replace_failure_preserves_latest_and_cleans_up(self):
        saved = self.vault.save([recipe()])
        before = [path.read_bytes() for path in self.vault.paths]
        with patch("tools.preset_vault.os.replace", side_effect=OSError("card removed")):
            with self.assertRaisesRegex(OSError, "card removed"):
                self.vault.save([recipe(2)])
        self.assertEqual(self.vault.load(), saved)
        self.assertEqual([path.read_bytes() for path in self.vault.paths], before)
        self.assertEqual(list(self.vault.root.glob(".preset-*")), [])
        self.assertEqual(self.vault.save([recipe(2)])["generation"], 2)

    def test_interrupted_seed_leaves_a_repairable_snapshot(self):
        def fail_on_second(source, target):
            if target == self.vault.paths[1]:
                raise OSError("second slot unavailable")
            real_replace(source, target)

        real_replace = os.replace
        with patch("tools.preset_vault.os.replace", side_effect=fail_on_second):
            with self.assertRaisesRegex(OSError, "second slot"):
                self.vault.save([recipe()])
        self.assertEqual(self.vault.load()["recipes"], [recipe()])
        self.assertEqual(self.vault.repair()["state"], "redundant")

    def test_legacy_snapshot_migrates_to_category_without_rewriting_source(self):
        legacy = {"schema": 1, "model": "X100F", "generation": 6, "recipes": [recipe()]}
        self.vault.root.mkdir()
        original = signed(legacy)
        self.vault.paths[0].write_bytes(original)
        self.assertEqual(self.vault.load(), legacy)
        self.assertEqual(self.vault.repair()["state"], "redundant")
        self.assertEqual(self.vault.paths[0].read_bytes(), original)
        categorized = dict(recipe(), category="Đường phố")
        saved = self.vault.save([categorized])
        self.assertEqual((saved["schema"], saved["generation"], saved["recipes"]), (SCHEMA, 7, [categorized]))
        self.assertEqual(self.vault.paths[0].read_bytes(), original)

    def test_backup_restore_to_fresh_vault_after_both_slots_are_lost(self):
        self.vault.save([recipe()])
        expected = self.vault.save([dict(recipe(2), category="Đường phố")])
        backup = self.root / "safe.json"
        self.vault.backup(backup)
        with self.assertRaises(FileExistsError):
            self.vault.backup(backup)
        self.assertEqual(decode(backup.read_bytes()), expected)
        for path in self.vault.paths:
            path.write_bytes(b"damaged")
        self.assertEqual(self.vault.status()["state"], "unrecoverable")
        with self.assertRaisesRegex(ValueError, "fresh vault"):
            self.vault.restore(backup)
        self.assertTrue(all(path.read_bytes() == b"damaged" for path in self.vault.paths))
        replacement = Vault(self.root / "replacement")
        self.assertEqual(replacement.restore(backup), expected)
        self.assertEqual(replacement.status()["state"], "redundant")

    def test_tampered_backup_does_not_create_a_vault(self):
        self.vault.save([recipe()])
        backup = self.root / "safe.json"
        self.vault.backup(backup)
        tampered = json.loads(backup.read_bytes())
        tampered["data"]["recipes"][0]["name"] = "Changed"
        backup.write_bytes(canonical(tampered))
        replacement = Vault(self.root / "replacement")
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            replacement.restore(backup)
        self.assertFalse(replacement.root.exists())

    def test_unknown_schema_is_preserved_even_with_a_valid_older_copy(self):
        self.vault.save([recipe()])
        future = self.vault.load()
        future["schema"] = SCHEMA + 1
        raw = signed(future)
        self.vault.paths[1].write_bytes(raw)
        with self.assertRaisesRegex(ValueError, "unsupported schema"):
            self.vault.save([recipe(2)])
        with self.assertRaisesRegex(ValueError, "unsupported schema"):
            self.vault.repair()
        self.assertEqual(self.vault.paths[1].read_bytes(), raw)

    def test_slot_io_errors_do_not_turn_into_overwrite_targets(self):
        self.vault.save([recipe()])
        unreadable = self.vault.paths[1]
        original = unreadable.read_bytes()
        real_open = Path.open

        def guarded_open(path, *args, **kwargs):
            if path == unreadable:
                raise PermissionError("access denied")
            return real_open(path, *args, **kwargs)

        with patch.object(Path, "open", guarded_open):
            with self.assertRaisesRegex(PermissionError, "access denied"):
                self.vault.save([recipe(2)])
        self.assertEqual(unreadable.read_bytes(), original)

    def test_malformed_and_oversize_documents_rejected(self):
        for raw in (b'{"data":{},"data":{},"sha256":0}', b"[" * 2000,
                    b" " * (MAX_BYTES + 1), b'{"data":NaN,"sha256":0}'):
            with self.subTest(prefix=raw[:30]):
                with self.assertRaises(ValueError):
                    decode(raw)

    def test_conflicting_same_generation_fails_closed(self):
        data = self.vault.save([recipe()])
        data["recipes"] = [recipe(2)]
        self.vault.paths[1].write_bytes(signed(data))
        with self.assertRaisesRegex(ValueError, "conflicting snapshots"):
            self.vault.repair()

    def test_cli_import_filter_export_and_writer_contention(self):
        tool = Path(__file__).resolve().parents[1] / "tools" / "preset_vault.py"
        base = [sys.executable, "-B", str(tool), "--root", str(self.vault.root)]
        source = self.root / "recipes.json"
        expected = [dict(recipe(), category="Đường phố"), recipe(2)]
        source.write_text(json.dumps(expected), encoding="utf-8-sig")
        with self.vault._writer():
            busy = subprocess.run([*base, "import", str(source)], capture_output=True, timeout=20)
        self.assertEqual(busy.returncode, 1)
        self.assertIn(b"writer lock", busy.stderr)
        self.assertEqual(self.vault.status()["state"], "empty")
        subprocess.run([*base, "import", str(source)], capture_output=True, check=True, timeout=20)
        listing = subprocess.check_output([*base, "list", "--category", "Đường phố"], timeout=20)
        self.assertEqual(json.loads(listing)["recipes"], expected[:1])
        export = self.root / "export.json"
        subprocess.run([*base, "export", str(export)], capture_output=True, check=True, timeout=20)
        self.assertEqual(json.loads(export.read_bytes()), expected)


class CatalogTests(unittest.TestCase):
    def test_summary_keeps_catalog_evidence_separate_and_checks_target(self):
        records = {
            "firmware/x100f/2.12/firmware.json": {
                "id": "x100f-212", "body_id": "x100f", "version": "2.12", "update": {"size": 2, "sha256": "a" * 64},
                "boot_rom": {"content": {"size": 4}}, "start": {"kind": "loader"},
            },
            "firmware/x100f/2.12/flash.generated.json": {
                "firmware_id": "x100f-212", "window": {"size": 8}, "device": {"kind": "serial-nor"},
            },
            "bodies/x100f/body.json": {"id": "x100f", "soc_id": "xpp", "storage_slots": [{"id": "sd_card"}]},
            "soc/xpp/soc.json": {"id": "xpp", "architecture": "arm32", "processors": [{"model": "cortex-a7"}]},
            "progress/x100f/2.12/progress.generated.json": {
                "firmware_id": "x100f-212", "version": "2.12", "model": "X100F",
                "tracks": [{"id": "emulator", "stages": [{"result": "not-run"}, {"result": "not-run"}]}],
            },
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for relative, value in records.items():
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(canonical(value))
            result = catalog_summary(root)
            self.assertEqual(result["evidence"], "upstream catalog only")
            self.assertIsNone(result["body_dram_bytes"])
            self.assertIsNone(result["firmware_dram_address_space"])
            self.assertFalse(result["application_startup_cataloged"])
            startup = root / "firmware/x100f/2.12/application-startup.generated.json"
            startup.write_bytes(canonical({"firmware_id": "x100f-212", "firmware_sha256": "a" * 64}))
            self.assertTrue(catalog_summary(root)["application_startup_cataloged"])
            startup.write_bytes(canonical({"firmware_id": "x100f-212", "firmware_sha256": "b" * 64}))
            with self.assertRaisesRegex(ValueError, "another firmware"):
                catalog_summary(root)
            startup.unlink()
            self.assertEqual(result["upstream_stages"], {"emulator": {"not-run": 2}})
            body = root / "bodies/x100f/body.json"
            body.write_bytes(canonical({"id": "x70", "soc_id": "xpp"}))
            with self.assertRaisesRegex(ValueError, "X100F 2.12"):
                catalog_summary(root)


class FirmwareInputTests(unittest.TestCase):
    def test_pair_refuses_same_length_bad_rom_and_reports_each_file(self):
        update = b"synthetic update"
        rom = b"synthetic ROM"
        identity = {
            "update": {"size": len(update), "sha256": hashlib.sha256(update).hexdigest()},
            "boot_rom": {"content": {"size": len(rom), "sha256": hashlib.sha256(rom).hexdigest()}},
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            firmware = root / "FPUPDATE.DAT"
            boot_rom = root / "boot-rom.bin"
            firmware.write_bytes(update)
            boot_rom.write_bytes(rom)
            result, read_failed = verify_inputs(firmware, boot_rom, identity)
            self.assertFalse(read_failed)
            self.assertTrue(result["match"])

            boot_rom.write_bytes(b"Z" + rom[1:])
            result, read_failed = verify_inputs(firmware, boot_rom, identity)
            self.assertFalse(read_failed)
            self.assertTrue(result["update"]["match"])
            self.assertFalse(result["boot_rom"]["match"])
            self.assertFalse(result["match"])

            boot_rom.unlink()
            result, read_failed = verify_inputs(firmware, boot_rom, identity)
            self.assertTrue(read_failed)
            self.assertTrue(result["update"]["match"])
            self.assertIn("error", result["boot_rom"])
            self.assertFalse(result["match"])

            boot_rom.write_bytes(rom)
            result, read_failed = verify_inputs(None, boot_rom, identity)
            self.assertFalse(read_failed)
            self.assertNotIn("update", result)
            self.assertTrue(result["match"])
