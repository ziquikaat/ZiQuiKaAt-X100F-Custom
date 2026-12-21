"""Host-only ZQF2 encoder. No camera/SD transport or native firmware layout."""
from copy import deepcopy
import struct
import zlib
from pathlib import Path
import argparse
import hashlib
import json
import sys

try:
    from . import recipe_pack as v1
except ImportError:
    import recipe_pack as v1

KELVIN=(10000,9100,8300,7700,7100,6700,6300,5900,5600,5300,5000,
        4800,4500,4300,4200,4000,3800,3700,3600,3400,3300,3200,3100,
        3000,2950,2850,2800,2700,2650,2550,2500)
K_REASON="white_balance.kelvin: current ZQF1 packer only 5000 K"
R_REASON="white_balance.R: current ZQF1 packer limited to +/-6"
B_REASON="white_balance.B: current ZQF1 packer limited to +/-6"

def encode_record(recipe):
    s=recipe["settings"]
    w=s["white_balance"]
    mode=v1.exact_index(v1.WB,w["mode"])
    k=w["kelvin"]
    if mode==8:
        if type(k) is not int or k not in KELVIN:
            raise ValueError("unsupported discrete Kelvin")
    elif k is not None:
        raise ValueError("unexpected inactive Kelvin")
    r,b=w["R"],w["B"]
    if any(type(v) is not int or not -9<=v<=9 for v in (r,b)):
        raise ValueError("WB shift outside -9..+9")
    reasons=[]
    if mode==8 and k!=5000:reasons.append(K_REASON)
    if abs(r)>6:reasons.append(R_REASON)
    if abs(b)>6:reasons.append(B_REASON)
    unresolved=s.get("unresolved_fields")
    if not isinstance(unresolved,list) or any(type(x) is not str for x in unresolved) or sorted(unresolved)!=sorted(reasons):
        raise ValueError("unresolved fields not limited to exact V1 constraints")
    if s.get("camera_apply_authorized") is not False or s.get("schema")!="ziquikaat.x100f.recipe.v1":
        raise ValueError("not a strict host recipe")
    if reasons:
        if s.get("portable_complete") is not False or s.get("manual_settings_complete") is not True:
            raise ValueError("staged recipe not fully specified")
    elif s.get("portable_complete") is not True:
        raise ValueError("incomplete recipe")
    # Reuse the unchanged V1 validator for every unrelated field. Temporary
    # copy only: no mutation of recipe, source or its authorization metadata.
    temp=deepcopy(recipe)
    ts=temp["settings"]
    ts.update(portable_complete=True,unresolved_fields=[])
    ts["white_balance"].update(R=0,B=0,kelvin=5000 if mode==8 else None)
    out=bytearray(v1.encode_record(temp))
    out[10:12]=bytes((r+9,b+9))
    struct.pack_into("<H",out,12,k or 0)
    return bytes(out)

def pack(recipes,active=0):
    if not isinstance(recipes,list) or len(recipes)>v1.LIMIT:
        raise ValueError("255 recipe limit")
    records=[encode_record(r) for r in recipes]
    ids={r[0] for r in records}
    if len(ids)!=len(records) or type(active) is not int or (active!=0 and active not in ids):
        raise ValueError("duplicate ID or invalid desired recipe")
    head=struct.pack("<4sIHBB",b"ZQF2",1,len(records),active,0)
    payload=b"".join(records)
    return head+struct.pack("<I",zlib.crc32(head+payload))+payload

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vault",type=Path,required=True)
    args=parser.parse_args()
    # Accept only matching checksum-valid redundant snapshots, not a damaged
    # or ambiguous vault. Output is a fresh file in the project vault.
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
    from preset_vault import decode
    a=args.vault/"presets.a.json"
    b=args.vault/"presets.b.json"
    aa,bb=a.read_bytes(),b.read_bytes()
    if aa!=bb:raise ValueError("vault snapshot mismatch")
    data=decode(aa)
    recipes=data["recipes"]
    blob=pack(recipes)
    out=args.vault/f"host-extended-{len(recipes)}.zqf"
    with out.open("xb") as f:f.write(blob)
    if out.read_bytes()!=blob or a.read_bytes()!=aa or b.read_bytes()!=bb:
        raise ValueError("readback/source mismatch")
    print(json.dumps(dict(recipes=len(recipes),bytes=len(blob),sha256=hashlib.sha256(blob).hexdigest(),
        output=str(out),camera_apply_authorized=False)))
if __name__=="__main__":main()
