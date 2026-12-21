"""Read-only readiness snapshot for the dedicated FAT32 X100F test card."""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import subprocess

EXPECTED_BYTES = 31914983424  # recorded on MSI before FujiOS work
SYSTEM = "System Volume Information"
RISK_NAMES = {"ffboot.bin", "ffsys.bin", "ffinit.bin", "fpupdate.dat"}
ATTR_REPARSE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)


def media_ok(m):
    return (m.get("bus") == "USB" and m.get("filesystem") == "FAT32"
            and m.get("partition") == "MBR" and m.get("healthy") == "Healthy"
            and m.get("bytes") == EXPECTED_BYTES
            and "CR 3002" in str(m.get("reader", "")).upper())


def top_level(root):
    results = {"windows_system_entries": 0, "boot_or_updater_entries": 0,
               "other_entries": 0, "redirected_entries": 0}
    for entry in Path(root).iterdir():
        info = entry.lstat()
        low = entry.name.casefold()
        redirected = stat.S_ISLNK(info.st_mode) or bool(
            getattr(info, "st_file_attributes", 0) & ATTR_REPARSE)
        if redirected:
            results["redirected_entries"] += 1
        if low in RISK_NAMES or (low.startswith("fwup") and low.endswith(".dat")):
            results["boot_or_updater_entries"] += 1
        elif (entry.name == SYSTEM and stat.S_ISDIR(info.st_mode) and not redirected):
            results["windows_system_entries"] += 1
        else:
            results["other_entries"] += 1
    return results


def inspect(provider, path, listing=top_level):
    before = provider()
    limits = {"card_write": False, "sd_boot_qualified": False,
              "hardware_test_authorized": False}
    if not media_ok(before) or not before.get("volume_id"):
        return {**limits, "status": "CARD_NOT_VERIFIED", "root_scanned": False}
    entries = listing(path)
    after = provider()
    if before != after:
        return {**limits, "status": "CARD_CHANGED_DURING_INSPECTION", "root_scanned": True}
    empty = not any(entries[k] for k in
                    ("boot_or_updater_entries", "other_entries", "redirected_entries"))
    return {**limits, "status": "EMPTY_TEST_ROOT" if empty else "UNEXPECTED_ROOT_CONTENTS",
            "root_scanned": True, "filesystem": before["filesystem"],
            "partition": before["partition"], "physical_bytes": before["bytes"],
            "identity_scope": "recorded reader and geometry; volume stable during this check",
            **entries}


def windows_probe(letter):
    if not re.fullmatch(r"[D-Z]", letter):
        raise ValueError("explicit removable drive letter required")
    command = ("$ErrorActionPreference='Stop';"
        f"$p=Get-Partition -DriveLetter '{letter}'; $v=Get-Volume -DriveLetter '{letter}';"
        "$d=Get-Disk -Number $p.DiskNumber;"
        "@{bus=[string]$d.BusType;filesystem=[string]$v.FileSystem;"
        "partition=[string]$d.PartitionStyle;healthy=[string]$v.HealthStatus;"
        "reader=[string]$d.FriendlyName;bytes=[long]$d.Size;"
        "volume_id=[string]$v.UniqueId;number=[int]$p.DiskNumber}"
        "|ConvertTo-Json -Compress")
    r = subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",command],
                       capture_output=True, text=True, timeout=12)
    if r.returncode:
        return {}
    return json.loads(r.stdout)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("letter", choices=[chr(i) for i in range(ord("D"), ord("Z")+1)])
    args = parser.parse_args()
    if os.name != "nt":
        parser.exit(2, "Windows only. No card scanned.\n")
    try:
        result = inspect(lambda: windows_probe(args.letter), args.letter + ":/")
    except (OSError, ValueError, subprocess.TimeoutExpired):
        parser.exit(2, "Read-only inspection failed. No write was attempted.\n")
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "EMPTY_TEST_ROOT" else 1


if __name__ == "__main__":
    raise SystemExit(main())
