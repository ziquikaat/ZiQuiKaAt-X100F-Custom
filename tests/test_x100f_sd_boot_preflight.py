"""Tests for static SD baseline name and identity guard; no boot images."""
import tempfile
import unittest
from pathlib import Path
from tools.x100f_sd_boot_preflight import check_only_boot_names, read_exact, sha

class SdBootPreflightTests(unittest.TestCase):
    def test_exact_pair(self):
        self.assertTrue(check_only_boot_names(["ffsys.bin","ffboot.bin"]))
    def test_order_irrelevant(self):
        self.assertTrue(check_only_boot_names(["ffboot.bin","ffsys.bin"]))
    def test_updater_present(self):
        with self.assertRaises(ValueError):
            check_only_boot_names(["ffsys.bin","ffboot.bin","FPUPDATE.DAT"])
    def test_other_model_pair(self):
        with self.assertRaises(ValueError):
            check_only_boot_names(["ffinit.bin","ffboot.bin"])
    def test_missing(self):
        with self.assertRaises(ValueError):
            check_only_boot_names(["ffboot.bin"])
    def test_duplicate(self):
        with self.assertRaises(ValueError):
            check_only_boot_names(["ffboot.bin","ffboot.bin"])
    def test_case_alias(self):
        with self.assertRaises(ValueError):
            check_only_boot_names(["FFSYS.BIN","ffboot.bin"])
    def test_path(self):
        with self.assertRaises(ValueError):
            check_only_boot_names(["../ffsys.bin","ffboot.bin"])
    def test_extra_image_dir(self):
        with self.assertRaises(ValueError):
            check_only_boot_names(["ffsys.bin","ffboot.bin","DCIM"])
    def test_nonstring(self):
        with self.assertRaises(ValueError):
            check_only_boot_names(["ffsys.bin",None])
    def test_read_identity(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"fixture"; p.write_bytes(b"test")
            self.assertEqual(read_exact(p,4,sha(b"test")),b"test")
            with self.assertRaises(ValueError):
                read_exact(p,4,sha(b"fail"))
            with self.assertRaises(ValueError):
                read_exact(p,3,sha(b"tes"))

if __name__=="__main__":
    unittest.main()
