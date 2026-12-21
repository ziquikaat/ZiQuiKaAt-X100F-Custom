"""Exact X100F 2.12 numeric bridge verification on the existing owner pack.
No camera execution, emulator, firmware output, or SD I/O. Temporary host/ARM
objects contain only original FujiOS C and are removed after the checks.
"""
import argparse,ctypes,hashlib,json,struct,subprocess,sys,tempfile
from collections import Counter
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
from tools.x100f_recipe_projection_audit import candidate_values,exact_mapping,WB_SOURCES
from tools.x100f_property_dispatch_audit import SHA,WB_NAMES,conversion_rows
from standalone.recipe_pack import FILMS,WB,DR,GRAIN
from standalone.recipe_pack_v2 import KELVIN
from standalone.run_recipe_arm_object_audit import inspect,FLAGS
PACK_SHA="3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028"
def sha(b):return hashlib.sha256(b).hexdigest()
def require(c,m):
    if not c:raise RuntimeError(m)
class Value(ctypes.Structure):
    _fields_=[("property",ctypes.c_uint16),("storage",ctypes.c_uint8),("reserved",ctypes.c_uint8),("internal",ctypes.c_int32)]
class Intent(ctypes.Structure):
    _fields_=[("count",ctypes.c_uint8),("needs_special_policy",ctypes.c_uint8),("wb_source",ctypes.c_uint8),("reserved",ctypes.c_uint8),("value",Value*13)]
class Raw(ctypes.Structure):
    _fields_=[(x,ctypes.c_uint8) for x in ("film","acros","mono","wb","dr","grain","highlight","shadow","color","sharpness","nr","kelvin")]+[("wb_pair",(ctypes.c_uint8*2)*12)]
class State(ctypes.Structure):
    _fields_=[("fields",ctypes.c_uint8*13),("wb",(ctypes.c_uint8*2)*12),("manual_kelvin",ctypes.c_uint16),("protected_digest",ctypes.c_uint8*32),("protected_verified",ctypes.c_uint8)]
