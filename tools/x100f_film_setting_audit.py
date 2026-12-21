"""Identify a Film-policy settings-byte owner using exact-stock offline getters."""
import argparse
import json
import itertools
import struct
import sys
from collections import Counter
from pathlib import Path

from tools import x100f_film_policy_audit as base
from tools import x100f_film_callback_audit as previous
from tools.x100f_property_dispatch_audit import BASE, STRIDE, conversion_rows, convert_ref

TARGET=previous.BLOCKED_SETTING
LOCK2_TARGET=0x1122ee6
GETTER=0xbe2500
GETTER_END=0xbeb0d8
LIMIT=2000
PROP=309
DOMAIN=(0,1,2)
REC_PROP=337
REC_DOMAIN=(0,1)
THIRD_CALLBACK=0xb51fd8
THIRD_END=0xb51ff8
FAMILY_FIRST=TARGET+1
FAMILY_LAST=TARGET+39
OUTER_RANGES=((0x14ce0ec,0x14ce14c),(0x14ce148,0x14ce178),(0x14d3958,0x14d3978))
RETURN_RANGES=((0x14ca8ec,0x14ca8f4),(0x14cbdb8,0x14cbdc4),(0x14d3358,0x14d3360))

def getter_code(address):
    return type(address) is int and address%4==0 and GETTER<=address<GETTER_END

def stack_write(address,size):
    return previous.allowed_write(address,size)

def contains(address,size,target):
    return type(address) is int and type(size) is int and size>0 and address<=target<address+size

class Reader:
    def __init__(self,image,u,arm):
        self.u,self.arm=u,arm
        self.m=u.Uc(u.UC_ARCH_ARM,u.UC_MODE_ARM)
        for lo,hi in base.CODE:
            self.m.mem_map(lo,hi-lo)
            self.m.mem_write(lo,image[lo:hi])
            self.m.mem_protect(lo,hi-lo,u.UC_PROT_READ|u.UC_PROT_EXEC)
        for lo,hi in base.BSS:
            self.m.mem_map(lo,hi-lo,u.UC_PROT_READ)
        self.m.mem_map(base.STACK,0x4000,u.UC_PROT_READ|u.UC_PROT_WRITE)
        self.m.hook_add(u.UC_HOOK_CODE,self.on_code)
        self.m.hook_add(u.UC_HOOK_MEM_WRITE,self.on_write)
        for lo,hi in base.BSS:
            self.m.hook_add(u.UC_HOOK_MEM_READ,self.on_read,begin=lo,end=hi-1)

    def on_code(self,uc,address,size,data):
        if address==base.RET:
            uc.emu_stop()
            return
        self.steps+=1
        if size!=4 or self.steps>LIMIT or not getter_code(address):
            self.boundary="unqualified_code"
            uc.emu_stop()

    def on_read(self,uc,access,address,size,value,data):
        self.reads.add((address,size))

    def on_write(self,uc,access,address,size,value,data):
        if not stack_write(address,size):
            self.boundary="nonstack_write_denied"
            uc.emu_stop()

    def run(self,prop,bank=0,slot=7):
        a=self.arm
        m=self.m
        self.boundary=None
        self.reads=set()
        self.steps=0
        m.mem_write(base.STACK,bytes(0x4000))
        regs=(a.UC_ARM_REG_R0,a.UC_ARM_REG_R1,a.UC_ARM_REG_R2,a.UC_ARM_REG_R3,
              a.UC_ARM_REG_R4,a.UC_ARM_REG_R5,a.UC_ARM_REG_R6,a.UC_ARM_REG_R7,
              a.UC_ARM_REG_R8,a.UC_ARM_REG_R9,a.UC_ARM_REG_R10,a.UC_ARM_REG_R11,a.UC_ARM_REG_R12)
        for reg,value in zip(regs,(prop,bank,0,slot)+(0,)*9):
            m.reg_write(reg,value)
        m.reg_write(a.UC_ARM_REG_LR,base.RET)
        m.reg_write(a.UC_ARM_REG_SP,base.SP)
        try:
            m.emu_start(GETTER,base.RET,count=LIMIT)
        except self.u.UcError:
            if self.boundary is None:
                self.boundary="unmapped_or_protected_access"
        if self.boundary is None:
            if m.reg_read(a.UC_ARM_REG_PC)==base.RET and m.reg_read(a.UC_ARM_REG_SP)==base.SP:
                outcome="returned"
            else:
                outcome="unbalanced_or_bounded_stop"
        else:
            outcome=self.boundary
        return outcome,m.reg_read(a.UC_ARM_REG_R0),tuple(sorted(self.reads)),self.steps

