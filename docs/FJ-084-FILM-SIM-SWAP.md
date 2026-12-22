# FJ-084 — Film Simulation Swap host candidate

Owner Full SHA-256 `bfbdda4c…4358`; property `UI_SETP_FILM_SIM 0x1d6`;
property pointer resolves table `0x00e5a598`, 20 rows + sentinel.
Conversion columns are row index plus four words. PROVIA row
`(0,0,0,1)`, ACROS row `(14,11,14,12)`. Existing backup mapping identifies
storage 0=PROVIA and 14=ACROS. Private derivative swaps representation-3
values `0↔14` at `0xe5a5a0`/`0xe5a6a0`; value 11 is second word, unchanged.
Storage/labels preserved. Derivative same size, SHA-256
`7bc4c90dd33a1c04c6c0eb237d3878c78adc1f6f9f2f0b2931b6798b3d2bcd4a`,
whole-file diff exactly offsets `0xe5a5a0`, `0xe5a6a0`; reverse swap restores
owner Full SHA. Quarantined LAB_NOT_FOR_SD; no rebuild.

Conversion matrix, all source/destination representations 0..4 over union
values plus invalid `0xdeadbeef`: stock 475 cases = 412 success + 63 expected
errors; derivative 475 = 412 + 63. Unsupported sentinel rows and invalid
values retain error semantics; control rows unchanged.

Native-meaning evidence and limits: exact X100F audits identify FILM_SIM
storage dispatch and colour-policy route `0x00c15458`; recipe projection
uses representation 3 as internal value. This supports code 14 as ACROS
internal representation, but ordinary selection→refresh→Live View/JPEG,
EXIF, C1–C7, persistence and recovery remain unproven. No SD/camera trial
authorized by this report.

Paper trial protocol if separately approved: stock references PROVIA,
ACROS, control; verify on-card hashes; one limited boot; expected PROVIA
selection→ACROS mono Live View/JPEG, ACROS selection→PROVIA colour, control
unchanged; record EXIF and C1–C7; normal shutdown/remove card/stock boot.
Stop immediately, do not repeat, on abnormal boot/hang/menu/setting/card
error or failure to return stock. No flash/NVRAM repair.
Verdict: FILM_SIM_SWAP_HOST_CANDIDATE / NATIVE_MEANING_SUPPORTED_NOT_CLOSED /
HARDWARE_NOT_RUN.

FJ-084-S2 semantic gate: `tools/x100f_backup_inspect.py` lines 40–43 maps
storage 14 to ACROS. Exact colour-route audit maps FILM_SIM to route
`0x00c15458`, converts active storage representation 1→3, applies policy,
and verifies the resulting byte written to software shadow offset `0x57` (destination `0x112f5b7`).
Thus representation-3 is the native colour-route/shadow value in the exact
isolated audit, not merely recipe projection. Ordinary UI invocation,
refresh timing and ISP/Live View/JPEG consumption remain trial questions.
Table is shared by FILM_SIM/FILM_SIM_ACROS/FILM_SIM_MONO properties
`0x1d6/0x1d7/0x1d8`; sentinel-derived extent `[0xe5a598,0xe5a6e8)` has no
other property-table overlap. Shared use is a trial risk to record.
Control: Classic Chrome storage/representation-3 13 unchanged.

Cancellation check: if serializer converts shadow representation-3 to
representation-4 through this same swapped table, composition cancels for
PROVIA (storage0→rep3 14→rep4 1) and ACROS (storage14→rep3 0→rep4 12),
matching stock rep4 outputs; Classic Chrome remains 13→13→11. Therefore
FJ-084 must stay quarantined and must not be trialled until Zaka/lead proves
whether ISP consumes rep3 directly or rep4 via IPC, and whether serializer
uses this table. No alternate-column patch is proposed without native proof.
Verdict update: CANCELLATION_MATH_CONFIRMED_IF_SAME_TABLE / TRIAL_HELD.

