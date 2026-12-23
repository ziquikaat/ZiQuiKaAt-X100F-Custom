"""Stock language selector prefix and native custom-text encoding audit, offline only."""
import argparse, hashlib, json, struct
from pathlib import Path
from audit_recipes import read_stock
from arm_subset import CPU, sx

CTX=0x28af4a0
LANG=0x1125cb4+0x8d54
STOP=0x25db434
def audit(b,recipes):
    def w(p): return struct.unpack_from('<I',b,p)[0]
    def eq(p,v): assert w(p)==v,(hex(p),hex(w(p)),hex(v))
    def bl(p,t):
        x=w(p)
        assert x&0xff000000==0xeb000000 and p+8+4*sx(x&0xffffff,24)==t
    for p,v in [(0x25db028,0xe7c30002),(0x25db02c,0xe3500022),
                (0x25db030,0x979ff100),(0x25db0d4,0xe5832000),
                (0x25db41c,0xe5832000),(0x25db430,0xe7c31002),
                (0x231f41c,0xe3a00048),(0x231f420,0xe3a01000),
                (0x231f434,0xe5c3009f),(0x231f464,0xe5d4009f)]:
        eq(p,v)
    bl(0x231f424,0xb510b8);bl(0x231f468,0x22faad4);bl(0x22faadc,0x25db014)
    def imm(x):return ((x>>4)&0xf000)|(x&0xfff)
    targets={}
    for lang in range(35):
        p=w(0x25db038+4*lang)
        eq(p,0xe30f34a0);eq(p+4,0xe340328a);eq(p+16,0xe5832000)
        targets[lang]=imm(w(p+8))|(imm(w(p+12))<<16)
    fallback=0x634f84
    # Language selector prefix uses actual stock bytes. Stop before two real
    # downstream calls; neither is replaced/stubbed and neither is executed.
    c=CPU(b);c.code += [(0x25db014,STOP)]
    c.pages += [(CTX&~0xfff,(CTX&~0xfff)+0x1000),(LANG&~0xfff,(LANG&~0xfff)+0x1000)]
    c.allowed={(CTX,4),(LANG,1)}
    for lang in range(256):
        c.reg=[0]*16;c.reg[0]=lang;c.reg[13]=0x30004000
        c.reg[14]=0x40000000;c.reg[15]=0x25db014
        c.n=c.z=c.c=c.v=0;c.writes=[]
        for _ in range(80):
            if c.reg[15]==STOP:break
            c.step()
        else:raise AssertionError('selector prefix did not reach stop')
        expected=targets.get(lang,fallback)
        actual_lang=lang if lang<35 else 1
        assert c.read(CTX,4)==expected and c.read(LANG,1)==actual_lang
        assert all((p,n) in c.allowed for p,n,_ in c.writes)
    assert not any(b[0x613c90:0x6f0000])
    assert all(0x613c90<=x<0x6f0000 for x in targets.values())
    # Actual caller selects either resource ID or a caller-provided memory
    # pointer. The concrete raw-string format is independently executed.
    bl(0x25d54cc,0x25d50d4);bl(0x25d557c,0x25d5148)
    bl(0x25d55e4,0x25d5228)
    bl(0x25da92c,0x25d5148);bl(0x25da93c,0x25d50d4)
    bl(0x22fb050,0x25d713c);eq(0x22fb044,0xe3a01000)
    bl(0x22fa080,0x25d713c)
    bl(0x25d7200,0x25d50d4);bl(0x25d7210,0x25d5148)
    bl(0x25d73f0,0x25d62b4)
    for p,v in [(0x25d54bc,0xe3540000),(0x25d5694,0xe3500000),
                (0x25d5698,0x1affff8a),(0x25d569c,0xeaffff90),
                (0x25d5574,0xe1a00008),(0x25d5578,0xe1a01004)]:
        eq(p,v)
    # Direct text-conversion helpers, using input bytes only, on isolated
    # emulator memory not proposed as camera-owned RAM.
    c=CPU(b);c.code += [(0x25d50d4,0x25d51b0)]
    c.pages += [(0x31000000,0x31002000)]
    src,out=0x31000000,0x31001000
    allowed={(out+2*i,2) for i in range(65)}
    entries=recipes['recipes'];assert len(entries)==50
    assert [r['id'] for r in entries]==list(range(1,51))
    report=[]
    for r in entries:
        name=r['name'];assert 0<len(name)<64 and name.isascii()
        expected=[(ord(ch)-0x1f00)&0xffff for ch in name]+[0]
        for entry,payload in [(0x25d50d4,name.encode('ascii')+b'\0'),
                             (0x25d5148,name.encode('utf-16le')+b'\0\0')]:
            for i,byte in enumerate(payload):c.seed(src+i,byte)
            for i in range(65):c.seed(out+2*i,0xa5a5,2)
            assert c.run(entry,[src,out],allowed)==len(name)
            assert [c.read(out+2*i,2) for i in range(len(expected))]==expected
            assert c.read(out+2*len(expected),2)==0xa5a5
            assert len(c.writes)==len(expected)
        report.append({'id':r['id'],'name':name,'glyph_code_units':len(name)})
    for n in (0,1,63,64,65):
        for i,byte in enumerate(b'A'*n+b'\0'):c.seed(src+i,byte)
        for i in range(65):c.seed(out+2*i,0xa5a5,2)
        result=c.run(0x25d50d4,[src,out],allowed)
        # Empty path returns 0, no character output except terminating zero.
        assert result==min(n,64),(n,result)
        assert c.read(out+2*result,2)==0
    return {'owner_sha':hashlib.sha256(b).hexdigest(),
            'lang_pointer_writer':'0x25db014','writer_prefix_stop':hex(STOP),
            'language_prefix_cases':'256/256','language_index_to_pointer':{str(k):hex(v) for k,v in targets.items()},
            'fallback_language':1,'fallback_pointer':hex(fallback),'actual_language_source':'property 0x48; gated UI init 0x231f414',
            'selected_pointer_contents':'all-zero flat extent 0x613c90..0x6f0000; runtime population UNKNOWN',
            'direct_text_a32_cases':'100/100 (50 ASCII and 50 UTF16LE)',
            'longest_name':max(r['glyph_code_units'] for r in report),
            'ascii_cap_test_cases':[0,1,63,64,65],
            'owner_names':report,
            'renderer_entry_static':'0x25d5434 -> 0x25d50d4 or 0x25d5148 -> 0x25d5228',
            'direct_text_ui_wrapper_static':'0x22FB050 (r1=0) -> 0x25D713C -> 0x25D62B4',
            'stock_renderer_execution':'NOT_RUN','glyph_raster_and_width':'UNKNOWN',
            'full_UI_context_and_owned_memory':'UNKNOWN','camera':'NOT_RUN'}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--image',type=Path,required=True);p.add_argument('--recipes',type=Path,required=True)
    q=p.parse_args();raw=q.recipes.read_bytes();r=audit(read_stock(q.image),json.loads(raw));r['recipe_json_sha']=hashlib.sha256(raw).hexdigest()
    print(json.dumps(r,indent=2))
