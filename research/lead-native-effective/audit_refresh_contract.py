"""Read-only qualification of native colour prefix's actual refresh target.
Not proof of runtime event reachability, full refresh, or JPEG output.
"""
import argparse,hashlib,json,struct
from pathlib import Path
from audit_recipes import read_stock
from arm_subset import sx

def audit(b):
    def w(p):return struct.unpack_from('<I',b,p)[0]
    def bl(p,t):
        a=w(p)
        assert a&0xff000000==0xeb000000
        assert p+8+4*sx(a&0xffffff,24)==t
    def check(p,word):assert w(p)==word,(hex(p),hex(w(p)),hex(word))
    # Prefix's real call (the immediate continuation after the audited slice).
    check(0x14b8b30,0xe3a00000)
    bl(0x14b8b34,0xc161d8)
    check(0x14b8b38,0xe8bd8830)
    # Full aggregate uses its own mode argument and another mode/control
    # argument. These are inputs to the stock function, not a recipe API.
    check(0xc18118,0xe1a04000)
    check(0xc1811c,0xe1a05001)
    check(0xc18368,0xe3550001)
    # Callsite A's enclosing function saves its own caller input into r7.
    check(0xc18754,0xe92d49f8)
    check(0xc1875c,0xe1a07000)
    check(0xc189d8,0xe1a00007)
    check(0xc189dc,0xe3a01001)
    bl(0xc189e0,0xc18110)
    # Callsite B comes from an enclosing mode-transition-sized function
    # and reads the native mode byte (not 0 hard-coded).
    check(0x1460d38,0xe92d4818)
    check(0x1460d6c,0xe30f4560)
    check(0x1460d70,0xe3404112)
    check(0x1460d74,0xe5d40000)
    check(0x1460d78,0xe3a01023)
    bl(0x1460d7c,0xc18110)
    # Verify both aggregate and ordinary refresh invoke own native routes.
    bl(0xc182a4,0xc0bbbc)
    bl(0xc18320,0xc15458)
    check(0xc186d0,0xe1a00005)
    bl(0xc186d4,0xc161d8)
    bl(0xc16368,0xc15538)
    bl(0xc16388,0xc15458)
    # Aligned BL encodings, not a complete indirect runtime call graph.
    t=0xc18110
    calls=[i*4 for i,(a,) in enumerate(struct.iter_unpack('<I',b))
           if a&0xf000000==0xb000000 and i*4+8+4*sx(a&0xffffff,24)==t]
    assert calls==[0xc189e0,0x1460d7c],calls
    return {
        'stock_sha':hashlib.sha256(b).hexdigest(),
        'actual_prefix_continuation':{'site':'0x14b8b34','target':'0xc161d8','r0':0,'return':'0x14b8b38'},
        'other_aggregate':'0xc18110',
        'aligned_direct_BL_candidates':[hex(p) for p in calls],
        'direct_aggregate_args':[
            {'site':'0xc189e0','r0':'enclosing input via r7','r1':1},
            {'site':'0x1460d7c','r0':'byte[0x112f560]','r1':0x23}],
        'aggregate_calls_refresh_with_r1_as_argument_at':'0xc186d4',
        'ordinary_refresh_film_call':'0xc16388',
        'ordinary_refresh_DR_call':'0xc16368 (conditional)',
        'arbitrary_aggregate_0_0_stock_context':'NOT_ESTABLISHED',
        'actual_full_prefix_and_refresh_executed':False,
        'runtime_context_and_indirect_edges':'UNKNOWN',
        'physical_Live_View_JPEG':'NOT_RUN',
        'evidence_ranges':{
            f'{a:#x}..{z:#x}':hashlib.sha256(b[a:z]).hexdigest()
            for a,z in [(0x14b8ac0,0x14b8b3c),(0xc18110,0xc18160),
                (0xc18360,0xc183a0),(0xc186c0,0xc186f0),
                (0xc18754,0xc18770),(0xc189d0,0xc189f4),
                (0x1460d38,0x1460d88),(0xc16354,0xc1638c)]}
    }
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--image',required=True,type=Path)
    print(json.dumps(audit(read_stock(p.parse_args().image)),indent=2))
