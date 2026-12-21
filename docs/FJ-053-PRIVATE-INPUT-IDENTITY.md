# FJ-053 — private XPan input identity

## Verdict

**RECONSTRUCTION_INPUTS_READY / ADAPTER_INPUTS_NOT_CLOSED.**

The exact official X100F Ver.2.12 DAT and the two pinned XPan helper assets
were acquired into owner-approved private cloud-workspace storage outside Git
and identity-verified. The exact FJ-035 validation image remains absent, so
the FJ-050 adapter input set is not closed. No baseline was reconstructed and
no builder or adapter was imported or executed.

Base `main` rechecked before acquisition/reporting:
`3d2466c2bc5b3acca225feeb76876a4c17d4fc41`.

## Storage and retention

- Storage class: private Muse cloud workspace, outside the Git repository and
  outside Library/`your_files`.
- Role-relative labels only: `private-inputs/fujios-fj053/official/` and
  `private-inputs/fujios-fj053/xpan-reference/`.
- Directory mode: `700`; acquired file mode: `600`.
- Retention: workspace files persist between conversations and are intended to
  remain available for a future separately authorized job. This is not a
  backup, archive, or durability guarantee.
- Privacy limit: this is a Secure VM; interactions and actions may be logged
  and reviewed by Meta for safety, security, debugging, and product
  improvement. The owner approved this storage after that caveat was stated.
  No public link was created and no input was committed to Git.
- Final private inventory contains exactly five files: the DAT, helper bin,
  helper layout JSON, LICENSE, and ATTRIBUTION. No `ffboot.bin`, derived image,
  or `OWNER_EXPERIMENT_ONLY` directory exists there.

## Acquired inputs

| Role | Source | Size | SHA-256 | Git blob |
| --- | --- | ---: | --- | --- |
| Official X100F Ver.2.12 `FPUPDATE.DAT` | Fujifilm official X100F firmware page | 53,544,672 B | `c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89` | n/a |
| `xpp-preloaded.generated.bin` | `LUJUNRU123456/x100f-xpan-mod` commit `c2c7eccc37d99e5ae51885f0a03499eb556bff02` | 80 B | `f72208783d91c4f2020511a782fdca92f3573eb6ea2736831b643bcbd6d899a9` | `0cab55fb1123bec00cacd3ae8a903ce3e7f5e0ec` |
| `xpp-preloaded.generated.json` | Same pinned XPan commit, raw bytes | 119 B | `6baaf870eaba1649575d9542ab5a74b4c5d7efda835e834eca1d5a5def2b8bd7` | `0b1a5c45f0f92f51d465bd3d30ab400a09d4d8d2` |
| `LICENSE` | Verified tracked FJ-050 reference copy | 17,992 B | `6f04ae8364d0079a192b14635f4b1da294ce18724c034c39a6a41d1b09df6100` | `00ccfbb62888382f5a4ce201a9d5e4bf85bbc373` |
| `ATTRIBUTION.md` | Verified tracked FJ-050 reference copy | 2,050 B | `4c7e3d24397c6d950a50c3c303a2edb9208ba2bd36ee595755402215ac7be6cb` | `a7fe040268188d21a54d01616d9fd4eb2854678f` |

### Official DAT acquisition

- Official page:
  <https://www.fujifilm-x.com/en-ca/support/download/firmware/cameras/x100f/>.
- Page identity checked before download: X100F firmware update, Version 2.12,
  last updated 11.28.2024, download filename `FPUPDATE.DAT`.
- License state: the owner reviewed the stated terms and explicitly approved
  accepting them for this download. Muse then used the official
  “I agree – Begin download” flow. No mirror, bypass, login, or CAPTCHA was
  involved.
- The browser download copy was hash-verified, moved into the private official
  role directory as `FPUPDATE.DAT`, set to mode `600`, and hash-verified again.
  The separate browser-download copy no longer remains at its download
  location.
- Tracked recipe identity matches the acquired DAT: firmware ID `x100f-212`,
  `missing=[]`, source size 53,544,672 B, and the SHA-256 above.
- The DAT was not opened for unpacking, decompilation, disassembly, execution,
  packaging, or redistribution in FJ-053. Only file size and SHA-256 identity
  were checked.

### Helper acquisition

- Both helper assets were fetched only from the pinned public XPan commit and
  verified by raw size and Git blob before writing; helper bin SHA-256 also
  matched before writing. Layout JSON SHA-256 was calculated from the raw
  119-byte file.
- Strict JSON identity:
  `{"schema":4,"link_address":1048576,"size":80,"config":68,"preloaded":0,"config_reference":64}`.
- No newline normalization was performed. The helper was not executed or
  regenerated. Helper regeneration from Rust source remains unproven.
- LICENSE and ATTRIBUTION are stored beside the helper assets.

## No-output preflight

Positive checks passed:

- Exact DAT size/hash and tracked recipe source identity.
- Exact helper bin size/blob/SHA-256.
- Exact raw layout JSON size/blob/SHA-256 and strict JSON identity.
- LICENSE/ATTRIBUTION size/blob/SHA-256.
- Private directory/file modes and exact five-file inventory.
- FJ-035 validation image absent; adapter output directory absent.

Synthetic negative cases were rejected through identity predicates without
mutating acquired inputs or exposing raw data:

- DAT wrong size.
- DAT wrong SHA-256.
- Missing file identity.
- Helper wrong size.
- Helper wrong SHA-256.
- Malformed layout JSON.
- CRLF-expanded layout JSON (wrong raw size).
- Layout JSON with wrong identity value.
- Relative path escape, nested `../` escape, and absolute path outside the
  private root.

No builder/adapter import or execution, firmware decompression/assembly,
baseline recreation, native execution, or output generation occurred.

## Remaining closure gap

The FJ-050 adapter still requires the exact quarantined FJ-035 validation
image (44,969,984 B, SHA-256
`d3fd3cf9035b7095f96e7e813bb05204813634760f5e869495d8a960f33820b5`) in
addition to the DAT. That image remains absent. Acquiring DAT + helper assets
therefore makes only the **reconstruction inputs** ready; it does not close the
adapter inputs and does not authorize generating the baseline.

## Minimum next action (only one)

Lead/owner should decide whether to authorize a separate quarantined FJ-035
baseline reconstruction job using these exact private inputs, with
`--no-green-led` only, no patch/LED/diagnostic features, exact three-output
hash comparison, and an immediate stop before any FJ-050 adapter invocation.
Until that decision, stop at `RECONSTRUCTION_INPUTS_READY`.

## Gates

- FJ-035 baseline reconstruction: **NOT_RUN**.
- FJ-050 adapter build: **NOT_RUN**.
- Full-repository checkout: **NOT_RUN**.
- Hardware: **NOT_RUN**.
- SD: **NOT_QUALIFIED**.
- Deployment: **BLOCKED**.
- Camera-qualified recipes: **0/107**.
- FJ-035 guard failure, FJ-045 RAM ownership conflict, recovery, publication,
  fail-stop, and whole-firmware `NO_NVRAM` remain unresolved.
- Production and all 107 recipes remain intact.
- No firmware/derived image/helper binary was committed to Git. No MSI,
  SD/camera/USB/flash/NVRAM action, merge, or self-approval occurred.
