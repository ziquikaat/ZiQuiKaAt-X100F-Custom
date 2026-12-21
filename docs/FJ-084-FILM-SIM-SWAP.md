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
