"""Read-only X100F SD/RAM route evidence audit. Never build or run a payload."""
import argparse
import hashlib
import json
import re
from pathlib import Path

MODEL = "X100F"
REFERENCE = "2.12"
ID = "x100f-212"
SOURCE_HASH = "c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89"
SOURCE_SIZE = 53544672
RELEVANT = {
    "static": ("card-files", "settings-layout", "sd-facts", "xpp-sd-boot-v2-facts"),
    "camera": ("camera-code", "camera-backup", "camera-mods", "camera-menu"),
    "sd": ("boot-rom-loads-sd-card-on-camera","sd-boot-v1-stock-boots-on-camera",
           "sd-boot-v1-fujimod-boots-on-camera","xpp-sd-boot-v2-boots-on-camera",
           "xpp-sd-boot-v2-automatic-boot-on-camera"),
}
def uint(v):
    return type(v) is int and v >= 0
def digest(v):
    return isinstance(v,str) and re.fullmatch("[0-9a-f]{64}",v) is not None
def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d: raise ValueError("duplicate JSON key")
        d[k]=v
    return d
def read_json(p):
    with p.open("rb") as f:
        raw=f.read(16*1024*1024+1)
    if len(raw)>16*1024*1024: raise ValueError("metadata too large")
    return json.loads(raw,object_pairs_hook=unique),hashlib.sha256(raw).hexdigest()
def only(items,key,val):
    rows=[v for v in items if v.get(key)==val]
    if len(rows)!=1: raise ValueError(f"expected exactly one {key}={val}")
    return rows[0]
def audit(root, owner_version):
    if not isinstance(owner_version,str) or not re.fullmatch(r"[0-9]+\.[0-9]{2}",owner_version):
        raise ValueError("explicit owner-displayed firmware version required")
    root=Path(root)/"catalog"
    paths={"firmware":root/"firmware/x100f/2.12/firmware.json",
           "progress":root/"progress/x100f/2.12/progress.generated.json",
           "recovery":root/"recovery/recipes.generated.json"}
    objects, hashes={},{}
    for k,path in paths.items():
        objects[k],hashes[k]=read_json(path)
    f,pr=objects["firmware"],objects["progress"]
    rows=objects["recovery"]
    r=only(rows,"firmware_id",ID)
    if (f["id"],f["body_id"],f["version"],f["update"]["sha256"],f["update"]["size"])!=(ID,"x100f",REFERENCE,SOURCE_HASH,SOURCE_SIZE):
        raise ValueError("reference identity mismatch")
    if (pr["firmware_id"],pr["model"],pr["version"])!=(ID,MODEL,REFERENCE):
        raise ValueError("progress identity mismatch")
    if (r["source_sha256"],r["source_size"],r["generation"])!=(SOURCE_HASH,SOURCE_SIZE,"xpp"):
        raise ValueError("recovery source identity mismatch")
    plan=r["plan"]
    size=plan["size"]
    if not uint(size) or size==0 or not uint(plan["entry"]) or plan["entry"]>=size:
        raise ValueError("invalid plan envelope")
    regions=plan["regions"]
    if not isinstance(regions,list) or not regions: raise ValueError("no source regions")
    names=set()
    for item in regions:
        s=item["source"]
        if item["name"] in names: raise ValueError("duplicate region")
        names.add(item["name"])
        nums=(item["address"],s["dat_offset"],s["size"],s["decoded_size"])
        if not all(map(uint,nums)) or min(nums[2:])==0 or not digest(s["sha256"]):
            raise ValueError("invalid region metadata")
        if s["dat_offset"]+s["size"]>SOURCE_SIZE or item["address"]+s["decoded_size"]>size:
            raise ValueError("region outside declared image or source")
        if s["compression"] not in ("raw","method4") or (s["compression"]=="raw" and s["size"]!=s["decoded_size"]):
            raise ValueError("unknown or inconsistent encoding")
    stages={}
    for track,ids in RELEVANT.items():
        t=only(pr["tracks"],"id",track)
        for i in ids:
            result=only(t["stages"],"id",i)["result"]
            if result not in ("pass","not-run","stale","inapplicable","fail"):
                raise ValueError("unrecognized stage")
            stages[i]=result
    available=sorted(v["firmware_id"] for v in rows if v["firmware_id"].startswith("x100f-"))
    match=owner_version==REFERENCE
    # Even public PASS never grants permission or satisfies owner hardware proof.
    return {
        "model":MODEL,"owner_version":owner_version,"reference_version":REFERENCE,
        "matching_reference":match,"available_recovery_ids":available,
        "metadata_hashes":hashes,"reference_source_size":SOURCE_SIZE,
        "reference_source_sha256":SOURCE_HASH,
        "catalog_structure":"PASS (metadata bounds and identity only)",
        "region_count":len(regions),"declared_image_size":size,
        "packaging_metadata_present":bool(r.get("packaging")),
        "file_api_metadata_present":bool(r.get("file_api")),
        "cold_start_metadata_present":bool(r.get("cold_start")),
        "catalog_claims":stages,
        "owner_hardware_observation":"NOT RUN (no execution or SD boot in this audit)",
        "gate":"BLOCKED_OWNER_HARDWARE_UNQUALIFIED" if match else "BLOCKED_VERSION_MISMATCH",
        "generation_permitted":False,"sd_write_permitted":False,
        "camera_execution_permitted":False,"flash_permitted":False,
        "limitations":["Catalog claims are third-party, not owner-device results.",
                       "No proprietary firmware bytes opened or verified by this tool.",
                       "Plan size is not measured DRAM. Metadata bounds do not prove runtime safety.",
                       "Exact-version match alone cannot qualify recovery or setters."],
    }
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("checkout",type=Path)
    p.add_argument("--owner-version",required=True)
    a=p.parse_args()
    try: result=audit(a.checkout,a.owner_version)
    except (OSError,ValueError,KeyError,TypeError,AttributeError) as e:
        p.exit(2,f"audit refused: {e}\n")
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
