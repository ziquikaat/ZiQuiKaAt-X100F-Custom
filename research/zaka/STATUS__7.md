# X100F 2.12 — RE status

## Round: 2026-12-22 (v6)
Inputs unchanged: FPUPDATE.DAT c0d4c319… ; owner flat bfbdda4c… ; analysis flat adf69277…
(mapping addr == file offset still holds).

Closed this round

### Priority A — conversion table model: RESOLVED (R5 retracted)
- Loop at 0xBEBE64 terminates ONLY when all four columns of a record equal **0x0000FFFF**
  (`movw r6,#0xFFFF` at 0xBEBE98; four compares at 0xBEBEA4/B0/BC/C8; beq 0xBEBF44).
  There is no iterator bound anywhere.
- 0xFFFFFFFF is NOT a terminator (≠ 0x0000FFFF) and never matches → an all-0xFFFFFFFF row is
  inert: the scan would silently continue into the next block. Not triggered in this table.
- 0x7FFFFFFE is only checked on the OUTPUT (`cmn r0,#0x80000002` at 0xBEBFBC) → latch 0xFAE7CC=1,
  return 0. Never a terminator, never input-side.
- Measured table at 0xE5A598: 20 rows (extent 0x140) + sentinel row 20 at 0xE5A6D8 = FFFF×4.
- **RETRACTED: 499 rows / 0x1F30 / "439 of 499 unreachable".** Root cause reproduced
  mechanically: the first all-0xFFFFFFFF row is at 0xE5C4C8 = index 499 (distance 0x1F30), and
  scanning 499 rows as one table yields exactly 439 non-first-claimant rows. R5 used the wrong
  terminator constant.
- Corrected: 20 rows; 18 reachable via the uxtb shadow path (rows 7 and 15 have rep3 =
  0x7FFFFFFE); 1 row (15) is not first claimant of its own rep3 key; 15 distinct wire values;
  244/256 byte values → wire 1.
- Consequence: R5 §2.4 P2 is void; P1's practical claim is REFUTED for block 0 (keys are
  unique and reachable, so permuting the rep3 column does change which rep4 an ordinal
  yields — editing rep3 is behaviourally visible). P3 (fallback = 1 = row 0's rep4) stands.
- R5 §2.5 wire table recomputed from the 20 rows: unchanged (0,2,4,6 → 1 ; 0,7,15 → storage 0).

### Priority B — LV / still route: BLOCKER (positive structure found, identity not)
- rep4 goes on the wire as a **TLV element: tag 0xD001, len 4** {1, rep4 lo, rep4 hi, byte4}
  built at 0x148381C (called from 0x14895A0), published by 0x1482530 → msg **0x12FE**,
  p1 = stream byte length.
- Second, separate carrier: builder 0x148723C → 0x14863A4 → 0x15331B0 → 0x164C0AC = msg
  **0x1300** (len 0x14), same 5-word layout {block 0x011AA464, p1, p2, handle, 0x1532EAC},
  but the stream is UNtagged; the parameter id lives in shared RAM at [0x119D998+0xD2D8].
- Stream buffer is FIXED at 0x11A8664.. (append primitive 0x147915C: *counter, low byte,
  high byte) — not the 0x011AA464 block itself.
- Dispatcher: 97 codes listed at 0x1894964; 96 branches rebuilt in 0x148723C (92 call a
  per-code writer, 4 call none). Codes 0x5007/0xD171/0x5016 get flag 0x80000000 when any of
  bits 0x18/0x17/0x1B is set; 0x5007 also saturates to 200, 0x5016 to 0.
- Wrapper correction: 0x14A8B54 is NOT caller-less — one BL caller at 0x1396084, itself at
  slot 0x18659A0 (index 4) of a pointer table (0x1865990..0x18659D4). 0x1447AE0 / 0x1447B98 /
  0x144CC68 remain table entries. **0x1486B2C is a stub returning 0** → that branch is dead.
- Blockers (with addresses): parameter-id name table absent (1465 MODE_* strings, zero word
  references); request-code source table 0x107A400 is all-zero RAM; bits 0x17/0x18/0x1B unnamed;
  IPC peer contract outside the image.

Evidence corrections issued: E21 (refuted), E26 (jump-table base is 0x14BFD14), E33 (word3 is
p2 flag, not len; 0x12FE is not the only carrier), E62 (scope: 3 setters, only 0x12FD traced),
E53+439 (retracted). New rows E66–E98 in the R6 TSV.

Open / blocker
- LV vs still vs JPEG identity: needs the peer module contract, a parameter-id name table, or
  runtime 0x107A400. Not resolvable from these bytes.
- Identity of 0x1CF23E4: unchanged negative (outside this image).
- Native meaning of rep4: still unproven → still no column patch proposal.

Do not reopen: allocator/bootstrap/tracer census (FJ-082/083).

Deliverables this round
- FujiOS_R6_Converter_Sentinel_Route.txt
- Zaka_X100F_Evidence_Table_R6_20261222.tsv (33 rows E66–E98, incl. 5 CORRECTED/RETRACTED)

## Round: 2026-12-22 (v7)
Inputs unchanged (mapping addr == file offset still holds).

Priority R7 — PTP boundary classification: RESOLVED ON THE PUBLISHER SIDE, BLOCKED ON THE RECEIVER
- 0x12FE / 0x1300 are PROPERTY-LAYER messages, not the image-processing path:
  * 0x12FE element = TLV tag 0xD001 + len 4 + value from the native prop 0x1D6 converter, inside one
    instruction sequence at 0x148381C (tag 0x1483838, call 0x1483884 -> 0x1479AEC -> loads 0x1D6).
  * 0x1300 comes out of the 97-code dispatcher; code space = 13 standard 0x50xx + 84 vendor 0xD0xx,
    zero internal ids.
  * the property module calls wire-code classifier 0xC0E6C0 from serializer branches (0x14888A8 /
    0x14888C0 / 0x148BF9C / 0x148C058) and appends the result into the stream.
  * no DIRECT BL from the six publisher functions to any dirty/recalc/policy/apply function.
- 0x1015/0x1016 receive path: NOT IN THIS IMAGE. They exist only in OperationsSupported lists
  (0x189A41C, 0x189A4D4, 0x189A504) consumed by DeviceInfo builders; neither constant is encodable as
  an ARM immediate, no movw #0x1015 exists, and all four movw #0x1016 hits are halves of offset
  0x11016. Receive glue 0x1647600 copies 0x1CF2328 -> 0x1CF23E8 and no in-image code reads it; all 20
  accesses to the 0x1CF2300..0x1CF2400 window sit inside the glue module. The 0x2A06xxx PTP/SICD
  module has zero references to 0x12FE/0x1300/0x1CF2xxx/0x11AA464.
  => SetDevicePropValue(D001/D017) -> native apply/store/refresh is NOT traceable; no persistence claim.

Corrections issued this round
- E84: write target is 0x011AA464 (not 0x011A8664); verified from the instruction sequence.
- E98: RETRACTED (mechanism). Live serializer calls the converter as from=3/to=4. Ordinal lookup for
  the same prop does exist (0xC167DC, 0->3), and the two-leg composition is invariant under a rep3
  permutation (measured 0/20). Single-leg path IS sensitive (byte 3: 2 -> 5).
- 244/256 -> 242/256. Mechanism: predicate reads latch 0xFAE7CC; keys 0x02/0x04/0x06 hit rep4 =
  0x7FFFFFFE so latch=1 and the serializer falls back to 1. 14 non-1 inputs, 15 distinct wire values.
- Catalogue is 97 codes, not 96 (0x1894964..0x1894A26 = 0xC2 bytes).

Open / blocker
- The peer contract for mailbox 0x1CF2380 / shared block 0x11AA464 (id -> payload -> consumer) is
  outside the mapped image. Need a second image of the same model or the IPC contract document.

Deliverables this round
- FujiOS_R7_PTP_Boundary_Classification.txt
- Zaka_X100F_Evidence_Table_R7_20261222.tsv (18 rows E84c..E115, incl. 3 corrections and 2 negatives)

## Round: 2026-12-22 (v8 — handoff, targeted reads only; no new sweep)
Inputs unchanged (adf69277… ; addr == file offset).

1) Dispatcher branch for wire code 0xD017 — RESOLVED
- Catalogue at 0x1894964: 97 entries, 0xD017 = index 19 (20th), vendor block after 13 standard 0x50xx.
- Dispatcher 0x148723C decision path (r4 = u16[0x119D998+0xD2D8]):
  0x14873BC cmp 0xD17C / 0x14873CC cmp 0xD100 / 0x14873D8 cmp 0xD008 (bhi) -> 0x14874DC
  0x14874DC cmp 0xD01E (bhi no) -> 0x14874EC cmp 0xD017 ; beq at 0x14874F4 -> body 0x1487CA0
