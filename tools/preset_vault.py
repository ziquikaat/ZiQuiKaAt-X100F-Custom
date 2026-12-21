"""Offline preset library for the X100F host tools."""

import argparse
import hashlib
import json
import os
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

if os.name == "nt":
    import msvcrt
else:
    import fcntl

MODEL = "X100F"
SCHEMA = 2
LIMIT = 255
MAX_BYTES = 4 * 1024 * 1024
BASE_FIELDS = {"id", "name", "settings"}


class IncompatibleSnapshot(ValueError):
    """A checksummed snapshot belongs to a different model or schema."""


def canonical(obj):
    try:
        return json.dumps(
            obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode("utf-8")
    except RecursionError as exc:
        raise ValueError("JSON nesting is too deep") from exc


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON key: {key}")
        obj[key] = value
    return obj


def parse_json(raw):
    if len(raw) > MAX_BYTES:
        raise ValueError("JSON file too large")
    try:
        return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_object)
    except RecursionError as exc:
        raise ValueError("JSON nesting is too deep") from exc


def read_bounded(path):
    with path.open("rb") as stream:
        return stream.read(MAX_BYTES + 1)


def validate_label(value, field):
    if not isinstance(value, str) or not 1 <= len(value) <= 80 or not value.strip():
        raise ValueError(f"invalid {field}")


def validate(recipes, *, schema=SCHEMA):
    if not isinstance(recipes, list) or len(recipes) > LIMIT:
        raise ValueError("expected a list of up to 255 recipes")
    allowed = BASE_FIELDS | {"category"} if schema == SCHEMA else BASE_FIELDS
    ids = set()
    for recipe in recipes:
        if not isinstance(recipe, dict) or not BASE_FIELDS <= recipe.keys() <= allowed:
            raise ValueError("recipe requires id, name and settings with an optional category")
        recipe_id = recipe["id"]
        if type(recipe_id) is not int or not 1 <= recipe_id <= LIMIT or recipe_id in ids:
            raise ValueError("invalid or duplicate recipe id")
        ids.add(recipe_id)
        validate_label(recipe["name"], "name")
        if "category" in recipe:
            validate_label(recipe["category"], "category")
        if not isinstance(recipe["settings"], dict):
            raise ValueError("settings must be an object")
    if len(canonical(recipes)) > MAX_BYTES // 2:
        raise ValueError("recipe payload too large")


def envelope(generation, recipes, *, schema=SCHEMA):
    validate(recipes, schema=schema)
    if type(generation) is not int or generation < 1:
        raise ValueError("invalid generation")
    data = {"schema": schema, "model": MODEL, "generation": generation, "recipes": recipes}
    return canonical({"data": data, "sha256": hashlib.sha256(canonical(data)).hexdigest()})


def decode(raw):
    obj = parse_json(raw)
    if not isinstance(obj, dict) or obj.keys() != {"data", "sha256"}:
        raise ValueError("invalid snapshot envelope")
    data = obj["data"]
    if obj["sha256"] != hashlib.sha256(canonical(data)).hexdigest():
        raise ValueError("checksum mismatch")
    if not isinstance(data, dict):
        raise ValueError("invalid snapshot data")
    schema = data.get("schema")
    if data.get("model") != MODEL or type(schema) is not int or schema not in (1, SCHEMA):
        raise IncompatibleSnapshot("wrong snapshot model or unsupported schema")
    if data.keys() != {"schema", "model", "generation", "recipes"}:
        raise ValueError("invalid snapshot fields")
    if type(data["generation"]) is not int or data["generation"] < 1:
        raise ValueError("invalid snapshot generation")
    validate(data["recipes"], schema=schema)
    return data


def sync_directory(path):
    if os.name == "posix":
        directory = os.open(path, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)


def write_synced(stream, payload):
    stream.write(payload)
    stream.flush()
    os.fsync(stream.fileno())


def write_new_file(path, payload):
    stream = path.open("xb")
    try:
        with stream:
            write_synced(stream, payload)
    except OSError:
        path.unlink(missing_ok=True)
        raise
    sync_directory(path.parent)


