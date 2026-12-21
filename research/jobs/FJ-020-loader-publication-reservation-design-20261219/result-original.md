# FJ-020 — loader publication boundary / reservation design (host/paper)

Decision: **no dominating native boundary or ownership artifact exists in
current evidence; both SD tiers NOT_READY, deployment BLOCKED.**
Hardware NOT_RUN; 0 hardware-qualified recipes; no self-approval;
awaiting lead review. Pure job-local Python stdlib model + tests only.
No project/upstream edit, binary/executable, camera/media/SD/USB/flash,
service, VM, install, external contact, payload or boot artifact.
730/135 affinity tests were not rerun and are not claimed as loader
fail-stop evidence (they model preload affinity/cache receipts, a
different boundary from demand-load publication).

## 1. Where FJ-008 completion becomes observable; A/B/C

Grounded (FJ-008, exact 2.12): demand-load worker completion marks the
section loaded and signals its event **before** invoking the per-request
boolean error callback, regardless of loader status; busy clears;
worker loops. Async API on marked flag immediately calls back success
(poisoned flag defeats retry); 8/9 async callers register no callback;
the one real callback withholds only its own continuation. Sync API
waits the event and returns success unconditionally; proven sync
callers ignore the return and use the section. Observable publication
points, in order: (i) loaded flag + event, (ii) error callback,
(iii) immediate-success shortcut for later requesters, (iv) sync
return. Any guard after (i) cannot dominate consumers woken by (i)/(iii).

| Design | Verdict | Evidenced | Assumed / UNKNOWN |
|---|---|---|---|
| A. After-return check | **INSUFFICIENT** (counterexample in model) | Flag/event precede callback/return; consumers already notified/advanced | Nothing can un-notify; bypass is the stock path itself |
| B. Pre-publication validation/transaction, separately qualified owner commits staged→published | **Only sound shape, NOT QUALIFIED** | Abstract model: single commit actor, staged≠published, all injected faults → abstract STOP, nothing published | Native dominating boundary, owner/lease authority, async/cross-core visibility, unknown-completion sink, isolation from stock consumers, fallback/recovery — all UNKNOWN; no such owner artifact exists |
| C. No altered boot / abort before any change | **Current safe state** | Nothing changed ⇒ no new publication risk; backup/restore BLOCKED (FJ-009/019) independently | Abstract STOP ≠ hardware stop; reset/reboot/SD-removal restoring stock is **not assumed** and not evidenced |

Bypass/late guard cannot provide safety: a consumer reading staged
data, or a check after flag/event publication, observes/uses data the
guard never committed (model tests `test_bypass_defeats_guard`,
`test_post_return_counterexample`).

## 2. Fault model (simulated vs grounded)

Files: `fault_model.py`, `test_fault_model.py` (stdlib `unittest`, no
bindings/I/O/memory). Grounded: stock completion order, false success,
poisoned flag, consumer notified despite failure. Simulated: candidate
transaction, reservation/backup gates, abstract STOP. Commit actor is
explicitly the qualified owner with valid lease + fresh token; staged
data is never published on any fault; `hardware_authorized=False` on
every path including happy path.

Fault injection covered: partial/truncated, digest mismatch, success
return with bad content, unknown completion, stale token, duplicate
event, early event, wrong/bypassing actor, concurrent publish, lost
lease, missing/invalid/overlapping reservation, unknown DRAM extent,
unavailable verified backup/restore, commit without stage.

Reproduction (MSI, job folder): `python -B -m unittest test_fault_model -v`
Actual output: `Ran 20 tests ... OK` (20/20; 3 stock/counterexample +
17 candidate incl. happy path). Re-run on MSI recorded in evidence.tsv.

## 3. Reservation evidence contract (exact x100f-212)

A qualifying artifact must bind, machine-checkably: firmware identity
(x100f-212 + image hash) and owner/provenance; interval [base, base+size)
with alignment and checked (overflow-safe) arithmetic; physical DDR
bound from exact-body evidence (FJ-003: capacity UNKNOWN today);
lifetime covering boot + runtime + every consumer; exclusive allocation
excluding stock MMU L2 arena/L1/debug ranges (BOOT-MMU doc), stock
pools/heaps and all live stock ranges; sub-allocations for
code/data/stack/workspace; permissions and cache coherency; cleanup /
rollback authority and unknown-completion behavior. Rejected: XPan
arena (inside stock L2 arena, 0 usable bytes), zero bytes as ownership,
broad VA mappings, arbitrary carve-out, reducing stock L2 slot count,
other-model DDR inference. No address is invented or allocated here;
FJ-002 `mod-memory` PASS carries none of these fields.

- No-new-reservation design: requires proof existing stock-owned
  storage/owner already provides the transaction boundary + lifetime +
  exclusion above — no such evidence; preload_guard adapter/lease is
  explicitly unqualified and its MODEL_READY permits no handoff.
- Separately reserved design: requires the full contract above plus a
  qualified loader/guard owner (design B) — also absent.
- Backup/restore (FJ-009/019 BLOCKED) and guard feasibility are
  separate gates; neither substitutes for the other, and neither
  substitutes for reservation.

## 4. Missing evidence / next dependency (time-boxed stop)

Missing: an actual dominating native publication boundary with a
separately qualified owner/lease, and a reservation artifact satisfying
§3. No further scans in this branch. **One next dependency:** a
host-only evidence artifact specification + validator for the §3
reservation contract (schema, checked arithmetic, exclusion set,
negative fixtures) so any future exact-212 reservation claim is
machine-checkable before review — still no allocation, no hardware.

## Baselines (MSI, this job)

- scene .c `B99C69B7CD37915D907F61784ECC4E39EC1696DC063F2D81CA2F1A034AAC7C88`
- scene .h `6D5AFF40224BDCC762635959560E59539ED0987F4CA2E1E63BFBE132A69B3A32`
- lease `13BC03B42FE83D15B81A4C38A02A8CAFD61D3C74D1B658E06CA04151F7718A78`
- pack `3A6FBA4B8DB66F0EC68712BB2C0067CBB1E7A89DC22766F76545A806075B8028`
- STATUS `413467515CA1F18478E52F47F60A8D00EAADA917A0EBE0C574E0F834BE8EA354`
- upstream HEAD `d2310b0f505337023f3e41883c2ecd9c15c56337`, clean.
