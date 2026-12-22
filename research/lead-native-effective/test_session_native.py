"""Sequential read-only projection: actual native route slices, one modeled RAM.
This is not a camera runtime or refresh scheduler. No firmware file written."""
import ctypes as C, json, struct, subprocess, tempfile, argparse
from pathlib import Path
from audit_recipes import CPU, Intent, ROUTES, SHADOW, ERR, addr, seed, read_stock, sha
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--image',required=True,type=Path);p.add_argument('--pack',required=True,type=Path);p.add_argument('--src',required=True,type=Path);p.add_argument('--out',required=True,type=Path);q=p.parse_args()
    raw=read_stock(q.image);pack=q.pack.read_bytes();mode=0x24
    intents=[];records=[]
    with tempfile.TemporaryDirectory() as t:
        lib=Path(t)/'projection.so'
        subprocess.run(['cc','-shared','-fPIC','-O2','-DZQ_EXTENDED_FORMAT=1',str(q.src/'recipe_core.c'),str(q.src/'x100f_recipe_projection.c'),'-I',str(q.src),str(Path(__file__).with_name('native_effective.c')),'-o',str(lib)],check=True)
        c=C.CDLL(str(lib));c.zq_validate.argtypes=[C.c_void_p,C.c_size_t];c.zqx100f_project_record.argtypes=[C.c_void_p,C.POINTER(Intent)]
        assert c.zq_validate(pack,len(pack))==0
        n=struct.unpack_from('<H',pack,8)[0]
        for i in range(n):
            a=Intent();r=pack[16+96*i:16+96*(i+1)];assert c.zqx100f_project_record(r,C.byref(a))==0
            intents.append({x.property:x.storage for x in a.value[:a.count]});records.append(r)
        c.zqn_effective.argtypes=[C.c_void_p]+[C.c_uint32]*8;c.zqn_effective.restype=C.c_uint32
        # Wrong bank, slot, caller, mode, override and disabled must return stock.
        for e,m,ov,site,prop,b,sl in [(0,0x24,0,0xc154b4,0x1d6,0,7),(1,0x20,0,0xc154b4,0x1d6,0,7),(1,0x24,1,0xc154b4,0x1d6,0,7),(1,0x24,0,0xc154b8,0x1d6,0,7),(1,0x24,0,0xc154b4,0x1ae,0,7),(1,0x24,0,0xc154b4,0x1d6,1,7),(1,0x24,0,0xc154b4,0x1d6,0,2)]:
            assert c.zqn_effective(records[0],e,m,ov,site,prop,b,sl,254)==254
        badrecord=bytes(96);assert c.zqn_effective(badrecord,1,0x24,0,0xc154b4,0x1d6,0,7,254)==254
    baseline={p:0 for p in ROUTES};baseline.update({0x1af:10,0x1d7:14,0x1d8:7})
    baseline.update({p:9 for p in (*range(0x1f3,0x1ff),*range(0x200,0x20c))})
    baseline.update({p:v for p,v in intents[0].items() if p in baseline})
    live=CPU(raw);seed(live,mode,baseline)
    # Compare the entire modeled storage and mirror spans, not just touched bytes.
    def protected(c):
        return tuple(tuple(c.ram.get(i,0xa5) for i in range(lo,hi)) for lo,hi in [(0x1122000,0x1129000),(0xfad000,0xfae000)])
    original=protected(live)
    offsets=sorted(set(x[1] for x in ROUTES.values())|set(range(0x40,0x48)))
    def paths(cpu,overrides,record=None):
        resolver=None if record is None else lambda site,prop,stock:c.zqn_effective(record,1,mode,0,site,prop,0,7,stock)
        log=[]
        for prop,(entry,off,_) in ROUTES.items():
            cpu.run(entry,[mode,0,0,0],[(ERR,1),(SHADOW+off,1)],overrides,resolver)
            log.extend(cpu.writes)
        wb=cpu.read(SHADOW+0x3e,1)
        assert wb<=11
        cpu.run(0xc151c0,[mode,wb,0,0],[(ERR,1)]+[(SHADOW+i,1) for i in range(0x40,0x48)],overrides,resolver)
        log.extend(cpu.writes)
        return tuple(cpu.read(SHADOW+i,1) for i in offsets),log
    stock,_=paths(live,{})
    passes=0;mutation=False
    for i,o in enumerate(intents):
        reference=CPU(raw);seed(reference,mode,baseline|o)
        expect,trace=paths(reference,{})
        actual,actual_trace=paths(live,o,records[i])
        assert actual==expect and actual_trace==trace,(i,'native path mismatch')
        assert protected(live)==original,(i,'protected changed')
        if not mutation:
            bad=dict(o);bad[0x1d6]=14 if o[0x1d6]!=14 else 0
            assert paths(live,bad)[0]!=expect,'wrong Film mutation undetected'
            assert paths(live,o,records[i])[0]==expect
            mutation=True
        # Disable without reseeding active OR shadow RAM.
        assert paths(live,{})[0]==stock,(i,'disable did not restore native shadow')
        assert protected(live)==original,(i,'protected changed on disable')
        passes+=1
    report=dict(mode=hex(mode),stock_sha=sha(raw),pack_sha=sha(pack),records=n,select_disable_cycles=passes,wrong_effective_detected=mutation,compiled_c_effective_adapter=True,admission_negative_controls=8,modeled_protected_storage_mirror_unchanged=True,actual_route_slice_executions=(1+3*n+2)*11,whole_refresh_not_executed=True,camera="NOT_RUN")
    q.out.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
