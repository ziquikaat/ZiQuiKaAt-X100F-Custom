# FJ-070 — chroma resource resolution

Issue #27. Read-only/host-only. No build, SD/camera, raw bytes, C1–C7,
flash/NVRAM write, code injection, or self-merge.

## Verdict

`RESOURCE_BACKING_RESOLVED_AS_SEPARATELY_LOADED_STOCK_RESOURCE / PROVIA_VALUES_UNAVAILABLE_IN_CURRENT_EVIDENCE / NO_CAMERA_ARTIFACT`

## Reader chain

- Byte reader `0x00cbf9f8` and signed-halfword reader `0x00cbfdf0` resolve
  an ID through `0x00cbf8c4`, then read from runtime resource base stored at
  `0x00fd50b4`.
- Resolver offsets: IDs below `0x19000` are direct; `0x19000..0x1a3400`
  may add `0x3f00` or `0x7e00` by language/state byte; higher bounded IDs
  may add `0x13100` or `0x26200`. Chroma selector/record IDs around
  40429–40967 and coefficient IDs 40720–40838 are below `0x19000`, so no
  language overlay offset applies to them.
- Resource initializer `0x00cc0120` sets base `0x02c68000`, loads first
  `0xd0000` bytes through block reader `0x00cc1188`, then loads bounded
  overlays at resource offsets `0xec300`, `0xf0300`, `0xf4300`, `0xf8300`,
  and `0x10c600` through `0x00cc0f4c`.
- Block readers use descriptor fields at `0x00f308fc+0x6c/0x70/0x78/0x7c`
  and provider `0x00cc04d8` (64 KiB blocks via scratch `0x1104ec0`), with
  bounds checks. This is a separately loaded stock resource provider, not
  a literal payload embedded at the section-6 ID tables in owner Full.
- Fallback initializer can zero/reload resource and writes version bytes;
  that does not make coefficient payload part of Full.

## PROVIA resolution limit

Selector tables `0x01896b74`/`0x01896cd4` contain resource IDs, and record
table `0x01896e40` contains 15 records of four coefficient resource IDs
(40720–40838). ID presence is not coefficient value. Exact PROVIA selector
byte and four signed coefficients require the loaded resource payload or an
exact primary resource artifact; neither is in current authorized evidence.
Identity fallback `[1024,0,0,1024]` and special-film helper remain stock
contrasts, not PROVIA values.

## Consumers

Two publication paths remain established as data flow only:
`0x014d7a54` large ISP structure and `0x014dec38` compact wrapper.
Live View vs still/JPEG labels and refresh trigger remain inference, not
proof.

## Smallest missing artifact

Exact X100F 2.12 stock resource payload/descriptor provenance covering
IDs 40429–40967, or a qualified read-only runtime observation of selector
and four coefficients under known PROVIA/context state. Without it, no
qualified data-record candidate or camera artifact.

Hardware colour validation NOT_RUN; 0/107; deployment BLOCKED.
