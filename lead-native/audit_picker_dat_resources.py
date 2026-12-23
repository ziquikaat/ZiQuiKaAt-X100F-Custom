"""Read-only DAT resource provenance; A32 resource lookups, no device execution."""
import argparse, hashlib, json, struct
from pathlib import Path
from arm_subset import CPU, sx
from audit_recipes import read_stock

def sha(b):return hashlib.sha256(b).hexdigest()
def audit(b, dat):
    assert sha(dat)=='c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89'
    assert len(dat)==53544672
    u=lambda p:struct.unpack_from('<I',b,p)[0]
    def bl(p,t):
        w=u(p);assert w&0xff000000==0xeb000000 and p+8+4*sx(w&0xffffff,24)==t
    # DAT payload offset obtained by matching two exact stock section extents.
    base=0x25c
    invert=bytes(i^255 for i in range(256))
    def unpack(p,n):return dat[base+p:base+p+n].translate(invert)
    sections=[]
    for rec in (0x950064,0x950088):
        _,dst,n,_,_,src,_,_,_=struct.unpack_from('<9I',b,rec)
        payload=unpack(src,n);assert payload==b[dst:dst+n]
        sections.append(dict(src=hex(src),dest=hex(dst),length=n,sha=sha(payload)))
    assert not any(b[0x630000:0x670000])
    # Positive loader table and bounded real selector prefix. Stop before I/O
    # at 0xCC18B0. Font-already-selected is a deliberately explicit fixture.
    bl(0xc1f28c,0xcc17f8);bl(0xcd2ddc,0xcc17f8)
    bl(0xcc18b0,0xcc0430);bl(0xcc1954,0xcc0430)
    c=CPU(b);c.code += [(0xcc17f8,0xcc18bc),(0xcc1910,0xcc1964)]
    c.rom += [(0xf30a40,0xf30cbc)]
    c.pages += [(0xf5f000,0xf60000)]
    def prefix(entry,idx,stop):
        c.reg=[0]*16;c.reg[0]=idx;c.reg[13]=0x30004000;c.reg[14]=0x40000000;c.reg[15]=entry
        c.n=c.z=c.c=c.v=0;c.allowed=set();c.writes=[]
        for _ in range(100):
            if c.reg[15]==stop:return list(c.reg[:4])
            c.step()
        raise AssertionError('loader selection prefix did not reach boundary')
    langs=[]
    for i in range(35):
        p=0xf30a64+12*i;src,sectors,dst=struct.unpack_from('<3I',b,p)
        assert (src,sectors,dst)==(0x18d0000+i*0x40000,4,0x630000)
        c.seed(0xf5f9ec,b[0xf30c68+i])
        args=prefix(0xcc17f8,i,0xcc18b0)
        assert args==[src>>16,sectors,dst,0] and not c.writes
        data=unpack(src,sectors<<16)
        assert len(data)==0x40000 and any(t!=255 for t in data)
        langs.append(dict(index=i,src=hex(src),dest=hex(dst),size=len(data),sha=sha(data)))
    fonts=[]
    for i in range(7):
        src,sectors,dst=struct.unpack_from('<3I',b,0xf30c14+12*i)
        assert prefix(0xcc1910,i,0xcc1954)==[src>>16,sectors,dst,0]
        fonts.append(dict(index=i,src=hex(src),dest=hex(dst),length=sectors<<16,
                          header=unpack(src,8).hex(),fdl_font=unpack(src,8)==b'FDL Font'))
    # Map exact English pack in an isolated emulator only. Do not alter
    # stock, construct a derivative image, or fake a loader completion.
    lang=unpack(0x1910000,0x40000)
    c=CPU(b);c.code += [(0x25da7a0,0x25da878),(0x25daae0,0x25dabf4),(0x25d51b0,0x25d5228)]
    c.rom += [(0x1e0000,0x1f0000)]
    c.pages += [(0x630000,0x670000),(0x28af000,0x28b0000),(0x20bb000,0x20bc000),(0x31000000,0x31001000)]
    c.ram.update({0x630000+i:v for i,v in enumerate(lang)})
    c.seed(0x28af4a0,0x634f84,4)
    c.seed(0x20bbf5c,0,4) # no special metadata override, fixture
    expect={0x449:'DYNAMIC RANGE',0x44a:'FILM SIMULATION',0x464:'AUTO',0x465:'100%',0x466:'200%',0x467:'400%',
            0x475:'\uf06f/STANDARD',0x476:'\uf070/VIVID',0x477:'\uf071/SOFT',0x47e:'CLASSIC CHROME',0x478:'PRO Neg. Hi',0x479:'PRO Neg. Std',0x47f:'SEPIA'}
    ids=set()
    for start,n in ((0xe6d278,4),(0xe67b44,9)):
        for i in range(n):
            row=struct.unpack_from('<12I',b,start+48*i)
            ids.update(x for x in (row[0],row[2]) if x)
    assert ids==set(expect)
    results=[]
    for r in sorted(ids):
        q=c.run(0x25daae0,[r],set());assert q==0x634f84+8*r
        t=c.run(0x25da82c,[r],set());assert t==1
        p=c.run(0x25dab10,[r,0],set());assert 0x630000<=p<0x670000
        assert not c.writes
        off=p-0x630000
        units=[]
        for k in range(64):
            v=struct.unpack_from('<H',lang,off+2*k)[0]
            if v==0:break
            units.append(v)
        else:raise AssertionError('unbounded label')
        # private-use ASCII mapping is x = ASCII + 0xe100, as confirmed
        # by 0x25D50D4; only translate those code units, leave icon codes.
        label=''.join(chr(x-0xe100) if 0xe120<=x<=0xe17e else chr(x) for x in units)
        assert label==expect[r],(hex(r),label)
        allowed={(0x31000000,1),(0x31000004,2)}
        assert c.run(0x25d51b0,[r,0x31000000,0x31000004],allowed)==1
        assert c.read(0x31000000,1)==1 and c.read(0x31000004,2)==48
        results.append(dict(id=hex(r),table_entry=hex(q),type=t,text_ptr=hex(p),label=label,metadata_u16=48))
    return dict(owner_sha=sha(b),dat_sha=sha(dat),payload_offset=hex(base),decode='bytewise XOR FF',section_exact=sections,
        language_loader={'entry':'0xcc17f8','table':'0xf30a64','stop':'0xcc18b0','prefix':'35/35','fixture':'already-selected font type','packs':langs},
        font_loader={'entry':'0xcc1910','table':'0xf30c14','stop':'0xcc1954','prefix':'7/7','packs':fonts},
        english_pack={'src':'0x1910000','dat_offset':'0x191025c','destination':'0x630000','table':'0x634f84','sha':sha(lang)},
        stock_picker_labels=results,native_resolver_cases='13/13',source='exact DAT-derived English pack, isolated emulator mapping',
        actual_loader_IO='NOT_EXECUTED',glyph_raster_rendering='NOT_EXECUTED',custom_50_row_integration='UNKNOWN',camera='NOT_RUN')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--image',type=Path,required=True);p.add_argument('--dat',type=Path,required=True);a=p.parse_args()
    print(json.dumps(audit(read_stock(a.image),a.dat.read_bytes()),indent=2,ensure_ascii=True))
