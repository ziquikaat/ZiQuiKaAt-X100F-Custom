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
PATCH_PATH = REPO_ROOT / "builder" / "ziquikaat-x100f-212-v5.zqpatch"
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
        self.assertEqual(len(header["mod_word_edits"]), 20)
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
            "builder/ziquikaat-x100f-212-v5.zqpatch",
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


if __name__ == "__main__":
    unittest.main()
