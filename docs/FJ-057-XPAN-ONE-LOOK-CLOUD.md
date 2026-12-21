# FJ-057 — FJ-050 XPan one-look cloud qualification

## Verdict

**PREFLIGHT_PASS / ADAPTER_GUARD_HARNESS_FAIL / PARTIAL_OUTPUT_PRESERVED /
OUTPUT_VALIDATION_NOT_RUN.**

The single authorized adapter invocation stopped inside the adapter's output
readback because Muse's audit-guard allowlist omitted reads of the three
quarantined output files. The guard correctly denied the undeclared read; the
adapter had already written exact `ffsys.bin`, but had not yet written
`ffboot.bin` or `build_manifest.json`. No retry occurred. The partial output
is preserved privately for lead adjudication and is not a usable artifact.

This is a host guard/harness specification failure, not evidence that the
adapter source, six-ISP plan, or expected Micro image is wrong. It also is not
a PASS.

Base `main` rechecked:
`58083595340026089dbae31b2571212b19cb4fcc`.
PR #10 is merged and issue #9 is closed. FJ-056 binary reproducibility and
manifest-content match remain accepted by lead; FJ-056 guard FAIL and FJ-035
guard FAIL remain immutable.

## Permission scope

Before adapter generation, the owner expressly confirmed that the Fujifilm
permission they attested covers the private, non-distributed one-look
BASE/PROVIA adapter build with six ISP hooks and the Micro carrier. The
underlying private evidence was not requested, shared, or independently
verified. No external outreach occurred.

## Input and source identities

All files below were regular, non-symlink files and matched before the
invocation. Protected DAT/validation/header/107-pack hashes remained identical
afterward.

| Role | Size | SHA-256 |
| --- | ---: | --- |
| Official X100F 2.12 DAT | 53,544,672 B | `c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89` |
| FJ-056 validation `ffboot.bin` | 44,969,984 B | `d3fd3cf9035b7095f96e7e813bb05204813634760f5e869495d8a960f33820b5` |
| FJ-056 `ffsys.bin` | 2,048 B | `b1e52216d083b43b430b2abcb880ebf72ca055c0ff9623d23bc03bddcb539351` |
| FJ-050 `build_one_look.py` | 8,339 B | `b011ac260f64d59f860203458a292ac3a88dd5332b77a6f758636f5390b9cb0d` |
| FJ-050 `verify_one_look.py` | 2,468 B | `cd0860a3bf93df3607f4a35cf4fed6a1a4b9cdd1dd387dd6e5a010e56f5bb2e4` |
| Pinned carrier `build_fast_sd_boot.py` | 15,691 B | `f7be26e31e2cc26f62e95a700fd494304db710646739e4790f348b5c80057256` |
| Pinned `build_sd_boot.py` | 32,466 B | `eaf7b6aeae4cc29262f0d44b431ef4e1b229d691a92e3d8cf6d61bb753405fbc` |
| Pinned `inspect_dat.py` | 17,127 B | `04bec3ae9f9cef743ab3960459f19e655d4311dd29afb3dd54795618d655da64` |
| Six-ISP derivative | 15,608 B | `5b4a6f23f78dfd0e9d7d9938320b02c5739e925857fa60381d932d2672bd77fc` |
| X100F 2.12 recipe | 8,163 B | `0454ec3103683fae819bb952f9176f36b6a4ee43210ee992b5cb9178392a98c0` |
| 107-recipe host pack | 10,288 B | `3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028` |

Pinned XPan commit:
`c2c7eccc37d99e5ae51885f0a03499eb556bff02`.
Private source copies were byte-identical to tracked/reference text, stored
outside Git/Library/public links with directories `700` and files `600`.
Originals and 107 recipes were not edited or substituted.

## Non-emitting preflight

- Dependency closure from AST: Python standard library plus pinned
  `inspect_dat`, `build_sd_boot`, `build_fast_sd_boot`, and
  `xpan_base_six_isp`; no subprocess/socket/network/device imports.
