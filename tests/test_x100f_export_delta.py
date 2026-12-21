import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

from tools.x100f_backup_inspect import ANCHOR, IDENTITY, MAGIC, SIZE
from tools.x100f_export_delta import audit

def fixture():
    raw=bytearray(SIZE)
    raw[:16]=MAGIC
    raw[16:20]=b"0100"
    raw[20:25]=b"X100F"
    raw[IDENTITY.start:IDENTITY.stop]=b"P" * len(IDENTITY)
    struct.pack_into("<I",raw,0x98,0xA8)
    struct.pack_into("<I",raw,0xA0,SIZE-0xA8)
    return bytes(raw)

def alter(raw, pos, value):
    x=bytearray(raw);x[pos]=value;return bytes(x)

class ExportDelta(unittest.TestCase):
    def report(self,*blobs,fw="2.12"):
        return audit(*blobs,firmware=fw)

    def test_same_export_not_write_proof(self):
        r=self.report(*([fixture()]*4))
        self.assertEqual(r["status"],"NO_EXPORTED_CHANGE_OBSERVED")
        self.assertFalse(r["sd_boot_test_authorized"])
        self.assertIn("cannot prove",r["scope"])
        self.assertNotIn("PPPP",json.dumps(r))

    def test_action_only_shared_wb(self):
        f=fixture();r=self.report(f,f,alter(f,408,11),f)
        self.assertEqual(r["status"],"BACKUP_DIFFERS_AFTER_ACTION_ONLY")
        self.assertEqual(r["after_action"]["shared_wb_axes_changed"],[["AUTO","R"]])

    def test_reboot_includes_unmapped_and_slot(self):
        f=fixture();r=self.report(f,f,f,alter(alter(f,ANCHOR,3),200,1))
        self.assertEqual(r["status"],"BACKUP_DIFFERS_AFTER_STOCK_REBOOT")
        self.assertEqual(r["after_stock_reboot"]["bank_fields_changed"],[["C1","film_simulation"]])
        self.assertEqual(r["after_stock_reboot"]["unmapped_changed_bytes"],1)

    def test_unstable_noop_never_treated_as_pass(self):
        f=fixture();g=alter(f,202,1)
        self.assertEqual(self.report(f,g,g,g)["status"],"UNSTABLE_CONTROL_NO_CONCLUSION")

    def test_wrong_body_version_and_truncated(self):
        f=fixture()
        with self.assertRaisesRegex(ValueError,"markers differ"):
            self.report(f,f,f,alter(f,IDENTITY.start,88))
        with self.assertRaisesRegex(ValueError,"version 2.12"):
            self.report(f,f,f,f,fw="2.11")
        with self.assertRaises(ValueError):
            self.report(f,f,f,f[:-1])

    def test_cli_requires_separate_files(self):
        f=fixture()
        cli=[sys.executable,"-B",str(Path(__file__).resolve().parents[1]/"tools/x100f_export_delta.py"),"--observed-version","2.12"]
        with tempfile.TemporaryDirectory() as tmp:
            paths=[Path(tmp)/f"{i}.dat" for i in range(4)]
            for p in paths:p.write_bytes(f)
            ok=subprocess.run([*cli,*map(str,paths)],capture_output=True,text=True,check=True)
            self.assertEqual(json.loads(ok.stdout)["status"],"NO_EXPORTED_CHANGE_OBSERVED")
            refused=subprocess.run([*cli,*map(str,[paths[0],paths[0],paths[2],paths[3]])],capture_output=True,text=True)
            self.assertEqual(refused.returncode,2)
            self.assertIn("separately captured",refused.stderr)
