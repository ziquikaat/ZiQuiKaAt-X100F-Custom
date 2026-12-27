"""Automated tests for the zero-firmware public ZiQuiKaAt FujiOS X100F 2.12 builder.

Covers:
  1. Python builder/build_card.py (.zqpatch integrity, method4 LZ round-trip & edge
     cases, fail-closed rejection of invalid FPUPDATE.DAT, zero-cleared copy_runs).
  2. Exact JavaScript engine embedded in ZiQuiKaAt-FujiOS-Builder.html executed via
     Node.js (pure-JS SHA-256 vs OpenSSL, method4 LZ parity, fail-closed DAT check,
     no external script/CSS network loads).
  3. Repo hygiene: card/SHA256SUMS, firmware.tsv, builder/SOURCE.txt consistency.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

from builder import build_card

REPO_ROOT = Path(__file__).resolve().parent.parent
PATCH_PATH = REPO_ROOT / "builder" / "ziquikaat-x100f-212-v2.zqpatch"
HTML_PATH = REPO_ROOT / "ZiQuiKaAt-FujiOS-Builder.html"


def make_method4_stream(body: bytes, unpacked_size: int) -> bytes:
    packed = 20 + len(body)
    pages = (packed + 0x3FFF) // 0x4000
    return struct.pack("<5I", unpacked_size, packed, pages, 0x4000, 4) + body


def extract_html_script(html_path: Path) -> str:
    text = html_path.read_text(encoding="utf-8")
    m = re.search(r"<script>\n(.*?)\n</script>", text, flags=re.S)
    if not m:
        raise AssertionError("Embedded <script> block not found in HTML builder")
    return m.group(1)


class TestPublicBuilderPython(unittest.TestCase):
    def test_patch_loads_and_stock_menu_prefixes_are_zeroed(self) -> None:
        header, blobs = build_card.load_patch(PATCH_PATH)
        self.assertEqual(header["firmware_id"], "x100f-212")
        self.assertEqual(len(header["regions"]), 10)
        self.assertEqual(len(header["bss"]), 5)
        self.assertEqual(len(header["sd_boot_edits"]), 9)
        self.assertEqual(len(header["copy_runs"]), 6)
        self.assertEqual(len(header["mod_word_edits"]), 5)
        self.assertEqual(len(blobs["xpp_preloaded"]), 80)
        self.assertEqual(len(blobs["early_led"]), 472)

        # Every stock menu table prefix inside Region B MUST be zeroed in the patch
        reg_b = blobs["region_b"]
        reg_b_base = header["blobs"]["region_b"]["address"]
        for dst, _src, ln in header["copy_runs"]:
            off = dst - reg_b_base
            self.assertGreaterEqual(off, 0)
            self.assertLessEqual(off + ln, len(reg_b))
            self.assertEqual(
                reg_b[off : off + ln],
                b"\x00" * ln,
                f"Stock menu bytes leaked at copy_run 0x{dst:08x}",
            )

    def test_method4_decompress_literals_matches_and_rle(self) -> None:
        # 4-byte literal "ABCD", then overlapping RLE match dist=2, len=6 -> "CDCDCD",
        # then non-overlapping match dist=10, len=4 -> "ABCD"
        # Match encoding: cmd = 0x80 | (dist >> 4), b2 = ((dist & 0xF) << 4) | len
        body = bytes([
            4, ord("A"), ord("B"), ord("C"), ord("D"),
            0x80, (2 << 4) | 6,
            0x80, (10 << 4) | 4,
        ])
        stream = make_method4_stream(body, 14)
        self.assertEqual(build_card.decompress_method4(stream), b"ABCDCDCDCDABCD")

    def test_method4_rejects_corrupt_streams(self) -> None:
        with self.assertRaises(build_card.BuildError):
            build_card.decompress_method4(b"short")
        bad_method = struct.pack("<5I", 4, 25, 1, 0x4000, 3) + bytes([4, 1, 2, 3, 4])
        with self.assertRaises(build_card.BuildError):
            build_card.decompress_method4(bad_method)
        # Zero-length literal token must fail closed
        bad_zero = make_method4_stream(bytes([0]), 0)
        with self.assertRaises(build_card.BuildError):
            build_card.decompress_method4(bad_zero)
        # Out-of-range distance must fail closed
        bad_dist = make_method4_stream(bytes([1, 0x41, 0x80, (5 << 4) | 2]), 3)
        with self.assertRaises(build_card.BuildError):
            build_card.decompress_method4(bad_dist)

    def test_build_from_dat_rejects_wrong_input(self) -> None:
        header, blobs = build_card.load_patch(PATCH_PATH)
        with self.assertRaises(build_card.BuildError):
            build_card.build_from_dat(b"not-a-firmware", header, blobs, verbose=False)

    def test_metadata_files_consistent(self) -> None:
        header, _ = build_card.load_patch(PATCH_PATH)
        sums = (REPO_ROOT / "card" / "SHA256SUMS").read_text(encoding="utf-8")
        self.assertIn(f"{header['ffsys']['sha256']}  ffsys.bin", sums)
        self.assertIn(f"{header['final_ffboot_sha256']}  ffboot.bin", sums)

        tsv = (REPO_ROOT / "firmware.tsv").read_text(encoding="utf-8")
        self.assertIn(header["source"]["sha256"], tsv)
        self.assertIn(str(header["source"]["size"]), tsv)

        src_txt = (REPO_ROOT / "builder" / "SOURCE.txt").read_text(encoding="utf-8")
        for rel in (
            "builder/build_card.py",
            "builder/ziquikaat-x100f-212-v2.zqpatch",
            "ZiQuiKaAt-FujiOS-Builder.html",
        ):
            digest = hashlib.sha256((REPO_ROOT / rel).read_bytes()).hexdigest()
            self.assertIn(f"{digest}  {rel}", src_txt)

    def test_html_has_no_external_scripts_or_stylesheets(self) -> None:
        html = HTML_PATH.read_text(encoding="utf-8")
        self.assertNotRegex(html, r'<script[^>]+src=')
        self.assertNotRegex(html, r'<link[^>]+rel=["\']stylesheet')
        self.assertNotIn("@import", html)


@unittest.skipUnless(shutil.which("node"), "node not installed")
class TestPublicBuilderHTMLJS(unittest.TestCase):
    def test_embedded_js_sha256_method4_and_fail_closed(self) -> None:
        js_code = extract_html_script(HTML_PATH)
        with tempfile.TemporaryDirectory() as td:
            eng_path = Path(td) / "engine.js"
            eng_path.write_text(js_code, encoding="utf-8")
            harness = r"""