- Body 0x1487CA0: sub r0,fp,#0x20 ; bl 0x1479D08 ; b 0x1488AF8. Unique entry (branch-target scan
  over 0x148723C..0x14888B20 yields only 0x14874F4). Not one of the 4 no-call branches.
- Writer 0x1479D08: getter 0xB524E8(native 0x1AF, byte[0x112F560+0x3F], from=3, to=4);
  ==0 -> append 0x2710 via 0x147915C; else getter 0xB524D8(same args) -> uxth -> append.
  Two call sites only: 0x1487CA4 (this branch) and 0x1483C30 (inside tagged 0x12FE publisher).

2) R7 E109 vs R5 E48 — RESOLVED IN FAVOUR OF R5 E48 ; E109 SCOPE RETRACTED
- 0x16491B0 (dump 0x16491B0..0x1649220): r3=u32[0x1CF23E4]; if r3!=0 -> r0=u32[0x1CF23E8],
  r1=u32[0x1CF23EC], r2=u32[0x1CF23F0], blx r3, u32[0x1CF23E4]=0; then r3=u32[0x1CF23F8],
  r0=u32[0x1CF23F4], blx r3, clear 0x1CF23F8.
- Cause of E109's negative: base 0x1CF2320 is materialised by movw/movt (0x16491B8/BC,
  0x16491CC/D0, 0x16491EC/F0, 0x1649200/04) and fields are read as base+off (0xC4/0xC8/0xCC/0xD0/
  0xD4/0xD8). Literal-word scan finds 1 ref to 0x1CF23E8 only (0x164620, stub pool); window census
  was bounded to 0x16474BC..0x1648040, which excludes 0x16491B0. Base-formation immediates for
  0x1CF2320: 207 sites (incl. 0x16491B8, 0x16491EC).
- Therefore "0x12FE payload copied but never read" is INVALID. It is read and dispatched to a
  callback; callback pointer is runtime-registered via 0x12FD (setter 0x164AB2C, export table
  0x18C42EC), and payload word 4 (0x1532EAC) is called directly as second slot.
