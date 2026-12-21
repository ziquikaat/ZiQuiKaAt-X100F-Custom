"""Read-only recipe encoding and per-context software projection QA.
No native adapter, no firmware or SD writes. Recipe payload never exported.
"""
import argparse, json, struct, sys
from pathlib import Path
from collections import Counter
from functools import lru_cache
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from standalone.recipe_pack import FILMS, WB, DR, GRAIN, pack
from tools import x100f_backup_inspect as backup
from tools.x100f_recipe_export import convert_backup
from tools.x100f_memory_ownership_audit import synthetic_blob
from tools.x100f_property_dispatch_audit import SHA,DAT,PACK,WB_NAMES,conversion_rows,convert_ref,digest,sha,require
from tools.x100f_color_route_audit import RouteSandbox,ROUTES,MODES,WB_SELECTORS,policy_tables
# Independent portable backup labels and known PTP wire-label facts from
# pinned Fujimod backup/legacy.rs and settings.rs. No PTP is executed.
WIRE_FILM=(1,3,2,5,4,11,10,6,8,7,9,12,14,13,15)
WIRE_WB=(2,4,0x8006,0x8001,0x8002,0x8003,6,8,0x8007)
WIRE_NR=(0x8000,0x7000,0x4000,0x3000,0x2000,0x1000,0,0x6000,0x5000)
WB_SOURCES=("AUTO","CLEAR","CLOUDY","F_LAMP1","F_LAMP2","F_LAMP3","BULB","UNDERWATER","KELVIN")
SOURCE_HASHES={
 "upstream/fujimod/crates/fuji-ptp/src/settings.rs":"fbca918bab32220d2133e5d5a4841812b6d724557d9e5a557df26b3dfa43375e",
 "upstream/fujimod/crates/fuji-ptp/src/backup/legacy.rs":"e6d77d87a426844ca2b00e3988803478d1dd7f042eb0bde0ee9fb81500a6dc4f"}
def candidate_values():
    rows=[]
    def add(prop,field,values,wire_values):
        for semantic,wire in zip(values,wire_values,strict=True):
            matching=[raw for raw in range(256) if backup.decode(field,raw)==(semantic,"mapped")]
            require(len(matching)==1,"ambiguous legacy value "+field)
            rows.append((prop,field,semantic,matching[0],wire&0xffffffff))
    add(0x1d6,"film_simulation",FILMS,WIRE_FILM)
    add(0x1ae,"white_balance",WB,WIRE_WB)
    add(0x1e2,"dynamic_range",DR,(65535,100,200,400))
    add(0x2a,"grain_effect",GRAIN,(1,2,3))
    add(0x1b0,"noise_reduction",tuple(range(-4,5)),WIRE_NR)
    for p,field,lo in ((0x1ed,"color",-4),(0x1ee,"sharpness",-4),(0x1ef,"highlight_tone",-2),(0x1f0,"shadow_tone",-2)):
        add(p,field,range(lo,5),(x*10 for x in range(lo,5)))
    add(0x1af,"kelvin_index",(5000,),(5000,))
    for mode,source in zip(WB,WB_SOURCES,strict=True):
        idx=WB_NAMES.index(source)
        require(idx not in (1,2,3),"protected WB source")
        for axis,p in (("R",0x1f3+idx),("B",0x200+idx)):
            for signed in range(-6,7):
                raw=9-signed
                require(backup.decode_wb_shift(raw)==(signed,"mapped"),"legacy WB anchor")
                rows.append((p,"wb_shift_"+axis,signed,raw,signed&0xffffffff))
    return rows
def exact_mapping(rows,raw,wire):
    require(type(raw) is int and type(wire) is int and 0<=raw<=255,"invalid mapping")
    require(sum(r[0]==raw for r in rows)==1 and sum(r[3]==wire for r in rows)==1,
            "mapping ambiguous or absent")
    forward,fe=convert_ref(rows,raw,1,4);reverse,re=convert_ref(rows,wire,4,1)
    internal,ie=convert_ref(rows,raw,1,3)
    require((forward,reverse,fe,re,ie)==(wire,raw,0,0,0),"mapping table disagreement")
    return internal
def safe_record_shape(r):
    require(len(r)==96 and 1<=r[0]<=255 and r[1]<len(FILMS) and r[2]<len(WB)
        and r[3]<len(DR) and r[4]<len(GRAIN) and 6<=r[5]<=12 and 6<=r[6]<=12
        and 4<=r[8]<=12 and 4<=r[9]<=12 and 2<=r[10]<=14 and 2<=r[11]<=14,
        "invalid logical record")
    require((r[7]==255 if r[1]>=6 else 4<=r[7]<=12),"inactive color invalid")
    require(struct.unpack_from("<H",r,12)[0]==(5000 if r[2]==8 else 0),"Kelvin not in existing packer profile")
