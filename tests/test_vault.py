import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from tools.preset_vault import Vault, canonical
from tools.verify_firmware import verify

def recipes(n=1):
    return [{"id": i, "name": f"Recipe {i}", "settings": {"example": i}} for i in range(1, n+1)]

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.vault = Vault(self.root)

    def test_empty(self):
        self.assertEqual(self.vault.load()["generation"], 0)

    def test_50_reopens(self):
        for i in range(1, 51):
            self.vault.save(recipes(i))
            self.assertEqual(Vault(self.root).load()["generation"], i)
            self.assertEqual(Vault(self.root).load()["recipes"], recipes(i))

    def test_255_slots(self):
        self.assertEqual(self.vault.save(recipes(255))["recipes"], recipes(255))

    def test_capacity_rejected(self):
        with self.assertRaises(ValueError):
            self.vault.save(recipes(256))

    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            self.vault.save(recipes() * 2)

    def test_corrupt_latest(self):
        self.vault.save(recipes())
        self.vault.save(recipes(2))
        valid, _ = self.vault.inspect()
        valid[0][1].write_bytes(b"truncated")
        self.assertEqual(Vault(self.root).load()["recipes"], recipes())
        self.assertEqual(self.vault.save(recipes(3))["recipes"], recipes(3))

    def test_corrupt_both_preserved(self):
        self.vault.save(recipes())
        self.vault.save(recipes(2))
        for path in self.vault.paths:
            path.write_bytes(b"damaged")
        with self.assertRaises(ValueError):
            self.vault.save(recipes(3))
        self.assertTrue(all(p.read_bytes() == b"damaged" for p in self.vault.paths))

    def test_wrong_model_rejected_even_with_checksum(self):
        self.vault.save(recipes())
        path = self.vault.paths[0]
        obj = json.loads(path.read_bytes())
        obj["data"]["model"] = "X70"
        obj["sha256"] = hashlib.sha256(canonical(obj["data"])).hexdigest()
        path.write_bytes(canonical(obj))
        with self.assertRaises(ValueError):
            self.vault.load()

    def test_firmware_verifier(self):
        p = self.root / "fake.dat"
        p.write_bytes(b"fixture")
        record = {"update": {"size": 7, "sha256": hashlib.sha256(b"fixture").hexdigest()}}
        self.assertTrue(verify(p, record)["match"])
        p.write_bytes(b"changed")
        self.assertFalse(verify(p, record)["match"])

if __name__ == "__main__":
    unittest.main()
