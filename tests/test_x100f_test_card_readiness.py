import tempfile
import unittest
from pathlib import Path

from tools.x100f_test_card_readiness import EXPECTED_BYTES, inspect


class TestCardReadiness(unittest.TestCase):
    def setUp(self):
        self.m = dict(bus="USB", filesystem="FAT32", partition="MBR", healthy="Healthy",
                      reader="CR 3002 USB", bytes=EXPECTED_BYTES, volume_id="fake")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def check(self):
        return inspect(lambda: self.m, self.root)

    def test_windows_bookkeeping_only(self):
        (self.root / "System Volume Information").mkdir()
        r = self.check()
        self.assertEqual(r["status"], "EMPTY_TEST_ROOT")
        for key in ("card_write","sd_boot_qualified","hardware_test_authorized"):
            self.assertFalse(r[key])
        self.assertNotIn("volume_id",r)

    def test_firmware_and_update_files_refused(self):
        for n in ("FFBOOT.bin","ffsys.bin","FwUp1234.DAT","FPUPDATE.DAT"):
            (self.root / n).touch()
        self.assertEqual(self.check()["boot_or_updater_entries"], 4)
        self.assertEqual(self.check()["status"], "UNEXPECTED_ROOT_CONTENTS")

    def test_dcim_is_not_empty_even_if_no_photos(self):
        (self.root / "DCIM").mkdir()
        self.assertEqual(self.check()["other_entries"], 1)
        self.assertEqual(self.check()["status"], "UNEXPECTED_ROOT_CONTENTS")

    def test_wrong_drive_not_scanned(self):
        self.m["filesystem"] = "NTFS"
        self.assertEqual(inspect(lambda: self.m, self.root,
                         lambda _: self.fail("must not scan wrong volume"))["status"],
                         "CARD_NOT_VERIFIED")

    def test_changed_volume_refused(self):
        states = iter([self.m, dict(self.m,volume_id="replacement")])
        self.assertEqual(inspect(lambda: next(states), self.root)["status"],
                         "CARD_CHANGED_DURING_INSPECTION")

    def test_fake_system_file_refused(self):
        (self.root/"System Volume Information").touch()
        self.assertEqual(self.check()["status"], "UNEXPECTED_ROOT_CONTENTS")
