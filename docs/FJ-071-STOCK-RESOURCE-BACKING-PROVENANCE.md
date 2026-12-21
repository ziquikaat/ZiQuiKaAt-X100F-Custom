# FJ-071 — stock resource backing provenance

Issue #28. Read-only/host-only; no build, modification, SD/camera, raw upload,
flash dump, service/debug, external download, or self-merge.

## Verdict

`RESOURCE_PRIMARY_INPUT_MISSING`

## Provider lineage

- Runtime destination is resource RAM base `0x02c68000`.
- Static descriptor at `0x00f308fc` supplies source extents in 64 KiB
  blocks: first extent length `0x52` blocks from block `0x384`; second
  extent length `0x02` blocks from block `0x3d6`. Thus first source extent
  begins at byte offset `0x03840000` in the provider address space and
  spans `0x520000` bytes; second begins `0x03d60000`, spans `0x20000`.
- Provider `0x00cc04d8` converts block index to byte offset, translator
  `0x00c4db00` adds `0xf0000000`, and reader `0x00c4d930` performs bounded
  device reads. Payload is copied directly into resource RAM; no transform
  was identified in this chain.
- Resolver IDs are byte offsets. Chroma IDs 40429–40967 lie in first
  `0xd0000` loaded bytes and below language-overlay threshold. Selector is
  one byte; coefficients are signed 16-bit reads.

## Existing input coverage

- Official DAT identity is exact X100F 2.12, 53,544,672 bytes. Its decoded
  Full image is 44,969,984 bytes and contains code/ID tables, not the
  separately addressed resource extent beginning at provider offset
  `0x03840000` (58,982,400), beyond both DAT file size and Full image size.
- Owner materials contain Full/ffsys/source/manifest only; no resource
  payload artifact. Numeric overlap or section-7 presence is not identity
  proof for this provider extent.
- Therefore exact primary resource input is genuinely unavailable in
  current authorized inventory, not merely absent from Full.

## Smallest missing artifact

Exact X100F 2.12 resource payload covering provider extent
`[0x03840000,0x03d60000)` with provenance, or qualified read-only runtime
observation of PROVIA selector/coefficient IDs under known context. No new
candidate before separate lead review.

Hardware colour NOT_RUN; 0/107; deployment BLOCKED.

## Correction (FJ-072)

Provider address-space size does not prove absence from DAT package:
compressed/mapped records can decode to another destination extent.
The `RESOURCE_PRIMARY_INPUT_MISSING` inference from file/image size is
withdrawn; see FJ-072 coverage result.
