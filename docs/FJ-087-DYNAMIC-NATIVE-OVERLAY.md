# FJ-087 Dynamic Native Overlay feasibility

FJ-086 Fixed ACROS Overlay: owner/lead-reported real X100F success including
normal stock return. EXIF and no-C1-C7/NVRAM not independently verified.

Goal: Fn3 toggles ACROS overlay on/off, Live View/JPEG update without reboot.
Required edges: (1) Fn3 event claim/suppression, (2) owned state storage,
(3) route conditional effective value, (4) refresh/publication trigger,
(5) disable stock reevaluation, (6) concurrency/failure semantics.
Existing evidence does not yet qualify Fn3 producer/claim, persistent owned
RAM placement, or refresh trigger. Paper verdict FEASIBILITY_BLOCKED on
state+Fn3+refresh edges; no artifact/hardware.

Muse split: Fn3 event path and colour refresh. Existing evidence: Fn3 slot
index2/KEY_LEFT/FUNC3_SET, event-4 gate, conditional C_REC routes; normal
producer/claim/exclusive suppression unproven. Common refresh 0xC161D8 calls
Film route 0xC15458; ordinary Fn3-triggered refresh invocation/timing and
Live View/JPEG publication unproven. No new scan/artifact.

FJ-087-S3: exact Fn3 press event, claim/suppression of stock Fn3, and
press/hold/release discrimination remain UNKNOWN from existing evidence.
Repeated-toggle avoidance cannot be qualified without event semantics.

Zaka R9 (lead-reported): intended RAM overlaps L2 page-table pool; do not use
unowned RAM. New hypothesis reuse native Fn3 code region, unqualified.
FJ-087-S4 refresh: common refresh calls Film route; immediate Live View/JPEG
publication timing after toggle UNKNOWN.

Direct split (no Zaka): KEY_LEFT string 0xDFC30C, table entry
0xEA3980 packed 0x00040109 + string pointer; FUNC3_SET string 0xDDE574 with
no aligned literal reference. No handler/press-hold-release/claim proven.
Table consumer search: no aligned literal refs to 0xEA3800..0xEA3A00 step
0x100; consumer/press-hold-release/suppression UNKNOWN. Stop bounded pass.
