"""FJ-050 isolated experimental adapter; GPL-2.0-only derivative of pinned XPan. No runtime safety claim."""
import hashlib, json, pathlib, struct, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
SCRIPTS=ROOT/"reference"/"scripts"
sys.path.insert(0,str(SCRIPTS))
import build_fast_sd_boot as carrier
import build_sd_boot as sd
import inspect_dat as inspect
import xpan_base_six_isp as look

def need(cond,msg):
    if not cond: raise ValueError(msg)
def sha(x):return hashlib.sha256(x).hexdigest()
def get32(b,a):return struct.unpack_from("<I",b,a)[0]
def chk_word(b,a,v):
    need(0<=a<=len(b)-4 and get32(b,a)==v,f"original word mismatch {a:#x}")
def decode_b(at,w):
    need((w&0x0e000000)==0x0a000000,"not ARM branch")
    imm=w&0xffffff
    if imm&0x800000:imm-=0x1000000
    return at+8+imm*4
def b(at,target,cond=0xe):
    need(0<=cond<=0xe and at%4==0 and target%4==0 and -(1<<25)<=target-at-8<(1<<25),"branch bounds")
    w=carrier.encode_b(at,target,cond)
    need(decode_b(at,w)==target and w>>28==cond,"branch decode")
    return w
def bl(at,target):
    need(at%4==0 and target%4==0 and -(1<<25)<=target-at-8<(1<<25),"BL bounds")
    w=sd.encode_bl(at,target)
    need(decode_b(at,w)==target and w>>24==0xeb,"BL decode")
    return w
def ldr(rd,at,lit):
    need(0<=rd<=15 and at%4==0 and lit%4==0 and 0<=lit-at-8<4096,"literal bounds")
    w=carrier.encode_ldr_pc(rd,at,lit)
    need(at+8+(w&0xfff)==lit,"literal decode")
    return w

