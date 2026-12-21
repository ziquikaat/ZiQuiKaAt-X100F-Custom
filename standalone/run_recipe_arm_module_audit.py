"""Produce an original-code-only ARM ET_REL bundle for native adapter work.

No proprietary data, firmware link/address, boot image, or device access.
The result still needs placement, relocations, ABI, runtime stack and
qualified filesystem/UI/color callbacks; it is not an installable module.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
from run_recipe_arm_object_audit import inspect, FLAGS, UNITS

HERE=Path(__file__).resolve().parent
ROOTS=("zqp_init","zqp_open_compact","zqp_shooting_event_handle","zqp_view",
       "zqp_bind_favorites","zqp_invalidate_active","zqp_media_changed")
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def audit_elf(path, expected_isa=None):
    raw=path.read_bytes()
    if raw[:6]!=b"\x7fELF\x01\x01":
        raise ValueError("not little-endian ELF32")
    h=struct.unpack_from("<HHIIIIIHHHHHH",raw,16)
    if h[:2]!=(1,40) or h[3]!=0 or h[9]!=0:
        raise ValueError("expected ARM ET_REL with no entry or program headers")
    headers=[struct.unpack_from("<10I",raw,h[5]+i*h[10]) for i in range(h[11])]
    syms=set()
    mapping={"arm":0,"thumb":0};root_bits={}
    relocations=0
    for x in headers:
        if x[1] in (4,9):relocations+=x[5]//x[9]
        if x[1]==2:
            st=headers[x[6]]
            names=raw[st[4]:st[4]+st[5]]
            for name,value,_,_,_,ndx in struct.iter_unpack("<IIIBBH",raw[x[4]:x[4]+x[5]]):
                if ndx!=0 and name:
                    sym=names[name:names.index(0,name)].decode("ascii","replace")
                    syms.add(sym)
                    if sym.startswith("$a"):mapping["arm"]+=1
                    if sym.startswith("$t"):mapping["thumb"]+=1
                    if sym in ROOTS:root_bits[sym]=value&1
    report=inspect(path)
    if report["undefined"] or not set(ROOTS)<=syms or not relocations:
        raise ValueError("unresolved imports, missing roots, or missing relocations")
    if expected_isa:
        other="thumb" if expected_isa=="arm" else "arm"
        if not mapping[expected_isa] or mapping[other] or any(v!=(expected_isa=="thumb") for v in root_bits.values()):
            raise ValueError("instruction mapping/entry symbol mismatch")
    report.update({"isa_mapping":mapping,"root_symbol_low_bits":root_bits,
                   "defined_roots":list(ROOTS),"relocations":relocations,
                   "entry":0,"program_headers":0})
    return report

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--zig",type=Path,required=True)
    ap.add_argument("--out",type=Path,required=True,help="new host scratch directory")
    ap.add_argument("--isa",choices=("arm","thumb"),default="arm")
    ap.add_argument("--direct",action="store_true",help="compact/direct-only profile; save disabled")
    a=ap.parse_args()
    z=a.zig.resolve();out=a.out.resolve()
    if not z.is_file():ap.error("verified Zig required")
    out.mkdir(parents=True,exist_ok=False)
    # A -mthumb flag alone did not select Thumb in Zig 0.15.2.
    flags=tuple(a.isa+"-freestanding-eabi" if v=="arm-freestanding-eabi" else v
                for v in FLAGS if v!="-marm")
    flags+=("-fno-unwind-tables","-fno-asynchronous-unwind-tables")
    if a.isa=="arm":flags+=("-marm",)
    if a.direct:flags+=("-DZQP_COMPACT_DIRECT",)
    sources={};objects=[]
    for name in (*UNITS,"recipe_arm_memory"):
        src=HERE/(name+".c");obj=out/(name+".o")
        subprocess.run([str(z),"cc",*flags,"-I",str(HERE),"-c",str(src),"-o",str(obj)],
                       cwd=out,check=True)
        sources[name]=sha(src);objects.append(str(obj))
    exe=out/"host-memory-test.exe" if __import__("os").name=="nt" else out/"host-memory-test"
    subprocess.run([str(z),"cc","-std=c11","-Wall","-Wextra","-Werror","-fno-builtin",
        str(HERE/"recipe_arm_memory.c"),str(HERE/"test_recipe_arm_memory.c"),"-o",str(exe)],
        cwd=out,check=True)
    host_log=subprocess.check_output([str(exe)],cwd=out,text=True).strip()
    if "ARM_HELPERS_HOST_PASS 4680 operations" not in host_log:
        raise ValueError("unexpected memory helper test result")
    bundle=out/"fuji-recipe-relocatable.o"
    subprocess.run([str(z),"ld.lld","-r","-m","armelf","--gc-sections",
       *[x for s in ROOTS for x in ("-u",s)],"-o",str(bundle),*objects],cwd=out,check=True)
    r={"link":"RELOCATABLE_ONLY","hardware":"NOT_RUN","arm_execution":"NOT_RUN",
       "boot_image":False,"camera_write":False,"sd_write":False,
       "source_sha256":sources,"helper_test_sha256":sha(HERE/"test_recipe_arm_memory.c"),
       "helper_host_test":host_log,"flags":flags,"isa":a.isa,"profile":"compact-direct" if a.direct else "full","bundle":audit_elf(bundle,a.isa),
       "native_adapters":"UNQUALIFIED","runtime_placement":"UNQUALIFIED"}
    (out/"arm-module-report.json").write_text(json.dumps(r,indent=2),encoding="utf-8")
    print(json.dumps(r,indent=2))
    return 0
if __name__=="__main__":raise SystemExit(main())
