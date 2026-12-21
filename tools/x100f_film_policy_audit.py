"""Offline exact-X100F Film policy scratch / four-field table audit.
All execution is in Unicorn with pinned stock RX pages and synthetic BSS.
No camera, device hooks, ISP, SD, persistent writes, or deployable payload.
"""
import argparse
import itertools
import json
import struct
import sys
from collections import Counter
from pathlib import Path

from tools.x100f_memory_ownership_audit import DAT_SHA, IMAGE_SHA, digest, memory_map, require
from tools.x100f_menu_table_audit import CAT_SHA, SECTION5, descriptor
from tools.x100f_menu_resolver_audit import registry, TABLE
from tools.x100f_fn_route_audit import static_check
from tools.x100f_property_dispatch_audit import conversion_rows, convert_ref
from tools.x100f_menu_consumer_audit import CODE, STACK, SP
from tools.x100f_menu_initial_audit import FLAG, FILM_STATE
from tools.x100f_color_route_audit import MODES, policy_tables, policy_ref

PRODUCER = 0xc0fa48
PRODUCER_END = 0xc1070c
SCRATCH = 0x1b6b1cc
EXTENT = 0x7a
SHADOW = 0x112f560
MATRIX = 0xb541a8
EVAL = 0xbec8c4
POLICY = 0x14ca15c
POLICY_STOP = 0x14ce048
RECURSIVE_GATE = 0x14ce0e8
INNER_GATE = 0x14c991c
RET = 0x60000000
WILD = 0x7ffffffe
OFFSETS = (0, 0x3a, 0x2e, 0x16)
HEADER = 0xe45ba4
ROWS = 0xe49f20
BSS = ((0xf63000, 0x135c000), (0x19cb000, 0x22fa000))
PRODUCER_CALLS = frozenset((0xb524d8, 0xb510b8, 0xb52540, 0xb5278c,
    0xb527a8, 0xb52ec8, 0xb52a08, 0xc0f7f4, 0xb527c8, 0xb52594,
    0xc0f6f8, 0xc094d4, 0xc08728, 0xb52b10, 0xc1baac))
MATRIX_RANGES = ((MATRIX,0xb5421c),(EVAL,0xbeca9c))
# Stock getter dispatcher is a fixed, read-only bounded band. Unknown call
# targets and every non-stack/non-output write still fail closed.
PRODUCER_RANGES = ((PRODUCER,PRODUCER_END),(0xb524d8,0xb524e8),
    (0xbebe64,0xbebfe0),(0xb52540,0xb525e8),(0xb5278c,0xb527fc),
    (0xb52ec8,0xb52f40),(0xb510b8,0xb510d8),(0xbeb0d8,0xbeb104),
    (0xbeb2fc,0xbeb324),(0xc18e24,0xc18e3c),(0xbe2500,0xbeb0d8),
    (0xb52a08,0xb52a94),(0xb528d0,0xb52904),(0xc0f7f4,0xc0f8b4),
    (0xc0f6f8,0xc0f714),(0xc094d4,0xc09580),(0xc08728,0xc08740),
    (0xc1baac,0xc1bb38),(0xb52b10,0xb52b70),(0xbed9dc,0xbedb38))
POLICY_RANGES = ((POLICY,0x14cacdc),(0x14cdf70,POLICY_STOP)) + PRODUCER_RANGES + MATRIX_RANGES
TAIL_RANGES = ((POLICY_STOP,RECURSIVE_GATE),(0x14d34ec,0x14d34f4),
               (0x14d3494,0x14d349c),(0x14d3f50,0x14d3f5c),
               (0xb53470,0xb53480),(0xb53490,0xb534a0),
               (0xbec0b0,0xbec2ac),(0xbec634,0xbec768))
NESTED_RANGES = ((RECURSIVE_GATE,RECURSIVE_GATE+4),(POLICY,0x14ca1e8),
                 (0x14ca8e0,0x14ca8f4),(0x14cacc8,0x14cacdc),
                 (0x14cdf70,0x14cdfcc),(0xb524d8,0xb524e8),(0xbebe64,0xbebfe0))