const assert = require('assert');
const crypto = require('crypto');
const eng = require(process.argv[1]);

(async () => {
  // 1. Pure-JS SHA-256 matches OpenSSL across tricky block boundaries + 1 MiB
  for (const len of [0, 1, 55, 56, 63, 64, 65, 127, 128, 4096, 1024 * 1024]) {
    const buf = Buffer.alloc(len);
    for (let i = 0; i < len; i++) buf[i] = (i * 31 + 17) & 0xff;
    const expected = crypto.createHash('sha256').update(buf).digest('hex');
    const gotPure = eng.sha256Pure(new Uint8Array(buf.buffer, buf.byteOffset, buf.byteLength));
    const gotAsync = await eng.sha256Hex(new Uint8Array(buf.buffer, buf.byteOffset, buf.byteLength));
    assert.strictEqual(gotPure, expected, 'sha256Pure mismatch at len=' + len);
    assert.strictEqual(gotAsync, expected, 'sha256Hex mismatch at len=' + len);
  }

  // 2. Method-4 LZ parity (literal + overlapping RLE + non-overlapping match)
  const body = Buffer.from([4, 65, 66, 67, 68, 0x80, (2 << 4) | 6, 0x80, (10 << 4) | 4]);
  const hdr = Buffer.alloc(20);
  hdr.writeUInt32LE(14, 0);
  hdr.writeUInt32LE(20 + body.length, 4);
  hdr.writeUInt32LE(1, 8);
  hdr.writeUInt32LE(0x4000, 12);
  hdr.writeUInt32LE(4, 16);
  const dec = eng.decompressMethod4(new Uint8Array(Buffer.concat([hdr, body])));
  assert.strictEqual(Buffer.from(dec).toString('ascii'), 'ABCDCDCDCDABCD');

  // 3. Fail-closed on wrong DAT
  let threw = false;
  try {
    await eng.buildFromDat(new Uint8Array([1, 2, 3, 4]));
  } catch (e) {
    threw = true;
  }
  assert.strictEqual(threw, true, 'buildFromDat must reject wrong input');

  // 4. Optional full bit-exact baseline -> v5 check when ZIQUIKAAT_TEST_BASELINE is set
  const basePath = process.env.ZIQUIKAAT_TEST_BASELINE;
  if (basePath) {
    const fs = require('fs');
    const raw = fs.readFileSync(basePath);
    const u8 = new Uint8Array(raw.buffer, raw.byteOffset, raw.byteLength);
    const { ffboot, ffbootSha } = await eng.applyModLayer(u8);
    assert.strictEqual(ffboot.length, 44969984);
    assert.strictEqual(ffbootSha, eng.PATCH.final_ffboot_sha256);
    console.log('JS_EXACT_V5_PASS=' + ffbootSha);
  }
  console.log('JS_TESTS_PASS');
})().catch((e) => { console.error(e); process.exit(1); });
"""
            res = subprocess.run(
                ["node", "-e", harness, str(eng_path)],
                capture_output=True,
                text=True,
                env=os.environ.copy(),
            )
            self.assertEqual(res.returncode, 0, f"Node harness failed:\n{res.stderr}\n{res.stdout}")
            self.assertIn("JS_TESTS_PASS", res.stdout)

    def test_recipe_editor_js_zip_and_c99_parser_parity(self) -> None:
        if not shutil.which("node") or not shutil.which("gcc"):
            self.skipTest("node or gcc not installed")
        import zipfile

        script = extract_html_script(HTML_PATH)
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            eng_path = td_path / "engine.js"
            zip_path = td_path / "RECIPE.zip"
            eng_path.write_text(script, encoding="utf-8")

            harness = r"""
