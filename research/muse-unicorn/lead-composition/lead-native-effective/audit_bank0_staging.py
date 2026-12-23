"""Offline, bounded native data-transfer proof: bank0 active vs backing body.

Executes original LOAD/STORE data paths (not their context/trace prologues or
epilogues), actual lower setter/getter and colour prefix on synthetic RAM.
No firmware artifact, device I/O, physical backend call, or full refresh.
"""
import argparse,json
from pathlib import Path
from audit_active_recipe_path import load_intents,MODE,SETTER,GETTER,MIRROR,STATE
from audit_recipes import read_stock,seed,addr,sha,BASE,SHADOW,ROUTES
from audit_snapshot_lifecycle import CopyCPU,allowed_span,area
from test_stock_order import run_prefix

BODY=BASE+0x10
BODY_LEN=0xe74
HEADER=0x11af494
BACKING=HEADER+0x10
STAGING=0x11b3638
TEMPLATE=0x1115708

def setup(raw,baseline):
    c=CopyCPU(raw)
    c.code += [(0xcc58cc,0xcc59ac),(0xcc59e8,0xcc5a54),
               (0xcc53f0,0xcc5480),(0xcce3c0,0xcce600)]
    c.rom += [(TEMPLATE,TEMPLATE+16)]
    c.pages += [(0x11af000,0x11b1000),(0x11b3000,0x11b4000)]
    for a in (STATE+0xf48e,0x11b3cb8+0x1d,STATE+0xf48d):
        if not any(x<=a<y for x,y in c.pages):
            c.pages.append((a&~4095,(a&~4095)+4096))
        c.seed(a,0)
    # Only synthetic initialization. Flat template is NOT claimed runtime RAM.
    header=raw[TEMPLATE:TEMPLATE+16]
    assert sum(header)&255==0
    for i,v in enumerate(header):c.seed(HEADER+i,v)
    for i in range(0x1666):c.seed(BACKING+i,(i*17+13)%251)
    for i in range(BODY_LEN):c.seed(BODY+i,(i*17+13)%251)
    seed(c,MODE,baseline)
    for p,v in baseline.items():
        a=addr(p)
        assert BODY<=a<BODY+BODY_LEN
        c.seed(BACKING+a-BODY,v);c.seed(MIRROR+a-BASE,v)
    return c

def bounded(c,entry,stop,regs,allowed):
    c.reg=[0]*16
    c.reg[13]=0x30003fc0;c.reg[14]=0x40000000;c.reg[15]=entry
    for r,v in regs.items():c.reg[r]=v
    c.n=c.z=c.c=c.v=0;c.writes=[];c.reads=[];c.pending=[]
    c.allowed=allowed
    # Context query and trace calls intentionally outside this boundary.
    for _ in range(30000):
        pc=c.reg[15]
        if pc==stop:
            assert c.reg[13]==0x30003fc0 and c.reg[4]==0
            return len(c.writes)
        assert pc not in (0x40000000,0xcc78ac,0xcc5310,0xcc3754,0xcc5a54)
        c.step()
    raise AssertionError('native body path did not reach boundary')

def load(c):
    return bounded(c,0xcc58cc,0xcc5974,{9:BODY,7:BODY_LEN,8:0x10},
                   allowed_span(STAGING,0x1676)|allowed_span(BODY,BODY_LEN))

def store(c):
    return bounded(c,0xcc59e8,0xcc5a38,{7:BODY,5:BODY_LEN,6:0x10},
                   allowed_span(BACKING,BODY_LEN)|{(HEADER+15,1)})

def set_one(c,p,v):
    a=addr(p);m=MIRROR+a-BASE
    assert c.run(SETTER,[p,v,0,7],[(a,1),(m,1)])==1
    assert c.run(GETTER,[p,0],[])==v

def main(raw,props,intents):
    baseline={p:9 if p in range(0x1f3,0x1ff) or p in range(0x200,0x20c) else 0 for p in props}
    baseline.update({0x1af:10,0x1d7:14,0x1d8:7})
    baseline.update(intents[0])
    c=setup(raw,baseline)
    stock_body=area(c,BODY,BODY_LEN)
    assert area(c,BACKING,BODY_LEN)==stock_body
    tail=area(c,BACKING+BODY_LEN,0x1666-BODY_LEN)
    # Negative: actual lower setter changes active but not backing; next
    # native LOAD discards it. No direct modification inside transaction.
    old=baseline[0x1d6];other=14 if old!=14 else 0
    set_one(c,0x1d6,other);assert area(c,BACKING,BODY_LEN)==stock_body
    load(c);assert c.run(GETTER,[0x1d6,0],[])==old
    offsets=sorted({v[1] for v in ROUTES.values()}|set(range(0x40,0x48)))
    def shadow():return bytes(c.read(SHADOW+x,1) for x in offsets)
    run_prefix(c,{})
    stock_shadow=shadow()
    desired=dict(baseline);n=0
    for intent in intents:
        # Mimic the data part of each stock bank0 wrapper transaction:
        # native LOAD -> lower setter -> native STORE, no seed after init.
        expected=bytearray(area(c,BACKING,BODY_LEN))
        for p,v in intent.items():
            load(c)
            assert area(c,BODY,BODY_LEN)==bytes(expected)
            set_one(c,p,v)
            expected[addr(p)-BODY]=v
            assert area(c,BODY,BODY_LEN)==bytes(expected)
            store(c)
            assert area(c,BACKING,BODY_LEN)==bytes(expected)
            n+=1
        desired.update(intent)
        load(c)
        assert all(c.run(GETTER,[p,0],[])==v for p,v in desired.items())
        assert area(c,BACKING+BODY_LEN,len(tail))==tail
        run_prefix(c,{})
        # A separately seeded stock prefix reference; no getter substitution.
        ref=setup(raw,desired);run_prefix(ref,{})
        assert shadow()==bytes(ref.read(SHADOW+x,1) for x in offsets)
    for p,v in baseline.items():
        load(c);set_one(c,p,v);store(c)
    load(c);run_prefix(c,{})
    assert area(c,BODY,BODY_LEN)==area(c,BACKING,BODY_LEN)==stock_body
    assert shadow()==stock_shadow and area(c,BACKING+BODY_LEN,len(tail))==tail
    return dict(stock_sha=sha(raw),records=50,property_transactions=n,
        negative_active_only_lost_on_load=True,body_roundtrip_exact=50,
        shadow_reference_exact=50,back_body_and_shadow_exact=True,
        unrelated_body_bytes_and_tail_unchanged=True,
        native_data_slice_only=True,context_trace_not_executed=True,
        full_wrapper_executed=False,full_refresh_executed=False,
        durable_io_executed=False,runtime_header_and_context='UNKNOWN',
        camera='NOT_RUN')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('image','pack','src'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();props,intents=load_intents(a.pack.read_bytes(),a.src)
    print(json.dumps(main(read_stock(a.image),props,intents),indent=2))