def static_footprint(image, capstone):
    from capstone import arm
    d = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM)
    d.detail = True
    ins = list(d.disasm(image[PRODUCER:PRODUCER_END], PRODUCER))
    require(len(ins)*4 == PRODUCER_END-PRODUCER and ins[-1].mnemonic=="pop"
            and "pc" in ins[-1].op_str, "producer bounds/return")
    calls = Counter()
    writes = set()
    for i in ins:
        if i.id == arm.ARM_INS_BL:
            require(i.operands[0].type == arm.ARM_OP_IMM, "indirect call")
            calls[i.operands[0].imm] += 1
        if i.mnemonic.startswith("str"):
            mem = i.operands[-1]
            require(mem.type==arm.ARM_OP_MEM and mem.mem.base==arm.ARM_REG_R4
                    and mem.mem.index==0, "unexpected producer store base")
            size=1 if i.mnemonic.startswith("strb") else 4
            off=mem.mem.disp
            require(0<=off and off+size<=EXTENT, "producer write extent")
            writes.add((off,size))
    require(set(calls)==PRODUCER_CALLS and sum(calls.values())==131,
            "producer call graph mismatch")
    require(max(o+s for o,s in writes)==EXTENT, "producer extent mismatch")
    return frozenset(writes), dict(instructions=len(ins), direct_call_sites=sum(calls.values()),
                                  direct_call_targets=len(calls), store_locations=len(writes),
                                  write_extent_bytes=EXTENT,
                                  unique_output_bytes=len({o+i for o,s in writes for i in range(s)}))


def matrix_table(image):
    header = struct.unpack_from("<17I",image,HEADER)
    rows = tuple(struct.unpack_from("<17I",image,ROWS+68*i) for i in range(2))
    require(header[:3]==(0,52,46), "matrix parameter header mismatch")
    require(len(set(header[3:]))==14 and all(0<=v<=255 for v in header[3:]),"candidate header")
    require(all(v==WILD or 0<=v<=255 for row in rows for v in row), "matrix cell bound")
    return header,rows


def matrix_ref(header,rows,context,candidate):
    require(len(header)==17 and all(len(row)==17 for row in rows)
            and len(rows)==2 and len(context)==3,"matrix dimensions")
    require(all(type(v) is int and 0<=v<=255 for v in (*context,candidate)),"byte domain")
    if candidate not in header[3:]:
        return candidate
    col=header.index(candidate,3)
    for row in rows:
        if row[col]!=WILD and all(a==b or a==WILD for a,b in zip(row[:3],context)):
            return row[col]
    return candidate


def write_allowed(address,size,footprint,phase):
    if phase not in ("matrix","tail","nested","producer","policy"):
        return False
    if type(address) is not int or type(size) is not int or size not in (1,2,4,8):
        return False
    if STACK<=address and address+size<=SP:
        return True
    if phase in ("matrix","tail"):
        return False
    if phase=="nested":
        return address==FLAG and size==1
    return (address==FLAG and size==1) or (address-SCRATCH,size) in footprint


