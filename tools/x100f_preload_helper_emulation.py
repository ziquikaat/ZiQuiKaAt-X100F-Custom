"""Execute the pinned public XPP preload helper in synthetic ARM RAM only.

No camera, SD, MMIO, stock firmware image, boot payload or binary output.
The cache routine is a synthetic BX LR stub, NOT the camera cache routine.
"""
import argparse
import hashlib
import json
import struct
import sys
import time
from pathlib import Path

ASSET_SHA="f72208783d91c4f2020511a782fdca92f3573eb6ea2736831b643bcbd6d899a9"
LAYOUT_SHA="ab0b52048b11261fed7de6b49d142369e355cba0193fa163d3d592b00183bfce"
CACHE=0x00300000
FLAGS=0x00400000
RETURN=0x00500000
STACK=0x00600000
SP=STACK+0x800
PAGE=0x1000

def check(ok,msg):
    if not ok:
        raise RuntimeError(msg)

def run(asset,layout,depdir):
    sys.path.insert(0,str(depdir))
    import unicorn as uc
    from unicorn import arm_const as a
    data=asset.read_bytes()
    ly=layout.read_bytes()
    check(hashlib.sha256(data).hexdigest()==ASSET_SHA and len(data)==80,"public helper mismatch")
    check(hashlib.sha256(ly).hexdigest()==LAYOUT_SHA,"layout mismatch")
    spec=json.loads(ly)
    check(spec=={"schema":4,"link_address":1048576,"size":80,"config":68,"preloaded":0,"config_reference":64},"unexpected helper layout")
    check(struct.unpack_from("<I",data,64)[0]==0x100000+68,"original config pointer")
    saved=[a.UC_ARM_REG_R3,a.UC_ARM_REG_R4,a.UC_ARM_REG_R5,a.UC_ARM_REG_R6,a.UC_ARM_REG_R7,a.UC_ARM_REG_R8,a.UC_ARM_REG_R9,a.UC_ARM_REG_R10,a.UC_ARM_REG_R11]
    def fixture(placement, combos):
        m=uc.Uc(uc.UC_ARCH_ARM,uc.UC_MODE_ARM|uc.UC_MODE_LITTLE_ENDIAN)
        for where,prot in [(placement,uc.UC_PROT_ALL),(CACHE,uc.UC_PROT_ALL),(FLAGS,uc.UC_PROT_READ),(RETURN,uc.UC_PROT_READ|uc.UC_PROT_EXEC),(STACK,uc.UC_PROT_READ|uc.UC_PROT_WRITE)]:
            m.mem_map(where,PAGE,prot)
        # Four pointer fields changed only in synthetic RAM, never emitted to disk.
        code=bytearray(data)
        struct.pack_into("<4I",code,64,placement+68,CACHE,FLAGS,FLAGS+1)
        m.mem_write(placement,bytes(code))
        m.mem_write(CACHE,struct.pack("<I",0xe12fff1e)) # mock BX LR
        m.mem_protect(placement,PAGE,uc.UC_PROT_READ|uc.UC_PROT_EXEC)
        m.mem_protect(CACHE,PAGE,uc.UC_PROT_READ|uc.UC_PROT_EXEC)
        cache_calls=[]; abnormal=[]
        def cache_cb(emu,address,size,_):
            cache_calls.append(emu.reg_read(a.UC_ARM_REG_R0))
        def mem_cb(emu,access,address,size,value,_):
            allowed=(SP-8<=address and address+size<=SP)
            if access==uc.UC_MEM_READ:
                allowed=allowed or (placement+64<=address and address+size<=placement+80) or (FLAGS<=address and address+size<=FLAGS+2)
            if not allowed:
                abnormal.append((access,address,size))
                emu.emu_stop()
        m.hook_add(uc.UC_HOOK_CODE,cache_cb,begin=CACHE,end=CACHE)
        m.hook_add(uc.UC_HOOK_MEM_READ|uc.UC_HOOK_MEM_WRITE,mem_cb)
        passes=accepted=rejected=0
        for enabled,preloaded in combos:
            cache_calls.clear(); abnormal.clear()
            m.mem_write(FLAGS,bytes((enabled,preloaded)))
            m.mem_write(SP-16,b"\xA5"*16+b"\x5A"*16)
            for reg,val in zip(saved,[0x12345678+i for i in range(len(saved))]): m.reg_write(reg,val)
            m.reg_write(a.UC_ARM_REG_SP,SP)
            m.reg_write(a.UC_ARM_REG_LR,RETURN)
            m.reg_write(a.UC_ARM_REG_R0,0x13579bdf)
            m.emu_start(placement,RETURN,timeout=0,count=32)
            ok=enabled==1 and preloaded==1
            check(not abnormal,"unexpected memory access")
            check(m.reg_read(a.UC_ARM_REG_PC)==RETURN,"did not return to sentinel")
            check(m.reg_read(a.UC_ARM_REG_R0)==(0 if ok else 0xffffff01),"return status")
            check(cache_calls==([0x13579bdf] if ok else []),"unexpected cache call")
            check(m.reg_read(a.UC_ARM_REG_SP)==SP,"stack pointer changed")
            check(all(m.reg_read(reg)==0x12345678+i for i,reg in enumerate(saved)),"saved register changed")
            check(m.mem_read(SP-16,8)==b"\xA5"*8 and m.mem_read(SP,16)==b"\x5A"*16,"stack canary changed")
            passes+=1; accepted+=int(ok); rejected+=int(not ok)
            if passes%8192==0: print(f"completed {passes} cases",file=sys.stderr,flush=True)
        return {"placement":hex(placement),"cases":passes,"accepted":accepted,"rejected":rejected,"unexpected_memory_access":0,"cache_stub_only":True,"return_stack_saved_register_checks":"PASS"}
    t=time.perf_counter()
    # Full Cartesian gate test, including non-boolean byte values.
    f1=fixture(0x00100000,((x,y) for x in range(256) for y in range(256)))
    f2=fixture(0x00200000,((x,y) for x in (0,1,255) for y in (0,1,255)))
    check(f1["cases"]==65536 and f1["accepted"]==1 and f2["cases"]==9 and f2["accepted"]==1,"coverage")
    check(hashlib.sha256(asset.read_bytes()).hexdigest()==ASSET_SHA,"original helper changed")
    return {"tool":"Unicorn "+uc.__version__,"asset_sha256":ASSET_SHA,"layout_sha256":LAYOUT_SHA,
            "scenarios":[f1,f2],"total_executed":f1["cases"]+f2["cases"],
            "scope":"isolated public ARM helper; synthetic flags/cache callback/stack, not actual boot",
            "camera_cache_routine_executed":False,"boot_files_generated":False,"camera_io":False,"sd_io":False,
            "elapsed_seconds":round(time.perf_counter()-t,3),"result":"PASS_HELPER_ONLY"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--asset",type=Path,required=True)
    p.add_argument("--layout",type=Path,required=True)
    p.add_argument("--dep-dir",type=Path,required=True)
    args=p.parse_args()
    print(json.dumps(run(args.asset,args.layout,args.dep_dir),indent=2))
if __name__=="__main__":
    main()
