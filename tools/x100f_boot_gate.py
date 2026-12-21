"""Read-only stock application-startup evidence gate for X100F 2.12.

Does not launch an emulator, interpret proprietary code, or access a camera.
Structural acceptance is not evidence of physical hardware or boot safety.
"""
import argparse
import hashlib
import json
import re
import struct
from pathlib import Path
from tools.verify_firmware import CATALOG, FIRMWARE, read_record, verify_image

SCHEMA = "https://fujimod.com/schemas/application-startup.generated.schema.json"
HEX = re.compile(r"[0-9a-fA-F]{64}")
LIMIT = 1 << 32

def integer(v, low, high):
    return type(v) is int and low <= v <= high

def digest(v):
    return isinstance(v, str) and HEX.fullmatch(v) is not None

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def interval(addr, size, limit):
    return integer(addr, 0, limit-1) and integer(size, 1, limit) and addr+size <= limit

def validate_startup(record, firmware, dram=None):
    """Validate target binding and internal consistency, not measured provenance."""
    require(record["$schema"] == SCHEMA and record["schema"] == 1, "startup schema")
    fid = firmware["id"]
    require(record["id"] == fid+"-application-startup" and record["firmware_id"] == fid
            and record["firmware_sha256"] == firmware["update"]["sha256"], "wrong target identity")
    require(record["kind"] == "xpp" and record["cores"] == 2, "wrong processor or core count")
    extent = dram or LIMIT
    regs = {}
    for key, value in record["registers"]:
        if isinstance(key, dict):
            require(set(key) == {"Arm32"} and set(key["Arm32"]) == {"R"}
                    and integer(key["Arm32"]["R"], 0, 15), "invalid ARM register")
            key = "R"+str(key["Arm32"]["R"])
        require(key in {"Pc", "Pstate", *("R"+str(n) for n in range(16))}
                and key not in regs and integer(value, 0, LIMIT-1), "invalid or duplicate register")
        regs[key] = value
    require("Pc" in regs and "Pstate" in regs, "missing PC/Pstate")
    require(regs["Pc"] % (2 if regs["Pstate"] & 32 else 4) == 0, "unaligned PC")
    update_size = firmware["update"]["size"]
    images = record["images"]
    require(isinstance(images,list) and bool(images), "no placed images")
    for img in images:
        require(interval(img["address"],img["size"],extent) and digest(img["sha256"]),
                "invalid placed image range or digest")
        require(integer(img["dat_offset"],0,update_size-1) and img["encoding"] in ("raw","method4"),
                "invalid image offset/encoding")
        if img["encoding"] == "raw":
            require(img["dat_offset"]+img["size"] <= update_size, "raw image exceeds update")
    require(any(i["address"] <= regs["Pc"] < i["address"]+i["size"] for i in images),
            "PC not covered by a placed image")
    h = record["loader_handoff"]
    require(interval(h["address"],h["size"],extent) and h["size"] <= 16*1024*1024
            and integer(h["fill"],0,255) and digest(h["sha256"]), "invalid handoff range or digest")
    block = bytearray([h["fill"]])*h["size"]
    seen=set()
    for w in h["words"]:
        offset=w["offset"]
        require(integer(offset,0,h["size"]-4) and offset%4==0 and offset not in seen
                and integer(w["value"],0,LIMIT-1), "invalid or duplicate handoff word")
        seen.add(offset)
        struct.pack_into("<I",block,offset,w["value"])
    require(hashlib.sha256(block).hexdigest()==h["sha256"], "handoff digest mismatch")
    f=record.get("flash")
    require(isinstance(f,dict) and interval(f["dat_offset"],f["size"],update_size)
            and digest(f["sha256"]), "missing/invalid flash metadata")
    return {"placed_images":len(images),"entry_pc":hex(regs["Pc"]),
            "handoff_bytes":h["size"],"handoff_digest_verified":True,
            "image_content_verified":False,"provenance_verified":False}

def report(root=CATALOG, update=None, rom=None, startup=None):
    fw=read_record(root,f"{FIRMWARE}/firmware.json")
    body=read_record(root,"bodies/x100f/body.json")
    require((fw["id"],fw["body_id"],fw["version"],body["id"],body["soc_id"])==
            ("x100f-212","x100f","2.12","x100f","xpp"),"wrong catalog target")
    checks={}
    def check(name,path,expected):
        if path is None:
            checks[name]={"status":"missing","expected":expected}
            return
        try:
            r=verify_image(Path(path),expected)
            checks[name]={"status":"match" if r["match"] else "mismatch",**r}
        except OSError as e:
            checks[name]={"status":"unreadable","error":str(e)}
    check("update",update,fw["update"])
    check("boot_rom",rom,fw["boot_rom"]["content"])
    dram=body.get("dram_bytes") or (fw.get("dram_address_space") or {}).get("limit_bytes")
    reset=(body.get("hardware") or {}).get("reset_inputs") or {}
    board=(body.get("hardware") or {}).get("board")
    needed=("execution_clock","gpio_input","adc_input","sd_cards","usb_cable","dram_refresh","flash_aperture")
    missing=[k for k in needed if not reset.get(k)]
    path=Path(startup) if startup else root/FIRMWARE/"application-startup.generated.json"
    state={"status":"missing"}
    if path.is_file():
        try:
            state={"status":"structural_only",**validate_startup(json.loads(path.read_text(encoding="utf-8-sig")),fw,dram)}
        except (ValueError,KeyError,TypeError,IndexError,OverflowError,AttributeError) as e:
            state={"status":"invalid","error":str(e)}
    blockers=[]
    if checks["update"]["status"]!="match":blockers.append("update_identity")
    if not dram:blockers.append("dram_extent")
    if not board:blockers.append("body_board")
    if missing:blockers.append("reset_inputs")
    if state["status"]!="structural_only":blockers.append("application_startup")
    # Even a well-formed candidate needs independently verified target provenance
    # and contents. This read-only tool never authorizes actual stock boot.
    blockers.extend(["target_provenance_review","placed_image_content_verification"])
    return {"target":fw["id"],"declared_start":fw["start"]["kind"],
            "current_xpp_emulator_path":"application","boot_rom_used_in_application_path":False,
            "file_checks":checks,"dram_extent":dram,"board_present":bool(board),
            "missing_reset_inputs":missing,"startup":state,"blockers":blockers,
            "stock_boot_authorized":False,"camera_io":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--update",type=Path)
    p.add_argument("--boot-rom",type=Path)
    p.add_argument("--startup",type=Path)
    args=p.parse_args()
    try:
        result=report(update=args.update,rom=args.boot_rom,startup=args.startup)
    except (OSError,ValueError,KeyError,TypeError) as e:
        p.exit(2,f"Boot gate: {e}\n")
    print(json.dumps(result,indent=2))
    return 1 if result["blockers"] else 0

if __name__=="__main__":
    raise SystemExit(main())