class Arena:
    def __init__(self,image,u,arm,footprint):
        self.m=u.Uc(u.UC_ARCH_ARM,u.UC_MODE_ARM)
        self.u,self.arm=u,arm
        self.footprint=footprint
        self.header,self.rows=matrix_table(image)
        self.conv={p:conversion_rows(image,p)[1] for p in (0x2c8,0x1c4,0x1d6,470)}
        self.film_policy=policy_tables(image)[0x1d6]
        for lo,hi in CODE:
            self.m.mem_map(lo,hi-lo)
            self.m.mem_write(lo,image[lo:hi])
            self.m.mem_protect(lo,hi-lo,u.UC_PROT_READ|u.UC_PROT_EXEC)
        for lo,hi in BSS+((STACK,STACK+0x4000),):
            self.m.mem_map(lo,hi-lo,u.UC_PROT_READ|u.UC_PROT_WRITE)
        self.m.hook_add(u.UC_HOOK_CODE,self.on_code)
        self.m.hook_add(u.UC_HOOK_MEM_WRITE,self.on_write)
        self.m.hook_add(u.UC_HOOK_MEM_READ,self.on_read,begin=SCRATCH,end=SCRATCH+EXTENT-1)

    def on_code(self,uc,address,size,data):
        self.steps+=1
        require(size==4 and self.steps<=250000,"instruction bound")
        if self.phase=="tail" and address==RECURSIVE_GATE:
            uc.emu_stop()
            return
        if self.phase=="nested":
            if address==INNER_GATE:
                uc.emu_stop()
                return
            if address==POLICY:
                self.nested_args.append(tuple(uc.reg_read(r) for r in (self.arm.UC_ARM_REG_R0,self.arm.UC_ARM_REG_R1)))
                require(len(self.nested_args)<=2,"nested policy depth bound")
        ranges={"matrix":MATRIX_RANGES,"producer":PRODUCER_RANGES,"policy":POLICY_RANGES,"tail":TAIL_RANGES,"nested":NESTED_RANGES}[self.phase]
        require(any(lo<=address<hi for lo,hi in ranges),"unqualified execution "+hex(address))
        if address==PRODUCER:
            require(uc.reg_read(self.arm.UC_ARM_REG_R0)==SCRATCH,"packed buffer pointer")
            self.producer_entries+=1
        if address==MATRIX:
            require(uc.reg_read(self.arm.UC_ARM_REG_R0)==SCRATCH
                    and uc.reg_read(self.arm.UC_ARM_REG_R1)==0
                    and uc.reg_read(self.arm.UC_ARM_REG_R2)==0,"matrix args")
            self.matrix_entries+=1
            self.matrix_input=tuple(uc.mem_read(SCRATCH+i,1)[0] for i in OFFSETS)

    def on_write(self,uc,access,address,size,value,data):
        require(write_allowed(address,size,self.footprint,self.phase),
                "unqualified write "+hex(address))
        if STACK<=address<SP:
            return
        self.writes.append((address,size,value))

    def on_read(self,uc,access,address,size,value,data):
        self.reads.append((address-SCRATCH,size))

    def call(self,phase,start,args,stop=RET):
        self.phase=phase
        self.steps=0
        self.writes=[]
        self.reads=[]
        self.producer_entries=self.matrix_entries=0
        self.matrix_input=None
        a=self.arm
        regs=(a.UC_ARM_REG_R0,a.UC_ARM_REG_R1,a.UC_ARM_REG_R2,a.UC_ARM_REG_R3,
              a.UC_ARM_REG_R4,a.UC_ARM_REG_R5,a.UC_ARM_REG_R6,a.UC_ARM_REG_R7,
              a.UC_ARM_REG_R8,a.UC_ARM_REG_R9,a.UC_ARM_REG_R10,a.UC_ARM_REG_R11,a.UC_ARM_REG_R12)
        for r,v in zip(regs,args+(0,)*(len(regs)-len(args))):
            self.m.reg_write(r,v)
        self.m.reg_write(a.UC_ARM_REG_SP,SP)
        self.m.reg_write(a.UC_ARM_REG_LR,RET)
        self.m.emu_start(start,stop,count=250000)
        require(self.m.reg_read(a.UC_ARM_REG_PC)==stop,"bounded return/stop")
        if stop==RET:
            require(self.m.reg_read(a.UC_ARM_REG_SP)==SP,"stack balance")
        return self.m.reg_read(a.UC_ARM_REG_R0)

    def matrix_case(self,context,candidate):
        initial=bytearray((i*13+29)&255 for i in range(EXTENT))
        for i,v in zip(OFFSETS,(*context,candidate)):
            initial[i]=v
        self.m.mem_write(SCRATCH,bytes(initial))
        got=self.call("matrix",MATRIX,(SCRATCH,0,0))
        want=matrix_ref(self.header,self.rows,context,candidate)
        require(got==want and not self.writes and self.matrix_entries==1
                and self.producer_entries==0,"matrix output/write mismatch")
        require(self.reads==[(i,1) for i in OFFSETS],"unexpected packed-buffer reads")
        require(bytes(self.m.mem_read(SCRATCH,EXTENT))==initial,"matrix changed input")
        return got,self.steps

    def policy_case(self,mode,context,film,row,shooting=0):
        # Synthetic shadow only; no active settings setter. Other BSS begins zero.
        self.m.mem_write(SHADOW,bytes([shooting]))
        self.m.mem_write(SHADOW+4,bytes([mode]))
        self.m.mem_write(SHADOW+3,bytes([context]))
        self.m.mem_write(FILM_STATE,bytes([film]))
        self.m.mem_write(FLAG,b"\xa5")
        # Full page canary catches unmodeled gaps and boundary damage.
        page=SCRATCH&~0xfff
        initial=bytes((i*17+43)&255 for i in range(0x1000))
        self.m.mem_write(page,initial)
        self.call("policy",POLICY,(470,row),POLICY_STOP)
        require(self.producer_entries==self.matrix_entries==1,"producer/matrix route")
        want=bytearray(initial)
        scratch_writes=[]
        for address,size,value in self.writes:
            if address==FLAG:
                continue
            scratch_writes.append((address-SCRATCH,size))
            rel=address-page
            want[rel:rel+size]=int(value).to_bytes(size,"little")
        require(bytes(self.m.mem_read(page,0x1000))==want,"packed scratch canary")
        require(self.footprint==set(scratch_writes),"producer footprint mismatch")
        film_encoded=convert_ref(self.conv[0x1d6],film,3,0)[0]&255
        film_writes=[value for address,size,value in self.writes if (address,size)==(SCRATCH+0x16,1)]
        require(film_writes==[film_encoded,row],"producer Film conversion/candidate override mismatch")
        # Independently verify the three context bytes actually consumed.
        base=convert_ref(self.conv[0x2c8],mode,3,0)[0]&255
        # Separate stock jump tables: first helper forces 4 for five modes,
        # second helper forces 0 only for mode 7.
        c0=4 if mode in (4,5,6,8,9) else base
        c1=0 if mode==7 else base
        c2=convert_ref(self.conv[0x1c4],context,3,0)[0]&255
        require(self.matrix_input==(c0,c1,c2,row),f"packed consumer input mismatch mode={mode} context={context} film={film} row={row} actual={self.matrix_input} expected={(c0,c1,c2,row)}")
        expected=matrix_ref(self.header,self.rows,(c0,c1,c2),row)
        require(self.m.reg_read(self.arm.UC_ARM_REG_R0)==expected,"matrix output mismatch")
        status=self.m.reg_read(self.arm.UC_ARM_REG_R4)
        require(status==(0 if expected==row else 2),"intermediate comparison mismatch")
        require(self.m.mem_read(FILM_STATE,1)==bytes([film]),"active Film mutation")
        return status,self.steps,len(scratch_writes)


    def nested_case(self):
        """Extend the same accepted-prefix cases to the next unexecuted gate."""
        require(self.m.reg_read(self.arm.UC_ARM_REG_PC)==RECURSIVE_GATE,"nested start")
        before=bytes(self.m.mem_read(SCRATCH,EXTENT))
        self.phase="nested"
        self.steps=0
        self.writes=[]
        self.nested_args=[]
        self.m.emu_start(RECURSIVE_GATE,RET,count=250000)
        require(self.m.reg_read(self.arm.UC_ARM_REG_PC)==INNER_GATE
                and self.m.reg_read(self.arm.UC_ARM_REG_R0)==470
                and self.nested_args==[(6,24),(470,20)],"actual nested policy route")
        require(all(address==FLAG and size==1 for address,size,_ in self.writes)
                and bytes(self.m.mem_read(SCRATCH,EXTENT))==before,"nested scratch mutation")
        return self.steps

    def tail_case(self,shooting,context,row,intermediate):
        """Resume the real policy after comparison; stop before recursion."""
        require(self.m.reg_read(self.arm.UC_ARM_REG_PC)==POLICY_STOP,"tail start")
        value,err=convert_ref(self.conv[470],row,0,3)
        special=shooting==0x2c and context==1
        policy_mode=1 if special else shooting
        allowed,_,_,_=policy_ref(self.film_policy,policy_mode,value)
        if policy_mode in MODES:
            idx=MODES.index(policy_mode)
            count=min(2,sum(flags[idx] in (1,2,3,4) for _,flags in self.film_policy))
        else:
            count=0
        expected=intermediate if allowed else (2 if special else 3)
        if count<=1:
            expected=3
        scratch_before=bytes(self.m.mem_read(SCRATCH,EXTENT))
        self.phase="tail"
        self.steps=0
        self.writes=[]
        self.m.emu_start(POLICY_STOP,RET,count=250000)
        pc=self.m.reg_read(self.arm.UC_ARM_REG_PC)
        require(not self.writes and bytes(self.m.mem_read(SCRATCH,EXTENT))==scratch_before,
                "tail unexpected packed or settings mutation")
        if expected==0:
            require(pc==RECURSIVE_GATE and self.m.reg_read(self.arm.UC_ARM_REG_R4)==0,
                    "expected nested policy gate")
            require(self.m.reg_read(self.arm.UC_ARM_REG_R0)==6
                    and self.m.reg_read(self.arm.UC_ARM_REG_R1)==0x18,"nested request mismatch")
            outcome="nested_gate_reached"
        else:
            require(pc==RET and self.m.reg_read(self.arm.UC_ARM_REG_SP)==SP
                    and self.m.reg_read(self.arm.UC_ARM_REG_R0)==expected,
                    f"policy return mismatch context={shooting} row={row} expected={expected} pc={hex(pc)}")
            outcome=f"returned_{expected}"
        return outcome,self.steps


