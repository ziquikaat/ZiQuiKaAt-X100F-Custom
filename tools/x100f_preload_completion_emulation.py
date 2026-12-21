"""Isolated X100F 2.12 ARM completion-tail diagnostic, not a boot emulator.
Operates on an exact private input, never builds camera files or opens a device.
All event and completion callbacks are stubs; their real effects are unqualified.
"""
import argparse
import hashlib
import itertools
import json
import sys
from pathlib import Path

RAM_SHA = "0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5"

def demand(ok, label):
    if not ok:
        raise AssertionError(label)

def run(image, deps):
    sys.path.insert(0, str(deps))
    import unicorn as u
    from unicorn import arm_const as a
    source = image.read_bytes()
    demand(len(source)==44969984 and hashlib.sha256(source).hexdigest()==RAM_SHA, "wrong private analysis input")
    start, stop = 0xcd2ea4, 0xcd2c58
    event_func, event_table = 0xccad14, 0xf34930
    ctx, flags, callback = 0x10000000, 0x10001000, 0x10002000
    callback_arg, event_arg, idx = 0x12345678, 0x76543210, 3
    def fixture(status, marked, event_present, completion_present):
        m=u.Uc(u.UC_ARCH_ARM,u.UC_MODE_ARM|u.UC_MODE_LITTLE_ENDIAN)
        m.mem_map(start&~0xfff,0x1000)
        m.mem_write(start, source[start:0xcd2f14])
        m.mem_protect(start&~0xfff,0x1000,u.UC_PROT_READ|u.UC_PROT_EXEC)
        m.mem_map(event_func&~0xfff,0x1000)
        m.mem_write(event_func,b"\x1e\xff\x2f\xe1")
        m.mem_protect(event_func&~0xfff,0x1000,u.UC_PROT_READ|u.UC_PROT_EXEC)
        m.mem_map(event_table&~0xfff,0x1000)
        m.mem_write(event_table+idx*4,(event_arg if event_present else 0).to_bytes(4,"little"))
        m.mem_protect(event_table&~0xfff,0x1000,u.UC_PROT_READ)
        m.mem_map(ctx,0x2000)
        m.mem_write(ctx,b"\x01")
        m.mem_write(flags+idx,bytes([marked]))
        m.mem_write(ctx+0x10,(callback if completion_present else 0).to_bytes(4,"little"))
        m.mem_write(ctx+0x14,callback_arg.to_bytes(4,"little"))
        m.mem_map(callback,0x1000)
        m.mem_write(callback,b"\x1e\xff\x2f\xe1")
        m.mem_protect(callback,0x1000,u.UC_PROT_READ|u.UC_PROT_EXEC)
        for reg,val in [(a.UC_ARM_REG_R4,ctx),(a.UC_ARM_REG_R5,idx),(a.UC_ARM_REG_R7,flags),
                        (a.UC_ARM_REG_R8,0),(a.UC_ARM_REG_R9,status)]:
            m.reg_write(reg,val)
        calls, writes, stopped=[],[],[]
        def on_code(uc,addr,size,data):
            if addr==stop:
                stopped.append(addr);uc.emu_stop()
            elif addr==event_func:
                calls.append(["event",uc.reg_read(a.UC_ARM_REG_R0)])
            elif addr==callback:
                calls.append(["completion",uc.reg_read(a.UC_ARM_REG_R0),uc.reg_read(a.UC_ARM_REG_R1)])
            else:
                demand(start<=addr<0xcd2f14,"unexpected execution outside completion tail")
        def on_write(uc,access,addr,size,value,data):
            demand(size==1 and addr in (ctx,flags+idx),"unexpected write")
            writes.append(["context" if addr==ctx else "flag", value])
        m.hook_add(u.UC_HOOK_CODE,on_code)
        m.hook_add(u.UC_HOOK_MEM_WRITE,on_write)
        m.emu_start(start,stop+4,count=64)
        demand(stopped==[stop],"bounded completion did not reach expected continuation")
        expected_calls=[]
        if not marked and event_present:expected_calls.append(["event",event_arg])
        if completion_present:expected_calls.append(["completion",callback_arg,int(status!=0)])
        demand(calls==expected_calls,"callback contract")
        demand(writes==([["flag",1]] if not marked else [])+[["context",0]],"flag/context writes")
        demand(m.mem_read(flags+idx,1)==b"\x01" and m.mem_read(ctx,1)==b"\x00","completion-state result")
        return dict(input_status=hex(status),marked_before=bool(marked),event_present=event_present,
                    completion_present=completion_present,callbacks=calls,writes=writes,
                    marked_after=True,context_cleared=True,continued=True)
    rows=[fixture(*args) for args in itertools.product((0,1,0xffffff01),(0,1),(False,True),(False,True))]
    demand(hashlib.sha256(image.read_bytes()).hexdigest()==RAM_SHA,"input changed")
    return dict(result="PASS_ISOLATED_COMPLETION_TAIL",cases=len(rows),source_sha256=RAM_SHA,
                rows=rows,scope="stock ARM completion tail with synthetic RAM and stub callbacks; not full loader",
                finding="nonzero status is normalized for the completion callback, but does not prevent local marker and context updates or the continuation",
                real_callbacks_executed=False,boot_files_generated=False,camera_io=False,sd_io=False)
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--analysis-image",type=Path,required=True)
    ap.add_argument("--dep-dir",type=Path,required=True)
    opt=ap.parse_args()
    print(json.dumps(run(opt.analysis_image,opt.dep_dir),indent=2))
if __name__=="__main__":
    main()
