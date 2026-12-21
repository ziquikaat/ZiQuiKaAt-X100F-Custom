"""X100F 2.12 bounded stock Fn route audit in isolated ARM; no camera I/O."""
import argparse
import json
import struct
import sys
from pathlib import Path
from tools.x100f_memory_ownership_audit import DAT_SHA,IMAGE_SHA,digest,memory_map,require
from tools.x100f_menu_table_audit import SECTION5,descriptor,CAT_SHA
from tools.x100f_property_dispatch_audit import conversion_rows,convert_ref
from tools.x100f_native_reference_audit import mov_pair
from tools.x100f_menu_resolver_audit import registry,TABLE

EVENTS={0x20:0,0x2035:1,0x4:2,0x5:3,0x3:4,0x2025:5,0x23:6,0:7}
FN_STATE=0x119d998+0xb4ec
MAILBOX=0x119d998+0xa4cc
SETTINGS=0x1122e2c+0x6c
STACK=0x50000000
RET=0x60000000
ASSIGNMENTS={4:10,8:12,9:13,0x2e:14}
# Keys are raw internal assignment bytes; descriptor values are a distinct domain.
RANGES=(
    (0xb533bc,0xb5340c),(0xb524d8,0xb524e8),(0xbebe64,0xbebfe0),
    (0xbedbb0,0xbedc48),(0xb510b8,0xb510c8),(0xbeb0d8,0xbeb104),
    (0xbe2500,0xbe251c),(0xbe3b38,0xbe3c38),
    (0x1477d28,0x1478b34),(0x14ad610,0x14ad864),
    (0x14ad934,0x14ada70),(0x14a93c4,0x14a9530),
    (0xbed8e4,0xbed998),
)
STUBS={0xc18e24,0x147515c,0x1465b78,0x14a2bd4}

def msg_label(image,case_addr,target,ident):
    """Verify the case's exact compare/branch and immediate string lookup."""
    w=struct.unpack_from("<I",image,case_addr)[0]
    def imm(word):
        n=2*((word>>8)&15);v=word&255
        return ((v>>n)|(v<<(32-n)))&0xffffffff if n else v
    if w&0xfffff000==0xe3500000:
        require(imm(w)==ident,"message ID cmp")
        pc=case_addr+4
    else:
        require(w&0xfff0f000==0xe3003000 and ((w>>4)&0xf000)|(w&0xfff)==ident,"message ID movw")
        require(struct.unpack_from("<I",image,case_addr+4)[0]==0xe1500003,"message ID compare")
        pc=case_addr+8
    branch=struct.unpack_from("<I",image,pc)[0]
    require(branch>>24==0x0a,"message conditional branch")
    d=branch&0xffffff
    if d&0x800000:d-=0x1000000
    require(pc+8+d*4==target,"message branch target")
    pair=mov_pair(*struct.unpack_from("<II",image,target))
    require(pair and pair[0]==0 and SECTION5[0]<=pair[1]<SECTION5[1],"message pointer")
    end=image.find(b"\0",pair[1],pair[1]+80)
    require(end!=-1,"message label termination")
    return image[pair[1]:end].decode("ascii")

