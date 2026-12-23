#!/usr/bin/env python3
"""Lead host composition: actual owner pack + native font raster + native bank0
LOAD/setter/STORE + native colour PREFIX, under an EXPLICIT host input/layout
fixture. Two emulator contexts; no physical Fn3, framebuffer, full refresh,
resident placement, SD/firmware output, flash, or camera claim.

This is executable integration evidence, not a native menu implementation.
Run from lead/native-effective-route-lab with its existing audit modules.
"""
import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

from audit_recipes import addr, sha, STOCK_SHA, SHADOW, ROUTES
from audit_active_recipe_path import load_intents, PACK_SHA, GETTER
from audit_bank0_staging import setup, load, store, set_one, area, BODY, BODY_LEN, BACKING
from test_stock_order import run_prefix
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lead-native"))
from diagnose_raster_entry import (prepare, call, SP, SENT, BUF, TEXT, DESC,
                                   DST, LATIN_SHA)
from unicorn import UC_HOOK_MEM_WRITE, UC_HOOK_MEM_INVALID
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_SP

W, H, ROW_H, VISIBLE, X, Y = 720, 480, 44, 9, 120, 56
BG_WORD = 0x000000ff
SHA = lambda b: hashlib.sha256(b).hexdigest()

class NativeFont:
    """Actual native text raster to HOST buffer; grayscale channel is from
    the accepted native raster contract. No fabricated glyph rendering."""
    def __init__(self, raw, dat):
        latin = bytes(x ^ 0xff for x in dat[0x273025C:0x277025C])
        assert SHA(latin) == LATIN_SHA
        self.uc, self.handle, _, _ = prepare(raw, latin)
        self.cache = {}
        self.events = None
        self.invalid = []
        self.uc.hook_add(UC_HOOK_MEM_WRITE, self._write)
        self.uc.hook_add(UC_HOOK_MEM_INVALID, self._invalid)
    def _write(self, uc, access, a, size, value, _):
        if self.events is not None:
            self.events.append((uc.reg_read(UC_ARM_REG_PC),a,size))
    def _invalid(self, uc, access, a, size, value, _):
        self.invalid.append({"pc":hex(uc.reg_read(UC_ARM_REG_PC)),
                             "addr":hex(a),"size":size,"access":access})
        return False
    def text(self, label):
        if label in self.cache:
            return self.cache[label]
        u = self.uc
        b = label.encode("ascii")
        assert 0 < len(b) <= 64
        u.mem_write(BUF,b+b"\0")
        u.mem_write(TEXT,b"\xee"*256)
        assert call(u,0x25D50D4,[BUF,TEXT],limit=10000)==len(b)
        units=struct.unpack("<%dH"%(len(b)+1),u.mem_read(TEXT,2*(len(b)+1)))
        assert units==tuple(c+0xe100 for c in b)+(0,)
        colors=BUF+0x600
        u.mem_write(colors,struct.pack("<3I",0xffffffff,0xff000000,0xff00ff00))
        msp=SP-0x40; out=BUF+0x400
        u.mem_write(out,b"\xee"*16)
        u.mem_write(msp,struct.pack("<9I",0,0,0,colors,colors+4,colors+8,
                                    out,out+2,out+4))
        assert call(u,0x25D5228,[0,TEXT,36,36],msp,2_000_000)==1
        _,w,h=struct.unpack("<3H",u.mem_read(out,6))
        assert (w,h)==(20*len(b),36)
        cap=4*w*h
        u.mem_write(TEXT,struct.pack("<%dH"%len(units),*units))
        assert cap<=0x1e000
        u.mem_write(DST-64,b"\xa5"*64)
        u.mem_write(DST,b"\xee"*cap)
        u.mem_write(DST+cap,b"\xa5"*64)
        u.mem_write(DESC,struct.pack("<4I",cap,DST,0,0))
        self.events=[]
        try:
            ret=call(u,0x25DB90C,[TEXT,DESC,0],limit=5_000_000)
        finally:
            events=self.events; self.events=None
        pix=bytes(u.mem_read(DST,cap))
        guard_ok=(bytes(u.mem_read(DST-64,64))==b"\xa5"*64 and
                  bytes(u.mem_read(DST+cap,64))==b"\xa5"*64)
        assert ret==1 and guard_ok and not self.invalid
        coverage=bytearray(cap); sites={}; output_events=0
        for pc,a,n in events:
            end=a+n
            if DST<=a and end<=DST+cap:
                coverage[a-DST:end-DST]=b"\x01"*n
                output_events+=1
            else:
                # Full range overlap, not just start address.
                assert end<=DST-64 or a>=DST+cap+64, (hex(pc),hex(a),n)
                key=(pc,n)
                z=sites.setdefault(key,[0,a,end])
                z[0]+=1;z[1]=min(z[1],a);z[2]=max(z[2],end)
        assert all(coverage), label
        words=struct.unpack("<%dI"%(w*h),pix)
        glyphs=sum(v!=BG_WORD for v in words)
        assert 0<glyphs<w*h and len(set(words))>1, label
        result={"name":label,"wh":[w,h],"sha256":SHA(pix),
                "glyph_words":glyphs,"output_events":output_events,
                "all_output_bytes_written":True,"guard_ok":guard_ok,
                "return":ret,"sentinel":u.reg_read(UC_ARM_REG_PC)==SENT,
                "balanced_sp":u.reg_read(UC_ARM_REG_SP)==SP,
                "other_write_sites":[{"pc":hex(pc),"size":n,"count":q[0],
                   "min_addr":hex(q[1]),"max_end":hex(q[2])}
                   for (pc,n),q in sorted(sites.items())],
                "gray":pix[1::4]}
        self.cache[label]=result
        return result