def exact_domain(image,prop,want):
    _,rows=conversion_rows(image,prop)
    domain=tuple(sorted({row[0] for row in rows}))
    base.require(len(rows)==len(want) and domain==want,"Function Lock conversion domain")
    return rows,domain

def qualify_getter(image,u,arm,capstone,r,prop,target,label,want,expected_valid):
    rows,domain=exact_domain(image,prop,want)
    raw_cases=bank_slot_cases=0
    # Host fixture writes only; all emulated BSS remains protected read-only.
    for val in range(256):
        fixture=bytes((0xa5,val,0x5a))
        r.m.mem_write(target-1,fixture)
        outcome,got,reads,_=r.run(prop)
        base.require(outcome=="returned" and got==val and reads==((target,1),),"exact byte getter")
        base.require(bytes(r.m.mem_read(target-1,3))==fixture,"active bank canary")
        raw_cases+=1
    for bank,slot,val in itertools.product((0,1),range(8),domain):
        dest=target+bank*STRIDE
        other=target+(1-bank)*STRIDE
        r.m.mem_write(dest,bytes([val]))
        r.m.mem_write(other,bytes([(val+1)%len(domain)]))
        outcome,got,reads,_=r.run(prop,bank,slot)
        base.require(outcome=="returned" and got==val and reads==((dest,1),),"bank/slot getter identity")
        base.require(bytes(r.m.mem_read(other,1))==bytes([(val+1)%len(domain)]),"alternate bank changed")
        bank_slot_cases+=1
    footprint,_=base.static_footprint(image,capstone)
    a=base.Arena(image,u,arm,footprint)
    conversion_cases=valid=0
    for value,dst in itertools.product(range(256),(0,4)):
        expected,err=convert_ref(rows,value,1,dst)
        a.m.mem_write(base.FLAG,b"\xa5")
        result=a.call("policy",0xb524d8,(prop,value,1,dst))
        base.require(result==expected and a.m.mem_read(base.FLAG,1)[0]==err and
                     all(address==base.FLAG and n==1 for address,n,_ in a.writes),"native conversion check")
        conversion_cases+=1
        valid+=int(err==0)
    base.require(valid==expected_valid,"Function Lock valid conversions")
    return dict(property_id=prop,label=label,active_offset=target-BASE,
                raw_getter_cases=raw_cases,bank_slot_getter_cases=bank_slot_cases,
                conversion_cases=conversion_cases,valid_conversion_cases=valid,
                domain=list(domain),slot_independent_getter=True,alternate_bank_stride=STRIDE,
                native_getter_and_converter_executed=True,settings_setter_executed=False)

def qualify_family(image,u,arm,capstone,r,family):
    binary=[item for item in family if 311<=item["property_id"]<=349]
    base.require(len(binary)==39 and {item["property_id"] for item in binary}==set(range(311,350)),"Function Lock flag family coverage")
    footprint,_=base.static_footprint(image,capstone)
    a=base.Arena(image,u,arm,footprint)
    getter_cases=conversion_cases=0
    addresses=[]
    for item in binary:
        prop=item["property_id"]
        addr=TARGET+prop-310
        base.require(item["outcome"]=="returned" and item["active_read_spans"]==[[hex(addr),1]],"exact lock flag getter map")
        rows,domain=exact_domain(image,prop,REC_DOMAIN)
        addresses.append(addr)
        for bank,slot,val in itertools.product((0,1),(0,7),domain):
            dest=addr+bank*STRIDE
            r.m.mem_write(dest,bytes([val]))
            outcome,got,reads,_=r.run(prop,bank,slot)
            base.require(outcome=="returned" and got==val and reads==((dest,1),),"lock flag getter mismatch")
            getter_cases+=1
        for val,dst in itertools.product((0,1,2,255),(0,4)):
            expected,err=convert_ref(rows,val,1,dst)
            a.m.mem_write(base.FLAG,b"\xa5")
            got=a.call("policy",0xb524d8,(prop,val,1,dst))
            base.require(got==expected and a.m.mem_read(base.FLAG,1)[0]==err and
                         all(address==base.FLAG and n==1 for address,n,_ in a.writes),"lock flag native conversion mismatch")
            base.require(err==(0 if val in domain and dst==0 else 1),"lock flag conversion domain")
            conversion_cases+=1
    base.require(sorted(addresses)==list(range(FAMILY_FIRST,FAMILY_LAST+1)),"lock flag address coverage")
    return dict(binary_flags=len(addresses),domain=list(REC_DOMAIN),getter_cases=getter_cases,conversion_cases=conversion_cases,
                property_310_unqualified=True,addresses=[hex(addr) for addr in sorted(addresses)])

