import hashlib
import tempfile
import unittest
from pathlib import Path
from tools.sd_pair_guard import inspect, PROFILES

def fp(b):
    return len(b), hashlib.sha256(b).hexdigest()

P = (("foreign-A", "X-T30", "2.01", (fp(b"bootA"), fp(b"initA"))),
     ("foreign-B", "X-T30", "2.01", (fp(b"bootB"), fp(b"initB"))),
     ("synthetic-target", "X100F", "2.12", (fp(b"bootC"), fp(b"initC"))))

class PairTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def pair(self, boot=b"bootA", init=b"initA"):
        (self.root/"ffboot.bin").write_bytes(boot)
        (self.root/"ffinit.bin").write_bytes(init)

    def status(self, expected):
        r = inspect(self.root, P)
        self.assertEqual(r["pair_status"], expected)
        for k in ("camera_execution_permitted", "sd_write_permitted", "flash_permitted"):
            self.assertFalse(r[k])

    def test_foreign(self):
        self.pair(); self.status("foreign_model_or_version")

    def test_mixed(self):
        self.pair(init=b"initB"); self.status("mixed_profiles")

    def test_target_never_authorizes(self):
        self.pair(b"bootC", b"initC"); self.status("target_content_match_not_authorized")

    def test_wrong_hash(self):
        self.pair(boot=b"wrong"); self.status("unknown_or_ambiguous_hashes")

    def test_wrong_size(self):
        self.pair(boot=b"shorter"); self.status("unknown_size")

    def test_missing(self):
        (self.root/"ffboot.bin").write_bytes(b"bootA"); self.status("missing_or_ambiguous_pair")

    def test_update_present(self):
        self.pair(); (self.root/"FPUPDATE.DAT").touch(); self.status("official_update_present")

    def test_reference_shape(self):
        self.assertEqual(len(PROFILES), 2)
        for row in PROFILES:
            self.assertEqual(row[1:3], ("X-T30", "2.01"))
            for size, digest in row[3]:
                self.assertGreater(size, 0)
                self.assertEqual(len(digest), 64)
                int(digest, 16)
