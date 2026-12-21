# FJ-033 — XPan stock-baseline source dependency chain + non-emitting preflight

Verdict: **BASELINE_BUILD_INPUTS_READY** — inputs only. Not bootable, not safe,
not qualified. Hardware NOT_RUN, SD NOT_READY, deployment BLOCKED.
Awaiting ChatGPT lead review; not self-approved.

## What was checked

- Public repo identified from local provenance (FJ-027): `LUJUNRU123456/x100f-xpan-mod`,
  pinned commit `c2c7eccc37d99e5ae51885f0a03499eb556bff02`. GitHub tree at that
  commit: 39 entries, not truncated.
- Baseline closure proven from actual references, not filenames:
  `scripts/build_sd_boot.py` imports stdlib + `inspect_dat` only (AST);
  `scripts/inspect_dat.py` imports stdlib only, `TARGET_FIRMWARE_ID="x100f-212"`,
  default recipe `third_party/fujimod-recovery/x100f-212.recipe.json`;
  builder always reads `xpp-preloaded.generated.{bin,json}` in
  `locate_and_install_xpp_preload`.
- All 12 closure/provenance files verified by tree blob ID + size and raw
  blob-SHA1 + SHA-256 (see `source-pin-manifest.json`, `dependency-matrix.tsv`).
- Recipe: one `x100f-212` entry, `missing=[]`, 10 regions
  (loader, section-table, section-0..7), 5 plan edits, packaging
  `ffsys.bin`/`ffboot.bin`, plan size 44,969,984.
- Exact official input present locally: `FPUPDATE.DAT` 53,544,672 B,
  SHA-256 matches recipe `source_sha256`. Hash only; bytes not copied,
  not downloaded.
- Preflight (`preflight.py` → `preflight.log`, Python 3.12.10 on MSI):
  all positive checks PASS; 6 synthetic negatives rejected fail-closed
  (wrong firmware_id, missing non-empty, helper schema, helper size,
  DAT identity, blob identity); asserted no `ffsys.bin`/`ffboot.bin`/
  `build_manifest.json` before or after. Builder main not invoked;
  no region-edit/assembly/emission routine called; no native helper run;
  retrieved code not imported (AST/JSON/hash only).

## Baseline semantics — read carefully

- Mode label `stock-baseline` is set whenever no `--patch` is given.
  Early green LED is **default ON**; minimal baseline therefore requires
  `--no-green-led`, no `--patch`, not `--green-led-only`.
- Even minimal baseline is **not unchanged stock**: source applies the
  recipe's 5 plan edits, installs the 80-byte xpp-preloaded helper into the
  raw-section-1 loader slot, redirects MAIN and raw-section-2 BL sites to it,
  and fills raw allocation padding. "Stock-baseline" ≠ unchanged/safe.
- Optional LED closure: `x100f-212.green-led.json` (6 proofs) +
  `early-led-arm.generated.{bin,json}`. Diagnostic-only:
  `green-led-arm.generated.{bin,json}` (+ shared LED catalog).
  Patch is user-supplied JSON, excluded. QoL/crop/LUT live in
  `build.py`/`build_v2_sd_boot.py`, excluded; no QoL in baseline builder.

## Precompiled helper classification

`xpp-preloaded.generated.bin` (80 B) is a generated precompiled ARM stub used
as-is by the build chain. Provenance is strong: identical git blob ID to
pinned FujiMod `crates/recovery/assets/xpp-preloaded.generated.bin`, with
associated source `crates/recovery/src/xpp.rs` in that checkout and GPL-2.0
attribution. Regeneration from Rust source was **not** demonstrated in this
job (no toolchain install, per scope). Same classification for the optional/
diagnostic LED bins. This does not block build-input readiness; it is a
separate reproducibility proof still missing.

## Reference directory — not materialized in this pass

Pinned files were verified in place (tree/raw identity) and read as
text/hash/AST only; retrieved code was treated as untrusted data and was not
copied, imported, or executed. Materializing the 12 pinned files into a
job-local `reference/` directory is therefore **not done yet** and is proposed
below pending explicit lead/owner go-ahead. No other deliverable depends on it:
matrix, manifest and preflight are complete against the pinned tree.

## Missing / gates unchanged

- Missing build inputs: **none** for the minimal baseline chain in principle.
- Still missing for any qualification: loader fail-stop (FJ-008/020),
  qualified backup/recovery (FJ-019), RAM reservation/owner proof,
  hardware boot/preview/JPEG evidence, helper regeneration proof.
  Inputs-ready must not be read as bootable/safe/qualified.

## Proposed next offline checkpoint (lead decision)

1. Approve materializing `reference/` with exactly the 12 manifest files,
   re-verify blob/SHA-256 on disk, keep LICENSE/ATTRIBUTION alongside.
2. Then, separately approved: one offline build in an isolated job-local
   output directory with `--no-green-led`, no patch; record output sizes/
   SHA-256 and build_manifest; compare against recipe expectations.
   Still no SD copy, no camera, no flash. Any hardware step remains gated
   by fail-stop + recovery + explicit owner approval for a qualified build.

## Preservation

107 pack, compact source, STATUS, FujiMod/FujiHack pins+clean status, and
original XPan scratch snapshot verified unchanged (see `verify.txt`).
No production modification, install, payload, SD/USB/camera/flash/NVRAM,
external posting or redistribution.
