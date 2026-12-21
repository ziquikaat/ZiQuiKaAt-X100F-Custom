"""Read-only X100F X Acquire settings-backup inspector and byte differ.

Numeric layout facts (header checks, slot anchor/stride, field offsets and
value codes) are re-encoded from the pinned Fujimod inspector
`crates/fuji-ptp/src/backup/legacy.rs` + `backup.rs`, revision
d2310b0f505337023f3e41883c2ecd9c15c56337 (GPL-2.0-only), which in turn
documents grawji 7cd98fe46b48ee0112b784b12019fbfd78a77838 (GPL-3.0) as its
layout source. The published sample records no firmware version, so a file
matching this layout is not firmware qualification.

X100F 2.11 differential evidence on 2026-12-16 establishes shared
WB-shift bytes for all nine standard WB modes (not per custom bank).
Measured custom WB1/2/3, raw values outside the observed span, slot names
and a whole-file checksum rule are unqualified. Only Kelvin index 10 =
5000 K is established; grain WEAK/STRONG carries no size; tones are
whole steps. Unknown raw codes stay unknown. The opaque body-identity
header range is never printed; a diff only counts changed bytes there.
This tool never writes a backup, connects to a camera, or restores.
"""

import argparse
import hashlib
import json
import struct
from pathlib import Path

SIZE = 5660
MAGIC = b"FUJIFILMX-BACKUP"
ANCHOR = 3909
STRIDE = 256
IDENTITY = range(0x34, 0x54)
SOURCE = ("pinned Fujimod d2310b0f505337023f3e41883c2ecd9c15c56337 "
          "crates/fuji-ptp/src/backup/legacy.rs (GPL-2.0-only); layout "
          "source grawji 7cd98fe46b48ee0112b784b12019fbfd78a77838")
# field -> offset relative to the slot anchor
FIELDS = {"film_simulation": 0, "white_balance": -33, "kelvin_index": -32,
          "noise_reduction": -7, "dynamic_range": 3, "color": 7,
          "sharpness": 9, "highlight_tone": 10, "shadow_tone": 11,
          "grain_effect": 12}
FILM = {0: "PROVIA", 1: "Astia", 3: "Velvia", 5: "Sepia", 7: "Monochrome",
        8: "Monochrome+R", 9: "Monochrome+Ye", 10: "Monochrome+G",
        11: "PRO Neg. Std", 12: "PRO Neg. Hi", 13: "Classic Chrome",
        14: "ACROS", 15: "ACROS+R", 16: "ACROS+Ye", 17: "ACROS+G"}
WB = {0: "AUTO", 1: "DAYLIGHT", 2: "SHADE", 3: "FLUORESCENT_1",
      4: "FLUORESCENT_2", 5: "FLUORESCENT_3", 6: "INCANDESCENT",
      7: "UNDERWATER", 8: "KELVIN"}
# Zero-based file offsets confirmed by owner-operated differential
# backups on JUNSU and MSI. These are shared WB-type records, not slot fields.
WB_SHIFT_AXES = {"AUTO": {"R": 408, "B": 409},
                 "KELVIN": {"R": 416, "B": 417},
                 "DAYLIGHT": {"R": 418, "B": 419},
                 "SHADE": {"R": 420, "B": 421},
                 "FLUORESCENT_1": {"R": 422, "B": 423},
                 "FLUORESCENT_2": {"R": 424, "B": 425},
                 "FLUORESCENT_3": {"R": 426, "B": 427},
                 "INCANDESCENT": {"R": 428, "B": 429},
                 "UNDERWATER": {"R": 430, "B": 431}}
WB_SHIFT_EVIDENCE = "docs/evidence/xacquire-backup/2026-12-16-wb-shift-confirm-2338-msi.json"
COLOR = {0: 0, 3: 4, 4: 3, 5: 2, 6: 1, 8: -1, 7: -2, 9: -3, 10: -4}
MONO_FILMS = {5, 7, 8, 9, 10, 14, 15, 16, 17}


def decode(field, raw):
    """Return (value, status); status is mapped/raw_index/unknown."""
    if field == "film_simulation":
        return (FILM[raw], "mapped") if raw in FILM else (None, "unknown")
    if field == "white_balance":
        return (WB[raw], "mapped") if raw in WB else (None, "unknown")
    if field == "kelvin_index":
        # Only index 10 = 5000 K is established by the layout source.
        return (5000, "mapped") if raw == 10 else (raw, "raw_index")
    if field == "noise_reduction":
        return (raw - 4, "mapped") if raw <= 8 else (None, "unknown")
    if field == "dynamic_range":
        v = {0: "AUTO", 1: 100, 2: 200, 3: 400}.get(raw)
        return (v, "mapped") if v is not None else (None, "unknown")
    if field == "color":
        return (COLOR[raw], "mapped") if raw in COLOR else (None, "unknown")
    if field == "sharpness":
        return (4 - raw, "mapped") if raw <= 8 else (None, "unknown")
    if field in ("highlight_tone", "shadow_tone"):
        return (4 - raw, "mapped") if raw <= 6 else (None, "unknown")
    if field == "grain_effect":
        v = {0: "STRONG (size unspecified)", 1: "WEAK (size unspecified)",
             2: "OFF"}.get(raw)
        return (v, "mapped") if v else (None, "unknown")
    raise KeyError(field)


