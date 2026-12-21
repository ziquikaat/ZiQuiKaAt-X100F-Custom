import copy
import tempfile
import unittest
from pathlib import Path

from tools.usb_diagnostic import COLLECT_PS, classify_device, compare, write_new
from tools import settings_baseline as sb


def snap(label, pnp):
    return {"schema": 1, "captured_at": "2026-12-16T00:00:00+00:00",
            "host": "MSI-TEST", "label": label, "pnp": pnp, "disks": [],
            "volumes": [], "x_acquire_processes": []}


HUB = {"status": "OK", "class": "USB", "friendly_name": "USB Hub",
       "instance_id": r"USB\VID_1462&PID_1601\1"}
FUJI = {"status": "OK", "class": "WPD", "friendly_name": "FUJIFILM",
        "instance_id": r"USB\VID_04CB&PID_0000\TEST"}
KINDLE = {"status": "OK", "class": "DiskDrive", "friendly_name": "Kindle",
          "instance_id": r"USB\VID_1949&PID_0000\TEST"}
UNKNOWN = {"status": "Error", "class": "USB",
           "friendly_name": "Unknown USB Device (Device Descriptor Request Failed)",
           "instance_id": r"USB\VID_0000&PID_0002\1"}


class UsbDiagnosticTests(unittest.TestCase):
    def test_classification(self):
        self.assertEqual(classify_device(FUJI), "fujifilm")
        self.assertEqual(classify_device(KINDLE), "amazon_kindle")
        self.assertEqual(classify_device(UNKNOWN), "unknown_usb")
        self.assertEqual(classify_device(HUB), "other_usb")

    def test_fuji_and_kindle_enumeration(self):
        before = snap("before", [HUB])
        r = compare(before, snap("after", [HUB, FUJI]), "camera")
        self.assertEqual(r["verdict"], "FUJI_ENUMERATED")
        self.assertFalse(r["camera_io"])
        r = compare(before, snap("after", [HUB, KINDLE]), "kindle")
        self.assertEqual(r["verdict"], "KINDLE_ENUMERATED")
        self.assertIn("does not prove the camera faulty", r["meaning"])

    def test_no_device_is_not_a_fault_verdict(self):
        r = compare(snap("b", [HUB]), snap("a", [HUB]), "camera")
        self.assertEqual(r["verdict"], "NO_NEW_USB_DEVICE")
        self.assertIn("does not distinguish", r["meaning"])
        r = compare(snap("b", [HUB]), snap("a", [HUB]), "kindle")
        self.assertIn("not yet separated", r["meaning"])

    def test_unknown_and_already_present(self):
        r = compare(snap("b", [HUB]), snap("a", [HUB, UNKNOWN]), "camera")
        self.assertEqual(r["verdict"], "UNKNOWN_USB_NEW")
        r = compare(snap("b", [FUJI]), snap("a", [FUJI]), "camera")
        self.assertEqual(r["verdict"], "ALREADY_PRESENT")

    def test_collection_script_is_read_only(self):
        for banned in ("pnputil", "Disable-PnpDevice", "Remove-PnpDevice",
                       "Format-Volume", "Clear-Disk", "Restart-Computer",
                       "Stop-Process"):
            self.assertNotIn(banned, COLLECT_PS)

    def test_write_new_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "e.json"; write_new(path, {"a": 1})
            with self.assertRaises(FileExistsError):
                write_new(path, {"a": 2})


def filled(label="before"):
    doc = sb.template(label=label)
    doc["camera_clock_as_displayed"] = "2026-12-16 12:00"
    doc["active_bank"] = "C1"
    for bank in sb.BANKS:
        for field in sb.FIELDS:
            doc["banks"][bank][field] = "as displayed"
    return doc


class SettingsBaselineTests(unittest.TestCase):
    def test_template_has_official_fields_only(self):
        doc = sb.validate(sb.template())
        self.assertEqual(len(sb.FIELDS), 9)
        self.assertEqual(set(doc["banks"]), set(sb.BANKS))
        bad = copy.deepcopy(doc); bad["banks"]["C1"]["ptp_code"] = 1
        with self.assertRaises(ValueError):
            sb.validate(bad)

    def test_compare_separates_clock_bank_and_values(self):
        before, after = filled(), filled("after")
        after["camera_clock_as_displayed"] = "reset"
        after["active_bank"] = "C2"
        after["banks"]["C1"]["white_balance"] = "changed as displayed"
        r = sb.compare(before, after)
        self.assertEqual(r["verdict"], "CHANGES_DETECTED")
        self.assertTrue(r["clock_changed"] and r["active_bank_changed"])
        self.assertEqual([(c["bank"], c["field"]) for c in r["stored_value_changes"]],
                         [("C1", "white_balance")])

    def test_incomplete_and_firmware_mismatch(self):
        r = sb.compare(sb.template(), sb.template(label="after"))
        self.assertEqual(r["verdict"], "INCOMPLETE_NO_RECORDED_CHANGE")
        self.assertEqual(r["unrecorded_field_count"], 63)
        with self.assertRaises(ValueError):
            sb.compare(sb.template("2.11"), sb.template("2.12"))
