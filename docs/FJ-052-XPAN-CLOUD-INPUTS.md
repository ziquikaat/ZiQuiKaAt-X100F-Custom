# FJ-052 — XPan FJ-050 cloud input closure

## Verdict

**INPUTS_NOT_CLOSED / NO_OUTPUT.** The tracked FJ-050 adapter and pinned XPan
reference text are present and identity-verified at `main`
`ce21c4be2ab28222bf44f79848cd181fa1d11b93`, but the exact official DAT and the
exact FJ-035 validation image required by `build_one_look.py` are absent from
the cloud workspace and intentionally absent from this repository. The two
pinned helper assets needed to reconstruct that validation image are also
absent from the tracked reference directory.

No firmware was downloaded, no adapter or builder was run, and no baseline,
boot, binary, or other output was generated in FJ-052.

## Scope checked

- Exact target: Fujifilm X100F firmware 2.12, firmware ID `x100f-212`.
- Exact experiment: FJ-050 single BASE/PROVIA look, chroma `[64,0,0,64]`,
  six ISP hooks, existing XPan Micro carrier, section 7 empty.
- Read statically: `AGENTS.md`, `CLOUD-HANDOFF.md`,
  `experiments/fj050-base-mono/README.md`, trial scope/provenance,
  `build_one_look.py`, `verify_one_look.py`, the four tracked reference Python
  files, recipe/attribution, and FJ-033–FJ-038/FJ-045 result reports.
- Bounded GitHub reads only; no 310-file fetch and no parked Fn3/ISP/L2
  investigation was repeated.
- Six Python files passed AST syntax parsing. They were not imported or
  executed for FJ-052.

## Dependency matrix

