"""Read-only host audit of a FujiOS ZQF1 data folder alongside DCIM.

Pass a mounted volume root or local fixture plus an existing one-level data
folder. No camera protocol, formatting, repair, writing, SD boot or apply.
JSON reports no photo names, hashes, preset names or values.
"""
import argparse
import enum
import json
import os
from pathlib import Path
import re
import stat
import struct
import zlib

MAX_SIZE = 16 + 255 * 96
SLOTS = ("recipe-a.zqf", "recipe-b.zqf")
COMPONENT = re.compile(r"[A-Za-z0-9_-]{1,32}\Z")
DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])\Z", re.I)
REPARSE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)

class State(enum.Enum):
    MISSING = "missing"
    VALID = "valid"
    INVALID = "invalid"
    INCOMPATIBLE = "incompatible"
    IO = "io_or_unsafe_path"

def reparse(st):
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & REPARSE)

def dir_stat(p):
    st = p.lstat()
    if reparse(st) or not stat.S_ISDIR(st.st_mode):
        raise ValueError("a directory is not direct and regular")
    return st

def directory_chain(path):
    if ".." in path.parts:
        raise ValueError("parent traversal not permitted")
    path = path.absolute()
    for node in [*reversed(path.parents), path]:
        dir_stat(node)
    return path

def check_blob(blob):
    if 16 <= len(blob) <= MAX_SIZE and blob[:3] == b"ZQF" and blob[3:4] != b"1":
        return State.INCOMPATIBLE, {}
    if not 16 <= len(blob) <= MAX_SIZE:
        return State.INVALID, {}
    magic, gen, count, active, reserved, crc = struct.unpack_from("<4sIHBBI", blob)
    if (magic != b"ZQF1" or not gen or count > 255 or reserved or
            len(blob) != 16 + 96 * count or zlib.crc32(blob[:12]+blob[16:]) != crc):
        return State.INVALID, {}
    ids = set()
    for i in range(count):
        r = blob[16+i*96:16+(i+1)*96]
        ident, film, wb, dr, grain, hl, sh, co, sharp, nr, red, blue = r[:12]
        kelvin = struct.unpack_from("<H", r, 12)[0]
        n = r[14]
        if (not ident or ident in ids or film > 14 or wb > 8 or dr > 3 or grain > 2 or
                not 6 <= hl <= 12 or not 6 <= sh <= 12 or
                not (co == 255 if film >= 6 else 4 <= co <= 12) or
                not 4 <= sharp <= 12 or not 4 <= nr <= 12 or
                not 2 <= red <= 14 or not 2 <= blue <= 14 or
                kelvin != (5000 if wb == 8 else 0) or
                not 1 <= n <= 80 or any(r[15+n:]) or
                not any(b != 32 for b in r[15:15+n])):
            return State.INVALID, {}
        try:
            name = r[15:15+n].decode("utf-8", "strict")
        except UnicodeError:
            return State.INVALID, {}
        if any(ord(ch) < 32 or 127 <= ord(ch) <= 159 for ch in name):
            return State.INVALID, {}
        ids.add(ident)
    if active and active not in ids:
        return State.INVALID, {}
    return State.VALID, {"generation":gen, "records":count, "has_desired":bool(active)}

def slot(path):
    def result(state):
        return {"status":state.value}, b""
    try:
        first = path.lstat()
    except FileNotFoundError:
        return result(State.MISSING)
    except OSError:
        return result(State.IO)
    if reparse(first) or not stat.S_ISREG(first.st_mode) or first.st_nlink != 1:
        return result(State.IO)
    if first.st_size > MAX_SIZE:
        return result(State.INVALID)
    fd = None
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
                     | getattr(os, "O_NONBLOCK", 0))
        with os.fdopen(fd,"rb") as f:
            fd = None
            opened = os.fstat(f.fileno())
            if not stat.S_ISREG(opened.st_mode) or not os.path.samestat(first, opened):
                return result(State.IO)
            blob = f.read(MAX_SIZE+1)
            f.seek(0)
            if f.read(MAX_SIZE+1) != blob:
                return result(State.IO)
            end = os.fstat(f.fileno())
        now = path.lstat()
        def shared_stamp(s):
            return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_nlink)
        # On Windows path and descriptor ctime can have different semantics.
        # Compare ctime within each API, and common fields across APIs.
        if (reparse(now) or not shared_stamp(first)==shared_stamp(opened)==shared_stamp(end)==shared_stamp(now)
                or first.st_ctime_ns != now.st_ctime_ns or opened.st_ctime_ns != end.st_ctime_ns):
            return result(State.IO)
    except OSError:
        return result(State.IO)
    finally:
        if fd is not None:
            os.close(fd)
    state, fields = check_blob(blob)
    return {"status":state.value, **fields}, blob if state is State.VALID else b""

