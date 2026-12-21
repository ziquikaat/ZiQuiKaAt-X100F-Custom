"""Exact X100F 2.12 context-bank/drive token static audit. No runtime binding."""
import argparse,csv,json,struct,sys
from pathlib import Path
from collections import Counter
from tools.x100f_memory_ownership_audit import DAT_SHA,IMAGE_SHA,digest,sha,require
from tools.x100f_fs_backend_static_audit import SPANS,one,pair_at,reg
from tools.x100f_native_reference_audit import scan,arm_bl

GROUPS={
"context-transition":"""transition_save 96fec4 81
transition_select 970008 85
transition_clear 97015c 27
context_slot_init 9676dc 35
context_request_owner 95990c 128
context_object_publish 967960 151""",
"context-leaf":"""save_tail 973778 4
select_tail 973798 4
clear_tail 973788 4
context_slot_setup_tail 96b5e4 4
context_switch_dependency 96724c 8
context_object_dependency 9678e4 31""",
"slot-identity":"""second_save 9793f4 23
second_clear 979450 16
second_select 979490 23
context_init 96a6c0 192
slot_owner_lookup 96b93c 4
slot_setup 96feb4 4
operation_flag_a 972d84 194
operation_flag_b 97308c 72
context_handle_helper 96f00c 26""",
"slot-token":"""slot_token_read 96bb04 10
slot_token_find 96bb2c 27
third_save 9563b4 14
third_clear 9563ec 13
third_select 955ef4 18
lower_owner_lookup 955fb4 9
slot_setup_dispatch 9738ec 9""",
"token-caller":"""third_select_worker 956420 14
token_queue_caller 9686e0 28
token_backend_a 96b72c 118
token_backend_b 96be14 196
token_backend_c 96fa68 7
token_backend_d 971954 166
token_reader_a 969ddc 176
token_reader_b 96a09c 80"""}
# Inferred relationship between word in shared context and per-slot offset.
BANK=0x9c195c
FIELDS=[(0x9c18f0,4),(0x9c18d4,8),(0x9c18d0,16),(0x9c18ec,24),
        (0x9c18e0,28),(0x9c18e4,32),(0x9c18e8,36),(0x9c18cc,40),
        (0x9c18dc,100),(0x9c1904,104),(0x9c18d8,72),(0x9c1aa0,44),
        (0x9c1918,48),(0x9c190c,52),(0x9c18f4,56),(0x9c18f8,60),
        (0x9c1914,64),(0x9c1928,68)]
REF_COUNTS={BANK:9,0x9c18f0:5,0x9c18d4:11,0x9c18d0:91,0x9c18ec:10,
  0x9c18e0:6,0x9c18e4:13,0x9c18e8:4,0x9c18cc:4,0x9c18dc:8,
  0x9c1904:7,0x9c18d8:7,0x9c1aa0:24,0x9c1918:11,0x9c190c:3,
  0x9c18f4:3,0x9c18f8:23,0x9c1914:3,0x9c1928:3,0x9c191c:12,
  0x988230:11,0xa88230:11}
EDGES={
 0x967960:[0x959a54],0x9678e4:[0x959924,0x959c04,0x959ddc,0x963924,0x964bb8,0x967990],
 0x96bb04:[0x96a024,0x96a16c,0x96a3d4,0x96a538],
 0x96bb2c:[0x96870c,0x96b768,0x96c0a0,0x96fa70,0x971974],
 0x96a6c0:[0x967be4],
 0x9563b4:[0x955edc],0x9563ec:[0x955eec],0x955ef4:[0x9794e4]}
def summaries(directory):
 out={}
 for group,table in GROUPS.items():
  path=directory/("ghidra-results-fs-"+group+"-20261218")/"summary.tsv"
  expected={n:(int(a,16),int(c)) for n,a,c in map(str.split,table.splitlines())}
  with path.open(encoding="utf-8",newline="") as f:rows=list(csv.DictReader(f,delimiter="\t"))
  require(len(rows)==len(expected) and {r["candidate"] for r in rows}==set(expected),"focused scope")
  for r in rows:
   require(r["function_created"]==r["decompile_ok"]=="true" and (int(r["address"],16),int(r["instructions"]))==expected[r["candidate"]],"static summary")
  out[group]={"functions":len(rows),"summary_sha256":digest(path)}
 return out

# Narrow affine provenance for the unconditional save/select/clear functions.
# Represent an address as (aff, byte stride, constant base) indexed by arg0.
def add(x,y):
 if x is None or y is None:return None
 if isinstance(x,int) and isinstance(y,int):return (x+y)&0xffffffff
 if isinstance(x,int):x,y=y,x
 if isinstance(y,int) and x[0]=='aff':return ('aff',x[1],(x[2]+y)&0xffffffff)
 if isinstance(x,tuple) and isinstance(y,tuple) and x[0]==y[0]=='aff':return ('aff',x[1]+y[1],(x[2]+y[2])&0xffffffff)
 if isinstance(y,int):return ('offset',x,y) if y else x
 return None
