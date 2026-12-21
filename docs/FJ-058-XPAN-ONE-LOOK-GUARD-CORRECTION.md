# FJ-058 — corrected XPan one-look cloud build

## Verdict

**ONE_LOOK_HOST_ARTIFACT_VERIFIED / GUARD_PASS / HARDWARE_NOT_RUN.**

One separately authorized corrective adapter invocation completed with zero
guard violations. The existing pinned independent verifier then passed once
against the actual private output. Both binary identities exactly match the
existing FJ-050 expected identities. This is host artifact verification only,
not bootable/safe qualification.

Base `main` rechecked:
`81f7958416109d1db2fe4f1bf83e079b5b39a9df`.
PR #12 is merged and issue #11 is closed. FJ-057 partial output/report and all
historical guard outcomes remain unchanged.

## Guard correction

Only the host wrapper changed relative to FJ-057:

- Added the exact three canonical new output paths
  (`ffsys.bin`, `ffboot.bin`, `build_manifest.json`) to permitted reads as
  well as the existing narrow permitted writes.
- Restricted `mkdir` to the intended fresh `OWNER_EXPERIMENT_ONLY` child.
- Retained verified-source direct compile/preload, no project bytecode-cache
  reads/writes, no wildcard directory expansion, and denials for unexpected
  paths/files, traversal, symlink/link/remove/rename, protected-input writes,
  subprocess, socket, exec/spawn/fork, and ctypes events.
- Adapter/source/inputs/parameters were unchanged.
- Same-process Python audit hook limitation remains: this is not an OS
  sandbox and does not prove kernel-level isolation.

## Complete I/O rehearsal

Before consuming the corrective one-shot, the same guard/path policy ran in an
independent throwaway synthetic directory:

- absent child → guarded `mkdir`;
- first synthetic file write → readback;
- second synthetic file write → readback;
- manifest write;
- verifier-style reads of all three files;
- result: **PASS, zero violations** for the positive sequence.

Negative tests were separately rejected:

- unexpected filename;
- external path;
- traversal escape;
- project `__pycache__` probe;
- protected DAT overwrite attempt;
- mkdir of another child;
- symlink/alias creation;
- existing-output preflight condition.

Expected-denial negatives were not counted against the actual invocation's
zero-violation requirement. No candidate/adapter invocation occurred during
rehearsal.

## Inputs and preservation

Exact protected identities before and after:

| Role | Size | SHA-256 |
| --- | ---: | --- |
| Official X100F 2.12 DAT | 53,544,672 B | `c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89` |
| FJ-056 validation `ffboot.bin` | 44,969,984 B | `d3fd3cf9035b7095f96e7e813bb05204813634760f5e869495d8a960f33820b5` |
| FJ-056 `ffsys.bin` | 2,048 B | `b1e52216d083b43b430b2abcb880ebf72ca055c0ff9623d23bc03bddcb539351` |
| FJ-057 partial `ffsys.bin` | 2,048 B | `b1e52216d083b43b430b2abcb880ebf72ca055c0ff9623d23bc03bddcb539351` |
| 107-recipe host pack | 10,288 B | `3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028` |

Fresh private staging reused byte-identical verified source copies:

- adapter `b011ac260f64d59f860203458a292ac3a88dd5332b77a6f758636f5390b9cb0d`;
- verifier `cd0860a3bf93df3607f4a35cf4fed6a1a4b9cdd1dd387dd6e5a010e56f5bb2e4`;
- carrier `f7be26e31e2cc26f62e95a700fd494304db710646739e4790f348b5c80057256`;
- `build_sd_boot.py`
  `eaf7b6aeae4cc29262f0d44b431ef4e1b229d691a92e3d8cf6d61bb753405fbc`;
- `inspect_dat.py`
  `04bec3ae9f9cef743ab3960459f19e655d4311dd29afb3dd54795618d655da64`;
- six-ISP derivative
  `5b4a6f23f78dfd0e9d7d9938320b02c5739e925857fa60381d932d2672bd77fc`;
- recipe `0454ec3103683fae819bb952f9176f36b6a4ee43210ee992b5cb9178392a98c0`.

Pinned XPan commit:
`c2c7eccc37d99e5ae51885f0a03499eb556bff02`.
Private directories are mode `700`; source/output files mode `600`.
FJ-057 partial output was not used or modified. Production and all 107
recipes remain intact.

## One corrective invocation