const assert = require('assert');
const fs = require('fs');
const eng = require(process.argv[1]);
const R = eng.RecipeEngine;
assert.ok(R, 'RecipeEngine must be exported');

// 1. Validation checks: bad 8.3 filename, duplicate, >50 files, out-of-range values
const bad = Object.assign(R.defaultRecipe(1), { filename: 'too long name!.txt', wb_r: 12, kelvin: 1000, wb: 'KELVIN' });
const bv = R.validateRecipe(bad, [bad], 0);
assert.strictEqual(bv.ok, false);
assert.ok(bv.errors.includes('FILE_83'));
assert.ok(bv.errors.includes('WBR_RANGE'));
assert.ok(bv.errors.includes('KELVIN_RANGE'));

const over50 = Array.from({ length: 51 }, (_, i) => R.defaultRecipe(i + 1));
const ov = R.validateRecipeList(over50);
assert.strictEqual(ov.ok, false);
assert.ok(ov.listErrors.includes('LIST_MAX50'));

// 2. Build 5 valid recipes covering all 5 custom FilmSims + Kelvin + stock WB + edge bounds
const recs = [
  { filename: '01.TXT', name: 'Classic Neg Street', desc: 'NC street test', film: 'CLASSIC_NEG', wb: 'DAYLIGHT', kelvin: 5500, wb_r: 3, wb_b: -4, highlight: -2, shadow: 4, color: 2, sharpness: -1, nr: -4, dr: '200', grain: 'WEAK' },
  { filename: '02.TXT', name: 'Eterna Cinema', desc: '', film: 'ETERNA', wb: 'KELVIN', kelvin: 5400, wb_r: -2, wb_b: 2, highlight: -1, shadow: -2, color: -3, sharpness: -2, nr: 4, dr: '400', grain: 'OFF' },
  { filename: '03.TXT', name: 'Bleach Grit', desc: 'EB silver grit', film: 'ETERNA_BLEACH', wb: 'SHADE', kelvin: 5500, wb_r: 9, wb_b: -9, highlight: 4, shadow: 3, color: -4, sharpness: 4, nr: 0, dr: '100', grain: 'STRONG' },
  { filename: '04.TXT', name: 'Nostalgic 70s', desc: 'NN warm amber', film: 'NOSTALGIC_NEG', wb: 'INCANDESCENT', kelvin: 5500, wb_r: 4, wb_b: -5, highlight: 0, shadow: 1, color: 3, sharpness: 0, nr: -2, dr: 'AUTO', grain: 'WEAK' },
  { filename: '05.TXT', name: 'Reala Ace True', desc: 'RA true color', film: 'REALA_ACE', wb: 'AUTO', kelvin: 5500, wb_r: 0, wb_b: 0, highlight: 1, shadow: -1, color: 0, sharpness: 2, nr: -1, dr: '200', grain: 'OFF' },
];
const lv = R.validateRecipeList(recs);
assert.strictEqual(lv.ok, true, 'Valid 5 recipes failed: ' + JSON.stringify(lv));

