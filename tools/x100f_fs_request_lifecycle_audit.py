"""Pinned X100F 2.12 filesystem request lifetime evidence; static only."""
import argparse, csv, json, struct, sys
from collections import Counter
from pathlib import Path
from tools.x100f_memory_ownership_audit import DAT_SHA, IMAGE_SHA, digest, sha, require
from tools.x100f_fs_backend_static_audit import SPANS
from tools.x100f_native_reference_audit import scan, arm_bl

# name, entry, instruction count, indirect calls, stores, back edges
GROUPS = [
("request", """common_a 9589c4 7 0 0 0
common_b 963740 18 0 1 0
common_c 963788 11 0 1 0
common_d 9637b4 16 0 0 0
common_e 965aa8 64 0 0 0
common_f 968534 20 0 5 0
common_g cca5a8 4 0 0 0
open_seek_common 9589e0 8 0 2 0
open_close_common 977fc0 13 0 3 1
offset_callback 1535c58 10 0 0 0
read_callback 1666dcc 11 0 4 0
close_callback 1666df8 10 0 3 0
open_callback 1666da0 11 0 4 0"""),
("dependency", """wait_candidate ccacc8 19 0 1 0
release_candidate ccad14 26 0 1 0
submit_candidate ccb12c 102 1 7 0
copy_candidate cce3c0 101 0 9 7
diagnostic_candidate 57e20 17 0 1 0
media_candidate cd0810 33 0 2 0
callback_signal_candidate ccaa40 29 0 1 0
stat_media_helper 966b4c 65 0 3 0
abort_media_helper 965bf4 4 0 0 0"""),
("consumer", """consumer 968164 44 1 8 1
dispatch_neighbor 968214 89 0 5 2
queue_setup_a 968378 42 0 9 0
queue_setup_b 968448 59 0 13 0
receive_primitive ccb37c 46 0 5 0
queue_create ccad9c 151 0 13 0
queue_register cca120 151 0 14 1""")]
ROOTS={0x9c18b8:48,0x9c18b9:4,0x9c18c1:3,0x9c0500:3,
       0x1a3d8fc:12,0x1b8a5e4:19}

def summaries(directory,image):
    out={}
    for group,table in GROUPS:
        p=directory/("ghidra-results-fs-"+group+"-20261218")/"summary.tsv"
        expected={r[0]:(int(r[1],16),*map(int,r[2:])) for r in map(str.split,table.splitlines())}
        with p.open(encoding="utf-8",newline="") as f:
            rows=list(csv.DictReader(f,delimiter="\t"))
        require(len(rows)==len(expected) and {r["candidate"] for r in rows}==set(expected),"summary scope")
        for r in rows:
            a,n,ind,stores,back=expected[r["candidate"]]
            require(r["function_created"]==r["decompile_ok"]=="true"
                    and int(r["address"],16)==a
                    and tuple(int(r[k]) for k in ("instructions","indirect_calls","stores","back_edges"))==(n,ind,stores,back),
                    "focused function metadata")
            # Exact image direct call targets in focused function bounds.
            edges={arm_bl(pc,struct.unpack_from("<I",image,pc)[0]) for pc in range(a,a+n*4,4)}-{None}
            reported={int(x,16) for x in r["call_targets"].split(",") if x}
            require(reported<=edges, "reported direct calls not present in pinned image")
        out[group]={"functions":len(rows),"summary_sha256":digest(p)}
    return out

