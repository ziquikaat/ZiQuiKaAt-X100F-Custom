# X100F 2.12 — native registration dispatch and request producers (MSI, 2026-12-18)

Scope: continue XPan JPEG-derived A-drive evidence and existing native read bridge, exact pinned X100F 2.12 only. No VM, firmware flash, other model, C1-C7, USB/SD/camera/boot operation or actual JPEG. Analysis-only, no proprietary bytes/decompilation copied to project.

## New verified narrow chain
- 0x967960 (prior verified descriptor+52 token registration) has one observed direct call at 0x959a54; 0x9677c0 one at 0x959a8c. Existing owner function 0x95990c contains both. 0x967440 has one at 0x96851c; 0x9676dc has three (0x967578/90/9c), all within 0x96756c. 0x968448 has one observed aligned function-pointer reference at the primary table root 0x950400, no direct unconditional BL in pinned five initialized intervals.
- No direct unconditional BL to 0x95990c in scope, but actual aligned pointer at 0x9882dc. This is not an isolated pointer or a contiguous pointer table. A matching small-tag / pointer pattern with stride 8 spans 0x988248..0x988358, **35 pairs**, every paired tag equal and pointer +0x100000 in peer bank. Tag at 0x9882d8 is 0x1367, handler at 0x9882dc equals 0x95990c. Direct root materialization 0x96860c -> 0x988248 (and 0x9683c4 -> 0x98823c). 0x9685dc focused 50 instructions, one indirect call, decomp independently recognizes table root 0x988248 and adjacent pointer root 0x98824c. This confirms table dispatch family; not runtime reach/all possible tag acceptance proof.
- 8 MOVW immediate-0x1367 candidates across five initialized regions; two exact primary producer sites 0x967310 / 0x967530 and mirror +1 MiB. Actual calls 0x967340 / 0x967560 target 0x968534. Full focused observations identify producers 0x9672dc (33 instructions) and 0x9674f8 (29). Local provenance independently establishes each sets a local variable to tag 0x1367 before call and passes that same local's address; do not call or reconstruct the registration transaction. This joins the prior 12-byte request queue/acquisition evidence to the actual descriptor registration path. Other four MOVW hits not proven related.
- Producers have no observed direct unconditional BL callers; static primary function pointers at 0x950408 and 0x95040c (slots +8 and +12). Root/slot loads independently matched at 0xcc861c / 0xcc8628 (+8) / 0xcc8630 indirect; 0xcc8668 / 0xcc8674 (+8) / 0xcc8684 indirect; 0xcc86b4 / 0xcc86c0 (+12) / 0xcc86d0 indirect. Focused Ghidra exact functions 0xcc85f4, 0xcc8640, 0xcc868c each 19 instructions, one indirect call.

| Wrapper | Exact direct BL sites in scoped image | Confirmed containing function candidates |
| --- | --- | --- |
| 0xcc85f4 | 0xce7254, 0xce72d0, 0x1644df8, 0x1644e98, 0x290f3a4 | 0xce7128, 0x1644dc4, 0x1644e64, 0x290f370 |
| 0xcc8640 | 0x1644e1c | 0x1644dc4 |
| 0xcc868c | 0x1644ed4 | 0x1644ea8 |

- Focused observations confirmed 0xce7128 has 120 instructions and edges to 0xcc859c/0xcc85f4/0xcc8e00/0xcc8e20/0xccdc88/0xcce3c0/0xcbff54. 0x1644dc4 has 26 instructions, 0x1644e64 has 17, 0x1644ea8 has 15, and 0x290f370 has 16. Three of these use common 0x1644324 + 0xcc8e00; 0x290f370 uses 0x1644324 too. 0x290f370 passes static argument 0x28eebac to wrapper 1; its +52 byte is zero in the initialized image and it is not an A/B/C descriptor proved by the prior token pattern. Do NOT classify it as a mounted SD descriptor merely because it is an address. Other caller arguments require dataflow tracing. 0xce7128 looks like the next narrow initialization route; exact role still unqualified.
- 16 focused read-only function observations across three Ghidra jobs (some rechecks). All succeeded and changes were discarded. 41 direct call sites to 0x968534 in scope. 15 to 0x9686e0, 8 to 0x96c5b0. Physical SD mapping/revocation, synchronized callback and handle are not established. A remains best logical candidate due JPEG stage, not a hardware lease.

## Reproduction and checkpoint
Private analysis root C:\Projects\ZiQuiKaAt-FujiOS-private\re-analysis-x100f-212-20261217:
- ghidra-results-xpan-sd-registration-20261218/summary.tsv SHA256 93c267fbf1f6e9ce768c76f20619db8609af1cc98fb8ecf8e8730826bff52ed7
- ghidra-results-xpan-sd-registration-producer-20261218/summary.tsv SHA256 902e84b7e23bf860102edc30a75ea94ef92af44a24c315ac48fdf6b3af6b7aba
- ghidra-results-xpan-sd-registration-caller-20261218/summary.tsv SHA256 af8a630da3f9c69b2ce62943be5347065d71882e918633165cc14e6163c70f96
- Scripts FujiOSXpanSdRegistrationAudit.java, FujiOSXpanSdRegistrationProducerAudit.java, FujiOSXpanSdRegistrationCallerAudit.java.
Scratch root C:\Projects\ZiQuiKaAt-FujiOS-scratch:
- xpan-sd-driver-reg-20261218.py SHA256 5f397d634eae045a49ed0e8ab3ab76344471f12743b51b38fa44e00707df6627
- xpan-sd-registration-args-20261218.py SHA256 2def3c4d36df4e5713c1e1cd7a08d95e4a96ad30d9158f91cf1b5a4202fac609
- xpan-sd-reg-producer-locations-20261218.py SHA256 309f1f4a15255ff327598b1f1f472d924cdff38a2d33617e49acfd55e405fa0a
Pre-edit STATUS checkpoint C:\Projects\ZiQuiKaAt-FujiOS-checkpoints\xpan-sd-registration-pre-edit-20261218\STATUS.md byte-verified.

## Next exact boundary
Trace descriptor object construction/argument provenance at 0xce7128 and 0x1644dc4/0x1644e64/0x1644ea8, including 0x1644324 and 0xcc8e00/20. Trace successful registration, release and mount revocation through actual tag dispatch/0x95990c and context token publication; do not mutate shared contexts, invoke unbounded stock wait or borrow existing callbacks. Compare with A JPEG route. Complete real zqsd_port only with qualified physical drive, worker, request ownership and independent completion. Original SD bridge, recipe pack, scene, UI/core tests untouched in this session. No native port bound. Deployment BLOCKED. Hardware Fn3/preview/OK/JPEG manual acceptance is not run.
