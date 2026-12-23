"""Native font selection and file-open contract (offline, not glyph rendering)."""
import argparse, hashlib, json, struct
from pathlib import Path
from arm_subset import CPU
from audit_recipes import read_stock

def sha(b): return hashlib.sha256(b).hexdigest()

def audit(b,dat):
    assert sha(dat)=='c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89'
    c=CPU(b)
    c.code=[(0xc1f148,0xc1f228),(0xc1f2ac,0xc1f31c),(0x25dc7dc,0x25dc944)]
    c.rom=[(0x260c014,0x260c0d4),(0x2604200,0x2604400)]
    c.pages=[(0x30000000,0x30004000),(0x31000000,0x31001000)]
    typ=c.run(0xc1f148,[1],set());assert typ==5
    bank=c.run(0xc1f2ac,[typ],set());assert bank==5
    src,n,dst=struct.unpack_from('<3I',b,0xf30c14+12*bank)
    assert (src,n,dst)==(0x2730000,4,0x790000)
    payload=dat[0x25c+src:0x25c+src+(n<<16)].translate(bytes(i^255 for i in range(256)))
    assert len(payload)==0x40000 and payload[:8]==b'FDL Font'
    desc=0x31000000
    allowed={(desc+0x64,4),(desc+0x68,4),(desc+0x6c,4)}
    results=[]
    for i in range(9):
        if i<8:
            p,n,ptr,size,_,_=struct.unpack_from('<6I',b,0x260c014+24*i)
            name=b[p:p+n]; assert b[p+n]==0
        else:name=b'NOT_A_NATIVE_FONT.FDL';ptr=size=0
        for j in range(112):c.seed(desc+j,0)
        for j,v in enumerate(name):c.seed(desc+16+j,v)
        r=c.run(0x25dc7dc,[desc,0xffffffff],allowed)
        got=[c.read(desc+k,4) for k in (0x64,0x68,0x6c)]
        assert (r,got)==(1,[ptr,size,1]) if i<8 else (r,got)==(0,[0,0,0])
        record=dict(name=name.decode(),open_result=r,pointer=hex(got[0]),size=got[1],refcount=got[2])
        if i<8:
            assert c.run(0x25dc7dc,[desc,0xffffffff],allowed)==0
            assert [c.read(desc+k,4) for k in (0x64,0x68,0x6c)]==[ptr,size,2]
            c.run(0x25dc918,[desc],allowed)
            assert [c.read(desc+k,4) for k in (0x64,0x68,0x6c)]==[ptr,size,1]
            c.run(0x25dc918,[desc],allowed)
            assert [c.read(desc+k,4) for k in (0x64,0x68,0x6c)]==[0,0,0]
            record['reopen_close_refcount']='PASS'
        results.append(record)
    assert results[5]['name']=='FONT_LATIN.FDL' and results[5]['size']==0x30806
    return dict(owner_sha=sha(b),dat_sha=sha(dat),language_id=1,font_type=typ,bank=bank,
                font=dict(name='FONT_LATIN.FDL',source=hex(src),dat_offset=hex(src+0x25c),destination=hex(dst),pack_bytes=len(payload),file_bytes=0x30806,pack_sha=sha(payload),file_sha=sha(payload[:0x30806])),
                file_open_cases=results,pass_count='9/9',scope='Native A32 selector/open/close only; descriptor scratch fixture; actual loader I/O and glyph metrics NOT EXECUTED',
                glyph_rendering='UNKNOWN',camera='NOT_RUN')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--image',type=Path,required=True);p.add_argument('--dat',type=Path,required=True);a=p.parse_args()
    print(json.dumps(audit(read_stock(a.image),a.dat.read_bytes()),indent=2))
