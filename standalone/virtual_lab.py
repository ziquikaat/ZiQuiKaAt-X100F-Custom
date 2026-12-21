"""ZiQuiKaAt-FujiOS Virtual Lab: original ARM guest, virtual peripherals only."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
import time
import run_recipe_arm_v2_test as base

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
TOOLCHAINS=ROOT.parent/(ROOT.name+"-scratch")/"toolchains"
ZIG=TOOLCHAINS/"zig-0.15.2"/"zig-x86_64-windows-0.15.2"/"zig.exe"
DEPS=TOOLCHAINS/"arm-emulation-20261217"/"site"
PACK=ROOT/"local-vault"/"host-extended-107.zqf"
PACK_HASH="3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028"
UNITS=("recipe_core","recipe_apply","recipe_compact","recipe_picker","recipe_arm_memory","recipe_scene","virtual_lab_guest")
KEYS=("rc","opened","locked","preview","shooting","count","position","first","rows_count","selected","active","iso","shown","cleared","writes","commits","revoked","protected")
RESULT={0:"Shooting",1:"Library ready",2:"Temporary preview",3:"Applied in guest RAM",-1:"Busy",-2:"Unbound",-3:"Virtual media unavailable",-4:"Rejected",-5:"Preview required",-6:"Preview failed",-7:"ISO unresolved",-8:"ISO too low for DR",-9:"Locked: virtual recovery required",-10:"Rolled back",-11:"Invalid event",-12:"Quick recipe unavailable"}
def decode(data):
    if len(data)!=1024:raise ValueError("bad guest mailbox size")
    head=struct.unpack_from("<Ii17I",data)
    if head[0]!=0x564d3031 or head[9]>7:raise ValueError("bad guest mailbox")
    s=dict(zip(KEYS,head[1:]))
    s["fields"]=list(data[80:93]);s["candidate"]=list(data[96:192]);s["digest"]=data[192:224].hex()
    rows=[]
    for i in range(s["rows_count"]):
        off=256+i*84;ident,highlight,active,n=data[off:off+4]
        if n>80 or not ident:raise ValueError("bad guest row")
        rows.append(dict(id=ident,highlight=bool(highlight),active=bool(active),name=data[off+4:off+4+n].decode("utf-8")))
    s["rows"]=rows
    return s
def build_guest(zig):
    # Builds an original-code test ELF in an OS temp directory, never a boot file.
    previous=base.UNITS
    try:
        base.UNITS=UNITS
        with tempfile.TemporaryDirectory(prefix="zq-virtual-lab-") as tmp:return base.build(zig.resolve(),Path(tmp))
    finally:base.UNITS=previous
def backend(deps):
    sys.path.insert(0,str(deps.resolve()))
    import unicorn
    if not Path(unicorn.__file__).resolve().is_relative_to(deps.resolve()):raise RuntimeError("Unexpected Unicorn location")
    return unicorn
class VirtualCamera:
    def __init__(self,u,raw,blob):
        from unicorn import arm_const
        self.u=u;self.arm=arm_const;self.raw=raw;self.blob=blob;self.failed=False
        self.entry,parts=base.segments(raw)
        self.m=u.Uc(u.UC_ARCH_ARM,u.UC_MODE_ARM)
        for addr,n,flags,p in parts:
            self.m.mem_map(addr,n)
            if p:self.m.mem_write(addr,p)
            self.m.mem_protect(addr,n,u.UC_PROT_READ | (u.UC_PROT_EXEC if flags==5 else u.UC_PROT_WRITE))
        self.m.mem_map(base.INPUT0,0x8000);self.m.mem_write(base.INPUT0,blob);self.m.mem_protect(base.INPUT0,0x8000,u.UC_PROT_READ)
        self.m.mem_map(base.INPUT1,0x1000,u.UC_PROT_READ|u.UC_PROT_WRITE)
        self.m.mem_map(base.STACK,base.STACK_BYTES,u.UC_PROT_READ|u.UC_PROT_WRITE)
        self.m.mem_map(base.STOP,base.PAGE,u.UC_PROT_READ|u.UC_PROT_EXEC)
        self.m.mem_write(base.STACK,b"\xa5"*64)
        self.events=0;self.state=self.event(0)
    def event(self,op,arg=0):
        if self.failed:raise RuntimeError("Guest halted: create an independently new virtual session.")
        if not 0<=op<=10 or not 0<=arg<=12800:raise ValueError("Invalid virtual event")
        a=self.arm
        # Reset only call ABI registers; guest globals remain in virtual RAM.
        sp=base.STACK+base.STACK_BYTES-16
        for reg,v in ((a.UC_ARM_REG_R0,base.INPUT0),(a.UC_ARM_REG_R1,len(self.blob)),(a.UC_ARM_REG_R2,op),(a.UC_ARM_REG_R3,arg),(a.UC_ARM_REG_SP,sp),(a.UC_ARM_REG_LR,base.STOP)):
            self.m.reg_write(reg,v)
        self.m.mem_write(base.INPUT1,bytes(1024))
        try:
            self.m.emu_start(self.entry,base.STOP,timeout=3_000_000,count=25_000_000)
            if self.m.reg_read(a.UC_ARM_REG_PC)!=base.STOP or self.m.reg_read(a.UC_ARM_REG_R0)!=0x5a564d31 or self.m.reg_read(a.UC_ARM_REG_SP)!=sp:raise RuntimeError("Guest did not return with a balanced call frame")
            if bytes(self.m.mem_read(base.STACK,64))!=b"\xa5"*64:raise RuntimeError("Guest stack guard touched")
            self.state=decode(bytes(self.m.mem_read(base.INPUT1,1024)));self.events+=1
            return self.state
        except Exception:
            self.failed=True;raise
    def intact(self):return bytes(self.m.mem_read(base.INPUT0,len(self.blob)))==self.blob
def require(condition,message):
    if not condition:raise RuntimeError(message)
def qa(u,raw,blob,count,all_recipes):
    camera=VirtualCamera(u,raw,blob);base_state=camera.state
    require(base_state["shooting"]==1,"initial shooting")
    s=camera.event(1);require(s["rc"]==1 and s["count"]==count and s["shooting"]==0,"Fn3 library")
    require(camera.event(4)["rc"]==-5,"OK without preview rejected")
    s=camera.event(3);require(s["rc"]==2 and s["writes"]==0 and s["fields"]==base_state["fields"],"preview isolated")
    require(camera.event(4,1)["rc"]==2 and camera.state["writes"]==0,"repeat not applied")
    s=camera.event(5);require(s["rc"]==0 and s["shooting"] and s["fields"]==base_state["fields"],"cancel restored")
    s=camera.event(1);require(s["count"]==count,"reopen")
    if count==107:
        s=camera.event(6,3);require(s["rc"]==2 and s["selected"]==7,"native monochrome quick shortcut")
        require(camera.event(5)["rc"]==0,"cancel shortcut")
    else:camera.event(5)
    applied=[]
    camera=VirtualCamera(u,raw,blob)
    for i in range(1,(count if all_recipes else min(count,8))+1):
        s=camera.event(1);require(s["rc"]==1,f"open {i}")
        s=camera.event(3 if i==1 else 2,0 if i==1 else 1);require(s["rc"]==2 and s["selected"]==i,f"preview {i}")
        want=s["candidate"][1:14];prior=s["writes"]
        s=camera.event(4);require(s["rc"]==3 and s["shooting"] and s["active"]==i and s["fields"]==want and s["writes"] in (prior,prior+1) and s["protected"] and s["digest"]==base_state["digest"],f"commit {i}")
        applied.append(i)
    require(camera.intact(),"immutable guest media")
    ev=camera.events
    camera=VirtualCamera(u,raw,blob);camera.event(1);camera.event(3)
    s=camera.event(8);require(s["rc"]==-3 and not s["preview"] and s["writes"]==0,"media removal")
    camera=VirtualCamera(u,raw,blob);camera.event(1);camera.event(3);camera.event(9,1)
    s=camera.event(5);require(s["locked"] and not s["shooting"] and s["writes"]==0,"failed clear locks")
    camera=VirtualCamera(u,raw,blob);camera.event(1);camera.event(3);camera.event(9,2)
    s=camera.event(4);require(s["locked"] and not s["shooting"],"failed confirm locks")
    # A known DR200/400 recipe must refuse staging and applying at ISO 100.
    dr_ids=sorted(blob[i] for i in range(16,len(blob),96) if blob[i+3]>=2)
    iso_checked=False
    if dr_ids:
        camera=VirtualCamera(u,raw,blob);camera.event(7,100);camera.event(1)
        s=camera.event(3)
        for _ in range(count):
            if s["selected"]==dr_ids[0]:break
            s=camera.event(2,1)
        require(s["selected"]==dr_ids[0] and s["rc"]==-8 and not s["preview"],"low ISO blocks DR preview")
        s=camera.event(4);require(s["rc"]==-5 and s["writes"]==0,"low ISO blocks apply");iso_checked=True
    return {"iso_guard_checked":iso_checked,"catalog_count":count,"applied_recipes":len(applied),"guest_calls_apply_loop":ev,"virtual_preview_cancel_repeat_quick_media_fault":"PASS","immutable_pack":True,"native_arm_guest":True,"hardware":False}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--zig",type=Path,default=ZIG);p.add_argument("--deps",type=Path,default=DEPS);p.add_argument("--qa",action="store_true");p.add_argument("--all",action="store_true");p.add_argument("--capacity",action="store_true");p.add_argument("--report",type=Path);p.add_argument("--ui-smoke",action="store_true");a=p.parse_args()
    blob=base.read_input(PACK)
    if hashlib.sha256(blob).hexdigest()!=PACK_HASH:raise RuntimeError("Recipe bundle identity mismatch")
    print("Compiling original FujiOS ARM guest in temporary host directory...",flush=True)
    raw=build_guest(a.zig);u=backend(a.deps);t=time.monotonic()
    if a.qa:
        result=qa(u,raw,blob,107,a.all)
        if a.capacity:
            synthetic=base.v2.pack([base.recipe(i,base.v2.KELVIN[(i-1)%31],-9 if i%2 else 9,9 if i%2 else -9) for i in range(255,0,-1)])
            result["capacity_255"]=qa(u,raw,synthetic,255,True)
        result.update(seconds=round(time.monotonic()-t,3),guest_sha256=hashlib.sha256(raw).hexdigest(),pack_sha256=PACK_HASH,full_camera_emulated=False,real_isp=False,sd_boot=False)
        if a.report:
            with a.report.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2);f.write("\n")
        print(json.dumps(result,indent=2),flush=True)
    else:
        from virtual_lab_ui import run
        run(VirtualCamera(u,raw,blob),smoke=a.ui_smoke)
    require(PACK.read_bytes()==blob,"Host pack changed")
if __name__=="__main__":main()