def record_fields(r,index):
    safe_record_shape(r)
    values=[(0x1d6,FILMS[r[1]]),(0x1ae,WB[r[2]]),(0x1e2,DR[r[3]]),(0x2a,GRAIN[r[4]]),
            (0x1ef,r[5]-8),(0x1f0,r[6]-8),(0x1ee,r[8]-8),(0x1b0,r[9]-8)]
    if r[1]<6:values.append((0x1ed,r[7]-8))
    if r[2]==8:values.append((0x1af,5000))
    source=WB_NAMES.index(WB_SOURCES[r[2]])
    values.extend(((0x1f3+source,r[10]-8),(0x200+source,r[11]-8)))
    fields={p:index[(p,v)] for p,v in values}
    require(len(fields)==len(values) and source not in (1,2,3),"field scope")
    return fields,source
def boundary_records():
    """In-memory test coverage only, never a replacement catalog."""
    recipes=[]
    for fi,film in enumerate(FILMS):
        for wi,mode in enumerate(WB):
            i=fi*len(WB)+wi
            recipes.append({"id":i+1,"name":"Boundary QA %03d"%(i+1),
                "settings":{"schema":"ziquikaat.x100f.recipe.v1","portable_complete":True,
                    "unresolved_fields":[],"camera_apply_authorized":False,"film_simulation":film,
                    "dynamic_range":DR[i%4],"grain_effect":GRAIN[(i+1)%3],
                    "highlight_tone":i%7-2,"shadow_tone":(i+3)%7-2,
                    "color":i%9-4 if fi<6 else None,"sharpness":(i+2)%9-4,
                    "noise_reduction":(i+4)%9-4,
                    "white_balance":{"mode":mode,"kelvin":5000 if wi==8 else None,
                        "R":i%13-6,"B":(i+5)%13-6}}})
    payload=pack(recipes)
    return [payload[16+i*96:16+(i+1)*96] for i in range(len(recipes))]
def private_sets(folder):
    for stem in ("FUJIFILM_X100F_20261216_2338","FUJIFILM_X100F_20261217_0204"):
        dat=folder/(stem+".DAT"); js=folder/(stem+".recipes.json"); blob=folder/(stem+".standalone-test.zqf")
        dup=folder/(stem+".copy2.DAT")
        source=dat.read_bytes()
        require(source==dup.read_bytes(),"private backup copies differ")
        recipes=json.loads(js.read_text(encoding="utf-8-sig"))
        require(len(recipes)==7 and convert_backup(source)==recipes,"private recipe provenance mismatch")
        encoded=pack(recipes)
        require(encoded==blob.read_bytes(),"private packer artifact mismatch")
        receipts={x:digest(x) for x in (dat,dup,js,blob)}
        yield stem,recipes,[encoded[16+i*96:16+(i+1)*96] for i in range(7)],receipts
