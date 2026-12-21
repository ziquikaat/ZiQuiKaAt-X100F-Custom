"""Static exact-model filesystem backend linkage audit (X100F 2.12).
No execution of camera instructions, no device, boot or persistent writes.
Addresses are static evidence only, not callable ABI or placement permission.
"""
import argparse
import csv
import json
import struct
import sys
from collections import Counter
from pathlib import Path

from tools.x100f_memory_ownership_audit import DAT_SHA, IMAGE_SHA, digest, memory_map, require
from tools.x100f_native_reference_audit import scan, mov_pair, arm_bl

ROOT = 0x111a26c
DRIVE = 0x111b0d8
TABLE = 0x950400
PEER = 0xa50400
PEER_DELTA = PEER - TABLE
INIT = 0xcc84e0
INIT_CALLER = 0xcd3c40
TABLE_WORDS = 48
# Static initialized regions only. No MMIO or BSS execution.
SPANS = ((0x950400,0x989e80),(0xa50400,0xa89e80),(0xb51000,0xf62d14),
         (0x135c000,0x19cb000),(0x22fa000,0x2ae3000))
OPS = {
    "open": (0xcc901c,63,0x74,0x9640e4,0x9637f4),
    "read": (0xcc9118,12,0x78,0x964198,0x963a70),
    "close": (0xcc9178,12,0x80,0x964258,0x963d6c),
    "seek": (0xcc91ec,17,0x88,0x964384,0x963f08),
    "abort": (0xcc9230,12,0x8c,0x9643e4,None),
    "stat": (0xcc95d4,19,0xbc,0x964abc,None),
}
SUMMARY = {
    "table_init": (INIT,30,{0xccd5d4,0xcd3370}),
    "drive_lookup": (0xcc878c,21,set()),
    "open_backend": (0x9640e4,10,{0x9637f4}),
    "read_backend": (0x964198,9,{0x963a70}),
    "close_backend": (0x964258,9,{0x963d6c}),
    "seek_backend": (0x964384,11,{0x963f08}),
    "abort_backend": (0x9643e4,37,{0x965aa8,0x965bf4,0x968534,0xcca5a8}),
    "stat_backend": (0x964abc,13,{0x965aa8,0x966b4c}),
    "open_worker": (0x9637f4,159,{0x9589c4,0x9589e0,0x958a00,0x963740,0x963788,0x9637b4,0x965aa8,0x966c50,0x9678e4,0x968534,0x977fc0,0xcca5a8}),
    "read_worker": (0x963a70,98,{0x9589c4,0x963740,0x963788,0x9637b4,0x965aa8,0x968534,0xcca5a8}),
    "close_worker": (0x963d6c,103,{0x9589c4,0x963740,0x963788,0x9637b4,0x965aa8,0x968534,0x977fc0,0xcca5a8}),
    "seek_worker": (0x963f08,112,{0x9589c4,0x9589e0,0x963740,0x963788,0x9637b4,0x965aa8,0x968534,0xcca5a8}),
    "init_dependency_a": (0xccd5d4,8,set()),
    "init_dependency_b": (0xcd3370,8,set()),
}


def pair_at(image, pc, expected):
    got=mov_pair(*struct.unpack_from("<II",image,pc))
    require(got is not None and got[1]==expected,"address materialization mismatch")
    return got[0]


def one(d,image,pc):
    seq=list(d.disasm(image[pc:pc+4],pc))
    require(len(seq)==1 and seq[0].size==4,"single instruction decode")
    return seq[0]


def reg(arm,n):
    require(0<=n<=12,"tracked register out of scope")
    return getattr(arm,"ARM_REG_R"+str(n))


def register_store(image,d,arm):
    # Exact adjacent immediate pairs and exact store source/base. Do not
    # infer dynamic execution merely from static registration instructions.
    base=reg(arm,pair_at(image,0xcc84e8,ROOT))
    value=reg(arm,pair_at(image,0xcc84f0,TABLE))
    s=one(d,image,0xcc84f8)
    require(s.id==arm.ARM_INS_STR and len(s.operands)==2
            and s.operands[0].type==arm.ARM_OP_REG and s.operands[0].reg==value
            and s.operands[1].type==arm.ARM_OP_MEM and s.operands[1].mem.base==base
            and s.operands[1].mem.index==0 and s.operands[1].mem.disp==0,
            "backend root store mismatch")
    base2=reg(arm,pair_at(image,0xcc8514,DRIVE))
    m=one(d,image,0xcc851c);s2=one(d,image,0xcc8520)
    require(m.id==arm.ARM_INS_MOV and len(m.operands)==2 and m.operands[0].type==arm.ARM_OP_REG
            and m.operands[1].type==arm.ARM_OP_IMM and m.operands[1].imm==0
            and s2.id==arm.ARM_INS_STR and len(s2.operands)==2
            and s2.operands[0].type==arm.ARM_OP_REG and s2.operands[0].reg==m.operands[0].reg
            and s2.operands[1].type==arm.ARM_OP_MEM and s2.operands[1].mem.base==base2
            and s2.operands[1].mem.index==0 and s2.operands[1].mem.disp==0,
            "drive root initial zero mismatch")
    return {"backend_root":hex(ROOT),"initial_table":hex(TABLE),"drive_root":hex(DRIVE),
            "initial_drive_word":0,"store_sites":[hex(0xcc84f8),hex(0xcc8520)]}


