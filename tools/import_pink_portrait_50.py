"""Reproducible host-only import of owner-supplied 50 pink portrait recipes."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from standalone import recipe_pack_v2 as v2
from tools import preset_vault as vault

SOURCE = "x100f_50_pink_portrait_recipes_2026"
FIELDS = ("FilmSimulation","DynamicRange","HighlightTone","ShadowTone","Color",
          "Sharpness","NoiseReduction","GrainEffect","WhiteBalance","WBShift_Red",
          "WBShift_Blue","WBShift_FP1_Red","WBShift_FP1_Blue","ExposureCompensation")
COLUMNS = ("FilmSimulation","DynamicRange","Highlight","Shadow","Color","Sharpness",
           "NoiseReduction","Grain","WhiteBalance","WB_Shift_R","WB_Shift_B",
           "FP1_WB_R","FP1_WB_B","ExposureComp")
def require(condition, message):
    if not condition:
        raise ValueError(message)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)+"\n").encode("utf-8")

def build(json_raw, csv_raw):
    doc = vault.parse_json(json_raw)
    require(doc["camera_model"] == "FUJIFILM X100F" and doc["total_recipes"] == 50, "wrong source identity")
    records = doc["recipes"]
    reader = csv.DictReader(io.StringIO(csv_raw.decode("utf-8-sig")))
    require(tuple(reader.fieldnames or ()) == ("ID","Name","Style")+COLUMNS, "wrong CSV schema")
    rows = list(reader)
    require(len(records) == len(rows) == 50, "expected exactly 50 recipes")
    require([r["id"] for r in records] == list(range(1,51)), "IDs/order")
    require(len({r["name"] for r in records}) == 50, "duplicate name")
    recipes, changes = [], []
    for r, row in zip(records, rows):
        s = r["settings"]
        require(set(s) == set(FIELDS), "unexpected settings shape")
        require([str(r["id"]),r["name"],r["style_vi"]] == [row["ID"],row["Name"],row["Style"]], "CSV identity mismatch")
        require(all(str(s[f]) == row[c] for f,c in zip(FIELDS,COLUMNS)), "CSV settings mismatch")
        require(s["WBShift_FP1_Red"] == 20*s["WBShift_Red"] and s["WBShift_FP1_Blue"] == 20*s["WBShift_Blue"], "FP1 shift mismatch")
        wb = s["WhiteBalance"]
        requested = int(wb[:-1]) if wb.endswith("K") else None
        if requested is not None:
            require(2500 <= requested <= 10000, "out of Kelvin range")
            effective = min(v2.KELVIN, key=lambda k: (abs(k-requested),k))
            mode = "KELVIN"
            if effective != requested:
                changes.append(dict(id=r["id"],name=r["name"],requested_kelvin=requested,effective_kelvin=effective))
        else:
            mode = {"Auto":"AUTO","Daylight":"DAYLIGHT","Shade":"SHADE"}[wb]
            effective = None
        reasons = []
        if effective is not None and effective != 5000: reasons.append(v2.K_REASON)
        if abs(s["WBShift_Red"]) > 6: reasons.append(v2.R_REASON)
        if abs(s["WBShift_Blue"]) > 6: reasons.append(v2.B_REASON)
        settings = dict(schema="ziquikaat.x100f.recipe.v1",
          manual_settings_complete=True, portable_complete=not reasons,
          unresolved_fields=reasons,camera_apply_authorized=False,
          film_simulation=s["FilmSimulation"], dynamic_range=int(s["DynamicRange"][2:]),
          highlight_tone=s["HighlightTone"],shadow_tone=s["ShadowTone"],color=s["Color"],
          sharpness=s["Sharpness"],noise_reduction=s["NoiseReduction"],
          grain_effect={"Off":"OFF","Weak":"WEAK (size unspecified)","Strong":"STRONG (size unspecified)"}[s["GrainEffect"]],
          white_balance=dict(mode=mode,kelvin=effective,R=s["WBShift_Red"],B=s["WBShift_Blue"]),
          requested_kelvin=requested,exposure_compensation_recommendation=s["ExposureCompensation"],
          source_settings=s.copy())
        recipes.append(dict(id=r["id"],name=r["name"],category=r["style_vi"],settings=settings))
    snapshot = vault.envelope(1,recipes)
    pack = v2.pack(vault.decode(snapshot)["recipes"])
    require(len(pack)==4816, "unexpected pack size")
    report = dict(count=50,source_json_sha256=digest(json_raw),source_csv_sha256=digest(csv_raw),
        pack_sha256=digest(pack),snapshot_sha256=digest(snapshot),
        kelvin_policy="nearest verified discrete X100F value; ties choose lower Kelvin",
        kelvin_changes=changes,
        exposure_compensation="metadata only; not encoded in ZQF2",
        nonzero_exposure_recommendations=sum(r["settings"]["ExposureCompensation"]!="0" for r in records),
        camera_qualified=0,camera_apply_authorized=False)
    return {SOURCE+".json":json_raw,SOURCE+".csv":csv_raw,
            "vault-snapshot-50.json":snapshot,"host-extended-50.zqf":pack,
            "conversion-report.json":json_bytes(report)}

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json",type=Path,required=True)
    ap.add_argument("--csv",type=Path,required=True)
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--nearest-kelvin",action="store_true",required=True)
    a=ap.parse_args()
    files=build(a.json.read_bytes(),a.csv.read_bytes())
    manifest="".join(f"{digest(raw)}  {name}\n" for name,raw in sorted(files.items())).encode("ascii")
    files["SHA256SUMS.txt"]=manifest
    a.out.mkdir(exist_ok=False)
    for name,raw in files.items():
        path=a.out/name
        with path.open("xb") as f: f.write(raw)
        require(path.read_bytes()==raw,"readback")
    print(files["conversion-report.json"].decode())

if __name__=="__main__":
    main()
