"""Original ZQF2 scene contract tests against the real library on MSI host."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent
UNITS=("recipe_core","recipe_apply","recipe_compact","recipe_picker","recipe_scene","x100f_recipe_ram","test_recipe_scene")
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--zig",type=Path,required=True)
    a=p.parse_args()
    library=HERE.parent/"local-vault/host-extended-107.zqf"
    before=library.read_bytes()
    if len(before)!=10288 or hashlib.sha256(before).hexdigest()!="3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028":
        raise ValueError("unexpected source library")
    with tempfile.TemporaryDirectory(prefix="zq-scene-host-") as tmp:
        d=Path(tmp)
        for name,flags in (("full",[]),("direct",["-DZQP_COMPACT_DIRECT"])):
            exe=d/(name+".exe")
            subprocess.run([str(a.zig.resolve()),"cc","-std=c99","-Wall","-Wextra","-Werror","-pedantic",
                "-UNDEBUG","-O0","-DZQ_EXTENDED_FORMAT=1",*flags,*[str(HERE/(n+".c")) for n in UNITS],"-o",str(exe)],check=True)
            print(name,flush=True);subprocess.run([str(exe),str(library)],check=True)
    if library.read_bytes()!=before:raise RuntimeError("library modified")
if __name__=="__main__":main()