def keymap(path):
    keys = {}
    for p in path.iterdir():
        k = p.name.casefold()
        if k in keys:
            raise ValueError("case-insensitive path collision")
        keys[k] = p
    return keys

def is_firmware_like(name):
    name = name.casefold()
    return (name in {"ffboot.bin", "ffinit.bin", "fpupdate.dat"} or
            name.startswith("fwup") and name.endswith(".dat") or
            Path(name).suffix in {".bin", ".elf", ".exe", ".dll", ".img", ".efi", ".py", ".ps1", ".bat", ".cmd"})

def snapshot(volume, folder):
    if not COMPONENT.fullmatch(folder) or folder.casefold()=="dcim" or DEVICE.fullmatch(folder):
        raise ValueError("data folder must be one plain name separate from DCIM")
    root = directory_chain(Path(volume))
    children = keymap(root)
    report = {"mode":"read_only_host_audit", "sd_boot_verified":False, "camera_apply_verified":False,
              "filesystem_kind":"not_verified", "dcim":"absent",
              "root_firmware_or_executable_names":sum(is_firmware_like(k) for k in children)}
    if "dcim" in children:
        dir_stat(children["dcim"])
        report["dcim"] = "separate_directory_not_traversed"
    folder_path = children.get(folder.casefold(), root / folder)
    if folder.casefold() not in children:
        empty = {"status":State.MISSING.value}
        return {**report, "status":"data_directory_absent", "slots":dict.fromkeys(SLOTS,empty)}, b""
    before = dir_stat(folder_path)
    entries = keymap(folder_path)
    unexpected = set(entries) - set(SLOTS)
    report["unexpected_data_entries"] = len(unexpected)
    a, ab = slot(entries.get(SLOTS[0],folder_path / SLOTS[0]))
    b, bb = slot(entries.get(SLOTS[1],folder_path / SLOTS[1]))
    after = dir_stat(folder_path)
    if not os.path.samestat(before, after) or before.st_mtime_ns != after.st_mtime_ns:
        raise ValueError("data directory changed during read")
    report["slots"] = dict(zip(SLOTS,(a,b)))
    states = {a["status"], b["status"]}
    if unexpected or report["root_firmware_or_executable_names"] or report["dcim"]=="absent":
        return {**report, "status":"layout_needs_review"}, b""
    if State.IO.value in states:
        return {**report,"status":"unreadable_or_unsafe"}, b""
    if State.INCOMPATIBLE.value in states:
        return {**report,"status":"incompatible"}, b""
    if not (ab or bb):
        return {**report,"status":"empty" if states=={State.MISSING.value} else "no_valid_snapshot"}, b""
    if ab and bb and a["generation"] == b["generation"] and ab != bb:
        return {**report,"status":"generation_conflict"}, b""
    def gen(report):
        return report.get("generation",0)
    i = int(gen(b) > gen(a))
    return {**report, "status":"paired" if ab and bb else "single_valid_snapshot",
            "selected":SLOTS[i], "generation":(a,b)[i]["generation"],
            "integrity":"CRC32 and host structure; not authentication"}, (ab, bb)[i]


def audit(volume, folder):
    return snapshot(volume, folder)[0]

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("volume", type=Path)
    p.add_argument("--data-dir", required=True)
    args = p.parse_args(argv)
    try:
        report = audit(args.volume, args.data_dir)
    except (OSError, ValueError) as e:
        report = {"mode":"read_only_host_audit", "status":"input_or_path_refused",
                  "error_kind": type(e).__name__, "sd_boot_verified":False,
                  "camera_apply_verified":False}
        print(json.dumps(report,indent=2))
        return 2
    print(json.dumps(report,indent=2))
    return 0 if report["status"]=="paired" else 1

if __name__=="__main__":
    raise SystemExit(main())
