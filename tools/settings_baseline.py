"""Manual X100F C1-C7 baseline capture and comparison (host only).

Field names are exactly the nine EDIT/SAVE CUSTOM SETTING items in the
official Fujifilm X100F manual, checked 2026-12-16:
https://app.fujifilm-dsc.com/en-int/manual/x100f/menu_shooting/edit-save_custom_setting/

That page does not publish a value domain for every field, so this tool
deliberately records values as displayed (string/number, or null when not
recorded) and invents no ranges, PTP codes, offsets or camera mapping.
It supports evidence-intake Stage A: separate clock loss, active-bank
change and real stored-value change before/after shutdown or battery
removal. It never connects to or writes to a camera. Keep serials out.
"""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = 1
BANKS = tuple(f"C{i}" for i in range(1, 8))
FIELDS = ("dynamic_range", "film_simulation", "grain_effect", "white_balance",
          "highlight_tone", "shadow_tone", "color", "sharpness",
          "noise_reduction")
SOURCE = ("https://app.fujifilm-dsc.com/en-int/manual/x100f/"
          "menu_shooting/edit-save_custom_setting/")


def template(firmware="2.11", label="before"):
    return {"schema": SCHEMA, "kind": "x100f_settings_baseline",
            "model": "X100F", "firmware_as_displayed": firmware,
            "label": label, "captured_at": datetime.now(timezone.utc).isoformat(),
            "field_source": SOURCE,
            "camera_clock_as_displayed": None, "active_bank": None,
            "banks": {b: {f: None for f in FIELDS} for b in BANKS},
            "notes": "Record white_balance exactly as displayed, including "
                     "mode/Kelvin and R/B shift text. Do not add a serial."}


def _scalar(value):
    return value is None or isinstance(value, str) or (
        isinstance(value, (int, float)) and not isinstance(value, bool))


def validate(doc):
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA:
        raise ValueError("not a settings_baseline schema 1 document")
    if doc.get("model") != "X100F":
        raise ValueError("model must be X100F")
    if not isinstance(doc.get("firmware_as_displayed"), str) or not doc["firmware_as_displayed"]:
        raise ValueError("firmware_as_displayed is required")
    if doc.get("active_bank") is not None and doc["active_bank"] not in BANKS:
        raise ValueError("active_bank must be C1-C7 or null")
    if not _scalar(doc.get("camera_clock_as_displayed")):
        raise ValueError("camera clock must be a scalar or null")
    banks = doc.get("banks")
    if not isinstance(banks, dict) or set(banks) != set(BANKS):
        raise ValueError("banks must be exactly C1-C7")
    for bank, fields in banks.items():
        if not isinstance(fields, dict) or set(fields) != set(FIELDS):
            raise ValueError(f"{bank} must contain exactly the nine official fields")
        for field, value in fields.items():
            if not _scalar(value):
                raise ValueError(f"{bank}.{field} must be string/number/null as displayed")
    return doc


def compare(before, after):
    validate(before); validate(after)
    if before["firmware_as_displayed"] != after["firmware_as_displayed"]:
        raise ValueError("firmware differs; do not treat 2.11 and 2.12 as interchangeable")
    changes, unrecorded = [], []
    for bank in BANKS:
        for field in FIELDS:
            old, new = before["banks"][bank][field], after["banks"][bank][field]
            if old is None or new is None:
                unrecorded.append(f"{bank}.{field}")
            elif old != new:
                changes.append({"bank": bank, "field": field,
                                "before": old, "after": new})
    clock_changed = (before.get("camera_clock_as_displayed")
                     != after.get("camera_clock_as_displayed"))
    active_changed = before.get("active_bank") != after.get("active_bank")
    if changes or clock_changed or active_changed:
        verdict = "CHANGES_DETECTED"
    elif unrecorded:
        verdict = "INCOMPLETE_NO_RECORDED_CHANGE"
    else:
        verdict = "IDENTICAL_RECORDED"
    return {"schema": SCHEMA, "kind": "x100f_settings_baseline_comparison",
            "compared_at": datetime.now(timezone.utc).isoformat(),
            "firmware_as_displayed": before["firmware_as_displayed"],
            "verdict": verdict, "clock_changed": clock_changed,
            "active_bank_changed": active_changed,
            "stored_value_changes": changes,
            "unrecorded_field_count": len(unrecorded),
            "unrecorded_fields": unrecorded, "camera_io": False,
            "note": "Manual host evidence only; not a camera readback protocol."}


def write_new(path, doc):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(doc, stream, ensure_ascii=False, indent=2); stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    t = commands.add_parser("template"); t.add_argument("--out", type=Path, required=True)
    t.add_argument("--firmware", default="2.11"); t.add_argument("--label", default="before")
    v = commands.add_parser("validate"); v.add_argument("file", type=Path)
    c = commands.add_parser("compare"); c.add_argument("before", type=Path)
    c.add_argument("after", type=Path); c.add_argument("--out", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "template":
            doc = template(args.firmware, args.label); write_new(args.out, doc)
            result = {"out": str(args.out), "banks": list(BANKS), "fields": list(FIELDS)}
        elif args.action == "validate":
            validate(json.loads(args.file.read_text(encoding="utf-8")))
            result = {"valid": True, "file": str(args.file)}
        else:
            result = compare(json.loads(args.before.read_text(encoding="utf-8")),
                             json.loads(args.after.read_text(encoding="utf-8")))
            if args.out:
                write_new(args.out, result)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        parser.exit(1, f"settings baseline: {exc}\n")
    print(json.dumps(result, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
