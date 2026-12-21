"""Read-only X100F 2.12 stock property-dispatch audit.
Runs exact bounded stock ARM routines with synthetic RAM in Unicorn.
Never calls a physical camera, never patches a firmware image, never writes SD.
Native encodings, actual ISP behavior and runtime locking remain unqualified.
"""
import argparse, hashlib, json, struct, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SHA="0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5"
DAT="c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89"
PACK="5375b9e1d0602113f70dc3810855a93d7b0c213abb09095d8ee70d766edff4d6"
# Exact-model catalog labels; AFALL is only a negative control, never a recipe field.
FIELDS={
 0x2a:("GRAIN",0x131,0x35),0x1ae:("WB",0xfe,8),0x1af:("WB_KELVIN",0xff,9),
 0x1b0:("NR",0x118,0x22),0x1d6:("FILM_SIM",0x122,0x29),
 0x1d7:("FILM_SIM_ACROS",0x123,0x2a),0x1d8:("FILM_SIM_MONO",0x124,0x2b),
 0x1e2:("DRANGE",0x12b,0x2c),0x1ed:("STILLCOLOR",0x12c,0x30),
 0x1ee:("SHARPNESS",0x12e,0x32),0x1ef:("HIGHLIGHT",0x12f,0x33),
 0x1f0:("SHADOW",0x130,0x34),0x210:("AFALL_FLG",0x136,0x3a)}
WB_NAMES=("AUTO","CUSTOM","CUSTOM2","CUSTOM3","KELVIN","CLEAR","CLOUDY","F_LAMP1","F_LAMP2","F_LAMP3","BULB","UNDERWATER")
WB_FIELDS={prop:("WB_TUNING_"+axis+"_"+name,0x100+2*i+j)
           for i,name in enumerate(WB_NAMES) for j,(base,axis) in enumerate(((0x1f3,"R"),(0x200,"B"))) for prop in (base+i,)}
# Independent stock software parameter shadow (not a hardware ISP register map).
LOWER={
 0x2a:(0xbf4aa8,0x4d2,0xb5de60),0x1ae:(0xbf08f4,0x3e,0xb58e94),
 0x1af:(0xbf0994,0x3f,0xb58e94),0x1b0:(0xbf14d4,0x3b6,0xb5d458),
 0x1d6:(0xbf4b48,0x57,0xb5a048),0x1e2:(0xbf4cb0,0x58,0xb5a1d4),
 0x1ed:(0xbf1e34,0x59,0xb5a270),0x1ee:(0xbf1574,0x50,0xb59a60),
 0x1ef:(0xbf5614,0x4cc,0xb5db7c),0x1f0:(0xbf56b4,0x4cd,0xb5dc54)}
SHADOW=0x112f560
CAT_SHA="78a14b096e40b1b314ad25fa71f091955c547f41f47f48ac334b32357e04cde3"
UNSUPPORTED=0x7ffffffe
def is_recipe_property(prop):return (prop in FIELDS and prop!=0x210) or (prop in WB_FIELDS and "CUSTOM" not in WB_FIELDS[prop][0])
BASE,CBANK,MIRROR,CMIRROR,STRIDE=0x1122e2c,0x1123d70,0xfad0a0,0xfadfe4,0x1728
def require(cond,msg):
    if not cond:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(p):return sha(p.read_bytes())
def location(prop,bank,slot):
    require(type(prop) is int and (prop in FIELDS or prop in WB_FIELDS) and type(bank) is int and bank in (0,1) and type(slot) is int and 0<=slot<=7,"unqualified property/bank/slot")
    if prop in WB_FIELDS:
        _,off=WB_FIELDS[prop]
        return BASE+off+bank*STRIDE,MIRROR+off if bank==0 else None
    _,live,custom=FIELDS[prop]
    return ((BASE+live if slot==7 else CBANK+slot*256+custom)+STRIDE*bank,
            (MIRROR+live if slot==7 else CMIRROR+slot*256+custom) if bank==0 else None)
