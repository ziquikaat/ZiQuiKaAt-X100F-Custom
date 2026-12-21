"""Exact X100F 2.12 drive-selection and mutable filesystem context audit.
Static metadata only: no firmware instructions executed or camera I/O."""
import argparse, csv, json, re, struct, sys
from collections import Counter
from pathlib import Path
from tools.x100f_memory_ownership_audit import DAT_SHA, IMAGE_SHA, digest, sha, require
from tools.x100f_fs_backend_static_audit import SPANS, one, pair_at, reg
from tools.x100f_native_reference_audit import scan, arm_bl

ROOTS={0x111b0d8:50,0x111b0dc:0,0x111b0e0:0,0x9c05d0:328,0x9c05d4:7,0x9c05cc:4,0x16b6c:22}
WRITES={0x111b0d8:[0xcc8520],0x9c05d0:[0x9599f4,0x967228,0x967244,0x96760c,0x967a3c],
        0x9c05d4:[0x9671e0,0x967280,0x967588],0x9c05cc:[0x966c98,0x966d5c]}
PATHS={0x183e91c:("B",[0x14d7430]),0x183eb14:("A",[0x1505940,0x1505a44,0x1506338,0x1506610]),
        0x2a7661c:("A",[0x2a0e030]),0x2a769a0:("C",[0x293357c])}
FUNCTIONS={
"mount":"""dcim_dispatch cc82e8 125
backend_dcim 956fe8 424
backend_path_a 95a7fc 145
backend_path_b 95b13c 303
dcim_b 14d73a8 137
dcim_a1 1505838 86
dcim_a2 1505994 64
dcim_a3 150630c 387
dcim_a4 2a0dfe8 284
dcim_c 2933534 32
card_removal_a 29a3e8c 311
card_removal_b 29a47b0 377
media_lookup_a cd0264 18
media_lookup_b cd0368 21
media_registry 9650f8 7
drive_lookup_group_a cee498 20
drive_lookup_group_b 16200cc 13
drive_lookup_group_c 2a0dbd4 58""",
"owner":"""root_writer_a 95990c 128
root_writer_b 9671ac 40
root_writer_c 9675a8 31
root_writer_d 967960 151
indexed_owner_a 96726c 8
indexed_owner_b 96756c 15
handle_context 966c50 75
queue_setup_owner 968448 59
sd_label_dependency_a 29a3254 36
sd_label_dependency_b 29a32e4 11"""}
EDGES={0x9671ac:[0x9599d4,0x959bac,0x964be0],0x96726c:[0x95999c,0x9599fc,0x959b8c],
       0x96756c:[0x968520],0x9675a8:[0x959b84],0x967960:[0x959a54],
       0x96b5f4:[0x9671e4],0x96b604:[0x967230],0x96b614:[0x967284],
       0x9676dc:[0x967578,0x967590,0x96759c]}

def summaries(directory):
    out={}
    for group,table in FUNCTIONS.items():
        p=directory/("ghidra-results-fs-media-"+group+"-20261218")/"summary.tsv"
        expected={n:(int(a,16),int(c)) for n,a,c in map(str.split,table.splitlines())}
        with p.open(encoding="utf-8",newline="") as f:rows=list(csv.DictReader(f,delimiter="\t"))
        require(len(rows)==len(expected) and {r["candidate"] for r in rows}==set(expected),"static function scope")
        for r in rows:
            require(r["function_created"]==r["decompile_ok"]=="true" and
                (int(r["address"],16),int(r["instructions"]))==expected[r["candidate"]],"function metadata")
        out[group]={"functions":len(rows),"summary_sha256":digest(p)}
    return out

