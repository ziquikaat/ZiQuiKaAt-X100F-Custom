"""Build a local, personal-use X100F community collection from a pinned source.
No downloading, camera access, card access, firmware edits or vault overwrite.
"""
import argparse, collections, hashlib, json, re, sys
from pathlib import Path
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.preset_vault import Vault,validate,canonical,write_new_file
from standalone.recipe_pack import pack,encode_record
from tools.x100f_recipe_export import convert_backup
from tools.x100f_property_dispatch_audit import SHA,DAT,PACK,digest,conversion_rows
SOURCE="https://raw.githubusercontent.com/parth181195/kata/0c47ee27154295239863bb149d65eb22489e2d26/backend/data/library-2026-08-19.json"
SOURCE_SHA="cac6d1472af927ce0527e0c695754fdd273bd6cf41d5bf703f71f7a504d478e3"
TOP="https://fujixweekly.com/2024/12/18/top-10-most-popular-x-trans-iii-film-simulation-recipes-of-2024/"
POPULAR_2025="https://fujixweekly.com/2025/12/15/top-25-most-popular-film-simulation-recipes-of-2025/"
FM={"Classic Chrome":"Classic Chrome","Pro Neg. Std":"PRO Neg. Std","Pro Neg. Hi":"PRO Neg. Hi",
    "Provia":"PROVIA","Velvia":"Velvia","Astia":"Astia","Acros STD":"ACROS",
    "Acros Green":"ACROS+G","Acros Red":"ACROS+R","Acros Yellow":"ACROS+Ye",
    "Monochrome STD":"Monochrome","Monochrome Green":"Monochrome+G",
    "Monochrome Red":"Monochrome+R","Monochrome Yellow":"Monochrome+Ye","Sepia":"Sepia"}
WM={"Auto":"AUTO","Daylight":"DAYLIGHT","Shade":"SHADE","Kelvin":"KELVIN",
    "Fluorescent 1":"FLUORESCENT_1","Fluorescent 2":"FLUORESCENT_2","Fluorescent 3":"FLUORESCENT_3",
    "Incandescent":"INCANDESCENT","Underwater":"UNDERWATER"}
GR={"Strong":"STRONG (size unspecified)","Weak":"WEAK (size unspecified)","Off":"OFF"}
DR={"DR100":100,"DR200":200,"DR400":400,"DR-Auto":"AUTO"}
# Exact numeric cross-check of nine top entries against primary source pages.
# Value order: film, DR, highlight, shadow, color, sharpness, NR, grain, WB, R, B, Kelvin.
TOP_DATA=[
 ("2017/10/21/my-fujifilm-x100f-vintage-kodachrome-film-simulation-recipe/",1,("Classic Chrome","DR200",4,-2,4,1,-3,"Strong","Auto",2,-4,None)),
 ("2020/04/16/my-fujifilm-x-t30-kodak-gold-200-film-simulation-recipe/",2,("Classic Chrome","DR-Auto",-2,1,3,-2,-4,"Strong","Daylight",4,-5,None)),
 ("2017/08/27/my-fujifilm-x100f-classic-chrome-film-simulation-recipe/",3,("Classic Chrome","DR200",-1,1,2,2,-2,"Weak","Auto",1,-1,None)),
 ("2018/08/19/my-fujifilm-x-pro2-kodachrome-ii-film-simulation-recipe/",5,("Classic Chrome","DR200",1,2,-1,1,-3,"Weak","Auto",3,-4,None)),
 ("2018/04/25/my-fujifilm-x100f-cinestill-800t-film-simulation-recipe/",6,("Pro Neg. Std","DR200",3,1,-1,1,-3,"Strong","Kelvin",0,0,3200)),
 ("2022/11/08/fujifilm-x-t30-x-t3-x-trans-iii-film-simulation-recipe-classic-kodak/",7,("Classic Chrome","DR400",-2,1,4,-1,-4,"Strong","Shade",-1,2,None)),
 ("2018/02/03/my-fujifilm-x100f-fujicolor-superia-800-film-simulation-recipe-pro-neg-std/",8,("Pro Neg. Std","DR200",1,2,4,1,-3,"Strong","Auto",-2,-3,None)),
 ("2020/08/24/fujifilm-x-t20-x-trans-iii-x-t30-film-simulation-recipe-kodak-ultramax/",9,("Classic Chrome","DR400",2,2,4,2,-4,"Strong","Auto",1,-6,None)),
 ("2018/06/16/my-fujifilm-x100f-kodak-ektar-100-film-simulation-recipe/",10,("Astia","DR-Auto",1,3,4,1,-3,"Off","Auto",3,-2,None)),
]
TOP_URL={"https://fujixweekly.com/"+path:(rank,values) for path,rank,values in TOP_DATA}
# Requested hottest looks from all-sensor rankings, explicitly approximate.
ADAPT={
 "https://fujixweekly.com/2022/06/11/fujifilm-x-trans-iv-film-simulation-recipe-reggies-portra/":1,
 "https://fujixweekly.com/2020/05/27/my-fujifilm-x100v-kodachrome-64-film-simulation-recipe/":2,
 "https://fujixweekly.com/2020/06/18/fujifilm-x100v-film-simulation-recipe-kodak-tri-x-400/":7}