FJ-084-S3: owner/derivative hashes re-verified; native converter contract from
existing audit is first-match over 20 rows terminated by `(65535,65535,65535,
65535)`, unsupported output or no match returns `(0,error=1)`. This contradicts
R5 499/439-row and all-0xffffffff sentinel claims. Valid composition has no
stock/derivative serializer-output difference: PROVIA ordinal0/storage0
rep3 0→14 then rep4 1 both; ACROS ordinal16/storage14 rep3 14→0 then rep4
12 both; Classic Chrome ordinal14/storage13 rep3 13 then rep4 11 both.
Selected rows for second conversion are respectively 0,16,14 in both images.
Inherited-filter ordinals 7 and 15 are unsupported rows: first conversion
errors and latched error/fallback must be distinguished from valid rep4=1;
feeding error output 0 onward is not a valid serializer path. Properties
0x1d6/0x1d7/0x1d8 share table pointer 0xe5a598, so shared-property risk remains.
Verdict: VALID_SERIALIZER_OUTPUT_UNCHANGED / TRIAL_HELD / LAB_NOT_FOR_SD.
Final IPC callback and Live View/still/JPEG consumer remain UNKNOWN.

FJ-084 candidate retired as owner-trial proposal; paper protocol historical
NOT AUTHORIZED. FJ-084-S4 Kelvin positive control: archived derivative hash
18b5a96e... verified. If Kelvin serializer used same table conversion rep3→rep4,
it would also cancel: 5000 storage10 rep3 20→0 then rep4 5000 both; 2500
storage30 rep3 0→20 then rep4 2500 both; 6700 control rep4 6700 both.
Yet FJ-077 observed Live View/JPEG crossover. Therefore serializer rep4 alone
cannot explain native colour behaviour; another rep3/direct-shadow consumer,
different Kelvin emitter/conversion, or policy path must exist. Exact Kelvin
field/dataflow in builder 0x148723C remains UNKNOWN in bounded existing
evidence; no alternate patch proposed. Film trial remains held/retired.

FJ-084-S5 correction: FJ-077 falsifies only joint hypothesis that Kelvin uses
same rep3→rep4 serializer composition and that field alone explains crossover;
distinct rep3 consumer is not proven. Dispatch entry 0x14bf024 contains
0x14c00b4. Bounded branch calls Kelvin lower setter 0xbf0994 (shadow +0x3f),
WB helpers, UI wrapper 0xb51098, then common refresh 0xc161d8; no direct
0xc0bbbc call in bounded branch. Film branch 0x14bfd04 variants call lower
setter 0xbf4b48 (shadow +0x57), wrapper, and same refresh. Thus generic apply
shows analogous direct-shadow+refresh structure, not a proven Kelvin-only
explanation. Argument representation, ordinary UI invocation, persistence and
runtime publication remain UNKNOWN. No new actionable edge; pause.

FJ-084-S6 PTP crosswalk: libgphoto2 maps D001 FilmSimulation, D017
ColorTemperature, D007 DR, D00B/D00C WB tuning; PROVIA=1, Classic Chrome=11,
ACROS=12 matching rep4. This strongly supports PTP-property serialization
hypothesis, not native ISP proof. Code list at 0x1894964 contains D001/D017,
but bounded inspection did not demonstrably resolve D017 case target/dataflow
in builder 0x148723c; actual emitted Kelvin field remains UNKNOWN. No assumed
formula, PTP command, USB, hardware, or alternate patch. R6 corrections:
same-table composition selects original row; E84 arithmetic gives 0x11aa464;
enumerated fallback count 242/256.

PTP peer inventory: section-table record 7 is load=0, loaded size 0x66f000,
BSS 0x19cb000 size 0x92f000, source 0x7d0000 extent 0x7f0000, flags 0x20/0.
It mirrors section 6 loaded/BSS sizes but source/content differ; metadata does
not identify a peer executable, IPC contract, alternate-bank role, or distinct
destination. Classification UNKNOWN; no other-processor inference from
size/load alone. Verdict PEER_INPUT_ABSENT_FROM_KNOWN_INVENTORY / UNKNOWN.

