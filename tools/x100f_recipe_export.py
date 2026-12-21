"""Read an X100F X Acquire backup into portable, offline recipes.

This module never connects to a camera, edits a DAT, or applies settings.
The export names are generated, and incomplete evidence stays unresolved.
A portable-complete recipe is NOT authorization or qualification to restore.
"""
import argparse
import json
from pathlib import Path

if __package__:
    from . import x100f_backup_inspect as inspector
    from .preset_vault import LIMIT, canonical, validate, write_new_file
else:
    import x100f_backup_inspect as inspector
    from preset_vault import LIMIT, canonical, validate, write_new_file

RECIPE_SCHEMA = "ziquikaat.x100f.recipe.v1"
IMAGE_FIELDS = ("film_simulation", "dynamic_range", "grain_effect",
                "highlight_tone", "shadow_tone", "color", "sharpness",
                "noise_reduction")


def convert_backup(data, *, start_id=1, category="X100F backup"):
    """Produce seven separate recipe snapshots, not seven camera writes."""
    if type(start_id) is not int or not 1 <= start_id <= LIMIT - 6:
        raise ValueError("start_id must leave room for all seven recipes")
    report = inspector.inspect(data)
    recipes = []
    for number, (slot, fields) in enumerate(report["slots"].items(), start_id):
        missing, inactive = [], []
        provenance = {}
        settings = {}
        for field in IMAGE_FIELDS:
            item = fields[field]
            if (field == "color" and item.get("active") is False
                    and fields["film_simulation"]["status"] == "mapped"):
                settings[field] = None
                inactive.append(field)
            elif item["status"] == "mapped":
                settings[field] = item["value"]
            else:
                settings[field] = None
                missing.append(field)
            provenance[field] = {"raw": item["raw"], "status": item["status"]}
        wb_item = fields["white_balance"]
        mode = wb_item["value"] if wb_item["status"] == "mapped" else None
        wb = {"mode": mode, "kelvin": None, "R": None, "B": None}
        provenance["white_balance"] = {"raw": wb_item["raw"], "status": wb_item["status"]}
        if mode is None:
            missing.append("white_balance.mode")
        kelvin = fields["kelvin_index"]
        provenance["kelvin_index"] = {"raw": kelvin["raw"], "status": kelvin["status"]}
        if mode == "KELVIN":
            if kelvin["status"] == "mapped":
                wb["kelvin"] = kelvin["value"]
            else:
                missing.append("white_balance.kelvin")
        elif mode is not None:
            inactive.append("white_balance.kelvin")
        for axis in ("R", "B"):
            item = report["shared_wb_shift"].get(mode, {}).get(axis)
            if item is not None:
                provenance["wb_shift_" + axis] = {"raw": item["raw"], "status": item["status"]}
            if item is not None and item["status"] == "mapped":
                wb[axis] = item["value"]
            else:
                missing.append("white_balance." + axis)
        settings.update({
            "schema": RECIPE_SCHEMA,
            "white_balance": wb,
            "source": {"model": report["model"], "slot": slot, "generated_name": True,
                       "backup_sha256": report["sha256"],
                       "firmware_evidence": report["firmware_evidence"],
                       "wb_source_scope": "shared_by_wb_mode",
                       "wb_shift_evidence": report["wb_shift_evidence"]},
            "field_provenance": provenance,
            "inactive_fields": inactive,
            "unresolved_fields": missing,
            "portable_complete": not missing,
            "camera_apply_authorized": False,
        })
        recipes.append({"id": number, "name": "X100F " + slot,
                        "category": category, "settings": settings})
    validate(recipes)
    return recipes


def export_file(source, output, *, start_id=1, category="X100F backup",
                require_complete=False):
    source, output = Path(source), Path(output)
    if output.suffix.lower() != ".json":
        raise ValueError("output must be a new JSON file, never a DAT")
    with source.open("rb") as stream:
        data = stream.read(inspector.SIZE + 1)
    recipes = convert_backup(data, start_id=start_id, category=category)
    incomplete = [recipe["name"] for recipe in recipes
                  if not recipe["settings"]["portable_complete"]]
    if require_complete and incomplete:
        raise ValueError("unresolved recipe fields in: " + ", ".join(incomplete))
    write_new_file(output, canonical(recipes) + b"\n")
    return {"recipes": len(recipes), "portable_complete": len(recipes) - len(incomplete),
            "incomplete": incomplete, "camera_apply_authorized": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="existing X Acquire DAT; read only")
    parser.add_argument("--out", required=True, type=Path, help="new JSON path")
    parser.add_argument("--start-id", type=int, default=1)
    parser.add_argument("--category", default="X100F backup")
    parser.add_argument("--require-complete", action="store_true")
    args = parser.parse_args()
    try:
        result = export_file(args.source, args.out, start_id=args.start_id,
                             category=args.category, require_complete=args.require_complete)
    except (OSError, ValueError, TypeError) as exc:
        parser.exit(1, f"recipe export: {exc}\n")
    print(json.dumps(result, indent=2, ensure_ascii=True))


if __name__ == "__main__":
    main()