class BankPrefix:
    """Actual native data slices and prefix from existing lead audit,
    NOT whole wrapper/refresh or proof of device ownership."""
    def __init__(self, raw, props, intents):
        self.raw=raw; self.props=props; self.intents=intents
        baseline={p:9 if 0x1f3<=p<=0x1fe or 0x200<=p<=0x20b else 0 for p in props}
        baseline.update({0x1af:10,0x1d7:14,0x1d8:7})
        baseline.update(intents[0])
        self.cpu=setup(raw,baseline)
        self.tail=area(self.cpu,BACKING+BODY_LEN,0x1666-BODY_LEN)
        self.offsets=sorted({r[1] for r in ROUTES.values()}|set(range(0x40,0x48)))
        run_prefix(self.cpu,{})
        assert self.values()==baseline
    def values(self):
        return {p:self.cpu.run(GETTER,[p,0],[]) for p in self.props}
    def body(self):
        return area(self.cpu,BACKING,BODY_LEN)
    def shadow(self):
        return bytes(self.cpu.read(SHADOW+x,1) for x in self.offsets)
    def snapshot(self):
        return (self.values(),self.body(),self.shadow())
    def apply(self, target, entry_body):
        c=self.cpu
        before=self.values()
        changed=[]
        expected=bytearray(self.body())
        for p,v in target.items():
            if before[p]==v:
                continue
            load(c);assert area(c,BODY,BODY_LEN)==bytes(expected)
            set_one(c,p,v);expected[addr(p)-BODY]=v
            assert area(c,BODY,BODY_LEN)==bytes(expected)
            store(c);assert self.body()==bytes(expected)
            changed.append({"prop":hex(p),"from":before[p],"to":v})
        load(c)
        assert self.values()==target
        assert area(c,BACKING+BODY_LEN,len(self.tail))==self.tail
        # Check unrelated backing body: target is entry-snapshot + recipe intent.
        oracle=bytearray(entry_body)
        for p,v in target.items():
            oracle[addr(p)-BODY]=v
        assert self.body()==bytes(oracle)
        run_prefix(c,{})
        ref=setup(self.raw,target);run_prefix(ref,{})
        ref_shadow=bytes(ref.read(SHADOW+x,1) for x in self.offsets)
        assert self.shadow()==ref_shadow
        return {"readback":{hex(k):v for k,v in sorted(target.items())},
                "native_transactions":changed,
                "body_sha256":sha(self.body()),"shadow_sha256":sha(self.shadow()),
                "prefix_reference_match":True,
                "prefix_stop":"0x14B8B34","unrelated_backing_unchanged":True}

def compose(font,names,index):
    """Explicit host fixture, not stock viewport/compositor.
    Only nine visible rows; 44-pixel pitch avoids overlap of 36-pixel glyphs."""
    frame=bytearray(W*H)
    top=min(max(index-VISIBLE+1,0),len(names)-VISIBLE)
    def blit(text,x,y):
        g=font.text(text);w,h=g["wh"]
        assert x+w<=W and y+h<=H
        for yy in range(h):
            frame[(y+yy)*W+x:(y+yy)*W+x+w]=g["gray"][yy*w:(yy+1)*w]
        return g
    blit("Recipe Library",X,12)
    rows=[]
    for j in range(top,top+VISIBLE):
        y=Y+(j-top)*ROW_H
        assert y+ROW_H<=H
        # Highlight border is HOST UI fixture, not native UI output.
        if j==index:
            frame[(y+1)*W+X-12:(y+ROW_H-1)*W+X-12:W]=bytes([180])*(ROW_H-2)
        g=blit(names[j],X,y+4)
        assert g["wh"][1]+8<=ROW_H
        rows.append({"id":j+1,"name":names[j],"selected":j==index,
                     "rect":[X,y+4,*g["wh"]],"native_bitmap_sha256":g["sha256"]})
    assert sum(x["selected"] for x in rows)==1 and len(rows)==VISIBLE
    return {"top":top,"selected_id":index+1,"rows":rows,
            "host_frame_sha256":SHA(frame)}

