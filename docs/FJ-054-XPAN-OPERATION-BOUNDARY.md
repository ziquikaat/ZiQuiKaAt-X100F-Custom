# FJ-054 — XPan baseline operation and permission boundary

## Verdict

**PERMISSION_UNRESOLVED / RECONSTRUCTION_NOT_RUN.**

The deterministic `--no-green-led`, no-patch stock-baseline operation is
technically describable from pinned public source, but the available authority
does not clearly permit applying it to the newly downloaded official DAT.
This is not a legal conclusion that every private modification is forbidden.
It is a stop at the current authority boundary: no explicit Fujifilm
permission or official interoperability route for this exact operation was
found, while the accepted download agreement restricts reverse engineering,
decompilation, and disassembly, including through a third party.

Base `main` rechecked:
`553d52904640b78a254071eabf425b9cadd36273`.
FJ-053 PR #5 is merged and issue #4 is closed. The three private inputs were
not copied, renamed, deleted, or read for DAT contents in FJ-054.

## Sources read

Project reports:

- `docs/FJ-052-XPAN-CLOUD-INPUTS.md` — 12,336 B, SHA-256
  `6ce4f63b253aaaacc8e3b47532e40b05d2e945ca57b31fb8a6a7e8dae09dfcb6`.
- `docs/FJ-053-PRIVATE-INPUT-IDENTITY.md` — 6,659 B, SHA-256
  `92cc522222a2f5ef0029c31756ebdcc4eca73ce9ef67abeeefe054bb1669492c`.

Pinned public XPan source text at commit
`c2c7eccc37d99e5ae51885f0a03499eb556bff02`, as tracked in the FJ-050
reference and identity-verified in FJ-052:

- `scripts/build_sd_boot.py` — 32,466 B, blob
  `248213c4b73b45151c49efc876297d0498041b27`, SHA-256
  `eaf7b6aeae4cc29262f0d44b431ef4e1b229d691a92e3d8cf6d61bb753405fbc`.
- `scripts/inspect_dat.py` — 17,127 B, blob
  `f673aa32876e77bd236bfdf0c2c4c2cfb5b0037f`, SHA-256
  `04bec3ae9f9cef743ab3960459f19e655d4311dd29afb3dd54795618d655da64`.

Official Fujifilm sources:

- X100F Ver.2.12 firmware page and download agreement:
  <https://www.fujifilm-x.com/en-ca/support/download/firmware/cameras/x100f/>.
  The page says downloading binds the downloader to the agreement; Article 1
  retains Fujifilm copyrights/proprietary rights and grants no right or license
  unless explicitly granted; Article 3 says the user shall not, or have any
  third party, reverse-engineer, decompile, or disassemble the firmware.
- Fujifilm, “Important Notice Regarding Software Modification Tools,”
  December 14, 2026:
  <https://www.fujifilm-x.com/en-my/news/important-notice-regarding-software-modification-tools/>.
  Fujifilm says it has not verified and will not verify third-party software or
  specification-modification tools, warns that installing non-genuine software
  or modifying specifications may damage the camera and affect warranty, and
  strongly advises customers to refrain from using such software/tools and to
  use only genuine Fujifilm software for firmware updates.

No source code was imported or executed. The official DAT contents were not
opened or read.

## Exact operation matrix

The relevant future command shape is the deterministic stock-baseline build
with `--no-green-led` and no `--patch`. Source inspection shows it would
perform these categories of operation:

| Stage | Operation on official DAT / derived image | Clarification relevance |
| --- | --- | --- |
| Identity | Read the whole DAT into memory; check exact size and SHA-256 against recipe. | Identity-only handling already done in FJ-053. |
| Container transform | Bit-invert the DAT payload representation in memory. | Transforms proprietary firmware representation; not ordinary update installation. |
| Header packaging | Slice inverted header parts, verify header SHA/words, apply recipe header edits, and construct a 2,048-byte `ffsys.bin`. | Creates a derived boot header from official firmware material. |
| Region extraction | Slice ten recipe-defined DAT regions; copy raw regions and run a custom method-4 decompressor on compressed regions; verify decoded size/SHA-256. | Unpacks/decodes firmware sections into a flat RAM representation. |
| RAM assembly | Place decoded regions at recipe addresses in a 44,969,984-byte mutable RAM image. | Produces a derived executable firmware image, even if kept private/quarantined. |
| Stock plan edits | Check old words and overwrite five preloaded-startup plan words. | Binary patching of stock code/data. |
| Internal contract location | Scan decoded regions for exact ARM instruction-word patterns; decode MOVW/MOVT and branch-related values; read section-table fields to locate loaders, cache function, flags, allocation and padding. | This is the closest operation to reverse engineering/disassembly: it interprets machine-code patterns and internal loader contracts, even though it does not emit a disassembly listing. |
| Helper installation | Read the 80-byte public helper/layout, patch helper config words, overwrite a raw-section-1 loader slot with helper code, encode and overwrite two BL call sites to redirect execution to the helper, and fill allocation padding from inverted DAT bytes. | Inserts third-party executable code into the derived stock image and changes control flow. |
| Disabled options | `--no-green-led` skips early LED installation; no `--patch` skips declarative patch application. | Reduces feature scope but does not change the extraction, interpretation, patching, helper insertion, or derived-image creation above. |
| Output | Write `ffsys.bin`, `ffboot.bin`, and `build_manifest.json` with sizes/hashes and preload metadata. | Creates the exact quarantined validation/boot artifact set; distribution is not required for the permission question to arise. |

