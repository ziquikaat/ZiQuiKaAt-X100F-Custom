"""Offline native font/metric test. Requires Unicorn. No firmware generation."""
import argparse, hashlib, json, struct
from pathlib import Path
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_MEM_INVALID, UC_HOOK_MEM_WRITE
from unicorn.arm_const import (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,
    UC_ARM_REG_R3,UC_ARM_REG_SP,UC_ARM_REG_LR,UC_ARM_REG_PC,UC_ARM_REG_R11)

def sha(b):return hashlib.sha256(b).hexdigest()
def u32(x):return struct.pack('<I',x)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('image','dat','names','out'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();b=a.image.read_bytes();d=a.dat.read_bytes();names_raw=a.names.read_bytes();assert sha(names_raw)=='b612f63867b3a0e33a2a70c1a3f3d093260254c5ce20b5393e8626ee71da3788';names=json.loads(names_raw)
    assert sha(b)=='bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358'
    assert sha(d)=='c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89'
    assert names['recipe_json_sha']=='491afaaa317a4b9c2482f0dec9bef5423c9964acf5f259635f127e97ff6f785f'
    entries=names['owner_names'];assert [r['id'] for r in entries]==list(range(1,51))
    assert all(r['name'].isascii() and 0<len(r['name'])<=64 for r in entries)
    invert=bytes(x^255 for x in range(256))
    latin=d[0x273025c:0x277025c].translate(invert)
    assert sha(latin)=='66e609053533fb297898fbcc85214cc789fbc07d40da2fd3cfeac75b466ca60b'
    lang=d[0x191025c:0x195025c].translate(invert)
    uc=Uc(UC_ARCH_ARM,UC_MODE_ARM)
    for base,size in ((0,0x3000000),(0x31fe000,0x100000),(0x30000000,0x10000)):
        uc.mem_map(base,size)
    uc.mem_write(0,b)
    uc.mem_write(0x790000,latin);uc.mem_write(0x630000,lang)
    uc.mem_write(0x1081a48,b'\x05')
    def read32(p):return int.from_bytes(uc.mem_read(p,4),'little')
    regs=(UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3)
    def context():
        return {name:hex(uc.reg_read(reg)) for name,reg in zip(
            ('r0','r1','r2','r3','sp','lr','pc','r11'),regs+(UC_ARM_REG_SP,UC_ARM_REG_LR,UC_ARM_REG_PC,UC_ARM_REG_R11))}
    stage='init';faults=[];writes={};unexpected={};protected_hits=[]
    expected=((0x31fe000,0x32fe000),(0x30000000,0x30010000),(0x20ba000,0x20bd000),(0x28af000,0x28b0000))
    protected=((0x1122000,0x1129000),(0xfad000,0xfae000),(0x11af494,0x11b0b0c))
    def invalid(_uc,access,address,size,value,_):
        faults.append(dict(stage=stage,access=access,address=hex(address),size=size,registers=context()))
        return False
    def write(_uc,access,address,size,value,_):
        writes[stage]=writes.get(stage,0)+1
        if not any(lo<=address and address+size<=hi for lo,hi in expected):
            k=(stage,address,uc.reg_read(UC_ARM_REG_PC),size)
            unexpected[k]=unexpected.get(k,0)+1
        if any(address<hi and address+size>lo for lo,hi in protected):
            protected_hits.append(dict(stage=stage,address=hex(address),size=size,registers=context()))
            uc.emu_stop()
    uc.hook_add(UC_HOOK_MEM_INVALID,invalid);uc.hook_add(UC_HOOK_MEM_WRITE,write)
    sp=0x3000f000;stop=0x40000000
    def call(pc,args,stack=(),limit=5000000):
        for r,v in zip(regs,list(args)+[0]*(4-len(args))):uc.reg_write(r,v)
        uc.reg_write(UC_ARM_REG_SP,sp);uc.reg_write(UC_ARM_REG_LR,stop)
        if stack:uc.mem_write(sp,struct.pack('<'+'I'*len(stack),*stack))
        uc.emu_start(pc,stop,count=limit)
        assert uc.reg_read(UC_ARM_REG_PC)==stop,('did not return',context())
        assert uc.reg_read(UC_ARM_REG_SP)==sp,('unbalanced stack',context())
        return uc.reg_read(UC_ARM_REG_R0)
    report=dict(stock_sha=sha(b),dat_sha=sha(d),latin_sha=sha(latin),language_sha=sha(lang),
        recipe_json_sha=names['recipe_json_sha'],scope='offline native width/height; explicit loaded resource fixture; not raster or picker integration',
        style=dict(type=1,width=36,height=36,style=0),results=[],controls={})
    try:
        # Stop before BX LR; execute exactly CPACR and FPEXC setup.
        uc.reg_write(UC_ARM_REG_SP,sp)
        uc.emu_start(0x58ccc,0x58ce8,count=10)
        assert uc.reg_read(UC_ARM_REG_PC)==0x58ce8
        uc.emu_start(0x59228,0x59230,count=2)
        assert uc.reg_read(UC_ARM_REG_PC)==0x59230
        assert call(0x25dbb9c,[5])==1
        handle=read32(0x20bacc4);assert 0x31fe000<=handle<0x32fe000
        report['handle']=hex(handle)
        uc.mem_write(0x28af4a0,u32(0x634f84));uc.mem_write(0x20bbf5c,u32(0))
        src,out,w,h=0x30001000,0x30002000,0x30003000,0x30003004
        def encode(name):
            raw=name.encode('ascii')+b'\0';uc.mem_write(src,raw);uc.mem_write(out,b'\xa5'*132)
            assert call(0x25d50d4,[src,out])==len(name)
            got=struct.unpack('<'+'H'*(len(name)+1),uc.mem_read(out,2*(len(name)+1)))
            assert got==tuple((ord(ch)-0x1f00)&0xffff for ch in name)+(0,)
            return got
        def measure(ptr):
            uc.mem_write(w,b'\xa5\xa5');uc.mem_write(h,b'\xa5\xa5')
            r=call(0x25d5228,[1,ptr,36,36],[0,0,0,0,0,0,0,w,h])
            result=dict(return_value=r,width=int.from_bytes(uc.mem_read(w,2),'little'),height=int.from_bytes(uc.mem_read(h,2),'little'))
            assert r==1 and result['width']!=0xa5a5 and result['height']!=0xa5a5,result
            return result
        stage='controls'
        # Resource-oracle versus caller-provided raw stock string.
        actual=call(0x25dab10,[0x47e,0]);assert 0x630000<=actual<0x670000
        codes=encode('CLASSIC CHROME')
        assert bytes(uc.mem_read(actual,2*len(codes)))==bytes(uc.mem_read(out,2*len(codes)))
        r=measure(actual);s=measure(out);assert r==s
        report['controls']['stock_resource_and_raw']=r
        for name in ('','A','AAAA'):
            encode(name);report['controls'][name]=measure(out)
        z,s,l=[report['controls'][k] for k in ('','A','AAAA')]
        assert z['width']==0 and 0<s['width']<l['width'] and s['height']>0
        for r in entries:
            stage='recipe_'+str(r['id']);codes=encode(r['name']);m=measure(out)
            assert m['width']>0 and m['height']>0
            report['results'].append(dict(id=r['id'],name=r['name'],code_units=list(codes),**m))
        stage='repeat_control';encode('CLASSIC CHROME');assert measure(out)==report['controls']['stock_resource_and_raw']
        report['verdict']='METRICS_EXECUTED_50' if not unexpected and not protected_hits else 'METRICS_EXECUTED_50_WRITE_SCOPE_REVIEW'
    except Exception as e:
        report['verdict']='BLOCKED';report['error']=repr(e);report['registers']=context()
    finally:
        report['stage']=stage;report['writes']=writes
        report['unexpected_writes']=[dict(stage=k[0],address=hex(k[1]),pc=hex(k[2]),size=k[3],count=v) for k,v in unexpected.items()]
        report['protected_hits']=protected_hits;report['invalid_accesses']=faults
        a.out.write_text(json.dumps(report,indent=2)+'\n')
        print(report['verdict'],len(report['results']),stage)
    if report['verdict']!='METRICS_EXECUTED_50':raise SystemExit(1)
if __name__=='__main__':main()
