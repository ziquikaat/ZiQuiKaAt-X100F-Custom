"""Materialize the explicitly active catalog to a fresh HOST-ONLY vault."""
import argparse
import hashlib
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import preset_vault as vault
from standalone import recipe_pack_v2 as v2

def materialize(root, dest):
    active = vault.parse_json((root/"ACTIVE.json").read_bytes())
    if (active["schema"],active["model"],active["firmware"],active["count"],
        active["hardware_qualified"],active["camera_apply_authorized"]) != (
        "fujios.active-library.v1","X100F","2.12",50,0,False):
        raise ValueError("unexpected active catalog")
    expected = {"snapshot":"active-50/vault-snapshot-50.json",
                "pack":"active-50/host-extended-50.zqf"}
    files = {}
    for role, name in expected.items():
        if active[role] != name:
            raise ValueError("unexpected catalog path")
        raw = (root/name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != active[role+"_sha256"]:
            raise ValueError("active catalog hash mismatch")
        files[role]=raw
    recipes=vault.decode(files["snapshot"])["recipes"]
    if len(recipes)!=50 or v2.pack(recipes)!=files["pack"]:
        raise ValueError("active catalog mismatch")
    dest.mkdir(exist_ok=False)
    for name,raw in (("presets.a.json",files["snapshot"]),("presets.b.json",files["snapshot"]),
                     ("host-extended-50.zqf",files["pack"])):
        with (dest/name).open("xb") as f: f.write(raw)
        if (dest/name).read_bytes()!=raw: raise ValueError("readback mismatch")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",required=True,type=Path)
    a=p.parse_args()
    materialize(Path(__file__).resolve().parents[1]/"recipe-library",a.out)
    print("HOST ONLY: active 50 recipes; existing vaults not overwritten")
