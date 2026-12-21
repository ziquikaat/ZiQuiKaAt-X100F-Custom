"""Isolated exact stock film-menu subtype branch audit; no backend executed."""
import argparse,json,sys,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.x100f_color_route_audit import RouteSandbox
from tools.x100f_property_dispatch_audit import SHA,DAT,PACK,SHADOW,location,sha,digest,require,conversion_rows,convert_ref
def expected_branch(selector,raw,internal,remembered,remembered_internal,remembered_error):
    """Independent selected-branch contract, NOT menu scene-ID semantics.
    The selector is an internal dispatch argument, not a shooting-mode label.
    """
    if selector in (7,15):
        return remembered_internal,[(0x1d6,remembered,0)],remembered_error
    if 8<=selector<=11:
        return internal,[(0x1d8,raw,0),(0x1d6,raw,0)],0
    if 16<=selector<=19:
        return internal,[(0x1d7,raw,0),(0x1d6,raw,0)],0
    return internal,[(0x1d6,raw,0)],0
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for name in ("image","dat","deps","out"):ap.add_argument("--"+name,type=Path,required=True)
    q=ap.parse_args()
    raw=q.image.read_bytes();require(sha(raw)==SHA and digest(q.dat)==DAT and digest(ROOT/"standalone/recipe_pack.py")==PACK,"input mismatch")
    q.out.mkdir(parents=True,exist_ok=False)
    sys.path.insert(0,str(q.deps));import unicorn as u;from unicorn import arm_const as a
    m=RouteSandbox(raw,u,a);uc=m.m
    uc.mem_map(0x14bf000,0x1000);uc.mem_write(0x14bf000,raw[0x14bf000:0x14c0000])
    uc.mem_protect(0x14bf000,0x1000,u.UC_PROT_READ|u.UC_PROT_EXEC)
    dest=SHADOW+0x57
    wrapper=0xb51098;tail=0xc161d8
    calls=[]
    def intercepted(uc,addr,size,user):
        calls.append((addr,uc.reg_read(a.UC_ARM_REG_R0),uc.reg_read(a.UC_ARM_REG_R1),uc.reg_read(a.UC_ARM_REG_R2)))
        # Stop before either stock function executes. No real state changes,
        # persistence backend, scheduler, or publication operation.
        uc.reg_write(a.UC_ARM_REG_R0,1)
        uc.reg_write(a.UC_ARM_REG_PC,uc.reg_read(a.UC_ARM_REG_LR))
    for f in (wrapper,tail):uc.hook_add(u.UC_HOOK_CODE,intercepted,begin=f,end=f)
    base=conversion_rows(raw,0x1d6)[1];n=wrapper_calls=remembered_cases=invalid_written=0
    tests=[]
    for selector in (7,15):
        for remembered in (0,7,8,9,10,14,15,16,17,255):
            for requested in (7,14):
                tests.append((selector,requested,remembered))
    for selector in range(6,21):
        if selector in (7,15):continue
        for requested in (0,7,8,9,10,14,15,16,17):tests.append((selector,requested,17))
    for selector,request,remember in tests:
        m.seed(0x24,False)
        sub=0x1d8 if selector==7 else 0x1d7
        for p,v in ((0x1d6,0),(0x1d7,remember if sub==0x1d7 else 14),(0x1d8,remember if sub==0x1d8 else 7)):
            m.property(p,0,7,v)
        storage={p:bytes(uc.mem_read(location(p,0,7)[0],1)) for p in (0x1d6,0x1d7,0x1d8)}
        requested,err=convert_ref(base,request,1,3);require(err==0,"request fixture")
        ri,re=convert_ref(conversion_rows(raw,sub)[1],remember,1,3)
        expected,wrappers,flag=expected_branch(selector,request,requested,remember,ri,re)
        calls.clear();m.allowed={(dest,1),(0xfae7cc,1)};m.allowed_cb=set();m.writes=[];m.calls=[]
        uc.mem_write(dest,b"\xa5");uc.mem_write(0xfae7cc,b"\xa5")
        for reg,val in ((a.UC_ARM_REG_R5,selector),(a.UC_ARM_REG_R6,request),(a.UC_ARM_REG_R7,requested),
                        (a.UC_ARM_REG_R10,request),(a.UC_ARM_REG_SP,0x30004000)):
            uc.reg_write(reg,val)
        uc.emu_start(0x14bfd04,0x14c4420,count=1000)
        require(uc.reg_read(a.UC_ARM_REG_PC)==0x14c4420 and uc.reg_read(a.UC_ARM_REG_SP)==0x30004000,"bounded fragment did not complete")
        require(not m.calls,"unexpected callback")
        require(calls[:-1]==[(wrapper,*x) for x in wrappers] and calls[-1][0:2]==(tail,0),"wrapper/tail trace disagreement")
        require(bytes(uc.mem_read(dest,1))==bytes([expected&255]),"film shadow value mismatch")
        require(all(bytes(uc.mem_read(location(p,0,7)[0],1))==v for p,v in storage.items()),"intercepted branch changed stored values")
        require(uc.mem_read(0xfae7cc,1)[0]==(flag if selector in (7,15) else 0xa5),"converter flag mismatch")
        n+=1;wrapper_calls+=len(wrappers);remembered_cases+=selector in (7,15)
        invalid_written+=bool(flag and (dest,1,expected&255) in m.writes)
    require(digest(q.image)==SHA and digest(q.dat)==DAT and digest(ROOT/"standalone/recipe_pack.py")==PACK,"input changed")
    result=dict(actual_ARM_fragment_cases=n,remembered_subtype_cases=remembered_cases,intercepted_bank_zero_wrapper_calls=wrapper_calls,
        invalid_remembered_value_shadow_writes=invalid_written,intercepted_followup_calls=n,actual_persistence_executed=False,
        actual_ISP_verified=False,menu_selector_input_origin_unqualified=True,physical_camera="NOT_RUN",
        native_adapter_qualified=False,sd_write=False,camera_write=False,boot_image=False,stock_and_packer_unchanged=True)
    (q.out/"result.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