BYTE96=ctypes.c_uint8*96
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("image","pack","zig","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    if a.out.exists():raise RuntimeError("output exists")
    b=a.image.read_bytes();pack=a.pack.read_bytes()
    require(sha(b)==SHA and len(b)==44969984,"wrong stock identity")
    require(sha(pack)==PACK_SHA and len(pack)==10288 and pack[:4]==b"ZQF2" and struct.unpack_from("<H",pack,8)[0]==107,"wrong owner pack")
    table_cache={}
    def table(p):
        if p not in table_cache:table_cache[p]=conversion_rows(b,p)[1]
        return table_cache[p]
    semantics={}
    for p0,label,v,raw,wire in candidate_values():
        if p0>=0x1f3:continue
        semantics[p0,v]=(raw,exact_mapping(table(p0),raw,wire),wire)
    for kelvin in KELVIN:
        possible=[row for row in table(0x1af) if row[3]==kelvin]
        require(len(possible)==1,"kelvin ambiguous")
        raw=possible[0][0];semantics[0x1af,kelvin]=(raw,exact_mapping(table(0x1af),raw,kelvin),kelvin)
    for mode,source in enumerate(WB_SOURCES):
        i=WB_NAMES.index(source);require(i not in (1,2,3),"protected WB pair")
        for p0 in (0x1f3+i,0x200+i):
            for v in range(-9,10):
                raw=9-v;wire=v&0xffffffff
                semantics[p0,v]=(raw,exact_mapping(table(p0),raw,wire),wire)
    def expected(r):
        source=WB_NAMES.index(WB_SOURCES[r[2]])
        d={0x1d6:FILMS[r[1]],0x1ae:WB[r[2]],0x1e2:DR[r[3]],0x2a:GRAIN[r[4]],0x1ef:r[5]-8,0x1f0:r[6]-8,0x1ee:r[8]-8,0x1b0:r[9]-8,0x1f3+source:r[10]-9,0x200+source:r[11]-9}
        if r[1]<6:d[0x1ed]=r[7]-8
        if r[2]==8:d[0x1af]=int.from_bytes(r[12:14],"little")
        out={p:semantics[p,v][:2] for p,v in d.items()}
        group=0x1d8 if 7<=r[1]<=10 else (0x1d7 if r[1]>=11 else None)
        if group:
            raw,internal,wire=semantics[0x1d6,FILMS[r[1]]]
            require(exact_mapping(table(group),raw,wire)==internal,"subtype numeric mismatch")
            out[group]=(raw,internal)
        return out,source
    records=[pack[i:i+96] for i in range(16,len(pack),96)]
    c_units=["x100f_recipe_projection","recipe_core","recipe_arm_memory"]
    c_paths=[HERE/(n+".c") for n in c_units]
    source_hashes={str(x.name):sha(x.read_bytes()) for x in [*c_paths,HERE/"x100f_recipe_projection.h",HERE/"recipe_apply.h",HERE/"recipe_core.h"]}
    total=0;special=0;counts=Counter();profiles={}
    with tempfile.TemporaryDirectory(prefix="zq-x100f-projection-") as tmp:
        t=Path(tmp);probe=t/"exports.c";dll=t/"projection.dll"
        probe.write_text('#include "x100f_recipe_projection.h"\n__declspec(dllexport) int project(const unsigned char *r,zqx100f_intent *o){return zqx100f_project_record(r,o);}\n__declspec(dllexport) int decode(const zqx100f_raw_color *r,zq_color_state *o){return zqx100f_decode_raw(r,o);}\n__declspec(dllexport) int valid_pack(const unsigned char *r,size_t n){return zq_validate(r,n);}\n',encoding="ascii")
        subprocess.run([str(a.zig),"cc","-shared","-O2","-std=c11","-Wall","-Wextra","-Werror","-DZQ_EXTENDED_FORMAT=1","-I",str(HERE),str(probe),str(c_paths[0]),str(c_paths[1]),"-o",str(dll)],cwd=t,check=True)
        lib=ctypes.WinDLL(str(dll))
        lib.project.argtypes=[ctypes.POINTER(ctypes.c_uint8),ctypes.POINTER(Intent)];lib.project.restype=ctypes.c_int
        lib.decode.argtypes=[ctypes.POINTER(Raw),ctypes.POINTER(State)];lib.decode.restype=ctypes.c_int
        lib.valid_pack.argtypes=[ctypes.POINTER(ctypes.c_uint8),ctypes.c_size_t];lib.valid_pack.restype=ctypes.c_int
        try:
            require(lib.valid_pack((ctypes.c_uint8*len(pack)).from_buffer_copy(pack),len(pack))==0,"actual pack CRC")
            props={0x1d6:"film",0x1d7:"acros",0x1d8:"mono",0x1ae:"wb",0x1e2:"dr",0x2a:"grain",0x1ef:"highlight",0x1f0:"shadow",0x1ed:"color",0x1ee:"sharpness",0x1b0:"nr",0x1af:"kelvin"}
            # Real pack numeric roundtrip only: inactive pairs set to neutral
            # because the camera snapshot is not available. No mock HAL.
            for r in records:
                plan=Intent();require(lib.project(BYTE96.from_buffer_copy(r),ctypes.byref(plan))==0,"C projection refused record")
                wanted,source=expected(r)
                got={v.property:(v.storage,v.internal&0xffffffff) for v in plan.value[:plan.count]}
                require(plan.count==len(got) and got==wanted,"exact stock conversion disagreement")
                require((plan.needs_special_policy,plan.wb_source,plan.reserved)==(int(r[1]>=6),source,0),"intent flags")
                require(all(v.reserved==0 for v in plan.value[:plan.count]),"nonzero reserved")
                raw=Raw();raw.kelvin=10;raw.acros=14;raw.mono=7
                for pair in raw.wb_pair:pair[:]=[9,9]
                for p0,(storage,_) in got.items():
                    if p0 in props:setattr(raw,props[p0],storage)
                    elif 0x1f3<=p0<0x1ff:raw.wb_pair[p0-0x1f3][0]=storage
                    elif 0x200<=p0<0x20c:raw.wb_pair[p0-0x200][1]=storage
                    else:raise RuntimeError("noncolor property")
                state=State();require(lib.decode(ctypes.byref(raw),ctypes.byref(state))==0,"numeric decode")
                require(bytes(state.fields)==r[1:14] and state.protected_verified==0 and bytes(state.protected_digest)==bytes(32),"numeric roundtrip or forged protected receipt")
                total+=len(got);special+=plan.needs_special_policy;counts["records"]+=1
                for p0 in got:counts[hex(p0)]+=1
        finally:
            import _ctypes
            handle=lib._handle;del lib;_ctypes.FreeLibrary(handle)
        for isa in ("arm","thumb"):
            flags=tuple(isa+"-freestanding-eabi" if x=="arm-freestanding-eabi" else x for x in FLAGS if x!="-marm")
            if isa=="arm":flags+=("-marm",)
            flags+=("-DZQ_EXTENDED_FORMAT=1","-fno-unwind-tables","-fno-asynchronous-unwind-tables")
            objs=[]
            for path in c_paths:
                o=t/(isa+"-"+path.stem+".o")
                subprocess.run([str(a.zig),"cc",*flags,"-I",str(HERE),"-c",str(path),"-o",str(o)],cwd=t,check=True)
                objs.append(str(o))
            bundle=t/(isa+"-projection.o")
            subprocess.run([str(a.zig),"ld.lld","-r","-m","armelf","--gc-sections","-u","zqx100f_project_record","-u","zqx100f_decode_raw","-o",str(bundle),*objs],cwd=t,check=True)
            q=inspect(bundle);require(q["undefined"]==[],"projection unresolved relocatable symbols")
            profiles[isa]={k:q[k] for k in ("text","alloc_nonexec","undefined","object_sha256")}
    require(sha(a.image.read_bytes())==SHA and sha(a.pack.read_bytes())==PACK_SHA,"inputs changed")
    result=dict(firmware="x100f-212",stock_image_sha256=SHA,pack_sha256=PACK_SHA,records=counts["records"],
        numeric_fields=total,numeric_roundtrips=counts["records"],special_film_policy_unqualified=special,
        other_numeric_record_count=counts["records"]-special,field_counts=dict(counts),
        original_source_sha256=source_hashes,relocatable_profiles=profiles,hardware="NOT_RUN",
        actual_native_adapter_qualified=False,actual_isp_verified=False,protected_receipt_produced=False,
        boot_payload=False,stock_and_pack_unchanged=True)
    with a.out.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2)
    print(json.dumps({k:result[k] for k in ("records","numeric_fields","numeric_roundtrips","special_film_policy_unqualified","other_numeric_record_count","relocatable_profiles","hardware")},indent=2))
if __name__=="__main__":main()
