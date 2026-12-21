"""X100F 2.12, read-only ownership and synthetic ARM arena audit.
No firmware patch, no camera transport, no SD access, no boot output.
The candidate capacity is a research bound, NEVER placement permission.
"""
import argparse, hashlib, json, struct, subprocess, sys, zlib
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
IMAGE_SHA="0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5"
DAT_SHA="c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89"
PACK_SHA="5375b9e1d0602113f70dc3810855a93d7b0c213abb09095d8ee70d766edff4d6"
DIRECT_OBJ_SHA="bf5d8b0b589f8a3710dd32b9f021309a698ab2c16bd252656fe5e7d253d778bb"
GUARD_OBJ_SHA="043aa2a435e15db436af00f8c34773eea2122ccd2cf379a02cf9db080ed4dcaa"
GUARD_SOURCE_SHA="1029885a7d797a50bf82911cda3a1b275a266b160209552b49198442d7df1214"
GUARD_HEADER_SHA="9be63ed6ed676a9f585a542bb6a4d2c67ad287b090fa2ee92cfecf0419b1ec61"
CAP=0x4c00  # Historical synthetic-arena size only; stock L2 owns this span.
XPAN_GAP=(0x103000,0x107c00)
STOCK_L2_TABLE_BASE=0x88000
STOCK_L2_TABLE_COUNT=0x200
STOCK_L2_TABLE_BYTES=0x400
STOCK_L1_TABLE_BASE=0x108000
STOCK_L1_TABLE_BYTES=0x4000
STOCK_DEBUG_WRITTEN_BYTES=0x1fff4
STOCK_BOOT_EXCLUSIONS={
    "mmu_l2_table_arena":(STOCK_L2_TABLE_BASE,STOCK_L2_TABLE_BASE+STOCK_L2_TABLE_COUNT*STOCK_L2_TABLE_BYTES),
    "mmu_l1_table":(STOCK_L1_TABLE_BASE,STOCK_L1_TABLE_BASE+STOCK_L1_TABLE_BYTES),
    "debug_buffer_0":(0x10c000,0x10c000+STOCK_DEBUG_WRITTEN_BYTES),
    "debug_buffer_1":(0x12c004,0x12c004+STOCK_DEBUG_WRITTEN_BYTES),
    "debug_buffer_2":(0x14c008,0x14c008+STOCK_DEBUG_WRITTEN_BYTES),
}
# Exact X100F 2.12 stock slices, not firmware bytes and not an install plan.
STOCK_BOOT_SLICE_SHA={
    (0x581ec,0x582d4):"c3f2cfcc2b500ba47f80fe9eab99e68c0f6e18135a1124cd22548e6286fe59b1",
    (0x58868,0x58988):"3aa1114945c7e971427d00fb9491d530e8849802e338fccc0b77445f2d623188",
    (0x58c84,0x58ca8):"d8ed81a1ebf24d8b07bb65a0501837ec1de80262a1aaa7e189380a5bbfd47c35",
    (0x56880,0x56968):"032c5eaf441aaceae904dc3b215c6bd6528174feb525db8b1fe2aa60d1cec935",
    (0x567e8,0x56880):"960c2228044d939e4e72298b9dda20d182364c2b553fd67c1ef10eea15086743",
}

def require(ok, msg):
    if not ok: raise ValueError(msg)
def sha(b): return hashlib.sha256(b).hexdigest()
def digest(p): return sha(p.read_bytes())
def interval(start,size,limit):
    require(type(start) is int and type(size) is int and type(limit) is int and 0<=start<limit<=2**32 and 0<size<=limit-start,"invalid bounded interval")
    return start,start+size
def overlap(a,b):return a[0]<b[1] and b[0]<a[1]
def disjoint(ranges):
    s=sorted(ranges)
    require(all(not overlap(a,b) for a,b in zip(s,s[1:])),"overlapping ownership")
