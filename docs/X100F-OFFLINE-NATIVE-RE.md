# X100F 2.12 ? Offline native analysis, 2026-12-17 (MSI)

## Provenance and separation

Owner confirmed basis permits offline analysis of the exact firmware copy. This is not a legal determination by the project. Original firmware retained in the private directory, size 53,544,672 B, SHA-256 checked before and after. Never publish the image, private camera backups, Ghidra database, or decompiled source. No USB command, camera access, flash, SD write, boot-file generation or installation occurred. The original ZQF1 packer hash is unchanged.

- Public XPan inspect_dat.py and accompanying recipe pinned to c2c7eccc37d99e5ae51885f0a03499eb556bff02, both SHA-256 verified; extraction plan exactly agrees with the local FujiMod catalog. Parser self-test, header and 10/10 decoded region hashes PASS; all 6 independent FujiMod code fingerprints PASS. The first self-test invocation lacked CLI namespace and failed before extraction; corrected invocation PASS. Unmodified 44,969,984-byte analysis image is PRIVATE, not a file for SD boot.
- Official Ghidra_12.2_build release zip SHA-256 2c2cd776db3c1f6a097ba418922378ac3649cadd5e844a6f5f088ae628a7be67, 569,712,708 bytes, verified before extraction in scratch; JDK25. Headless imported the raw analysis image at 0, ARM:LE:32:v7:default, no global auto-analysis, two focused scripts. 7/7 documented XPan stock anchor words match. 8/8 initial and 25/25 follow-up candidate function decompilations completed. Candidate names and parameter lists are inferred, NOT original symbols/qualified ABI.
- REA repo morluto/rea, MIT, pinned 66c9d5a0e93385a1e6d436e5aa4b76bf5370dc1c, six reference files checked against Git blob identities, stored in scratch. Followed the native guide's focused function, call-reference, evidence and limitation approach using Ghidra directly. REA itself was NOT run: Windows x64 provider does not admit raw ARM (raw NMOS 6502 only); MSI has Node 24.19.0, below repo main's 24.22.1 minimum for v24, and WSL is not installed. Do not bypass that support/identity boundary or modify OS configuration. See https://github.com/morluto/rea/blob/66c9d5a0e93385a1e6d436e5aa4b76bf5370dc1c/docs/providers/raw-binary.md and https://github.com/morluto/rea/blob/66c9d5a0e93385a1e6d436e5aa4b76bf5370dc1c/docs/providers/windows-ghidra-p0.md.

## Material static observations

| Evidence | Meaning | Boundary |
|---|---|---|
| Custom copy candidate 0x00beb690 calls 0x00bb63f4, then common storage backend | Explicit save path differs from the apply-only intent | Do not bind as OK action |
| ISP refresh candidate 0x014b8ac0 calls 0x00c161d8; helper conditionally calls UI wrapper 0x00b51098 with bank 0 in two locations; wrapper 0x00be2490 conditionally calls 0x00bb639c, then same 0x00cd431c storage backend | Potential persistent write even on a nominal live ISP path; not proven RAM-only | Block whole unqualified wrapper/refresh call for OK |
| Setter 0x00bb6ffc was disassembled but Ghidra warns its indirect jump table could not be recovered completely | Property/value/bank ABI and side effects are not complete | No callable adapter until dispatcher is checked against assembly and independent behavior |
| File error and menu input strings found; literal-pointer scan found no usable references in aligned initialized spans | Leads for further static analysis only | No file/scene/renderer/input ABI yet |

The call edges in both paths were checked against the emitted Ghidra direct-call summaries; the bank-zero call argument and conditional storage write were observed in targeted decompilation. These do not establish dynamic reachability in any particular camera shooting state. The broad ISP path may update persistent settings even without writing C1-C7; distinguish both protected scopes.

## Next qualification work

1. Recover setter dispatch, property encodings and caller argument/storage conventions from assembly, and prove narrowly bounded nonpersistent active changes; avoid stock wrapper until all lower-level paths qualified.
2. Trace file-open/read/close and menu scene/input/render calls; confirm on the exact model, not other bodies. Match lifecycle and threading.
3. Confirm memory/stack placement, relocation and native apply-only behavior in offline harness. No stock-image injection while addresses, ABI and ownership remain uncertain.
4. Prove stock SD-boot/return and recovery on the exact body with separately authorized safe procedure and test SD, before producing any hardware test artifact.

Durable derived metadata: docs/evidence/offline-native-re-20261217/result.json. Detailed pseudocode and images remain in the private local analysis directory. Original preset library remains untouched.
