import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from tools.x100f_boot_gate import report, validate_startup, SCHEMA
from tools.verify_firmware import CATALOG, FIRMWARE, read_record

class BootGateTests(unittest.TestCase):
    def setUp(self):
        self.fw=read_record(CATALOG,f"{FIRMWARE}/firmware.json")
        self.candidate={
            "$schema":SCHEMA,"schema":1,"id":"x100f-212-application-startup",
            "firmware_id":self.fw["id"],"firmware_sha256":self.fw["update"]["sha256"],
            "kind":"xpp","cores":2,"registers":[["Pc",4096],["Pstate",211]],
            "images":[{"address":4096,"size":16,"sha256":"0"*64,"dat_offset":0,"encoding":"raw"}],
            "loader_handoff":{"address":8192,"size":4,"fill":0,"words":[],
                              "sha256":hashlib.sha256(bytes(4)).hexdigest()},
            "flash":{"dat_offset":604,"size":4096,"sha256":"0"*64}}
    def test_missing_target_inputs(self):
        r=report()
        self.assertFalse(r["stock_boot_authorized"])
        self.assertFalse(r["boot_rom_used_in_application_path"])
        self.assertIn("application_startup",r["blockers"])
        self.assertIn("dram_extent",r["blockers"])
        self.assertIn("usb_cable",r["missing_reset_inputs"])
    def test_real_xt20_record_rejected(self):
        xt=read_record(CATALOG,"firmware/xt20/2.11/application-startup.generated.json")
        with self.assertRaisesRegex(ValueError,"wrong target"):
            validate_startup(xt,self.fw)
    def test_structural_only_never_authorizes(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"candidate.json";p.write_text(json.dumps(self.candidate))
            r=report(startup=p)
        self.assertEqual(r["startup"]["status"],"structural_only")
        self.assertIn("target_provenance_review",r["blockers"])
        self.assertFalse(r["stock_boot_authorized"])
    def test_bad_handoff_digest(self):
        self.candidate["loader_handoff"]["sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"handoff digest mismatch"):
            validate_startup(self.candidate,self.fw)
    def test_pc_outside_image(self):
        self.candidate["registers"][0][1]=0x10000
        with self.assertRaisesRegex(ValueError,"PC not covered"):
            validate_startup(self.candidate,self.fw)
    def test_raw_range_outside_update(self):
        self.candidate["images"][0]["dat_offset"]=self.fw["update"]["size"]-1
        with self.assertRaisesRegex(ValueError,"raw image exceeds"):
            validate_startup(self.candidate,self.fw)
    def test_wrong_rom_not_required_for_application(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.bin";p.write_bytes(bytes(65536))
            r=report(rom=p)
        self.assertEqual(r["file_checks"]["boot_rom"]["status"],"mismatch")
        self.assertFalse(r["boot_rom_used_in_application_path"])
        self.assertFalse(r["stock_boot_authorized"])
