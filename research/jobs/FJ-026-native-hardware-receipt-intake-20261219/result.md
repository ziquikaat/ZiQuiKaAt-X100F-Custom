# FJ-026 — exact X100F 2.12 external hardware receipt intake

Verdict: **NO_NEW_PRIMARY_EVIDENCE**

State: **PAUSED_PRIMARY_EVIDENCE_REQUIRED**

Hardware: **NOT_RUN**. Deployment: **BLOCKED**. This result is not self-approved; await lead review.

## Scope and method

Bounded public read-only intake only, checked 2026-12-19. I read ACTIVE-FUJIOS, the FJ-025 review closure, this task, FJ-002/FJ-009/FJ-018/FJ-019, and project AGENTS.md. I followed the advertised X100F status labels to their generated backing data in the pinned upstream checkout on MSI and searched publicly for the exact labels and stage IDs. No production edit, payload/build, SD/USB/camera/flash/emulator work, cross-body package, external contact/submission/upload, hidden/private material seeking, repeat static firmware scan, or host optimization was performed.

## What is publicly advertised

Source: https://fujimod.com/bodies/x100f/ (page crawl shown as 2026-12-19 12:15 UTC). The page identifies X-Processor Pro and stock firmware 2.12 and reports, among other rows:

- Camera 3/5: “Uploaded code runs in RAM and is cleaned up” — Passed.
- Camera: “Internal flash backed up” — Passed.
- Camera: “FujiMod runs from RAM” — Not run.
- FujiMod 1/82: “Memory for mods located” — Passed.
- SD card and install 1/3: “Boot ROM: loads an SD card on a camera” — Passed.
- “XPP SD boot v2 release boots on a camera” — Not run.
- “XPP Automatic Boot release qualified on camera” — Not run.

The rendered page exposed no citation, issue/PR, log, artifact, tester, date, or owner-test link for the three Passed hardware labels above. The only relevant link in the fetched text was the stock-firmware link.

## Generated backing data located

Pinned upstream checkout on MSI: `C:\Projects\ZiQuiKaAt-FujiOS\upstream\fujimod`, HEAD `d2310b0f505337023f3e41883c2ecd9c15c56337`, verified clean after this intake.

Backing file: `catalog/progress/x100f/2.12/progress.generated.json`. It records `firmware_id: x100f-212`, `model: X100F`, `version: 2.12`. The relevant generated entries are:

- `camera-code` — “Uploaded code runs in RAM and is cleaned up”, `result: pass`, `passed: 1`, `total: 1`, milestone true.
- `camera-backup` — “Internal flash backed up”, `result: pass`, `passed: 1`, `total: 1`, milestone true.
- `boot-rom-loads-sd-card-on-camera` — “Boot ROM: loads an SD card on a camera”, `result: pass`, `passed: 1`, `total: 1`, milestone true.
- `sd-boot-v1-stock-boots-on-camera` — “SD boot v1: stock firmware boots from an SD card on a camera”, `result: pass`, `passed: 1`, `total: 1`. This generated row was not shown in the fetched page's SD 1/3 summary and is not treated as a receipt.
- `mod-memory` — “Memory for mods located”, `result: pass`, `passed: 1`, `total: 1`, milestone true.
- `xpp-sd-boot-v2-boots-on-camera` and `xpp-sd-boot-v2-automatic-boot-on-camera` — `result: not-run`.

The inspected stage/step entries carry only id/title-or-label/stage/result/passed/total and sometimes milestone/detail fields. They do not carry a hardware receipt: no tester/owner provenance, execution date, issue/PR/log/artifact URL, tool or payload revision/hash, load address/range, reservation owner/lifetime/nonoverlap, backup regions/scope/hash, restore qualification, failure behavior, or stock-fallback evidence.

Therefore these rows remain **generated status labels**, not revision-pinned primary hardware receipts. They do not prove that the underlying event was on an X100F running firmware 2.12, and they do not establish a usable reservation or safe recovery for the owner's camera.

## Public receipt search

Exact-label and exact-ID public searches were run for the three advertised labels and for `camera-code`, `camera-backup`, `boot-rom-loads-sd-card-on-camera`, `sd-boot-v1-stock-boots-on-camera`, `x100f-212`, and `mod-memory` combinations. The results surfaced the X100F status page, generic FujiMod safety/release/manual pages, manuals, and unrelated material. No original publicly available issue, PR, execution log, artifact record, or documented owner test for exact X100F 2.12 was located for any of the three labels.

This is a bounded search result, not proof that no private or unindexed receipt exists.

The generic safety page, https://fujimod.com/safety (crawl shown as 2026-12-19 12:15 UTC), does not close the gap. It says almost all Fujifilm cameras support SD firmware loading through Boot ROM, while explicitly noting that not all bodies actually support SD dual boot. It also states that calibration data is unique to a device and can only be restored from a backup or recalibrated by an authorized service center. Its atomic-update/fallback description is generic design intent, not an X100F 2.12 execution receipt or qualified fail-stop evidence.

