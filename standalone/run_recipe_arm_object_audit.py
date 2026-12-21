"""Compile only original FujiOS C units to ARM relocatable objects.
No firmware input, link, boot image, device I/O or installation.
The size/stack report excludes runtime helper libraries and native adapters.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess

HERE = Path(__file__).resolve().parent
UNITS = ("recipe_core", "recipe_apply", "recipe_compact", "recipe_picker")
FLAGS = ("-target", "arm-freestanding-eabi", "-mcpu=cortex_a7", "-marm",
         "-mfloat-abi=soft", "-std=c11", "-Oz", "-Wall", "-Wextra", "-Werror",
         "-ffreestanding", "-fno-builtin", "-ffunction-sections",
         "-fdata-sections", "-fstack-size-section")

def string(b, offset):
    return b[offset:b.index(0, offset)].decode("ascii", "replace")

def inspect(path):
    b = path.read_bytes()
    if b[:6] != b"\x7fELF\x01\x01":
        raise ValueError("expected little-endian ELF32")
    h = struct.unpack_from("<HHIIIIIHHHHHH", b, 16)
    if h[:2] != (1, 40):
        raise ValueError("expected relocatable ARM object")
    off, ent, num, strings = h[5], h[10], h[11], h[12]
    sh = [struct.unpack_from("<10I", b, off + i * ent) for i in range(num)]
    def data(i):
        x=sh[i]
        return b[x[4]:x[4]+x[5]]
    names = [string(data(strings), x[0]) for x in sh]
    symtabs = {}
    for i, x in enumerate(sh):
        if x[1] == 2:
            ss = data(x[6])
            symtabs[i] = [(string(ss, n), v, z, info, ndx)
                          for n,v,z,info,other,ndx in struct.iter_unpack("<IIIBBH",data(i))]
    syms = [s for st in symtabs.values() for s in st]
    frames = {}
    for i, name in enumerate(names):
        if name != ".stack_sizes":
            continue
        rel = next((j for j,x in enumerate(sh) if x[1] == 9 and x[7] == i), None)
        if rel is None:
            continue
        reloc = {offset:symtabs[sh[rel][6]][info>>8]
                 for offset,info in struct.iter_unpack("<II",data(rel))}
        a, pos = data(i), 0
        while pos < len(a):
            sym = reloc.get(pos)
            pos += 4
            size, shift = 0, 0
            while True:
                v = a[pos]
                pos += 1
                size |= (v&127)<<shift
                shift += 7
                if not v&128:
                    break
            key = (sym[0] or names[sym[4]]) if sym else "unknown"
            frames[key] = size
    return {
        "elf": "ARM ELF32 relocatable",
        "text": sum(x[5] for x in sh if x[2]&4),
        "alloc_nonexec": sum(x[5] for x in sh if x[2]&2 and not x[2]&4),
        "undefined": sorted({s[0] for s in syms if s[4]==0 and s[0]}),
        "size_symbols": {s[0]:s[2] for s in syms if s[0].startswith("zq_size_")},
        "stack_frames": frames,
        "object_sha256": hashlib.sha256(b).hexdigest(),
    }

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--zig", required=True, type=Path, help="verified portable Zig executable")
    ap.add_argument("--out", required=True, type=Path, help="new host scratch directory, never an SD card")
    args = ap.parse_args()
    zig, out = args.zig.resolve(), args.out.resolve()
    if not zig.is_file():
        ap.error("Zig executable not found")
    out.mkdir(parents=True, exist_ok=False)
    probe = out / "size_probe.c"
    probe.write_text('#include "recipe_picker.h"\n' +
        ''.join(f'const unsigned char zq_size_{name}[sizeof({ctype})] = {{0}};\n'
            for name,ctype in (("compact","zq_compact"),("picker","zqp_picker"),
                               ("screen","zqp_screen"),("workspace","zq_workspace"))),encoding="ascii")
    version = subprocess.check_output([str(zig),"version"],text=True).strip()
    report = {}
    for unit in (*UNITS,"size_probe"):
        src = probe if unit == "size_probe" else HERE / f"{unit}.c"
        obj = out / f"{unit}.o"
        subprocess.run([str(zig),"cc",*FLAGS,"-I",str(HERE),"-c",str(src),"-o",str(obj)],
                       cwd=out,check=True)
        report[unit] = inspect(obj)
        report[unit]["source_sha256"] = hashlib.sha256(src.read_bytes()).hexdigest()
    r = {"hardware":"NOT_RUN","link":"NOT_RUN","boot_image":False,"zig_version":version,
         "flags":FLAGS,"units":report}
    (out/"arm-object-report.json").write_text(json.dumps(r,indent=2),encoding="utf-8")
    print(json.dumps(r,indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