def aggregate_results(records,index,route,wb_route):
    report={};reasons=Counter();total=eligible=0
    for ctx in MODES:
        for override in (False,True):
            n=ok=0
            for r in records:
                fields,source=record_fields(r,index)
                blockers=[]
                for p,(raw,internal,wire,label) in fields.items():
                    if p in ROUTES and not route(p,ctx,raw,override):blockers.append(label)
                wb_internal=fields[0x1ae][1]
                require(WB_SELECTORS[wb_internal]==source,"WB internal selector mismatch")
                if not wb_route(ctx,wb_internal,fields[0x1f3+source][0],fields[0x200+source][0],override):
                    blockers.append("wb_shift_aggregate")
                # Base property map is verified numerically for all 15 labels,
                # but exact special film variant coupling is not qualified.
                if r[1]>=6:blockers.append("special_film_route_unqualified")
                for b in set(blockers):reasons[b]+=1
                n+=1;ok+=not blockers
            report[f"{ctx:#x}/override={int(override)}"]={"recipes":n,"all_tested_fields_exact":ok,"refused":n-ok}
            total+=n;eligible+=ok
    return dict(records=len(records),cases=total,all_tested_fields_exact=eligible,refused=total-eligible,
                by_context=report,blockers=dict(reasons),actual_camera_apply=False)
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for name in ("image","dat","deps","backups","out"):ap.add_argument("--"+name,type=Path,required=True)
    q=ap.parse_args();q.out.mkdir(parents=True,exist_ok=False)
    raw=q.image.read_bytes()
    protected={q.image:SHA,q.dat:DAT,ROOT/"standalone/recipe_pack.py":PACK}
    protected.update({ROOT/p:h for p,h in SOURCE_HASHES.items()})
    require(len(raw)==44969984 and all(digest(p)==h for p,h in protected.items()),"stock/reference identity")
    sys.path.insert(0,str(q.deps));import unicorn as u;from unicorn import arm_const as a
    m=RouteSandbox(raw,u,a);tables=policy_tables(raw)
    specs=candidate_values();props={p for p,*_ in specs}
    conv={p:conversion_rows(raw,p)[1] for p in props}
    index={};checks=0
    def actual(p,v,src,dst,expected):
        nonlocal checks
        m.m.mem_write(0xfae7cc,b"\xa5")
        got=m.run(0xb524d8,[p,v,src,dst],[(0xfae7cc,1)])
        require((got,m.m.mem_read(0xfae7cc,1)[0])==(expected,0) and not m.calls,"stock conversion mismatch")
        checks+=1
    for p,label,value,storage,wire in specs:
        internal=exact_mapping(conv[p],storage,wire)
        actual(p,storage,1,4,wire);actual(p,wire,4,1,storage);actual(p,storage,1,3,internal)
        require((p,value) not in index,"duplicate semantic mapping")
        index[p,value]=(storage,internal,wire,label)
    for mode,name in enumerate(WB):
        _,internal,_,_=index[0x1ae,name]
        require(WB_SELECTORS[internal]==WB_NAMES.index(WB_SOURCES[mode]),"WB source disagreement")
    # Stock evidence only: all 31 discrete temperature codes. Existing packer
    # remains 5000 K only; no expansion without owner hardware qualification.
    kelvins=[]
    for storage,_,internal,wire in conv[0x1af]:
        require(exact_mapping(conv[0x1af],storage,wire)==internal,"Kelvin disagreement")
        actual(0x1af,storage,1,4,wire);actual(0x1af,wire,4,1,storage)
        kelvins.append(wire)
    require(len(kelvins)==31 and min(kelvins)==2500 and max(kelvins)==10000,"Kelvin discrete table")
    print("semantic conversion PASS",len(index),checks,flush=True)
    color_executed=0
    @lru_cache(None)
    def route(p,ctx,v,override):
        nonlocal color_executed
        # Require exact projection in all modeled DR selector fixtures for
        # restrictive context 0x20; other DR selector meanings not proven.
        extras=(0,2,5,12) if p==0x1e2 and ctx==0x20 else (0,)
        result=[m.route(p,ctx,v,override,tables,conv,extra)["projection_eligible"] for extra in extras]
        color_executed+=len(result)
        return all(result)
    @lru_cache(None)
    def wb_route(ctx,mode,r,b,override):
        _,eligible=m.wb_route(ctx,mode,r,b,override,tables)
        return eligible
    _,qa=synthetic_blob()
    result={"existing_255_QA":aggregate_results(qa,index,route,wb_route)}
    print("255 existing QA records inspected",flush=True)
    result["boundary_QA_only"]=aggregate_results(boundary_records(),index,route,wb_route)
    print("135 in-memory film/WB boundary combinations inspected",flush=True)
    private_count=0
    for stem,recipes,records,receipts in private_sets(q.backups):
        protected.update(receipts);private_count+=len(records)
        # Compare selected-mode shift plus each active raw provenance byte to
        # offline native mapping, including nonstandard raw encodings.
        for recipe,r in zip(recipes,records,strict=True):
            fields,_=record_fields(r,index)
            provenance=recipe["settings"]["field_provenance"]
            for p,(storage,internal,wire,label) in fields.items():
                require(provenance[label]["raw"]==storage,"private raw provenance mismatch "+label)
        result[stem]=aggregate_results(records,index,route,wb_route)
        print("private backup recipe projection PASS",stem,len(records),flush=True)
    result.update(semantic_values=len(index),stock_converter_calls=checks,distinct_kelvin_points=31,
        actual_color_route_cache_misses=route.cache_info().misses,actual_color_route_executions=color_executed,actual_wb_route_cache_misses=wb_route.cache_info().misses,
        private_snapshot_records=private_count,actual_255_user_catalog_used=False,
        original_inputs_unchanged=all(digest(p)==h for p,h in protected.items()),hardware="NOT_RUN",
        native_adapter_qualified=False,actual_isp_verified=False,sd_write=False,camera_write=False,boot_image=False)
    require(result["original_inputs_unchanged"],"original input modified")
    (q.out/"result.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps({k:({x:v[x] for x in ("records","cases","all_tested_fields_exact","refused")} if isinstance(v,dict) else v) for k,v in result.items()},indent=2))
if __name__=="__main__":main()
