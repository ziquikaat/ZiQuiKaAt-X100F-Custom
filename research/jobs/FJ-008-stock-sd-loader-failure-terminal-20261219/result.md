# FJ-008 result — stock SD loader downstream failure terminal (read-only)

Status: bounded static investigation complete; awaiting lead review.
No self-approval. Hardware NOT_RUN. Deployment BLOCKED.

Verdict: **CONTINUATION DESPITE ERROR — no verified terminal/abort
sink.** Tracing downstream from the completion-tail status/error flag
and optional callback slot in the exact stock 2.12 image, a nonzero
loader status does not stop the stock demand-load service, does not
stop its synchronous consumers, and poisons the loaded-state flag so
later requests are answered as success. The only fail-closed
consumer found is one asynchronous callback that withholds its own
continuation message on error; it does not terminate anything and
the poisoned flag defeats retry. Safe-stop readiness is therefore
**unchanged: not ready**. No boot files were generated or copied.

Exact analysis image SHA-256:
`0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5`
(44,969,984 bytes; re-hashed read-only in this job). Private
addresses/bytes/decompilation stay in the job-local record
`downstream-private.tsv`; this report uses role labels and edge
classifications only. Decoded branches/data-flow were used, not
adjacency, lexical scans or counts. Bounded scan limits are stated
at the end.

## What the completion tail actually belongs to

The completion tail is the tail of a persistent stock demand-load
worker thread (nine loadable sections, request index 0..8), created
during an init sequence. Decoded structure:

- Creator builds a thread descriptor (task id, name, stack size,
  worker entry, argument pointer to a global holding the creator's
  callback argument); the worker stores that callback into the
  context's optional callback slot at init.
- **Registration provenance (proven):** the sole direct caller of
  the create wrapper found in the bounded scan is in the stock init
  sequence and passes **NULL** as that callback. The invoke helper
  loads the slot, returns immediately if null, and otherwise calls
  it with no error argument set. In the proven registration the
  optional callback is therefore a no-op. (Init-sequence failures
  elsewhere spin in place; that is an init hang, not an error sink
  for loader status.)
- Worker loop: spin while the busy byte is set; receive a request
  message into the context; on receive error, invoke the optional
  callback (null) and loop back to wait. No termination path.
- Dispatch: signed request type biased to index 0..8. Out-of-range
  sets status=error and the invoke-callback flag, then enters the
  common completion. In-range sets the busy byte; if the section
  flag is already marked, status is forced to success and it jumps
  to the completion clear/callback part; otherwise the switch case
  runs the section loader calls, keeps the raw status, clears the
  invoke-callback flag, and enters the common completion.

## Downstream of a nonzero loader status (error vs success)

Common completion, decoded in order:

1. If the section flag is unmarked: **mark it loaded (=1) and
   signal the section event**, regardless of status. (If already
   marked, marking/signalling are skipped.)
2. Clear the busy byte.
3. Normalize status to a boolean error argument and invoke the
   per-request completion callback (context callback/argument
   slots) if one was registered.
4. If the invoke-callback flag is set (out-of-range/receive-error
   class only), invoke the optional stored callback (null in the
   proven registration).
5. **Branch back to the worker wait loop in all cases.**

Success path is identical except the callback error argument is 0.
There is no branch on loader status to a terminal, abort, retry,
unmark, or quarantine path anywhere downstream in this service.
The error is observable only as the boolean argument to the
per-request callback; the flag, event, busy state and worker
lifetime are indistinguishable from success. This confirms and
extends the prior stubbed completion-tail finding with the real
registration and consumers.

## Actual consumers

- **Asynchronous request API** (index, callback, argument): if the
  section flag is already marked, it immediately invokes
  `callback(argument, 0)` and returns success — including after a
  prior failed load, because completion marked the flag. Otherwise
  it sends the request message carrying {callback, argument} and
  returns only the send status. Proven direct callers: nine sites,
  eight registering **no callback at all** (error argument is
  delivered nowhere), one registering a real callback for section
  0.
- **That one real callback** is the single fail-closed consumer:
  on error it calls a report/log routine and returns **without**
  posting its continuation message; on success it posts one of two
  continuation messages selected by the argument. This withholds
  one downstream continuation, but it is not a terminal/abort of
  the loader or boot, and because the flag stays marked, any later
  request for that section takes the immediate-success shortcut —
  retry through this API cannot recover.
- **Synchronous request API** (index): if marked, return success;
  otherwise send a request with no callback, wait on the section
  event, and **return success unconditionally** after the wait
  (distinct returns exist only for send failure and invalid
  index). Since completion signals the event and marks the flag
  even on loader error, the synchronous path advances despite
  error and cannot distinguish it from success.
- **Proven synchronous callers ignore the return value entirely**:
  all direct call sites found (four, in three unrelated code
  regions) proceed immediately to store pointers, clear state, or
  call onward using the supposedly loaded section, without testing
  the result. Even the send-failure return would be discarded.
- Teardown/delete helpers for the worker exist (invoke optional
  callback, release the init global; query/delete the task), but
  no direct caller of either wrapper was found in the bounded
  scan; they are not an error sink on any proven path. The event
  wait spins forever if its table entry is null — a hang, not a
  controlled abort, and not on the loader-error path.