def analyze_cfg(raw,p,c,arm):
    def traverse(start,lo,hi):
        todo=[start];seen=set();calls=set();returns=0
        while todo:
            addr=todo.pop()
            if addr in seen:continue
            require(lo<=addr<hi and addr%4==0,"CFG leaves dispatcher region")
            i=next(c.disasm(raw[addr:addr+4],addr),None);require(i is not None,"decode failure")
            seen.add(addr)
            if i.id in (arm.ARM_INS_BL,arm.ARM_INS_BLX):
                require(i.operands[0].type==arm.ARM_OP_IMM,"indirect call")
                calls.add(i.operands[0].imm);todo.append(addr+4)
            elif i.id==arm.ARM_INS_B and i.operands[0].type==arm.ARM_OP_IMM:
                todo.append(i.operands[0].imm)
                if i.cc!=arm.ARM_CC_AL:todo.append(addr+4)
            elif i.id==arm.ARM_INS_BX or (i.id in (arm.ARM_INS_POP,arm.ARM_INS_LDM) and "pc" in i.op_str):
                returns+=1
                if i.cc!=arm.ARM_CC_AL:todo.append(addr+4)
            else:
                require("pc" not in [i.reg_name(x) for x in i.regs_access()[1]],"unqualified indirect branch")
                todo.append(addr+4)
            require(len(seen)<=400,"CFG instruction bound")
        require(returns>0,"no return")
        return len(seen),sorted(calls)
    setter=struct.unpack_from("<I",raw,0xbb7038+4*(p-1))[0]
    getter=struct.unpack_from("<I",raw,0xbe251c+4*(p-1))[0]
    n,cs=traverse(setter,0xbb8000,0xbe2500);k,cg=traverse(getter,0xbe2500,0xbeb000)
    require(cs==[0xbb6238,0xc1d860] and not cg,"candidate call graph mismatch")
    return dict(setter_target=setter,getter_target=getter,setter_instructions=n,getter_instructions=k,
                setter_calls=cs,getter_calls=cg)
