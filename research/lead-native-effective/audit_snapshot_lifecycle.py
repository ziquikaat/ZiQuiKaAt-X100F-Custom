"""Offline stock snapshot lifecycle audit. No firmware output or device I/O.
Only executes known A32 routes on synthetic, explicitly whitelisted RAM.
Never executes the restore backend; stops at its entry.
"""
import argparse
import hashlib
import json
import struct
from pathlib import Path
from audit_recipes import CPU, read_stock, seed, SHADOW, ROUTES, ERR
from arm_subset import sx

# The two original memcpy routines contain these four post-index doubleword
# transfers. Model only these exact words at these exact PCs, as two word
# reads/writes; reject everything else through the existing strict runner.
class CopyCPU(CPU):
    DOUBLE = {
        0xcce444: (0xe0c520d8, 5, True),
        0xcce448: (0xe0c420f8, 4, False),
        0x59474: (0xe0c620d8, 6, True),
        0x59478: (0xe0c520f8, 5, False),
    }
    def step(self):
        p = self.reg[15]
        if p not in self.DOUBLE:
            return super().step()
        word, base, load = self.DOUBLE[p]
        assert any(a <= p and p+4 <= z for a,z in self.code)
        assert struct.unpack_from("<I",self.img,p)[0] == word
        addr = self.reg[base]
        assert addr % 8 == 0
        if load:
            self.reg[2],self.reg[3] = self.read(addr,4),self.read(addr+4,4)
        else:
            self.write(addr,self.reg[2],4); self.write(addr+4,self.reg[3],4)
        self.reg[base] = (addr + 8) & 0xffffffff
        self.reg[15] = p+4

ACTIVE=0x1122e2c
SNAPSHOTS=(
    (SHADOW,0x112fa84,0x524),
    (ACTIVE,0x1124554,0x1728),
    (0x1125c7c,0x1125c98,0x1c),
    (0x11a9574,0x11a9670,0xfc),
)
STATE=0x119d998
FILM=SHADOW+0x57
FILM_STORE=ACTIVE+0x122
BACKEND=0xbb639c

def allowed_span(a,n):
    return {(a+i,k) for k in (1,2,4) for i in range(n-k+1)}

def area(c,a,n):
    return bytes(c.read(a+i,1) for i in range(n))

