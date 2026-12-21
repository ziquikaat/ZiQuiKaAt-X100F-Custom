"""Read-only SD pair identification; no generation, copying, or execution.

Published X-T30 fingerprints are reference metadata, not X100F boot assets.
Only host content identity is tested; even a target match is not authorization.
"""
import argparse
import hashlib
import json
from pathlib import Path

NAMES = ("ffboot.bin", "ffinit.bin")
TARGET = ("X100F", "2.12")
PROFILES = (
    ("XT30-standard", "X-T30", "2.01",
     ((63664128, "3b5b42f71148d1fb01baf6a808daa02cb06e96a143a8914da49547bf798f25e2"),
      (40808, "0a8823e4e2e2ce9f9f75d46b0f96fc254caaea30170cb0ca7d85b20b03c4250d"))),
    ("XT30-fast", "X-T30", "2.01",
     ((29716480, "562a73fea51e1da7045bf6f9f728cd7bebb8decb94793dfd08ad5eaee751ab9f"),
      (40808, "dfcfa28f6248f8b616a38ca786d0342c93a5b3094510f00987fdcfa346a0994b"))),
)

def inspect(folder, profiles=PROFILES):
    result = {"target_model": TARGET[0], "target_version": TARGET[1],
              "pair_status": "unverified", "camera_execution_permitted": False,
              "sd_write_permitted": False, "flash_permitted": False}
    folder = Path(folder)
    children = list(folder.iterdir())
    if any(p.name.lower() == "fpupdate.dat" or
           (p.name.lower().startswith("fwup") and p.suffix.lower() == ".dat")
           for p in children):
        return {**result, "pair_status": "official_update_present"}
    files = []
    for name in NAMES:
        candidates = [p for p in children if p.name.lower() == name]
        if len(candidates) != 1 or candidates[0].name != name:
            return {**result, "pair_status": "missing_or_ambiguous_pair"}
        p = candidates[0]
        if p.is_symlink() or not p.is_file():
            return {**result, "pair_status": "not_regular_file"}
        files.append(p)
    allowed_sizes = [set(row[3][i][0] for row in profiles) for i in range(2)]
    observed = []
    for i, p in enumerate(files):
        size = p.stat().st_size
        if size not in allowed_sizes[i]:
            return {**result, "pair_status": "unknown_size"}
        with p.open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        if p.stat().st_size != size:
            return {**result, "pair_status": "changed_during_read"}
        observed.append((size, digest))
    hits = [[row[0] for row in profiles if row[3][i] == observed[i]] for i in range(2)]
    matches = [row for row in profiles if tuple(observed) == row[3]]
    if len(matches) == 1:
        name, model, version, _ = matches[0]
        return {**result, "pair_status": "foreign_model_or_version" if (model, version) != TARGET
                else "target_content_match_not_authorized", "identified_profile": name,
                "identified_model": model, "identified_version": version}
    return {**result, "pair_status": "mixed_profiles" if all(hits) and not matches
            else "unknown_or_ambiguous_hashes"}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    a = p.parse_args()
    try:
        print(json.dumps(inspect(a.folder), indent=2))
    except OSError as exc:
        p.exit(2, f"inspection refused: {exc}\n")

if __name__ == "__main__":
    main()