def audit_catalog(image,u,arm,catalog,capstone):
    r=Reader(image,u,arm)
    names=catalog["ui_setting_names"]
    base.require(isinstance(names,dict) and names.get("UI_SETP_NONE")==0 and all(type(p) is int and 0<=p<=1068 for p in names.values()),"catalog shape")
    by_id={}
    for label,prop in names.items():
        if prop:
            by_id.setdefault(prop,[]).append(label)
    base.require(set(by_id)==set(range(1,1069)),"catalog ID coverage")
    results=Counter()
    matched=[]
    secondary=[]
    family=[]
    for prop,labels in sorted(by_id.items()):
        outcome,_,reads,steps=r.run(prop)
        results[outcome]+=1
        if any(contains(addr,n,TARGET) for addr,n in reads):
            matched.append(dict(property_id=prop,labels=labels,outcome=outcome,
                                target_read_widths=sorted({n for addr,n in reads if contains(addr,n,TARGET)}),
                                unique_bss_read_spans=len(reads),instructions=steps))
        if any(label.startswith("UI_SETP_FUNCLOCK_") for label in labels):
            family.append(dict(property_id=prop,labels=labels,outcome=outcome,
                               active_read_spans=[[hex(addr),n] for addr,n in reads]))
        if any(contains(addr,n,LOCK2_TARGET) for addr,n in reads):
            secondary.append(dict(property_id=prop,labels=labels,outcome=outcome,
                                  target_read_widths=sorted({n for addr,n in reads if contains(addr,n,LOCK2_TARGET)}),
                                  unique_bss_read_spans=len(reads),instructions=steps))
    base.require(len(matched)==1 and matched[0]["property_id"]==PROP and matched[0]["labels"]==["UI_SETP_FUNCLOCK_KIND"]
                 and matched[0]["outcome"]=="returned" and matched[0]["target_read_widths"]==[1],"unique exact getter changed")
    base.require(len(secondary)==1 and secondary[0]['property_id']==REC_PROP and secondary[0]['labels']==['UI_SETP_FUNCLOCK_REC_MENU'] and secondary[0]['outcome']=='returned' and secondary[0]['target_read_widths']==[1],"unique second getter changed")
    qualified=qualify_getter(image,u,arm,capstone,r,PROP,TARGET,'UI_SETP_FUNCLOCK_KIND',DOMAIN,6)
    qualified_rec=qualify_getter(image,u,arm,capstone,r,REC_PROP,LOCK2_TARGET,'UI_SETP_FUNCLOCK_REC_MENU',REC_DOMAIN,2)
    family_qualification=qualify_family(image,u,arm,capstone,r,family)
    return dict(qualification=qualified,secondary_qualification=qualified_rec,family_qualification=family_qualification,catalog_unique_properties=len(by_id),outcomes=dict(results),target_matches=matched,secondary_target_matches=secondary,function_lock_family=family,
                target_offset=TARGET-BASE,physical_camera=False,firmware_modified=False,
                unrelated_settings_values_exported=False,all_stock_ram_read_only=True)


def allowed_lock_read(phase,address,size,value):
    return phase=="post" and address==TARGET and size==1 and type(value) is int and value in DOMAIN

def allowed_rec_read(phase,address,size,lock,rec):
    return phase=="post" and address==LOCK2_TARGET and size==1 and lock==2 and type(rec) is int and rec in REC_DOMAIN