class Vault:
    def __init__(self, root):
        self.root = Path(root)
        self.paths = [self.root / "presets.a.json", self.root / "presets.b.json"]

    @contextmanager
    def _writer(self):
        self.root.mkdir(parents=True, exist_ok=True)
        # The OS releases the lock on close or process exit. Keep the same lock file.
        with (self.root / ".presets.lock").open("a+b") as stream:
            try:
                if os.name == "nt":
                    stream.seek(0)
                    msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise OSError("cannot acquire the vault writer lock") from exc
            yield

    def inspect(self):
        valid, damaged = [], []
        for path in self.paths:
            try:
                raw = read_bounded(path)
            except FileNotFoundError:
                continue
            try:
                valid.append((decode(raw), path))
            except IncompatibleSnapshot:
                raise
            except (ValueError, TypeError):
                damaged.append(path)
        valid.sort(key=lambda entry: entry[0]["generation"], reverse=True)
        if len(valid) == 2 and valid[0][0]["generation"] == valid[1][0]["generation"]:
            if canonical(valid[0][0]["recipes"]) != canonical(valid[1][0]["recipes"]):
                raise ValueError("conflicting snapshots have the same generation")
        return valid, damaged

    def load(self):
        valid, damaged = self.inspect()
        if valid:
            return valid[0][0]
        if damaged:
            raise ValueError("no valid snapshot; preserve damaged files for recovery")
        return {"schema": SCHEMA, "model": MODEL, "generation": 0, "recipes": []}

    def status(self):
        valid, damaged = self.inspect()
        slots = {path.name: {"state": "missing"} for path in self.paths}
        for path in damaged:
            slots[path.name] = {"state": "damaged"}
        for data, path in valid:
            slots[path.name] = {"state": "valid", "generation": data["generation"]}
        if len(valid) == 2:
            state = "redundant"
        elif valid:
            state = "degraded"
        else:
            state = "unrecoverable" if damaged else "empty"
        return {"state": state, "slots": slots}

    def _publish(self, path, payload):
        fd, temp = tempfile.mkstemp(prefix=".preset-", dir=self.root)
        temporary = Path(temp)
        try:
            with os.fdopen(fd, "wb") as stream:
                write_synced(stream, payload)
            os.replace(temporary, path)
            sync_directory(self.root)
        finally:
            temporary.unlink(missing_ok=True)

    def _seed(self, payload):
        for path in self.paths:
            self._publish(path, payload)

    def save(self, recipes):
        with self._writer():
            valid, damaged = self.inspect()
            if not valid:
                if damaged:
                    raise ValueError("refuse to overwrite a vault with no valid snapshot")
                payload = envelope(1, recipes)
                self._seed(payload)
            else:
                latest, source = valid[0]
                target = next(path for path in self.paths if path != source)
                payload = envelope(latest["generation"] + 1, recipes)
                self._publish(target, payload)
            return decode(payload)

    def repair(self):
        with self._writer():
            valid, _ = self.inspect()
            if not valid:
                raise ValueError("repair needs one valid snapshot")
            latest, source = valid[0]
            if len(valid) == 1:
                target = next(path for path in self.paths if path != source)
                payload = envelope(latest["generation"], latest["recipes"], schema=latest["schema"])
                self._publish(target, payload)
            return self.status()

    def backup(self, path):
        data = self.load()
        if data["generation"] == 0:
            raise ValueError("backup needs a saved snapshot")
        write_new_file(path, envelope(data["generation"], data["recipes"]))
        return data

    def restore(self, path):
        data = decode(read_bounded(path))
        payload = envelope(data["generation"], data["recipes"])
        with self._writer():
            valid, damaged = self.inspect()
            if valid or damaged:
                raise ValueError("restore requires a fresh vault; preserve the old vault")
            self._seed(payload)
        return decode(payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, help="vault directory (required except for sd-plan)")
    commands = parser.add_subparsers(dest="action", required=True)
    listing = commands.add_parser("list")
    listing.add_argument("--category")
    commands.add_parser("status")
    commands.add_parser("repair")
    for action in ("import", "export", "backup", "restore"):
        commands.add_parser(action).add_argument("file", type=Path)
    sd = commands.add_parser("sd-plan", help="read-only C1?C7 plan; no camera or SD writes")
    sd.add_argument("volume", type=Path)
    sd.add_argument("--data-dir", default="ZQPRESET")
    sd.add_argument("--banks", type=int, nargs=7, required=True, metavar="ID",
                    help="recipe IDs in C1 through C7 order")
    sd.add_argument("--simulate-restart", action="store_true", help="test an in-memory receiver only")
    args = parser.parse_args()
    if args.action == "sd-plan":
        if args.root is not None:
            parser.error("--root is not used with sd-plan")
        try:
            # Retain direct Windows usage: python -B tools/preset_vault.py ...
            if __package__ in {None, ""}:
                sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
            from tools.bank_bridge import TARGET, make_plan, simulate_restart
            plan = make_plan(args.volume, args.data_dir, tuple(args.banks))
            info = {"mode":"host_read_only", "target_model":TARGET[0],
                    "target_firmware":TARGET[1], "source_slot":plan.selected,
                    "generation":plan.generation, "snapshot_status":plan.source_status,
                    "recipe_ids_c1_to_c7":plan.recipe_ids, "desired_bank":plan.active,
                    "requires_independent_wb":plan.independent_required,
                    "camera_write":False,"sd_write":False,"sd_boot_verified":False}
            if args.simulate_restart:
                info["simulation"] = simulate_restart(plan)
        except (OSError, ValueError, TypeError) as exc:
            parser.exit(1, f"sd-plan: {exc}\n")
        print(json.dumps(info, ensure_ascii=True, indent=2))
        if args.simulate_restart and not info["simulation"]["all_seven_banks_verified"]:
            parser.exit(1)
        return
    if args.root is None:
        parser.error("--root is required for this action")
    vault = Vault(args.root)
    try:
        if args.action == "import":
            data = vault.save(parse_json(read_bounded(args.file)))
        elif args.action == "backup":
            data = vault.backup(args.file)
        elif args.action == "restore":
            data = vault.restore(args.file)
        elif args.action == "status":
            data = vault.status()
        elif args.action == "repair":
            data = vault.repair()
        else:
            data = vault.load()
            if args.action == "export":
                write_new_file(args.file, canonical(data["recipes"]))
            elif args.category is not None:
                data["recipes"] = [
                    recipe for recipe in data["recipes"] if recipe.get("category") == args.category
                ]
    except (OSError, ValueError, TypeError) as exc:
        parser.exit(1, f"preset vault: {exc}\n")
    print(json.dumps(data, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
