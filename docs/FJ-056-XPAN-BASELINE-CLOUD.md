# FJ-056 — exact XPan baseline cloud reproduction

## Verdict

**BINARY_REPRODUCIBILITY_PASS / MANIFEST_LINE_ENDING_DIFFERENCE /
GUARD_CACHE_PROBE_VIOLATION.**

One guarded host builder invocation reproduced both FJ-035 binary outputs
byte-for-byte by size and SHA-256. The manifest content is the expected
FJ-035 manifest with LF line endings on Linux; converting only its 53 LF
endings to CRLF in memory yields the exact expected 1,240-byte size and
SHA-256. The manifest on disk was not rewritten.

The predeclared guard recorded two denied `__pycache__` read probes for the
verified project modules, despite `python -B` and explicit source-file import
preparation. The guard denied those reads, execution fell back to the verified
`.py` sources, and no other guard violation was observed. This is reported as
a guard violation, not loosened or erased. Historical FJ-035 guard FAIL also
remains intact.

Base `main` rechecked:
`e42023c860fa4fa12373aba66fd2b872ecdb92fe`.
FJ-055/issue #8 is closed/cancelled at owner request; no Fujifilm outreach was
sent. The owner attested Fujifilm permitted the specified private,
non-distributed baseline operations and declined to share underlying private
evidence. That evidence was not independently verified.

## Private setup

- Inputs and outputs remain in owner-approved private cloud-workspace storage
  outside Git, Library, and public links.
- Role labels: `private-inputs/fujios-fj053/` for acquired inputs and
  `private-inputs/fujios-fj056/LAB_NOT_FOR_SD/` for quarantined outputs.
- Private directories mode `700`; input/source/output files mode `600` after
  post-build tightening.
- Fresh output directory was empty before the single invocation.
- Exact output set after invocation: `ffsys.bin`, `ffboot.bin`, and
  `build_manifest.json`. No other output file was created there.
- Outputs are quarantined `LAB_NOT_FOR_SD`, not released, distributed, copied
  to SD, or used for adapter/hardware work.

## Source and input identities

Pinned XPan commit:
`c2c7eccc37d99e5ae51885f0a03499eb556bff02`.

| Role | Size | SHA-256 |
| --- | ---: | --- |
| Official X100F 2.12 `FPUPDATE.DAT` | 53,544,672 B | `c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89` |
| `build_sd_boot.py` | 32,466 B | `eaf7b6aeae4cc29262f0d44b431ef4e1b229d691a92e3d8cf6d61bb753405fbc` |
| `inspect_dat.py` | 17,127 B | `04bec3ae9f9cef743ab3960459f19e655d4311dd29afb3dd54795618d655da64` |
| `x100f-212.recipe.json` | 8,163 B | `0454ec3103683fae819bb952f9176f36b6a4ee43210ee992b5cb9178392a98c0` |
| `xpp-preloaded.generated.bin` | 80 B | `f72208783d91c4f2020511a782fdca92f3573eb6ea2736831b643bcbd6d899a9` |
| `xpp-preloaded.generated.json` | 119 B | `6baaf870eaba1649575d9542ab5a74b4c5d7efda835e834eca1d5a5def2b8bd7` |
| `LICENSE` | 17,992 B | `6f04ae8364d0079a192b14635f4b1da294ce18724c034c39a6a41d1b09df6100` |
| `ATTRIBUTION.md` | 2,050 B | `4c7e3d24397c6d950a50c3c303a2edb9208ba2bd36ee595755402215ac7be6cb` |
| 107-recipe host pack (protected check) | 10,288 B | `3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028` |

All protected input/source/recipe-pack hashes were identical before and after
the build. Source and 107 recipes were not edited. No substitution was made.

## Preflight and guard

- Python 3.12.3, `python -B`, assertions enabled (`optimize=0`).
- AST import preflight:
  - builder imports only `argparse`, `hashlib`, `inspect_dat`, `json`,
    `pathlib`, `struct`, `sys`, `typing`;
  - inspector imports only `argparse`, `collections`, `hashlib`, `json`,
    `math`, `pathlib`, `struct`, `sys`, `typing`.
