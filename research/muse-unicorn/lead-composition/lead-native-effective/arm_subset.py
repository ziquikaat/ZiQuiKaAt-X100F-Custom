"""Strict offline ARM A32 subset runner, no hardware or firmware output.
Unimplemented instructions, unapproved memory access and step exhaustion fail.
Not a replacement for a fully validated ARM emulator.
"""
import struct
M=0xffffffff
def sx(n,b):return n-(1<<b) if n>>(b-1)&1 else n
def ror(n,k):return ((n>>k)|(n<<(32-k)))&M if k else n
class CPU:
    def __init__(self, image):
        self.img=image
        self.reg=[0]*16
        self.n=self.z=self.c=self.v=0
        self.ram={}
        self.pages=[]
        self.code=[(0xb51000,0xb60000),(0xbb0000,0xc0d000),(0xc14000,0xc17000),(0xc18000,0xc1b000)]
        self.rom=[(0xe40000,0xe60000),(0xea0000,0xeb0000),(0xf4c000,0xf4e000)]
        for a,b in [(0x1121000,0x1129000),(0x112f000,0x1130000),(0xfad000,0xfb2000),(0x11ac000,0x11ad000),(0x11b4000,0x11b5000),(0x11a9000,0x11aa000),(0x11bd000,0x11be000),(0x30000000,0x30004000)]:
            self.pages.append((a,b))
        self.allowed=set();self.writes=[];self.reads=[];self.overrides={};self.hits=[]
        self.pending=[];self.steps=0
    def seed(self,a,v,n=1):
        assert any(lo<=a and a+n<=hi for lo,hi in self.pages),hex(a)
        for i in range(n):self.ram[a+i]=(v>>(8*i))&255
    def read(self,a,n):
        if any(lo<=a and a+n<=hi for lo,hi in self.pages):
            self.reads.append((a,n));return sum(self.ram.get(a+i,0xa5)<<(8*i) for i in range(n))
        if any(lo<=a and a+n<=hi for lo,hi in self.rom+self.code):return int.from_bytes(self.img[a:a+n],'little')
        raise ValueError(f"read outside model {a:x} size {n}")
    def write(self,a,v,n):
        v&=(1<<(n*8))-1
        if not (0x30000000<=a and a+n<=0x30004000):
            if (a,n) not in self.allowed:raise ValueError(f"non-whitelisted write {a:x}/{n}={v:x}")
            self.writes.append((a,n,v))
        self.seed(a,v,n)
    def get(self,i):return self.pc+8 if i==15 else self.reg[i]
    def put(self,i,v):self.reg[i]=v&M
    def shift(self,x,t,k,reg=False):
        if reg and k==0:return x,self.c
        if t==0:return ((x<<k)&M, (x>>(32-k))&1 if 0<k<=32 else (self.c if k==0 else 0))
        if t==1:
            k=k or 32
            return (x>>k,(x>>(k-1))&1 if k<=32 else 0)
        if t==2:
            k=k or 32;return ((sx(x,32)>>k)&M,(x>>(min(k,32)-1))&1)
        if k==0:return ((self.c<<31)|(x>>1),x&1)
        y=ror(x,k%32);return y,y>>31
    def op2(self,w):
        if w>>25&1:
            k=((w>>8)&15)*2;y=ror(w&255,k);return y,y>>31 if k else self.c
        r=self.get(w&15);t=(w>>5)&3
        if w&16:
            if w&128:raise ValueError("not shifter")
            return self.shift(r,t,self.get((w>>8)&15)&255,True)
        return self.shift(r,t,(w>>7)&31)
    def cond(self,q):
        n,z,c,v=self.n,self.z,self.c,self.v
        return [z,not z,c,not c,n,not n,v,not v,c and not z,not c or z,n==v,n!=v,not z and n==v,z or n!=v,True,False][q]
    def step(self):
        p=self.pc=self.reg[15];r=self.reg
        if p&3 or not any(lo<=p and p+4<=hi for lo,hi in self.code):raise ValueError(f"execution outside model {p:x}")
        w=struct.unpack_from("<I",self.img,p)[0];r[15]=p+4
        if w>>28==15:raise ValueError(f"unconditional extension {w:x}")
        if not self.cond(w>>28):return
        if (w&0x0ffffff0)==0x012fff10:
            self.put(15,self.get(w&15));return
        if (w&0x0e000000)==0x0a000000:
            if w>>24&1:r[14]=p+4
            self.put(15,p+8+4*sx(w&0xffffff,24));return
        if (w&0x0fb00000)==0x03000000:
            d=(w>>12)&15;v=((w>>4)&0xf000)|(w&0xfff)
            self.put(d,((r[d]&65535)|(v<<16)) if w>>22&1 else v);return
        # extend byte/halfword (no rotation-add forms).
        if (w&0x0f8f03f0)==0x068f0070:
            typ=(w>>20)&7;x=ror(self.get(w&15),((w>>10)&3)*8)
            if typ not in (2,3,6,7):raise ValueError("extend type")
            bits=8 if typ in (2,6) else 16;v=x&((1<<bits)-1)
            self.put((w>>12)&15,sx(v,bits) if typ<4 else v);return
        if (w&0x0e000000)==0x08000000: # LDM/STM
            P,U,S,W,L=[(w>>k)&1 for k in (24,23,22,21,20)]
            if S:raise ValueError("privileged block transfer")
            b=(w>>16)&15;ls=[i for i in range(16) if w>>i&1];base=self.get(b);n=len(ls)
            addr=base+(4 if P else 0) if U else base-4*n+(0 if P else 4)
            for i in ls:
                if L:self.put(i,self.read(addr,4))
                else:self.write(addr,self.get(i),4)
                addr+=4
            if W:self.put(b,base+(4*n if U else -4*n))
            return
        if (w&0x0c000000)==0x04000000:
            I,P,U,B,W,L=[(w>>k)&1 for k in (25,24,23,22,21,20)]
            if I and w&16:raise ValueError("register shift transfer")
            off=self.shift(self.get(w&15),(w>>5)&3,(w>>7)&31)[0] if I else w&4095
            b=(w>>16)&15;d=(w>>12)&15;base=self.get(b);a=(base+(off if U else -off))&M
            addr=a if P else base;n=1 if B else 4
            if L:self.put(d,self.read(addr,n))
            else:self.write(addr,self.get(d),n)
            if W or not P:self.put(b,a)
            return
        if (w&0x0e000090)==0x00000090:
            kind=(w>>5)&3
            if not kind: # multiply and multiply-accumulate
                if w&0x0fc00000:raise ValueError("multiply variant")
                x=(self.get(w&15)*self.get((w>>8)&15)+(self.get((w>>12)&15) if w>>21&1 else 0))&M
                self.put((w>>16)&15,x)
                if w>>20&1:self.n=x>>31;self.z=int(x==0)
                return
            P,U,I,W,L=[(w>>k)&1 for k in (24,23,22,21,20)]
            off=((w>>4)&0xf0)|(w&15) if I else self.get(w&15)
            b=(w>>16)&15;d=(w>>12)&15;base=self.get(b);a=(base+(off if U else -off))&M
            addr=a if P else base;n=1 if kind==2 else 2
            if L:
                x=self.read(addr,n);self.put(d,sx(x,n*8) if kind!=1 else x)
            elif kind==1:self.write(addr,self.get(d),n)
            else:raise ValueError("doubleword transfer unsupported")
            if W or not P:self.put(b,a)
            return
        if (w&0x0c000000)==0:
            op=(w>>21)&15;S=(w>>20)&1;x=self.get((w>>16)&15);y,carry=self.op2(w)
            if op in (0,8):z=x&y
            elif op in (1,9):z=x^y
            elif op in (2,10,3,4,5,6,7,11):
                if op in (3,7):x,y=y,x
                sub=op in (2,3,6,7,10)
                extra=(1-self.c) if op in (6,7) else self.c if op==5 else 0
                a=x-y-extra if sub else x+y+extra
                z=a&M
                if S:
                    carry=int(a>=0) if sub else int(a>M)
                    signed=sx(x,32)-sx(y,32)-extra if sub else sx(x,32)+sx(y,32)+extra
                    self.v=int(not -(1<<31)<=signed<(1<<31))
            elif op==12:z=x|y
            elif op==13:z=y
            elif op==14:z=x&~y
            elif op==15:z=~y
            else:raise ValueError("data processing op")
            z&=M
            if op not in (8,9,10,11):self.put((w>>12)&15,z)
            elif not S:raise ValueError("misc opcode in data processing")
            if S:self.n=z>>31;self.z=int(z==0);self.c=carry
            return
        raise ValueError(f"unsupported word {w:08x}")
    def run(self,entry,args,allowed,overrides=None,resolver=None):
        self.reg=[0]*16;self.reg[:len(args)]=[x&M for x in args]
        self.reg[13]=0x30004000;self.reg[14]=0x40000000;self.reg[15]=entry
        self.n=self.z=self.c=self.v=0;self.allowed=set(allowed);self.writes=[];self.reads=[];self.hits=[]
        self.overrides=overrides or {};self.pending=[]
        for _ in range(30000):
            p=self.reg[15]
            if p==0x40000000:
                assert self.reg[13]==0x30004000 and not self.pending
                return self.reg[0]
            if self.pending and p==self.pending[-1][0]:
                ret,prop,expected=self.pending.pop();old=self.reg[0]
                if resolver is not None:expected=resolver(ret-4,prop,old)
                self.hits.append((ret,prop,old,expected));self.reg[0]=expected
            if p==0xb510b8 and self.reg[0] in self.overrides and self.reg[1]==0:
                self.pending.append((self.reg[14],self.reg[0],self.overrides[self.reg[0]]))
            try:self.step()
            except Exception as ex:raise ValueError(f"PC {p:08x} word {self.img[p:p+4].hex()}: {ex}") from ex
        raise ValueError("instruction limit")