class Sandbox:
    def __init__(self,raw,u,a):
        self.u,self.a=u,a;m=self.m=u.Uc(u.UC_ARCH_ARM,u.UC_MODE_ARM)
        for lo,hi in [(0xbb0000,0xbec000),(0xbef000,0xbf6000),(0xc1d000,0xc1e000),(0xc18000,0xc19000),(0xb51000,0xb53000),(0xb58000,0xb5f000),(0xcd4000,0xcd5000)]:
            m.mem_map(lo,hi-lo);m.mem_write(lo,raw[lo:hi]);m.mem_protect(lo,hi-lo,u.UC_PROT_READ|u.UC_PROT_EXEC)
        for lo,hi in ((0xe40000,0xe60000),(0xf4c000,0xf4e000)):
            m.mem_map(lo,hi-lo);m.mem_write(lo,raw[lo:hi]);m.mem_protect(lo,hi-lo,u.UC_PROT_READ)
        self.ram=[(0x1122000,0x1129000),(0x112f000,0x1130000),(0xfad000,0xfb2000),(0x11ac000,0x11ad000),(0x11b4000,0x11b5000)]
        for lo,hi in self.ram+[(0x30000000,0x30004000)]:
            m.mem_map(lo,hi-lo,u.UC_PROT_READ|u.UC_PROT_WRITE);m.mem_write(lo,b"\xa5"*(hi-lo))
        self.writes=[];self.calls=[];self.backend_status=(0,0)
        self.allowed=set();self.allowed_cb=set()
        m.hook_add(u.UC_HOOK_MEM_WRITE,self.write_hook)
        for addr in sorted({0xbb6238,0xc1d860,0xcd42f0,0xcd431c,0xbefa84,0xb59238}|{x[2] for x in LOWER.values()}):
            m.hook_add(u.UC_HOOK_CODE,self.stub,begin=addr,end=addr)
        self.flags(False)
    def flags(self,on):
        self.m.mem_write(0x11ace26,b"\0")
        self.m.mem_write(0x11b4cd5,bytes([1 if on else 0]))
        self.m.mem_write(0x11ace25,bytes([1 if on else 0]))
    def write_hook(self,uc,access,address,size,value,data):
        if 0x30000000<=address and address+size<=0x30004000:return
        require((address,size) in self.allowed,"unexpected synthetic write "+hex(address))
        self.writes.append((address,size,value))
    def stub(self,uc,address,size,data):
        require(address in self.allowed_cb,"unexpected callback "+hex(address))
        a=self.a;v=uc.reg_read(a.UC_ARM_REG_R0);self.calls.append(address)
        rc=0
        if address in (0xcd42f0,0xcd431c):
            require(0x30000000<=v and v+12<=0x30004000,"backend descriptor bounds")
            # Only inspect the descriptor, never execute backend or access storage.
            ptr,off,n=struct.unpack("<III",uc.mem_read(v,12))
            self.descriptors.append((address,ptr,off,n))
            require((ptr,off,n)==(0x1122e3c,0xe74,0x10),"backend descriptor mismatch")
            rc=self.backend_status[address==0xcd431c]
        if address==0xbb6238:rc=0xfad040 # synthetic diagnostic-string pointer only
        uc.reg_write(a.UC_ARM_REG_R0,rc&0xffffffff)
        uc.reg_write(a.UC_ARM_REG_PC,uc.reg_read(a.UC_ARM_REG_LR))
    def run(self,addr,args,allowed=(),callbacks=()):
        self.allowed=set(allowed);self.allowed_cb=set(callbacks)
        self.writes=[];self.calls=[];self.descriptors=[]
        a=self.a;m=self.m
        for reg,val in zip((a.UC_ARM_REG_R0,a.UC_ARM_REG_R1,a.UC_ARM_REG_R2,a.UC_ARM_REG_R3),args):m.reg_write(reg,val)
        m.reg_write(a.UC_ARM_REG_SP,0x30004000);m.reg_write(a.UC_ARM_REG_LR,0x40000000)
        m.emu_start(addr,0x40000000,count=5000)
        require(m.reg_read(a.UC_ARM_REG_PC)==0x40000000 and m.reg_read(a.UC_ARM_REG_SP)==0x30004000,"bounded routine return")
        return m.reg_read(a.UC_ARM_REG_R0)
    def property(self,p,bank,slot,v,logging=False):
        dest,mirror=location(p,bank,slot)
        # New synthetic old field; deterministic canary for adjacent and other slots.
        old=(p+bank+slot+v+31)&255;self.m.mem_write(dest,bytes([old]))
        if mirror is not None:self.m.mem_write(mirror,b"\x96")
        allowed=[(dest,1)]+([(mirror,1)] if mirror is not None else [])
        callbacks=[0xbb6238,0xc1d860] if logging else []
        self.flags(logging)
        r=self.run(0xbb6ffc,[p,v,bank,slot],allowed,callbacks)
        expect=[(mirror,1,old)] if mirror is not None else []
        expect.append((dest,1,v&255))
        require(r==1 and self.writes==expect,"setter state/side effect")
        require(self.calls==([0xbb6238,0xbb6238,0xc1d860] if logging else []),"diagnostic callback sequence")
        r=self.run(0xbe2500,[p,bank,0,slot])
        require(r==v&255 and not self.writes and not self.calls,"getter result")
        require(self.m.mem_read(dest,1)==bytes([v&255]),"getter/destination mismatch")
    def lower_property(self,p,v,logging=False):
        addr,off,cb=LOWER[p];dest=SHADOW+off
        self.flags(logging);self.m.mem_write(dest,bytes([(v+1)&255]))
        self.run(addr,[v,0,0,0],[(dest,1)],(cb,0xc1d860) if logging else ())
        require(self.writes==[(dest,1,v&255)] and self.m.mem_read(dest,1)==bytes([v&255]),"software shadow result")
        require(self.calls==([cb,cb,0xc1d860] if logging else []),"software shadow diagnostic")
    def lower_wb(self,mode,axis,v,logging=False):
        require(mode in (0,8,9,10) and axis in (0,1) and -9<=v<=9,"unqualified shadow WB input")
        pair={0:0,8:1,9:2,10:3}[mode];dest=SHADOW+0x40+pair*2+axis
        self.flags(logging);self.m.mem_write(dest,bytes([(v+1)&255]))
        self.run(0xbf4ddc,[v&0xffffffff,mode,axis,0],[(dest,1)],(0xb59238,0xc1d860) if logging else ())
        require(self.writes==[(dest,1,v&255)] and self.m.mem_read(dest,1)==bytes([v&255]),"WB software shadow result")
        require(self.calls==([0xb59238,0xb59238,0xc1d860] if logging else []),"WB software shadow diagnostic")
    def wrapper(self,p,bank,read_status,write_status):
        self.flags(False);dest,mirror=location(p,bank,7);self.backend_status=(read_status,write_status)
        allowed=[(dest,1)]+([(mirror,1),(0xfae7c8,4)] if bank==0 else [])
        self.run(0xb51098,[p,0x42,bank,0],allowed,[0xcd42f0,0xcd431c,0xbefa84])
        expect=[] if bank else [0xcd42f0]+([0xbefa84] if read_status else [])+[0xcd431c]+([0xbefa84] if write_status else [])
        require(self.calls==expect,"UI wrapper persistence boundary")
        require(self.m.mem_read(dest,1)==b"\x42","wrapper active update")
        return len(self.descriptors)