def audit(b):
    c=CopyCPU(b)
    c.code += [(0xc03510,0xc03704),(0xcce3c0,0xcce600),(0x593e0,0x59600)]
    # Disable diagnostics in this isolated model, not in the camera.
    for a in (STATE+0xf48e,0x11b3cb8+0x1d,STATE+0xf48d,STATE+0xea49,STATE+0xea4a):
        if not any(x<=a<y for x,y in c.pages):
            c.pages.append((a&~4095,(a&~4095)+4096))
        c.seed(a,0)
    for idx,(src,dst,n) in enumerate(SNAPSHOTS):
        for i in range(n):
            c.seed(src+i,(i+13+idx*37)%251)
            c.seed(dst+i,(i+5+idx*37)%251)
    seed(c,0x24,{0x1d6:0,0x1d7:14,0x1d8:7})
    # Actual stock Film route, with existing host-only effective getter model.
    def film(effective=None):
        c.run(ROUTES[0x1d6][0],[0x24],
              [(ERR,1),(FILM,1)],{} if effective is None else {0x1d6:effective})
        return c.read(FILM,1)
    assert film() == 0 and c.read(FILM_STORE,1)==0
    assert film(14) == 14 and c.read(FILM_STORE,1)==0
    source_before=[area(c,a,n) for a,_,n in SNAPSHOTS]
    capture_allowed={(STATE+0xea4a,1)}
    for _,a,n in SNAPSHOTS:
        capture_allowed |= allowed_span(a,n)
    # Full native snapshot routine after 14B8AC0 on two known callers.
    c.run(0xc036c0,[0],capture_allowed)
    assert [area(c,a,n) for a,_,n in SNAPSHOTS]==source_before
    assert [area(c,d,n) for _,d,n in SNAPSHOTS]==source_before
    capture_writes=len(c.writes)
    assert c.read(0x112fa84+0x57,1)==14
    assert c.read(0x1124554+0x122,1)==0
    # Reload native Film route with no effective substitution.
    assert film()==0 and c.read(FILM_STORE,1)==0
    # Replay ONLY the proven stock shadow-restore routine. Counterexample:
    # if restore follows disable/re-evaluation, it restores earlier overlay.
    c.run(0xc03650,[1],allowed_span(SHADOW,0x524)|{(STATE+0xea49,1)})
    assert area(c,SHADOW,0x524)==source_before[0]
    assert c.read(FILM,1)==14 and c.read(FILM_STORE,1)==0
    assert area(c,ACTIVE,0x1728)==source_before[1]
    # Separate restore experiment. Change one synthetic active byte, then
    # execute the full restore only as far as the known backend ENTRY.
    # Verifies positive reachability of the backend without executing it.
    c.seed(FILM_STORE,13)
    c.reg=[0]*16; c.reg[0]=1; c.reg[13]=0x30004000
    c.reg[14]=0x40000000; c.reg[15]=0xc036c0
    c.n=c.z=c.c=c.v=0; c.writes=[]; c.reads=[]; c.pending=[]
    c.allowed=allowed_span(SHADOW,0x524)|allowed_span(ACTIVE,0x1728)|{(STATE+0xea49,1)}
    for _ in range(30000):
        pc=c.reg[15]
        if pc==BACKEND:
            assert c.reg[0]==ACTIVE+0x10
            assert c.reg[14]==0xbb6614
            assert area(c,ACTIVE,0x1728)==source_before[1]
            assert c.read(FILM_STORE,1)==0
            break
        assert pc not in (0x40000000,0xcd42f0,0xcd431c,0xcc59ac,0xcc5310)
        c.step()
    else:
        raise AssertionError("backend boundary not reached")
    # Aligned BL-encoding inventory, not a proven function/call-graph census.
    sites=[]
    for i,(w,) in enumerate(struct.iter_unpack("<I",b)):
        p=i*4
        if w&0x0f000000==0x0b000000 and p+8+4*sx(w&0xffffff,24)==0xc036c0:
            prev=struct.unpack_from("<I",b,p-4)[0]
            sites.append((p,prev))
    capture=[p for p,w in sites if w==0xe3a00000]
    restore=[p for p,w in sites if w==0xe3a00001]
    other=[p for p,w in sites if w not in (0xe3a00000,0xe3a00001)]
    assert (len(capture),len(restore),len(other))==(24,6,1)
    assert restore==[0x14628e4,0x14c9394,0x14c93cc,0x14c9408,0x14c958c,0x14c95b0]
    print(json.dumps({
      "stock_sha":hashlib.sha256(b).hexdigest(),
      "capture_entry":"0xc036c0(0)",
      "capture_copied": [{"src":hex(a),"dst":hex(d),"length":n} for a,d,n in SNAPSHOTS],
      "capture_nonstack_writes":capture_writes,
      "capture_sources_unchanged":True,
      "film_shadow_sequence_stock_overlay_disable_native_restore":[0,14,0,14],
      "film_active_unchanged_during_overlay_and_shadow_restore":True,
      "aligned_snapshot_bl_candidates":{"capture_literal":len(capture),
         "restore_literal":[hex(x) for x in restore],"other":[hex(x) for x in other]},
      "restore_backend_entry":hex(BACKEND),
      "restore_backend_executed":False,
      "runtime_reachability_after_picker_disable":"UNKNOWN",
      "physical_NVRAM":"UNKNOWN",
      "camera":"NOT_RUN"
    },indent=2))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--image",type=Path,required=True)
    audit(read_stock(p.parse_args().image))
