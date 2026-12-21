"""Synthetic-fixture tests only: no real camera backup bytes or identity."""
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import x100f_backup_inspect as x


def fixture():
    data = bytearray(x.SIZE)
    data[:16] = x.MAGIC
    data[16:20] = b"0100"
    data[0x14:0x19] = b"X100F"
    struct.pack_into("<I", data, 0x98, 0xA8)
    struct.pack_into("<I", data, 0xA0, x.SIZE - 0xA8)
    for axes in x.WB_SHIFT_AXES.values():
        for offset in axes.values():
            data[offset] = 9
    for n in range(7):  # neutral synthetic slot
        a = x.ANCHOR + n * x.STRIDE
        data[a - 7] = 4; data[a + 3] = 1; data[a + 9] = 4
        data[a + 10] = 4; data[a + 11] = 4; data[a + 12] = 2
    return data


class Tests(unittest.TestCase):
    def test_neutral_and_known_codes(self):
        d = fixture(); a = x.ANCHOR
        d[a] = 13; d[a - 33] = 8; d[a - 32] = 10; d[a + 7] = 9; d[a + 12] = 1
        c1 = x.inspect(bytes(d))["slots"]["C1"]
        self.assertEqual(c1["film_simulation"]["value"], "Classic Chrome")
        self.assertEqual(c1["kelvin_index"]["value"], 5000)
        self.assertTrue(c1["kelvin_index"]["active"])
        self.assertEqual(c1["color"]["value"], -3)
        self.assertEqual(c1["grain_effect"]["value"], "WEAK (size unspecified)")
        self.assertEqual(c1["highlight_tone"]["value"], 0)

    def test_unknown_and_raw_kelvin_stay_honest(self):
        d = fixture(); d[x.ANCHOR] = 18; d[x.ANCHOR - 32] = 3
        c1 = x.inspect(bytes(d))["slots"]["C1"]
        self.assertEqual(c1["film_simulation"]["status"], "unknown")  # no ETERNA
        self.assertEqual(c1["kelvin_index"]["status"], "raw_index")
        self.assertFalse(c1["color"]["active"])

    def test_shared_wb_shift_confirmed_axes(self):
        d = fixture()
        expected = {408: 11, 409: 8, 416: 13, 417: 5, 418: 7, 419: 12}
        for offset, raw in expected.items():
            d[offset] = raw
        result = x.inspect(bytes(d))
        shifts = result["shared_wb_shift"]
        self.assertEqual(set(shifts), set(x.WB.values()))
        self.assertEqual(result["wb_shift_scope"], "shared_by_wb_mode_not_custom_slot")
        for mode, axes in {"AUTO": (-2, 1), "DAYLIGHT": (2, -3), "KELVIN": (-4, 4)}.items():
            self.assertEqual(tuple(shifts[mode][a]["value"] for a in ("R", "B")), axes)
            self.assertTrue(all(shifts[mode][a]["status"] == "mapped" for a in ("R", "B")))
        self.assertNotIn("wb_shift", result["slots"]["C1"])

    def test_wb_shift_outside_observed_span_stays_unverified(self):
        d = fixture()
        d[408] = 2
        d[409] = 16
        for axis in ("R", "B"):
            v = x.inspect(bytes(d))["shared_wb_shift"]["AUTO"][axis]
            self.assertIsNone(v["value"])
            self.assertEqual(v["status"], "unverified_raw")

    def test_six_additional_standard_modes_confirmed(self):
        d = fixture()
        expected = {420:8,421:10,422:7,423:11,424:6,425:12,
                    426:5,427:13,428:4,429:14,430:3,431:15}
        for offset, raw in expected.items():
            d[offset] = raw
        result = x.inspect(bytes(d))
        modes = ("SHADE","FLUORESCENT_1","FLUORESCENT_2","FLUORESCENT_3",
                 "INCANDESCENT","UNDERWATER")
        for n, mode in enumerate(modes, 1):
            shift = result["shared_wb_shift"][mode]
            self.assertEqual((shift["R"]["value"],shift["B"]["value"]),(n,-n))
            self.assertEqual((shift["R"]["offset"],shift["B"]["offset"]),
                             (418+2*n,419+2*n))
        self.assertEqual(set(result["shared_wb_shift"]),set(x.WB.values()))
        self.assertIn("wb_shift_custom_measurement_modes",result["unmapped"])
        self.assertEqual(x.decode_wb_shift(255),(None,"unverified_raw"))

    def test_diff_additional_wb_modes_isolated(self):
        a,b=fixture(),fixture()
        for offset, raw in {420:8,421:10,422:7,423:11,424:6,425:12,
                            426:5,427:13,428:4,429:14,430:3,431:15}.items():
            b[offset]=raw
        result=x.diff(bytes(a),bytes(b))
        self.assertEqual(result["changed_bytes"],12)
        self.assertEqual(len(result["shared_wb_shift_changes"]),12)
        self.assertFalse(result["mapped_changes"])
        self.assertFalse(result["unmapped_changes"])
        self.assertEqual(result["identity_range_changed_bytes"],0)

    def test_diff_separates_shared_wb_shift_from_slot_and_unmapped(self):
        a, b = fixture(), fixture()
        for offset, raw in {408:11,409:8,416:13,417:5,418:7,419:12}.items():
            b[offset] = raw
        b[442] = 13
        b[x.ANCHOR + 10] = 2
        r = x.diff(bytes(a), bytes(b))
        self.assertEqual(r["changed_bytes"], 8)
        self.assertEqual(len(r["shared_wb_shift_changes"]), 6)
        self.assertEqual(len(r["mapped_changes"]), 1)
        self.assertEqual([c["offset"] for c in r["unmapped_changes"]], [442])
        self.assertEqual({c["offset"]: c["after_shift"] for c in r["shared_wb_shift_changes"]},
                         {408:-2,409:1,416:-4,417:4,418:2,419:-3})

    def test_header_size_and_model_refused(self):
        for bad in (bytes(x.SIZE), bytes(fixture())[:-1]):
            with self.assertRaises(ValueError):
                x.inspect(bad)
        d = fixture(); d[0x14:0x19] = b"X-T3\0"
        with self.assertRaises(ValueError):
            x.inspect(bytes(d))

    def test_diff_maps_fields_and_redacts_identity(self):
        a, b = fixture(), fixture()
        b[x.ANCHOR + 10] = 2       # C1 highlight
        b[x.ANCHOR + 40] = 7       # unmapped byte
        b[0x34] = 0xAA             # identity range: counted, never printed
        r = x.diff(bytes(a), bytes(b))
        self.assertEqual(r["changed_bytes"], 3)
        self.assertEqual(r["identity_range_changed_bytes"], 1)
        self.assertEqual(r["mapped_changes"][0]["mapped_field"], "highlight_tone")
        self.assertEqual(len(r["unmapped_changes"]), 1)
        self.assertNotIn("170", str(r))


if __name__ == "__main__":
    unittest.main()