def scale(x,n):
 if isinstance(x,int):return x*n&0xffffffff
 if isinstance(x,tuple) and x[0]=='aff':return ('aff',x[1]*n,x[2]*n&0xffffffff)
 if n==1:return x
 return None
def trace(b,d,arm,base,n):
 R=[getattr(arm,'ARM_REG_R'+str(i)) for i in range(13)]+[arm.ARM_REG_SP,arm.ARM_REG_LR,arm.ARM_REG_PC]
 vals={r:('arg',i) for i,r in enumerate(R)};vals[R[0]]=('aff',1,0);stores=[];calls=[]
 for pc in range(base,base+4*n,4):
  i=list(d.disasm(b[pc:pc+4],pc))[0];o=i.operands;new={};w=struct.unpack_from('<I',b,pc)[0]
  require(i.cc==arm.ARM_CC_AL,'nonlinear trace: conditional instruction')
  def val(op):
   if op.type==arm.ARM_OP_REG:
    v=vals.get(op.reg)
    if op.shift.type==arm.ARM_SFT_INVALID:return v
    if op.shift.type==arm.ARM_SFT_LSL:return scale(v,1<<op.shift.value)
   if op.type==arm.ARM_OP_IMM:return op.imm&0xffffffff
  if w&0x0ff00000 in (0x03000000,0x03400000):
   r=R[(w>>12)&15];im=((w>>4)&0xf000)|(w&0xfff)
   if w&0x0ff00000==0x03000000:new[r]=im
   elif isinstance(vals.get(r),int):new[r]=(vals[r]&65535)|(im<<16)
  elif i.id in (arm.ARM_INS_MOV,arm.ARM_INS_LSL) and len(o)==2:new[o[0].reg]=val(o[1])
  elif i.id in (arm.ARM_INS_ADD,arm.ARM_INS_SUB,arm.ARM_INS_RSB) and len(o)==3:
   x,y=val(o[1]),val(o[2])
   new[o[0].reg]=add(x,y) if i.id==arm.ARM_INS_ADD else add(x,scale(y,-1)) if i.id==arm.ARM_INS_SUB else add(y,scale(x,-1))
  elif i.mnemonic.startswith(('str','ldr')) and len(o)>=2 and o[1].type==arm.ARM_OP_MEM:
   m=o[1].mem;at=pc+8+m.disp if m.base==arm.ARM_REG_PC else add(vals.get(m.base),m.disp)
   if m.index:
    v=vals.get(m.index);v=scale(v,1<<o[1].shift.value) if o[1].shift.type==arm.ARM_SFT_LSL else v;at=add(at,v)
   width=1 if i.id in (arm.ARM_INS_LDRB,arm.ARM_INS_STRB) else 2 if i.id in (arm.ARM_INS_LDRH,arm.ARM_INS_STRH) else 4
   if i.mnemonic.startswith('str'):stores.append((pc,at,width,val(o[0])))
   else:new[o[0].reg]=('load',at,width)
  if i.id==arm.ARM_INS_BL:
   calls.append((pc,o[0].imm,[vals.get(r) for r in R[:4]]))
   for r in R[:4]+[R[12],R[14]]:vals.pop(r,None)
  for r in i.regs_access()[1]:vals.pop(r,None)
  vals.update(new)
 return stores,calls