def run(image,u,arm,capstone,run_policy=True):
    footprint,static=static_footprint(image,capstone)
    a=Arena(image,u,arm,footprint)
    cases=changed=maximum=0
    for context in itertools.product((0,4,255),(0,6,255),(0,1,255)):
        for candidate in range(256):
            got,steps=a.matrix_case(context,candidate)
            changed+=int(got!=candidate)
            cases+=1
            maximum=max(maximum,steps)
    result=dict(model="X100F",version="2.12",image_sha256=IMAGE_SHA,source_sha256=DAT_SHA,
                producer_static=static,matrix_cases=cases,matrix_substitutions=changed,
                matrix_max_instructions=maximum,matrix_reads_four_bytes=True,
                matrix_callbacks_stubbed=0,matrix_input_unchanged=True,
                actual_policy_prefix_completed=False,stock_visibility_policy_completed=False,
                renderer_started=False,physical_key_verified=False,physical_camera=False,
                camera_jpeg=False,firmware_modified=False,boot_authorized=False)
    if run_policy:
        d=descriptor(image,SECTION5,registry(image,SECTION5,TABLE)[13])
        rows=[v for v,_ in d["entries"]]
        require(len(rows)==9,"Film shortcut shape")
        count=blocked=max_steps=max_writes=0
        for mode,context,film,row in itertools.product((0,4,7,9),(0,1,2),(0,7,14),rows):
            status,steps,writes=a.policy_case(mode,context,film,row)
            count+=1
            blocked+=int(status==2)
            max_steps=max(max_steps,steps)
            max_writes=max(max_writes,writes)
        result.update(actual_policy_prefix_completed=True,actual_policy_prefix_cases=count,
                      intermediate_status_2=blocked,policy_max_instructions=max_steps,
                      max_packed_writes=max_writes,policy_callbacks_stubbed=0,
                      scratch_owner_on_device_qualified=False,no_active_setting_mutation=True)
        outcomes=Counter()
        tail_max=nested_count=nested_max=0
        for shooting,mode,context,row in itertools.product((0,)+MODES,(4,7),(0,1),rows):
            status,steps,writes=a.policy_case(mode,context,0,row,shooting)
            outcome,tail_steps=a.tail_case(shooting,context,row,status)
            outcomes[outcome]+=1
            tail_max=max(tail_max,steps+tail_steps)
            if outcome=="nested_gate_reached":
                nested_count+=1
                nested_max=max(nested_max,a.nested_case())
        result.update(policy_tail_cases=sum(outcomes.values()),policy_tail_outcomes=dict(outcomes),
                      policy_return_cases=sum(v for k,v in outcomes.items() if k.startswith("returned_")),
                      policy_tail_combined_max_instructions=tail_max,
                      recursive_prefix_extended_same_cases=nested_count,
                      recursive_prefix_max_instructions=nested_max,
                      inner_gate_executed=False,full_native_visibility_qualified=False)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("image","dat","recipe","locator","catalog","deps","out"):
        p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--matrix-only",action="store_true")
    a=p.parse_args()
    require(digest(a.dat)==DAT_SHA and digest(a.catalog)==CAT_SHA,"input identity")
    image=a.image.read_bytes()
    m=memory_map(image,json.loads(a.recipe.read_text()),json.loads(a.locator.read_text()))
    require(SECTION5 in m["initialized_intervals"] and all(r in m["bss_intervals"] for r in BSS)
            and any(lo<=SCRATCH and SCRATCH+EXTENT<=hi for lo,hi in BSS),"memory identity")
    static_check(image)
    sys.path.insert(0,str(a.deps))
    import unicorn as u
    from unicorn import arm_const
    import capstone
    result=run(image,u,arm_const,capstone,not a.matrix_only)
    with a.out.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2)
        f.write("\n")
    print(json.dumps(result,indent=2))

if __name__=="__main__":
    main()