def static_check(image):
    f=descriptor(image,SECTION5,0xe653f0)
    a=descriptor(image,SECTION5,0xe7cbe0)
    require(f and a and f["property"]==0x18 and a["property"]==0x1ce,"Fn descriptors")
    require(f["entries"][2]==(2,a["address"]),"Fn3 selector row")
    require(struct.unpack_from("<I",image,f["rows"]+2*48+8)[0]==0x880,"Fn3 label field")
    require(msg_label(image,0xb96864,0xb9eb44,0x880)=="MSG_OHTER_FNBN_FN3","Fn3 label")
    i=[i for i,(key,_) in enumerate(a["entries"]) if key==8]
    require(len(i)==1,"film assignment row")
    require(struct.unpack_from("<I",image,a["rows"]+i[0]*48+8)[0]==0x890,"film assignment label field")
    require(msg_label(image,0xb96920,0xb9ec04,0x890)=="MSG_ITEM_FNBT_FILMSIM","film label")
    names=((3,0xb6df34,0xb6e5d4,"UI_MENU_KIND_QUICK"),
           (4,0xb6df3c,0xb6e5e0,"UI_MENU_KIND_QUICK_SELECTABLE"),
           (12,0xb6df7c,0xb6e640,"UI_MENU_KIND_FUNC_DRANGE"),
           (13,0xb6df84,0xb6e64c,"UI_MENU_KIND_FUNC_FILM_SIM"))
    for key,case,target,name in names:
        require(msg_label(image,case,target,key)==name,"menu kind label")
    reg=registry(image,SECTION5,TABLE)
    require(len(reg)==133 and reg[3]==0xf4eb4c and reg[4]==0xe8bf00
            and reg[12]==0xe8ebfc and reg[13]==0xe85e94,"menu kind registry")
    film=descriptor(image,SECTION5,reg[13])
    require(film and film["property"]==470 and len(film["entries"])==9,
            "native Film Simulation descriptor")
    film_raw=9
    drange_raw=8
    for prop in range(0x1ce,0x1d6):
        _,assign_rows=conversion_rows(image,prop)
        require(convert_ref(assign_rows,8,1,0)==(film_raw,0),"Film menu-to-raw conversion")
        require(convert_ref(assign_rows,film_raw,0,1)==(8,0),"Film raw-to-menu conversion")
        require(convert_ref(assign_rows,9,1,0)==(drange_raw,0),"DR menu-to-raw conversion")
        require(convert_ref(assign_rows,drange_raw,0,1)==(9,0),"DR raw-to-menu conversion")
    _,rows=conversion_rows(image,0x18)
    require(all(convert_ref(rows,v,0,1)==(v,0) for v in range(8)),"Fn identity conversion")
    return True