- Still open (unchanged substance, new reason): semantics of p1/p2/block, and any apply/store/
  refresh chain — callback body is outside the image. Do NOT cite absence of a reader as evidence.

3) String "[DEV] netPtpDevSetPropValueRequestRemote" @ 0x02A96A08 — direct xref FOUND (single)
- Only reference: movw/movt pair 0x2A06F44 / 0x2A06F48 (r1 = 0x02A96A08) inside function
  0x2A06EF4; call site 0x2A06F54 -> bl 0x29E9230, which is an empty stub (str fp; add fp,#0;
  sub sp,fp,#0; pop {fp}; bx lr). r0 at the same site = 0x02A96994 ("PTP "). Caller of
  0x2A06EF4: 0x2A0DC78. No word/literal-pool reference exists; zero refs to 0x12FE/0x1CF2xxx
  in that module therefore still holds.

Files unchanged this round (no new deliverable); figures above are handoff data only.

## Round: 2026-12-22 (v9 / R8 — backend contract + persistence)
Inputs unchanged (adf69277… ; addr == file offset).

RESOLVED
- 0xCC5890 = LOAD(dst,len,off) of one 0x1678-byte shadow block at 0x11AF494: rebuilds staging
  0x11B3638 from 5 sources (0x1115708/0x10, 0x11AF4A4/0xE74, 0x11B0318/0xC0, 0x11B03D8/0x700
  via 7×0x100 loop, 0x11B0AD8/0x32) then memcpy(dst ← staging+off, len).
- 0xCC59AC = STORE(src,len,off): memcpy(0x11AF494+off ← src, len), 0xCC53F0 (header checksum
  15B sum two's complement at +0xF + reconcile vs ROM 0x1115708 + log 0xC6BEC8 with codes 0xF3D34);
  ONLY if off+len > 0xF44 → 0xCC78AC (commit record B).
- Descriptor = {u32 ptr@0, u16 len@4, u16 off@8}; NO id/channel/seq. Observed
  (0x1122E3C, 0xE74, 0x10) = whole param body; built at 0xBB651C/0xBB6524 (LOAD 0xBB650C,
  STORE 0xBB639C via 0xCD42F0/0xCD431C).
- "Queue/helper around 0xCCA5A8" REFUTED: 0xCCA5A8 is a 16-byte thunk → 0x57E20 → context query
  (0x52030 compares 0x48D2C() with 0x5C088; else 0x4EA98 reads +0xCC of current context).
  Value used ONCE to pick 0xCCACC8 vs 0xCD0810, both branches converge; never used again.
  Zero queue/ring/semaphore calls in either backend (BL census in report §3.2).
- Real consumer chain: shadow → 0xCC53F0 (integrity) and, tail only, 0xCC78AC (record B).
- Four mechanisms separated: RAM sync (memcpy), integrity (0xCC53F0), persistent write
  (0xCC5310 → 0xCC3754(*0x105A948) → block store 0xCC4054/0xCC43AC → 0xCC2468 →
  0xCC0D30/0xCC04F4 → 0xC4DB00/0xC4D560 → MMIO 0xFFF140xx), delayed flush (0xCC5A54 modes 0..3,
  0xCC7338 threshold; 9 external call sites, none in 0xBB0000–0xBF0000).
- Record A (type 2, handle 0x105A948, 0x1000B): +0x4 ← 0x11B0318 (0xC0), +0x104 ← 0x11AF4A4
  (0xE74 body), +0xF78/+0xF79 ← 0xF36A1/0xF36A3; header 0x10 NOT persisted. Change detection =
  memcmp 0xF7B vs committed 0x1059948 (no dirty flag).
- Record B (type 3, handle 0xFB4954): +0x4 ← 0x11B0AD8 (0x32), +0x104 ← 0x11B03D8 (0x700).
- Load 0xCC5B80: record A → 0x1059948 → 0x1058948; magic 0xAA @0x1115708+0xE + checksum;
  invalid → 0xFF fill + ROM default body 0xF61EA0 + save(0); valid → shadow header ← 0x1115708,
  body ← 0x1058A4C (= record+0x104).
- RAM-only path EXISTS: 0xBE2490 gate r2 ≠ 0 (0xBE24AC → 0xBE24E4) → only 0xBB6FFC, no load,
  no writeback. gate == 0 → load + apply + (ret==1) whole-body writeback.
- Consequence: film byte (0x1122F4E → body off 0x112 → shadow 0x11AF5B6 → record A off 0x216) is
  NOT isolated: once written to shadow it is serialized by the next wholesale save. Film path
  never calls save itself. 0xE84 ≤ 0xF44 → never triggers record B commit.

OPEN / blocker
- Media identity of the block store (record type ↔ physical partition; is it the same store as
  C1–C7): needs partition/record map or driver strings — UNKNOWN.
- Whether a periodic task calls 0xCC5A54 / 0xCC7338: not provable from this image alone.
- 0xBB6FFC per-class return values (which classes return 1): dispatcher 0x42A table not expanded
  (Film Swap excluded by instruction).
- Identity of 0x48D2C / 0x48D00 (gate source): UNKNOWN, does not affect conclusions.

Deliverables this round
- FujiOS_R8_Backend_Contract_And_Persistence.txt
- Zaka_X100F_Evidence_Table_R8_20261222.tsv (E116–E144, incl. 5 negatives)

## Round: 2026-12-22 (v10 / R9 — loader region ownership; analysis only)
Inputs unchanged (adf69277 for work/img.bin; owner full bfbdda4c…4358).

RESOLVED (static, positive references only — no zero-ref reasoning)
- L1 table confirmed: base 0x00108000 from config word 0x5BACC; single TTBR0 write 0x58C88;
  single DACR write 0x57A78 = 0x55555555 (all domains client); SCTLR M/I/C = 0x58CA0/0x58EC8/0x58EE8.
- DDR is mapped with 16 MB SUPER-SECTIONS (attr 0x54C06: bit18 + S + TEX[2] + AP=0b11 + B,
  XN=0) — corrects the earlier "1 MB section" assumption.
- XN=0 and AP=0b11 for the whole 1 GB ⇒ RWX uniform; no per-region permission exists by default.
- L2 pool found: 0x88000 + n*0x400 (n<0x200), counter 0x7F4F4, free head 0x7F4F0; 0x580D0 writes
  4 KB descriptors; 0x58218 installs coarse L1 entry. ⇒ 4 KB split is possible, unused by default.
- Preload helper fully decoded: reset redirect 0x20 → 0x103000, RMW of 10 regs 0xFFF0C280..0xFFF0C298,
  DSB, restore, jump 0x100. Declares nothing, allocates nothing.
- Section table: 10 x 0x24 records at 0x950040, terminator id 0xFF at 0x950184, spare id 8 at
  0x950160 (all zero, consumed by nothing). Loader looks up only ids 0 and 5; OS looks up 1,2,6,7.
- "Hole" 0x7FEC0..0x1E0000 is NOT empty: SYS/IRQ/ABT/UND/SVC stacks at 0x80000/0x81000/0x82000/
  0x83000/0x85000, L2 pool 0x88000..0x108000, L1 0x108000..0x10C000, init structs 0x10C000/0x12C004,
  locked slot table 0x14BF00 (counter 0x14C026) called from section-5 via 0xCD0880.
- Section-0 code is live after boot: 5,626 call sites from outside into 170 of its functions.

BLOCKERS (stop here)
- B1: no owner/reservation record exists anywhere in the image; the section table is a placement
  record, not an ownership one ⇒ cannot prove a "loader-managed, preserved private region".
- B2: PRRR/NMRR never written (0 hits) ⇒ cache/memory type unresolved statically.
- B3: proving a specific hole range is ours needs the runtime census (G3) — out of scope this round.
- B4: 0x103000-0x107C00 overlaps L2 pool slots n=492..511 (0x104C00..0x107FFF) — runtime dependent.

Do not reopen: allocator/tracer census (FJ-082/083).

Deliverables this round
- FujiOS_R9_Loader_Vung_Nho.txt
- Zaka_X100F_Evidence_Table_R9_20261222.tsv (E145–E171, incl. 2 blockers + 1 risk)

## Round: 2026-12-22 (v11 / R10 — Fn3 assignment resolver; analysis only, no patch, no hardware)
Inputs unchanged (work/img.bin adf69277… ; addr == file offset).

RESOLVED — the whole Fn slot chain, instruction-level
- Fn3 is NOT a hard key handler. It is SLOT 2 of an 8-slot table; behaviour = 1 byte of a property.
- slot register = u8 at 0x119D998+0xB4EC (set at 0x13CA92C from a conversion, see blocker).
- slot → property id: 0xBEDBB0, jump table 0xBEDBC8 (7 entries + default):
  1→0x1CF, 2→0x1D0, 3→0x1D1, 4→0x1D2, 5→0x1D3, 6→0x1D4, 7→0x1D5, else→0x1CE.
- 0x1D0 = UI_SETP_FUNC3_SET, proven at 0xB624E4 (cmp r0,#0x1d0 ; beq 0xB654C8 ; movw/movt 0xDDE56C).
- read path: 0xBEDC2C(slot) → 0xBEDBB0 → 0xB510B8(id,0) → 0xBEB0D8 ; uxtb.
- WRITE path (stock menu assign): 0x14C3524: ldrb slot → 0xBEDBB0 → 0xB524D8(0x1CE, v, 0, 1) →
  0xB51098(prop, value, 0). Landed prop normalisation: 0x147DAA4 maps vendor props
  0xD361/0xD362/0xD386..0xD389 → slots 5/0/1/6/7/2 (slot 2 ⇔ 0xD389).
- *** RESOLVER: 0x1477D28 *** — ldrb slot; bl 0xBEDC2C; cmp r0,#0x3F;
  ldrls pc,[pc,r0,lsl#2] over a 64-entry table at 0x1477D5C; else default 0x1478AD8.
  Case bodies end with r0=3 (=handled) / r0=0 (=not handled) and jump to epilogue 0x1478B2C.
  Only the selected case runs ⇒ replacing one table word kills the original behaviour with no
  key hook, no event swallowing, no I-cache flush.
- Secondary resolvers: 0x14AD934 (index = value-2, 44 entries, generic), 0x14AD610
  (index = value-1, 62 entries, movie mode only, emits action codes consumed by 0x14A93C4).
- Event producer (KEY_CODE path, not the Fn path): 0x1532918 → 0xCD03BC ring at [0xF600D8],
  40×8 bytes, u16 id at +4, count 0x11BBFFC+8, overflow flag +9. Key log-name table 0xEA3940
  ({u16 id, u16 code, char*}), single consumer 0x14558F0 (caller 0x1457608).
- KEY_CODE enum fully decoded: 197 values 0x00..0xC4 via the name dispatcher 0xB89304
  (0x1A=LEFT, 0x1C=FUNCTION, 0x2F=ND_FILTER, 0x30=ISO, 0x3E=USB …).
- Fn does NOT travel through the event queue: all 28 call sites of 0x1477D28 sit in the
  0x13Cxxxx/0x13Dxxxx scenario handlers, each passing a fixed trigger id
  (0x20×2, 0x2035×2, 0x27×2, 0x203C×2, 0x32×2, 2,3,4,5, 0x2023×2, 0x2024×2, 0x2025×2).
  Those handlers have ZERO BL callers — referenced only from the pointer table at 0x188D274
  (e.g. 0x13CA6E0 ↔ 0x188DE40) ⇒ indirect call graph, which is why the press→handler edge is
  not statically linkable.

PROPOSALS (not tested, no hardware)
- A (recommended): pick an unused value V (0x3E currently routes to default 0x1478AD8),
  write *(u32*)(0x1477D5C+4*V) = our handler, and force prop 0x1D0 to V either by
  0xB51098(0x1D0,V,0) at boot (RAM-only; persist risk) or by hooking 0xBEDC2C when
  LR==0x1477D4C and slot==2 (no settings change at all).
- B: hook the bl at 0x1477D48 (needs ARM/Thumb + I-cache handling).
- C: patch a case body (0x1477F20 for value 0x1A) — not recommended, one value only.
- Handler must return r0=3 and branch to 0x1478B2C.

BLOCKERS (stop here; need runtime data, not more static work)
- B1: which physical key sets slot=2 is not provable: slot = 0xB524D8(0x18, prop 0x20, 0, 1),
  the conversion table lives in the property module outside this image.
- B2: no id↔key table for the 12 trigger ids.
- B3: factory value of prop 0x1D0 unknown.
- B4: 0x119D998+0xB4E3..0xB4EB (8 bytes below the slot) are cleared by 0x14A93C4 when
  action code is 0x32/0x39 — do not reuse as private state.
- Needed: runtime dump of 0x119D998+0xB4E0..0xB500 + prop 0x18/0x20 around a Fn3 press,
  and the stock value of prop 0x1D0 before/after changing Fn3 in the menu.

Do not reopen: allocator/bootstrap (R9), RAM gap (R9), IPC/PTP (R7), colour pipeline (R5–R7).

Deliverables this round
- FujiOS_R10_Fn3_Resolver.txt
- Zaka_X100F_Evidence_Table_R10_20261222.tsv (E172–E207, incl. 2 blockers + 2 risks + 2 proposals)

## Round: 2026-12-22 (v12 / R11 — Film Simulation popup route)
Inputs unchanged (addr == file offset). Static only; no patch, no hardware.

RESULT — the popup is NOT downstream of the resolver call sites
- Two independent families exist and only meet at the property/UI layer:
  A (key): action id -> 28 resolver sites -> 0x1477D28 -> table 0x1477D5C -> action code -> post(0x1F)
  B (prop): post(prop) -> segment chain -> scenario dispatcher 0x1367364 -> screen
- Film Simulation lives in family B. Stub 0x14955B8 posts prop 0x1D6 and has EXACTLY 2 BL callers
  in the whole image: 0x142EAC0 and 0x1446738 (both scenario condition functions).
- Scenario 0x64 owns 0x142EAC0: matrix 0x188D528, cond table 0x18721C8 (cond[17]=0x142EAC0),
  action table 0x1865C48 (all-NULL -> condition-driven scenario), stride 5.
- No BL from resolver region 0x1477D28..0x1478B40 reaches 0x142xxxx/0x1446xxx -> cutting a
  resolver call site cannot remove a family-B popup.

WHY V1/V2 PROVED NOTHING (4 independent reasons, all static)
- L1: 0x13CBB74 / 0x13CC85C are 2 of 28 sites, both of the SAME action id (0x2035).
- L2: slot is written to 0xB4EC at 0x13CBB44 BEFORE the resolver call -> state changes regardless.
- L3: family B has no path through the resolver -> wrong layer entirely.
- L4: no liveness marker -> result is NULL, not negative.

NEW STRUCTURAL FACTS
- 0x1367364 layout decoded: r5=u32[0x1886B60+4s] matrix, r6=u32[0x188BB40+4s] cond,
  r7=u32[0x188D274+4s] action, stride=u16[0x1871D00+2s], rows=u16[0x1B8A91C+2s] (RAM),
  colbase=u16[0x1B56060+2s] (RAM); cell 4B {u16 cond_idx, s16 act_idx}.
- Scenario 70 (0x46) reproduced: matrix 0x1876B34 / cond 0x188DD58 / act 0x1885D04; stride reads 38.
- Action->function-index table at 0xE45874 (records {u8 idx,u8 pad,u16 key}, sentinel idx=8):
  0x20->0, 0x2035->1, 0x04->2, 0x05->3, 0x03->4, 0x2025->5, 0x23->6, 0x00->7.
  0x27 / 0x203C / 0x32 / 0x2023 / 0x2024 / 0x201F / 0x02 are absent -> index 8.
  => the Fn "slot" is CONFIG (prop 0x18), not a key constant. R10's blocker B1 is re-framed, not solved.

CORRECTIONS (supersede earlier rounds)
- C1: 0xDFC30C is 4 bytes INTO the ASCII string "LOG_KEY_LEFT" (string starts 0xDFC308).
  It is a log key-name table with zero data pointers -> "Fn3 = KEY_LEFT" is NOT established.
- C2: the 44-entry table of 0x14AD934 is at 0x14AD94C, not 0x14AD948 (PC bias).
- C3: 0xBED8E4 has no signal path (0xC1D860 is a debug branch); consumers are polling chain segments
  (0x136A22C / 0x137C91C / 0x1384858 ...), not one dispatcher.
- C4: 0x2035 and 0x27 are ACTION IDs, not key codes and not ordinary property ids.

PROPOSAL (narrowest, keeps menu navigation)
- P1: hook leaf 0xBEDC2C; if slot==2 && LR==0x1477D4C return 0x3E, else original value;
  then u32[0x1477D5C+4*0x3E] = own handler ending with mov r0,#3 ; b 0x1478B2C.
  Precondition: runtime must confirm slot==2 on an LV Fn3 press (see B1).
- NOT recommended: patching cond[17] of 0x18721C8 — kills the popup for menu/Q sources too.

NEXT (single experiment, §6 of R11)
- Mandatory liveness marker first, then ring buffer at 0x1477D28 entry {LR,r0,slot},
  0xBEDC2C entry {slot,LR}, 0xBED8E4 entry {r0,r1,r2}; one Fn3 press in LV; 5-row decision table.

UNKNOWN / BLOCKERS
- U1 which physical key emits 0x2035 / 0x27.
- U2 owner scenario of 0x1446738 (pointer at 0x1892A88 matches no M/C/A base of 256 scenarios).
- U3 whether slot==2 at Fn3 press in LV.
- Still needed: stock prop 0x1D0, runtime dump 0x119D998+0xB4E0..0xB500, dump 0x1892A40..0x1892AB0.

Do not reopen: allocator, RAM gap, IPC, PTP, colour pipeline.

Deliverables this round
- FujiOS_R11_FilmSim_Popup_Route.txt
- Zaka_X100F_Evidence_Table_R11_20261222.tsv (E208–E246, incl. 4 CORRECTED / 3 UNKNOWN)

## Round: 2026-12-22 (v13 / R12 — AF-S pipeline; static only, no patch, no hardware)
Inputs unchanged (addr == file offset). New domain: AF (no allocator/gap/IPC/PTP/colour rework).
No X-S20 addresses or timing constants imported; video used only as a hypothesis list.

RESOLVED
- AF module band 0x169xxxx–0x16F9xxx; AF-S context at fixed RAM 0x1BEE34C:
  +3 state, +4 next-state, +0x16 step u16, +0x18 direction s8, +0x1A/+0x1C/+0x20 and
  +0x22/+0x24 lens positions, +0x270 flag, +0xF67 substate, +0xF78/+0xF36/+0xF37/+0xF0F flags.
- Sensor measurement block 0x1C121D4 (RAM): +0x10 valid, +0x12 value, +0x14 ptr array;
  copied into ctx at 0x16E2EE8..0x16E2F04; per-area reader at 0x16C3BD0.
- State machine: 8 states 0xD..0x14, labels from 0x16F2440 table at 0x16F26FC:
  0xD DIRTION, 0xE PEK_SRH, 0xF PEAK, 0x10 FOCUS, 0x11 FCS_DRI, 0x12 REMOVE, 0x13 WOB.
  Next-state dispatcher 0x16ED4AC (table 0x16ED4D8, 7 cases), 11 handler sites 0x1696xxx.
- *** MEASUREMENT DROP GATE 0x16EFBBC ***: returns 0 (frame dropped) when 0xD1CA60==2
  (lens focus cmd busy, 0x1072DC0+0x64 != 0) or 0xD1C990==2; returns 1 after processing.
  Two early-outs at 0x16EFC90 / 0x16EFCA0. Callers per frame: 0x16BB0E4, 0x16D2250,
  0x16EFE94 — they skip 0x16EFDE8 when the gate returns 0. => measurements are discarded
  for the whole lens-move window; AF steps only on accepted frames.
- Step: ctx+0x16 * ctx+0x18 (mul at 0x16E4514). Step computed by 0x1756A54 and stored at
  0x16E8F28 (via 0x16EC5A0 / 0x16E8EC0). 0x1756A54 is piecewise: modes 1/6 use threshold
  10*param(0x7E32) with near/far params 0x7DC5..0x7DC8; other modes go to 0x1758158
  (mode table 0..7 -> 0x7DB3..0x7DC1, 0x802B, 0x802D, 0x802C); distance buckets in
  0x1758200 (0x190/0x230/0x320 -> 0x81F0..0x81F3); step = param*10. NO continuous curve.
- Post chain is structurally late: per-frame handler decides state (0x16ED4AC), only in the
  epilogue 0x16E44C0 builds the packet (state, step*direction) and posts via 0x1775D04
  (type 0x1588) -> callback 0x16E26CC -> 0x167A010 (cmd 0x56) -> MQ 0x38 (0xCCB12C).
  No blocking wait found in the AF-S state machine.

S-CURVE FEASIBILITY (ANSWERED)
- Feasible and single-point: intercept the return of 0x1756A54 or override r0 before the
  store at 0x16E8F28. Inputs available: current pos 0xD1C9F0, mode, base step, state.
- Limits: step is u16 with stock multiples of 10; forcing step->0 early may stop WOB/REMOVE
  confirmation; unknown whether WOB uses ctx+0x16.

PRIMARY CANDIDATE (one, testable)
- Bypass the busy-drop at 0x16EFC90 / 0x16EFCA0 (or make 0xD21360 return 0 while busy),
  keeping the frame-time lens position already carried in r2/r3 of the callers.
- Verify with counters C0 entries / C1 drop@C90 / C2 drop@CA0 / C3 accept, ring R[] at
  0x16E8F28 and T[] at 0x16E45D8 over 3 half-press AF-S cycles.

UNKNOWN
- U1 producer/period of measurement block 0x1C121D4; U2 consumer of MQ 0x38 / cmd 0x56;
  U3 WOB use of step; U4 runtime values of param ids; U5 accepted measurements/sec;
  U6 any blocking wait outside the band.

Deliverables this round
- FujiOS_R12_AFS_Pipeline.txt
- Zaka_X100F_Evidence_Table_R12_20261222.tsv (E247–E287, incl. 1 conclusion, 1 design,
  4 UNKNOWN, 2 NEEDED, 2 LIMIT)

## Round: 2026-12-22 (v14 / R13 — V4 hook fix, V4.1)

Inputs unchanged (Owner Full bfbdda4c…4358 ; addr == file offset).

CLOSED from owner matrix + static
- Two independent boot-killers, neither in the hook logic itself:
  (a) the three V4 guard hooks (0xCC59AC / 0xCC5310 / 0xCC78AC). 0xCC5310 alone is
      boot-reachable: 0xCC5B80 (load record A) -> invalid magic/checksum -> 0xCC5A54(0)
      -> 0xCC5AF4 -> 0xCC5310. Owner D1 = black screen; owner Diag C (key hook 0xCD03BC
      alone) = boot OK. Key hook has 1 caller (0x1532924 <- 0x14558F0 <- 0x1457608).
      0xCC59AC has 7 callers (0xCD4334 desc-STORE, 0x1537Bxx setter, 0x16439E0/A50/
      5BE0/5C78); 0xCC78AC has 4, all inside the persistence module (0xCC56BC, 0xCC5A24,
      0xCC7B24, 0xCC7B48). Guard hooks removed in V4.1.
  (b) the appended region 0x2AE3000..0x2AE8000 is firmware-owned, not free RAM:
      15 literal words point into it - 0x02AE71F0 x13 (0x1EAF7C, 0x22F710, 0x297050,
      0x2A37D8, 0x2BB648, 0x2FFF94, 0x323EC8, 0x393A14, 0x397454, 0x3D56DC, 0x51037C,
      0x52D1BC, 0x5374B0), 0x02AE7800 (0x72C8FC), 0x02AE7484 (0x2ADD8C4) - inside the
      V4 native_table 0x2AE7000..0x2AE7C80, in "GFVF" default-setting blocks.
- V4.1 module moved into the in-image zero cave 0xF5A000..0xF5F000 (zero run
  0xF598FE..0xF5F948, 0x604A B, section-5, not BSS). 0 movw/movt refs; 6 literal
  matches image-wide (none in code). No append; section record 8 left empty.
- Trampolines now preserve r12 + APSR (mrs/msr apsr_nzcvq) and replay the stock
  prologue; verified bit-exact in Unicorn.
- Patch set: 0xBEDC2C (8B), 0x1477E54 (4B), 0xCD03BC (8B) + cave 0xF5A000 (0x5000 B).
- Build/test: host PASS; emu PASS with full 50-recipe sweep (DOWN x49 / UP x49 /
  direct apply x50), r12+APSR fidelity, stock-word checks on the 3 guard sites.
  ffboot_v4.bin sha256 87368744944c2457e6c48f8881d4087cd354b48ecef7e891e27772d3e18d1378
  v4_module.bin sha256 88999afa1e7eb78286e0db2bc4312c4513c82a5e0aa1faee5810533f586abf54

OPEN / UNKNOWN
- U1 recipe-name renderer (FJ-096) - build stays lite (ui_draw=0).
- U2 JPEG uses previewed recipe (P1) - needs one owner JPEG comparison.
- U3 slot==2 on a physical Fn3 press in LV (inferred from Diag B, no runtime dump).
- U5 firmware writes into 0xF5A000..0xF5F000 during a session - no runtime census.
- U6 E3/E4 failure split (0xCC59AC vs E3 build artefact) - not separable without artefacts.

Deliverables
- FujiOS_R13_V4_Hook_Fix.txt
- Zaka_X100F_Evidence_Table_R13_20261222.tsv (E288-E306)
- FujiOS-V4/ (V4.1 source+build) + FujiOS-V4-source-and-build.zip

## Round: 2026-12-22 (v15 / R14 — Native Shooting Refresh; static only, no patch, no firmware, no boot)
Input: Owner Full X100F-SD/ffboot.bin bfbdda4c…4358 (work/img.bin adf69277… differs 263 B and was not used).

RESOLVED
- Dispatcher 0x13775B4 request rows: 2/0x33→32..34, 3/0x37→35..37, 0x13/0x10→70..72 (sub 0/0x400/0x800).
- Scenario 0x46 cells: (32,4)=cond 210→0x13D1E20, (35,4)=cond 233→0x13D374C, (70,4)=cond 349→0x13DA7A4.
- 0x1459030 has exactly 3 callers: 0x13D2318 / 0x13D3C44 / 0x13DA930; 0xC11668==1 → 0xC161D8(0).
- Six codes named from UI id table 0xB90A74: 2 X_DISP_SWITCH_INFO_NEXT_F, 0x33 X_REC_D_MENU_AF_SINGLE,
  3 X_REC_WB_OK_F, 0x37 X_REC_D_MENU_FNUM_CONT_A_M, 0x13 SETUP_Q_CUSTOM_Q7_SET_F, 0x10 SETUP_Q_CUSTOM_Q4_SET_F.
- Column 4 (0x1B560EC) = stage 4 of scenario 0x46 = shooting/LV (RECMODE) stage (screen check
  [0x112F560] ∈ {0x12,0x22,0x23,0x24,0x25}); 110 writers of "4" + matrix cells act -4 (row0/4/28/30 col32).
- Reachability of 0x1459030: code 2 (row32) PASS; code 0x13/0x10 (row70) PASS; code 0x33 & 0x37 no;
  row35 limb 0x13D3C44 statically DEAD because 0xB533BC(3)=4 ≠ 8.

UNKNOWN / BOTTLENECK
- Producer of the six request values in [0x119D998] is indirect (only 0xA029–0xA02B writers + clear 0x1394754).
- No stock path proven from menu close / Live View / half-press / shutter to 0x1459030 or C161D8
  (126 C161D8 call sites in 32 functions, incl. aggregate 0x14B8AC0; 1-hop from S1/S2/LV ids negative).

Deliverables
- FujiOS_R14_Native_Shooting_Refresh.txt
- Zaka_X100F_Evidence_Table_R14_20261222.tsv (E307–E330)

## Round: 2026-12-23 (v16 / R15 — quyền sở hữu cave: BLOCKED)

Inputs: Owner Full `X100F-SD/ffboot.bin` bfbdda4c…358 (hash verified), FPUPDATE.DAT c0d4c319…,
zip tài liệu ac20c1bd…. Không flash, không chạy máy.

### BLOCKER MỚI (cứng) — cave 0xF5A000 KHÔNG trống
- Object toàn cục base `0x00F598FC`, truy cập bằng `base + offset`:
  `0xCBCB74 ldr r4,[r2,#0x2030]` (r2=0xF598FC → 0xF5B92C), `0xCBCB84 ldrb r2,[r2,#0x202c]`,
  `0xCBCBAC str r3,[r2,#0x2030]`, `0xCBCBE8 ldr r2,[r3,#0x2038]`,
  `0xCBD17C str r5,[ip,#0x4040]`, `0xCBD184 str r5,[ip,#0x4044]` → 0xF5D93C/0xF5D940.
- ⇒ extent ≥ `0xF598FC..0xF5D944` (0x4048 B). Phủ code `0xF5A000`, `prop_table` `0xF5BE00`,
  `DATA` `0xF5BF00`, `PACK` `0xF5C000`; `native_table` `0xF5E000` nằm trên biên dưới.
- Byte module hiện **chưa** đè field quan sát được → giải thích được vì sao E1 boot PASS,
  nhưng không chứng minh an toàn.

### Vì sao R13 sai
Quét chỉ tìm `movw/movt` có **base rơi trong** cửa sổ. Lớp bị bỏ sót: base **dưới** cửa sổ
+ offset trong thanh ghi. Không tồn tại `movw #0xf5a0xx` nào trong ảnh.

### Huấn luyện phương pháp
- Ghép `movw`/`movt` phải **liền kề cùng Rd**; cửa sổ 10 lệnh sinh hit giả
  (0xF5A690/0xF5C078/0xF5CB4C/0xF5CE6C đều là 0x0107A690/0x011BC078/0x00CBCB4C/0x00CBCE6C).
- Tính địa chỉ theo **giá trị hiện tại của thanh ghi**, không theo reg id (r3 bị nạp lại
  ở 0xBB8A8C → 0x0119D998).
- 2 literal word trỏ vào cave (0x2AC9360→0xF5AB04, 0x2AD7C40→0xF5B9B8) nằm trong dữ liệu
  entropy cao; kỳ vọng ngẫu nhiên ~53 hit cho 20 KiB trên 11,2M word ⇒ trùng hợp, không phải
  lý do chặn.

### Không có cửa sổ thay thế
10 run zero ≥20.480 B: 8 run lớn là BSS/vùng có tham chiếu dày đặc, 1 run là chính cave
đang bị chiếm. **Trong ảnh không có vùng ≥20 KiB vừa zero vừa vô chủ.**

### Hook ABI (6 anchor)
- `0xBEC034`, `0x14CA15C`, `0x14C8348` = **entry** (prologue decoded).
- `0x13664E0`, `0x13661DC`, `0x1366654`* = **KHÔNG phải entry** → không có "hook ABI";
  chèn vào đó phải bảo toàn toàn bộ trạng thái sống của hàm bao.
  (*0x1366564) Hai anchor đầu cùng gọi `0x14C9248`.

### Build lại (không tin artifact cũ)
`make clean && make all` exit 0; hash trùng R13 từng byte:
catalog `9b5617e4…`, module `88999afa…`, image `87368744…`.
`emu_test` PASS thật nhưng **stub 3 hàm firmware** ⇒ chỉ kiểm logic module, không kiểm chỗ đặt.

### Deliverables
- `FujiOS_R15_Cave_Ownership_BLOCKED.txt` (báo cáo đầy đủ, đã vào `output/`)
- `FujiOS-V4/tools/cave_audit.py` (audit tái lập, exit 1 khi cửa sổ có chủ)
- Cập nhật `FujiOS-V4/docs/BLOCKERS_AND_REQUIRED_INPUTS.md` mục M1

### Trạng thái
**BLOCKED — không xuất candidate.** Cần EITHER (a) dump runtime `0x00F598FC..0x00F5E000`
hai thời điểm (sau boot / sau LV+menu) để chứng minh ruột object không dùng, OR
(b) khai báo vùng RAM firmware cấp. Kèm ring 3 điểm cho Fn3 (B-B) như R10/R11.
