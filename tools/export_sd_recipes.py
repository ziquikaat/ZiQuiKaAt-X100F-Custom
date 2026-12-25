#!/usr/bin/env python3
"""Export ZiQuiKaAt X100F Custom 50-pack and 107-pack JSON recipes into individual
SD-card `.txt` files for v2.0 `A:\\RECIPE\\` dynamic loading.

Outputs:
  - RECIPE/            : Ready-to-copy 50-recipe folder (50 individual .txt + INDEX.TXT)
  - RECIPE/pack-107/   : All 107 community recipes as individual .txt files (+ INDEX_ALL_107.TXT)
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_50 = REPO_ROOT / "recipe-library" / "active-50" / "x100f_50_pink_portrait_recipes_2026.json"
SRC_107 = REPO_ROOT / "recipe-library" / "vault-snapshot-107.json"
OUT_RECIPE = REPO_ROOT / "RECIPE"
OUT_107 = OUT_RECIPE / "pack-107"


def to_ascii(s: str, max_len: int = 24) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"\s+", " ", s).strip()
    return s[:max_len]


def safe_filename(idx: int, name: str) -> str:
    slug = to_ascii(name, 26)
    slug = re.sub(r"[^A-Za-z0-9]+", "_", slug).strip("_")
    if not slug:
        slug = f"Recipe_{idx:03d}"
    return f"{idx:03d}_{slug}.txt"


def norm_film(val: str) -> str:
    k = re.sub(r"[^A-Z0-9+]", "", val.upper())
    mapping = {
        "PROVIA": "PROVIA",
        "VELVIA": "VELVIA",
        "ASTIA": "ASTIA",
        "CLASSICCHROME": "CLASSIC_CHROME",
        "PRONEGHI": "PRO_NEG_HI",
        "PRONEGSTD": "PRO_NEG_STD",
        "ACROS": "ACROS",
        "ACROS+YE": "ACROS+YE",
        "ACROS+R": "ACROS+R",
        "ACROS+G": "ACROS+G",
        "MONOCHROME": "MONOCHROME",
        "SEPIA": "SEPIA",
    }
    return mapping.get(k, "PROVIA")


def norm_grain(val: str) -> str:
    u = str(val).upper()
    if "STRONG" in u:
        return "STRONG"
    if "WEAK" in u:
        return "WEAK"
    return "OFF"


def norm_dr(val) -> str:
    u = str(val).upper()
    if "400" in u:
        return "400"
    if "200" in u:
        return "200"
    if "AUTO" in u:
        return "AUTO"
    return "100"


def format_txt(
    name: str,
    film: str,
    wb: str,
    kelvin: int | None,
    wb_r: int,
    wb_b: int,
    hl: int,
    sh: int,
    col: int,
    sharp: int,
    nr: int,
    dr: str,
    grain: str,
    desc: str = "",
) -> str:
    lines = [f"name = {to_ascii(name, 24)}"]
    if desc:
        lines.append(f"desc = {to_ascii(desc, 28)}")
    lines.append(f"film = {film}")
    if kelvin is not None:
        lines.append(f"wb = {kelvin}K")
    else:
        lines.append(f"wb = {wb}")
    lines.append(f"wb_r = {wb_r:+d}")
    lines.append(f"wb_b = {wb_b:+d}")
    lines.append(f"highlight = {hl:+d}")
    lines.append(f"shadow = {sh:+d}")
    lines.append(f"color = {col:+d}")
    lines.append(f"sharpness = {sharp:+d}")
    lines.append(f"nr = {nr:+d}")
    lines.append(f"dr = {dr}")
    lines.append(f"grain = {grain}")
    return "\n".join(lines) + "\n"


def export_50(out_dir: Path) -> list[str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    recipes = json.loads(SRC_50.read_text(encoding="utf-8"))["recipes"]
    names: list[str] = []
    for idx, r in enumerate(recipes, start=1):
        s = r["settings"]
        wb_raw = str(s.get("WhiteBalance", "Auto"))
        m = re.match(r"^(\d{4,5})K?$", wb_raw.strip(), re.I)
        kelvin = int(m.group(1)) if m else None
        wb = "KELVIN" if kelvin else wb_raw.upper()
        txt = format_txt(
            name=r["name"],
            film=norm_film(str(s.get("FilmSimulation", "PROVIA"))),
            wb=wb,
            kelvin=kelvin,
            wb_r=int(s.get("WBShift_Red", 0)),
            wb_b=int(s.get("WBShift_Blue", 0)),
            hl=int(s.get("HighlightTone", 0)),
            sh=int(s.get("ShadowTone", 0)),
            col=int(s.get("Color", 0)),
            sharp=int(s.get("Sharpness", 0)),
            nr=int(s.get("NoiseReduction", 0)),
            dr=norm_dr(s.get("DynamicRange", "DR100")),
            grain=norm_grain(s.get("GrainEffect", "Off")),
        )
        fname = safe_filename(idx, r["name"])
        (out_dir / fname).write_text(txt, encoding="ascii")
        names.append(fname)
    (out_dir / "INDEX.TXT").write_text(
        "# ZiQuiKaAt X100F Custom v2.0 - 50 Active Recipes\n"
        "# Copy this RECIPE folder to the root of your FAT32 SD card.\n"
        + "\n".join(names)
        + "\n",
        encoding="ascii",
    )
    return names


def as_int(val, default: int = 0) -> int:
    if val is None:
        return default
    return int(val)


def export_107(out_dir: Path) -> list[str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    recipes = json.loads(SRC_107.read_text(encoding="utf-8"))["data"]["recipes"]
    names: list[str] = []
    for idx, r in enumerate(recipes, start=1):
        s = r["settings"]
        wb_obj = s.get("white_balance", {})
        if isinstance(wb_obj, dict):
            mode = str(wb_obj.get("mode") or "AUTO").upper()
            kelvin = wb_obj.get("kelvin")
            wb_r = as_int(wb_obj.get("R"), 0)
            wb_b = as_int(wb_obj.get("B"), 0)
        else:
            mode, kelvin, wb_r, wb_b = "AUTO", None, 0, 0
        txt = format_txt(
            name=r["name"],
            film=norm_film(str(s.get("film_simulation") or "PROVIA")),
            wb=mode,
            kelvin=as_int(kelvin) if kelvin is not None else None,
            wb_r=wb_r,
            wb_b=wb_b,
            hl=as_int(s.get("highlight_tone"), 0),
            sh=as_int(s.get("shadow_tone"), 0),
            col=as_int(s.get("color"), 0),
            sharp=as_int(s.get("sharpness"), 0),
            nr=as_int(s.get("noise_reduction"), 0),
            dr=norm_dr(s.get("dynamic_range", 100)),
            grain=norm_grain(s.get("grain_effect", "OFF")),
        )
        fname = safe_filename(idx, r["name"])
        (out_dir / fname).write_text(txt, encoding="ascii")
        names.append(fname)
    (out_dir / "INDEX_ALL_107.TXT").write_text(
        "# All 107 community recipes (camera loads up to 50 from RECIPE/INDEX.TXT)\n"
        + "\n".join(names)
        + "\n",
        encoding="ascii",
    )
    return names


def main() -> int:
    n50 = export_50(OUT_RECIPE)
    n107 = export_107(OUT_107)
    print(f"[OK] Exported {len(n50)} recipes -> {OUT_RECIPE.relative_to(REPO_ROOT)}/ (+ INDEX.TXT)")
    print(f"[OK] Exported {len(n107)} recipes -> {OUT_107.relative_to(REPO_ROOT)}/ (+ INDEX_ALL_107.TXT)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
