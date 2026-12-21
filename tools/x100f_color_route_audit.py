"""Exact X100F 2.12 color-policy and RAM-to-software-shadow route audit.
Read-only offline inputs, synthetic ARM memory. No hardware, ISP publication,
firmware modification, SD access, or deployment permission.
"""
import argparse, json, struct, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.x100f_property_dispatch_audit import (Sandbox, SHA, DAT, PACK, FIELDS, WB_FIELDS,
    BASE, LOWER, SHADOW, require, sha, digest, location, conversion_rows, convert_ref)
UNAVAILABLE=0x7fffffff
SENTINEL=0x7ffffffe
MODES=(0x1d,0x1f,0x20,0x24,0x23,0x22,0x21,0x2c)
ROUTES={0x2a:0xc0c2c8,0x1ae:0xc150e0,0x1af:0xc0bbbc,0x1b0:0xc1599c,
        0x1d6:0xc15458,0x1e2:0xc15538,0x1ed:0xc15608,0x1ee:0xc153c0,
        0x1ef:0xc15a34,0x1f0:0xc15acc}
OVERRIDE_FIELDS={0x1ae:0,0x1b0:4,0x1e2:0,0x1ed:4,0x1ee:4,0x1ef:4,0x1f0:4}
WB_SELECTORS=(0,5,6,7,8,9,10,11,1,2,3,4)
def policy_tables(raw):
    modes=raw[0xe4aa34:0xe4aa34+9]
    require(tuple(modes)==MODES+(0x2d,),"context table identity")
    entries={}
    for i in range(512):
        p,k,reserved,ptr=struct.unpack_from("<HBBI",raw,0xe4b760+i*8)
        if ptr==0:
            require(len(entries)==196,"property policy entry count")
            break
        require(p not in entries and 0xe40000<=ptr<0xe60000 and ptr%4==0,"table entry")
        entries[p]=(k,ptr)
    else:raise ValueError("missing policy entry terminator")
    tables={}
    for p in (*ROUTES,0x1d7,0x1d8,0x1f1,0x15,0x210):
        if p not in entries:tables[p]=None;continue
        k,ptr=entries[p];require(k==0,"unsupported policy table type")
        rows=[]
        for j in range(128):
            pos=ptr+12*j;require(pos+12<=0xe60000,"table row bounds")
            v,flags=struct.unpack_from("<I8s",raw,pos)
            if v==SENTINEL:break
            require(all(f<=4 for f in flags),"unknown policy flag")
            rows.append((v,tuple(flags)))
        else:raise ValueError("missing policy row sentinel")
        require(len({v for v,_ in rows})==len(rows),"duplicate color policy value")
        tables[p]=rows
    return tables
def policy_ref(rows,mode,value):
    if rows is None or mode not in MODES:return 0,UNAVAILABLE,0,0
    i=MODES.index(mode)
    f=next((flags[i] for v,flags in rows if v==value),0)
    default=next((v for v,flags in rows if flags[i] in (2,4)),UNAVAILABLE)
    return int(f in (1,2,3,4)),default,int(f in (3,4)),int(any(flags[i] in (3,4) for _,flags in rows))
def override_ref(mode,prop,v):
    if mode in (0x1d,0x1f,0x20):
        if prop in OVERRIDE_FIELDS:return OVERRIDE_FIELDS[prop]
        if prop==0x1d6 and mode==0x20:return 0
        if prop==0x1f1 and mode in (0x1d,0x1f):return 0
    return v
def resolved(rows,mode,prop,value,override_enabled):
    allowed,default,_,forced=policy_ref(rows,mode,value)
    require(not forced,"forced selection requires separate qualification")
    v=value if allowed else default
    if override_enabled:v=override_ref(mode,prop,v)
    return v
def projection_eligible(mode, prop, requested, effective, conversion_error, allowed, forced):
    """Offline numeric projection only; never authorization to write or apply.
    All arguments must come from independently validated route evidence.
    """
    return (type(mode) is int and mode in MODES and type(prop) is int
            and prop in ROUTES and type(requested) is int
            and type(effective) is int and 0 <= requested <= 255
            and requested == effective and conversion_error is False
            and allowed == 1 and forced == 0)

