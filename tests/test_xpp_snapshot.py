import json
import tempfile
import unittest
from pathlib import Path
from tools.verify_xpp_snapshot import inspect

EVIDENCE=Path(__file__).resolve().parents[1]/"docs/evidence/arm-readback"

class XppSyntheticEvidenceTests(unittest.TestCase):
    def test_positive_snapshot(self):
        result=inspect(EVIDENCE/"diagnostic.snapshot")
        self.assertEqual(result["core0_registers"]["r6"],1)
        self.assertEqual(result["memory_values"],{"0x1ffff000":"0x125a4ca1","0x3ffff000":"0x325ab7e2"})

    def test_alias_negative_rejected(self):
        with self.assertRaises(AssertionError) as caught:
            inspect(EVIDENCE/"alias-negative.snapshot")
        result=caught.exception.args[0]
        self.assertEqual(result["core0_registers"]["r6"],0)
        self.assertEqual(result["memory_values"],{"0x1ffff000":"0x325ab7e2","0x3ffff000":"0x0"})

    def test_tampered_blob_rejected(self):
        raw=bytearray((EVIDENCE/"diagnostic.snapshot").read_bytes())
        p=raw.index(b"FJMPAGE2")
        raw[p]^=1
        with tempfile.TemporaryDirectory() as tmp:
            snapshot=Path(tmp)/"tampered.snapshot"
            snapshot.write_bytes(raw)
            with self.assertRaises(AssertionError):
                inspect(snapshot)

    def test_both_cores_trace(self):
        trace=json.loads((EVIDENCE/"trace.jsonl").read_text(encoding="utf-8"))
        run=json.loads((EVIDENCE/"stdout.json").read_text(encoding="utf-8"))
        self.assertEqual(trace["omitted"],0)
        self.assertEqual([sum(e["core"]==c for e in trace["entries"]) for c in (0,1)],[64,64])
        self.assertEqual(run["instructions"],[64,64])
        self.assertIsNone(run["state"]["failure"])
        self.assertIsNone(run["run_report"]["first_frame"])
