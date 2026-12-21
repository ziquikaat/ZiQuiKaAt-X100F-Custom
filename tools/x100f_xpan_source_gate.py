"""Pinned public source inspection only; never imports or executes XPan.
The report is a denial gate, not a firmware patch plan or build command.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path

PIN="c2c7eccc37d99e5ae51885f0a03499eb556bff02"
FUJIMOD="f24e2d8173af75b44bd98d7f4a8f83083115728e"
FILES={
    "build.py":"9c38cfffc3ac39dbf438522cf5e4e33ded79562dd2dddfd39aecdd4f86f93c38",
    "scripts/build_v2_sd_boot.py":"b4318246cb5432323c6b32f826a0b4ea1ee562f8ff02c73030cf5bb84dea0f04",
    "scripts/verify_patch.py":"1ccf8f4fa9b7779e5c4ac13b172f97474af696c467e017d7680e2fb638bea147",
    "README.md":"83abe832919ff68201f12efd2dbdd06abe4439cc6ec2e92d78875cec17799881",
    "third_party/fujimod-recovery/ATTRIBUTION.md":"4c7e3d24397c6d950a50c3c303a2edb9208ba2bd36ee595755402215ac7be6cb",
    "LICENSE":"6f04ae8364d0079a192b14635f4b1da294ce18724c034c39a6a41d1b09df6100",
    "progress-latest.json":"a405bc8624713844d077f2a51bf766459cb57655e0c3aea16cb197aead1b29b6",
    "firmware-latest.json":"a1cb134d94db83ad0968971b8eac41774902f45d578b9e6ce61509579273f773",
}
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)
def audit(source,module_report):
    require(all(sha(source/k)==v for k,v in FILES.items()),"pinned source mismatch")
    builder=(source/"scripts/build_v2_sd_boot.py").read_text(encoding="utf-8")
    verifier=(source/"scripts/verify_patch.py").read_text(encoding="utf-8")
    main=(source/"build.py").read_text(encoding="utf-8")
    # Parse but never evaluate imported builder source or its constants.
    for s in (builder,verifier,main):ast.parse(s)
    require('default=str(ROOT_DIR / "patches" / "x100f_v212_crop_v4.json")' in main,"crop default changed")
    require('enable_qol = not args.no_qol' in builder,"QoL flag contract changed")
    require('emit_bl_abs(WRITE_CUSTOM_SLOT_ADDR)' in builder,"NVRAM call missing")
    require('engine_bytes, labels = assemble_unified_engine(' in builder and
            'fast_ram[ENGINE_ADDR : ENGINE_ADDR + len(engine_bytes)] = engine_bytes' in builder,
            "engine inclusion changed")
    require('sec_u32[7].append((GET_STRING_ADDR,' in builder and
            'for e in patch_v4.get("u32_edits", []):' in builder,"base edits changed")
    v=ast.parse(verifier)
    fn=next(n for n in v.body if isinstance(n,ast.FunctionDef) and n.name=="verify_v2_image")
    tests=[n for n in ast.walk(fn) if isinstance(n,ast.If) and isinstance(n.test,ast.Name) and n.test.id=="enable_qol"]
    require(len(tests)==1 and not tests[0].orelse,"QoL disabled path changed")
    require("image_size = max(0x00106000, (payload_end + 0xFFF) & ~0xFFF)" in builder and
            "SAFE_RAM_LIMIT = 0x00107C00" in builder,"size limit changed")
    fw=json.loads((source/"firmware-latest.json").read_text(encoding="utf-8"))
    require(fw["id"]=="x100f-212" and fw["update"]["size"]==53544672 and
            fw["update"]["sha256"]=="c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89","wrong model")
    progress=json.loads((source/"progress-latest.json").read_text(encoding="utf-8"))
    status={s["id"]:s["result"] for t in progress["tracks"] for s in t["stages"]}
    relevant={k:status[k] for k in ("card-files","controls","settings-layout","sd-facts",
                                  "xpp-sd-boot-v2-facts","rec","menu","camera-menu","camera-mods")}
    m=json.loads(module_report.read_text(encoding="utf-8"));bundle=m["bundle"]
    require(m["link"]=="RELOCATABLE_ONLY" and m["hardware"]=="NOT_RUN" and
            m["boot_image"] is False and bundle["undefined"]==[] and
            bundle["program_headers"]==0 and bundle["entry"]==0,"not original relocatable audit")
    for unit,hashvalue in m["source_sha256"].items():
        require(sha(ROOT/"standalone"/(unit+".c"))==hashvalue,"module input changed")
    upper=(0x107C00//0x1000*0x1000)-0x106000
    module=bundle['text']+bundle['alloc_nonexec']
    require(isinstance(module,int) and module>0,"invalid module length")
    return {"model":"X100F","firmware":"2.12","identity_sha256":fw["update"]["sha256"],
      "xpan_commit":PIN,"fujimod_commit":FUJIMOD,"public_source_sha256":FILES,
      "source_findings":{"xpan_default_crop_changes":True,
          "getstring_hook_unconditional":True,"qol_hook_install_conditional":True,
          "nvram_call_in_unconditionally_packed_engine":True,
          "verifier_checks_qol_when_enabled_only":True},
      "module":{"source_code_only":True,"text":bundle["text"],"alloc_nonexec":bundle["alloc_nonexec"],
          "relocations":bundle["relocations"],"undefined":[],"unplaced":True},
      "append_budget":{"xpan_max_extra_aligned_file_bytes":upper,
          "module_sections_before_alignment":module,"exceeds_append_upper_bound":module>upper,
          "note":"Upper bound on growth of current file layout, not qualified free RAM. "
          "Does not include adapter, writable workspaces, stack, final relocation or alignment."},
      "upstream_status":relevant,"decision":"DO_NOT_REUSE_DEFAULT_XPAN_BUILD; NEED_QUALIFIED_NATIVE_ADAPTER_AND_MEMORY_REGION",
      "file_api":"UNQUALIFIED","renderer_events":"UNQUALIFIED","active_apply":"UNQUALIFIED",
      "hardware":"NOT_RUN","boot_image":False,"camera_calls_authorized":False}
def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("source",type=Path);a.add_argument("module_report",type=Path)
    a.add_argument("--out",type=Path,required=True);args=a.parse_args()
    r=audit(args.source,args.module_report)
    with args.out.open("x",encoding="utf-8") as f:json.dump(r,f,indent=2)
    print(json.dumps(r,indent=2))
    return 0
if __name__=="__main__":raise SystemExit(main())