// Round-trip JS format -> JS parse
for (const r of recs) {
  const txt = R.formatRecipeTxt(r);
  const { recipe: p, parsedFields } = R.parseRecipeTxt(txt, r.filename);
  assert.ok(parsedFields >= 10);
  assert.strictEqual(p.name, r.name);
  assert.strictEqual(p.film, r.film);
  assert.strictEqual(p.wb, r.wb);
  assert.strictEqual(p.wb_r, r.wb_r);
  assert.strictEqual(p.wb_b, r.wb_b);
  assert.strictEqual(p.highlight, r.highlight);
  assert.strictEqual(p.shadow, r.shadow);
  assert.strictEqual(p.color, r.color);
  assert.strictEqual(p.sharpness, r.sharpness);
  assert.strictEqual(p.nr, r.nr);
  assert.strictEqual(p.dr, r.dr);
  assert.strictEqual(p.grain, r.grain);
}

const zipBytes = R.buildRecipeZip(recs);
fs.writeFileSync(process.argv[2], Buffer.from(zipBytes));
console.log('RECIPE_JS_ZIP_PASS');
"""
            res = subprocess.run(
                ["node", "-e", harness, str(eng_path), str(zip_path)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, f"Recipe JS failed:\n{res.stderr}\n{res.stdout}")
            self.assertIn("RECIPE_JS_ZIP_PASS", res.stdout)

            # 3. Verify ZIP archive via Python stdlib zipfile
            with zipfile.ZipFile(zip_path, "r") as zf:
                self.assertIsNone(zf.testzip(), "Corrupt ZIP CRC-32")
                names = zf.namelist()
                self.assertEqual(
                    names,
                    ["RECIPE/INDEX.TXT", "RECIPE/01.TXT", "RECIPE/02.TXT", "RECIPE/03.TXT", "RECIPE/04.TXT", "RECIPE/05.TXT"],
                )
                zf.extractall(td_path)

            # 4. Feed exact unzipped .TXT files into the REAL C99 camera firmware parser!
            c_harness = td_path / "check_c99.c"
            c_harness.write_text(
                """
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "x100f_v2_sd_recipes.h"

static void load_file(const char *path, char *buf, size_t max_len) {
    FILE *f = fopen(path, "rb");
    assert(f != NULL);
    size_t n = fread(buf, 1, max_len - 1, f);
    fclose(f);
    buf[n] = '\\0';
    assert(n < ZQV2_READ_BUF_SIZE);
}

