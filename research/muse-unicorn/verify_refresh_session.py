#!/usr/bin/env python3
"""Host session integration of the supplied full refresh CPU, using the
already accepted frame trace as a labeled HOST fixture (not rerasterizing).
No firmware output, no SD/hardware, no physical Fn3 or stock framebuffer."""
import argparse, hashlib, importlib.util, json, sys
from pathlib import Path

def sha(b): return hashlib.sha256(b).hexdigest()
def compact(o): return json.dumps(o,sort_keys=True,separators=(",",":")).encode()
def module(name,path):
    s=importlib.util.spec_from_file_location(name,path)
    m=importlib.util.module_from_spec(s);sys.modules[name]=m;s.loader.exec_module(m)
    return m

def main():
    p=argparse.ArgumentParser()
    for key in ("refresh-source","composition-source","accepted-json","out-dir"):
        p.add_argument("--"+key,required=True,type=Path)
    a=p.parse_args();a.out_dir.mkdir(parents=True,exist_ok=False)
    sys.path.insert(0,str(a.composition_source.resolve().parent))
    rf=module("lead_refresh_backend",a.refresh_source.resolve())
    co=module("lead_accepted_picker",a.composition_source.resolve())
    accepted=json.loads(a.accepted_json.read_bytes())
    assert accepted["verdict"]=="HOST_PICKER_COMPOSITION_NATIVE_PREFIX_PASS"
    assert accepted["hashes"]["image"]==rf.sha(rf.raw)
    assert accepted["hashes"]["pack"]==rf.sha(rf.pack)
    assert len(accepted["recipe_names"])==50
    frame_by_id={}
    for e in accepted["trace"]:
        if "frame" in e:
            f=e["frame"];i=e["id"];assert f["selected_id"]==i
            if i in frame_by_id:assert f==frame_by_id[i]
            frame_by_id[i]=f
    assert set(frame_by_id)==set(range(1,51))
    names_intents=rf.load_intents()
    names=[n for n,_ in names_intents];intents=[v for _,v in names_intents]
    assert names==accepted["recipe_names"]
    def prior_frame(font,names_arg,index):
        assert names_arg==names
        return frame_by_id[index+1]
    co.compose=prior_frame
    # Record real post-call continuation, not just the entry of C161D8.
    if 0x14B8B38 not in rf.CHECKPOINTS:rf.CHECKPOINTS.append(0x14B8B38)
    props=sorted(set(rf.ROUTES)|{0x1af,0x1d7,0x1d8}
       |set(range(0x1f3,0x1ff))|set(range(0x200,0x20c))
       |set().union(*(set(i) for i in intents)))
    assert len(props)==36
    defaults={p:9 if 0x1f3<=p<=0x1fe or 0x200<=p<=0x20b else 0 for p in props}
    defaults.update({0x1af:10,0x1d7:14,0x1d8:7})
    state1=defaults|intents[0]
    failures=[]
    detailed=[]
    def qualified(x):
        cp=x["checkpoints"]
        return (x["completed"] and x["final_pc"]==hex(rf.SENTINEL)
                 and x["sp_restored"] and not x["invalid_accesses"]
                 and all(hex(k) in cp for k in (0x14B8B34,0xC161D8,0x14B8B38))
                 and int(cp["0xc161d8"]["r0_r3"][0],16)==0)
    def run(cpu, label):
        result=cpu.run_full(light=True);result.pop("_block_sequence",None)
        detailed.append({"label":label,**result})
        if not qualified(result):
            (a.out_dir/"first-failure.json").write_text(json.dumps(result,indent=2))
            raise RuntimeError("Full refresh did not qualify: "+label)
        return result
    def native_body(cpu):return bytes(cpu.uc.mem_read(rf.BACKING,rf.BODY_LEN))
    def native_shadow(cpu):return bytes(cpu.read(rf.SHADOW+x) for x in rf.OFFSETS)
    class FullBank:
        def __init__(self):
            self.intents=intents;self.cpu=rf.CPU(state1)
            self.baseline=run(self.cpu,"baseline")
            self.tail=bytes(self.cpu.uc.mem_read(rf.BACKING+rf.BODY_LEN,0x1666-rf.BODY_LEN))
        def values(self):return self.cpu.readback()
        def body(self):return native_body(self.cpu)
        def shadow(self):return native_shadow(self.cpu)
        def snapshot(self):return self.values(),self.body(),self.shadow()
        def apply(self,target,entry_body):
            previous=self.values()
            tx=self.cpu.transact(target)
            got=run(self.cpu,"applied")
            refcpu=rf.CPU(target);ref=run(refcpu,"stock_reference")
            read=self.values();refread=refcpu.readback()
            exact=(read==target and read==refread and
                   got["final_active"]==ref["final_active"] and
                   got["final_shadow"]==ref["final_shadow"] and
                   got["final_body_sha256"]==ref["final_body_sha256"] and
                   got["final_backing_sha256"]==ref["final_backing_sha256"])
            expected=bytearray(entry_body)
            for k,v in target.items():expected[rf.addr(k)-rf.BODY]=v
            unrelated=(self.body()==bytes(expected)
                     and bytes(self.cpu.uc.mem_read(rf.BACKING+rf.BODY_LEN,0x1666-rf.BODY_LEN))==self.tail)
            expected_changed={k for k,v in target.items() if previous[k]!=v}
            observed={int(t["property"],16) for t in tx}
            assert observed==expected_changed and exact and unrelated
            cp=got["checkpoints"]
            return {"native_transactions":len(tx),"reference_match":exact,
                    "unrelated_backing_unchanged":unrelated,
                    "readback_sha256":sha(compact(read)),
                    "body_sha256":sha(self.body()),"shadow_sha256":sha(self.shadow()),
                    "stock_ref_body_sha256":sha(native_body(refcpu)),
                    "stock_ref_shadow_sha256":sha(native_shadow(refcpu)),
                    "call_site": "0x14b8b34","callee":"0xc161d8",
                    "callee_r0":cp["0xc161d8"]["r0_r3"][0],
                    "post_call":"0x14b8b38","final_pc":got["final_pc"],
                    "sp":got["final_sp"],"sp_restored":got["sp_restored"],
                    "reference_final_pc":ref["final_pc"],"invalid_count":len(got["invalid_accesses"]),
                    "nonstack_writes":got["nonstack_writes"]}
    try:
        b=FullBank();lib=co.HostLibrary(names,b,None)
        old=b.snapshot();assert not lib.event("NON_FN3_STOCK_FIXTURE")["handled"]
        assert b.snapshot()==old
        lib.event("FN3_HOST_FIXTURE")
        for _ in range(49):lib.event("DOWN")
        assert [e["id"] for e in lib.trace]==list(range(1,51))
        lib.event("DOWN");lib.event("UP");assert lib.index==49
        bad=b.snapshot()
        try:lib.select(50,"INVALID")
        except ValueError:pass
        else:raise AssertionError("invalid index accepted")
        assert b.snapshot()==bad
        committed=b.snapshot();lib.event("OK")
        assert lib.committed==49 and not lib.opened and b.snapshot()==committed
        lib.event("FN3_HOST_FIXTURE");lib.event("DOWN");lib.event("DOWN")
        assert b.snapshot()!=committed
        lib.event("BACK");assert not lib.opened and b.snapshot()==committed
        rows=[]
        for e in lib.trace:
            row={k:v for k,v in e.items() if k not in ("frame","native")}
            if "frame" in e:row["retained_host_frame_sha256"]=e["frame"]["host_frame_sha256"]
            if "native" in e:row.update(e["native"])
            rows.append(row)
        raw=compact(detailed)
        (a.out_dir/"full-refresh-raw-local.json").write_bytes(raw)
        parts=[];group=[]
        for row in rows:
            if group and len(compact(group+[row]))>6000:
                name=f"events-{len(parts):03d}.json";data=compact(group)
                (a.out_dir/name).write_bytes(data);parts.append({"file":name,"sha256":sha(data),"records":len(group)});group=[]
            group.append(row)
        if group:
            name=f"events-{len(parts):03d}.json";data=compact(group)
            (a.out_dir/name).write_bytes(data);parts.append({"file":name,"sha256":sha(data),"records":len(group)})
        summary={"verdict":"HOST_PICKER_COMPOSITION_FULL_REFRESH_PASS",
          "scope":"host event session + native full refresh; prior verified host frames reused, no native physical key/framebuffer proof",
          "image_sha256":rf.sha(rf.raw),"pack_sha256":rf.sha(rf.pack),
          "refresh_source_sha256":sha(a.refresh_source.read_bytes()),
          "composition_source_sha256":sha(a.composition_source.read_bytes()),
          "accepted_json_sha256":sha(a.accepted_json.read_bytes()),
          "driver_sha256":sha(Path(__file__).read_bytes()),
          "selected":len({r["id"] for r in rows if "retained_host_frame_sha256" in r}),
          "events":len(rows),"full_refresh_events":sum("callee" in r for r in rows),
          "ok_id":50,"back_restored":True,"parts":parts,
          "raw_local_bytes":len(raw),"raw_local_sha256":sha(raw),
          "physical_fn3":"UNKNOWN","framebuffer":"UNKNOWN","camera":"NOT_RUN"}
        (a.out_dir/"summary.json").write_bytes(compact(summary))
        print(json.dumps(summary,indent=2))
    except Exception:
        (a.out_dir/"partial-trace-local.json").write_bytes(compact(detailed))
        raise

if __name__=="__main__":main()