FJ-084-S7: both D017 call sites 0x1487ca4 and 0x1483c30 BL writer 0x1479d08.
Owner/Kelvin hashes verified; diff exactly 0xe51248/0xe51388. Shadow rep3:
5000 20→0, 2500 0→20, 6700 25→25. Writer rep3→rep4 selects original rows
10/30/5 and emits 5000/2500/6700 in both variants, no error. Thus identified
PTP D017 field alone cannot explain FJ-077 native crossover. Live invocation,
timing and ISP consumer remain UNKNOWN. E109 reader negative retracted.

Owner approved preparation of limited Film Swap trial package for lead review
only. Private package prepared with exact ffsys/FPUPDATE companion hashes and
existing derivative 7bc4c90d...; no SD copy/camera until separate lead release
and owner trial approval.

FJ-084 hardware result (lead/owner reported): stock PROVIA/ACROS/Classic
median chroma 58/0/42; Film Swap 0/53/64. Live View crossover and stock
boot after shutdown/battery/SD removal owner-confirmed. EXIF, C1-C7/NVRAM,
general recovery and on-card hash receipt remain unverified. No repeat.

FJ-085 dynamic active-apply feasibility: common refresh 0xc161d8 directly
calls Film route 0xc15458 at 0xc16388, so refresh re-derives Film shadow
from active storage; a shadow-only Film apply would be overwritten if this
refresh runs after it. Refresh immediate callees also include aggregate
paths calling wrapper 0xb51098, which remains unqualified for nonpersistent
use. Kelvin aggregate boundary around 0xc0ba60/route 0xc0bbbc remains
UNKNOWN, so Kelvin overwrite is not independently closed. No qualified
dynamic temporary apply/readback contract yet; blocker remains active
storage/backend publication semantics. No artifact/hook/hardware.

FJ-085-S2 active Film storage: existing isolated audit address model maps
FILM_SIM live offset 0x122 at BASE 0x1122e2c (slot7 model) versus custom
offset 0x29 in CBANK 0x1123d70+slot*256 (slots0-6 model), with separate
mirrors. This supports separate active vs C1-C7 records in the model, but
actual bank/slot argument source in route 0xc15458/refresh and whether
ordinary context always selects that active record remain UNKNOWN; do not
infer from synthetic fixture. Lower setter 0xbb6ffc/getter 0xbe2500 were
isolated-audited with active+mirror write/readback and no immediate backend
call in that bounded model; wrapper 0xb51098 separately calls backend
descriptors and remains unqualified. Later persistence/refresh, related
0x1d7/0x1d8 writes, error/restore and runtime context remain UNKNOWN.
Verdict CANDIDATE_NOT_QUALIFIED; smallest blocker is exact ordinary-context
bank/slot dataflow plus later persistence boundary. No invocation/artifact.

FJ-085-S3: Film route 0xc15458 sets r0=0x1d6,r1=0 then calls wrapper
0xb510b8 at 0xc154b4. Wrapper tail-calls 0xbeb0d8, which calls selector
0xc18e24(prop,0), then getter 0xbe2500(prop,bank=0,0,slot=selector result)
at 0xbeb0fc. Thus bank is constant 0 in this route, but slot is dynamic
runtime selector output, not proven constant 7. Per assignment stop at this
immediate source; selector semantics/ordinary value UNKNOWN. Refresh call
0xc16388 context does not itself prove slot. Alias gate remains UNKNOWN /
CANDIDATE_NOT_QUALIFIED; no persistence/publication conclusion.

FJ-085-S4: selector 0xc18e24 is a 24-byte constant function:
push fp; fp=sp; r0=7; pop fp; bx lr. SHA-256 7f96393d62cc5c17465d5a7e5b8d7ba3e9ea7e506df8f2b9f6c5b311b3598322. It ignores prop/bank and has
no guards/globals/branches, so Film route getter is bank0/slot7. Under the
existing address model this is active record separate from custom slots0-6.
Alias gate CLOSED for this route; later persistence/publication still UNKNOWN.