int main(int argc, char **argv) {
    char buf[ZQV2_READ_BUF_SIZE];
    zqv2_recipe_t r;
    assert(argc == 6);

    load_file(argv[1], buf, sizeof(buf));
    assert(zqv2_parse_recipe_text(buf, "01", &r) == 1);
    assert(strcmp(r.name, "Classic Neg Street") == 0);
    assert(r.film_sim == ZQV2_FS_CLASSIC_NEG);
    assert(r.wb_mode == 1u && r.wb_r == 3 && r.wb_b == -4);
    assert(r.highlight == -2 && r.shadow == 4 && r.color == 2 && r.sharpness == -1 && r.nr == -4);
    assert(r.dr_mode == 2u && r.grain == 1u);

    load_file(argv[2], buf, sizeof(buf));
    assert(zqv2_parse_recipe_text(buf, "02", &r) == 1);
    assert(r.film_sim == ZQV2_FS_ETERNA);
    assert(r.wb_mode == 8u && r.kelvin == 5400u && r.wb_r == -2 && r.wb_b == 2);
    assert(r.dr_mode == 3u && r.grain == 0u);

    load_file(argv[3], buf, sizeof(buf));
    assert(zqv2_parse_recipe_text(buf, "03", &r) == 1);
    assert(r.film_sim == ZQV2_FS_ETERNA_BLEACH);
    assert(r.wb_mode == 2u && r.wb_r == 9 && r.wb_b == -9 && r.grain == 2u);

    load_file(argv[4], buf, sizeof(buf));
    assert(zqv2_parse_recipe_text(buf, "04", &r) == 1);
    assert(r.film_sim == ZQV2_FS_NOSTALGIC_NEG);
    assert(r.wb_mode == 6u && r.dr_mode == 0u);

    load_file(argv[5], buf, sizeof(buf));
    assert(zqv2_parse_recipe_text(buf, "05", &r) == 1);
    assert(r.film_sim == ZQV2_FS_REALA_ACE);
    assert(r.wb_mode == 0u && r.sharpness == 2 && r.nr == -1);

    puts("C99_RECIPE_PARITY_PASS");
    return 0;
}
""",
                encoding="utf-8",
            )
            c_bin = td_path / "check_c99"
            comp = subprocess.run(
                [
                    "gcc", "-std=c99", "-Wall", "-Wextra", "-Werror",
                    "-I", str(REPO_ROOT / "standalone"),
                    str(REPO_ROOT / "standalone" / "x100f_v2_sd_recipes.c"),
                    str(c_harness),
                    "-o", str(c_bin),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(comp.returncode, 0, f"gcc failed:\n{comp.stderr}")
            run_c = subprocess.run(
                [str(c_bin)] + [str(td_path / "RECIPE" / f"0{i}.TXT") for i in range(1, 6)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(run_c.returncode, 0, f"C99 parity failed:\n{run_c.stderr}\n{run_c.stdout}")
            self.assertIn("C99_RECIPE_PARITY_PASS", run_c.stdout)

    def test_smart_paste_and_isp_lab_zqi1_c99_parity(self) -> None:
        if not shutil.which("node") or not shutil.which("gcc"):
            self.skipTest("node or gcc not installed")
        import zipfile

        script = extract_html_script(HTML_PATH)
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            eng_path = td_path / "engine.js"
            zip_path = td_path / "FILMSIM.zip"
            eng_path.write_text(script, encoding="utf-8")

            harness = r"""
const assert = require('assert');
const fs = require('fs');
const eng = require(process.argv[1]);
const R = eng.RecipeEngine;
const I = eng.IspLabEngine;
assert.ok(I, 'IspLabEngine must be exported');

// 1. Fuji X Weekly Smart Paste test
const fxw = `Kodak Portra 400
Film Simulation: Classic Negative
Dynamic Range: DR400
Highlight: -1 / Shadow: +2 / Color: +2 / Noise Reduction: -4 / Sharpening: -2
Grain Effect: Weak
Color Chrome Effect: Strong
Color Chrome FX Blue: Weak
White Balance: Daylight, +3 Red & -5 Blue`;
const { recipe, hits } = R.parseFujiXWeeklyText(fxw);
assert.ok(hits >= 10, 'hits=' + hits);
assert.strictEqual(recipe.name, 'Kodak Portra 400');
assert.strictEqual(recipe.film, 'CLASSIC_NEG');
assert.strictEqual(recipe.dr, '400');
assert.strictEqual(recipe.highlight, -1);
assert.strictEqual(recipe.shadow, 2);
assert.strictEqual(recipe.color, 2);
assert.strictEqual(recipe.nr, -4);
assert.strictEqual(recipe.sharpness, -2);
assert.strictEqual(recipe.grain, 'WEAK');
assert.strictEqual(recipe.chrome_red, 'STRONG');
assert.strictEqual(recipe.chrome_blue, 'WEAK');
assert.strictEqual(recipe.wb, 'DAYLIGHT');
assert.strictEqual(recipe.wb_r, 3);
assert.strictEqual(recipe.wb_b, -5);