def run(image,u,arm,on_request=None):
    m=u.Uc(u.UC_ARCH_ARM,u.UC_MODE_ARM)
    for lo,hi in ((0xb51000,0xf63000),(0x135c000,0x19cb000)):
        m.mem_map(lo,hi-lo);m.mem_write(lo,image[lo:hi]);m.mem_protect(lo,hi-lo,u.UC_PROT_READ|u.UC_PROT_EXEC)
    for lo,hi in ((0x1122000,0x1125000),(0x11a7000,0x11a9000),(0x11b4000,0x11b5000),(0xfae000,0xfaf000),(STACK,STACK+0x4000)):
        m.mem_map(lo,hi-lo,u.UC_PROT_READ|u.UC_PROT_WRITE)
    sp=STACK+0x3000
    mode={"guard":0,"phase":"event"}
    writes=[];calls=[];steps=[]
    def valid_write(uc,access,addr,size,value,data):
        if STACK<=addr and addr+size<=sp:return
        allowed={(0xfae7cc,1)} if mode["phase"]=="convert" else {
            (MAILBOX,2),*((MAILBOX+k,4) for k in (4,8,12,16))
        } if mode["phase"]=="dispatch" else set()
        require((addr,size) in allowed,"unexpected write: "+hex(addr))
        writes.append((addr,size,value))
    def code(uc,addr,size,data):
        if addr in STUBS:
            require(mode["phase"]=="dispatch","unexpected callback phase")
            calls.append((addr,uc.reg_read(arm.UC_ARM_REG_R0)))
            rc=7 if addr==0xc18e24 else mode["guard"] if addr==0x147515c else 0
            uc.reg_write(arm.UC_ARM_REG_R0,rc)
            uc.reg_write(arm.UC_ARM_REG_PC,uc.reg_read(arm.UC_ARM_REG_LR))
            return
        require(size==4 and any(a<=addr<z for a,z in RANGES),"unexpected execution "+hex(addr))
        steps.append(addr)
    m.hook_add(u.UC_HOOK_MEM_WRITE,valid_write)
    m.hook_add(u.UC_HOOK_CODE,code)
    regs=(arm.UC_ARM_REG_R0,arm.UC_ARM_REG_R1,arm.UC_ARM_REG_R2,arm.UC_ARM_REG_R3)
    def call(entry,args,phase):
        mode["phase"]=phase;writes.clear();calls.clear();steps.clear()
        for r,v in zip(regs,args+(0,)*(4-len(args))):m.reg_write(r,v)
        m.reg_write(arm.UC_ARM_REG_SP,sp);m.reg_write(arm.UC_ARM_REG_LR,RET)
        m.emu_start(entry,RET,count=3000)
        require(m.reg_read(arm.UC_ARM_REG_PC)==RET and m.reg_read(arm.UC_ARM_REG_SP)==sp,"bounded return")
        return m.reg_read(arm.UC_ARM_REG_R0)
    count=0;assignment_conversion_cases=0
    for event,idx in EVENTS.items():
        require(call(0xb533bc,(event,),"event")==idx,"event lookup")
        require(call(0xb524d8,(0x18,idx,0,1),"convert")==idx and m.mem_read(0xfae7cc,1)==b"\0","event conversion")
        require(call(0xbedbb0,(idx,),"property")==0x1ce+idx,"Fn property mapping")
        for menu,raw in ((8,9),(9,8)):
            for v,src,dst,want in ((menu,1,0,raw),(raw,0,1,menu)):
                m.mem_write(0xfae7cc,b"\xa5")
                require(call(0xb524d8,(0x1ce+idx,v,src,dst),"convert")==want
                        and m.mem_read(0xfae7cc,1)==b"\0","assignment domain conversion")
                assignment_conversion_cases+=1
        m.mem_write(FN_STATE,bytes([idx]))
        for assignment,request in ASSIGNMENTS.items():
            # Distinct canaries in all NONSELECTED Fn assignment bytes.
            m.mem_write(SETTINGS,bytes([0x3a]*8))
            m.mem_write(SETTINGS+idx,bytes([assignment]))
            for guard in (0,1):
                mode["guard"]=guard;m.mem_write(MAILBOX,b"\xa5"*20)
                rc=call(0x1477d28,(event,),"dispatch")
                require(m.mem_read(SETTINGS,8)==bytes([assignment if i==idx else 0x3a for i in range(8)]),"assignment mutation")
                require(any(a==0x147515c for a,_ in calls),"guard not queried")
                if guard:
                    require(rc==0 and not writes and m.mem_read(MAILBOX,20)==b"\xa5"*20,"denied guard wrote request")
                else:
                    require(rc==3 and len(writes)==5 and {(a,z) for a,z,v in writes}=={(MAILBOX,2),*((MAILBOX+k,4) for k in (4,8,12,16))},"request not emitted")
                    msg=bytes(m.mem_read(MAILBOX,20))
                    require(struct.unpack_from("<H",msg)[0]==0x1f and struct.unpack_from("<4I",msg,4)==(1,request,0,0),"request tuple mismatch")
                    if on_request is not None:on_request(event,idx,assignment,request,msg)
                count+=1
    invalid=(1,2,6,0x24,0x1234,0xffff)
    for event in invalid:require(call(0xb533bc,(event,),"event")==8,"unknown event")
    return {"event_cases":len(EVENTS)+len(invalid),"valid_route_cases":count,
            "guard_allow":count//2,"guard_deny":count//2,"stock_assignment_getter":True,
            "stock_synthetic_request_mailbox":True,"film_menu_value":8,"film_raw_assignment":9,"film_request_code":13,
            "assignment_conversion_cases":assignment_conversion_cases,
            "film_registry_key":13,"native_film_rows":9,"request_to_registry_key_agrees":True,"actual_ui_consumer_execution_verified":False,"guard_stubbed":True,"current_slot_stubbed":True,
            "actual_ui_queue_consumer":False,"physical_key_verified":False,"physical_camera":False,
            "firmware_modified":False,"boot_authorized":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("image","dat","recipe","locator","catalog","deps","out"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    require(digest(a.dat)==DAT_SHA and digest(a.catalog)==CAT_SHA,"input identity")
    b=a.image.read_bytes()
    m=memory_map(b,json.loads(a.recipe.read_text()),json.loads(a.locator.read_text()))
    require(SECTION5 in m["initialized_intervals"],"section identity")
    static_check(b)
    sys.path.insert(0,str(a.deps))
    import unicorn as u
    from unicorn import arm_const
    result=run(b,u,arm_const)
    result.update(model="X100F",version="2.12",image_sha256=IMAGE_SHA,source_sha256=DAT_SHA)
    with a.out.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2);f.write("\n")
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()