FJ-085-S5: wrapper 0xb51098 thunks to 0xbe2490. It gets slot7 from
0xc18e24; bank0 path calls 0xbb650c with descriptor base 0x1122e3c, then
lower setter 0xbb6ffc(prop,value,0,7); if setter result !=1 calls 0xbb639c.
Immediate helpers reach backend descriptor targets 0xcd42f0/0xcd431c and
error helper 0xbefa84. Existing isolated audit descriptor is
(0x1122e3c,0xe74,0x10), but actual backend side effect/persistent I/O is
UNKNOWN because backend was stubbed. Lower setter isolated model writes
active+mirror and readback, with no immediate backend call; this does not
prove later flush/persistence absent. Film route itself is getter/converter/
shadow, while Film branch/refresh aggregates can reach wrapper paths.
Verdict CANDIDATE_NOT_QUALIFIED; unresolved edge is backend descriptor
semantics and any later dirty/flush publication. No invocation/artifact.

FJ-085-S6: backend 0xcd42f0 and 0xcd431c each unpack descriptor
(ptr,u16 offset,u16 length) and call immediate targets 0xcc5890 / 0xcc59ac
respectively with (ptr,offset,length); return 0 on callee 0 else 62.
Descriptor audit value (0x1122e3c,0xe74,0x10). Length/coverage semantics are
not proven, so do not assert whether active Film byte 0x1122f4e is covered;
simple ptr+0x10 would not cover it, while offset may be storage offset.
Immediate callees enter queue/helper family (0xcca5a8 etc.), so sync/dirty/
copy/persistent-I/O classification remains UNKNOWN in bounded layer.
Concrete unresolved dispatcher/persistence edge for Zaka: 0xcc5890/0xcc59ac
descriptor contract and eventual storage/flush consumer. Refresh wrapper
evidence is aggregate/other-property, not proven Film-specific backend edge.

FJ-085-S7 R8 correction verification on Owner Full bfbdda4c...:
wrapper 0xbe2490 saves prop/value/bank, selector slot7. Bank0 path calls
0xbb650c then lower setter 0xbb6ffc(prop,value,0,7) at 0xbe24cc.
At 0xbe24d0 cmp setter result,#1; popne returns immediately if result !=1;
only result==1 calls 0xbb639c at 0xbe24dc. This corrects S5 reversed wording.
Bank!=0 path calls lower setter(prop,value,bank,7) at 0xbe24f4, so r2!=0
does not update active bank0. Address model: bank0 Film 0x1122f4e, mirror
0xfad1c2, bank1 Film 0x1124676 (stride 0x1728). Backend descriptor fields
are ptr, u16 len@4, u16 off@8; error instruction is MVN #0x3e = -63,
correcting S6 field order/+62. Ordinary wrapper bank0 is disqualified by
R8 durable-risk evidence; explicit lower setter bank0/slot7 remains only
UNQUALIFIED candidate. Reload/writeback/restoration/readback gate remains.

FJ-085-S8 writeback matrix (bounded local windows, Owner Full):
0xbe24dc and 0xbeb170 have preceding LOAD 0xbb650c in local path.
0xbb6610,0xbb6674,0xbb6728,0xbb6af0,0xbeb908,0xbeba0c show STORE
0xbb639c without a preceding LOAD in the bounded local window; enclosing
function dominance/reachability/descriptor identity remain UNKNOWN, so
classify CAN_COPY_TEMP_CONDITIONAL / UNKNOWN, not proven capture.
Common refresh directly runs Film route; aggregate wrapper edges are not
proven Film-specific. Sequential local order does not exclude async
interleaving, restore race, or ordinary runtime reachability. Therefore
naive lower-setter overlay remains UNQUALIFIED; concrete blocker is whether
any reachable STORE captures temporary active byte or LOAD reload erases it.
R8 equal-range digest receipt unavailable to Muse; R8-only edges remain
R8-analyzed-image evidence, not promoted by assumption.