def trace(d,arm,image,start,n):
    # Small straight-line provenance only. No camera execution or output of
    # stock instructions. Unknown definitions invalidate the register.
    regs=[getattr(arm,"ARM_REG_R"+str(i)) for i in range(13)]+[arm.ARM_REG_SP,arm.ARM_REG_LR,arm.ARM_REG_PC]
    vals={r:("arg",i,0) for i,r in enumerate(regs)}
    vals[arm.ARM_REG_SP]=("stack",0,0)
    stores=[];calls={}
    def add(v,delta):
        if isinstance(v,int):return (v+delta)&0xffffffff
        if isinstance(v,tuple) and v[0] in ("arg","stack"):return (v[0],v[1],v[2]+delta)
        return None
    for pc in range(start,start+n*4,4):
        word=struct.unpack_from("<I",image,pc)[0]
        ins=list(d.disasm(image[pc:pc+4],pc))
        require(len(ins)==1,"decode scope");i=ins[0];o=i.operands;new={}
        def val(op):
            if op.type==arm.ARM_OP_REG and op.shift.type==arm.ARM_SFT_INVALID:return vals.get(op.reg)
            if op.type==arm.ARM_OP_IMM:return op.imm&0xffffffff
        if word&0x0ff00000 in (0x03000000,0x03400000):
            r=regs[(word>>12)&15];imm=((word>>4)&0xf000)|(word&0xfff)
            if word&0x0ff00000==0x03000000:new[r]=imm
            elif isinstance(vals.get(r),int):new[r]=(vals[r]&65535)|(imm<<16)
        elif i.id==arm.ARM_INS_MOV and len(o)==2:new[o[0].reg]=val(o[1])
        elif i.id in (arm.ARM_INS_ADD,arm.ARM_INS_SUB) and len(o)==3 and isinstance(val(o[2]),int):
            new[o[0].reg]=add(val(o[1]),val(o[2]) if i.id==arm.ARM_INS_ADD else -val(o[2]))
        elif i.mnemonic=="push":new[arm.ARM_REG_SP]=add(vals.get(arm.ARM_REG_SP),-4*len(o))
        elif i.mnemonic.startswith(("str","ldr")) and len(o)>=2 and o[1].type==arm.ARM_OP_MEM:
            m=o[1].mem;at=None if m.index else (pc+8+m.disp if m.base==arm.ARM_REG_PC else add(vals.get(m.base),m.disp))
            width=1 if i.id in (arm.ARM_INS_STRB,arm.ARM_INS_LDRB) else 2 if i.id in (arm.ARM_INS_STRH,arm.ARM_INS_LDRH) else 4
            if i.mnemonic.startswith("str"):stores.append((pc-start,at,width,val(o[0])))
            elif m.base==arm.ARM_REG_PC and isinstance(at,int) and 0<=at<len(image)-3:new[o[0].reg]=struct.unpack_from("<I",image,at)[0]
            else:new[o[0].reg]=("load",at,width)
        if i.id==arm.ARM_INS_BL and o[0].type==arm.ARM_OP_IMM:
            calls[o[0].imm]=[vals.get(r) for r in regs[:4]]
            for r in regs[:4]+[regs[12],regs[14]]:vals.pop(r,None)
        for r in i.regs_access()[1]:vals.pop(r,None)
        vals.update(new)
    return stores,calls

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
    groups=summaries(a.analysis,image)
    counts=Counter(t for _,_,_,t in scan(image,SPANS,tuple(ROOTS)))
    require(counts==Counter(ROOTS),"queue/callback roots changed")
    stores,calls=trace(d,arm,image,0x968534,20)
    fields=[(0x10,0,2),(0x18,2,1),(0x20,3,1),(0x28,4,4),(0x30,8,4)]
    require(stores==[(site,("stack",0,-20+off),width,("load",("arg",0,off),width)) for site,off,width in fields],"request provenance")
    require(calls[0xccb12c][:2]==[("load",0x9c18b8,1),("stack",0,-20)],"queue submit origins")
    require(arm_bl(0x9681d4,struct.unpack_from("<I",image,0x9681d4)[0])==0xccb37c,"queue receiver edge")
    callbacks={}
    for name,entry,n,expected in (
        ("open",0x1666da0,11,[(0x1a3d8fc,4,("arg",1,0)),(0x1a3d900,4,("arg",0,0)),(0x1a3d908,1,0)]),
        ("read",0x1666dcc,11,[(0x1a3d904,4,("arg",1,0)),(0x1a3d900,4,("arg",0,0)),(0x1a3d908,1,0)]),
        ("close",0x1666df8,10,[(0x1a3d900,4,("arg",0,0)),(0x1a3d908,1,0)])):
        s,c=trace(d,arm,image,entry,n)
        actual=[(at,w,v) for _,at,w,v in s if isinstance(at,int)]
        require(actual==expected and not c,"callback write provenance")
        callbacks[name]={"entry":hex(entry),"global_writes":[{"address":hex(at),"width":w,"source":v} for at,w,v in actual]}
    _,offset=trace(d,arm,image,0x1535c58,10)
    require(offset[0xccaa40][:2]==[("load",0x1b8a5e4,1),1],"offset callback signal")
    result={"model":"X100F","version":"2.12","source_sha256":DAT_SHA,"image_sha256":IMAGE_SHA,
        "read_only_analysis":groups,"reference_counts":{hex(k):v for k,v in sorted(counts.items())},
        "request":{"bytes":12,"fields":[{"offset":o,"width":w} for _,o,w in fields],"stack_local":True,
        "submit":"0xccb12c","receiver":"0xccb37c","receiver_call":"0x9681d4","copy_all_paths_proven":False},
        "callbacks":callbacks,"offset_callback_separate_signal":True,
        "shared_result_globals_no_request_id_in_observed_writes":True,
        "physical_sd_mapping_verified":False,"native_port_qualified":False,"hardware_verified":False,
        "stock_code_executed":False,"camera_io":False,"sd_io":False,"firmware_modified":False,"boot_authorized":False}
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with a.out.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2);f.write("\n")
    print("PASS: 29 focused functions, exact request/receiver and three shared callback write sets, six reference roots")
if __name__=="__main__":main()