// 2. Pack all 5 appended SD slots (01..05.ISP, 192-byte ZQI2 with custom names) into FILMSIM.zip
const blobs = {
  "01": I.packIspBlob(I.buildProfileFromParams(I.ISP_PRESETS.portra400), "KODAK PORTRA 400"),
  "02": I.packIspBlob(I.buildProfileFromParams(I.ISP_PRESETS.cinestill800t), "CINESTILL 800T"),
  "03": I.packIspBlob(I.buildProfileFromParams(I.ISP_PRESETS.superia400), "SUPERIA 400"),
  "04": I.packIspBlob(I.buildProfileFromParams(I.ISP_PRESETS.v22_NN), "CUSTOM FILM 4"),
  "05": I.packIspBlob(I.buildProfileFromParams(I.ISP_PRESETS.v22_RA), "CUSTOM FILM 5"),
};
for (const b of Object.values(blobs)) assert.strictEqual(b.length, 192);
fs.writeFileSync(process.argv[2], Buffer.from(I.buildFilmSimZip(blobs)));
console.log('ISP_LAB_JS_PASS');
"""
            res = subprocess.run(["node", "-e", harness, str(eng_path), str(zip_path)], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, f"ISP Lab JS failed:\n{res.stderr}\n{res.stdout}")
            self.assertIn("ISP_LAB_JS_PASS", res.stdout)

            with zipfile.ZipFile(zip_path, "r") as zf:
                self.assertIsNone(zf.testzip())
                self.assertEqual(
                    zf.namelist(),
                    ["FILMSIM/01.ISP", "FILMSIM/02.ISP", "FILMSIM/03.ISP", "FILMSIM/04.ISP", "FILMSIM/05.ISP"],
                )
                zf.extractall(td_path)

            c_test = td_path / "check_isp.c"
            c_test.write_text(
                """
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "x100f_p2_filmsim.h"
int main(int argc, char **argv) {
    assert(argc == 6);
    for (int i = 0; i < 5; i++) {
        uint8_t buf[ZQP2_ISP_BLOB_V2_SIZE];
        FILE *f = fopen(argv[i + 1], "rb");
        assert(f != NULL);
        assert(fread(buf, 1, sizeof(buf), f) == sizeof(buf));
        fclose(f);
        assert(zqp2_load_isp_blob((uint8_t)(ZQP2_SIM_SD_FIRST + i), buf, sizeof(buf)) == 1);
        if (i == 0) assert(strcmp((const char *)&buf[164], "KODAK PORTRA 400") == 0);
    }
    assert(g_zqp2_sd_sim_count == 5u);
    puts("C99_ISP_BLOB_PARITY_PASS");
    return 0;
}
""",
                encoding="utf-8",
            )
            c_bin = td_path / "check_isp"
            comp = subprocess.run(
                [
                    "gcc", "-std=c99", "-Wall", "-Wextra", "-Werror",
                    "-I", str(REPO_ROOT / "standalone"),
                    str(REPO_ROOT / "standalone" / "x100f_p2_filmsim.c"),
                    str(c_test),
                    "-o", str(c_bin),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(comp.returncode, 0, f"gcc failed:\n{comp.stderr}")
            run_c = subprocess.run(
                [str(c_bin)] + [str(td_path / "FILMSIM" / f"0{i}.ISP") for i in range(1, 6)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(run_c.returncode, 0, f"C99 ISP parity failed:\n{run_c.stderr}\n{run_c.stdout}")
            self.assertIn("C99_ISP_BLOB_PARITY_PASS", run_c.stdout)


if __name__ == "__main__":
    unittest.main()