| Input | State in cloud/repo | Exact identity / role |
| --- | --- | --- |
| `experiments/fj050-base-mono/build_one_look.py` | Present, verified | 8,339 B; blob `096cd9d6068e479653c4374df5c6eaf4e1f35bf0`; SHA-256 `b011ac260f64d59f860203458a292ac3a88dd5332b77a6f758636f5390b9cb0d`. Requires exactly two argv inputs: DAT and FJ-035 validation image. |
| `experiments/fj050-base-mono/verify_one_look.py` | Present, verified | 2,468 B; blob `3347028f587f84080c9b75364764e8431ebfe1bd`; SHA-256 `cd0860a3bf93df3607f4a35cf4fed6a1a4b9cdd1dd387dd6e5a010e56f5bb2e4`. Reads only a future `OWNER_EXPERIMENT_ONLY` output directory. |
| `reference/scripts/build_fast_sd_boot.py` | Present, verified | 15,691 B; blob `a9e3111834528949699767e78be2f78b8220294c`; SHA-256 `f7be26e31e2cc26f62e95a700fd494304db710646739e4790f348b5c80057256`. Blob matches public XPan commit `c2c7eccc37d99e5ae51885f0a03499eb556bff02`. Supplies carrier geometry/assemblers and encoders. |
| `reference/scripts/build_sd_boot.py` | Present, verified | 32,466 B; blob `248213c4b73b45151c49efc876297d0498041b27`; SHA-256 `eaf7b6aeae4cc29262f0d44b431ef4e1b229d691a92e3d8cf6d61bb753405fbc`. Blob matches pinned XPan. Adapter uses only `build_ffsys`, `encode_bl`, and `put_u32`; importing it does not read the absent helper/LED assets. |
| `reference/scripts/inspect_dat.py` | Present, verified | 17,127 B; blob `f673aa32876e77bd236bfdf0c2c4c2cfb5b0037f`; SHA-256 `04bec3ae9f9cef743ab3960459f19e655d4311dd29afb3dd54795618d655da64`. Blob matches pinned XPan. Default recipe resolves to `reference/third_party/fujimod-recovery/x100f-212.recipe.json`. |
| `reference/scripts/xpan_base_six_isp.py` | Present, verified | 15,608 B; blob `27c770e083e5f7488f8bb6097d362bd8e8f7b36a`; SHA-256 `5b4a6f23f78dfd0e9d7d9938320b02c5739e925857fa60381d932d2672bd77fc`. FJ-041 derivative; encoders are `None` on disk and are injected by the adapter. |
| `reference/third_party/fujimod-recovery/x100f-212.recipe.json` | Present, verified | 8,163 B; blob `fa9187089e16fb3597120340e6c939ebd47b978e`; SHA-256 `0454ec3103683fae819bb952f9176f36b6a4ee43210ee992b5cb9178392a98c0`. One `x100f-212` entry, `missing=[]`, 10 regions, plan size 44,969,984 B. |
| `reference/LICENSE` | Present, verified | 17,992 B; blob `00ccfbb62888382f5a4ce201a9d5e4bf85bbc373`; SHA-256 `6f04ae8364d0079a192b14635f4b1da294ce18724c034c39a6a41d1b09df6100`. Matches pinned XPan LICENSE blob. |
| `reference/third_party/fujimod-recovery/ATTRIBUTION.md` | Present, verified | 2,050 B; blob `a7fe040268188d21a54d01616d9fd4eb2854678f`; SHA-256 `4c7e3d24397c6d950a50c3c303a2edb9208ba2bd36ee595755402215ac7be6cb`. It also describes absent helper/LED assets; description is not presence. |
| Python runtime | Present | Cloud Python 3.12.3. Tracked code uses standard library only. Assertions must remain enabled; do not run a future adapter with `python -O`. |
| Official `FPUPDATE.DAT` | **Absent** | Required exact size 53,544,672 B; SHA-256 `c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89`. Recipe `source_size`/`source_sha256` and adapter checks require this exact identity. No substitute is acceptable. |
| FJ-035 validation `ffboot.bin` | **Absent** | Required exact size 44,969,984 B; SHA-256 `d3fd3cf9035b7095f96e7e813bb05204813634760f5e869495d8a960f33820b5`. This is the quarantined third-party XPan baseline reproduction, `NOT_FOR_SD`, not unchanged stock and not a FujiOS recipe build. It must not be committed or redistributed. |
| `xpp-preloaded.generated.bin` | **Absent from tracked reference** | Needed only to reconstruct the FJ-035 validation image through the full baseline builder. Public pinned identity: 80 B; blob `0cab55fb1123bec00cacd3ae8a903ce3e7f5e0ec`; SHA-256 `f72208783d91c4f2020511a782fdca92f3573eb6ea2736831b643bcbd6d899a9`. Precompiled helper; regeneration from Rust source remains unproven. |
| `xpp-preloaded.generated.json` | **Absent from tracked reference** | Needed with the helper for baseline reconstruction. Public pinned identity: raw 119 B; blob `0b1a5c45f0f92f51d465bd3d30ab400a09d4d8d2`. Do not substitute a CRLF working-tree form. |
| LED catalog/assets | Absent, **not required** | `x100f-212.green-led.json` (2,557 B, blob `99318fc3bfa3dfc7116bb25895b1fe656f40bd39`), early LED bin/json (472/84 B), and diagnostic LED bin/json (372/66 B) are absent. FJ-050 adapter does not call LED installation; minimal baseline reconstruction must use `--no-green-led`, no patch, and not `--green-led-only`. |
| `build_v2_sd_boot.py`, `lut_fitter.py` | Absent, provenance only | FJ-041 provenance pins their SHA-256 values, but the FJ-050 adapter does not import them. They are not runtime inputs for reproducing the existing adapter. |
| `OWNER_EXPERIMENT_ONLY/` | Absent, as required before a future build | Adapter refuses to run if this output directory already exists. FJ-052 did not create it. Future expected verifier identities are `ffsys.bin` 2,048 B / SHA-256 `b1e52216d083b43b430b2abcb880ebf72ca055c0ff9623d23bc03bddcb539351` and `ffboot.bin` 1,073,152 B / SHA-256 `0f35a3d462423951e77947fa2eed1a0220a550a662d1c8d29a950a912d797d55`; these are expectations only, not generated evidence. |

## Why both absent proprietary-derived inputs matter

The adapter does not derive its validation words from the DAT alone. It reads
the DAT for the recipe/header/loader and separately reads the exact FJ-035
image to check carrier sentinel words and all six stock ISP hook words. Supplying
only the DAT therefore does not close the adapter input set.

There are two distinct future routes, neither authorized by FJ-052:

1. **Direct adapter route:** place the exact DAT and exact quarantined FJ-035
   validation image in approved private storage outside Git, verify both
   identities, then seek separate lead authorization before invoking the
   adapter.
2. **Reconstruction route:** obtain the exact DAT plus the two pinned helper
   assets, then seek separate lead authorization to regenerate the quarantined
   FJ-035 baseline with `--no-green-led` only and compare all three expected
   outputs before any adapter step. This generates a boot artifact even if it
   remains quarantined, so it is not a read-only preflight.