TOP_KEYS=("film_simulation","dynamic_range","highlight","shadow","color","sharpness","high_iso_nr",
          "grain_roughness","white_balance","white_balance_red","white_balance_blue","wb_kelvin")
def fail_if(cond,msg):
    if cond:raise ValueError(msg)
def integer(v,lo,hi):
    if type(v) not in (int,float) or not lo<=v<=hi or int(v)!=v:raise ValueError("numeric range/step")
    return int(v)
def source_name(name,url):
    fixes={"Kodak Porta 160":"Kodak Portra 160","Fujicolor NPL 160 Tungste":"Fujicolor NPL 160 Tungsten",
           "Fujicolor Pro 400H Overex":"Fujicolor Pro 400H Overexposed","Kodachrome without Classi":"Kodachrome without Classic Chrome"}
    return fixes.get(name,name)
def category(name,film):
    n=name.casefold()
    if film.startswith(("ACROS","Monochrome")) or film=="Sepia":return "Black & White"
    if any(x in n for x in ("cine","tungsten","night","teal","blue","noir")):return "Cinema & Night"
    if any(x in n for x in ("portra","porta","pro 400h","160ns","astia","pro neg")):return "Portrait & Soft"
    if any(x in n for x in ("velvia","slide","ektar","ektachrome","yosemite","sensia","vivid")):return "Slide & Landscape"
    if any(x in n for x in ("kodak","kodachrome","kodacolor","gold","ultramax")):return "Kodak & Vintage"
    return "Street & Everyday"
