"""Offline-only actual A32 route experiments over validated 107-item library.
No firmware output or camera integration. The runner fails on unsupported instructions.
"""
import argparse, ctypes as C, hashlib, json, struct, subprocess, tempfile
from pathlib import Path
from arm_subset import CPU
STOCK_SHA="bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358"
ROUTES={0x2a:(0xc0c2c8,0x4d2,0x131),0x1ae:(0xc150e0,0x3e,0xfe),0x1af:(0xc0bbbc,0x3f,0xff),0x1b0:(0xc1599c,0x3b6,0x118),0x1d6:(0xc15458,0x57,0x122),0x1e2:(0xc15538,0x58,0x12b),0x1ed:(0xc15608,0x59,0x12c),0x1ee:(0xc153c0,0x50,0x12e),0x1ef:(0xc15a34,0x4cc,0x12f),0x1f0:(0xc15acc,0x4cd,0x130)}
SHADOW=0x112f560;BASE=0x1122e2c;ERR=0xfae7cc
WB_SELECTORS=(0,5,6,7,8,9,10,11,1,2,3,4)
class Value(C.Structure):
    _fields_=[("property",C.c_uint16),("storage",C.c_uint8),("reserved",C.c_uint8),("internal",C.c_int32)]
class Intent(C.Structure):
    _fields_=[("count",C.c_uint8),("special",C.c_uint8),("wbsource",C.c_uint8),("reserved",C.c_uint8),("value",Value*13)]
def sha(x):return hashlib.sha256(x).hexdigest()
def read_stock(path):
    raw=bytearray(path.read_bytes())
    if sha(raw)!=STOCK_SHA:
        # The owner's already-tested fixed ACROS diagnostic is the only recognized alternate input.
        if sha(raw)!="304229c2e1b6120e3c50ac5b63df7c24650b2bc5f57cfbd065378fb0272986e0":raise ValueError("unexpected input image")
        assert struct.unpack_from("<I",raw,0xc154b4)[0]==0xe3a0000e
        struct.pack_into("<I",raw,0xc154b4,0xebfceeff)
    assert len(raw)==44969984 and sha(raw)==STOCK_SHA
    return raw
def addr(p):
    if p in ROUTES:return BASE+ROUTES[p][2]
    if p in (0x1d7,0x1d8):return BASE+0x123+p-0x1d7
    if 0x1f3<=p<=0x1fe:return BASE+0x100+2*(p-0x1f3)
    if 0x200<=p<=0x20b:return BASE+0x101+2*(p-0x200)
    raise ValueError(f"unknown property {p:x}")
def convert(raw,p,v):
    ptr=struct.unpack_from("<I",raw,0xf4c0c8+4*p)[0]
    assert 0xe40000<=ptr<0xe60000
    hit=None
    for i in range(256):
        row=struct.unpack_from("<4I",raw,ptr+16*i)
        if row==(65535,)*4:break
        if row[0]==v and hit is None:hit=row[2]
    else:raise ValueError("unterminated conversion table")
    return (0,1) if hit is None or hit==0x7ffffffe else (hit,0)
