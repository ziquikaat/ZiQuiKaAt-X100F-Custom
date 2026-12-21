"""Read-only USB enumeration diagnostic for the X100F / MSI investigation.

Collects Windows PnP, disk, volume and X Acquire process state without
changing drivers, controllers, disks or the camera. It never removes a
driver, resets a USB controller, scans with side effects, formats media,
or writes to a camera/SD card. Snapshots are new JSON files only.

A missing Fujifilm device means enumeration was not observed in that
snapshot. It does not by itself prove a faulty camera, cable or port.
Instance IDs can contain a device serial: keep evidence private.
"""

import argparse
import json
import os
import platform
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = 1
FUJIFILM_VID = "VID_04CB"
AMAZON_VID = "VID_1949"

# Read-only PowerShell. Get-PnpDevice/Get-Disk/Get-Volume/Get-Process only.
COLLECT_PS = r"""
$ErrorActionPreference = 'Stop'
$pnp = @(Get-PnpDevice -PresentOnly | ForEach-Object {
  [pscustomobject]@{ status=[string]$_.Status; class=[string]$_.Class;
    friendly_name=[string]$_.FriendlyName; instance_id=[string]$_.InstanceId } })
$disks = @(Get-Disk | ForEach-Object {
  [pscustomobject]@{ number=$_.Number; friendly_name=[string]$_.FriendlyName;
    bus_type=[string]$_.BusType; operational_status=[string]$_.OperationalStatus;
    size=$_.Size } })
$volumes = @(Get-Volume | ForEach-Object {
  [pscustomobject]@{ drive_letter=[string]$_.DriveLetter;
    label=[string]$_.FileSystemLabel; drive_type=[string]$_.DriveType;
    health_status=[string]$_.HealthStatus } })
$procs = @(Get-Process | Where-Object { $_.ProcessName -match 'Acquire|FUJIFILM' } |
  ForEach-Object { [pscustomobject]@{ name=[string]$_.ProcessName; pid=$_.Id } })
[pscustomobject]@{ pnp=$pnp; disks=$disks; volumes=$volumes;
  x_acquire_processes=$procs } | ConvertTo-Json -Depth 5
"""


def classify_device(device):
    """Classify one PnP record by USB vendor id / Windows unknown label."""
    instance = str(device.get("instance_id") or "").upper()
    name = str(device.get("friendly_name") or "")
    if FUJIFILM_VID in instance:
        return "fujifilm"
    if AMAZON_VID in instance:
        return "amazon_kindle"
    if "unknown usb device" in name.lower():
        return "unknown_usb"
    if instance.startswith("USB\\") or "VID_" in instance:
        return "other_usb"
    return "non_usb"


def validate_snapshot(doc):
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA:
        raise ValueError("not a usb_diagnostic schema 1 snapshot")
    for key in ("captured_at", "host", "label", "pnp", "disks", "volumes",
                "x_acquire_processes"):
        if key not in doc:
            raise ValueError(f"snapshot missing {key}")
    if not isinstance(doc["pnp"], list):
        raise ValueError("snapshot pnp must be a list")
    seen = set()
    for device in doc["pnp"]:
        if not isinstance(device, dict) or not device.get("instance_id"):
            raise ValueError("pnp record needs instance_id")
        if device["instance_id"] in seen:
            raise ValueError("duplicate pnp instance_id")
        seen.add(device["instance_id"])
    return doc


def _by_id(doc):
    return {d["instance_id"]: d for d in doc["pnp"]}


def _tagged(devices):
    return [dict(d, classification=classify_device(d)) for d in devices]