def refs_and_calls(image,d,arm):
    refs=scan(image,SPANS,(ROOT,DRIVE,TABLE,PEER,0x105ce9c))
    counts=Counter(t for _,_,_,t in refs)
    require(counts==Counter({ROOT:79,DRIVE:50,TABLE:1,0x105ce9c:5}),"reference scope changed")
    writes={}
    for target in (ROOT,DRIVE):
        first=[]
        for pc,q,r,t in refs:
            if t!=target:continue
            tracker=reg(arm,r)
            # First use only: direct memory store before a branch or register
            # clobber. This does not exclude other aliases/indirect writers.
            for ins in d.disasm(image[q+4:q+4+32*4],q+4):
                if ins.mnemonic.startswith("str") and any(
                    op.type==arm.ARM_OP_MEM and op.mem.base==tracker for op in ins.operands):
                    first.append(ins.address)
                if (ins.group(1) or ins.group(2) or tracker in ins.regs_access()[1]):
                    break
        writes[target]=first
    require(writes=={ROOT:[0xcc84f8],DRIVE:[0xcc8520]},"direct observed writer mismatch")
    calls=[]
    for lo,hi in SPANS:
        for i,(word,) in enumerate(struct.iter_unpack("<I",memoryview(image)[lo:hi])):
            pc=lo+4*i
            if arm_bl(pc,word)==INIT:
                calls.append(pc)
    require(calls==[INIT_CALLER],"initializer direct caller mismatch")
    return {"reference_counts":{hex(k):v for k,v in counts.items()},
            "direct_first_use_writers":{hex(k):[hex(x) for x in v] for k,v in writes.items()},
            "initializer_direct_call_sites":[hex(x) for x in calls],
            "exhaustive_indirect_writes":False}


def table_entries(image,d,arm):
    arr=struct.unpack_from("<48I",image,TABLE)
    other=struct.unpack_from("<48I",image,PEER)
    require(len(set(arr))==len(set(other))==TABLE_WORDS
            and all(0x950400<=a<0x989e80 and 0xa50400<=b<0xa89e80
                    and a%4==b%4==0 and b-a==PEER_DELTA for a,b in zip(arr,other)),
            "mirrored table identity")
    result={}
    for name,(entry,count,off,target,worker) in OPS.items():
        require(arr[off//4]==target,"operation target identity")
        seq=list(d.disasm(image[entry:entry+4*count],entry))
        require(len(seq)==count,"dispatcher decoded instruction count")
        offsets=[o.mem.disp for i in seq for o in i.operands if o.type==arm.ARM_OP_MEM
                 and i.mnemonic.startswith("ldr")]
        require(off in offsets,"dispatcher slot load")
        indirect=sum(i.id in (arm.ARM_INS_BX,arm.ARM_INS_BLX) and i.operands
                     and i.operands[0].type==arm.ARM_OP_REG for i in seq)
        require(indirect==1,"dispatcher indirect branch shape")
        if worker is not None:
            # Confirm direct worker edge in exact Ghidra function extent via
            # a narrow entry span, not the entire gap to next table entry.
            extent=SUMMARY[name+"_backend"][1]*4
            edges=[arm_bl(pc,struct.unpack_from("<I",image,pc)[0])
                   for pc in range(target,target+extent,4)]
            require(worker in edges,"direct worker edge")
        result[name]={"dispatcher":hex(entry),"table_offset":off,"backend":hex(target),
                      "peer_candidate":hex(other[off//4]),"worker":hex(worker) if worker else None}
    return {"compared_entries":TABLE_WORDS,"unique_targets":TABLE_WORDS,
            "matching_relocated_entries":TABLE_WORDS,"operations":result,
            "abort_not_approved":True,"physical_sd_mapping_verified":False}


def verify_summary(path):
    with path.open(encoding="utf-8",newline="") as f:
        rows=list(csv.DictReader(f,delimiter="\t"))
    require(len(rows)==len(SUMMARY) and {r["candidate"] for r in rows}==set(SUMMARY),
            "focused static result scope")
    workers={}
    for r in rows:
        addr,n,edges=SUMMARY[r["candidate"]]
        require(int(r["address"],16)==addr and int(r["instructions"])==n
                and r["function_created"]==r["decompile_ok"]=="true"
                and {int(x,16) for x in r["call_targets"].split(",") if x}==edges,
                "focused static summary changed")
        if r["candidate"].endswith("_worker"):
            workers[r["candidate"]]={"instructions":n,"direct_call_targets":len(edges)}
    return {"focused_functions":len(rows),"worker_counts":workers,
            "summary_sha256":digest(path),"read_only_analysis":True}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("image","dat","recipe","locator","deps","summary","out"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    require(digest(a.dat)==DAT_SHA,"stock DAT identity")
    image=a.image.read_bytes()
    m=memory_map(image,json.loads(a.recipe.read_text()),json.loads(a.locator.read_text()))
    require(all(x in m["initialized_intervals"] for x in SPANS),"initialized scope")
    sys.path.insert(0,str(a.deps))
    import capstone
    from capstone import arm
    d=capstone.Cs(capstone.CS_ARCH_ARM,capstone.CS_MODE_ARM)
    d.detail=True
    result={"model":"X100F","version":"2.12","source_sha256":DAT_SHA,"image_sha256":IMAGE_SHA,
            "registration":register_store(image,d,arm),"references":refs_and_calls(image,d,arm),
            "table":table_entries(image,d,arm),"focused_analysis":verify_summary(a.summary),
            "stock_code_executed":False,"camera_io":False,"sd_io":False,"firmware_modified":False,
            "native_abi_qualified":False,"boot_authorized":False}
    with a.out.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2);f.write("\n")
    print("Exact static registration and table check PASS; "+str(TABLE_WORDS)+" mirrored entries; "
          +str(len(OPS))+" operation targets; "+str(len(SUMMARY))+" focused functions. No runtime authorization.")


if __name__=="__main__":
    main()
