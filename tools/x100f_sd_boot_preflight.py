"""Offline X100F 2.12 SD baseline preflight. Read-only; never emits boot assets.

The verified analysis RAM image is the unmodified extraction, NOT a boot image.
A pass checks static source and layout identity only, never grants device access.
"""
import argparse
import hashlib
import json
import struct
from pathlib import Path

TARGET = "x100f-212"
UPDATE_SIZE = 53544672
UPDATE_SHA = "c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89"
RAM_SIZE = 44969984
RAM_SHA = "0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5"
CATALOG_SHA = "e4ab816494cdda84e953a9a880eab1395738e5a1da4d87a4e1a9b597a3f7b7f1"
PAIR = ("ffsys.bin", "ffboot.bin")

def require(ok, message):
    if not ok:
        raise ValueError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def check_only_boot_names(names):
    """A proposed first-baseline manifest, NOT an inspection of any real SD."""
    require(type(names) in (list, tuple), "manifest must be a sequence")
    require(len(names) == 2 and all(type(n) is str for n in names)
            and set(names) == set(PAIR), "only exact X100F boot pair allowed")
    return True

def read_exact(path, size, digest):
    with Path(path).open("rb") as f:
        data = f.read(size+1)
    require(len(data)==size and sha(data)==digest, "input identity differs")
    return data

def check_layout(raw, ram, recipe):
    """Check verified stock bytes against the pinned recipe; no mutations."""
    require(recipe["firmware_id"]==TARGET and recipe["generation"]=="xpp"
            and recipe["source_sha256"]==UPDATE_SHA and recipe["source_size"]==UPDATE_SIZE,
            "wrong recipe")
    plan=recipe["plan"]; pkg=recipe["packaging"]
    require(plan["entry"]==pkg["entry"]==pkg["load_address"]==0
            and plan["size"]==len(ram)==RAM_SIZE, "handoff or RAM extent differs")
    check_only_boot_names([pkg["header_filename"],pkg["image_filename"]])
    require(not pkg["edits"], "unexpected DDR header edits")
    require(len(plan["regions"])==10 and len(plan["bss"])==5
            and len(plan["edits"])==5 and len(pkg["header_words"])==4, "layout cardinality")
    spans=[]
    for reg in plan["regions"]:
        a=reg["address"]; s=reg["source"]; b=a+s["decoded_size"]
        require(0<=a<b<=len(ram) and all(b<=c or a>=d for c,d in spans), "region extent")
        require(sha(ram[a:b])==s["sha256"], "region content differs")
        spans.append((a,b))
    require(any(a<=plan["entry"]<b for a,b in spans),"entry outside initialized data")
    initialized=spans.copy()
    for z in plan["bss"]:
        a=z["address"]; b=a+z["size"]
        require(0<=a<b<=len(ram) and all(b<=c or a>=d for c,d in spans), "BSS extent")
        require(not any(ram[a:b]),"nonzero BSS")
        spans.append((a,b))
    seen=set()
    for e in plan["edits"]:
        a=e["address"]
        require(a%4==0 and a not in seen and any(c<=a and a+4<=d for c,d in initialized),
                "edit outside initialized data or duplicate")
        require(struct.unpack_from("<I", ram, a)[0]==e["old"],"stock edit precondition differs")
        seen.add(a)
    # Header is checked in volatile memory only; never returned or written.
    require(len(pkg["header_parts"])==1,"unexpected header parts")
    header=b""
    for part in pkg["header_parts"]:
        a=part["dat_offset"]; b=a+part["size"]
        require(0<=a<b<=len(raw),"header extent")
        header+=raw[a:b].translate(bytes(range(255,-1,-1)))
    require(len(header)==2048 and sha(header)==pkg["header_sha256"], "header digest")
    offsets=set()
    for w in pkg["header_words"]:
        at=w["offset"]
        require(at%4==0 and 0<=at<=len(header)-4 and at not in offsets, "header word extent")
        require(struct.unpack_from("<I",header,at)[0]==w["value"], "header word differs")
        offsets.add(at)
    return {"region_hashes_passed":10,"bss_zero_ranges_passed":5,"boot_word_preconditions_passed":5,
            "ddr_header_size":len(header),"ddr_header_sha256_verified":True,"header_words_passed":4,
            "planned_file_names":list(PAIR),"layout_check":"PASS_STATIC_ONLY"}

def audit(update, image, catalog):
    raw=read_exact(update,UPDATE_SIZE,UPDATE_SHA)
    ram=read_exact(image,RAM_SIZE,RAM_SHA)
    with Path(catalog).open("rb") as f:
        cat=f.read(2*1024*1024+1)
    require(sha(cat)==CATALOG_SHA,"catalog identity differs")
    matches=[r for r in json.loads(cat) if r["firmware_id"]==TARGET]
    require(len(matches)==1,"ambiguous recovery record")
    result=check_layout(raw,ram,matches[0])
    # Verify unchanged source bytes even if evidence was concurrently replaced.
    require(read_exact(update,UPDATE_SIZE,UPDATE_SHA)==raw,"source changed")
    require(read_exact(image,RAM_SIZE,RAM_SHA)==ram,"analysis input changed")
    return {**result,"target":TARGET,"source_sha256":UPDATE_SHA,"source_bytes":UPDATE_SIZE,
            "analysis_image_sha256":RAM_SHA,"analysis_image_bytes":RAM_SIZE,
            "catalog_sha256":CATALOG_SHA,"original_inputs_unchanged":True,
            "preload_helper_runtime":"NOT QUALIFIED","safe_boot_on_owner_camera":"NOT RUN",
            "actual_sd_card_inspected":False,"boot_asset_generated":False,"sd_write_permitted":False,
            "camera_execution_permitted":False,"flash_permitted":False,
            "gate":"BLOCKED_PENDING_RUNTIME_AND_RECOVERY_QUALIFICATION"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--update",required=True,type=Path)
    p.add_argument("--analysis-image",required=True,type=Path)
    p.add_argument("--catalog",required=True,type=Path)
    a=p.parse_args()
    try: result=audit(a.update,a.analysis_image,a.catalog)
    except (OSError,ValueError,KeyError,TypeError,struct.error) as e:
        p.exit(2,"SD baseline refused: "+str(e)+"\n")
    print(json.dumps(result,indent=2))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
