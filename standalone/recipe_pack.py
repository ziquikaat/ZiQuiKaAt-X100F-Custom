"""Pack only known portable X100F recipes into the *private* ZQF1 format.
Not a Fujifilm settings file. No device connection or camera apply.
"""
import argparse
import json
import struct
import zlib
from pathlib import Path

FILMS = ("PROVIA", "Astia", "Velvia", "PRO Neg. Std", "PRO Neg. Hi",
         "Classic Chrome", "Sepia", "Monochrome", "Monochrome+R",
         "Monochrome+Ye", "Monochrome+G", "ACROS", "ACROS+R",
         "ACROS+Ye", "ACROS+G")
WB = ("AUTO", "DAYLIGHT", "SHADE", "FLUORESCENT_1", "FLUORESCENT_2",
      "FLUORESCENT_3", "INCANDESCENT", "UNDERWATER", "KELVIN")
DR = ("AUTO", 100, 200, 400)
GRAIN = ("OFF", "WEAK (size unspecified)", "STRONG (size unspecified)")
HEADER, RECORD, LIMIT = 16, 96, 255

def exact_index(seq, value):
    for i, v in enumerate(seq):
        if type(value) is type(v) and value == v:
            return i
    raise ValueError("unknown enum")

def biased(v, low, high):
    if type(v) is not int or not low <= v <= high:
        raise ValueError("unqualified numerical value")
    return v + 8

def encode_record(recipe):
    ident, name, s = recipe["id"], recipe["name"], recipe["settings"]
    if type(ident) is not int or not 1 <= ident <= LIMIT:
        raise ValueError("invalid recipe ID")
    if not isinstance(name, str) or not name.strip() or any(ord(c)<32 or 127<=ord(c)<=159 for c in name):
        raise ValueError("invalid recipe name")
    name = name.encode("utf-8")
    if not 1 <= len(name) <= 80:
        raise ValueError("name exceeds 80 UTF-8 bytes")
    if (s.get("schema") != "ziquikaat.x100f.recipe.v1" or
        s.get("portable_complete") is not True or s.get("unresolved_fields") != [] or
        s.get("camera_apply_authorized") is not False):
        raise ValueError("not a strict portable recipe")
    film = exact_index(FILMS, s["film_simulation"])
    w = s["white_balance"]
    mode = exact_index(WB, w["mode"])
    kelvin = w["kelvin"]
    if mode == 8:
        if type(kelvin) is not int or kelvin != 5000:
            raise ValueError("Kelvin not qualified")
    elif kelvin is not None:
        raise ValueError("unexpected inactive Kelvin value")
    color = s["color"]
    if film >= 6:
        if color is not None:
            raise ValueError("color active on monochrome recipe")
        color = 255
    else:
        color = biased(color,-4,4)
    r=bytearray(RECORD)
    r[:12]=bytes((ident,film,mode,exact_index(DR,s["dynamic_range"]),
                  exact_index(GRAIN,s["grain_effect"]),
                  biased(s["highlight_tone"],-2,4),biased(s["shadow_tone"],-2,4),
                  color,biased(s["sharpness"],-4,4),biased(s["noise_reduction"],-4,4),
                  biased(w["R"],-6,6),biased(w["B"],-6,6)))
    struct.pack_into("<H",r,12,kelvin or 0)
    r[14]=len(name)
    r[15:15+len(name)]=name
    return bytes(r)

def pack(recipes, active=0):
    if not isinstance(recipes,list) or len(recipes)>LIMIT:
        raise ValueError("255 recipe limit")
    records=[encode_record(r) for r in recipes]
    ids={r[0] for r in records}
    if len(ids)!=len(records) or type(active) is not int or (active!=0 and active not in ids):
        raise ValueError("duplicate ID or invalid desired recipe")
    head=struct.pack("<4sIHBB",b"ZQF1",1,len(records),active,0)
    payload=b"".join(records)
    return head+struct.pack("<I",zlib.crc32(head+payload))+payload

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--active",type=int,default=0)
    a=p.parse_args()
    if a.out.suffix.lower()!=".zqf":
        p.error("output must be a new .zqf file, never DAT")
    try:
        with a.source.open("rb") as f:
            raw=f.read(4*1024*1024+1)
        if len(raw)>4*1024*1024:raise ValueError("source too large")
        def unique(pairs):
            d={}
            for k,v in pairs:
                if k in d:raise ValueError("duplicate JSON key")
                d[k]=v
            return d
        recipes=json.loads(raw.decode("utf-8-sig"),object_pairs_hook=unique)
        blob=pack(recipes,a.active)
        with a.out.open("xb") as f:f.write(blob)
        print(json.dumps({"recipes":len(recipes),"bytes":len(blob),"desired_id":a.active,
                          "camera_apply_authorized":False}))
    except (OSError,ValueError,TypeError,KeyError) as e:p.exit(1,f"pack: {e}\n")
if __name__=="__main__":main()
