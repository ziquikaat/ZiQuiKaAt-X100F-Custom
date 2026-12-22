"""Offline execution of the actual stock recipe apply prefix.
Stops immediately BEFORE the common refresh BL at 0x14B8B34; does not
alter any instructions or claim full refresh/persistence/ISP proof.
"""
import ctypes as C,struct,subprocess,tempfile,argparse,json
from pathlib import Path
from audit_recipes import CPU, Intent, ROUTES, SHADOW, ERR, seed, read_stock, sha
ENTRY,BOUNDARY=0x14B8AC0,0x14B8B34
FORBIDDEN={0xb51098,0xbb6ffc,0xcd42f0,0xcd431c,0xcc59ac,0xcc5310,0xcc78ac,0xc161d8}
MODE=0x24
def run_prefix(cpu,overrides,resolver=None):
    cpu.code.append((ENTRY,BOUNDARY))
    cpu.reg=[0]*16;cpu.reg[13]=0x30004000;cpu.reg[14]=0x40000000;cpu.reg[15]=ENTRY
    cpu.n=cpu.z=cpu.c=cpu.v=0;cpu.writes=[];cpu.reads=[];cpu.hits=[];cpu.pending=[]
    cpu.allowed={(ERR,1)}|{(SHADOW+v[1],1) for v in ROUTES.values()}|{(SHADOW+i,1) for i in range(0x40,0x48)}
    order=[];routes={v[0]:p for p,v in ROUTES.items()}|{0xc151c0:0x1f1}
    for _ in range(100000):
        pc=cpu.reg[15]
        if pc==BOUNDARY:
            assert cpu.reg[13]==0x30003ff0 and not cpu.pending and cpu.reg[0]==0
            assert cpu.read(SHADOW,1)==MODE
            return order
        if pc in FORBIDDEN:raise ValueError(f'forbidden call {pc:x}')
        if pc in routes:
            order.append((routes[pc],cpu.reg[0],cpu.reg[1] if pc==0xc151c0 else None))
            assert cpu.reg[0]==MODE
        if cpu.pending and pc==cpu.pending[-1][0]:
            ret,p,val=cpu.pending.pop();old=cpu.reg[0]
            if resolver is not None:val=resolver(ret-4,p,old)
            cpu.hits.append((ret,p,old,val));cpu.reg[0]=val
        if pc==0xb510b8 and cpu.reg[0] in overrides and cpu.reg[1]==0:
            cpu.pending.append((cpu.reg[14],cpu.reg[0],overrides[cpu.reg[0]]))
        cpu.step()
    raise ValueError('prefix instruction limit')
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for x in ('image','pack','src','out'):p.add_argument('--'+x,required=True,type=Path)
    q=p.parse_args();raw=read_stock(q.image);pack=q.pack.read_bytes()
    assert sha(pack)=='9b5617e46beaff2f56cb8d5779974e48b77d79d085e4797b5e09b87cf4bea269'
    intents=[];records=[]
    with tempfile.TemporaryDirectory() as t:
        lib=Path(t)/'p.so'
        subprocess.run(['cc','-shared','-fPIC','-O2','-DZQ_EXTENDED_FORMAT=1',str(q.src/'recipe_core.c'),str(q.src/'x100f_recipe_projection.c'),'-I',str(q.src),str(Path(__file__).with_name('native_effective.c')),'-o',str(lib)],check=True)
        c=C.CDLL(str(lib));c.zq_validate.argtypes=[C.c_void_p,C.c_size_t];c.zqx100f_project_record.argtypes=[C.c_void_p,C.POINTER(Intent)]
        assert c.zq_validate(pack,len(pack))==0
        c.zqn_effective.argtypes=[C.c_void_p]+[C.c_uint32]*8;c.zqn_effective.restype=C.c_uint32
        n=struct.unpack_from('<H',pack,8)[0];assert n==50
        for i in range(n):
            r=pack[16+96*i:16+96*(i+1)];a=Intent();assert c.zqx100f_project_record(r,C.byref(a))==0
            records.append(r);intents.append({x.property:x.storage for x in a.value[:a.count]})
    base={p:0 for p in ROUTES}|{0x1af:10,0x1d7:14,0x1d8:7}
    base.update({p:9 for p in (*range(0x1f3,0x1ff),*range(0x200,0x20c))});base.update(intents[0])
    def make(data):
        cpu=CPU(raw);seed(cpu,MODE,data);return cpu
    def protected(cpu):
        return bytes(cpu.ram.get(i,0xa5) for a,b in ((0x1122000,0x1129000),(0xfad000,0xfae000)) for i in range(a,b))
    def color(cpu):
        return bytes(cpu.read(SHADOW+i,1) for i in sorted({v[1] for v in ROUTES.values()}|set(range(0x40,0x48))))
    live=make(base);before=protected(live);stock_order=run_prefix(live,{})
    stock=color(live)
    results=[];mutation=False
    for i,o in enumerate(intents):
        ref=make(base|o);order=run_prefix(ref,{})
        resolver=lambda site,prop,stock,rec=records[i]:c.zqn_effective(rec,1,MODE,0,site,prop,0,7,stock)
        actual_order=run_prefix(live,o,resolver)
        assert actual_order==order and color(live)==color(ref) and live.writes==ref.writes,(i,'different native prefix')
        assert protected(live)==before
        hits=len(live.hits);assert hits>0
        if not mutation:
            bad=dict(o);bad[0x1d6]=14 if o[0x1d6]!=14 else 0
            run_prefix(live,bad);assert color(live)!=color(ref)
            run_prefix(live,o,resolver);assert color(live)==color(ref);mutation=True
        run_prefix(live,{})
        assert color(live)==stock and protected(live)==before,(i,'restore failure')
        results.append({'index':i,'getter_overrides':hits,'select_disable':True})
    report={'entry':hex(ENTRY),'stop_before':hex(BOUNDARY),'mode':hex(MODE),'stock_sha':sha(raw),'pack_sha':sha(pack),'recipe_count':n,'passed':len(results),'native_order':[hex(p) for p,m,w in stock_order],'negative_mutation_detected':mutation,'modeled_storage_mirror_unchanged':True,'allowed_nonstack_writes':'only shadow fields and converter latch','refresh_executed':False,'camera':'NOT_RUN','results':results}
    q.out.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='results'},indent=2))
if __name__=='__main__':main()