`inspect_dat.py` is not a separate permission route. Its inspect/unpack paths
also parse the DAT header, invert/decompress regions, assemble RAM, and can
write section binaries plus a flat stock RAM image. FJ-054 did not run either
path.

## Authority analysis

### Owner permission is not rightsholder permission

The owner approved private storage and accepted Fujifilm's download terms.
That authorizes Muse to act for the owner within those terms; it does not
grant Fujifilm's copyright/proprietary rights or waive Article 3.

### XPan/FujiMod public licenses are distinct

The pinned XPan scripts are GPL-2.0-only public source. That license can cover
the scripts/helper source material as provided by their authors, but it does
not license Fujifilm's official firmware, decoded sections, or a derived
image containing official firmware material. Public availability and online
reports of successful mods do not establish Fujifilm permission.

### No explicit permission/interoperability route found

The bounded search found:

- the restrictive X100F download agreement;
- Fujifilm's December 14, 2026 notice strongly advising against third-party
  modification software/tools;
- no Fujifilm statement authorizing private unpacking, section extraction,
  binary patching, helper insertion, or SD-boot reproduction from the official
  DAT;
- no official X100F firmware interoperability program that covers this exact
  host-side reproduction.

The Fujifilm camera-control SDK agreement found in search is a different
product/license and also restricts reverse engineering of that SDK; it does
not authorize firmware modification. It is not relied on as permission.

### Why clarification is required

The narrow uncertainty is not whether the build is deterministic, private,
no-LED, no-QoL, or non-distributed. It is whether Fujifilm considers the
combined operation—especially container inversion/decompression, internal
machine-code pattern location, stock-word patching, third-party helper
insertion, BL redirection, and creation of a derived boot image—to fall within
Article 3's reverse-engineering/decompilation/disassembly restriction or
otherwise outside the download license. Muse should not resolve that
rightsholder-license question by inference.

## Smallest actionable missing permission

One written clarification/permission from Fujifilm covering the exact private,
non-distributed host reproduction operation, or a lead/owner decision to stop
this reconstruction route. A maintainer statement can clarify project intent,
but cannot substitute for Fujifilm's firmware rights unless it produces an
authoritative Fujifilm grant.

## Draft clarification question (not sent)

> For a personally owned FUJIFILM X100F and the official Ver.2.12
> `FPUPDATE.DAT` downloaded under the X100F License Agreement, does Fujifilm
> permit a private, non-distributed host-side process that verifies the file
> hash, decodes/unpacks its sections, locates internal loader contracts from
> machine-code patterns, patches five stock words, inserts an 80-byte
> third-party helper, redirects two branch instructions, and writes a derived
> SD-boot image solely for the owner's camera research, with no firmware or
> derived image distributed? If not, which of those operations are prohibited
> under Article 3, and is there an official permission or interoperability
> route?

No message was sent. The draft contains no firmware, private path, token, or
machine-specific secret.

## Decision

Stop before reconstruction. Preserve the FJ-053 private inputs unchanged.
Do not rerun the builder, import the adapter, generate firmware/SD output, or
treat technical determinism/no-LED/no-patch as legal permission.

## Gates

- Baseline reconstruction: **NOT_RUN**.
- Adapter import/build: **NOT_RUN**.
- Hardware: **NOT_RUN**.
- SD: **NOT_QUALIFIED**.
- Deployment: **BLOCKED**.
- Camera-qualified recipes: **0/107**.
- Production and all 107 recipes remain intact.
- No MSI, camera/USB/flash/NVRAM action, external message, merge, or
  self-approval occurred.
