"""Read synthetic XPP snapshot evidence (Fujimod pinned archive schema 1)."""
import hashlib,json,struct,sys
from pathlib import Path
class Reader:
    def __init__(self,data): self.data=memoryview(data); self.pos=0
    def take(self,n):
        if n<0 or self.pos+n>len(self.data): raise ValueError('truncated CBOR')
        r=self.data[self.pos:self.pos+n].tobytes();self.pos+=n;return r
    def item(self):
        h=self.take(1)[0]; t,a=h>>5,h&31
        if a<24:n=a
        elif a in (24,25,26,27):n=int.from_bytes(self.take(1<<(a-24)),'big')
        elif a==31:n=None
        else:raise ValueError('reserved CBOR')
        if t==0:return n
        if t==1:return -1-n
        if t in (2,3):
            if n is None: raise ValueError('indefinite byte/text')
            b=self.take(n);return b if t==2 else b.decode()
        if t in (4,5):
            v=[] if t==4 else {}
            i=0
            while (i<n if n is not None else self.data[self.pos]!=255):
                k=self.item()
                if t==4:v.append(k)
                else:
                    if k in v:raise ValueError('duplicate key')
                    v[k]=self.item()
                i+=1
            if n is None:self.take(1)
            return v
        if t==6:return self.item()
        if t==7 and a in (20,21,22):return {20:False,21:True,22:None}[a]
        if t==7 and a in (25,26,27):return struct.unpack({25:'>e',26:'>f',27:'>d'}[a],n.to_bytes(1<<(a-24),'big'))[0]
        raise ValueError(f'unsupported CBOR {t}:{a}')
def decode(b):
    r=Reader(b);v=r.item()
    if r.pos!=len(b):raise ValueError('trailing CBOR bytes')
    return v
def inspect(snapshot):
    archive=decode(snapshot.read_bytes()); assert archive['schema']==1
    blobs=[x['data'] for x in archive['blobs']]
    for b,rec in zip(blobs,archive['blobs']):
        assert hashlib.sha256(b).digest()==bytes(rec['sha256'])
    def nodes(n):
        yield n
        for child in n['children']:yield from nodes(child)
    ns=list(nodes(archive['root']))
    mem=next(n for n in ns if n['kind']=='board-memory-v1')
    parent=next(n for n in ns if mem in n['children'])
    meta=decode(blobs[mem['state']])
    region=next((i,b,l) for i,(b,l) in enumerate(meta['regions']) if b==0 and l==1<<30)
    idx,base,length=region
    data=blobs[mem['blobs'][idx]]
    assert data[:8]==b'FJMPAGE2'
    extent,count,blank=struct.unpack_from('<QQQ',data,8)
    assert extent==length and count<=(extent+4095)//4096 and blank<256
    pages={}; pos=32
    for _ in range(count):
        page,=struct.unpack_from('<Q',data,pos); pos+=8
        assert page not in pages and page*4096<extent
        size=min(4096,extent-page*4096)
        pages[page]=data[pos:pos+size]; assert len(pages[page])==size
        pos+=size
    assert pos==len(data)
    values={}
    for addr in (0x1ffff000,0x3ffff000):
        page,offset=divmod(addr-base,4096)
        values[hex(addr)]=int.from_bytes(pages.get(page,bytes([blank])*4096)[offset:offset+4],'little')
    regs=[]
    for bi in parent['blobs'][:2]:
        cpu=decode(blobs[bi])
        if isinstance(cpu,list):cpu=decode(bytes(cpu[0]))
        assert cpu['schema']==1
        regs.append(cpu['architecture']['cortex-a7']['registers'])
    result={'archive_sha256':hashlib.sha256(snapshot.read_bytes()).hexdigest(),'verified_blobs':len(blobs),'dram_bytes':extent,'memory_values':{k:hex(v) for k,v in values.items()},'core0_registers':{'r4':hex(regs[0][4]),'r5':hex(regs[0][5]),'r6':regs[0][6],'pc':hex(regs[0][15])},'core1_pc':hex(regs[1][15])}
    assert list(values.values())==[0x125a4ca1,0x325ab7e2],result
    assert regs[0][4:7]==[0x125a4ca1,0x325ab7e2,1],result
    return result
if __name__=='__main__':
    p=Path(sys.argv[1]); result=inspect(p)
    print(json.dumps(result,indent=2))
    (p.parent/'readback-result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