def compare(before, after, expected="camera"):
    """Compare two snapshots; expected is 'camera' or 'kindle'.

    Verdicts describe only what enumeration showed. LCD USB indication or
    charging is not bus-data evidence and is deliberately not an input.
    """
    if expected not in ("camera", "kindle"):
        raise ValueError("expected must be camera or kindle")
    validate_snapshot(before); validate_snapshot(after)
    b, a = _by_id(before), _by_id(after)
    added = _tagged(a[k] for k in sorted(a.keys() - b.keys()))
    removed = _tagged(b[k] for k in sorted(b.keys() - a.keys()))
    present = _tagged(a[k] for k in sorted(a))
    want = "fujifilm" if expected == "camera" else "amazon_kindle"
    added_want = [d for d in added if d["classification"] == want]
    present_want = [d for d in present if d["classification"] == want]
    unknown = [d for d in added if d["classification"] == "unknown_usb"]
    new_usb = [d for d in added if d["classification"] != "non_usb"]
    if added_want:
        verdict = "FUJI_ENUMERATED" if expected == "camera" else "KINDLE_ENUMERATED"
        meaning = (
            "Fujifilm VID_04CB appeared; only now diagnose class/driver/PTP mode."
            if expected == "camera" else
            "Amazon VID_1949 appeared on this cable/port, so that cable+port "
            "carried USB data in this test; focus next on the X100F connector, "
            "USB mode, or camera USB path. It does not prove the camera faulty.")
    elif present_want:
        verdict = "ALREADY_PRESENT"
        meaning = "Expected vendor was already in the before snapshot; retake a clean before."
    elif unknown:
        verdict = "UNKNOWN_USB_NEW"
        meaning = "A new Unknown USB Device appeared; record its hardware IDs before changing drivers."
    elif new_usb:
        verdict = "OTHER_USB_NEW"
        meaning = "New USB device(s) appeared but not the expected vendor; inspect added records."
    else:
        verdict = "NO_NEW_USB_DEVICE"
        meaning = (
            "No Fujifilm enumeration observed. This does not distinguish cable, "
            "port, connector, mode or camera, and does not prove a driver fault."
            if expected == "camera" else
            "Kindle did not enumerate; cable/port/Kindle are not yet separated. "
            "Use a known data cable, another port, or another control device.")
    return {
        "schema": SCHEMA, "kind": "usb_diagnostic_comparison",
        "compared_at": datetime.now(timezone.utc).isoformat(),
        "expected": expected, "verdict": verdict, "meaning": meaning,
        "before": {"label": before["label"], "captured_at": before["captured_at"],
                   "host": before["host"]},
        "after": {"label": after["label"], "captured_at": after["captured_at"],
                  "host": after["host"]},
        "added": added, "removed": removed,
        "x_acquire_processes_after": after["x_acquire_processes"],
        "camera_io": False, "drivers_changed": False,
    }


def collect(label):
    if os.name != "nt":
        raise OSError("collection requires Windows; compare works anywhere")
    out = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", COLLECT_PS],
        capture_output=True, text=True, timeout=120, check=False)
    if out.returncode != 0:
        raise OSError(f"read-only PowerShell collection failed: {out.stderr.strip()}")
    data = json.loads(out.stdout)
    for key in ("pnp", "disks", "volumes", "x_acquire_processes"):
        if isinstance(data.get(key), dict):
            data[key] = [data[key]]
        data[key] = data.get(key) or []
    doc = {"schema": SCHEMA, "kind": "usb_diagnostic_snapshot",
           "captured_at": datetime.now(timezone.utc).isoformat(),
           "host": platform.node(), "label": label,
           "privacy_note": "Instance IDs can contain a serial; keep private.",
           "camera_io": False, **data}
    return validate_snapshot(doc)


def write_new(path, doc):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(doc, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    snap = commands.add_parser("snapshot", help="Windows read-only snapshot")
    snap.add_argument("--label", required=True)
    snap.add_argument("--out", type=Path, required=True)
    comp = commands.add_parser("compare")
    comp.add_argument("before", type=Path); comp.add_argument("after", type=Path)
    comp.add_argument("--expected", choices=("camera", "kindle"), default="camera")
    comp.add_argument("--out", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "snapshot":
            doc = collect(args.label); write_new(args.out, doc)
            result = {"out": str(args.out), "label": doc["label"],
                      "captured_at": doc["captured_at"], "pnp_count": len(doc["pnp"]),
                      "fujifilm": [d for d in doc["pnp"] if classify_device(d) == "fujifilm"],
                      "amazon_kindle": [d for d in doc["pnp"] if classify_device(d) == "amazon_kindle"]}
        else:
            result = compare(json.loads(args.before.read_text(encoding="utf-8")),
                             json.loads(args.after.read_text(encoding="utf-8")),
                             args.expected)
            if args.out:
                write_new(args.out, result)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        parser.exit(1, f"usb diagnostic: {exc}\n")
    print(json.dumps(result, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