def normalize(x,kelvins):
    r=x["ofr"];url=x["source_url"]
    fail_if(not x.get("reviewed") or r.get("v")!=1 or r.get("name")!=x["name"] or r.get("source_url")!=url
            or r.get("sensors")!=x["sensors"] or r.get("film_simulation")!=x["film_sim"],"provider metadata")
    fail_if(urlsplit(url).scheme!="https" or urlsplit(url).hostname!="fujixweekly.com","source domain")
    film=FM[r["film_simulation"]];mode=WM[r["white_balance"]];grain=GR[r["grain_roughness"]];dr=DR[r["dynamic_range"]]
    red=integer(r["white_balance_red"],-9,9);blue=integer(r["white_balance_blue"],-9,9)
    kelvin=r.get("wb_kelvin") if mode=="KELVIN" else None
    fail_if(mode=="KELVIN" and (type(kelvin) is not int or kelvin not in kelvins),"non-discrete Kelvin")
    fail_if(r.get("d_range_priority") not in ("Off",None),"DR priority unsupported")
    mono=film.startswith(("ACROS","Monochrome")) or film=="Sepia"
    color=None if mono else integer(r.get("color"),-4,4)
    core={"film_simulation":film,"dynamic_range":dr,"grain_effect":grain,
        "highlight_tone":integer(r.get("highlight"),-2,4),"shadow_tone":integer(r.get("shadow"),-2,4),
        "color":color,"sharpness":integer(r.get("sharpness"),-4,4),"noise_reduction":integer(r.get("high_iso_nr"),-4,4),
        "white_balance":{"mode":mode,"kelvin":kelvin,"R":red,"B":blue}}
    differences={}
    for k in ("color_chrome_effect","color_chrome_fx_blue"):
        if r.get(k) not in ("Off",None):differences[k]={"source":r[k],"X100F":"unavailable, omitted"}
    if r.get("clarity") not in (None,0):differences["clarity"]={"source":r["clarity"],"X100F":"unavailable, omitted"}
    if r.get("grain_size")=="Large":differences["grain_size"]={"source":"Large","X100F":"size unavailable"}
    for k in ("monochromatic_color_warm_cool","monochromatic_color_magenta_green"):
        if r.get(k,0)!=0:differences[k]={"source":r[k],"X100F":"unavailable, omitted"}
    fail_if(bool(differences) and url not in ADAPT,"non-neutral unavailable feature")
    # Older sensor recipe dial values fit, but output color differs by sensor.
    explicit_iii="X-Trans III" in x["sensors"] or url in TOP_URL
    compat="adapted_missing_features" if differences else "source_XTransIII_compatible" if explicit_iii else "other_sensor_dials_fit_X100F"
    # Filter apparent provider label mismatch in the older grouped article.
    fail_if(x["name"]=="Classic Chrome" and film!="Classic Chrome","source label mismatch")
    rank=TOP_URL.get(url,(None,None))[0]
    if rank is not None:fail_if(tuple(r.get(k) for k in TOP_KEYS)!=TOP_URL[url][1],"primary source value mismatch")
    gaps=[]
    if mode=="KELVIN" and kelvin!=5000:gaps.append("white_balance.kelvin: current ZQF1 packer only 5000 K")
    if abs(red)>6:gaps.append("white_balance.R: current ZQF1 packer limited to +/-6")
    if abs(blue)>6:gaps.append("white_balance.B: current ZQF1 packer limited to +/-6")
    name=source_name(x["name"],url)
    if name in ("Eterna","Classic Negative","Eterna Bleach Bypass","Faux Classic Chrome"):
        name+=" (X100F look)"
    if differences:name+=" (X100F approx)"
    settings={**core,"schema":"ziquikaat.x100f.recipe.v1","manual_settings_complete":True,
      "portable_complete":not gaps,"unresolved_fields":gaps,"camera_apply_authorized":False,
      "source":{"name":x["name"],"url":url,"attribution":x["source_attribution"],"sensor_generations":x["sensors"],
                "provider_snapshot":SOURCE,"provider_sha256":SOURCE_SHA,"provider_recipe_hash":r["hash"],
                "primary_values_crosschecked":rank is not None,"popularity_XTransIII_2024_rank":rank,
                "popularity_all_sensors_2025_rank":ADAPT.get(url),
                "popularity_source":TOP if rank is not None else POPULAR_2025 if url in ADAPT else None},
      "compatibility":compat,"adaptation_notes":differences,"recipe_name_is_not_native_simulation":name.endswith(" (X100F look)"),
      "shooting_guidance":{"iso":r.get("x_iso"),"exposure_compensation_ev_provider":r.get("x_exposure_comp"),
                          "manual_only":True,"dr200_requires_min_iso":400,"dr400_requires_min_iso":800},
      "native_apply_status":"not_qualified"}
    if url.endswith("/my-fujifilm-x100f-cinestill-800t-film-simulation-recipe/"):
        settings["shooting_guidance"]["highlight_alternative_bright_light"]=2
    return {"name":name,"category":category(name,film),"settings":settings},canonical(core)
