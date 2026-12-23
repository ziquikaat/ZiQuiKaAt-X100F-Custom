#!/usr/bin/env python3
"""Lead-owned read-only A32 menu-boundary evidence probe. No execution/patch."""
import argparse, array, hashlib, json, sys
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument("--image",type=Path,default=Path.home()/"workspace/private-inputs/fujios-fj062-owner-full/sd/ffboot.bin")
p.add_argument("--out",type=Path,default=Path("native-menu-probe-evidence"))
a=p.parse_args()
raw=a.image.read_bytes()
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(raw)=="bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358"
assert len(raw)%4==0
w=array.array("I");w.frombytes(raw)
assert w.itemsize==4
if sys.byteorder!="little":w.byteswap()
# Previously documented anchors; candidates, not function-boundary assertions.
code=[0x13D5630,0x1477D28,0x14AD610,0x14A93C4,0xB51848,0xB520FC,
      0xB52148,0x13660C0,0x1366200,0x1366418,0x136653C,0x13637A0,
      0x2318930,0x22FCEEC,0x22FAE9C]
data=[0x11156EC,0x11A8E84,0x188E15C,0x188E1BC,0xE8EBFC,0xE85E94]
refs={k:[] for k in code+data}
def add(k,pc,kind,word,extra=None):
    e=[kind,hex(pc),hex(word)]
    if extra is not None:e.append(hex(extra))
    refs[k].append(e)
for i,v in enumerate(w):
    pc=i*4
    if v in refs:add(v,pc,"raw-pointer",v)
    if v&1 and v-1 in refs:add(v-1,pc,"raw-pointer+1",v)
    # A32 immediate B/BL (conditional included; excludes BLX-immediate).
    if (v>>28)!=15 and (v&0x0e000000)==0x0a000000:
        off=v&0xffffff
        if off&0x800000:off-=0x1000000
        dest=pc+8+4*off
        if dest in refs:add(dest,pc,"BL" if v&0x01000000 else "B",v)
    # A32 LDR rt,[pc,+/-imm12], pre-index, word, no writeback.
    if (v>>28)!=15 and (v&0x0f7f0000)==0x051f0000:
        lit=pc+8+(v&0xfff)*(1 if v&0x800000 else -1)
        if 0<=lit<=len(raw)-4 and lit%4==0:
            val=w[lit//4]
            if val in refs:add(val,pc,"LDR-literal",v,lit)
def enc(x):return json.dumps(x,separators=(",",":"),sort_keys=True).encode()
def win(label,start,end):
    start=max(0,start&~3);end=min(len(raw),(end+3)&~3)
    b=raw[start:end]
    return {"kind":"window","label":label,"start":hex(start),"end_exclusive":hex(end),
            "sha256":sha(b),"hex":b.hex()}
items=[]
for target,rows in refs.items():
    for row in rows:items.append({"kind":"xref","target":hex(target),"e":row})
# Capture menu lifecycle block and native Fn3 continuation verbatim as opcode evidence.
items.extend([win("candidate1 predecessor+continuation",0x13D55E8,0x13D56C0),
 win("menu lifecycle/navigation block",0x1366000,0x13666A0)])
for k in code:items.append(win("code-anchor",k-32,k+96))
for k in data:items.append(win("data-anchor",k-16,k+64))
# Windows for the nearest callers, prioritized to input/nav/selection/render boundaries.
# All refs retained above; window cap explicit to keep transport bounded.
selected=[0xB52148,0x1366200,0x1366418,0x136653C,0x2318930]
seen=set()
for k in selected:
    sites=[int(e[1],16) for e in refs[k] if e[0] in ("B","BL","LDR-literal")]
    for pc in sites[:24]:
        if pc not in seen:
            seen.add(pc);items.append(win("caller-of-"+hex(k),pc-64,pc+64))
a.out.mkdir(parents=True,exist_ok=False)
parts=[];group=[]
def flush():
    if not group:return
    b=enc(group);assert len(b)<6000
    name=f"part-{len(parts):03d}.json";(a.out/name).write_bytes(b)
    parts.append({"file":name,"sha256":sha(b),"records":len(group)})
    group.clear()
for e in items:
    if group and len(enc(group+[e]))>=5800:flush()
    group.append(e)
flush()
manifest={"scope":"static A32/pointer heuristic only; no execution or native integration claim",
  "image_sha256":sha(raw),"source_sha256":sha(Path(__file__).read_bytes()),
  "xref_counts":{hex(k):len(v) for k,v in refs.items()},
  "caller_window_cap_per_target":24,"parts":parts,"record_count":len(items)}
(a.out/"summary.json").write_bytes(enc(manifest))
print(json.dumps({"records":len(items),"parts":len(parts),"out":str(a.out)}))