def verify(b,d,arm):
 def t(a,n):return trace(b,d,arm,a,n)
 def values(stores):return [(at,w,v) for _,at,w,v in stores]
 sv,sc=t(0x96fec4,81);ld,lc=t(0x970008,85);cl,cc=t(0x97015c,27)
 a=lambda off:("aff",108,BANK+off)
 expected_save=[(a(off),4,("load",g,4)) for g,off in FIELDS]
 require(values(sv)==expected_save,"18 context save mappings")
 expected_restore=[(g,4,("load",a(off),4)) for g,off in FIELDS]
 expected_restore.insert(3,(0x9c191c,4,0))
 require(values(ld)==expected_restore,"18 context restore mappings + one zero")
 require(values(cl)==[(a(off),4,0) for g,off in FIELDS if off!=72],"17 context clear mappings")
 require([c[1] for c in sc+lc+cc]==[0x973778,0x973798,0x973788],"first layer call chain")
 # Second layer stores four words in two 8-byte-stride indexed banks.
 second=[(0x9c1ac0,0x9c1ae8),(0x9c1ac8,0x9c1ad0),(0x9c1ac4,0x9c1aec),(0x9c1acc,0x9c1ad4)]
 s,c=t(0x9793f4,23);z,zc=t(0x979450,16);l,lc=t(0x979490,23)
 require(values(s)==[(("aff",8,a),4,("load",g,4)) for g,a in second],"second layer saves")
 require(values(l)==[(g,4,("load",("aff",8,a),4)) for g,a in second],"second layer restores")
 require(values(z)==[(("aff",8,a),4,0) for g,a in second],"second layer clear")
 require([x[1] for x in c+zc+lc]==[0x955ed4,0x955ee4,0x955ef4],"second layer edges")
 # Third layer actual affine copy/clear argument provenance, using prior
 # independently identified copy and fill candidates, not executing them.
 bs,bc=t(0x9563b4,14);zs,zc=t(0x9563ec,13);ls,lc=t(0x956420,14)
 require(not bs and not zs and not ls,"bulk helper store scope")
 bulk=("aff",56,0x9acb80)
 require(bc[0][1:]==(0xcce3c0,[bulk,0x9acc2c,56,0x9acb80]),"bulk save arguments")
 require(zc[0][1:]==(0xcce5a4,[bulk,0,56,0x9acb80]),"bulk clear arguments")
 require(lc[0][1:]==(0xcce3c0,[0x9acc2c,bulk,56,0x9acb80]),"bulk restore arguments")
 # Independent indexed selector descriptor data, not the physical media.
 require(b[0x988230:0x98823c]==b[0xa88230:0xa8823c],"peer descriptor identity")
 desc=[tuple(b[x:x+4]) for x in (0x988230,0x988234,0x988238)]
 require(desc==[(65,1,0,8),(66,1,1,10),(67,0,2,9)],"logical descriptor table")
 def ins(pc):return one(d,b,pc)
 def rr(n):return reg(arm,n)
 def imm(pc,op,n,value):
  i=ins(pc);o=i.operands
  require(i.id==op and len(o)==2 and o[0].reg==rr(n) and o[1].type==arm.ARM_OP_IMM and o[1].imm==value,"immediate")
 def alu(pc,op,out,src,val):
  i=ins(pc);o=i.operands
  require(i.id==op and len(o)==3 and o[0].reg==rr(out) and o[1].reg==rr(src) and o[2].type==arm.ARM_OP_IMM and o[2].imm==val,"ALU argument")
 def mem(pc,op,out,base,off,index=None,shift=0):
  i=ins(pc);o=i.operands
  require(i.id==op and len(o)==2 and o[0].reg==rr(out) and o[1].type==arm.ARM_OP_MEM and
   o[1].mem.base==rr(base) and o[1].mem.disp==off and
   o[1].mem.index==(rr(index) if index is not None else 0) and o[1].shift.value==shift,"memory field")
 # Address of descriptor +8 from caller, then normalized byte +52.
 mem(0x96796c,arm.ARM_INS_LDR,5,0,8);mem(0x967974,arm.ARM_INS_LDRB,3,5,52)
 alu(0x967978,arm.ARM_INS_SUB,2,3,97);imm(0x967980,arm.ARM_INS_CMP,2,25)
 alu(0x967984,arm.ARM_INS_SUB,3,3,32);mem(0x967988,arm.ARM_INS_STRB,3,5,52)
 require(ins(0x967984).cc==ins(0x967988).cc==arm.ARM_CC_LS,"lowercase normalization guard")
 mem(0x96798c,arm.ARM_INS_LDRB,0,5,52)
 # Copy indexed logical identity from descriptor into a local context-init record.
 mem(0x967ae4,arm.ARM_INS_STR,9,11,-44);mem(0x967ae8,arm.ARM_INS_LDRB,2,5,52)
 mem(0x967aec,arm.ARM_INS_STRB,2,11,-40);alu(0x967bd8,arm.ARM_INS_SUB,0,11,60)
 mem(0x96a984,arm.ARM_INS_LDR,1,0,16);mem(0x96a988,arm.ARM_INS_LDRB,12,0,20)
 require(pair_at(b,0x96a98c,BANK)==3,"indexed token base")
 mem(0x96a99c,arm.ARM_INS_STRB,12,3,0,index=1,shift=2)
 mem(0x96a9a0,arm.ARM_INS_LDR,1,0,16);mem(0x96a9a4,arm.ARM_INS_LDRB,0,0,22)
 mem(0x96a9b4,arm.ARM_INS_STRB,0,3,1)
 # Static logical selection: enabled flag, compares letter, returns field 2.
 require(pair_at(b,0x9678f4,0x988230)==1,"descriptor table scan")
 mem(0x967904,arm.ARM_INS_LDRB,12,12,1);imm(0x967908,arm.ARM_INS_CMP,12,1)
 mem(0x967910,arm.ARM_INS_LDRB,12,3,0,index=1);imm(0x967924,arm.ARM_INS_CMP,3,12)
 mem(0x967944,arm.ARM_INS_LDRB,0,4,2)
 # Runtime token search checks exact three offsets and returns 0/1/2/-1.
 require(pair_at(b,0x96bb0c,BANK)==3,"token reader")
 mem(0x96bb1c,arm.ARM_INS_LDRB,0,3,0,index=0,shift=2)
 for pc,off in [(0x96bb3c,0),(0x96bb50,108),(0x96bb64,216)]:mem(pc,arm.ARM_INS_LDRB,3,3,off)
 for pc,val in [(0x96bb6c,2),(0x96bb78,1),(0x96bb80,0)]:imm(pc,arm.ARM_INS_MOV,0,val)
 imm(0x96bb88,arm.ARM_INS_MVN,0,0)
 # A separate caller normalizes logical drive chars and queries token.
 alu(0x9686e8,arm.ARM_INS_SUB,3,0,97);imm(0x9686f0,arm.ARM_INS_CMP,3,25)
 alu(0x9686f4,arm.ARM_INS_SUB,0,0,32);alu(0x9686fc,arm.ARM_INS_SUB,3,0,65)
 imm(0x968704,arm.ARM_INS_CMP,3,25);imm(0x968740,arm.ARM_INS_MOV,0,19);imm(0x968748,arm.ARM_INS_MOV,0,19)
 mem(0x96b764,arm.ARM_INS_LDRB,0,4,0)
 refs=Counter(t for _,_,_,t in scan(b,SPANS,tuple(REF_COUNTS)))
 require(refs==Counter(REF_COUNTS),"context references")
 edges={t:[] for t in EDGES}
 for lo,hi in SPANS:
  for k,(w,) in enumerate(struct.iter_unpack("<I",memoryview(b)[lo:hi])):
   pc=lo+4*k;target=arm_bl(pc,w)
   if target in edges:edges[target].append(pc)
 require(edges==EDGES,"token direct caller edges")
 return {"primary_bank":{"base":hex(BANK),"stride":108,"save_restore_words":18,"clear_words":17,
          "preserved_offset_on_clear":72,"extra_zero_global":hex(0x9c191c),
          "field_map":[{"global":hex(g),"offset":off} for g,off in FIELDS]},
         "secondary_bank":{"stride":8,"words":4,"field_map":[{"global":hex(g),"bank":hex(a)} for g,a in second]},
         "third_block":{"global":"0x9acc2c","indexed_base":"0x9acb80","stride":56,"bytes":56},
         "logical_descriptor_table":[{"letter":chr(c),"enabled_flag":f,"slot":slot,"tag":tag} for c,f,slot,tag in desc],
         "context_identity":{"descriptor_pointer_offset":8,"descriptor_logical_token_offset":52,
          "context_init_slot_offset":16,"context_init_token_offset":20,"context_init_secondary_byte_offset":22,
          "runtime_token_offset":0,"runtime_secondary_byte_offset":1,"runtime_token_slots":3},
         "refs":{hex(k):n for k,n in refs.items()},"direct_edges":{hex(k):[hex(x) for x in v] for k,v in edges.items()},
         "physical_sd_identity_verified":False,"mount_generation_verified":False,"exclusive_lease_verified":False,
         "native_port_qualified":False,"hardware_verified":False}

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for k in ("image","dat","analysis","deps","out"):p.add_argument("--"+k,type=Path,required=True)
 a=p.parse_args(); require(digest(a.dat)==DAT_SHA,"exact DAT")
 b=a.image.read_bytes();require(sha(b)==IMAGE_SHA,"exact decoded image")
 sys.path.insert(0,str(a.deps));import capstone
 from capstone import arm
 d=capstone.Cs(capstone.CS_ARCH_ARM,capstone.CS_MODE_ARM);d.detail=True
 result={"model":"X100F","version":"2.12","source_sha256":DAT_SHA,"image_sha256":IMAGE_SHA,
   "focused_readonly_analysis":summaries(a.analysis),**verify(b,d,arm),
   "stock_code_executed":False,"camera_io":False,"sd_io":False,"firmware_modified":False,"boot_authorized":False}
 a.out.parent.mkdir(parents=True,exist_ok=True)
 with a.out.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2);f.write("\n")
 print("PASS: 36 focused functions, 18/17 primary words, four secondary words, 56-byte third block, indexed logical drive token")
if __name__=="__main__":main()