- Python 3.12.3, `python -B`, assertions enabled.
- Verified source text compiled directly; project modules preloaded in
  `sys.modules`; no project cache search.
- Exact DAT + FJ-056 validation image.
- Fresh private `LAB_NOT_FOR_SD`; `OWNER_EXPERIMENT_ONLY` absent before the
  invocation and created by the adapter under guard.
- One BASE/PROVIA look, chroma `[64,0,0,64]`, six ISP hooks, pinned Micro
  carrier, section 7 empty.
- No QoL, C1–C7 save, crop/menu/GetString, LED, arbitrary LUT, recipe pack,
  extra feature, baseline rerun, or source edit.
- Adapter return code: `0`.
- Guard violations: **0**.
- Observed project opens: DAT/validation/source/recipe reads; output writes;
  output readbacks for both binaries; manifest write. Python standard-library
  reads also occurred. No subprocess/network/device/SD/camera/USB/flash/NVRAM
  access occurred.
- Invocation count: exactly one corrective invocation. No retry.

## Actual output

Private quarantined role path:
`private-inputs/fujios-fj058/LAB_NOT_FOR_SD/OWNER_EXPERIMENT_ONLY/`.

| File | Size | SHA-256 | Expected match |
| --- | ---: | --- | --- |
| `ffsys.bin` | 2,048 B | `b1e52216d083b43b430b2abcb880ebf72ca055c0ff9623d23bc03bddcb539351` | Exact |
| `ffboot.bin` | 1,073,152 B | `0f35a3d462423951e77947fa2eed1a0220a550a662d1c8d29a950a912d797d55` | Exact |
| `build_manifest.json` | 3,409 B | `8eb2567639a584f281722f49097b995ea0b9c1bdae90ca3e2e321521b7fb6539` | Actual preserved |

Exact output set is those three files. Manifest semantics:

- firmware `x100f-212`;
- mode `experimental-micro-six-isp-base-provia`;
- hardware `NOT_RUN`, deployment `BLOCKED`, no-NVRAM `NOT_PROVEN`;
- embedded binary sizes/hashes exact as above;
- one BASE/PROVIA entry, chroma `[64,0,0,64]`, expected strong desaturation
  not hardware-confirmed;
- QoL/aspect/GetString/early LED/recipe pack all false;
- carrier sites `0x00cc0b5c`, `0x00cc0c38`;
- six ISP sites/handlers:
  `mat3x3 0x014e07f8→0x00104eac`,
  `lv_curve 0x014deaf0→0x00104f04`,
  `st_curve 0x014e1388→0x00104f3c`,
  `chroma2 0x014dc758→0x00104f74`,
  `luma5 0x014dcf94→0x00104fc8`,
  `hue_off 0x014dd20c→0x00105030`;
- section 7 empty;
- engine 636 B, branch count 40, six-only/static-readback/loader-delta checks
  true;
- declared regions: hook1, hook2, hook3, apply, table5, table6, table7,
  six-ISP engine, one BASE entry, each with manifest interval/hash;
- risks explicitly retain FJ-045 L2 overlap, FJ-038/044 publication/fail-stop,
  recovery/persistence, and preview/JPEG uncertainty.

Manifest was preserved exactly as generated.

## Independent verification

Existing pinned `verify_one_look.py` ran once in a read-only guarded context
against the actual output:

- verifier return code: `0`;
- guard violations: **0**;
- result: one entry; two carrier + six ISP branches; section 7 empty; no u16
  edits; exact header; zero fill outside declared regions;
- scope explicitly host byte verification only; runtime/recovery not proven.

Zero fill does not prove free RAM or hardware safety.

## Next decision

Lead decides the next hardware-evidence/safety step. No SD copy, camera test,
release, or distribution is authorized by this result.

## Gates

- Hardware/native/VM camera emulation: **NOT_RUN**.
- SD: **NOT_QUALIFIED**.
- Deployment: **BLOCKED**.
- Camera-qualified recipes: **0/107**.
- RAM ownership (FJ-045 L2 overlap), loader fail-stop, partial publication,
  recovery, whole-firmware `NO_NVRAM`, Live View and JPEG remain unproven.
- Output bytes remain private/quarantined outside Git/Library/public links.
- No raw firmware/derived bytes or binary is included in this report/PR.
- No MSI, SD/card/USB/camera, flash/NVRAM/C1–C7, distribution, merge, or
  self-approval occurred.
