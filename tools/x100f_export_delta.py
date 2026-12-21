"""Compare four existing X100F X Acquire backups. Never writes or connects."""
from argparse import ArgumentParser
import json
from pathlib import Path

if __package__:
    from .x100f_backup_inspect import IDENTITY, SIZE, diff, parse
else:
    from x100f_backup_inspect import IDENTITY, SIZE, diff, parse


def summarize(before, after):
    changes = diff(before, after)
    return {
        "changed_bytes": changes["changed_bytes"],
        "bank_fields_changed": [
            [change["slot"], change["mapped_field"]]
            for change in changes["mapped_changes"]
        ],
        "shared_wb_axes_changed": [
            [change["wb_mode"], change["axis"]]
            for change in changes["shared_wb_shift_changes"]
        ],
        "unmapped_changed_bytes": len(changes["unmapped_changes"]),
    }


def audit(control1, control2, after_action, after_stock_reboot, *, firmware):
    if firmware != "2.12":
        raise ValueError("requires X100F version 2.12 as observed on the body")
    samples = (control1, control2, after_action, after_stock_reboot)
    for raw in samples:
        parse(raw)
    start, end = IDENTITY.start, IDENTITY.stop
    identity = control1[start:end]
    if not any(identity) or all(b == 255 for b in identity):
        raise ValueError("body marker missing; cannot match backup samples")
    if any(raw[start:end] != identity for raw in samples[1:]):
        raise ValueError("body markers differ; do not compare these files")
    repeat = summarize(control1, control2)
    action = summarize(control2, after_action)
    reboot = summarize(control2, after_stock_reboot)
    if repeat["changed_bytes"]:
        status = "UNSTABLE_CONTROL_NO_CONCLUSION"
    elif reboot["changed_bytes"]:
        status = "BACKUP_DIFFERS_AFTER_STOCK_REBOOT"
    elif action["changed_bytes"]:
        status = "BACKUP_DIFFERS_AFTER_ACTION_ONLY"
    else:
        status = "NO_EXPORTED_CHANGE_OBSERVED"
    return {
        "status": status,
        "firmware_as_observed_by_operator": firmware,
        "repeat_control": repeat,
        "after_action": action,
        "after_stock_reboot": reboot,
        "scope": "X Acquire exports only; cannot prove absence of internal writes",
        "sd_boot_test_authorized": False,
    }


def read_backup(path):
    with path.open("rb") as fh:
        raw = fh.read(SIZE + 1)
    if len(raw) != SIZE:
        raise ValueError("unexpected X100F backup length")
    return raw


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--observed-version", required=True)
    for arg in ("control1", "control2", "after_action", "after_stock_reboot"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    paths = [args.control1, args.control2, args.after_action, args.after_stock_reboot]
    try:
        for i, path in enumerate(paths):
            if any(path.samefile(other) for other in paths[:i]):
                raise ValueError("provide four separately captured files")
        result = audit(*(read_backup(p) for p in paths), firmware=args.observed_version)
    except (OSError, ValueError) as err:
        parser.exit(2, f"Cannot compare backups: {err}\n")
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "NO_EXPORTED_CHANGE_OBSERVED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