- Existing adapter contract checked statically:
  - exact DAT and FJ-056 validation identities;
  - six original section-6 ISP hook anchors;
  - Micro carrier geometry Hook1/Hook2/Hook3/apply/tables;
  - section 5 two carrier sites, section 6 six ISP sites, section 7 empty;
  - one BASE/PROVIA entry, selector/film/flags `(7,0,0x1f)`, chroma
    `[64,0,0,64]`;
  - 636-byte engine, 260-byte one-entry table, branch/literal bounds and
    six-only install plan;
  - no QoL persistence, C1–C7 save, crop/menu/GetString, LED, arbitrary LUT,
    or recipe-pack feature.
- Synthetic negative predicates rejected wrong firmware hash, wrong anchor,
  malformed entry, out-of-range branch, unexpected install count, and missing
  input.
- Arithmetic layout was not treated as RAM ownership. FJ-045 stock L2 overlap
  remains BLOCKED.
- Independent verifier contract was inspected: exact expected Micro
  `ffboot.bin` 1,073,152 B /
  `0f35a3d462423951e77947fa2eed1a0220a550a662d1c8d29a950a912d797d55`,
  exact header, loader/carrier/six-ISP tables, section 7 empty, one entry,
  declared regions and zero fill. It was not run against a complete output
  because the build stopped partial.

## Guard preparation and failure

- Python 3.12.3, `python -B`, assertions enabled.
- Harmless synthetic rehearsal compiled two source modules directly with zero
  cache probes/violations.
- For the adapter, verified source text was compiled directly and project
  modules were preloaded in `sys.modules`, avoiding filesystem import search
  and project bytecode cache reads/writes.
- Audit guard allowed reads from verified DAT/validation/source/recipe and
  Python standard library, writes only to the three quarantined output names,
  and denied subprocess/socket/exec/spawn/fork/ctypes events.
- The guard is a same-process Python audit hook, not an OS sandbox.
- Harness omission: adapter source performs `(out/name).read_bytes()` after
  each write for readback, but output paths were not included in allowed
  reads. After writing `ffsys.bin`, its readback was denied with
  `PermissionError: guard read denied`.
- No project cache probe, subprocess, network, device, SD, camera, USB,
  flash, or NVRAM access occurred before the stop.
- Adapter invocation count: exactly one. No automatic retry, source edit,
  guard loosening, or output modification occurred.

## Partial output

Private quarantined role path:
`private-inputs/fujios-fj057/LAB_NOT_FOR_SD/OWNER_EXPERIMENT_ONLY/`.

| File | State |
| --- | --- |
| `ffsys.bin` | Present, 2,048 B, exact SHA-256 `b1e52216d083b43b430b2abcb880ebf72ca055c0ff9623d23bc03bddcb539351`, mode `600` |
| `ffboot.bin` | Absent; adapter stopped before writing it |
| `build_manifest.json` | Absent; adapter stopped before writing it |

The partial directory is preserved only as failure evidence. It is not a
complete Micro artifact, not SD-ready, not distributable, and must not be
copied to SD or used on hardware.

## Required lead decision

Minimum correction for a separately authorized rerun is host-harness only:
include the three exact quarantined output paths in guard allowed reads as
well as allowed writes, use a fresh private `LAB_NOT_FOR_SD` output, keep the
adapter/source/inputs unchanged, and retain zero-violation criteria. Muse did
not apply that correction or rerun because issue #11 prohibits automatic
retry.

## Gates

- Preflight: **PASS**.
- Adapter build: **FAIL — guard harness omission / partial output**.
- Independent complete-output validation: **NOT_RUN**.
- Guard acceptance: **FAIL** for this invocation.
- Hardware/native/VM camera emulation: **NOT_RUN**.
- SD: **NOT_QUALIFIED**.
- Deployment: **BLOCKED**.
- Camera-qualified recipes: **0/107**.
- RAM ownership, partial publication/fail-stop, recovery, whole-firmware
  `NO_NVRAM`, Live View and JPEG effects remain unproven.
- Production, original source, and all 107 recipes remain intact.
- No raw firmware/derived bytes or binary is included in this report/PR.
- No MSI, SD/card/USB/camera, flash/NVRAM/C1–C7, distribution, merge, or
  self-approval occurred.
