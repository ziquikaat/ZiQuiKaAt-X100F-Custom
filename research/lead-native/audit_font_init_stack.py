"""Execute real font-init prefix through first 1 MiB clear; no device execution."""
import argparse,json,struct
from pathlib import Path
from arm_subset import CPU
from audit_recipes import read_stock

HEAP=0x31fe000
SIZE=0x100000
ENTRY=0x25dbb9c
BOUNDARY=0x25dbbc8
SENTINEL=0x40000000
class PrefixCPU(CPU):
    def __init__(self,b):
        super().__init__(b)
        self.code=[(ENTRY,BOUNDARY),(0x25dbf80,0x25dc130)]
        self.buffers=[(HEAP,bytearray(b'\xa5')*SIZE),(0x30000000,bytearray(b'\xa5')*0x10000)]
    def find(self,a,n):
        for p,buf in self.buffers:
            if p<=a and a+n<=p+len(buf):return buf,a-p
        raise ValueError(f'out of fixture {a:x}/{n}')
    def read(self,a,n):
        d,p=self.find(a,n);return int.from_bytes(d[p:p+n],'little')
    def write(self,a,v,n):
        d,p=self.find(a,n);d[p:p+n]=(v&((1<<(8*n))-1)).to_bytes(n,'little')

def run(b,sp):
    c=PrefixCPU(b)
    c.reg[0]=5;c.reg[13]=sp;c.reg[14]=SENTINEL;c.reg[15]=ENTRY
    c.reg[11]=0x13579bdf
    # Exact prologue saves LR at SP-4; callee clears the heap.
    before=None
    for i in range(1500000):
        pc=c.reg[15]
        if pc==0x25dbbc4:
            assert c.reg[:3]==[HEAP,0,SIZE]
            before={'saved_lr':hex(c.read(sp-4,4)),'r11':hex(c.reg[11]),'r4':c.reg[4]}
        if pc==BOUNDARY:
            after={'saved_lr':hex(c.read(sp-4,4)),'r11':hex(c.reg[11]),'r4':c.reg[4]}
            return dict(initial_sp=hex(sp),inside_clear_range=HEAP<=sp-4<HEAP+SIZE,
                before=before,after=after,steps=i,pc=hex(pc))
        c.step()
    raise AssertionError('prefix limit')

def audit(b):
    old=run(b,0x31ff000);new=run(b,0x3000f000)
    assert old['before']['saved_lr']==hex(SENTINEL) and new['before']['saved_lr']==hex(SENTINEL)
    assert old['after']=={'saved_lr':'0x0','r11':'0x0','r4':0}
    assert new['after']==new['before']
    return dict(clear_range=[hex(HEAP),hex(HEAP+SIZE)],clear_size=SIZE,
       muse_original=old,disjoint_stack=new,verdict='STACK_CORRUPTION_REPRODUCED_IN_NATIVE_PREFIX / DISJOINT_STACK_PRESERVES_FRAME',
       scope='Actual unmodified A32 prefix only, no full init, glyph metrics or camera qualification')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--image',type=Path,required=True);a=p.parse_args()
    print(json.dumps(audit(read_stock(a.image)),indent=2))
