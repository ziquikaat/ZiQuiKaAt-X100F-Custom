"""Regression of V2 packer + real 107 records on host, synthetic 255 limit."""
import argparse
from copy import deepcopy
from pathlib import Path
import subprocess
import tempfile
import sys

import recipe_pack as v1
import recipe_pack_v2 as v2
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/"tools"))
from preset_vault import decode

def reject(r):
    try:v2.encode_record(r)
    except (ValueError,TypeError,KeyError):return
    raise AssertionError("invalid recipe accepted")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--zig",type=Path,required=True)
    args=p.parse_args()
    vault=ROOT/"local-vault"
    a,b=(vault/f"presets.{s}.json" for s in "ab")
    raw=a.read_bytes()
    assert raw==b.read_bytes()
    recipes=decode(raw)["recipes"]
    actual=vault/"host-extended-107.zqf"
    old=vault/"host-compatible.zqf"
    assert len(recipes)==107 and actual.read_bytes()==v2.pack(recipes)
    payload=actual.read_bytes()
    assert len(payload)==10288
    for i,r in enumerate(recipes):
        rec=payload[16+i*96:16+(i+1)*96]
        s=r["settings"];w=s["white_balance"]
        assert rec[0]==r["id"] and rec[1]==v1.FILMS.index(s["film_simulation"])
        assert rec[2]==v1.WB.index(w["mode"]) and rec[3]==v1.DR.index(s["dynamic_range"])
        assert rec[4]==v1.GRAIN.index(s["grain_effect"])
        assert tuple(rec[5:10])==(s["highlight_tone"]+8,s["shadow_tone"]+8,255 if s["color"] is None else s["color"]+8,s["sharpness"]+8,s["noise_reduction"]+8)
        assert (rec[10]-9,rec[11]-9)==(w["R"],w["B"])
        assert int.from_bytes(rec[12:14],"little")== (w["kelvin"] or 0)
        assert rec[15:15+rec[14]].decode()==r["name"]
    orig=deepcopy(recipes[0])
    synthetic=[]
    for i in range(1,256):
        r=deepcopy(orig);r["id"]=i;r["name"]=f"Boundary {i:03}"
        s=r["settings"];w=s["white_balance"]
        k=v2.KELVIN[(i-1)%31]
        # All temperatures + both signed endpoints in every alternating direction.
        red,blue=(-9,9) if i%2 else (9,-9)
        w.update(mode="KELVIN",kelvin=k,R=red,B=blue)
        s.update(manual_settings_complete=True,portable_complete=False,
                 unresolved_fields=[v2.R_REASON,v2.B_REASON]+([v2.K_REASON] if k!=5000 else []))
        synthetic.append(r)
    for field,bad in (("kelvin",6500),("kelvin",2501),("kelvin",5000.0),("R",10),("B",-10),("B",True)):
        r=deepcopy(synthetic[0]);r["settings"]["white_balance"][field]=bad;reject(r)
    for tag,val in (("unresolved_fields",["unsupported field"]),("camera_apply_authorized",True),
                    ("manual_settings_complete",False),("portable_complete",True),("highlight_tone",5)):
        r=deepcopy(synthetic[0]);r["settings"][tag]=val;reject(r)
    assert len(set(v2.KELVIN))==31
    print("PASS Python: exact 107/107 names and all 13 fields; invalid/mismarked values rejected",flush=True)
    with tempfile.TemporaryDirectory(prefix="zq-v2-qa-") as t:
        t=Path(t);fixture=t/"synthetic-255.zqf";fixture.write_bytes(v2.pack(synthetic))
        sources=[str(HERE/n) for n in ("recipe_core.c","recipe_apply.c","recipe_compact.c","recipe_picker.c","test_recipe_extended.c")]
        for profile,defines,argv in (
          ("v2-full",["-DZQ_EXTENDED_FORMAT=1"],[actual,fixture,old]),
          ("v2-direct",["-DZQ_EXTENDED_FORMAT=1","-DZQP_COMPACT_DIRECT"],[actual,fixture,old]),
          ("v1-cross",[],[old,actual])):
            exe=t/(profile+".exe")
            subprocess.run([str(args.zig.resolve()),"cc","-std=c99","-Wall","-Wextra","-Werror","-pedantic",
               "-UNDEBUG","-O0",*defines,*sources,"-o",str(exe)],check=True)
            print(profile,flush=True)
            subprocess.run([str(exe),*map(str,argv)],check=True)
    assert a.read_bytes()==raw==b.read_bytes()
    print("PASS original vault unchanged; no camera/storage writes")
if __name__=="__main__":main()
