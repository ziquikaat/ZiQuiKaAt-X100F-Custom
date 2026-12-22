"""Offline composition of existing picker/session with actual native prefix.
No resident placement, live hooks, UI events or hardware publication tested."""
import argparse,ctypes as C,json,subprocess,tempfile
from pathlib import Path
from audit_recipes import CPU,Intent,ROUTES,SHADOW,ERR,seed,read_stock,sha
from test_stock_order import run_prefix,MODE
class Snapshot(C.Structure):
    _fields_=[('record',C.c_uint8*96),('enabled',C.c_uint32),('id',C.c_uint32)]
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('image','pack','src','out'): p.add_argument('--'+name,required=True,type=Path)
    q=p.parse_args();raw=read_stock(q.image);pack=q.pack.read_bytes();owner=C.create_string_buffer(pack)
    assert sha(pack)=='9b5617e46beaff2f56cb8d5779974e48b77d79d085e4797b5e09b87cf4bea269'
    sources=['recipe_core.c','x100f_recipe_projection.c','recipe_picker.c','recipe_apply.c','recipe_compact.c','recipe_overlay_session.c']
    here=Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory() as t:
        lib=Path(t)/'test.so'
        subprocess.run(['cc','-Wall','-Wextra','-shared','-fPIC','-O2','-DZQ_EXTENDED_FORMAT=1',*(str(q.src/x) for x in sources),'-I',str(q.src),str(here/'native_effective.c'),str(here/'native_session_bridge.c'),str(here/'test_session_fixture.c'),'-o',str(lib)],check=True)
        c=C.CDLL(str(lib)); c.fixture_init.argtypes=[C.c_void_p,C.c_size_t,C.c_uint];c.fixture_event.argtypes=[C.c_uint];c.fixture_prepare.argtypes=[C.POINTER(Snapshot)]
        c.zqn_snapshot_effective.argtypes=[C.POINTER(Snapshot)]+[C.c_uint32]*7;c.zqn_snapshot_effective.restype=C.c_uint32
        c.zqx100f_project_record.argtypes=[C.c_void_p,C.POINTER(Intent)]
        assert c.fixture_init(owner,len(pack),1600)==0
        baseline={p:0 for p in ROUTES}|{0x1af:10,0x1d7:14,0x1d8:7}
        baseline.update({p:9 for p in (*range(0x1f3,0x1ff),*range(0x200,0x20c))})
        offsets=sorted({v[1] for v in ROUTES.values()}|set(range(0x40,0x48)))
        def color(cpu):return (tuple(cpu.read(SHADOW+i,1) for i in offsets),cpu.read(ERR,1))
        def make(values):
            cpu=CPU(raw);seed(cpu,MODE,values);return cpu
        def protected(cpu):return bytes(cpu.ram.get(i,0xa5) for a,b in ((0x1122000,0x1129000),(0xfad000,0xfae000)) for i in range(a,b))
        live=make(baseline);before=protected(live);run_prefix(live,{});stock=color(live)
        expected={};seen=[];trace=[]
        def select(status):
            s=Snapshot();assert c.fixture_prepare(C.byref(s))==status
            return s
        def apply(s):
            o={}
            if s.enabled:
                a=Intent();assert c.zqx100f_project_record(bytes(s.record),C.byref(a))==0
                o={x.property:x.storage for x in a.value[:a.count]}
            ref=make(baseline|o);run_prefix(ref,{})
            resolver=lambda site,prop,old:c.zqn_snapshot_effective(C.byref(s),MODE,0,site,prop,0,7,old)
            run_prefix(live,o,resolver);assert color(live)==color(ref) and live.writes==ref.writes
            assert protected(live)==before
            trace.append({'id':s.id,'enabled':s.enabled,'writes':len(live.writes),'match':True})
            return color(live)
        event=c.fixture_event
        assert event(6)==0 and event(0)==1 and event(1)==2
        first=select(2);first_color=apply(first);assert event(7)==2 and event(3)==3
        assert apply(select(3))==first_color
        assert event(0)==1 and event(1)==2
        for i in range(50):
            if i:assert event(2)==2
            s=select(2);assert s.id not in seen;seen.append(s.id);apply(s)
        assert len(seen)==50
        # A held snapshot is unchanged when session selection changes. It is
        # usable only until this modeled evaluation completes; never reuse
        # after real media revocation / owner epoch change.
        assert event(4)==0;assert apply(select(3))==first_color
        assert event(0)==1 and event(11)==2
        last=select(2);last_color=apply(last);assert event(3)==3 and apply(select(3))==last_color
        assert bytes(first.record)!=bytes(last.record)
        assert event(9)==0;s=select(-3);assert not s.enabled and apply(s)==stock
        assert event(10)==0 and event(0)==1 and event(1)==2;apply(select(2))
        assert event(5)==0 and apply(select(0))==stock
        assert c.zqn_snapshot_effective(C.byref(first),0x20,0,0xc154b4,0x1d6,0,7,253)==253
        assert c.zqn_snapshot_effective(C.byref(first),MODE,0,0xc154b8,0x1d6,0,7,253)==253
        report={'stock_sha':sha(raw),'pack_sha':sha(pack),'records':len(seen),'visited_ids':seen,'all_preview_prefixes_match':True,'back_to_previous_commit':True,'ok_retains_selection':True,'disable_and_media_loss_restore_in_model':True,'mode':hex(MODE),'stop_before':'0x14B8B34','native_evaluations':len(trace),'protected_unchanged':True,'trace':trace,'camera':'NOT_RUN','native_ui':'UNBOUND','runtime_state_ownership':'UNKNOWN'}
        q.out.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='trace'},indent=2))
if __name__=='__main__':main()
