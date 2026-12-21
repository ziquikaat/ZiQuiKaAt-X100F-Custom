"""Offline evidence audit, never executes or imports upstream firmware builders.
Inputs: pinned public GitHub metadata/text files, not proprietary firmware.
Output: candidate property-name crosswalk and outstanding native gates.
This audit cannot authorize a device call or boot image.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

FIRMWARE = "c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89"
FUJIMOD = "657af77927051d2ea51a36ed4a8b67301cddd01b"
XPAN = "c2c7eccc37d99e5ae51885f0a03499eb556bff02"
PINNED_SHA256 = {'firmware.json': 'a1cb134d94db83ad0968971b8eac41774902f45d578b9e6ce61509579273f773', 'settings.json': 'a1799346e0cc4e21a512bda99b90e22ad91394e690f8a72ef7d64a5675b884b4', 'scene.json': '2625ff38fe9852ce889215990ee744f954115a62bf90127f51f940eba96487cc', 'progress.json': 'a405bc8624713844d077f2a51bf766459cb57655e0c3aea16cb197aead1b29b6', 'controls.json': '95fe7245c75e3df4862367b4bbc767de1a7abb11f0d3822a94914cf7744914ac', 'xpan-build_v2_sd_boot.py': 'b4318246cb5432323c6b32f826a0b4ea1ee562f8ff02c73030cf5bb84dea0f04', 'xpan-LICENSE': '6f04ae8364d0079a192b14635f4b1da294ce18724c034c39a6a41d1b09df6100', 'xpan-REVERSE_ENGINEERING.md': 'cc7b8ca922302a7136f8f7c31fa164bdcd68f6451418767230ef0d32489e0698'}
NAMES = {
    "GRAIN": 42, "WB": 430, "WB_KELVIN": 431, "NR": 432,
    "FILM_SIM": 470, "FILM_SIM_ACROS": 471, "FILM_SIM_MONO": 472,
    "DRANGE": 482, "STILLCOLOR": 493, "SHARPNESS": 494,
    "HIGHLIGHT": 495, "SHADOW": 496,
}
# Named catalog values only. Source-table comment labels contradict
# nine of these values; the following is an evidence crosswalk, not ABI.
XPAN_COMMENT_NAMES = ("GRAIN","WB","WB_KELVIN","DRANGE","STILLCOLOR","SHARPNESS",
                      "FILM_SIM","NR","HIGHLIGHT","SHADOW","FILM_SIM_ACROS","FILM_SIM_MONO")
WB_MODES = ("AUTO","CUSTOM","CUSTOM2","CUSTOM3","KELVIN","CLEAR","CLOUDY",
            "F_LAMP1","F_LAMP2","F_LAMP3","BULB","UNDERWATER")
KEYS = ("menu_ok_button","disp_back_button","selector","rear_command_dial","focus_stick")
REQUIRED_FILES = ("manifest.json","firmware.json","settings.json","scene.json","progress.json",
                  "controls.json","xpan-build_v2_sd_boot.py","xpan-LICENSE","xpan-REVERSE_ENGINEERING.md")

def req(ok, message):
    if not ok:
        raise ValueError(message)

def audit(root):
    def load(name):
        return json.loads((root/name).read_text(encoding="utf-8-sig"))
    sha = {name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in REQUIRED_FILES}
    req(all(sha.get(k)==v for k,v in PINNED_SHA256.items()),'pinned public source hash mismatch')
    m, fw, settings, scene, progress, controls = (load(n) for n in REQUIRED_FILES[:6])
    req(m["fujimod_commit"]==FUJIMOD and m["xpan_commit"]==XPAN and
        m["tree_truncated"] is False,"unqualified upstream revision or incomplete tree")
    req(fw["id"]=="x100f-212" and fw["body_id"]=="x100f" and fw["version"]=="2.12" and
        fw["update"]["size"]==53544672 and fw["update"]["sha256"]==FIRMWARE,
        "not exact X100F 2.12 update identity")
    for d in (settings,scene):
        req(d["firmware_id"]=="x100f-212" and d["firmware_sha256"]==FIRMWARE,
            "catalog identity mismatch")
    req(controls["body_id"]=="x100f" and progress["firmware_id"]=="x100f-212",
        "control/progress identity mismatch")
    prop=settings["ui_setting_names"]
    for name,ident in NAMES.items():
        req(prop.get("UI_SETP_"+name)==ident,"catalog property mismatch: "+name)
    text=(root/"xpan-build_v2_sd_boot.py").read_text(encoding="utf-8")
    table=text.split('label("auto_prop_tbl")',1)[1].split('label("hook_auto_save_custom")',1)[0]
    words=[int(n,16) for n in re.findall(r"emit\(0x([0-9a-fA-F]{8})\)",table)]
    req(len(words)==7 and words[-1]==0,"unrecognized source table")
    ids=[v for w in words[:-1] for v in (w&65535,w>>16)]
    req(len(set(ids))==12 and set(ids)==set(NAMES.values()),"source/catalog property set mismatch")
    by_id={v:k for k,v in NAMES.items()}
    cross=[{"id":i,"catalog_name":"UI_SETP_"+by_id[i],"xpan_comment_name":n,
            "comment_matches":by_id[i]==n,"qualified_call":False}
           for i,n in zip(ids,XPAN_COMMENT_NAMES)]
    pairs={}
    for i,name in enumerate(WB_MODES):
        red,blue=prop["UI_SETP_WB_TUNING_R_"+name],prop["UI_SETP_WB_TUNING_B_"+name]
        req((red,blue)==(499+i,512+i),"WB property range changed")
        pairs[name]={"red_id":red,"blue_id":blue,"qualified_value_encoding":False}
    stages={step["id"]:step["result"] for track in progress["tracks"] for step in track["stages"]}
    paths=m["paths"]
    expected={"catalog/firmware/x100f/2.12/"+n for n in ("bulk.generated.json","firmware.json","flash.generated.json","ui-scene-names.generated.json","ui-setting-names.generated.json")}
    req(set(paths)==expected and len(paths)==len(expected),"unexpected pinned tree scope")
    req(m["source_urls"]=={'xpan-LICENSE': 'https://raw.githubusercontent.com/LUJUNRU123456/x100f-xpan-mod/c2c7eccc37d99e5ae51885f0a03499eb556bff02/LICENSE', 'firmware.json': 'https://raw.githubusercontent.com/justjake/fujimod/657af77927051d2ea51a36ed4a8b67301cddd01b/catalog/firmware/x100f/2.12/firmware.json', 'scene.json': 'https://raw.githubusercontent.com/justjake/fujimod/657af77927051d2ea51a36ed4a8b67301cddd01b/catalog/firmware/x100f/2.12/ui-scene-names.generated.json', 'xpan-build_v2_sd_boot.py': 'https://raw.githubusercontent.com/LUJUNRU123456/x100f-xpan-mod/c2c7eccc37d99e5ae51885f0a03499eb556bff02/scripts/build_v2_sd_boot.py', 'progress.json': 'https://raw.githubusercontent.com/justjake/fujimod/657af77927051d2ea51a36ed4a8b67301cddd01b/catalog/progress/x100f/2.12/progress.generated.json', 'settings.json': 'https://raw.githubusercontent.com/justjake/fujimod/657af77927051d2ea51a36ed4a8b67301cddd01b/catalog/firmware/x100f/2.12/ui-setting-names.generated.json', 'controls.json': 'https://raw.githubusercontent.com/justjake/fujimod/657af77927051d2ea51a36ed4a8b67301cddd01b/catalog/bodies/x100f/controls.json', 'xpan-REVERSE_ENGINEERING.md': 'https://raw.githubusercontent.com/LUJUNRU123456/x100f-xpan-mod/c2c7eccc37d99e5ae51885f0a03499eb556bff02/docs/REVERSE_ENGINEERING.md'},"unexpected pinned source URLs")
    card_files=any(p.endswith("/card-files.generated.json") for p in paths)
    req(all(k in controls["controls"] for k in KEYS),"physical control names absent")
    return {"model":"X100F","firmware":"2.12","identity_sha256":FIRMWARE,
            "fujimod_commit":FUJIMOD,"xpan_commit":XPAN,"source_sha256":sha,
            "source_urls":m["source_urls"],"property_crosswalk":cross,
            "xpan_comment_mismatches":sum(not r["comment_matches"] for r in cross),
            "wb_pair_identifiers":pairs,"recipe_wb_modes":9,"stock_wb_pairs":12,
            "physical_control_names":list(KEYS),"card_files_catalog_present":card_files,
            "relevant_public_stages":{k:stages.get(k,"absent") for k in
              ("card-files","controls","settings-layout","sd-facts","xpp-sd-boot-v2-facts",
               "rec","menu","camera-menu","camera-mods")},
            "qualification":{"file_api":"unqualified","event_dispatch":"unqualified",
              "renderer":"unqualified","active_color_nonpersistent":"unqualified",
              "value_encodings":"unqualified","hardware":"NOT_RUN","boot_image":False,
              "camera_calls_authorized":False},
            "warning":"Names and IDs are NOT callable ABI, runtime addresses, native value encodings, "
                      "proof of absence of persistent writes, or permission to install."}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source",type=Path,help="read-only public reference snapshot")
    ap.add_argument("--out",type=Path,required=True,help="new host-only report file")
    args=ap.parse_args()
    report=audit(args.source)
    with args.out.open("x",encoding="utf-8") as f:json.dump(report,f,indent=2)
    print(json.dumps(report,indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