- A Python audit hook allowed reads only from the verified DAT/source/recipe/
  helper/layout files and Python standard library; writes only to the three
  quarantined output names. It denied subprocess/socket/exec/spawn/fork/ctypes
  audit events.
- This audit hook is not an OS sandbox. It observes Python-level opens/events
  in the builder process; it does not prove kernel-level isolation.
- Explicit source-file import preparation loaded `inspect_dat` and
  `build_sd_boot` from verified `.py` paths. Nevertheless, Python's source
  loader probed adjacent `__pycache__/*.pyc` read paths first. The guard
  denied both probes. No cache file was read or written, and the verified
  source files were then read.
- Observed project opens were exactly: DAT read; recipe read; helper bin/json
  reads; builder/inspector source reads; two denied cache probes; writes to
  the three output files. Standard-library source/cache reads also occurred.
- No subprocess, network, device, SD, camera, USB, flash, or NVRAM access was
  observed.

## Single builder invocation

Command semantics: verified `build_sd_boot.main` with the exact private DAT,
fresh private `LAB_NOT_FOR_SD` output directory, and `--no-green-led` only.
No `--patch`, LED, diagnostic-only mode, XPan extra, or FJ-050 adapter.

- Builder return code: `0`.
- Guard wrapper return code: `90`, solely because the two denied cache probes
  were recorded as violations.
- No rerun occurred.

## Output comparison

| Output | Expected FJ-035 | Cloud result | Match |
| --- | --- | --- | --- |
| `ffsys.bin` | 2,048 B, `b1e52216d083b43b430b2abcb880ebf72ca055c0ff9623d23bc03bddcb539351` | 2,048 B, same SHA-256 | Exact |
| `ffboot.bin` | 44,969,984 B, `d3fd3cf9035b7095f96e7e813bb05204813634760f5e869495d8a960f33820b5` | 44,969,984 B, same SHA-256 | Exact |
| `build_manifest.json` | 1,240 B, `32e35e9ced5a8db2120b631ad95db82c8886c11031fe12f39526878cd149cf30` | 1,187 B, `aefe903135a8a20c301d4a6ac6e801770bffde402930140708ce77bcacf0b560` | Content match; LF vs CRLF |

Manifest analysis without modifying it:

- Cloud manifest: 53 LF line endings, 0 CRLF.
- In-memory LF→CRLF conversion: 1,240 B and exact expected SHA-256
  `32e35e9ced5a8db2120b631ad95db82c8886c11031fe12f39526878cd149cf30`.
- Manifest mode is `stock-baseline`; `early_green_led=null`; `patch=null`;
  embedded binary sizes/hashes match the exact outputs above.

Thus binary reproducibility is exact. Manifest byte identity differs only by
platform line endings; semantic manifest identity is exact.

## Retention and next action

The quarantined outputs remain privately retained for a separately authorized
future adapter qualification only if the lead accepts this result. They are
not safe, boot-qualified, SD-ready, or distributable. Exact byte match does
not prove loader safety, RAM ownership, fail-stop, recovery, preview/JPEG, or
hardware behavior.

Minimum next action: lead adjudicates the manifest line-ending difference and
guard cache-probe violation, then decides whether to authorize the FJ-050
adapter step. Muse stopped before adapter invocation.

## Gates

- FJ-050 adapter: **NOT_RUN**.
- Native execution / VM camera emulation: **NOT_RUN**.
- Hardware: **NOT_RUN**.
- SD: **NOT_QUALIFIED**.
- Deployment: **BLOCKED**.
- Camera-qualified recipes: **0/107**.
- RAM reservation conflict, loader fail-stop, publication, recovery, and
  whole-firmware `NO_NVRAM` remain unresolved.
- Production and all 107 recipes remain intact.
- No raw firmware/derived bytes, binary, private path beyond role labels,
  credential, or executable artifact is included in this report/PR.
- No MSI, SD/card/device/USB/camera, flash, NVRAM/C1–C7, distribution, merge,
  or self-approval occurred.