def conversion_rows(raw,prop):
    ptr=struct.unpack_from("<I",raw,0xf4c0c8+4*prop)[0]
    require(0xe40000<=ptr<0xe60000 and ptr%4==0,"conversion table outside verified read-only span")
    rows=[]
    for i in range(256):
        pos=ptr+16*i;require(pos+16<=0xe60000,"conversion bound")
        row=struct.unpack_from("<4I",raw,pos)
        if row==(65535,)*4:
            require(rows,"empty conversion table")
            return ptr,rows
        rows.append(row)
    raise ValueError("conversion sentinel missing")
def convert_ref(rows,v,src,dst):
    if not 0<=src<=4 or not 0<=dst<=4:return 0,1
    for i,row in enumerate(rows):
        cols=(i,)+tuple(row)
        if cols[src]==v:
            out=cols[dst]
            return (0,1) if out==UNSUPPORTED else (out,0)
    return 0,1
def conversion_audit(raw,m,prop):
    ptr,rows=conversion_rows(raw,prop);n=0;unsupported=0
    for src in range(5):
        vals={((i,)+row)[src] for i,row in enumerate(rows)}|{0xdeadbeef}
        for v in vals:
            for dst in range(5):
                expect,err=convert_ref(rows,v,src,dst)
                m.m.mem_write(0xfae7cc,b"\xa5")
                got=m.run(0xb524d8,[prop,v,src,dst],[(0xfae7cc,1)])
                require((got,m.m.mem_read(0xfae7cc,1)[0])==(expect,err) and not m.calls,"native value conversion mismatch")
                n+=1;unsupported+=err
    return dict(row_count=len(rows),cases=n,flagged_as_unsupported=unsupported,table_sha256=sha(raw[ptr:ptr+16*(1+len(rows))]))
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("image","dat","deps","out"):p.add_argument("--"+name,type=Path,required=True)
    q=p.parse_args();q.out.mkdir(parents=True,exist_ok=False)
    raw=q.image.read_bytes();require(len(raw)==44969984 and sha(raw)==SHA and digest(q.dat)==DAT and digest(ROOT/"standalone/recipe_pack.py")==PACK,"exact input identity")
    sys.path.insert(0,str(q.deps))
    import unicorn as u
    from unicorn import arm_const as a
    from capstone import Cs,CS_ARCH_ARM,CS_MODE_ARM
    from capstone import arm
    catalog_path=ROOT/"upstream/fujimod/catalog/firmware/x100f/2.12/ui-setting-names.generated.json"
    require(digest(catalog_path)==CAT_SHA,"catalog identity")
    catalog=json.loads(catalog_path.read_text(encoding="utf-8-sig"))["ui_setting_names"]
    for prop,field in {**FIELDS,**WB_FIELDS}.items():
        require(catalog["UI_SETP_"+field[0]]==prop,"property name mismatch")
    c=Cs(CS_ARCH_ARM,CS_MODE_ARM);c.detail=True
    m=Sandbox(raw,u,a)
    result={"properties":{},"scope":"exact stock instruction slices with synthetic RAM; diagnostic and storage callbacks stubbed","hardware":"NOT_RUN"}
    count=active=log=wrappers=backends=failread=0
    for prop,(label,_,_) in FIELDS.items():
        cfg=analyze_cfg(raw,prop,c,arm);cfg["label"]="UI_SETP_"+label;cfg["recipe_scope_candidate"]=is_recipe_property(prop)
        cfg["live_storage"],cfg["live_previous_mirror"]=location(prop,0,7)
        cfg["c1_storage"]=location(prop,0,0)[0]
        for bank in (0,1):
            for slot in range(8):
                for v in (0,1,8,0x42,255,0x12345678):
                    m.property(prop,bank,slot,v);count+=1
        for v in range(256):m.property(prop,0,7,v);active+=1
        for bank in (0,1):
            for slot in (0,7):
                m.property(prop,bank,slot,0x42,logging=True);log+=1
        for bank,readerr,writeerr in ((0,0,0),(0,1,0),(0,0,1),(0,1,1),(1,0,0)):
            n=m.wrapper(prop,bank,readerr,writeerr);wrappers+=1;backends+=n
            if readerr and n==2:failread+=1
        result["properties"][hex(prop)]=cfg
        print("PASS",hex(prop),label,flush=True)
    wb_count=0;wb_log=0
    for prop,(label,off) in WB_FIELDS.items():
        cfg=analyze_cfg(raw,prop,c,arm);cfg["label"]="UI_SETP_"+label
        cfg["live_storage"],cfg["live_previous_mirror"]=location(prop,0,7)
        require(location(prop,0,0)==location(prop,0,7),"WB scope")
        for bank in (0,1):
            for slot in (0,7):
                for v in range(19):m.property(prop,bank,slot,v);wb_count+=1
                m.property(prop,bank,slot,9,True);wb_log+=1
        cfg["slot_argument_ignored_in_test"]=True;cfg["recipe_scope_candidate"]=not any(x in label for x in ("CUSTOM","CUSTOM2","CUSTOM3"))
        result["properties"][hex(prop)]=cfg
        print("PASS",hex(prop),label,flush=True)
    lower=lower_log=lower_wb=lower_wb_log=0
    for prop in LOWER:
        for v in range(256):m.lower_property(prop,v);lower+=1
        m.lower_property(prop,42,True);lower_log+=1
    for mode in (0,8,9,10):
        for axis in (0,1):
            for v in range(-9,10):m.lower_wb(mode,axis,v);lower_wb+=1
            m.lower_wb(mode,axis,0,True);lower_wb_log+=1
    result.update(software_shadow_cases=lower,software_shadow_diagnostic_stub_cases=lower_log,
                  software_shadow_wb_cases=lower_wb,software_shadow_wb_diagnostic_stub_cases=lower_wb_log)
    # An exact counterexample to zero-padding-as-free: stock RAM field addresses have
    # zero bytes in the decoded image but the stock code just exercised uses them.
    addresses={addr for prop in (*FIELDS,*WB_FIELDS) for bank in (0,1) for slot in range(8)
               for addr in location(prop,bank,slot) if addr is not None}
    addresses|={SHADOW+t[1] for t in LOWER.values()}|set(range(SHADOW+0x40,SHADOW+0x48))
    require(all(16134144<=addr<20299776 and raw[addr]==0 for addr in addresses),"BSS ownership anchor")
    result["zero_in_stock_but_used_by_stock_software_bytes"]=len(addresses)
    result["bss_is_not_free"]=True
    conversions={}
    for prop in (*FIELDS,*WB_FIELDS):
        conversions[hex(prop)]=conversion_audit(raw,m,prop)
    # Independent explicit numeric anchors; signed values are unsigned 32-bit words here.
    for prop in WB_FIELDS:
        _,rows=conversion_rows(raw,prop)
        require(len(rows)==19 and all(convert_ref(rows,9-signed,1,3)==(signed&0xffffffff,0) for signed in range(-9,10)),"WB numeric anchor")
    _,rows=conversion_rows(raw,0x1af)
    require(convert_ref(rows,5000,4,1)==(10,0) and convert_ref(rows,10,1,3)==(20,0),"5000K numeric anchor")
    _,rows=conversion_rows(raw,0x1e2)
    require(all(convert_ref(rows,v,4,1)==(idx,0) for idx,v in enumerate((65535,100,200,400))),"DR numeric anchor")
    result["conversion_tables"]=conversions
    result.update(wb_shift_cases=wb_count,wb_diagnostic_stub_cases=wb_log,conversion_cases=sum(x["cases"] for x in conversions.values()),
                  conversion_unsupported_flags=sum(x["flagged_as_unsupported"] for x in conversions.values()),catalog_hash=CAT_SHA,
                  negative_control_afall_excluded=True,wb_custom_modes_protected=True,wb_native_numeric_anchor="9 - signed shift",kelvin_5000_storage_code=10,
                  kelvin_5000_internal_code=20)
    require(digest(q.image)==SHA and digest(q.dat)==DAT and digest(ROOT/"standalone/recipe_pack.py")==PACK,"inputs modified")
    result.update(matrix_cases=count,exhaustive_active_byte_cases=active,diagnostic_stub_cases=log,
                  ui_wrapper_cases=wrappers,backend_calls_intercepted=backends,read_failure_still_reaches_write=failread,
                  active_color_encoding_qualified=False,native_isp_qualified=False,wb_shift_qualified=False,
                  native_adapter_authorized=False,camera_write=False,sd_write=False,boot_image=False,input_hashes_unchanged=True)
    (q.out/"result.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k not in ("properties","conversion_tables")},indent=2),flush=True)
if __name__=="__main__":main()

