"""Offline active-settings feasibility audit (NOT a deployable adapter).
Runs stock A32 getter/lower setter and colour-prefix bytes on synthetic RAM.
No firmware patch/output, device connection, backend commit or full refresh.
"""
import argparse
import ctypes as C
import json
import struct
import subprocess
import tempfile
from pathlib import Path
from audit_recipes import CPU, read_stock, seed, addr, sha, BASE, SHADOW, ROUTES, WB_SELECTORS, convert
from test_stock_order import run_prefix

PACK_SHA="9b5617e46beaff2f56cb8d5779974e48b77d79d085e4797b5e09b87cf4bea269"
MODE=0x24
SETTER=0xbb6ffc
GETTER=0xb510b8
MIRROR=0xfad0a0
STATE=0x119d998

def load_intents(pack,src):
    assert sha(pack)==PACK_SHA and len(pack)==4816
    with tempfile.TemporaryDirectory() as d:
        so=Path(d)/'projection.so'
        subprocess.run(['cc','-shared','-fPIC','-O2','-Wall','-Wextra','-Werror',
                        str(src/'v4_pack.c'),str(src/'v4_projection.c'),
                        '-o',str(so)],check=True)
        lib=C.CDLL(str(so))
        lib.v4_pack_validate.argtypes=[C.c_void_p,C.c_size_t]
        lib.v4_prop_table.argtypes=[C.POINTER(C.c_uint16)]
        lib.v4_project_record.argtypes=[C.c_void_p,C.POINTER(C.c_uint8),C.POINTER(C.c_uint64)]
        assert lib.v4_pack_validate(pack,len(pack))==0
        props=(C.c_uint16*36)();lib.v4_prop_table(props)
        props=list(props)
        assert len(set(props))==36
        intents=[]
        for i in range(50):
            rec=pack[16+96*i:16+96*(i+1)]
            val=(C.c_uint8*36)();mask=C.c_uint64()
            assert lib.v4_project_record(rec,val,C.byref(mask))==0
            assert mask.value>>36==0
            intents.append({p:val[j] for j,p in enumerate(props) if mask.value>>j&1})
        return props,intents

def make(raw,active):
    c=CPU(raw);seed(c,MODE,active)
    # Explicit trace-disabled context; not a device configuration.
    for a in (STATE+0xf48e,0x11b3cb8+0x1d,STATE+0xf48d):
        if not any(x<=a<y for x,y in c.pages):
            c.pages.append((a&~4095,(a&~4095)+4096))
        c.seed(a,0)
    for p,v in active.items():
        c.seed(MIRROR+addr(p)-BASE,v)
    return c

def inspect(raw,props,intents):
    baseline={p:9 if p in range(0x1f3,0x1ff) or p in range(0x200,0x20c) else 0 for p in props}
    baseline.update({0x1af:10,0x1d7:14,0x1d8:7})
    baseline.update(intents[0])
    live=make(raw,baseline)
    stats={'setter_calls':0,'return_1':0,'return_0':0,'same_value_calls':0}
    def readback(c):
        return {p:c.run(GETTER,[p,0],[]) for p in props}
    def set_one(c,p,v,record=True):
        a=addr(p);m=MIRROR+a-BASE
        old=c.read(a,1)
        rc=c.run(SETTER,[p,v,0,7],[(a,1),(m,1)])
        assert rc in (0,1),(hex(p),rc)
        assert c.read(a,1)==v
        # Genuine exact setter writes previous active value into mirror.
        if rc==1:
            assert c.read(m,1)==old,(hex(p),old,v,c.writes)
        else:
            assert old==v,(hex(p),old,v,c.writes)
        if record:
            stats['setter_calls']+=1
            stats['return_1' if rc==1 else 'return_0']+=1
            stats['same_value_calls']+=int(old==v)
    offsets=sorted({v[1] for v in ROUTES.values()}|set(range(0x40,0x48)))
    def shadow(c):return bytes(c.read(SHADOW+x,1) for x in offsets)
    def exact(c,intent):
        for p,v in intent.items():
            if p in ROUTES:
                rep,err=convert(raw,p,v)
                assert not err and c.read(SHADOW+ROUTES[p][1],1)==rep&255,(hex(p),v,rep)
        wb=c.read(SHADOW+0x3e,1)
        slot=WB_SELECTORS[wb]
        p,q=0x1f3+slot,0x200+slot
        assert p in intent and q in intent
        rb=(9-intent[p])&255,(9-intent[q])&255
        assert tuple(c.read(SHADOW+x,1) for x in range(0x40,0x48))==rb*4
    run_prefix(live,{})
    stock_shadow=shadow(live)
    assert readback(live)==baseline
    desired=dict(baseline)
    for i,intent in enumerate(intents):
        for p,v in intent.items():set_one(live,p,v)
        desired.update(intent)
        assert readback(live)==desired,(i,'active readback')
        # No getter interception/substitution in either prefix invocation.
        order=run_prefix(live,{})
        ref=make(raw,desired);ref_order=run_prefix(ref,{})
        assert order==ref_order and shadow(live)==shadow(ref) and live.writes==ref.writes
        exact(live,intent)
        # Prefix has no storage writes; same RAM is reused across all selects.
        assert readback(live)==desired
    selected_stats=dict(stats)
    # BACK: restore exactly the pre-session active values, then recompute.
    for p,v in baseline.items():set_one(live,p,v,False)
    assert readback(live)==baseline
    run_prefix(live,{})
    assert shadow(live)==stock_shadow
    # Negative control for the historical V4.1 bank=1 wrapper assumption.
    n=make(raw,baseline|{0x1d6:0})
    a=addr(0x1d6);a1=a+0x1728;n.seed(a1,13)
    assert n.run(0xb51098,[0x1d6,14,1],[(a1,1)])==1
    assert n.run(GETTER,[0x1d6,0],[])==0
    assert n.run(GETTER,[0x1d6,1],[])==14
    return dict(stock_sha=sha(raw),pack_sha=PACK_SHA,mode=hex(MODE),
                records=50,active_readback_exact=50,shadow_reference_exact=50,
                numeric_recipe_intent_exact=50,**selected_stats,
                same_ram=True,back_restored_all_36_active_and_tested_shadow=True,
                bank1_negative_control={'bank0':0,'bank1':14},
                getter_interception=False,
                backend_executed=False,full_refresh_executed=False,
                runtime_call_context='UNKNOWN',camera='NOT_RUN',
                physical_persistence='UNKNOWN')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('image','pack','src'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args()
    props,intents=load_intents(a.pack.read_bytes(),a.src)
    print(json.dumps(inspect(read_stock(a.image),props,intents),indent=2))
