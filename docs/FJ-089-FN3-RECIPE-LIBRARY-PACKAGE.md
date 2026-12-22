# FJ-089 Fn3 Recipe Library package
Milestone: Fn3 opens Recipe Library, select recipe in session, Live View/JPEG.
Architecture: Fn3 claim -> picker state -> recipe projection -> route-scoped
effective overlays (Film 0xC154B4, Kelvin 0xC0BC18, other native routes TBD)
-> common refresh -> Live View/JPEG. Preview/OK/Back/Disable, no C1-C7/NVRAM
by design. Blockers: R10 Fn3 handler/claim, owned session RAM/code placement,
picker UI surface, refresh publication timing, remaining recipe fields.
107 pack intact, capacity 255. No fixed-colour trials, no artifact yet.
Audit: dispatcher 0x1477D28 28 BL sites; assignment helper 0x145DDF8;
mapping 0xBEDBB0. Shooting-state Fn3 caller/producer/claim UNKNOWN.
No owned RAM/code; native Fn3 reuse + stock session field hypothesis.
Refresh generic, APPLY_CUSTOM_ISP wrapper backend risk unqualified.
Conversion verification: 0x18 ptr E56798 8 rows identity rep0=rep1, input2->slot2.
0x20 ptr E591C8 2 rows. 0x1CE/0x1D0 ptr E574A8 64 rows; 0x3E is rep1 at
row58 (rep0=58), row62 unsupported. 0xB533BC(0x20) source UNKNOWN.
Trace correction: 0xB533BC(0x20) returns 0 (special-case), not table scan.
Chain 13CA908: value0 -> prop18 rep0->1 slot0 -> global byte -> gate145DDF8
(mapping BEDBB0, assignment getter, prop1CE rep1->0, helper145CCEC);
gate nonzero returns, zero generic14A8D98/-1. Dispatcher next 13CA94C.
Scenario 188DE40->13CA6E0 checks C0EFA0(14A),145C1CC(18,20)==1,
147515C(20)==0 then 1465B78/14A2BD4(93E/50A).
28 dispatcher sites mapped; B533BC table E45874 trigger->slot:
20->0,2035->2,4->3,5->4,3->5,2025->6,23->7,0->8,2053->32.
CORRECTED: action2035 slot1 site13CBB74; action0004 slot2 Fn3 candidate.
Fn3 handler 13CB904 scenario entry 188DE88. Pre-resolver checks:
global byte, C09140(60),146AB80, getter prop1BD==1, byte, C08710,
trigger2035->slot1->gate145DDF8; gate nonzero return, zero generic/-1;
else resolver1477D28 at13CBB74. Press/hold/release UNKNOWN.
Claim candidate before resolver/gate, unqualified.
Fn3 suppression sandbox: replace BL resolver13CBB74 with MOV r0,#0;
then SUB r0,#1, CMP#3, switch default return0. No RAM/NVRAM write in
local path; other buttons untouched by single-site change. Hardware
press/hold/release and stock suppression unproven; no artifact authorized.
Resolver return branches: 0->handler0,1->handler1 no stock call,
2->handler-1,3->1381A1C,4->complex. Suppression candidate MOV r0,#1
at13CBB74 (handled/no stock local), caller semantics still UNKNOWN.
Owner approved Fn3 Suppression package preparation 2026-12-22.
Private package prepared; hashes in MANIFEST. No SD/boot authorized.
