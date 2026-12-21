# Independent raw image check for the one owner-authorized FJ-050 artifact.
import hashlib,json,pathlib,struct,sys
p=pathlib.Path(__file__).resolve().parent
out=p/"OWNER_EXPERIMENT_ONLY"
m=json.loads((out/"build_manifest.json").read_text(encoding="utf-8"))
h=lambda b:hashlib.sha256(b).hexdigest()
boot=(out/"ffboot.bin").read_bytes()
header=(out/"ffsys.bin").read_bytes()
def need(test,label):
    if not test:raise ValueError(label)
def u(a):return struct.unpack_from("<I",boot,a)[0]
def dest(a,w):
    need(w&0x0e000000==0x0a000000,"branch")
    x=w&0xffffff
    return a+8+((x-(1<<24) if x&(1<<23) else x)<<2)
need(len(boot)==1073152 and h(boot)=="0f35a3d462423951e77947fa2eed1a0220a550a662d1c8d29a950a912d797d55","ffboot exact")
need(len(header)==2048 and h(header)=="b1e52216d083b43b430b2abcb880ebf72ca055c0ff9623d23bc03bddcb539351","ffsys exact")
need(dest(0x698,u(0x698))==0x103400,"loader branch")
def table(a,expected):
    n=u(a);need(n==len(expected),"count")
    for i,(site,handler) in enumerate(expected):
        q=a+4+i*8;need(u(q)==site and dest(site,u(q+4))==handler,"table branch")
    need(u(a+4+n*8)==0,"nonzero u16")
table(0x103640,[(0xcc0b5c,0x103500),(0xcc0c38,0x103540)])
table(0x103658,[(0x14e07f8,0x104eac),(0x14deaf0,0x104f04),(0x14e1388,0x104f3c),(0x14dc758,0x104f74),(0x14dcf94,0x104fc8),(0x14dd20c,0x105030)])
table(0x103690,[])
need(u(0x105400)==1,"single count")
need(struct.unpack_from("<BBH",boot,0x105404)==(7,0,0x1f),"BASE PROVIA flags")
need(struct.unpack_from("<4h",boot,0x105404+0x16)==(64,0,0,64),"desaturation")
# Entire loaded payload beyond the loader contains only the declared carrier,
# six-hook engine, and one BASE table, with zero fill elsewhere.
intervals=[]
for n,v in m["ram_regions"].items():
    a=int(v["start"],16);e=int(v["end"],16)
    need(0x40000<=a<e<=len(boot) and h(boot[a:e])==v["sha256"],"region "+n)
    intervals.append((a,e))
last=0x40000
for a,e in sorted(intervals):
    need(last<=a and not any(boot[last:a]),"unexpected bytes")
    last=e
need(not any(boot[last:]),"unexpected trailing")
need(m["features"]["entries"]==1 and not any(m["features"][k] for k in ("qol_persistence_code","aspect_changes","getstring_hook","early_led","recipe_pack_included")),"features")
print("PASS independent raw artifact: one entry; 2 carrier + 6 ISP branches; section7 empty; no u16 edits; exact header; zero fill outside regions.")
print("Scope: host byte verification only; runtime and recovery NOT_PROVEN.")