def allowed_family_read(phase,address,size,lock,fixture):
    return phase=='post' and lock==2 and size==1 and type(address) is int and FAMILY_FIRST<=address<=FAMILY_LAST and fixture.get(address) in REC_DOMAIN

def allowed_third_code(address):
    return type(address) is int and address%4==0 and THIRD_CALLBACK<=address<THIRD_END

def allowed_outer_code(address):
    return type(address) is int and address%4==0 and previous.within(address,4,OUTER_RANGES)

def allowed_return_code(address):
    return type(address) is int and address%4==0 and previous.within(address,4,RETURN_RANGES)

def static_return_check(image,capstone):
    from capstone import arm
    d=capstone.Cs(capstone.CS_ARCH_ARM,capstone.CS_MODE_ARM)
    d.detail=True
    destinations=(0x14cbdb8,0x14d3358,0x14d345c)
    for (lo,hi),dest in zip(RETURN_RANGES,destinations):
        seq=list(d.disasm(image[lo:hi],lo))
        base.require(len(seq)*4==hi-lo and not any(i.mnemonic.startswith("str") or i.id in (arm.ARM_INS_BL,arm.ARM_INS_BLX) for i in seq)
                     and [i.operands[0].imm for i in seq if i.id==arm.ARM_INS_B]==[dest],"nested return span changed")
    third=list(d.disasm(image[THIRD_CALLBACK:THIRD_END],THIRD_CALLBACK))
    base.require(len(third)==8 and not any(i.id in (arm.ARM_INS_BL,arm.ARM_INS_BLX,arm.ARM_INS_B) for i in third),'third callback static scope')
    for (lo,hi),calls in zip(OUTER_RANGES,({base.POLICY:1,0xb53490:1},{0xb53470:1},{})):
        seq=list(d.disasm(image[lo:hi],lo))
        base.require(len(seq)*4==hi-lo and not any(i.mnemonic.startswith('str') or i.id==arm.ARM_INS_BLX for i in seq) and Counter(i.operands[0].imm for i in seq if i.id==arm.ARM_INS_BL)==Counter(calls),'outer continuation static scope')
    return sum((hi-lo)//4 for lo,hi in RETURN_RANGES)

class LockArena(previous.CallbackArena):
    def next_nested_case(self):
        a=self.arm
        u=self.m
        base.require(u.reg_read(a.UC_ARM_REG_PC)==base.POLICY and (u.reg_read(a.UC_ARM_REG_R0),u.reg_read(a.UC_ARM_REG_R1))==(6,24),'next recursive entry')
        before=bytes(u.mem_read(base.SCRATCH,base.EXTENT))
        self.phase='nested'
        self.steps=0
        self.writes=[]
        self.nested_args=[]
        u.emu_start(base.POLICY,base.RET,count=previous.MAX_STEPS)
        base.require(u.reg_read(a.UC_ARM_REG_PC)==base.INNER_GATE and self.nested_args==[(6,24),(470,20)],'repeat nested route')
        base.require(all(addr==base.FLAG and n==1 for addr,n,_ in self.writes) and bytes(u.mem_read(base.SCRATCH,base.EXTENT))==before,'repeat nested scratch changed')
        return self.steps

    def post_case(self):
        self.repeat_entries=self.repeat_returns=0
        self.repeat_frames=[]
        self.third_entries=self.third_returns=0
        self.third_frames=[]
        self.recursive_calls=[]
        return super().post_case()

    def on_code(self,uc,address,size,data):
        if self.phase=="post":
            if address==base.POLICY:
                self.recursive_calls.append((uc.reg_read(self.arm.UC_ARM_REG_R0),uc.reg_read(self.arm.UC_ARM_REG_R1)))
            if self.repeat_frames and address==self.repeat_frames[-1][0]:
                base.require(uc.reg_read(self.arm.UC_ARM_REG_SP)==self.repeat_frames[-1][1],"repeated callback stack balance")
                self.repeat_frames.pop()
                self.repeat_returns+=1
            if self.third_frames and address==self.third_frames[-1][0]:
                base.require(uc.reg_read(self.arm.UC_ARM_REG_SP)==self.third_frames[-1][1],'third callback stack balance')
                self.third_frames.pop()
                self.third_returns+=1
            if address==THIRD_CALLBACK:
                self.third_entries+=1
                self.third_frames.append((uc.reg_read(self.arm.UC_ARM_REG_LR),uc.reg_read(self.arm.UC_ARM_REG_SP)))
            if address==previous.CALLBACK:
                self.repeat_entries+=1
                self.repeat_frames.append((uc.reg_read(self.arm.UC_ARM_REG_LR),uc.reg_read(self.arm.UC_ARM_REG_SP)))
        if self.phase=="post" and (allowed_return_code(address) or allowed_outer_code(address) or allowed_third_code(address) or previous.allowed_code(address,"callback")):
            self.steps+=1
            base.require(size==4 and self.steps<=previous.MAX_STEPS,"post return instruction bound")
            return
        return super().on_code(uc,address,size,data)

    def audit_read(self,uc,access,address,size,value,data):
        if allowed_lock_read(self.phase,address,size,getattr(self,"lock_fixture",None)):
            base.require(uc.mem_read(TARGET,1)[0]==self.lock_fixture,"Function Lock fixture changed")
            self.bss_reads.add((address,size))
            return
        if allowed_rec_read(self.phase,address,size,getattr(self,'lock_fixture',None),getattr(self,'rec_fixture',None)):
            base.require(uc.mem_read(LOCK2_TARGET,1)[0]==self.rec_fixture,"record menu lock fixture changed")
            self.bss_reads.add((address,size))
            return
        if allowed_family_read(self.phase,address,size,getattr(self,'lock_fixture',None),getattr(self,'family_fixture',{})):
            base.require(uc.mem_read(address,1)[0]==self.family_fixture[address],'lock flag fixture changed')
            self.bss_reads.add((address,size))
            return
        return super().audit_read(uc,access,address,size,value,data)

def continue_policy(image,u,arm,capstone,domain,rec_domain,family,full_repeat=False):
    base.require(tuple(domain)==DOMAIN and tuple(rec_domain)==REC_DOMAIN,"qualified Function Lock domains required")
    base.require(family['binary_flags']==39 and family['addresses']==[hex(addr) for addr in range(FAMILY_FIRST,FAMILY_LAST+1)],'qualified family required')
    static=previous.static_check(image,capstone)
    static['new_nested_return_instructions']=static_return_check(image,capstone)
    footprint,_=base.static_footprint(image,capstone)
    a=LockArena(image,u,arm,footprint)
    reg=base.registry(image,base.SECTION5,base.TABLE)
    desc=base.descriptor(image,base.SECTION5,reg[13])
    rows=[v for v,_ in desc["entries"]]
    base.require(len(rows)==9,"Film shortcut shape")
    variants=tuple((lock,rec,pattern,scene) for lock in domain for rec in (rec_domain if lock==2 else (0,))
                   for pattern in (REC_DOMAIN if lock==2 else (0,)) for scene in (0,0x31))
    stats={key:dict(outcomes=Counter(),statuses=Counter(),reads=set(),entries=0,returns=0,repeat_entries=0,repeat_returns=0,third_entries=0,third_returns=0,recursive_calls=Counter(),steps=0,writes=0)
           for key in variants}
    prefixes=0
    representative={}
    repeat_totals={key:Counter() for key in variants}
    repeat_statuses={key:Counter() for key in variants}
    for shooting,mode,context,row in itertools.product((0,)+base.MODES,(4,7),(0,1),rows):
        a.m.mem_write(base.STACK,bytes(0x4000))
        a.m.mem_write(previous.ROOT,bytes(0x830))
        a.m.mem_write(previous.PROBE,b"\x00")
        a.m.mem_write(previous.SCENE_STATE,bytes(4))
        a.m.mem_write(TARGET,b"\x00")
        a.m.mem_write(FAMILY_FIRST,bytes(39))
        status,_,_=a.policy_case(mode,context,0,row,shooting)
        outcome,_=a.tail_case(shooting,context,row,status)
        if outcome!="nested_gate_reached":
            continue
        a.nested_case()
        outcome,_,_,_=a.inner_case()
        base.require(outcome=="returned_1","inner eligibility changed")
        outcome,_,seen=a.unwind_case()
        base.require(outcome=="unqualified_call_0xb52064" and seen==(0,),"prior callback boundary changed")
        prefixes+=1
        ctx=a.m.context_save()
        stack=bytes(a.m.mem_read(base.STACK,0x4000))
        scratch_page=base.SCRATCH&~0xfff
        saved_scratch=bytes(a.m.mem_read(scratch_page,0x1000))
        saved_flag=bytes(a.m.mem_read(base.FLAG,1))
        root=previous.root_fixture(image,reg,rows,row,True,True)
        for lock,rec,pattern,scene in variants:
            a.m.context_restore(ctx)
            a.m.mem_write(base.STACK,stack)
            a.m.mem_write(scratch_page,saved_scratch)
            a.m.mem_write(base.FLAG,saved_flag)
            a.m.mem_write(previous.ROOT,root)
            a.m.mem_write(previous.PROBE,b"\x00")
            a.m.mem_write(previous.SCENE_STATE,struct.pack("<I",scene))
            a.m.mem_write(TARGET,bytes([lock]))
            a.lock_fixture=lock
            flags=bytearray([pattern]*39)
            flags[LOCK2_TARGET-FAMILY_FIRST]=rec
            a.m.mem_write(FAMILY_FIRST,bytes(flags))
            a.family_fixture={FAMILY_FIRST+i:v for i,v in enumerate(flags)}
            a.rec_fixture=rec
            rec_canary=bytes(a.m.mem_read(LOCK2_TARGET-1,3))
            canary=bytes(a.m.mem_read(TARGET-1,3))
            outcome,_,_,_=a.callback_case()
            base.require(outcome=="returned","previous callback failed")
            outcome,steps,writes,_=a.post_case()
            base.require(bytes(a.m.mem_read(TARGET-1,3))==canary and bytes(a.m.mem_read(LOCK2_TARGET-1,3))==rec_canary and bytes(a.m.mem_read(FAMILY_FIRST,39))==flags and
                         bytes(a.m.mem_read(previous.ROOT,len(root)))==root,"read-only setting/root changed")
            st=stats[lock,rec,pattern,scene]
            st["outcomes"][outcome]+=1
            st["entries"]+=a.post_entries
            st["returns"]+=a.post_returns
            st['repeat_entries']+=a.repeat_entries
            st['repeat_returns']+=a.repeat_returns
            st['third_entries']+=a.third_entries
            st['third_returns']+=a.third_returns
            st['recursive_calls'].update(a.recursive_calls)
            st["steps"]=max(st["steps"],steps)
            st["writes"]=max(st["writes"],writes)
            st["reads"].update(a.bss_reads)
            if outcome=="returned":
                status=a.m.reg_read(arm.UC_ARM_REG_R0)
                base.require(status in (0,1,2,3),"outer policy return domain")
                st["statuses"][status]+=1
            if (full_repeat or prefixes==1) and outcome=="unqualified_call_"+hex(base.POLICY) and a.recursive_calls==[(6,24)]:
                nested_steps=a.next_nested_case()
                inner,inner_steps,_,_=a.inner_case()
                rep=dict(prefix=[shooting,mode,context,row],nested_steps=nested_steps,inner_steps=inner_steps,inner_outcome=inner)
                if inner=="returned_1":
                    unwind,unwind_steps,seen=a.unwind_case()
                    rep.update(unwind_outcome=unwind,unwind_steps=unwind_steps,shared_statuses=list(seen))
                    ready=False
                    if unwind=="unqualified_call_"+hex(previous.CALLBACK):
                        callback,_,_,_=a.callback_case()
                        rep["first_callback_outcome"]=callback
                        ready=callback=="returned"
                    elif unwind=="unqualified_call_0x14ca8ec":
                        rep["first_callback_outcome"]="not_invoked_on_native_status_path"
                        ready=True
                    if ready:
                        end,steps,_,_=a.post_case()
                        rep.update(post_outcome=end,post_steps=steps,post_returns=a.post_returns,repeat_returns=a.repeat_returns,third_returns=a.third_returns,next_recursive_calls=a.recursive_calls)
                        if end=="returned":
                            actual=a.m.reg_read(arm.UC_ARM_REG_R0)
                            base.require(actual in (0,1,2,3),"repeat outer status domain")
                            rep["outer_status"]=actual
                base.require(bytes(a.m.mem_read(previous.ROOT,len(root)))==root and bytes(a.m.mem_read(FAMILY_FIRST,39))==flags and a.m.mem_read(TARGET,1)[0]==lock,"repeat stage settings fixture changed")
                key=(lock,rec,pattern,scene)
                repeat_totals[key][rep.get("post_outcome",rep.get("unwind_outcome",rep["inner_outcome"]))]+=1
                if "outer_status" in rep:
                    repeat_statuses[key][rep["outer_status"]]+=1
                if prefixes==1:
                    representative[str(lock)+"_"+str(rec)+"_"+str(pattern)+"_"+hex(scene)]=rep
    base.require(prefixes==174 and all(sum(st["outcomes"].values())==174 for st in stats.values()),"same input grid")
    result={}
    for (lock,rec,pattern,scene),st in stats.items():
        result[str(lock)+"_"+str(rec)+"_"+str(pattern)+"_"+hex(scene)]=dict(lock_kind=lock,record_menu_lock=rec,family_fixture_pattern=pattern,synthetic_scene_state=scene,cases=174,
                         post_outcomes=dict(st["outcomes"]),outer_statuses=dict(st["statuses"]),
                         post_callback_entries=st["entries"],post_callback_returns=st["returns"],repeat_callback_entries=st['repeat_entries'],repeat_callback_returns=st['repeat_returns'],third_callback_entries=st['third_entries'],third_callback_returns=st['third_returns'],next_recursive_call_counts={str(k):v for k,v in st['recursive_calls'].items()},
                         second_repeat_outcomes=dict(repeat_totals[lock,rec,pattern,scene]),second_repeat_outer_statuses=dict(repeat_statuses[lock,rec,pattern,scene]),
                         max_post_instructions=st["steps"],max_stack_writes=st["writes"],
                         bss_read_spans=[[hex(addr),n] for addr,n in sorted(st["reads"])])
    return dict(actual_prefixes=prefixes,callback_replays=prefixes*len(variants),variants=result,
                static=static,lock_property_domain_verified=True,lock_fixture_is_synthetic=True,
                root_fixture_is_synthetic=True,probe_runtime_owner_qualified=False,
                settings_setter_executed=False,callbacks_stubbed=0,nonstack_writes_allowed=False,
                stock_policy_full_returns=sum(sum(st["statuses"].values()) for st in stats.values())+sum(sum(c.values()) for c in repeat_statuses.values()),
                full_repeat_grid=full_repeat,repeat_cases=sum(sum(c.values()) for c in repeat_totals.values()),
                representative_repeat=representative,native_visibility_qualified=False,physical_camera=False,camera_jpeg=False,
                firmware_modified=False,boot_authorized=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("image","dat","recipe","locator","catalog","deps","out"):
        p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--full-repeat",action="store_true")
    a=p.parse_args()
    base.require(base.digest(a.dat)==base.DAT_SHA and base.digest(a.catalog)==base.CAT_SHA,"input identity")
    image=a.image.read_bytes()
    mmap=base.memory_map(image,json.loads(a.recipe.read_text()),json.loads(a.locator.read_text()))
    base.require(base.SECTION5 in mmap["initialized_intervals"] and all(r in mmap["bss_intervals"] for r in base.BSS)
                 and any(lo<=TARGET<hi for lo,hi in base.BSS),"memory identity")
    base.static_check(image)
    sys.path.insert(0,str(a.deps))
    import unicorn
    from unicorn import arm_const
    import capstone
    result=audit_catalog(image,unicorn,arm_const,json.loads(a.catalog.read_text(encoding="utf-8")),capstone)
    result["continuation"]=continue_policy(image,unicorn,arm_const,capstone,result["qualification"]["domain"],result["secondary_qualification"]["domain"],result["family_qualification"],a.full_repeat)
    result.update(model="X100F",version="2.12",image_sha256=base.IMAGE_SHA,source_sha256=base.DAT_SHA)
    with a.out.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2)
        f.write("\n")
    print(json.dumps(result,indent=2))

if __name__=="__main__":
    main()
