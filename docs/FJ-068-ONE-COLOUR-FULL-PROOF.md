# FJ-068 — one-colour proof on Full SD Boot

Issue #23. Base `main`: `1bef7139228e10969623ef8a8714c6bf4e21f5e7`.
Text-only first deliverable. No SD build, camera test, binary, dump, raw
source, flash, or NVRAM action by Muse. Owner photos/files and 107 recipes
preserved private/unchanged.

## New evidence accepted as owner-reported

Owner and lead report a one-byte UI-marker derivative of owner Full booted on
the real X100F: IMAGE SIZE first row displayed `S 1:1` while retaining
6000×4000 (24M); Live View/menu/photo were reported working; normal boot
without the test card restored `L 3:2`.

This proves the Full SD Boot path can load and use modified stock data and
return to stock UI in that observed cycle. It does not prove executable RAM
ownership, general recovery, fail-stop, C1–C7/no-NVRAM, or colour consumers.

## Candidate assessment

### Preferred: stock-owned data-only colour parameter path

Use the same modification class as the successful marker: alter only an
existing stock-owned colour parameter/table consumed by stock ISP builders,
with no new code or RAM placement. Exact six builder sites remain:

- mat3x3 `0x014e07f8`
- lv_curve `0x014deaf0`
- st_curve `0x014e1388`
- chroma2 `0x014dc758`
- luma5 `0x014dcf94`
- hue_off `0x014dd20c`

Static recheck confirms builders read context fields including film ID at
`ctx+0x52` in chroma/luma/hue paths and branch on small film/property IDs.
However, the exact stock parameter table address, record geometry, film-ID
mapping, publication/refresh trigger, and separate Live View vs still/JPEG
consumer closure are not yet established. A guessed table byte or film-ID
remap is therefore **not qualified** for a camera build.

### Rejected for this step: six-hook executable engine

The 636-byte engine + 260-byte table still lacks a qualified persistent
executable placement. Successful marker boot does not cure L2/gap/section
ownership, publication, cache, rollback, or recovery findings from
FJ-063–FJ-066.

### Rejected: C1–C7/native property write path

No candidate may save or mutate C1–C7. Native temporary apply/cancel and
whole-firmware NO_NVRAM remain unproven.

## Bounded next evidence needed

Identify exactly one stock colour parameter record with:

1. address, size, alignment, and owning section;
2. film/property selector semantics and valid value range;
3. builder input/output publication path;
4. Live View consumer and still/JPEG consumer, separately;
5. refresh trigger after boot/selection;
6. expected observable difference from one bounded value change;
7. stock fallback by normal boot and persistence side-effect closure.

Chroma2 is the smallest first target because one strong chroma change should
be observable without needing all six hooks. Do not patch until its record
and consumers are closed.

## Proposed validation matrix after lead approval

| Stage | Required evidence |
|---|---|
| Host | exact baseline/marker hashes; one bounded data delta; no code/RAM/table-structure change; independent readback |
| Boot | marker or equivalent load proof; normal menu/Live View; no hang/reset |
| Live View | fixed scene/settings, before/after screen photo showing predicted colour change |
| JPEG | same fixed scene/settings, original JPEG retained private; predicted change present |
| Stock return | normal boot without test card; UI and colour return to stock |
| Persistence | C1–C7 values photographed/recorded before/after; no save action; settings unchanged |
| Failure | stop on hang/reset/unexpected menu; battery/card recovery observation recorded, not generalized |

## Verdict

`FULL_MARKER_BOOT_OWNER_REPORTED_PASS / DATA_ONLY_COLOUR_CANDIDATE_PREFERRED / RECORD_AND_CONSUMERS_NOT_CLOSED / NO_CAMERA_BUILD_YET`

Recipe qualification remains 0/107. Deployment remains blocked pending a
qualified colour record/consumer path and lead/owner approval for any test
build.
