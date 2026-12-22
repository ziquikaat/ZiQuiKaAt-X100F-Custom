# FJ-086-S1 paper-only Film route overlay

Owner Full route 0xc15458: mode/policy branches precede getter call
0xc154b4 (prop 0x1d6,bank0), conversion 0xb524d8 storage->rep3, policy
helpers 0xb53470/0xb53480, then shadow setter 0xbf4b48. Route range
0xc15458..0xc15538 SHA-256
6c64579d1acf95f30b0a43a0028cc0bd0ae39dea715accc3d00389a5a9af18cd.

Preferred paper boundary: substitute effective storage value immediately
after getter and before native conversion, only inside this Film route.
This preserves native conversion, policy and error semantics better than
substituting rep3 after policy. Refresh naturally reapplies; disable means
next refresh uses stock getter value. Active/custom/mirror/persistent body
are not written by this contract.

Not qualified: executable placement/bootstrap, route causality to ISP,
shadow backflow, PTP/EXIF/UI readback, other shadow writers, 0x1d7/0x1d8
effects, async refresh and restore timing remain UNKNOWN. No hook/patch/
artifact/hardware. Verdict PAPER_BOUNDARY_IDENTIFIED / NOT_QUALIFIED.

FJ-086-S2 isolated host audit: Owner Full hash verified; RouteSandbox hook
at return PC 0xc154b8 substituted getter r0 only. Matrix 60 cases PASS:
modes MODES+0x2d+0xff; stored/effective (0,14),(14,0),(13,13), disabled
0/14, invalid effective 255. Each compared with reference route seeded with
effective value; active storage unchanged; write whitelist Film shadow/error
byte; no backend callbacks. Route invocation only; refresh timing, ISP,
EXIF/PTP, backflow, bootstrap, concurrency UNKNOWN.

FJ-086-S2a: same-RAM enable->disable without reseeding output PASS for
0->14->stock and 14->0->stock; invalid override 255 rejected by host guard
before substitution. Policy/error branches remain covered by 60-case matrix
write whitelist; no backend callbacks.

FJ-086-S2b: invalid guard integrated into run_overlay (255 raises before
route); same-RAM enable/disable asserts actual shadow values
14->0 and 0->14 respectively, not only storage. Matrix now 50 valid cases
plus strict guard/restore assertions.

FJ-086-S3 shadow backflow review (existing evidence only): known Film shadow
consumer is serializer/PTP-style read of shadow byte; no positive evidence
found that shadow is copied back to active/custom/mirror/persistent body.
Other shadow writers/readers, EXIF/UI readback, refresh timing and async
interleaving remain UNKNOWN. Absence in existing evidence is not proof of
no backflow. Verdict NO_POSITIVE_BACKFLOW_FOUND / SAFETY_NOT_PROVEN.

FJ-086-S4 paper design: minimal route-scoped proof is one instruction at
getter call site 0xc154b4: replace BL getter with MOV r0,#14 (or #0 for
reverse proof). No new RAM, hook or trampoline. This forces effective Film
storage value before native conversion/policy/shadow, while active/custom/
mirror/persistent storage remain untouched by route contract. It is a fixed
proof, not dynamic recipe selection. Risks: route may not be sole colour
consumer; Live View/JPEG causality, EXIF/PTP/UI mismatch, policy suppression,
refresh timing, checksum/container and recovery remain UNKNOWN. No artifact
created. Separate lead/owner approval required before any build/trial.

FJ-086-S5 isolated equivalence: overlay stored0/effective14 vs stock seeded14
across MODES+0x2d+0xff produced identical shadow result and write trace;
getter in audit is read-only/no backend callbacks. CPU flags/register
differences outside route contract and real getter side effects remain
UNKNOWN. No artifact.

FJ-086-S5a exact bypass model: hook at 0xc154b4 sets r0=14 and PC=0xc154b8,
skipping getter entirely. Execution counters for 0xb510b8/0xbeb0d8/0xbe2500
were zero across modes; shadow matched stock-seeded14 reference.

FJ-086-S5b: overlay shadow captured before reference run; exact compare;
negative mutation assertion verifies harness detects mismatch.

FJ-086-S5c: 60 exact cases (10 modes x 6 stored/effective pairs) compare
shadow+write trace separately; simulator mutation wrong effective mismatches
reference as required.

FJ-086-S5d: 60 exact getter-bypass traces (10 modes x 6 pairs), getter
counter zero, shadow+write trace equals stock-seeded reference; wrong
effective mutation mismatches. Lead sample code was not present in PR
comments/reviews or ChatGPT conversation checked 2026-12-22.

FJ-086-S6 register/CPU compatibility: replacing BL getter at 0xc154b4 with
MOV r0,#14 preserves LR,R1-R3 and CPSR flags, whereas BL clobbers LR and may
clobber R0-R3. Immediately after site route copies R1=R0 (effective value), then overwrites R0=0x1d6,R2=1,
R3=3 before conversion call, so preserved R1-R3 are not consumed. Route
return uses stacked registers, not getter LR. MOV does not set flags; no
flag-dependent instruction intervenes before conversion BL. Therefore
register/flag contract is compatible in bounded route. Getter side effects
outside audit and real CPU/cache behaviour remain UNKNOWN.

FJ-086-S6 correction: 0xc154b8 e1a01000 is MOV R1,R0, carrying effective
Film value into conversion; earlier R1=0 wording was wrong. Protocol paper:
stock PROVIA/ACROS/Classic Chrome baseline; one Fixed ACROS Overlay boot;
expect menu/storage unchanged, Live View/JPEG ACROS-like for PROVIA selection,
Classic Chrome control according to route policy; shutdown/remove SD, stock
return. Stop on abnormality, no repeat. No artifact until owner approval.

Owner approved package preparation 2026-12-22. Private package prepared;
ffboot diff confined to instruction word 0xc154b4 BL->MOV r0,#14.
Hashes in lead report. No SD/camera.

Final preflight PASS: actual derivative word e3a0000e, reverse restores Owner
Full SHA, derivative route in sandbox without register substitution matches
stock-seeded14 shadow across modes.