def classify_fixed_boot_span(start,size):
    """Exact X100F 2.12 static exclusions, never a free-RAM or placement grant."""
    span=interval(start,size,2**32)
    hits=sorted(n for n,region in STOCK_BOOT_EXCLUSIONS.items() if overlap(span,region))
    return dict(span=span,stock_conflicts=hits,
                decision="STOCK_RESERVED" if hits else "UNOWNED_NOT_AUTHORIZED",
                placement_authorized=False)
def align(x,a=16):return (x+a-1)&~(a-1)
def budget(code,workspace,stack=4096,adapter=2048,canary=256,capacity=CAP):
    parts=[code,workspace,stack,adapter,canary]
    require(all(type(x) is int and 0<x<=2**32 for x in parts),"invalid budget")
    require(type(capacity) is int and 0<capacity<=2**32,"invalid capacity")
    end=sum(align(x) for x in parts)
    require(end<=2**32,"budget overflow")
    return dict(code=code,workspace=workspace,stack_allowance=stack,adapter_allowance=adapter,
                canary_allowance=canary,aligned_total=end,capacity=capacity,margin=capacity-end,
                static_fit=end<=capacity,placement_authorized=False)
def memory_map(image,recipe,locator):
    require(sha(image)==IMAGE_SHA and len(image)==44969984,"stock identity")
    require(len(recipe["recipes"])==1,"recipe count")
    r=recipe["recipes"][0];p=r["plan"]
    require(r["firmware_id"]=="x100f-212" and r["source_sha256"]==DAT_SHA and p["size"]==len(image),"recipe identity")
    init=[];bss=[]
    for x in p["regions"]:
        s=x["source"];a,b=interval(x["address"],s["decoded_size"],len(image))
        require(sha(image[a:b])==s["sha256"],"decoded region hash")
        init.append((a,b))
    for x in p["bss"]:
        a,b=interval(x["address"],x["size"],len(image))
        require(not any(image[a:b]),"unexpected BSS data")
        bss.append((a,b))
    require(len(init)==10 and len(bss)==5,"region count")
    disjoint(init+bss)
    pads=[interval(q[1],q[3],len(image)) for q in locator["padding_ops"]]
    require(pads==[(6372496,6422528),(7865136,7929856)],"padding identity")
    gap=XPAN_GAP;mmu=STOCK_BOOT_EXCLUSIONS["mmu_l1_table"];margin=(gap[1],mmu[0])
    l2=STOCK_BOOT_EXCLUSIONS["mmu_l2_table_arena"]
    require(all(sha(image[a:b])==h for (a,b),h in STOCK_BOOT_SLICE_SHA.items()),"stock MMU/debug reservation evidence differs")
    disjoint(init+bss+pads+list(STOCK_BOOT_EXCLUSIONS.values()))
    require(l2[0]<=gap[0]<gap[1]<=l2[1]==mmu[0],"XPan gap no longer within stock L2")
    require(not any(image[gap[0]:gap[1]]),"candidate has nonzero stock data")
    require(struct.unpack_from("<I",image,0x58864)[0]==mmu[0] and struct.unpack_from("<I",image,0x5bacc)[0]==mmu[0],"MMU anchor")
    denied=classify_fixed_boot_span(gap[0],gap[1]-gap[0])
    require(denied["decision"]=="STOCK_RESERVED","XPan candidate exclusion")
    return dict(initialized_intervals=init,bss_intervals=bss,padding_allocations=pads,upstream_candidate=gap,
                candidate_zero_bytes=gap[1]-gap[0],mmu_anchor_interval=mmu,guard_margin=margin[1]-margin[0],
                fixed_boot_exclusions=STOCK_BOOT_EXCLUSIONS,stock_l2_table_slots=STOCK_L2_TABLE_COUNT,
                xpan_gap_stock_slot_indices=((gap[0]-l2[0])//STOCK_L2_TABLE_BYTES,(gap[1]-l2[0])//STOCK_L2_TABLE_BYTES),
                xpan_gap_decision=denied,upstream_candidate_usable_bytes=0,
                fast_append_bound=4096,fast_append_placement_authorized=False,placement_authorized=False)
def load_deps(path):
    sys.path.insert(0,str(path))
    import unicorn as u
    from unicorn import arm_const as a
    return u,a
def stock_slices(image,u,a):
    # Stock code executes only bounded clear and argument setup; callbacks stubbed.
    clear=[]
    for core in (0,1,2,3):
        m=u.Uc(u.UC_ARCH_ARM,u.UC_MODE_ARM)
        m.mem_map(0,0x1000);m.mem_write(0,image[:0x1000]);m.mem_protect(0,0x1000,u.UC_PROT_READ|u.UC_PROT_EXEC)
        lo,hi=0x1b000,0x21000
        m.mem_map(lo,hi-lo,u.UC_PROT_READ|u.UC_PROT_WRITE);m.mem_write(lo,b"\xa5"*(hi-lo))
        start=0x1b780 if not core else 0x1df80;end=start+0x1c00
        def hook(uc,addr,size,data):
            if addr==0x33c:
                uc.reg_write(a.UC_ARM_REG_R0,core);uc.reg_write(a.UC_ARM_REG_PC,uc.reg_read(a.UC_ARM_REG_LR))
        def writes(uc,access,addr,size,value,data):
            require(start<=addr and addr+size<=end and value==0,"unbounded clear")
        m.hook_add(u.UC_HOOK_CODE,hook,begin=0x33c,end=0x33c)
        m.hook_add(u.UC_HOOK_MEM_WRITE,writes)
        m.reg_write(a.UC_ARM_REG_LR,0x300)
        m.emu_start(0x1e4,0x24c,count=5000)
        require(m.reg_read(a.UC_ARM_REG_PC)==0x24c,"clear did not finish")
        expect=bytearray(b"\xa5"*(hi-lo));expect[start-lo:end-lo]=bytes(end-start)
        require(m.mem_read(lo,hi-lo)==expect,"clear/canary mismatch")
        clear.append(dict(synthetic_core_id=core,start=start,end=end,bytes=end-start,canary=True))
    m=u.Uc(u.UC_ARCH_ARM,u.UC_MODE_ARM);m.mem_map(0x58000,0x1000)
    m.mem_write(0x58000,image[0x58000:0x59000]);m.mem_protect(0x58000,0x1000,u.UC_PROT_READ|u.UC_PROT_EXEC)
    calls=[]
    def cb(uc,addr,size,data):
        calls.append((uc.reg_read(a.UC_ARM_REG_R0),uc.reg_read(a.UC_ARM_REG_R1)))
        uc.reg_write(a.UC_ARM_REG_PC,uc.reg_read(a.UC_ARM_REG_LR))
    m.hook_add(u.UC_HOOK_CODE,cb,begin=0x58f84,end=0x58f84)
    m.emu_start(0x5880c,0x58818,count=10)
    require(calls==[(0x108000,0x4000)],"MMU range mismatch")
    return dict(clear=clear,mmu_cache_argument=list(calls[0]),actual_cp15=False,actual_scheduler=False,
                physical_hardware=False,stack_top_literals=[struct.unpack_from("<I",image,p)[0] for p in (0x380,0x388)])
def synthetic_blob():
    records=[]
    for i in range(1,256):
        x=bytearray(96);mode=i%9;film=i%6;name=("QA %03d"%i).encode()
        x[:12]=bytes([i,film,mode,0,0,8,8,8,8,8,2+i%13,2+(i+3)%13])
        struct.pack_into("<H",x,12,5000 if mode==8 else 0);x[14]=len(name);x[15:15+len(name)]=name
        records.append(bytes(x))
    head=struct.pack("<4sIHBB",b"ZQF1",1,255,0,0);r=b"".join(records)
    return head+struct.pack("<I",zlib.crc32(head+r))+r,records
def elf_load(path,base):
    raw=path.read_bytes();require(raw[:6]==b"\x7fELF\x01\x01","ELF format")
    h=struct.unpack_from("<HHIIIIIHHHHHH",raw,16);require(h[:2]==(2,40),"synthetic ARM ELF")
    sh=[struct.unpack_from("<10I",raw,h[5]+i*h[10]) for i in range(h[11])]
    names=raw[sh[h[12]][4]:sh[h[12]][4]+sh[h[12]][5]]
    syms={};sections=[]
    for x in sh:
        n=names[x[0]:names.index(0,x[0])].decode()
        if x[2]&2 and x[5]:
            require(n in (".text",".rodata",".data",".bss") and base<=x[3]<x[3]+x[5]<=base+CAP,"unexpected alloc section")
            require(not(x[2]&1),"unexpected mutable linked section")
            sections.append((n,x[3],raw[x[4]:x[4]+x[5]]))
        require(x[1] not in (4,9),"remaining relocations")
        if x[1]==2:
            st=sh[x[6]];ns=raw[st[4]:st[4]+st[5]]
            for k,v,sz,info,other,ndx in struct.iter_unpack("<IIIBBH",raw[x[4]:x[4]+x[5]]):
                if k:
                    name=ns[k:ns.index(0,k)].decode()
                    require(ndx!=0,"undefined ELF symbol: "+name)
                    syms[name]=v
    disjoint([(addr,addr+len(b)) for _,addr,b in sections])
    require(all(base<=syms[s]<base+CAP and syms[s]%4==0 for s in ("zqp_init","zqp_open_compact","zqp_view","zqp_shooting_event_handle","zqpg_run")),"bad resolved roots")
    return sections,syms
def exercise(zig,obj,guard,out,base,u,a):
    # These bases are arbitrary emulator addresses, NOT real camera placement.
    script=out/("synthetic-%x.ld"%base);elf=out/("synthetic-%x.elf"%base)
    script.write_text("SECTIONS { . = 0x%x; .text : { *(.text*) } .rodata : ALIGN(16) { *(.rodata*) } .data : { *(.data*) } .bss : { *(.bss*) *(COMMON) } /DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) *(.stack_sizes*) *(.comment*) *(.note*) } }"%base,encoding="ascii")
    subprocess.run([str(zig),"ld.lld","-m","armelf","-T",str(script),"-e","zqp_init","-o",str(elf),str(obj),str(guard)],check=True,cwd=out)
    sections,symbols=elf_load(elf,base)
    code_end=align(max(addr+len(b) for _,addr,b in sections)-base)
    # Page-separate RX and RW, preserve actual upper limit even with page rounding.
    rw=align(code_end,4096);work=base+rw;stack=base+CAP-4096
    require(work+3072+2048+256<=stack,"budget exceeds arena")
    m=u.Uc(u.UC_ARCH_ARM,u.UC_MODE_ARM)
    m.mem_map(base,0x5000);m.mem_write(base,b"\xa5"*0x5000)
    for _,addr,b in sections:m.mem_write(addr,b)
    m.mem_protect(base,rw,u.UC_PROT_READ|u.UC_PROT_EXEC)
    m.mem_protect(work,0x5000-rw,u.UC_PROT_READ|u.UC_PROT_WRITE)
    cb=0x40000000;ret=cb+0x80;m.mem_map(cb,0x1000,u.UC_PROT_READ|u.UC_PROT_EXEC)
    picker=work;compact=work+768;screen=work+2080;view=work+2800;adapter=work+2832;outcome=work+2864
    blob,records=synthetic_blob();live=bytearray(74);live[:13]=bytes([0,0,0,0,8,8,8,8,8,8,8,0,0]);live[13:37]=bytes([8]*24)
    struct.pack_into("<H",live,38,6500);live[40:72]=b"\x73"*32;live[72]=1
    calls={"checks":0,"sizes":0,"reads":0,"color_reads":0,"color_writes":0};max_read=0
    def writable(addr,n):
        require((work<=addr and addr+n<=work+3072) or (stack<=addr and addr+n<=base+CAP),"write outside RAM allocation")
    def write(addr,b):writable(addr,len(b));m.mem_write(addr,bytes(b))
    write(view,struct.pack("<4I",0,cb,cb+4,cb+8));write(adapter,struct.pack("<3I",0,cb+12,cb+16))
    regs=(a.UC_ARM_REG_R0,a.UC_ARM_REG_R1,a.UC_ARM_REG_R2,a.UC_ARM_REG_R3)
    def callback(uc,addr,size,data):
        nonlocal max_read
        r0,r1,r2,r3=[uc.reg_read(r) for r in regs];rc=0
        if addr==cb:calls["checks"]+=1
        elif addr==cb+4:
            calls["sizes"]+=1;require(r1<2,"slot")
            write(r2,struct.pack("<I",len(blob)));rc=0
        elif addr==cb+8:
            calls["reads"]+=1;n=struct.unpack("<I",uc.mem_read(uc.reg_read(a.UC_ARM_REG_SP),4))[0]
            require(r1<2 and 0<n<=96 and r2+n<=len(blob),"read bounds")
            max_read=max(n,max_read);write(r3,blob[r2:r2+n])
        elif addr==cb+12:calls["color_reads"]+=1;write(r1,live)
        elif addr==cb+16:
            calls["color_writes"]+=1;v=bytes(uc.mem_read(r1,74))
            require(v[40:73]==live[40:73] and v[31:37]==live[31:37],"protected synthetic state mutation")
            live[:]=v
        else:raise ValueError("unexpected callback")
        uc.reg_write(regs[0],rc);uc.reg_write(a.UC_ARM_REG_PC,uc.reg_read(a.UC_ARM_REG_LR))
    def wr(uc,access,address,size,value,data):writable(address,size)
    m.hook_add(u.UC_HOOK_CODE,callback,begin=cb,end=cb+16)
    m.hook_add(u.UC_HOOK_MEM_WRITE,wr)
    def call(name,*args):
        for reg,val in zip(regs,args+(0,)*(4-len(args))):m.reg_write(reg,val)
        m.reg_write(a.UC_ARM_REG_SP,base+CAP);m.reg_write(a.UC_ARM_REG_LR,ret)
        m.emu_start(symbols[name],ret,count=30000000)
        require(m.reg_read(a.UC_ARM_REG_PC)==ret and m.reg_read(a.UC_ARM_REG_SP)==base+CAP,"bounded call did not return")
        return struct.unpack("<i",struct.pack("<I",m.reg_read(regs[0])))[0]
    def event(e,repeat=0):return call("zqp_shooting_event_handle",picker,e,repeat,adapter)
    def opened():require(call("zqp_open_compact",picker,view,compact)==0,"open")
    def screen_state():
        call("zqp_view",picker,screen);b=bytes(m.mem_read(screen,656))
        return struct.unpack_from("<5I",b),b[20],b[21],b
    call("zqp_init",picker);opened()
    for i in range(1,256):
        s,k,active,b=screen_state()
        require(s[:3]==(1,255,i) and k==i and ("QA %03d"%i).encode() in b,"255 item navigation")
        if i<255:require(event(1)==0,"down event")
    applied=[]
    for ident in (255,1,127):
        if ident!=255:
            opened();require(event(4)==0,"first")
            for _ in range(ident-1):require(event(1)==0,"down")
        s,k,active,b=screen_state();require(k==ident,"selected")
        old_writes=calls["color_writes"]
        require(event(6,1)==0 and calls["color_writes"]==old_writes,"held OK mutation")
        require(event(6)==1 and calls["color_writes"]==old_writes+1,"direct OK")
        require(bytes(live[:13])==records[ident-1][1:14],"color readback")
        s,k,active,b=screen_state();require(s[0]==0 and active==ident,"return to shooting")
        event(6,1);require(calls["color_writes"]==old_writes+1,"repeat after close")
        applied.append(ident)
    opened();require(event(4)==0,"first before exhaustive apply")
    for ident in range(1,256):
        s,k,active,b=screen_state();require(k==ident,"exhaustive selected")
        before=bytes(live);record=records[ident-1];mode=record[2]
        require(call("zqp_event_handle",picker,6,0,adapter)==1,"exhaustive core apply")
        expected=bytearray(before);expected[:13]=record[1:14]
        expected[13+2*mode:15+2*mode]=record[10:12]
        if mode==8:expected[38:40]=record[12:14]
        require(live==expected,"full 255 state mismatch")
        if ident<255:require(event(1)==0,"exhaustive next")
    require(event(8)==-8,"direct profile must not save C banks");require(event(7)==3,"back")
    call("zqpg_run",0,outcome)
    require(struct.unpack("<5I",m.mem_read(outcome,20))[-1]==0,"guard actual permission")
    require(bytes(m.mem_read(work+3072,stack-work-3072))==b"\xa5"*(stack-work-3072),"arena gap canary")
    require(bytes(m.mem_read(base+CAP,0x5000-CAP))==b"\xa5"*(0x5000-CAP),"end canary")
    stackbytes=bytes(m.mem_read(stack,4096));changed=next((i for i,v in enumerate(stackbytes) if v!=0xa5),4096)
    return dict(base=base,allocated_sections={n:len(b) for n,_,b in sections},code_extent=code_end,rw_page_offset=rw,
                workspace_reservation=3072,stack_reservation=4096,stack_observed_changed_extent=4096-changed,
                canaries_pass=True,navigation=255,applied=applied,calls=calls,max_read=max_read,
                save_disabled=True,exhaustive_core_apply=255,synthetic_only=True,actual_handoff_permitted=False)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("image","dat","recipe","locator","deps","zig","object","guard","out"):p.add_argument("--"+n,type=Path,required=True)
    args=p.parse_args();args.out.mkdir(parents=True,exist_ok=False)
    require(digest(args.dat)==DAT_SHA and digest(ROOT/"standalone/recipe_pack.py")==PACK_SHA,"input hash")
    require(digest(args.object)==DIRECT_OBJ_SHA and digest(args.guard)==GUARD_OBJ_SHA,"object identity")
    require(digest(ROOT/"standalone/preload_guard.c")==GUARD_SOURCE_SHA and digest(ROOT/"standalone/preload_guard.h")==GUARD_HEADER_SHA,"guard source identity")
    report=json.loads((ROOT/"docs/evidence/size-opt-main-20261217-214600/direct_arm.json").read_text(encoding="utf-8-sig"))
    for name,expected in report["source_sha256"].items():
        require(digest(ROOT/"standalone"/(name+".c"))==expected,"direct source identity "+name)
    image=args.image.read_bytes();r=memory_map(image,json.loads(args.recipe.read_text()),json.loads(args.locator.read_text()))
    u,a=load_deps(args.deps);r["isolated_stock"]=stock_slices(image,u,a);print("stock bounded clear and MMU argument PASS",flush=True)
    r["budget"]={"direct":budget(5617+1580,2660),"full":budget(8189+1580,48992)};r["objects_sha256"]={"direct":DIRECT_OBJ_SHA,"guard":GUARD_OBJ_SHA}
    r["synthetic_links"]=[]
    for base in (0x30000000,0x31000000):
        q=exercise(args.zig,args.object,args.guard,args.out,base,u,a);r["synthetic_links"].append(q)
        print("synthetic arena PASS",hex(base),q["navigation"],q["applied"],flush=True)
    require(digest(args.dat)==DAT_SHA and digest(args.image)==IMAGE_SHA and digest(ROOT/"standalone/recipe_pack.py")==PACK_SHA,"input modified")
    r.update(host="MSI",hardware="NOT_RUN",boot_image=False,camera_write=False,sd_write=False,
             placement_authorized=False,hashes_unchanged=True)
    (args.out/"result.json").write_text(json.dumps(r,indent=2),encoding="utf-8")
    print(json.dumps({k:r[k] for k in ("budget","synthetic_links","placement_authorized")},indent=2))
if __name__=="__main__":main()