def curate(data,kelvins,reserved=()):
    fail_if(hashlib.sha256(data).hexdigest()!=SOURCE_SHA,"source snapshot hash")
    obj=json.loads(data);fail_if(obj["count"]!=340 or len(obj["recipes"])!=340,"unexpected source count")
    candidates=[];rejected=collections.Counter()
    for x in obj["recipes"]:
        try:
            recipe,key=normalize(x,kelvins)
        except (ValueError,KeyError,TypeError) as e:
            rejected[str(e)[:120]]+=1;continue
        s=recipe["settings"];src=s["source"];rank=src["popularity_XTransIII_2024_rank"];all_rank=src["popularity_all_sensors_2025_rank"]
        # Prioritize verified popular III recipes, then popular clearly
        # labeled approximations, then III, then other supported dial sets.
        priority=(0,rank) if rank is not None else (1,all_rank) if all_rank is not None else (
            2 if s["compatibility"]=="source_XTransIII_compatible" else 3,
            0 if s["portable_complete"] else 1)
        candidates.append((priority,src["url"],recipe,key))
    candidates.sort(key=lambda t:(t[0],t[2]["name"].casefold(),t[1]))
    used=set();names=set();seen_ids=set(reserved);items=[];dupes=0
    for _,url,r,key in candidates:
        if key in used:dupes+=1;continue
        used.add(key)
        if len(items)>=100:continue
        name=r["name"]
        if name.casefold() in names:
            year=urlsplit(url).path.split("/")[1]
            sensor=r["settings"]["source"]["sensor_generations"][0].replace("X-Trans ","XT")
            name=f"{name} [{sensor} {year}]"
            if name.casefold() in names:name+=f" {len(items)+1}"
        fail_if(name.casefold() in names or len(name.encode("utf-8"))>80,"name collision/length")
        names.add(name.casefold());r["name"]=name
        ident=next(i for i in range(1,256) if i not in seen_ids)
        seen_ids.add(ident);r["id"]=ident;items.append(r)
    fail_if(len(items)!=100,"not enough distinct eligible recipes")
    fail_if(sum(x["settings"]["source"]["primary_values_crosschecked"] for x in items)!=9,"missing top recipe")
    validate(items)
    return items,{"candidates":len(candidates),"unique_numeric_candidates":len(used),"duplicate_numeric_candidates":dupes,"rejected":dict(rejected)}
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ("source","image","stock","backup_json","backup_dat","vault"):ap.add_argument("--"+n,type=Path,required=True)
    ap.add_argument("--preview",action="store_true")
    q=ap.parse_args()
    protected={q.source:SOURCE_SHA,q.image:SHA,q.stock:DAT,ROOT/"standalone/recipe_pack.py":PACK}
    for p,h in protected.items():fail_if(digest(p)!=h,"input identity mismatch")
    raw=q.image.read_bytes();kelvins={row[3] for row in conversion_rows(raw,0x1af)[1]}
    fail_if(len(kelvins)!=31,"stock Kelvin table")
    old=json.loads(q.backup_json.read_text(encoding="utf-8-sig"))
    fail_if(convert_backup(q.backup_dat.read_bytes())!=old or len(old)!=7,"backup reference mismatch")
    protected.update({p:digest(p) for p in (q.backup_json,q.backup_dat)})
    # Only a fresh vault is initialized; never replace an existing vault.
    fail_if(q.vault.exists(),"vault exists; no overwrite")
    items,report=curate(q.source.read_bytes(),kelvins,{x["id"] for x in old})
    ready=[r for r in items if r["settings"]["portable_complete"]]
    for r in items:
        try:encode_record(r);accepted=True
        except (ValueError,TypeError,KeyError):accepted=False
        fail_if(accepted!=r["settings"]["portable_complete"],"packer readiness mismatch")
    merged=old+items;validate(merged)
    payload=pack(old+ready)
    count=int.from_bytes(payload[8:10],"little");fail_if(count!=len(old)+len(ready),"packed count")
    report.update(new_recipes=len(items),preserved_originals=len(old),total_vault=len(merged),
       packable_community=len(ready),manual_only_community=len(items)-len(ready),
       compatibility=dict(collections.Counter(r["settings"]["compatibility"] for r in items)),
       by_category=dict(collections.Counter(r["category"] for r in items)),
       top_9_checked=9,packable_combined=count,packed_bytes=len(payload),
       native_adapter_qualified=False,hardware="NOT_RUN",camera_write=False,sd_write=False,
       actual_inputs_unchanged=all(digest(p)==h for p,h in protected.items()))
    fail_if(not report["actual_inputs_unchanged"],"source modified")
    print(json.dumps(report,indent=2,ensure_ascii=True))
    for r in items:print(r["id"],r["name"].encode("ascii","backslashreplace").decode(),r["settings"]["compatibility"],"PACK" if r["settings"]["portable_complete"] else "STAGED")
    if q.preview:return
    q.vault.mkdir(parents=True,exist_ok=False)
    v=Vault(q.vault);v.save(merged)
    fail_if(v.load()["recipes"]!=merged or v.status()["state"]!="redundant","vault readback failure")
    write_new_file(q.vault/"community-100.json",canonical(items)+b"\n")
    write_new_file(q.vault/"host-compatible.zqf",payload)
    write_new_file(q.vault/"collection-report.json",json.dumps(report,indent=2).encode("utf-8")+b"\n")
    fail_if((q.vault/"host-compatible.zqf").read_bytes()!=payload or json.loads((q.vault/"community-100.json").read_text(encoding="utf-8"))!=items,"output readback")
    fail_if(not all(digest(p)==h for p,h in protected.items()),"source modified")
    print("VAULT AND PACK READBACK PASS",v.status())
if __name__=="__main__":main()
