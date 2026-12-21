"""X100F 2.12 read-only menu table audit. No firmware modification or execution."""
import argparse
import json
import struct
from pathlib import Path
from tools.x100f_memory_ownership_audit import DAT_SHA, IMAGE_SHA, digest, memory_map, require

SECTION5 = (0xb51000, 0xf62d14)
CAT_SHA = "78a14b096e40b1b314ad25fa71f091955c547f41f47f48ac334b32357e04cde3"
SENTINEL = 0x7ffffffe
ROW_SIZE = 48
MAX_STOCK_ROWS = 255
ANCHORS = {0xe631dc,0xe6eb5c,0xe67e88,0xe89750}

def inside(span,a,n):
    lo,hi=span
    return a%4==0 and lo<=a and 0<n<=hi-a

def words(image,a,n):
    return struct.unpack_from("<"+"I"*n,image,a)

def table(image,span,values,rows):
    """Strict paired-list validation, returning immutable tuples or None.
    Second value word is preserved, not presumed to be a child pointer.
    """
    out=[];seen=set()
    if not inside(span,values,8) or not inside(span,rows,ROW_SIZE):
        return None
    for i in range(MAX_STOCK_ROWS+1):
        v=values+8*i;r=rows+ROW_SIZE*i
        if not inside(span,v,8) or not inside(span,r,ROW_SIZE):
            return None
        # Reject overlapping table storage, including sentinel entries.
        if max(values,rows)<min(v+8,r+ROW_SIZE):
            return None
        key,second=words(image,v,2)
        raw=words(image,r,12)
        if key==SENTINEL:
            return tuple(out) if second==0 and raw==(0xffffffff,)*12 and out else None
        if i==MAX_STOCK_ROWS or key>0xffff or key in seen or raw==(0xffffffff,)*12:
            return None
        seen.add(key)
        out.append((key,second))
    return None

def descriptor(image,span,a):
    if not inside(span,a,28):return None
    w=words(image,a,7)
    v=table(image,span,w[4],w[5])
    if v is None:return None
    return {"address":a,"property":w[0]>>16,"kind":w[0]&0xffff,
            "header_word1":w[1],"parent":w[3],"values":w[4],"rows":w[5],
            "entries":v}

def scan(image,span,prop):
    lo,hi=span
    require(0<=lo<hi<=len(image) and 0<=prop<=0xffff,"bounds")
    needle=struct.pack("<H",prop)
    pc=image.find(needle,lo,hi)
    out=[]
    while pc!=-1:
        d=descriptor(image,span,pc-2)
        if d and d["property"]==prop:out.append(d)
        pc=image.find(needle,pc+1,hi)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("image","dat","recipe","locator","catalog","out"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    require(digest(a.dat)==DAT_SHA,"DAT identity")
    require(digest(a.catalog)==CAT_SHA,"exact setting catalog identity")
    c=json.loads(a.catalog.read_text())
    require(c["firmware_sha256"]==DAT_SHA,"catalog source")
    names=c["ui_setting_names"]
    require([names[x] for x in ("UI_SETP_PIXEL","UI_SETP_FILM_SIM","UI_SETP_FILM_SIM_ACROS","UI_SETP_FILM_SIM_MONO","UI_SETP_MENUCOM_ITEM")]==[455,470,471,472,6],"catalog properties")
    b=a.image.read_bytes()
    m=memory_map(b,json.loads(a.recipe.read_text()),json.loads(a.locator.read_text()))
    require(SECTION5 in m["initialized_intervals"],"section identity")
    control=scan(b,SECTION5,455)
    require({x["address"] for x in control}==ANCHORS,"XPan four independent stock anchors")
    films=scan(b,SECTION5,470); acros=scan(b,SECTION5,471); mono=scan(b,SECTION5,472)
    require(len(films)==5 and len(acros)==3 and len(mono)==3,"film candidates changed")
    size=next(x for x in control if x["address"]==0xe89750)
    fn=[x for x in films if x["parent"]==size["parent"] and x["kind"]==size["kind"]]
    require(len(fn)==1,"Fn family ambiguous")
    parent=descriptor(b,SECTION5,fn[0]["parent"])
    require(parent and parent["property"]==6,"Fn common parent")
    require(len(parent["entries"])==28,"parent length")
    require([(k,p) for k,p in parent["entries"] if p==fn[0]["address"]]==[(0x18,fn[0]["address"])],"unique film child")
    require([(k,p) for k,p in parent["entries"] if p==size["address"]]==[(0x3d,size["address"])],"size control child")
    require(len(fn[0]["entries"])==15,"Fn film row count")
    result={"model":"X100F","version":"2.12","image_sha256":IMAGE_SHA,
            "source_sha256":DAT_SHA,"positive_control_count":len(control),
            "film":films,"acros":acros,"mono":mono,"fn_candidate":fn[0],
            "parent":parent,"fn3_event_qualified":False,"native_renderer_qualified":False,
            "camera_io":False,"firmware_modified":False,"boot_authorized":False}
    with a.out.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2);f.write("\n")
    print("Stock IMAGE SIZE controls",len(control),"Film/ACROS/MONO descriptors",len(films),len(acros),len(mono))
    print("Fn family parent entries",len(parent["entries"]),"Film child entries",len(fn[0]["entries"]))
    print("Read-only data evidence; native gate blocked.")

if __name__=="__main__":main()
