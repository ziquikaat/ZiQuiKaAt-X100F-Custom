"""Execute original FujiOS ZQF2 picker on a synthetic ARM CPU, no firmware.

Compiler artifacts exist only in an OS temp directory. Device images, device
addresses, native hooks, card transfers and camera operations are absent.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

import recipe_pack as v1
import recipe_pack_v2 as v2

HERE=Path(__file__).resolve().parent
UNITS=("recipe_core","recipe_apply","recipe_compact","recipe_picker",
       "recipe_arm_memory","test_recipe_arm_v2")
# Pure CPU test memory map, not the map of any hardware device.
LINKER = """ENTRY(zq_qa_entry)
PHDRS { text PT_LOAD FLAGS(5); data PT_LOAD FLAGS(6); }
SECTIONS {
 . = 0x10000;
 .text : { *(.text .text.*) *(.rodata .rodata.*) } :text
 . = 0x48000;
 .data : { *(.data .data.*) *(.bss .bss.*) *(COMMON) } :data
 /DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) *(.note*) *(.comment*) }
}
"""
BIN_LO=0x10000
BIN_HI=0x60000
INPUT0=0x100000
INPUT1=0x110000
STACK=0x200000
STACK_BYTES=0x10000
STOP=0x300000
PAGE=4096

def recipe(ident,k,r,b):
    reasons=[]
    if k!=5000:reasons.append(v2.K_REASON)
    if abs(r)>6:reasons.append(v2.R_REASON)
    if abs(b)>6:reasons.append(v2.B_REASON)
    return {"id":ident,"name":f"CPU fixture {ident:03}",
        "settings":{"schema":"ziquikaat.x100f.recipe.v1",
            "portable_complete":not reasons,"manual_settings_complete":True,
            "camera_apply_authorized":False,"unresolved_fields":reasons,
            "film_simulation":"Classic Chrome","dynamic_range":"AUTO",
            "grain_effect":"OFF","highlight_tone":1,"shadow_tone":-1,"color":2,
            "sharpness":2,"noise_reduction":-2,
            "white_balance":{"mode":"KELVIN","kelvin":k,"R":r,"B":b}}}

def digest(b):
    return hashlib.sha256(b).hexdigest()

def read_input(path):
    with path.open("rb") as f:
        r=f.read(v1.HEADER+v1.RECORD*v1.LIMIT+1)
    if not v1.HEADER<=len(r)<=v1.HEADER+v1.RECORD*v1.LIMIT:
        raise ValueError("not a bounded application recipe bundle")
    return r

def build(zig,root):
    script=root/"cpu-test.ld"
    script.write_text(LINKER,encoding="ascii")
    flags=("-target","arm-freestanding-eabi","-mcpu=cortex_a7","-marm",
           "-std=c99","-Wall","-Wextra","-Werror","-pedantic","-O2",
           "-ffreestanding","-fno-builtin","-fno-unwind-tables",
           "-fno-asynchronous-unwind-tables","-ffunction-sections","-fdata-sections",
           "-DZQ_EXTENDED_FORMAT=1","-DZQP_COMPACT_DIRECT")
    env=os.environ.copy()
    env["ZIG_GLOBAL_CACHE_DIR"]=str(root/"zig-global")
    env["ZIG_LOCAL_CACHE_DIR"]=str(root/"zig-local")
    objects=[]
    for unit in UNITS:
        target=root/(unit+".o")
        subprocess.run([str(zig),"cc",*flags,"-I",str(HERE),"-c",str(HERE/(unit+".c")),
                        "-o",str(target)],cwd=root,env=env,check=True)
        objects.append(target)
    image=root/"synthetic-cpu-test.elf"
    subprocess.run([str(zig),"ld.lld","-m","armelf","--gc-sections","-T",str(script),
                    "-o",str(image),*map(str,objects)],cwd=root,env=env,check=True)
    return image.read_bytes()

def segments(raw):
    if raw[:6]!=b"\x7fELF\x01\x01":
        raise ValueError("wrong CPU test image type")
    et,mach,ver,entry,off,*tail=struct.unpack_from("<HHIIIIIHHHHHH",raw,16)
    entsz,count=tail[3],tail[4]
    if (et,mach,ver)!=(2,40,1) or entsz!=32 or not 1<=count<=4:
        raise ValueError("expected an isolated ARM test executable")
    result=[]
    for i in range(count):
        typ,fpos,addr,_,filesz,memsz,flags,_=struct.unpack_from("<8I",raw,off+32*i)
        if typ!=1:
            continue
        size=((memsz+PAGE-1)//PAGE)*PAGE
        if (not size or addr%PAGE or not BIN_LO<=addr<addr+size<=BIN_HI
            or not 0<=fpos<=fpos+filesz<=len(raw) or filesz>memsz or flags not in {5,6}
            or any(addr<base+extent and base<addr+size for base,extent,_,_ in result)):
            raise ValueError("unexpected synthetic segment shape")
        result.append((addr,size,flags,raw[fpos:fpos+filesz]))
    if not any(flags==5 and addr<=entry<addr+size for addr,size,flags,_ in result) or entry&1:
        raise ValueError("expected ARM entry in a synthetic executable segment")
    return entry,result

def emulate(backend,raw,blob,foreign,expected):
    from unicorn.arm_const import UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3
    from unicorn.arm_const import UC_ARM_REG_LR,UC_ARM_REG_SP,UC_ARM_REG_PC
    uc=backend.Uc(backend.UC_ARCH_ARM,backend.UC_MODE_ARM)
    entry,parts=segments(raw)
    for addr,n,flags,p in parts:
        uc.mem_map(addr,n)
        if p:uc.mem_write(addr,p)
        uc.mem_protect(addr,n,backend.UC_PROT_READ |
            (backend.UC_PROT_EXEC if flags==5 else backend.UC_PROT_WRITE))
    for addr,file in ((INPUT0,blob),(INPUT1,foreign)):
        uc.mem_map(addr,0x8000)
        uc.mem_write(addr,file)
        uc.mem_protect(addr,0x8000,backend.UC_PROT_READ)
    uc.mem_map(STACK,STACK_BYTES,backend.UC_PROT_READ|backend.UC_PROT_WRITE)
    uc.mem_map(STOP,PAGE,backend.UC_PROT_READ|backend.UC_PROT_EXEC)
    for reg,value in ((UC_ARM_REG_R0,INPUT0),(UC_ARM_REG_R1,len(blob)),(UC_ARM_REG_R2,INPUT1),
            (UC_ARM_REG_R3,len(foreign)),(UC_ARM_REG_SP,STACK+STACK_BYTES-16),(UC_ARM_REG_LR,STOP)):
        uc.reg_write(reg,value)
    t=time.monotonic()
    uc.emu_start(entry,STOP,timeout=20_000_000,count=150_000_000)
    result=uc.reg_read(UC_ARM_REG_R0)
    if uc.reg_read(UC_ARM_REG_PC)!=STOP or result!=(0x5A020000|expected):
        raise RuntimeError(f"ARM fixture failed: return={result:#010x}, test_count={expected}")
    if bytes(uc.mem_read(INPUT0,len(blob)))!=blob:
        raise RuntimeError("read-only fixture was altered")
    return {"records":expected,"seconds":round(time.monotonic()-t,3),
            "source_sha256":digest(blob),"complete_apply_and_rollback":True}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--zig",type=Path,required=True)
    p.add_argument("--unicorn-site",type=Path,required=True)
    p.add_argument("--library",type=Path,default=HERE.parent/"local-vault"/"host-extended-107.zqf")
    p.add_argument("--report",type=Path,help="optional new JSON evidence file")
    a=p.parse_args()
    zig=a.zig.resolve()
    site=a.unicorn_site.resolve()
    if not zig.is_file() or not (site/"unicorn"/"__init__.py").is_file():
        p.error("verified Zig and Unicorn site directory required")
    sys.path.insert(0,str(site))
    import unicorn
    if not Path(unicorn.__file__).resolve().is_relative_to(site):
        raise RuntimeError("unexpected Unicorn install")
    real=read_input(a.library)
    if real[:4]!=b"ZQF2" or struct.unpack_from("<H",real,8)[0]!=107:
        raise ValueError("expected actual 107-record ZQF2, never overwrite it")
    synthetic=v2.pack([recipe(i,v2.KELVIN[(i-1)%len(v2.KELVIN)],
                    -9 if i%2 else 9,9 if i%2 else -9) for i in range(255,0,-1)])
    foreign=v1.pack([recipe(1,5000,0,0)])
    with tempfile.TemporaryDirectory(prefix="fuji-arm-zqf2-cpu-") as tmp:
        cpu_test=build(zig,Path(tmp))
        report={"status":"PASS","target":"synthetic ARM CPU, compact/direct ZQF2",
                "zig":subprocess.check_output([str(zig),"version"],text=True).strip(),
                "unicorn":unicorn.__version__,"library":emulate(unicorn,cpu_test,real,foreign,107),
                "boundary":emulate(unicorn,cpu_test,synthetic,foreign,255),
                "code_sha256":{n:digest((HERE/(n+".c")).read_bytes()) for n in UNITS},
                "device_io":False,"sd_io":False,"native_adapter_tested":False,
                "boot_image_created":False}
    if read_input(a.library)!=real:
        raise RuntimeError("library changed during CPU test")
    result=json.dumps(report,ensure_ascii=True,indent=2)
    if a.report:
        with a.report.open("x",encoding="utf-8") as f:
            f.write(result+"\n")
    print(result)

if __name__=="__main__":
    main()