class HostLibrary:
    """Host input fixture only; never claim a native menu ID or physical key."""
    def __init__(self, names, bank, font):
        self.names=names;self.bank=bank;self.font=font
        self.opened=False;self.committed=None;self.index=None
        self.trace=[]
    def event(self, event):
        if event=="FN3_HOST_FIXTURE":
            assert not self.opened
            self.entry=self.bank.snapshot();self.opened=True
            return self.select(0 if self.committed is None else self.committed,"OPEN")
        if event=="NON_FN3_STOCK_FIXTURE":
            return {"handled":False,"unchanged":True}
        assert self.opened
        if event in ("DOWN","UP"):
            return self.select((self.index+(1 if event=="DOWN" else -1))%50,event)
        if event=="OK":
            self.committed=self.index;self.opened=False
            e={"event":"OK","id":self.committed+1,
               "body_sha256":sha(self.bank.body()),"shadow_sha256":sha(self.bank.shadow())}
        elif event=="BACK":
            values,body,shadow=self.entry
            r=self.bank.apply(values,body)
            assert self.bank.snapshot()==self.entry
            self.opened=False
            e={"event":"BACK","restored":True,"native":r}
        else:
            raise ValueError(event)
        self.trace.append(e);return e
    def select(self,index,event):
        if not self.opened or type(index)!=int or not 0<=index<50:
            raise ValueError("invalid index")
        values,body,_=self.entry
        target=values|self.bank.intents[index]
        native=self.bank.apply(target,body)
        self.index=index
        frame=compose(self.font,self.names,index)
        assert frame["selected_id"]==index+1
        e={"event":event,"id":index+1,"native":native,"frame":frame}
        self.trace.append(e);return e

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("image","dat","pack","src","out"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    raw=a.image.read_bytes();pack=a.pack.read_bytes();dat=a.dat.read_bytes()
    assert sha(raw)==STOCK_SHA and sha(pack)==PACK_SHA
    props,intents=load_intents(pack,a.src)
    records=[pack[16+96*i:16+96*(i+1)] for i in range(50)]
    assert [r[0] for r in records]==list(range(1,51))
    names=[r[15:15+r[14]].decode("ascii") for r in records]
    assert len(set(names))==50
    bank=BankPrefix(raw,props,intents);font=NativeFont(raw,dat)
    lib=HostLibrary(names,bank,font)
    before=bank.snapshot();assert lib.event("NON_FN3_STOCK_FIXTURE")["handled"] is False
    assert bank.snapshot()==before
    lib.event("FN3_HOST_FIXTURE")
    for _ in range(49):lib.event("DOWN")
    assert [e["id"] for e in lib.trace]==list(range(1,51))
    lib.event("DOWN");assert lib.index==0
    lib.event("UP");assert lib.index==49
    before_bad=bank.snapshot()
    try:lib.select(50,"INVALID")
    except ValueError:pass
    else:raise AssertionError("invalid selection accepted")
    assert bank.snapshot()==before_bad
    committed=bank.snapshot();lib.event("OK")
    assert lib.committed==49 and not lib.opened and bank.snapshot()==committed
    lib.event("FN3_HOST_FIXTURE");lib.event("DOWN");lib.event("DOWN")
    assert bank.snapshot()!=committed
    lib.event("BACK")
    assert not lib.opened and bank.snapshot()==committed
    seen={r["id"] for e in lib.trace if "frame" in e for r in e["frame"]["rows"]}
    assert seen==set(range(1,51))
    assert set(names).issubset(font.cache)
    report={
        "verdict":"HOST_PICKER_COMPOSITION_NATIVE_PREFIX_PASS",
        "scope":"HOST input/layout; native bank0 data slices + native prefix + native raster into host surface; not physical Fn3 or actual framebuffer",
        "hashes":{"image":sha(raw),"pack":sha(pack),"dat":sha(dat)},
        "recipe_names":names,"selected_50":True,"visible_50":True,
        "ok_retained_id":50,"back_restored_committed":True,
        "invalid_rejected":True,"non_fn3_fixture_unchanged":True,
        "host_viewport":{"width":W,"height":H,"rows":VISIBLE,"row_height":ROW_H},
        "font_bitmaps":[{k:v for k,v in x.items() if k!="gray"} for x in font.cache.values()],
        "trace":lib.trace,"full_refresh":"NOT_EXECUTED_IN_THIS_COMPOSITION",
        "physical_key":"UNKNOWN","framebuffer":"UNKNOWN","actual_menu_identity":"UNBOUND",
        "ram_ownership":"UNKNOWN","camera":"NOT_RUN"
    }
    a.out.write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")
    print(json.dumps({k:v for k,v in report.items() if k not in ("trace","font_bitmaps","recipe_names")},indent=2))

if __name__=="__main__":main()
