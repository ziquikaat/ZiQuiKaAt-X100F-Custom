#!/usr/bin/env python3
"""Transport exact evidence bytes, not a rewritten PASS summary."""
import argparse,base64,gzip,hashlib,json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument("input",type=Path);p.add_argument("output",type=Path);a=p.parse_args()
a.output.mkdir(parents=True,exist_ok=False)
h=lambda b:hashlib.sha256(b).hexdigest()
summary=(a.input/"summary.json").read_bytes()
d=json.loads(summary)
files={"summary.json":summary}
for x in d["parts"]:
 n=x["file"];assert Path(n).name==n and n not in files
 b=(a.input/n).read_bytes()
 assert h(b)==x["sha256"] and len(b)==x["bytes"],n
 files[n]=b
raw=json.dumps({k:base64.b64encode(v).decode("ascii") for k,v in files.items()},sort_keys=True,separators=(",",":")).encode()
packed=gzip.compress(raw,mtime=0);wire=base64.b64encode(packed);chunks=[]
for i,off in enumerate(range(0,len(wire),6000)):
 n=f"part-{i:03d}.txt";b=wire[off:off+6000];(a.output/n).write_bytes(b);chunks.append(dict(file=n,bytes=len(b),sha256=h(b)))
rebuilt=gzip.decompress(base64.b64decode(b"".join((a.output/x["file"]).read_bytes() for x in chunks)))
assert rebuilt==raw and {k:base64.b64decode(v) for k,v in json.loads(rebuilt).items()}==files
manifest=dict(format="gzip+base64 of JSON filename to base64 exact original contents",original_summary_sha256=h(summary),original_count=len(files),raw_sha256=h(raw),gzip_sha256=h(packed),wire_sha256=h(wire),chunks=chunks)
(a.output/"manifest.json").write_bytes(json.dumps(manifest,sort_keys=True,separators=(",",":")).encode());print(json.dumps(manifest))
