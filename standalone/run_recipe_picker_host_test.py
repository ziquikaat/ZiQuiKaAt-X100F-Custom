"""Build and exercise the C picker with real packer output, no camera or SD."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from recipe_pack import pack

HERE = Path(__file__).resolve().parent

def recipe(ident, name=None, r=0, b=0, kelvin=None, film="Classic Chrome"):
    return {"id":ident, "name":name or f"Preset {ident:03}",
            "settings":{"schema":"ziquikaat.x100f.recipe.v1", "portable_complete":True,
                        "unresolved_fields":[], "camera_apply_authorized":False,
                        "film_simulation":film, "dynamic_range":100, "grain_effect":"OFF",
                        "highlight_tone":0, "shadow_tone":1, "color":2,
                        "sharpness":-1, "noise_reduction":-2,
                        "white_balance":{"mode":"KELVIN" if kelvin else "AUTO",
                                         "kelvin":kelvin,"R":r,"B":b}}}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    compilers=ap.add_mutually_exclusive_group()
    compilers.add_argument("--cc", help="host compiler (default: cl on Windows, cc elsewhere)")
    compilers.add_argument("--zig", type=Path, help="verified portable Zig executable for host C tests")
    ap.add_argument('--demo', action='store_true', help='interactive console simulation with synthetic recipes')
    ap.add_argument('--direct', action='store_true', help='test compact/direct-only profile (no C1-C7 save)')
    args=ap.parse_args()
    if args.direct and args.demo:ap.error("direct profile has no interactive host demo; use direct test suite")
    if args.zig is not None:
        compiler=args.zig.resolve()
        if not compiler.is_file():
            ap.error("verified Zig executable is missing")
        command=[str(compiler),"cc"]
        msvc=False
    else:
        cc=args.cc or ("cl" if os.name=="nt" else "cc")
        compiler=shutil.which(cc)
        if not compiler:
            ap.error(f"{cc} unavailable: run from the developer compiler shell")
        command=[compiler]
        msvc=Path(compiler).stem.lower() in {"cl","clang-cl"}
    with tempfile.TemporaryDirectory(prefix="zq-picker-fixture-") as tmp:
        root=Path(tmp)
        full=root/"synthetic-full.zqf"
        sparse=root/"synthetic-sparse.zqf"
        unknown=root/"synthetic-incompatible.zqf"
        full.write_bytes(pack([recipe(i) for i in range(255,0,-1)],255))
        sparse.write_bytes(pack([recipe(255,"Màu thăm phố 255",-4,4,5000,"Velvia"),
                                 recipe(3,r=1,b=-1),recipe(40,r=-2,b=3)],40))
        unknown.write_bytes(b"ZQF2"+bytes(12))
        for suite, names, fixtures in (
            ("recipe_picker",["recipe_core","recipe_apply","recipe_compact","recipe_picker"],[full,sparse,unknown]),
            ("recipe_runtime",["recipe_core","recipe_apply","recipe_runtime"],[]),
            ("recipe_core",["recipe_core"],[]),
            ("recipe_apply",["recipe_core","recipe_apply"],[]),
        ):
            if args.demo and suite!='recipe_picker':
                break
            exe=root/(suite+(".exe" if os.name=="nt" else ""))
            sources=[str(HERE/(n+".c")) for n in [*names,"test_"+suite]]
            flags=(["/nologo","/TC","/std:c11","/W4","/WX","/utf-8","/D_CRT_SECURE_NO_WARNINGS"]
                   if msvc else ["-std=c99","-Wall","-Wextra","-Werror","-pedantic"])
            # Older regression harnesses intentionally use shadowed fixture
            # variables; the new picker suite retains all strict MSVC warnings.
            if msvc and suite in {"recipe_core","recipe_apply"}:
                flags.append("/wd4459")
            if args.direct and suite=="recipe_picker":
                flags.append("/DZQP_COMPACT_DIRECT" if msvc else "-DZQP_COMPACT_DIRECT")
            dest=[f"/Fe:{exe}"] if msvc else ["-o",str(exe)]
            subprocess.run([*command,*flags,*sources,*dest],cwd=root,check=True)
            extra=['--interactive'] if args.demo else []
            subprocess.run([str(exe),*map(str,fixtures),*extra],cwd=root,check=True)
    return 0

if __name__=="__main__":
    raise SystemExit(main())