def main():
    need(__debug__,"assertions disabled")
    need(len(sys.argv)==3,"expected DAT and exact FJ035 validation image")
    dat=Path(sys.argv[1]); baseline=Path(sys.argv[2])
    raw=dat.read_bytes(); orig=baseline.read_bytes()
    need(len(raw)==53544672 and sha(raw)=="c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89","exact firmware mismatch")
    need(len(orig)==44969984 and sha(orig)=="d3fd3cf9035b7095f96e7e813bb05204813634760f5e869495d8a960f33820b5","baseline validation image mismatch")
    recipe=inspect.load_recipe(inspect.DEFAULT_RECIPE_PATH,inspect.TARGET_FIRMWARE_ID)
    need(recipe["firmware_id"]=="x100f-212" and recipe["source_sha256"]==sha(raw),"recipe identity")
    inv=inspect.invert_bytes(raw)
    ffsys=sd.build_ffsys(inv,recipe)
    need(len(ffsys)==2048 and sha(ffsys)=="b1e52216d083b43b430b2abcb880ebf72ca055c0ff9623d23bc03bddcb539351","header mismatch")
    loader_reg=next(r for r in recipe["plan"]["regions"] if r["name"]=="loader")
    off=loader_reg["source"]["dat_offset"];sz=loader_reg["source"]["size"]
    loader=inv[off:off+sz]
    need(len(loader)==0x40000 and sha(loader)==loader_reg["source"]["sha256"],"loader source identity")
    chk_word(loader,0x698,0xeb00009c)
    # Stock-looking section 5/6/7 validation against the hash-pinned full baseline.
    # FJ036 had zero unexpected changes; no native readback is implied.
    for at,v in [(0x00F3C164,6000),(0x00CC0B5C,0xE8BD89F0),(0x00CC0C38,0xE8BD88F0),(0x015C1944,0x1A000011),(0x028B7AE0,0x0D301770)]:
        chk_word(orig,at,v)
    for at,v in look.HOOK_SITES.values():chk_word(orig,at,v)
    look.encode_b=b;look.encode_bl=bl;look.encode_ldr_pc=ldr
    E=0x00104e00;T=0x00105400
    hw=look.synthetic_identity_hw()
    # Single clearly desaturated look. Retain bounded nonzero coefficients
    # rather than zeroing the entire matrix. Actual camera response unknown.
    hw["chroma"]=[64,0,0,64]
    entry=look.pack_static_base_entry(hw,display_name="BASE MONO TEST")
    need(len(entry)==256 and struct.unpack_from("<BBH",entry)==(7,0,0x1f),"entry geometry")
    need(struct.unpack_from("<4h",entry,0x16)==(64,0,0,64),"chroma data")
    table=struct.pack("<I",1)+entry
    eng,labels=look.assemble_base_six_isp_engine(E,T)
    need(len(eng)==636 and len(labels)==21 and E+len(eng)<=T,"engine closure")
    need(set(struct.unpack_from("<2I",eng,len(eng)-8))=={look.ACTIVE_CUSTOM_SLOT_ADDR,T},"literal pool")
    plan=look.six_isp_install_plan(labels)
    s6=plan["sec6_u32"]
    need(len(s6)==6 and {a for a,w in s6}=={v[0] for v in look.HOOK_SITES.values()},"six-only install plan")
    for a,w in s6:need(decode_b(a,w) in set(labels.values()),"installed branch target")
    # Independently count/decode fragment branches and returns; final two words are literals.
    ext_allowed={a+4 for a,v in look.HOOK_SITES.values()}|{look.HUE_IDENTITY_TARGET}
    bcount=0
    for i in range(0,len(eng)-8,4):
        w=get32(eng,i)
        if w&0x0e000000==0x0a000000:
            dst=decode_b(E+i,w);bcount+=1
            need(E<=dst<E+len(eng)-8 or dst in ext_allowed,f"unexpected engine branch target {dst:#x}")
    need(bcount==40,"unexpected branch count")
    # Keep the existing carrier geometry; no aspect, QoL, GetString or LED.
    H1,H2,H3,A,B=carrier.HOOK1_ADDR,carrier.HOOK2_ADDR,carrier.HOOK3_ADDR,carrier.APPLY_ADDR,carrier.TABLES_BASE
    need((H1,H2,H3,A,B)==(0x103400,0x103500,0x103540,0x103580,0x103640),"carrier geometry")
    s5=[(0x00CC0B5C,b(0x00CC0B5C,H2)),(0x00CC0C38,b(0x00CC0C38,H3))]
    t5=carrier.pack_section_table(s5,[]);t6=carrier.pack_section_table(s6,[]);t7=carrier.pack_section_table([],[])
    a5=B;a6=a5+len(t5);a7=a6+len(t6)
    need(a7+len(t7)<=E,"table overlap")
    regions=[("hook1",H1,carrier.assemble_hook1(H1,a5)),("hook2",H2,carrier.assemble_tail_hook(H2,0x015C1944,0x1A000011,a6,0xE8BD89F0)),("hook3",H3,carrier.assemble_tail_hook(H3,0x028B7AE0,0x0D301770,a7,0xE8BD88F0)),("apply",A,carrier.assemble_apply_patch_table(A)),("table5",a5,t5),("table6",a6,t6),("table7",a7,t7),("six_isp_engine",E,eng),("one_base_entry",T,table)]
    size=carrier.FAST_IMAGE_SIZE
    need(size==0x106000 and T+len(table)<=size,"file geometry")
    ram=bytearray(size);ram[:len(loader)]=loader
    top=len(loader)
    for name,at,data in sorted(regions,key=lambda r:r[1]):
        need(top<=at and at+len(data)<=size and data,"region bounds "+name)
        ram[at:at+len(data)]=data;top=at+len(data)
    sd.put_u32(ram,0x698,bl(0x698,H1))
    # Readback independently verifies whole loader differs only at intended BL.
    need(ram[:0x698]==loader[:0x698] and ram[0x69c:0x40000]==loader[0x69c:],"unexpected loader delta")
    def parse_table(at,expected):
        count=get32(ram,at);need(count==len(expected),"table count")
        got=[struct.unpack_from("<II",ram,at+4+i*8) for i in range(count)]
        need(got==expected and get32(ram,at+4+count*8)==0,"table data or u16 edits differ")
    parse_table(a5,s5);parse_table(a6,s6);parse_table(a7,[])
    need(get32(ram,T)==1 and ram[T+4:T+260]==entry,"RAM table readback")
    need(ram[E:E+len(eng)]==eng,"engine readback")
    need(decode_b(0x698,get32(ram,0x698))==H1,"loader branch readback")
    out=ROOT/"OWNER_EXPERIMENT_ONLY"
    need(not out.exists(),"output directory exists")
    out.mkdir()
    files={"ffsys.bin":ffsys,"ffboot.bin":bytes(ram)}
    for name,data in files.items():
        (out/name).write_bytes(data)
        need((out/name).read_bytes()==data,"output readback")
    manifest={
      "firmware_id":"x100f-212","mode":"experimental-micro-six-isp-base-provia",
      "hardware":"NOT_RUN","deployment":"BLOCKED","no_nvram":"NOT_PROVEN",
      "source":"FJ041 derivative + pinned XPan c2c7eccc carrier, FJ044 wiring",
      "files":{n:{"size":len(v),"sha256":sha(v)} for n,v in files.items()},
      "features":{"entries":1,"slot":"BASE","film":"PROVIA","chroma_coefficients":[64,0,0,64],"expected_effect":"strong desaturation, not hardware-confirmed","qol_persistence_code":False,"aspect_changes":False,"getstring_hook":False,"early_led":False,"recipe_pack_included":False},
      "hook_plan":plan["isp_hooks_manifest"],"carrier_stage5_sites":[hex(a) for a,w in s5],"section7_empty":True,
      "ram_regions":{n:{"start":hex(a),"end":hex(a+len(d)),"sha256":sha(d)} for n,a,d in regions},
      "checks":{"source_dat_hash":True,"exact_baseline_validation":True,"stock_site_words":True,"engine_bytes":len(eng),"branch_count":bcount,"static_table_readback":True,"six_only":True,"loader_delta":True},
      "risks":["stock L2 overlap FJ045","partial publication and fail-stop unknown FJ038/044","recovery and whole-firmware persistence not qualified","no proof preview/JPEG production"],
    }
    (out/"build_manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    print(json.dumps(manifest,indent=2))
if __name__=="__main__":main()