def verify(image,d,arm,capstone):
    targets=tuple(ROOTS)+tuple(PATHS)+(0x2a813b0,)
    refs=scan(image,SPANS,targets)
    counts=Counter(t for _,_,_,t in refs if t in ROOTS)
    require(all(counts[t]==n for t,n in ROOTS.items()),"root counts")
    actual={t:[] for t in WRITES}
    for pc,q,r,t in refs:
        if t not in actual:continue
        rr=reg(arm,r)
        for i in d.disasm(image[q+4:q+4+24*4],q+4):
            if i.mnemonic.startswith("str") and any(o.type==arm.ARM_OP_MEM and o.mem.base==rr for o in i.operands):
                actual[t].append(i.address)
            if rr in i.regs_access()[1] or i.group(capstone.CS_GRP_JUMP) or i.group(capstone.CS_GRP_CALL):break
    require(actual==WRITES,"direct first-use stores")
    path_result={}
    for t,(prefix,sites) in PATHS.items():
        s=image[t:t+80].split(b"\0",1)[0]
        require(b"DCIM" in s and re.search(prefix.encode()+b":",s) is not None,"path anchor")
        require([pc for pc,_,_,a in refs if a==t]==sites,"path xrefs")
        path_result[hex(t)]={"drive_prefix":prefix,"references":[hex(x) for x in sites]}
    t=0x2a813b0
    s=image[t:t+100].split(b"\0",1)[0]
    require(re.search(rb"\bSD\b",s,re.I) and re.search(rb"\bRemove\b",s,re.I),"SD label")
    require([pc for pc,_,_,a in refs if a==t]==[0x29a4300,0x29a4d0c],"SD label refs")
    def ins(pc):return one(d,image,pc)
    def rr(n):return reg(arm,n)
    def pair(pc,root,n):require(pair_at(image,pc,root)==n,"root register")
    def memory(pc,op,value,base,index=None,disp=0,shift=0):
        i=ins(pc);o=i.operands
        require(i.id==op and len(o)==2 and o[0].type==arm.ARM_OP_REG and o[0].reg==rr(value)
          and o[1].type==arm.ARM_OP_MEM and o[1].mem.base==rr(base)
          and o[1].mem.index==(rr(index) if index is not None else 0)
          and o[1].mem.disp==disp and o[1].shift.value==shift,"indexed context/selector provenance")
    def imm(pc,op,n,value):
        i=ins(pc);o=i.operands
        require(i.id==op and len(o)==2 and o[0].type==arm.ARM_OP_REG and o[0].reg==rr(n)
          and o[1].type==arm.ARM_OP_IMM and o[1].imm==value,"immediate provenance")
    pair(0xcc879c,0x111b0d8,3);i=ins(0xcc87a4);o=i.operands
    require(i.id==arm.ARM_INS_SUB and [o[0].reg,o[1].reg,o[2].imm]==[rr(2),rr(0),65],"drive selector index")
    imm(0xcc8794,arm.ARM_INS_CMN,0,1);memory(0xcc87a8,arm.ARM_INS_LDR,3,3,2,shift=2)
    imm(0xcc87ac,arm.ARM_INS_CMN,3,1);pair(0xcc87b4,0x111a26c,2)
    memory(0xcc87bc,arm.ARM_INS_LDR,3,2,3,shift=2);memory(0xcc87c0,arm.ARM_INS_LDR,3,3,disp=28)
    for pc,v in [(0xcee4a4,65),(0xcee4b4,66),(0xcee4c4,67),(0x16200d8,65),(0x16200e8,66)]:
        imm(pc-4,arm.ARM_INS_MOV,0,v)
        require(arm_bl(pc,struct.unpack_from("<I",image,pc)[0])==0xcc878c,"drive lookup caller")
    # Independent operand verification: save shared context into indexed owner,
    # load a different indexed entry, publish it or explicitly set zero.
    pair(0x9671cc,0x9c05d4,3);pair(0x9671d4,0x9c05d0,2)
    memory(0x9671dc,arm.ARM_INS_LDR,2,2);memory(0x9671e0,arm.ARM_INS_STR,2,3,0,shift=2)
    pair(0x96720c,0x9c05d4,3);memory(0x967214,arm.ARM_INS_LDR,3,3,4,shift=2)
    imm(0x967218,arm.ARM_INS_CMP,3,0)
    branch=ins(0x96721c)
    require(branch.id==arm.ARM_INS_B and branch.cc==arm.ARM_CC_EQ and branch.operands[0].imm==0x967238,"zero context branch")
    pair(0x967220,0x9c05d0,2);memory(0x967228,arm.ARM_INS_STR,3,2)
    for p,s in [(0x9599e8,0x9599f4),(0x967238,0x967244),(0x967600,0x96760c)]:
        pair(p,0x9c05d0,3);imm(s-4,arm.ARM_INS_MOV,2,0);memory(s,arm.ARM_INS_STR,2,3)
    # First-use scan is not exhaustive: indexed table setup stores 0 at slots
    # 0/1/2 in one routine and a conditional indexed clear in the switch.
    # Previous immediate-pair scanner intentionally only matches AL pairs.
    # This adjacent pair and zero store are explicitly predicated EQ.
    require(struct.unpack_from('<I',image,0x9671fc)[0]&0x0ff00000==0x03000000,"conditional MOVW encoding")
    imm(0x9671fc,arm.ARM_INS_MOV,3,0x05d4);imm(0x967200,arm.ARM_INS_MOVT,3,0x009c)
    imm(0x967204,arm.ARM_INS_MOV,2,0)
    memory(0x967208,arm.ARM_INS_STR,2,3,0,shift=2)
    require(all(ins(pc).cc==arm.ARM_CC_EQ for pc in (0x9671fc,0x967200,0x967204,0x967208)),"conditional indexed clear")
    pair(0x96757c,0x9c05d4,4);imm(0x967584,arm.ARM_INS_MOV,5,0)
    for p,off in [(0x967588,0),(0x967594,4),(0x9675a0,8)]:memory(p,arm.ARM_INS_STR,5,4,disp=off)
    pair(0x967a34,0x9c05d0,4);memory(0x967a30,arm.ARM_INS_LDR,0,5,disp=4)
    memory(0x967a3c,arm.ARM_INS_STR,0,4)
    got={t:[] for t in EDGES}
    for lo,hi in SPANS:
        for idx,(w,) in enumerate(struct.iter_unpack("<I",memoryview(image)[lo:hi])):
            pc=lo+idx*4;t=arm_bl(pc,w)
            if t in got:got[t].append(pc)
    require(got==EDGES,"context direct call edges")
    for pc,target in [(0x96b5fc,0x96fec4),(0x96b60c,0x970008),(0x96b61c,0x97015c)]:
        i=ins(pc);require(i.id==arm.ARM_INS_BL and i.operands[0].imm==target,"context transit edge")
    return {"direct_reference_counts":{hex(t):counts[t] for t in ROOTS},
            "observed_first_use_stores":{hex(t):[hex(x) for x in xs] for t,xs in actual.items()},
            "literal_dcim_prefix_candidates":path_result,
            "sd_remove_label_references":["0x29a4300","0x29a4d0c"],
            "sd_remove_semantics_qualified":False,
            "drive_lookup":{"selector_offset":65,"indexed_drive_word_size":4,"backend_slot_offset":28,
                 "observed_constant_callers":{"0xcee498":[65,66,67],"0x16200cc":[65,66]}},
            "shared_context":{"root":"0x9c05d0","indexed_root":"0x9c05d4","save":"0x9671e0",
                "load_and_publish":["0x967214","0x967228"],"zero_branch":"0x967244",
                "indexed_clear":["0x967208","0x967280"],"setup_clear_offsets":[0,4,8],
                "alternate_pointer_publish":"0x967a3c","not_exclusive_lease":True,
                "direct_call_edges":{hex(t):[hex(p) for p in ps] for t,ps in got.items()},
                "next_transit_targets":["0x96fec4","0x970008","0x97015c"]},
            "exhaustive_alias_coverage":False,"physical_sd_mapping_verified":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("image","dat","analysis","deps","out"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    require(digest(a.dat)==DAT_SHA,"exact DAT")
    image=a.image.read_bytes();require(sha(image)==IMAGE_SHA,"exact decoded image")
    sys.path.insert(0,str(a.deps))
    import capstone
    from capstone import arm
    d=capstone.Cs(capstone.CS_ARCH_ARM,capstone.CS_MODE_ARM);d.detail=True
    result={"model":"X100F","version":"2.12","source_sha256":DAT_SHA,"image_sha256":IMAGE_SHA,
            "focused_readonly_analysis":summaries(a.analysis),**verify(image,d,arm,capstone),
            "native_port_qualified":False,"hardware_verified":False,"stock_code_executed":False,
            "camera_io":False,"sd_io":False,"firmware_modified":False,"boot_authorized":False}
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with a.out.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2);f.write("\n")
    print("PASS: 28 focused functions, drive selector, A/B/C DCIM candidates, mutable indexed context and edges")
if __name__=="__main__":main()
