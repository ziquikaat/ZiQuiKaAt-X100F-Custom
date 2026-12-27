#!/usr/bin/env python3
"""Generate freestanding C header containing gzip -9 compressed web/x100f_share_index.html."""
from __future__ import annotations

import gzip
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_HTML = REPO_ROOT / "web" / "x100f_share_index.html"
OUT_HDR = REPO_ROOT / "standalone" / "x100f_v24_web_html_gz.h"


def main() -> int:
    raw = SRC_HTML.read_bytes()
    # Deterministic gzip header (mtime=0) for reproducible builds
    gz = gzip.compress(raw, compresslevel=9, mtime=0)
    lines = [
        "#ifndef X100F_V24_WEB_HTML_GZ_H",
        "#define X100F_V24_WEB_HTML_GZ_H",
        "",
        "#include <stdint.h>",
        "",
        f"/* Auto-generated from web/x100f_share_index.html ({len(raw)} B raw -> {len(gz)} B gzip -9) */",
        f"#define ZQV24_INDEX_HTML_RAW_LEN {len(raw)}u",
        f"#define ZQV24_INDEX_HTML_GZ_LEN  {len(gz)}u",
        "",
        "static const uint8_t g_zqv24_index_html_gz[ZQV24_INDEX_HTML_GZ_LEN] = {",
    ]
    for off in range(0, len(gz), 16):
        chunk = gz[off : off + 16]
        lines.append("    " + ", ".join(f"0x{b:02X}u" for b in chunk) + ",")
    lines.extend(["};", "", "#endif /* X100F_V24_WEB_HTML_GZ_H */", ""])
    OUT_HDR.write_text("\n".join(lines), encoding="utf-8")
    print(f"[OK] Generated {OUT_HDR.name}: {len(raw)} B raw -> {len(gz)} B gzip -9")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
