"""Freestanding original-code ARM CPU scene QA, only synthetic memory."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import subprocess
import time
import os
import struct
import run_recipe_arm_v2_test as base

HERE=Path(__file__).resolve().parent
UNITS=("recipe_core","recipe_apply","recipe_compact","recipe_picker","recipe_arm_memory","recipe_scene","test_recipe_scene_arm")
def build_thumb(zig,root):
    script=root/"cpu-test.ld";script.write_text(base.LINKER,encoding="ascii")
    flags=("-target","thumb-freestanding-eabi","-mcpu=cortex_a7","-std=c99","-Wall","-Wextra","-Werror","-pedantic","-O2",
           "-ffreestanding","-fno-builtin","-fno-unwind-tables","-fno-asynchronous-unwind-tables","-ffunction-sections","-fdata-sections",
           "-DZQ_EXTENDED_FORMAT=1","-DZQP_COMPACT_DIRECT")
    env=os.environ.copy();env["ZIG_GLOBAL_CACHE_DIR"]=str(root/"zig-global");env["ZIG_LOCAL_CACHE_DIR"]=str(root/"zig-local")
    objs=[]
    for unit in UNITS:
        obj=root/(unit+".o")
        subprocess.run([str(zig),"cc",*flags,"-I",str(HERE),"-c",str(HERE/(unit+".c")),"-o",str(obj)],cwd=root,env=env,check=True)
        objs.append(obj)
    image=root/"synthetic-thumb-cpu.elf"
    subprocess.run([str(zig),"ld.lld","-m","armelf","--gc-sections","-T",str(script),"-o",str(image),*map(str,objs)],cwd=root,env=env,check=True)
    return image.read_bytes()

def emulate(backend,raw,blob,foreign,expected,isa="arm"):
    from unicorn.arm_const import UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3
    from unicorn.arm_const import UC_ARM_REG_LR,UC_ARM_REG_SP,UC_ARM_REG_PC
    thumb=isa=="thumb"
    uc=backend.Uc(backend.UC_ARCH_ARM,backend.UC_MODE_THUMB if thumb else backend.UC_MODE_ARM)
    if thumb:
        entry=struct.unpack_from("<I",raw,24)[0]
        if not entry&1:raise RuntimeError("Thumb entry bit absent")
        # Validate segment layout using existing ARM-only checker on a copy
        # with mode bit removed from ELF entry. Never alter memory contents.
        checked=bytearray(raw);struct.pack_into("<I",checked,24,entry&~1)
        _,parts=base.segments(bytes(checked))
    else:entry,parts=base.segments(raw)
    for addr,n,flags,p in parts:
        uc.mem_map(addr,n)
        if p:uc.mem_write(addr,p)
        uc.mem_protect(addr,n,backend.UC_PROT_READ |
                       (backend.UC_PROT_EXEC if flags==5 else backend.UC_PROT_WRITE))
    for addr,data in ((base.INPUT0,blob),(base.INPUT1,foreign)):
        uc.mem_map(addr,0x8000);uc.mem_write(addr,data);uc.mem_protect(addr,0x8000,backend.UC_PROT_READ)
    uc.mem_map(base.STACK,base.STACK_BYTES,backend.UC_PROT_READ|backend.UC_PROT_WRITE)
    uc.mem_write(base.STACK,b"\xa5"*base.STACK_BYTES)
    uc.mem_map(base.STOP,base.PAGE,backend.UC_PROT_READ|backend.UC_PROT_EXEC)
    for reg,value in ((UC_ARM_REG_R0,base.INPUT0),(UC_ARM_REG_R1,len(blob)),(UC_ARM_REG_R2,base.INPUT1),(UC_ARM_REG_R3,len(foreign)),
                      (UC_ARM_REG_SP,base.STACK+base.STACK_BYTES-16),(UC_ARM_REG_LR,base.STOP|(1 if thumb else 0))):
        uc.reg_write(reg,value)
    # Unlike the older test, every OK closes the menu and the next Fn3 scans
    # the catalog again. Bound the larger O(N^2) test, never loop indefinitely.
    t=time.monotonic()
    uc.emu_start(entry,base.STOP,timeout=20_000_000,count=700_000_000)
    value,pc=uc.reg_read(UC_ARM_REG_R0),uc.reg_read(UC_ARM_REG_PC)
    if pc!=base.STOP or value!=(0x5A020000|expected):
        raise RuntimeError(f"scene CPU failure: PC={pc:#x}, R0={value:#x}, count={expected}")
    if bytes(uc.mem_read(base.INPUT0,len(blob)))!=blob or bytes(uc.mem_read(base.INPUT1,len(foreign)))!=foreign:
        raise RuntimeError("read-only input modified")
    stack=bytes(uc.mem_read(base.STACK,base.STACK_BYTES))
    first=next((i for i,v in enumerate(stack) if v!=0xa5),len(stack))
    if first<64:raise RuntimeError("synthetic low stack guard touched")
    return {"records":expected,"seconds":round(time.monotonic()-t,3),"source_sha256":base.digest(blob),
            "preview_ok_and_fault_checks":True,"observed_changed_stack_bytes":len(stack)-first,
            "instruction_budget":700000000}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--zig",type=Path,required=True)
    p.add_argument("--unicorn-site",type=Path,required=True)
    p.add_argument("--report",type=Path,required=True)
    p.add_argument("--isa",choices=("arm","thumb"),default="arm")
    a=p.parse_args()
    site=a.unicorn_site.resolve();sys.path.insert(0,str(site))
    import unicorn
    if not Path(unicorn.__file__).resolve().is_relative_to(site):raise RuntimeError("unexpected backend")
    primary=HERE.parent/"local-vault/host-extended-107.zqf"
    actual=base.read_input(primary)
    if base.digest(actual)!="3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028":
        raise ValueError("actual pack identity")
    synthetic=base.v2.pack([base.recipe(i,base.v2.KELVIN[(i-1)%31],-9 if i%2 else 9,9 if i%2 else -9) for i in range(255,0,-1)])
    foreign=base.v1.pack([base.recipe(1,5000,0,0)])
    # In this isolated test process only, reuse existing compiler/linker and
    # bounded emulator harness, with an alternate original-C test entry.
    base.UNITS=UNITS
    with tempfile.TemporaryDirectory(prefix="zq-arm-scene-") as tmp:
        raw=(build_thumb if a.isa=="thumb" else base.build)(a.zig.resolve(),Path(tmp))
        report={"target":f"synthetic {a.isa} CPU scene contract","status":"PASS",
                "real":emulate(unicorn,raw,actual,foreign,107,a.isa),
                "synthetic":emulate(unicorn,raw,synthetic,foreign,255,a.isa),
                "source_sha256":{n:base.digest((HERE/(n+".c")).read_bytes()) for n in UNITS},
                "actual_camera":False,"sd_io":False,"boot_image":False,"live_view_or_jpeg_proven":False}
    if primary.read_bytes()!=actual:raise RuntimeError("source library changed")
    with a.report.open("x",encoding="ascii") as f:json.dump(report,f,indent=2)
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
