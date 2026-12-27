#!/usr/bin/env python3
"""Export zero-firmware public ZiQuiKaAt X100F Custom X100F 2.12 SD card builder assets.

Generates deterministically from the compiled open-source v5 binary & openfugaku
GPL-2.0 recovery stubs (WITHOUT embedding a single Fujifilm firmware byte):
  - builder/ziquikaat-x100f-212-v5.zqpatch
  - builder/SOURCE.txt
  - card/SHA256SUMS
  - ZiQuiKaAt-FujiOS-Builder.html (100% standalone offline browser builder)

Security / Copyright Guardrails:
  1. Strips all 6 stock menu table prefixes (1,960 B total) from Region B into
     dynamic `copy_runs` copied on the end-user's computer from their own
     unpacked FPUPDATE.DAT.
  2. Verifies round-trip reconstruction via `builder/build_card.py:apply_mod_layer`
     reproduces the exact hardware-verified `ffboot.bin` SHA-256.
  3. Refuses to export if any unexpected byte diff exists outside the verified
     open-source regions/edits.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import struct
import subprocess
import sys
import zlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
from builder import build_card  # noqa: E402

RELEASE_NAME = "ZiQuiKaAt X100F Custom v2.4 (X100F 2.12 — ~1.03 MB Fast-Boot, Wi-Fi Web Share + Captive Portal + /FILMSIM/*.ISP)"
RELEASE_ID = "ziquikaat-x100f-212-v2"

# Official Fujifilm X100F Ver. 2.12 layout metadata from openfugaku/openfugaku-tools (GPL-2.0)
# catalog/recovery/recipes.generated.json ("x100f-212"). Pure numeric offsets/sizes/hashes only.
X100F_212_SOURCE = {
    "filename": "FPUPDATE.DAT",
    "size": 53_544_672,
    "sha256": "c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89",
}
X100F_212_FFSYS = {
    "dat_offset": 1132,
    "size": 2048,
    "sha256": "b1e52216d083b43b430b2abcb880ebf72ca055c0ff9623d23bc03bddcb539351",
    "words": [
        [0, 0xFFFFFFFF],
        [4, 0x00000000],
        [8, 0x55555555],
        [12, 0xAAAAAAAA],
    ],
}
X100F_212_RAM_SIZE = 44_969_984
X100F_212_FASTBOOT_SIZE = 1_081_344  # 0x00108000 (~1.03 MB)
X100F_212_STOCK_RAM_SHA256 = (
    "0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5"
)
X100F_212_BASELINE_SHA256 = (
    "bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358"
)
X100F_212_FINAL_V21_SHA256 = (
    "eaf389e602756ea8f5c2f3322a390ad075335f49ae6082461d86d0e3c6d54f17"
)

X100F_212_REGIONS = [
    {"name": "loader",        "address": 0,        "dat_offset": 131676,   "size": 262144,  "compression": "raw",     "decoded_size": 262144,  "sha256": "def96ff1b2984c1a5a38cbdffc0984ef2c674d47d50632a913d1c953bfccaf3e"},
    {"name": "section-table", "address": 9764864,  "dat_offset": 1180252,  "size": 1024,    "compression": "raw",     "decoded_size": 1024,    "sha256": "9582fa79f9c05261750725caf1f26e02441cae5550fdab949f25c619f13d56ef"},
    {"name": "section-0",     "address": 262144,   "dat_offset": 393820,   "size": 113408,  "compression": "raw",     "decoded_size": 113408,  "sha256": "3721aa21d38ef44caefc320e8c251ff4be12e36258e54dc2b3bae1c95f2af03f"},
    {"name": "section-1",     "address": 1966080,  "dat_offset": 19333724, "size": 4406416, "compression": "raw",     "decoded_size": 4406416, "sha256": "86162b5f00cb8651e9b99846e97a544961f5b2d662ab681c4007fdc51c0ff46f"},
    {"name": "section-2",     "address": 7274496,  "dat_offset": 25363036, "size": 590640,  "compression": "raw",     "decoded_size": 590640,  "sha256": "1767b5a2896fb32b294c1252b99ac302cb886d71a4c8ae4951114ec45d0af294"},
    {"name": "section-3",     "address": 9765888,  "dat_offset": 1245788,  "size": 236160,  "compression": "raw",     "decoded_size": 236160,  "sha256": "502356c9c66f2b7bcd14aded608cf86b23dedfe02f5487f782e4c2bc3d16d862"},
    {"name": "section-4",     "address": 10814464, "dat_offset": 1770076,  "size": 236160,  "compression": "raw",     "decoded_size": 236160,  "sha256": "d1e692ef8eb97154863251e5a4861d650f9adcda7c2edb1759243332a7c94a4e"},
    {"name": "section-5",     "address": 11866112, "dat_offset": 2294364,  "size": 2031616, "compression": "method4", "decoded_size": 4267284, "sha256": "4ec64967516c2a7cb92f13e4ef6c69c3636c55ae7d71afcbeb3f8ca9d70ad1a0"},
    {"name": "section-6",     "address": 20299776, "dat_offset": 4325980,  "size": 3866624, "compression": "method4", "decoded_size": 6746112, "sha256": "54def9a1e4bfa2f58df117119fab46ea8e45d0ea24a473243cb59441e9ce088c"},
    {"name": "section-7",     "address": 36675584, "dat_offset": 8192604,  "size": 8294400, "compression": "raw",     "decoded_size": 8294400, "sha256": "1fcc6b108314b58298a9ae6107e265dc4da55705ed84b4f4972db3e697e9322c"},
]

X100F_212_BSS = [
    {"name": "section-0", "address": 375552,   "size": 148416},
    {"name": "section-3", "address": 10002048, "size": 360032},
    {"name": "section-4", "address": 11050624, "size": 360032},
    {"name": "section-5", "address": 16134144, "size": 4165632},
    {"name": "section-6", "address": 27045888, "size": 9629696},
]

# Open-source GPL-2.0 X-Processor Pro SD-boot + early green LED edits (from openfugaku)
SD_BOOT_EDITS = [
    # 5 preloaded startup edits (catalog/recovery/recipes.generated.json)
    [0x000004B0, 0xEB002848, 0xE3A00000, "skip installed-flash signature probe"],
    [0x000005A8, 0xE3530001, 0xE3530000, "select preloaded data (cold reset 1)"],
    [0x000005F4, 0xE3530001, 0xE3530000, "select preloaded data (cold reset 2)"],
    [0x00000678, 0xE3530001, 0xE3530000, "select preloaded data (cold reset 3)"],
    [0x00950008, 0x00000000, 0x00000001, "preloaded section table flag"],
    # 2 xpp-preloaded BL hooks (crates/recovery/src/xpp.rs)
    [0x00CC0B0C, 0xEBFFFEBC, 0xEB000325, "redirect MAIN preload BL -> xpp-preloaded (0x00CC17A8)"],
    [0x00CC1904, 0xEBFFFB3E, 0xEBFFFFA7, "redirect raw-sec2 preload BL -> xpp-preloaded (0x00CC17A8)"],
    # Early green LED reset vector + loader GPIO preserve (crates/recovery/src/early_led.rs & green_led.rs)
    [0x00000020, 0x00000100, 0x00103000, "reset vector -> early-led-arm (0x00103000)"],
    [0x0000D70C, 0xFFFF0100, 0xFFFF1100, "preserve rear green LED bit in loader GPIO table"],
]

# 6 stock menu table prefixes dynamically copied from user's unpacked FPUPDATE.DAT
# (so ZERO Fujifilm stock menu bytes are carried in the patch or HTML builder)
STOCK_MENU_COPY_RUNS = [
    [0x00105904, 0x00E8A164, 17 * 8],   # g_zqp1_iq_rows stock suffix (after row [0] RECIPE LIBRARY)
    [0x001059C4, 0x00E67544, 17 * 48],  # g_zqp1_iq_disp stock suffix (after row [0] RECIPE LIBRARY)
    [0x00107B64, 0x00E7E9D8, 9 * 8],    # g_zqp2_fn3_fs_rows prefix
    [0x00105D44, 0x00E67B44, 9 * 48],   # g_zqp2_fn3_fs_disp prefix
    [0x00107C04, 0x00E6CE48, 9 * 8],    # g_zqp2_iq_fs_rows prefix
    [0x001060D4, 0x00E83FAC, 9 * 48],   # g_zqp2_iq_fs_disp prefix
]


def sha256_hex(data: bytes | bytearray) -> str:
    return hashlib.sha256(data).hexdigest()


def git_head_short() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, text=True
        ).strip()
    except Exception:
        return "unknown"


def export_all(baseline_path: Path, v21_path: Path) -> None:
    baseline = baseline_path.read_bytes()
    v21 = v21_path.read_bytes()
    if len(baseline) != X100F_212_RAM_SIZE or sha256_hex(baseline) != X100F_212_BASELINE_SHA256:
        raise RuntimeError("Baseline ffboot.bin identity mismatch")
    if len(v21) != X100F_212_FASTBOOT_SIZE or sha256_hex(v21) != X100F_212_FINAL_V21_SHA256:
        raise RuntimeError(f"ZiQuiKaAt v2.1 Fast-Boot ffboot.bin identity mismatch: got {sha256_hex(v21)}")

    # Extract open-source GPL-2.0 stubs from verified baseline
    xpp_preloaded = baseline[0x00CC17A8 : 0x00CC17A8 + 80]
    early_led = baseline[0x00103000 : 0x00103000 + 472]

    # Extract open-source Region C (v2.4 Web Share), Region A (5 baked ISP profiles) & Region B + Fast-Boot patcher
    reg_c = bytearray(v21[0x000F0000:0x00100000].rstrip(b"\x00"))
    reg_a = bytearray(v21[0x00100000:0x00103000].rstrip(b"\x00"))
    reg_b = bytearray(v21[0x00103200:0x00108000].rstrip(b"\x00"))

    # Strip all 6 stock menu table prefixes from Region B -> replaced at user build time via copy_runs
    for dst, src, ln in STOCK_MENU_COPY_RUNS:
        if v21[dst : dst + ln] != baseline[src : src + ln]:
            raise RuntimeError(f"Stock menu copy_run mismatch at 0x{dst:08x} <- 0x{src:08x}")
        off = dst - 0x00103200
        reg_b[off : off + ln] = b"\x00" * ln

    # Collect exact loader word diffs in [0x00000000..0x00040000) (4 NOR-load restores + 1 BL hook at 0x698)
    mod_word_edits: list[list[int]] = []
    for addr in range(0, 0x00040000, 4):
        if baseline[addr : addr + 4] != v21[addr : addr + 4]:
            old_w = struct.unpack_from("<I", baseline, addr)[0]
            new_w = struct.unpack_from("<I", v21, addr)[0]
            mod_word_edits.append([addr, old_w, new_w])
    if len(mod_word_edits) != 5:
        raise RuntimeError(f"Expected exactly 5 loader word edits for v2.1 Fast-Boot, got {len(mod_word_edits)}")

    # Verify early-led preload gap [0x103000..0x103200) untouched
    if baseline[0x00103000:0x00103200] != v21[0x00103000:0x00103200]:
        raise RuntimeError("Preload gap [0x103000..0x103200) was modified!")

    raw_blobs = {
        "xpp_preloaded": (0x00CC17A8, bytes(xpp_preloaded)),
        "early_led":     (0x00103000, bytes(early_led)),
        "region_c":      (0x000F0000, bytes(reg_c)),
        "region_a":      (0x00100000, bytes(reg_a)),
        "region_b":      (0x00103200, bytes(reg_b)),
    }

    # Build .zqpatch (zlib-compressed blobs)
    packed_blobs: dict[str, bytes] = {}
    blobs_meta_patch: dict[str, dict] = {}
    blobs_meta_html: dict[str, dict] = {}
    for key in ("xpp_preloaded", "early_led", "region_c", "region_a", "region_b"):
        addr, data = raw_blobs[key]
        zdata = zlib.compress(data, level=9)
        packed_blobs[key] = zdata
        blobs_meta_patch[key] = {
            "address": addr,
            "size": len(data),
            "packed": len(zdata),
            "sha256": sha256_hex(data),
        }
        blobs_meta_html[key] = {
            "address": addr,
            "size": len(data),
            "sha256": sha256_hex(data),
            "b64": base64.b64encode(data).decode("ascii"),
        }

    common_header = {
        "format": 1,
        "id": RELEASE_ID,
        "name": RELEASE_NAME,
        "firmware_id": "x100f-212",
        "source": X100F_212_SOURCE,
        "ffsys": X100F_212_FFSYS,
        "ram_size": X100F_212_RAM_SIZE,
        "output_size": X100F_212_FASTBOOT_SIZE,
        "zero_ranges": [[0x00040000, 0x000F0000]],
        "stock_ram_sha256": X100F_212_STOCK_RAM_SHA256,
        "baseline_sha256": X100F_212_BASELINE_SHA256,
        "final_ffboot_sha256": X100F_212_FINAL_V21_SHA256,
        "regions": X100F_212_REGIONS,
        "bss": X100F_212_BSS,
        "sd_boot_edits": SD_BOOT_EDITS,
        "copy_runs": STOCK_MENU_COPY_RUNS,
        "mod_word_edits": mod_word_edits,
    }

    patch_header = {**common_header, "blobs": blobs_meta_patch}
    header_bytes = json.dumps(patch_header, separators=(",", ":"), sort_keys=True).encode("utf-8")
    patch_bytes = (
        build_card.MAGIC
        + struct.pack("<I", len(header_bytes))
        + header_bytes
        + packed_blobs["xpp_preloaded"]
        + packed_blobs["early_led"]
        + packed_blobs["region_c"]
        + packed_blobs["region_a"]
        + packed_blobs["region_b"]
    )

    patch_out = REPO_ROOT / "builder" / f"{RELEASE_ID}.zqpatch"
    patch_out.parent.mkdir(parents=True, exist_ok=True)
    patch_out.write_bytes(patch_bytes)

    # Round-trip self-test via builder/build_card.py
    loaded_hdr, loaded_blobs = build_card.load_patch(patch_out)
    rebuilt_v21 = build_card.apply_mod_layer(baseline, loaded_hdr, loaded_blobs)
    if rebuilt_v21 != v21:
        raise RuntimeError("Round-trip rebuild mismatch against hardware-verified v2.1 Fast-Boot!")

    # Generate standalone offline HTML builder
    tpl_path = REPO_ROOT / "tools" / "html_builder_template.html"
    tpl = tpl_path.read_text(encoding="utf-8")
    placeholder = "/*__ZIQUIKAAT_PATCH_PAYLOAD__*/null"
    if placeholder not in tpl:
        raise RuntimeError("Placeholder missing in tools/html_builder_template.html")
    img_placeholder = "__ZIQUIKAAT_BOOT_IMG_URI__"
    if img_placeholder not in tpl:
        raise RuntimeError("Boot image placeholder missing in tools/html_builder_template.html")
    boot_img_path = REPO_ROOT / "assets" / "x100f-boot-combo.png"
    boot_img_uri = "data:image/png;base64," + base64.b64encode(boot_img_path.read_bytes()).decode("ascii")
    html_payload = {**common_header, "blobs": blobs_meta_html}
    html_text = tpl.replace(
        img_placeholder, boot_img_uri, 1
    ).replace(
        placeholder, json.dumps(html_payload, separators=(",", ":"), sort_keys=True), 1
    )
    html_out = REPO_ROOT / "ZiQuiKaAt-FujiOS-Builder.html"
    html_out.write_text(html_text, encoding="utf-8")

    # Write card/SHA256SUMS
    card_sums = REPO_ROOT / "card" / "SHA256SUMS"
    card_sums.parent.mkdir(parents=True, exist_ok=True)
    card_sums.write_text(
        f"{X100F_212_FFSYS['sha256']}  ffsys.bin\n"
        f"{X100F_212_FINAL_V21_SHA256}  ffboot.bin\n",
        encoding="utf-8",
    )

    # Write builder/SOURCE.txt (reproducibility + clean-room audit record)
    source_files = [
        REPO_ROOT / "builder" / "build_card.py",
        patch_out,
        html_out,
    ]
    lines = [
        f"Builder export for {RELEASE_NAME}",
        f"Generated by tools/export_public_builder.py at source commit {git_head_short()}.",
        "Zero-firmware audit: all 6 stock menu table prefixes (1,960 B) are stripped from Region B",
        "and copied dynamically from the user's own official FPUPDATE.DAT at build time.",
        "Round-trip rebuild verified bit-identical to hardware-tested v5 ffboot.bin.",
        "",
    ]
    for p in source_files:
        rel = p.relative_to(REPO_ROOT).as_posix()
        lines.append(f"{sha256_hex(p.read_bytes())}  {rel}")
    (REPO_ROOT / "builder" / "SOURCE.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[OK] Wrote {patch_out.relative_to(REPO_ROOT)} ({len(patch_bytes):,} B)")
    print(f"[OK] Wrote {html_out.relative_to(REPO_ROOT)} ({len(html_text.encode('utf-8')):,} B)")
    print(f"[OK] Wrote card/SHA256SUMS & builder/SOURCE.txt")
    print(f"[OK] Round-trip verified exact ffboot.bin SHA-256: {sha256_hex(rebuilt_v21)}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--baseline", required=True, type=Path, help="Verified private baseline ffboot.bin (bfbdda4c...)")
    ap.add_argument("--v5", required=True, type=Path, help="Verified compiled v5 ffboot.bin (441e663a...)")
    args = ap.parse_args()
    export_all(args.baseline, args.v5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
