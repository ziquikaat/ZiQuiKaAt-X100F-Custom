"""Verify local X100F 2.12 firmware and Boot ROM files against the pinned catalog."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

CATALOG = Path(__file__).resolve().parents[1] / "upstream/fujimod/catalog"
FIRMWARE = "firmware/x100f/2.12"


def verify(path, record):
    return verify_image(path, record["update"])


def verify_image(path, expected):
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
            size += len(chunk)
    sha256 = digest.hexdigest()
    return {
        "size": size,
        "sha256": sha256,
        "expected": expected,
        "match": size == expected["size"] and sha256 == expected["sha256"],
    }


def read_record(root, relative):
    return json.loads((root / relative).read_text(encoding="utf-8"))


def catalog_summary(root):
    firmware = read_record(root, f"{FIRMWARE}/firmware.json")
    flash = read_record(root, f"{FIRMWARE}/flash.generated.json")
    body = read_record(root, "bodies/x100f/body.json")
    soc = read_record(root, f"soc/{body['soc_id']}/soc.json")
    progress = read_record(root, "progress/x100f/2.12/progress.generated.json")
    if (
        (firmware["id"], firmware["body_id"], firmware["version"]) != ("x100f-212", "x100f", "2.12")
        or progress["firmware_id"] != firmware["id"]
        or progress["version"] != firmware["version"]
        or progress["model"] != "X100F"
        or flash["firmware_id"] != firmware["id"]
        or body["id"] != firmware["body_id"]
        or soc["id"] != body["soc_id"]
    ):
        raise ValueError("catalog records do not all describe X100F 2.12")
    startup_path = root / FIRMWARE / "application-startup.generated.json"
    startup_cataloged = startup_path.is_file()
    if startup_cataloged:
        startup = read_record(root, startup_path.relative_to(root))
        if (startup["firmware_id"], startup["firmware_sha256"]) != (
            firmware["id"], firmware["update"]["sha256"]
        ):
            raise ValueError("application startup record belongs to another firmware image")
    return {
        "evidence": "upstream catalog only",
        "model": progress["model"],
        "version": firmware["version"],
        "expected_update": firmware["update"],
        "architecture": soc["architecture"],
        "processors": [processor["model"] for processor in soc["processors"]],
        "body_dram_bytes": body.get("dram_bytes"),
        "firmware_dram_address_space": firmware.get("dram_address_space"),
        "flash_kind": flash["device"]["kind"],
        "flash_window_bytes": flash["window"]["size"],
        "storage_slots": [slot["id"] for slot in body["storage_slots"]],
        "stock_emulator_entry": firmware["start"]["kind"],
        "application_startup_cataloged": startup_cataloged,
        "expected_boot_rom": firmware["boot_rom"]["content"],
        "upstream_stages": {
            track["id"]: dict(Counter(stage["result"] for stage in track["stages"]))
            for track in progress["tracks"]
        },
    }


def verify_inputs(firmware_path, boot_rom_path, record):
    if boot_rom_path is None:
        return verify(firmware_path, record), False

    checks = {"boot_rom": (boot_rom_path, record["boot_rom"]["content"])}
    if firmware_path is not None:
        checks["update"] = (firmware_path, record["update"])
    results = {}
    read_failed = False
    for image, (path, expected) in checks.items():
        try:
            results[image] = verify_image(path, expected)
        except OSError as exc:
            results[image] = {
                "error": exc.strerror or str(exc),
                "expected": expected,
                "match": False,
            }
            read_failed = True
    return {**results, "match": all(value["match"] for value in results.values())}, read_failed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("firmware", type=Path, nargs="?", help="local FPUPDATE.DAT")
    parser.add_argument("--boot-rom", type=Path, help="local raw Boot ROM image")
    parser.add_argument("--catalog-only", action="store_true")
    args = parser.parse_args()
    if args.catalog_only and (args.firmware or args.boot_rom):
        parser.error("--catalog-only cannot be combined with file inputs")
    if not (args.catalog_only or args.firmware or args.boot_rom):
        parser.error("provide a firmware file, --boot-rom, or --catalog-only")

    try:
        if args.catalog_only:
            print(json.dumps(catalog_summary(CATALOG), indent=2))
            return 0
        record = read_record(CATALOG, f"{FIRMWARE}/firmware.json")
        result, read_failed = verify_inputs(args.firmware, args.boot_rom, record)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(2, f"X100F verifier: {exc}\n")
    print(json.dumps(result, indent=2))
    if read_failed:
        return 2
    return 0 if result["match"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
