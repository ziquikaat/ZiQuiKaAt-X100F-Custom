# X100F 2.12 — XPan JPEG-to-filesystem anchor (MSI, 2026-12-18)

## Correction to investigation order
Use the already available XPan research first, then confirm its addresses on the pinned X100F 2.12 stock image. Do not restart the 107-recipe pack, host/ARM bridge or unrelated virtual work. The local XPan v2.1.0 source review identified SD RAM boot from FAT32 but did not establish a general native runtime SD read API. No code or payload is reused. The separate local xpan-sd-study-20261217/docs/REVERSE_ENGINEERING.md line 63 identifies JPEG FAT32 save stage 0x28 at 0x015c2ce8 (file SHA256 cc7b8ca922302a7136f8f7c31fa164bdcd68f6451418767230ef0d32489e0698). Treat its labels as leads, not callable ABI contracts.

## Exact stock observations
- Checked the pinned decoded X100F 2.12 image SHA256 0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5. The JPEG stage at 0x015c2ce8 has an actual function prologue; 0x015bf888, by contrast, is an interior location in the candidate at 0x015bf7bc.
- The first read-only focused Ghidra observation of JPEG stage had only 18 instructions because it did not resolve the switch. Verify the table at 0x015c2d2c with four in-range destinations 0x015c2d3c/68/94/bc and default 0x015c2e14. Walk the direct CFG within 0x015c2ce8..0x015c39a8: 812 visited instruction addresses, 18 unique direct callees; no unresolved indirect jump or outside-range exit reported by the bounded walker. Not a proof of all runtime behavior.
- Seven additional read-only Ghidra function observations succeeded, all changes discarded. 0x00cc9484 (22 instructions), 0x00cc9814 (69), 0x00cc9928 (34), 0x00cc9ca0 (61), 0x00cca5a8 (4), 0x00cce5a4 (20), 0x015bfe48 (325). Their derived metadata shows the first four use the same filesystem roots 0x111a26c and 0x111b0d8 as previously verified native open/read/close/seek wrappers. Independent slot-load observations corroborate three offsets.

| Direct stage call site(s) | Callee | Observed slot | Static primary/peer table targets |
| --- | --- | --- | --- |
| 0x015c3208 | 0x00cc9484 | 0xac (load 0xcc94b8) | 0x964958 / 0xa64958 |
| 0x015c3258, 0x015c34f0, 0x015c3568 | 0x00cc9814 | 0xe0 (load 0xcc9884) | 0x9505c0 / 0xa505c0 |
| 0x015c3294, 0x015c32bc, 0x015c35e0, 0x015c364c | 0x00cc9928 | 0xe4 (load 0xcc9988) | 0x950658 / 0xa50658 |
| 0x015c30a8 | 0x00cc9ca0 | 0xbc (decompiler only; independent load still needed) | 0x964abc / 0xa64abc |

Also 0x015c31c8 and 0x015c3418 both call 0x00cca5a8, previously observed in four native filesystem workers. Its direct edge to 0x57e20 is verified; that overlap alone is not a filesystem operation/SD identity proof.

## Reproduce on MSI
Scratch script C:\Projects\ZiQuiKaAt-FujiOS-scratch\xpan-jpeg-cfg-20261218.py SHA256 e5cfc312d5735fba8415096f49abf1030d79301906c92af697d9759253395bdb (private local diagnostics, not payload).
Private analysis ghidra-results-xpan-jpeg-deps-20261218/summary.tsv SHA256 637a2e211bfab058929c18f2421384563e4887e8b3b25fa98f5a75a828d016a0; script FujiOSXpanJpegDependencyAudit.java. No raw firmware bytes or decompilation exported into the checkout.
STATUS pre-edit byte-verified backup: C:\Projects\ZiQuiKaAt-FujiOS-checkpoints\xpan-jpeg-anchor-pre-edit-20261218\STATUS.md.

## Next direct integration boundary (not another general reverse-engineering survey)
Follow 0xcc9484/0xcc9814/0xcc9928/0xcc9ca0 caller argument provenance and actual static table targets into JPEG path/drive selection. Compare with existing logical A/B token and context-bank proof. Identify physical SD and lease/revocation; don't assign A or B by convention. Then qualify read-only private callback/handle and bind existing zqsd_port, retaining SD/RAM-only and no C1-C7 behavior. This is evidence of the JPEG stage reaching the known filesystem family, not physical SD identification or live device behavior.

Native zqsd_port still UNIMPLEMENTED. Existing original bridge, pack, scene and recipe data unchanged. No new VM, package, flash, other model, SD/camera/USB/boot action or physical Fn3/preview/JPEG evidence. Deployment BLOCKED.