def wb_projection_eligible(mode, wb, r, b, effective_r, effective_b, tables):
    if (type(mode) is not int or mode not in MODES or type(wb) is not int
        or not 0 <= wb < len(WB_SELECTORS) or WB_SELECTORS[wb] in (1,2,3)
        or type(r) is not int or type(b) is not int or not (0<=r<=18 and 0<=b<=18)):
        return False
    rr,bb=(9-r)&0xffffffff,(9-b)&0xffffffff
    for request,effective in ((rr,effective_r),(bb,effective_b)):
        allowed,_,_,forced=policy_ref(tables.get(0x1f1),mode,request)
        if type(effective) is not int or not allowed or forced or request!=effective:
            return False
    return True

class RouteSandbox(Sandbox):
    def __init__(self,raw,u,a):
        super().__init__(raw,u,a);m=self.m
        for lo,hi in ((0xb53000,0xb54000),(0xb57000,0xb58000),(0xbec000,0xbed000),
                      (0xbf6000,0xc0d000),(0xc14000,0xc17000),(0xc19000,0xc1a000)):
            m.mem_map(lo,hi-lo);m.mem_write(lo,raw[lo:hi]);m.mem_protect(lo,hi-lo,u.UC_PROT_READ|u.UC_PROT_EXEC)
        m.mem_map(0xea0000,0x10000);m.mem_write(0xea0000,raw[0xea0000:0xeb0000]);m.mem_protect(0xea0000,0x10000,u.UC_PROT_READ)
        for lo,hi in ((0x1121000,0x1122000),(0x11a9000,0x11aa000),(0x11bd000,0x11be000)):
            m.mem_map(lo,hi-lo,u.UC_PROT_READ|u.UC_PROT_WRITE);m.mem_write(lo,b"\xa5"*(hi-lo));self.ram.append((lo,hi))
    def run(self,addr,args,allowed=(),callbacks=()):
        self.allowed=set(allowed);self.allowed_cb=set(callbacks);self.writes=[];self.calls=[];self.descriptors=[]
        a=self.a;m=self.m
        for reg,val in zip((a.UC_ARM_REG_R0,a.UC_ARM_REG_R1,a.UC_ARM_REG_R2,a.UC_ARM_REG_R3),args):m.reg_write(reg,val)
        m.reg_write(a.UC_ARM_REG_SP,0x30004000);m.reg_write(a.UC_ARM_REG_LR,0x40000000)
        m.emu_start(addr,0x40000000,count=30000)
        require(m.reg_read(a.UC_ARM_REG_PC)==0x40000000 and m.reg_read(a.UC_ARM_REG_SP)==0x30004000,"route instruction bound")
        return m.reg_read(a.UC_ARM_REG_R0)
    def seed(self,mode,override,dr_special=0):
        self.flags(False)
        m=self.m
        m.mem_write(SHADOW,bytes([mode]))
        m.mem_write(0x11a946a,bytes([0 if override else 1]))
        m.mem_write(0x112fa3f,bytes([dr_special]))
        # DR selector: actual stock table entry 4 selects DRANGE property.
        m.mem_write(0x11ac6d0,b"\x01")
        m.mem_write(0x1121e44,b"\x04")
        m.mem_write(0xfae7cc,b"\xa5")
    def route(self,prop,mode,rawvalue,override,tables,conversions,dr_special=0):
        self.seed(mode,override,dr_special)
        # Execute real isolated stock setter (not UI wrapper) then real getter.
        self.property(prop,0,7,rawvalue)
        dest=SHADOW+LOWER[prop][1]
        self.m.mem_write(dest,b"\xa5")
        value,err=convert_ref(conversions[prop],rawvalue,1,3)
        original_converter=value
        # DR source helper returns low byte, then extra condition from actual wrapper.
        if prop==0x1e2:
            value&=255
            if mode==0x20 and dr_special in (2,5,12) and value in (2,3):
                value=policy_ref(tables[prop],mode,value)[1]
        expect=resolved(tables[prop],mode,prop,value,override and prop not in (0x2a,0x1af))
        self.run(ROUTES[prop],[mode,0,0,0],[(dest,1),(0xfae7cc,1)])
        require(not self.calls,"external callback in color route")
        writes=[x for x in self.writes if x[0]==dest]
        require(writes==([] if expect==UNAVAILABLE else [(dest,1,expect&255)]),"shadow result "+str((hex(prop),mode,rawvalue,override,value,expect,writes)))
        require(self.m.mem_read(dest,1)==bytes([0xa5 if expect==UNAVAILABLE else expect&255]),"readback")
        require(self.m.mem_read(location(prop,0,7)[0],1)==bytes([rawvalue]),"active storage changed during route")
        allowed,_,_,forced=policy_ref(tables[prop],mode,original_converter)
        eligible=projection_eligible(mode,prop,original_converter,expect,bool(err),allowed,forced)
        require(not eligible or (not err and bool(writes) and expect==original_converter
            and self.m.mem_read(dest,1)==bytes([original_converter])), "invalid exact projection")
        return dict(projection_eligible=eligible,conversion_error=bool(err),suppressed=expect==UNAVAILABLE,
                    different_from_converted=expect!=value,applied_even_if_bad=bool(err and writes),
                    expected=expect)
    def wb_route(self,mode,wb,r,b,override,tables):
        self.seed(mode,override)
        # 12 nonuniform R/B canaries identify exactly which input mode was selected.
        vals=[((i*3+2)%19,(i*5+7)%19) for i in range(12)]
        index=WB_SELECTORS[wb];vals[index]=(r,b)
        for i,(rv,bv) in enumerate(vals):
            self.m.mem_write(location(0x1f3+i,0,7)[0],bytes([rv]))
            self.m.mem_write(location(0x200+i,0,7)[0],bytes([bv]))
        self.m.mem_write(SHADOW+0x40,b"\xa5"*8)
        expect_r=resolved(tables[0x1f1],mode,0x1f1,(9-r)&0xffffffff,override)
        expect_b=resolved(tables[0x1f1],mode,0x1f1,(9-b)&0xffffffff,override)
        self.run(0xc151c0,[mode,wb,0,0],[(SHADOW+0x40+i,1) for i in range(8)]+[(0xfae7cc,1)])
        expect=bytearray(b"\xa5"*8)
        for i in range(4):
            if expect_r!=UNAVAILABLE:expect[2*i]=expect_r&255
            if expect_b!=UNAVAILABLE:expect[2*i+1]=expect_b&255
        require(self.m.mem_read(SHADOW+0x40,8)==expect,"WB software route "+str((mode,wb,r,b,override,expect,bytes(self.m.mem_read(SHADOW+0x40,8)))))
        require(not self.calls,"WB external call")
        for i,(rv,bv) in enumerate(vals):
            require(self.m.mem_read(location(0x1f3+i,0,7)[0],1)==bytes([rv]) and self.m.mem_read(location(0x200+i,0,7)[0],1)==bytes([bv]),"WB storage side effect")
        changed=expect_r!=((9-r)&0xffffffff) or expect_b!=((9-b)&0xffffffff)
        eligible=wb_projection_eligible(mode,wb,r,b,expect_r,expect_b,tables)
        require(not eligible or (not changed and mode in MODES and WB_SELECTORS[wb] not in (1,2,3)),
                "invalid WB projection")
        return changed,eligible
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("image","dat","deps","out","ghidra"):p.add_argument("--"+n,type=Path,required=True)
    q=p.parse_args();q.out.mkdir(parents=True,exist_ok=False)
    raw=q.image.read_bytes();require(len(raw)==44969984 and sha(raw)==SHA and digest(q.dat)==DAT and digest(ROOT/"standalone/recipe_pack.py")==PACK,"exact input identity")
    sys.path.insert(0,str(q.deps));import unicorn as u;from unicorn import arm_const as a
    tables=policy_tables(raw);conv={p:conversion_rows(raw,p)[1] for p in ROUTES}
    m=RouteSandbox(raw,u,a);policy_cases=policy_calls=0
    report={}
    for prop,rows in tables.items():
        n=0;vals=({v for v,_ in rows} if rows is not None else set())|{0,1,0xff,0xffffffff,UNAVAILABLE,0x1234}
        for mode in (*MODES,0x2d,0xff):
            for v in vals:
                expected=policy_ref(rows,mode,v)
                obs=tuple(m.run(f,[mode,prop,v,0]) for f in (0xb53470,0xb53480,0xb534a0,0xb534b0))
                require(obs==expected,"policy mismatch "+str((mode,prop,v,obs,expected)))
                n+=1
        report[hex(prop)]={"policy_rows":0 if rows is None else len(rows),"policy_cases":n}
        policy_cases+=n;policy_calls+=4*n
    print("policy table comparison PASS",policy_cases,flush=True)
    route_cases=changes=blocked=bad=eligible_count=0
    for prop in ROUTES:
        n=diff=suppressed=invalid=eligible=0
        vals={row[0] for row in conv[prop] if row[0]<256}|{255}
        for mode in (*MODES,0x2d,0xff):
            for v in vals:
                for override in (False,True):
                    for extra in ((0,2,5,12) if prop==0x1e2 and mode==0x20 else (0,)):
                        r=m.route(prop,mode,v,override,tables,conv,extra);n+=1
                        diff+=r["different_from_converted"];suppressed+=r["suppressed"];invalid+=r["applied_even_if_bad"]
                        eligible+=r["projection_eligible"]
                        require(not (r["projection_eligible"] and (r["conversion_error"] or r["different_from_converted"] or r["suppressed"])),"guard failed")
        report[hex(prop)].update(route_cases=n,modified_or_suppressed=diff,suppressed=suppressed,invalid_converter_flag_but_shadow_written=invalid,projection_eligible=eligible,projection_refused=n-eligible)
        route_cases+=n;changes+=diff;blocked+=suppressed;bad+=invalid;eligible_count+=eligible
        print("route PASS",hex(prop),n,"changed",diff,flush=True)
    wb_cases=wb_changed=wb_eligible=0
    for mode in (*MODES,0x2d,0xff):
        for wb in range(12):
            for rv,bv in ((0,18),(3,15),(9,9),(15,3),(18,0)):
                for override in (False,True):
                    changed,eligible=m.wb_route(mode,wb,rv,bv,override,tables);wb_changed+=changed;wb_eligible+=eligible;wb_cases+=1
    print("WB path PASS",wb_cases,flush=True)
    # Independent compare on the Ghidra read-only report: do not export pseudocode.
    rows=q.ghidra.read_text().splitlines()
    require(len(rows)==23 and all(x.split()[4]=="true" for x in rows[1:]),"Ghidra focused report incomplete")
    require(digest(q.image)==SHA and digest(q.dat)==DAT and digest(ROOT/"standalone/recipe_pack.py")==PACK,"input modified")
    result=dict(host="MSI",hardware="NOT_RUN",policy_contexts=list(MODES),policy_cases=policy_cases,actual_policy_calls=policy_calls,
        route_cases=route_cases,route_modified_or_suppressed=changes,route_suppressed=blocked,
        invalid_converter_flag_but_shadow_written=bad,wb_route_cases=wb_cases,wb_modified_or_suppressed=wb_changed,
        route_projection_eligible=eligible_count,route_projection_refused=route_cases-eligible_count,
        wb_projection_eligible=wb_eligible,wb_projection_refused=wb_cases-wb_eligible,
        projection_only_no_native_permission=True,
        properties=report,ghidra_functions=22,ghidra_summary_sha256=digest(q.ghidra),actual_isp_hardware_publication=False,
        qualified_native_adapter=False,physical_test_authorized=False,sd_write=False,camera_write=False,boot_image=False,
        stock_and_packer_unchanged=True)
    (q.out/"result.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k!="properties"},indent=2))
if __name__=="__main__":main()