## Existing maintainer inquiry / issue 998

The FJ-024 lead closure records that public `openfugaku/openfugaku-tools` at `df94c647d2faf895710dc4ba4380a4344c087011` had identical blob IDs for all five `catalog/firmware/x100f/2.12` files versus pinned `d2310b0f`, no reservation or v2 stage in that directory, and that issue 998 had only the existing inquiry when the lead checked.

In this FJ-026 intake, bounded public search did not surface the issue itself or a new response, and the bridge records available on MSI contain no issue URL or title to follow. I therefore could not verify a new response read-only from a located public link. No message was submitted and no maintainer or third party was contacted.

## Cross-reference with prior jobs

These labels do not supersede the prior bounded conclusions:

- FJ-002: `mod-memory` PASS is an unsupported generated milestone for placement; no exact `x100f-212` memory-reservation artifact connects it to address/size/owner/lifetime/loader/permissions/nonoverlap/rollback.
- FJ-009: exact XPP backup remains not qualified; no qualified backup artifact/provenance, reservation/callback authority, calibration scope, or restore qualification.
- FJ-018: internal stock flash readers are bounded, but no externally callable stock-only capture endpoint was proven without uploaded code, callback borrowing, or nonvolatile write.
- FJ-019: full 64 MiB partition geometry is reproduced, but high-region content/calibration/identity and nonvolatile state outside NOR remain unknown; low-region capture cannot cover the high region and restore is not qualified.

## Missing exact artifacts

Primary evidence is still missing for each item below. A generated PASS row, family claim, or other-body result is not a substitute.

1. **RAM upload/cleanup receipt (`camera-code`)**
   - Revision-pinned issue/PR/log/artifact or documented owner test naming tester, date, exact X100F body, and firmware 2.12 identity.
   - Tool/payload revision and hash/size, upload route, load address/range, execution output, and cleanup verification.
   - Reservation owner, lifetime, exclusivity, permissions/coherency, and nonoverlap with stock allocations.
   - Failure behavior: partial upload, bad code, unknown completion, and ordinary stock continuation/fallback.

2. **Internal-flash backup and restore receipt (`camera-backup`)**
   - Capture provenance: tester, date, exact body/firmware, tool/revision, transport, and artifact size/hash with repeatability evidence.
   - Complete scope: all relevant partitions/regions, including the high type-2/3/4 region identified in FJ-019, calibration/identity data, and any nonvolatile state outside the 64 MiB NOR.
   - Restore procedure and verified restore/fallback evidence, including interrupted capture/restore behavior. A backup label alone is not restore qualification.

3. **Boot ROM SD / SD-boot receipt (`boot-rom-loads-sd-card-on-camera`, and generated `sd-boot-v1-stock-boots-on-camera`)**
   - Exact body/firmware and Boot ROM identity, card image/file revisions and hashes, boot trigger, and observed execution log or documented owner test.
   - Proof of what was loaded and whether stock firmware actually booted on X100F 2.12.
   - Corrupt/missing-file failure behavior, proof of no unintended internal writes, and ordinary internal-stock fallback.

4. **Exact reservation contract (`mod-memory`)**
   - Machine-checkable `x100f-212` artifact or maintainer confirmation binding the PASS to generator/input and address/size/owner/reservation mechanism/lifetime/loader/permissions/nonoverlap/rollback.

5. **Native fail-stop / fallback qualification**
   - Evidence that validation happens before publication/consumption, unknown completion cannot be consumed as success, and failure returns to ordinary stock operation. Generic atomic-update prose does not qualify this for X100F 2.12.

## Draft follow-up for existing maintainer issue — not sent

> For X100F firmware 2.12, could you link the original hardware receipts behind `camera-code`, `camera-backup`, and `boot-rom-loads-sd-card-on-camera` (tester/date, exact body/firmware, tool/payload revision or log/artifact), and clarify the exact `mod-memory` reservation owner/lifetime/nonoverlap, complete backup scope including calibration/high partitions, verified restore, and failure/stock-fallback behavior? The generated progress rows show PASS but no provenance or scope fields.

This draft was not sent. No external contact, submission, or upload occurred.

## Preservation and stop condition

Only this `result.md` was written in the FJ-026 job folder. Pinned upstream remained at `d2310b0f505337023f3e41883c2ecd9c15c56337` with clean `git status --porcelain`. No production source, recipe pack, payload, boot file, SD/USB/camera, flash, emulator, or device operation was touched.

Because no genuinely new primary artifact was located, the correct state is **NO_NEW_PRIMARY_EVIDENCE / PAUSED_PRIMARY_EVIDENCE_REQUIRED**. Do not invent another static or host task from these labels. Hardware **NOT_RUN**, deployment **BLOCKED**, await lead review.