The FJ-035 expected outputs from prior evidence are `ffsys.bin` 2,048 B /
`b1e52216…9351`, `ffboot.bin` 44,969,984 B / `d3fd3cf9…20b5`, and
`build_manifest.json` 1,240 B / SHA-256
`32e35e9ced5a8db2120b631ad95db82c8886c11031fe12f39526878cd149cf30`.
The original FJ-035 guard-acceptance FAIL remains part of the record; matching
hashes would not erase it or qualify the artifact.

## Cloud access check

- Private FujiOS repository: bounded sequential GitHub connector reads work.
  Authenticated clone/archive remains unavailable in this cloud VM: the repo is
  private, `gh` is not logged in, anonymous HTTPS has no credential, and the
  GitHub MCP catalog has no clone/archive operation. No credential flow was
  started.
- Public pinned XPan repository: bounded directory listings at commit
  `c2c7eccc37d99e5ae51885f0a03499eb556bff02` work and confirm the tracked
  script/recipe/license blobs plus the absent helper identities above. The
  helper binary was not downloaded in FJ-052.
- Official Fujifilm source: the official X100F firmware page is reachable and
  identifies Ver.2.12:
  <https://www.fujifilm-x.com/en-ca/support/download/firmware/cameras/x100f/>.
  Download requires accepting Fujifilm's license agreement on that page. The
  DAT was not downloaded in FJ-052, and page reachability does not prove that a
  future download will match the pinned size/hash until it is acquired and
  checked under separate authorization.

## Minimum next action (only one)

Lead/owner should authorize **one bounded private-input acquisition and
identity preflight** that obtains the official X100F 2.12 DAT from Fujifilm and
the two pinned XPan helper assets into approved private cloud storage outside
Git, verifies every size/blob/hash above, and stops before invoking any
builder/adapter or creating any output. If any identity differs, stop and
report; do not substitute, patch, or proceed to baseline reconstruction.

## Read-only no-output preflight contract

A future preflight may read inputs and tracked text only. It must not import or
execute builder/adapter code, decompress or assemble firmware, create
`OWNER_EXPERIMENT_ONLY`, write binaries/manifests, contact hardware, or place
proprietary material in Git/logs.

Required positive checks:

- Base commit and every tracked file identity in the matrix match.
- DAT and validation image, if present, match exact size and SHA-256; recipe
  firmware ID is `x100f-212`, `missing=[]`, and recipe source identity matches
  the DAT.
- Helper bin/json, if present for reconstruction, match exact raw size/blob;
  helper bin also matches its SHA-256. License and attribution remain present.
- Python assertions are enabled, output directory is absent, input paths are
  regular files under the approved private root, and no symlink/reparse,
  traversal, case-alias, or unexpected extra input is present.
- The preflight records only paths by role, sizes, hashes, and pass/fail; it
  does not copy firmware bytes or derived image bytes into the report.

Required negative cases, each rejected before any builder/adapter call:

- Wrong camera model, firmware version, DAT size, or DAT hash.
- DAT and validation image swapped; validation image wrong size/hash.
- Recipe wrong firmware ID, non-empty `missing`, or source hash mismatch.
- Helper missing, wrong size/blob/hash, malformed layout JSON, or CRLF-sized
  layout substituted for the raw 119-byte blob.
- License/attribution missing or mismatched; tracked source blob mismatch.
- Assertions disabled (`python -O`), output directory already exists, input is
  a directory/symlink, path escapes the approved root, or duplicate/case-alias
  paths are supplied.
- Any attempt to write output, invoke a builder/adapter, use MSI, contact
  camera/SD/USB/flash/NVRAM, or continue after a GitHub rate-limit response.

## Blockers and stop condition

Stop at **INPUTS_NOT_CLOSED** until the exact DAT and either the exact FJ-035
validation image or a separately authorized reconstruction route are available
in approved private storage with verified identities. Even then, input closure
does not resolve the FJ-045 stock L2 RAM conflict, FJ-038/FJ-044 partial
publication/fail-stop gaps, qualified backup/recovery, whole-firmware
`NO_NVRAM`, preview/JPEG production, or hardware safety.

## Gates

- Full-repository checkout: **NOT_RUN**.
- FJ-050 adapter build: **NOT_RUN**.
- FJ-035 baseline reconstruction: **NOT_RUN**.
- Hardware: **NOT_RUN**.
- SD: **NOT_QUALIFIED**.
- Deployment: **BLOCKED**.
- Camera-qualified recipes: **0/107**.
- All 107 recipes and historical artifacts remain intact.
- No production code change, SD Boot, binary, firmware copy, camera/USB/NVRAM/
  flash action, native execution, MSI use, merge, or self-approval occurred.