## Evidence chain

| Edge | Support | Classification |
|---|---|---|
| Creator descriptor -> worker entry + callback global -> context slot | decoded stores + worker init load/store | proven |
| Sole direct create caller passes NULL callback | decoded argument at call site | proven within bounded scan |
| Optional callback invoke = null-check then indirect call, no error arg | decoded branch | proven |
| Receive error -> invoke optional callback -> wait loop | decoded branches | proven |
| Out-of-range type -> status error + invoke flag -> common completion | decoded compare/branch | proven |
| Section loader status kept raw, invoke flag cleared, common completion | decoded case shape (all nine) | proven |
| Completion marks flag + signals event before callback, status-independent | decoded order | proven |
| Completion callback receives boolean error; worker loops in all cases | decoded normalize + unconditional loop branch | proven |
| Async API marked-flag shortcut `callback(arg,0)` | decoded branch | proven |
| 8/9 async callers register no callback; 1 registers section-0 callback | decoded call-site arguments | proven within bounded scan |
| Section-0 callback: error -> report, no continuation; success -> post continuation | decoded branch | proven |
| Sync API returns success after event wait regardless of loader status | decoded branches | proven |
| Sync callers discard return and continue using section | decoded call sites | proven within bounded scan |
| Terminal/abort/unmark/retry sink for loader error | none on any traced path | not found; UNKNOWN only for unscanned indirect edges |
| Boot publication after a failed MAIN/section load on real hardware | no hardware evidence | UNKNOWN / NOT_RUN |

Nearest verified downstream edge: completion marking the section
flag and signalling the event before the error callback, with the
worker looping and synchronous consumers advancing — i.e. the
error sink is a boolean callback argument that most consumers do
not register for, and no consumer can retry because the flag is
poisoned. Exact dependency for a safe baseline remains a
fail-closed mechanism **outside** this stock contract (the stock
service itself will not stop), plus its qualified placement/owner
— unchanged from before this job. No hook, insertion address,
patch, cache command or guessed RAM is proposed.

## Two-tier SD release decision

1. **Stock-equivalent SD boot baseline (independent of recipe
   code): NOT READY.** Documented third-party stock v1 SD boot
   reports in the pinned catalog remain third-party evidence, not
   own executable/placement/backup/recovery evidence. This job
   removes one hope — that stock downstream code would stop safely
   on a loader error — and replaces it with proven continuation:
   a failed section load is marked loaded, waiters are released,
   synchronous consumers proceed, and retry is defeated. That
   makes an unguarded first SD test *less* safe than a
   return-code-only reading suggested, because partial/failed
   publication can be consumed as success. Owner-specific
   flash/calibration backup and recovery, exact-body qualification,
   and explicit hardware-test approval remain required and
   unevidenced. No speculative pass.
2. **Full FujiOS application: NOT READY**, additionally blocked on
   boot/memory ownership, Fn3/ISP qualification and native
   placement as previously recorded. Decoupling tier 1 from tier 2
   remains correct, but tier 1 does not become testable by
   decoupling alone.

The newly traced edge does not change safe-stop readiness upward;
it proves the stock error path is continuation, so safe-stop must
come from a separately qualified guard/placement/recovery story
before any dedicated test card action.

## Records and limits

- `downstream-private.tsv` (job-local, addresses/metadata),
  audit scripts `fj008_dis.py`, `fj008_scan.py`, `fj008_scan2.py`,
  `fj008_probe.py` in the same job directory.
- Bounded scan: aligned ARM B/BL targets, literal words and
  movw/movt materializations in the two established code spans.
  Conditional branches to the same targets would have been caught
  by the branch decode; Thumb/BLX-immediate, indirect/table/task
  registration and data-word references are not excluded, so
  "sole/no caller" claims are bounded-scan claims, not exhaustive
  reachability proof. No stock code was executed; no emulation,
  VM, REA install, Fn3/table/state scan, synthetic grid or
  preflight rerun in this job.

## Unchanged baselines (verified read-only)

- `standalone/x100f_native_recipe_scene.c`
  `B99C69B7CD37915D907F61784ECC4E39EC1696DC063F2D81CA2F1A034AAC7C88`
- `standalone/x100f_native_recipe_scene.h`
  `6D5AFF40224BDCC762635959560E59539ED0987F4CA2E1E63BFBE132A69B3A32`
- `standalone/x100f_native_lease_lifecycle.h`
  `13BC03B42FE83D15B81A4C38A02A8CAFD61D3C74D1B658E06CA04151F7718A78`
- `local-vault/host-extended-107.zqf`
  `3A6FBA4B8DB66F0EC68712BB2C0067CBB1E7A89DC22766F76545A806075B8028`
- `docs/STATUS.md`
  `413467515CA1F18478E52F47F60A8D00EAADA917A0EBE0C574E0F834BE8EA354`
- Upstream `upstream/fujimod` clean at
  `d2310b0f505337023f3e41883c2ecd9c15c56337`

No source/pack/upstream/report modification; no ffsys/ffboot/
updater/boot file generated or copied; no SD/USB/camera/flash/VM/
external contact/test card/hardware/firmware execution.
Hardware NOT_RUN. Deployment BLOCKED. 0 hardware-qualified recipes.
Awaiting lead review; no further iteration without it.