def parse(data):
    if len(data) < 0xA8 or data[:16] != MAGIC or data[16:20] != b"0100":
        raise ValueError("unsupported settings file header")
    word = lambda at: struct.unpack_from("<I", data, at)[0]
    if word(0x98) != 0xA8 or word(0xA0) + 0xA8 != len(data):
        raise ValueError("settings payload bounds mismatch")
    model = data[0x14:0x34].split(b"\0")[0].decode("ascii", "strict").strip()
    if (model, len(data)) != ("X100F", SIZE):
        raise ValueError("not the documented X100F 5660-byte sample layout")
    return model


def decode_wb_shift(raw):
    # The combined real observations span raw 3..15. Do not fabricate a
    # supported camera range outside that observed span.
    return (9 - raw, "mapped") if 3 <= raw <= 15 else (None, "unverified_raw")


def inspect_shared_wb_shift(data):
    result = {}
    for mode, axes in WB_SHIFT_AXES.items():
        result[mode] = {}
        for axis, offset in axes.items():
            raw = data[offset]
            value, status = decode_wb_shift(raw)
            result[mode][axis] = {"offset": offset, "raw": raw,
                                  "value": value, "status": status}
    return result


def inspect(data):
    model = parse(data)
    slots = {}
    for n in range(1, 8):
        anchor = ANCHOR + (n - 1) * STRIDE
        fields = {}
        for field, rel in FIELDS.items():
            offset, raw = anchor + rel, data[anchor + rel]
            value, status = decode(field, raw)
            fields[field] = {"offset": offset, "raw": raw, "value": value,
                             "status": status}
        fields["kelvin_index"]["active"] = fields["white_balance"]["raw"] == 8
        fields["color"]["active"] = (
            fields["film_simulation"]["raw"] not in MONO_FILMS
            and fields["film_simulation"]["status"] == "mapped")
        slots[f"C{n}"] = fields
    return {"model": model, "size": len(data),
            "sha256": hashlib.sha256(data).hexdigest(), "source": SOURCE,
            "firmware_evidence": "unrecorded in layout source; not in file checks",
            "unmapped": ["wb_shift_custom_measurement_modes", "wb_shift_outside_observed_span",
                         "slot_name", "whole_file_checksum"],
            "wb_shift_scope": "shared_by_wb_mode_not_custom_slot",
            "wb_shift_evidence": WB_SHIFT_EVIDENCE,
            "shared_wb_shift": inspect_shared_wb_shift(data),
            "slots": slots}


def diff(before, after):
    parse(before); parse(after)
    mapped = {}
    for n in range(1, 8):
        anchor = ANCHOR + (n - 1) * STRIDE
        for field, rel in FIELDS.items():
            mapped[anchor + rel] = (f"C{n}", field)
    wb_offsets = {offset: (mode, axis)
                  for mode, axes in WB_SHIFT_AXES.items()
                  for axis, offset in axes.items()}
    changes, wb_changes, identity_changed = [], [], 0
    for offset, (a, b) in enumerate(zip(before, after)):
        if a == b:
            continue
        if offset in IDENTITY:  # never print body identity bytes
            identity_changed += 1
            continue
        if offset in wb_offsets:
            mode, axis = wb_offsets[offset]
            av, ast = decode_wb_shift(a)
            bv, bst = decode_wb_shift(b)
            wb_changes.append({"offset": offset, "before": a, "after": b,
                               "wb_mode": mode, "axis": axis,
                               "before_shift": av, "after_shift": bv,
                               "before_status": ast, "after_status": bst})
            continue
        slot, field = mapped.get(offset, (None, None))
        changes.append({"offset": offset, "before": a, "after": b,
                        "slot": slot, "mapped_field": field})
    return {"changed_bytes": len(changes) + len(wb_changes) + identity_changed,
            "identity_range_changed_bytes": identity_changed,
            "mapped_changes": [c for c in changes if c["mapped_field"]],
            "shared_wb_shift_changes": wb_changes,
            "unmapped_changes": [c for c in changes if not c["mapped_field"]]}


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("inspect"); i.add_argument("file")
    i.add_argument("--out", help="new JSON report path; never overwritten")
    d = sub.add_parser("diff"); d.add_argument("before"); d.add_argument("after")
    d.add_argument("--out", help="new JSON report path; never overwritten")
    args = p.parse_args()
    if args.cmd == "inspect":
        result = inspect(Path(args.file).read_bytes())
    else:
        result = diff(Path(args.before).read_bytes(), Path(args.after).read_bytes())
    text = json.dumps(result, indent=2, ensure_ascii=False)
    if args.out:
        with open(args.out, "x", encoding="utf-8") as fh:
            fh.write(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