def seed(cpu,mode,values,override=False):
    for a,v in [(0x11ace26,0),(0x11b4cd5,0),(0x11ace25,0),(SHADOW,mode),(0x11a946a,0 if override else 1),(0x112fa3f,0),(0x11ac6d0,1),(0x1121e44,4)]:cpu.seed(a,v)
    for p,v in values.items():cpu.seed(addr(p),v)
    for off in [x[1] for x in ROUTES.values()]+list(range(0x40,0x48)):cpu.seed(SHADOW+off,0xa5)
    cpu.seed(ERR,0xa5)
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("--image",required=True,type=Path);ap.add_argument("--pack",required=True,type=Path);ap.add_argument("--src",required=True,type=Path);ap.add_argument("--out",required=True,type=Path);ap.add_argument("--mode",default="0x24",type=lambda x:int(x,0));ap.add_argument("--override",action="store_true");q=ap.parse_args()
    raw=read_stock(q.image);pack=q.pack.read_bytes()
    with tempfile.TemporaryDirectory() as t:
        lib=Path(t)/"projection.so"
        subprocess.run(["cc","-shared","-fPIC","-O2","-DZQ_EXTENDED_FORMAT=1",str(q.src/"recipe_core.c"),str(q.src/"x100f_recipe_projection.c"),"-o",str(lib)],check=True)
        c=C.CDLL(str(lib));c.zq_validate.argtypes=[C.c_void_p,C.c_size_t];c.zqx100f_project_record.argtypes=[C.c_void_p,C.POINTER(Intent)]
        assert c.zq_validate(pack,len(pack))==0
        n=struct.unpack_from("<H",pack,8)[0];results=[]
        # Independent stock converter oracle for every active domain encountered.
        checked=set();sites={};native_runs=0
        for i in range(n):
            record=pack[16+i*96:16+(i+1)*96];intent=Intent()
            assert c.zqx100f_project_record(record,C.byref(intent))==0
            expected={x.property:x.storage for x in intent.value[:intent.count]}
            baseline={p:0 for p in ROUTES};baseline.update({0x1d7:14,0x1d8:7});baseline.update({p:9 for p in (*range(0x1f3,0x1ff),*range(0x200,0x20c))})
            # All native executions, including real getter, begin with distinct synthetic storage.
            for p in expected:baseline[p]=1 if expected[p]==0 else 0 if p in ROUTES or p in (0x1d7,0x1d8) else 9 if expected[p]!=9 else 8
            reference=baseline|expected
            overlay=CPU(raw);ref=CPU(raw)
            seed(overlay,q.mode,baseline,q.override);seed(ref,q.mode,reference,q.override)
            mistakes=[];unmapped=[];cases=[]
            for x in intent.value[:intent.count]:
                p=x.property
                if p not in ROUTES:
                    if p in (0x1d7,0x1d8):unmapped.append(hex(p))
                    continue
                cv=convert(raw,p,x.storage)
                if (p,x.storage) not in checked:
                    check=CPU(raw);got=check.run(0xb524d8,[p,x.storage,1,3],[(ERR,1)])
                    assert (got,check.read(ERR,1))==cv,(hex(p),x.storage,cv,got)
                    checked.add((p,x.storage))
                if cv!=(x.internal&0xffffffff,0):mistakes.append(f"{p:x}: portable internal {x.internal} vs converter {cv}")
                a,off,_=ROUTES[p];allowed=[(ERR,1),(SHADOW+off,1)]
                overlay.run(a,[q.mode,0,0,0],allowed,expected);ref.run(a,[q.mode,0,0,0],allowed);native_runs+=2
                assert overlay.writes==ref.writes,(i,hex(p),"write trace mismatch",overlay.writes,ref.writes)
                assert overlay.read(SHADOW+off,1)==ref.read(SHADOW+off,1)
                for ret,prop,old,val in overlay.hits:sites.setdefault(f"{ret-4:08x}",set()).add(f"{prop:04x}")
                got=overlay.read(SHADOW+off,1)
                if cv[1] or got!=cv[0]&255 or not any(w[0]==SHADOW+off for w in overlay.writes):mistakes.append(f"{p:x}: requested={cv}, shadow={got}")
                cases.append({"property":hex(p),"effective":x.storage,"shadow":got,"hits":len(overlay.hits)})
            # WB R/B route consumes internal selector, not portable mode.
            wb=overlay.read(SHADOW+0x3e,1)
            if wb!=ref.read(SHADOW+0x3e,1) or wb>=len(WB_SELECTORS):mistakes.append("WB selector unsupported")
            else:
                allowed=[(ERR,1)]+[(SHADOW+off,1) for off in range(0x40,0x48)]
                overlay.run(0xc151c0,[q.mode,wb,0,0],allowed,expected);ref.run(0xc151c0,[q.mode,wb,0,0],allowed);native_runs+=2
                assert overlay.writes==ref.writes,(i,"WB trace mismatch",overlay.writes,ref.writes)
                for ret,prop,old,val in overlay.hits:sites.setdefault(f"{ret-4:08x}",set()).add(f"{prop:04x}")
                wanted=(9-expected[0x1f3+intent.wbsource],9-expected[0x200+intent.wbsource])
                got=tuple(overlay.read(SHADOW+off,1) for off in range(0x40,0x48))
                if got!=tuple(v&255 for v in wanted)*4:mistakes.append(f"WB shift differs {wanted} {got}")
            assert all(overlay.read(addr(p),1)==v for p,v in baseline.items()),"active storage changed"
            results.append(dict(id=record[0],name=record[15:15+record[14]].decode(),native_fields=cases,unmapped_related_properties=unmapped,discrepancies=mistakes))
            if i%20==0:print(f"record {i+1}/{n}",flush=True)
    report=dict(stock_sha=sha(raw),pack_sha=sha(pack),mode=hex(q.mode),override=q.override,records=n,native_route_runs=native_runs,converter_pairs=len(checked),route_sites={k:sorted(v) for k,v in sites.items()},equivalent_records=len(results),exact_numeric_records=sum(not x["discrepancies"] for x in results),all_routes_covered_records=sum(not x["discrepancies"] and not x["unmapped_related_properties"] for x in results),results=results,hardware="NOT_RUN",boot_image=False)
    q.out.write_text(json.dumps(report,indent=2),encoding="utf8")
    print(json.dumps({k:v for k,v in report.items() if k!="results"},indent=2))
if __name__=="__main__":main()
