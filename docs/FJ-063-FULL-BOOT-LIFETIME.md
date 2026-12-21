# FJ-063 — Full SD Boot preload-helper lifetime

Base `main`: `6284339f9ee1aa2c62a95b0b372f08475b3c24e8` (PR #18 merged).
Owner artifacts were inspected privately; no original file, binary, raw dump,
or device code is included here. Generator, SD copy, camera, USB, flash, and
NVRAM were not run.

## Verdict

`EARLY_HELPER_LIFETIME_SUPPORTED_NOT_CLOSED / INTEGRATION_PLACEMENT_BLOCKED /
HARDWARE_NO_GO`

## Lifetime evidence

- The first eight image words are ARM exception-vector loads through the
  table at `0x20`. Reset therefore enters the owner Full preload helper at
  `0x00103000`; other vectors enter low loader handlers. This is stronger
  than a generic header-base claim: slot 492 contains the reset entry.
- Helper entry saves registers/CPSR, branches to its second block at
  `0x00103198`, processes ten 12-byte parameter records, performs cache/TLB
  maintenance, restores saved state, and transfers to the stock continuation
  encoded in its pointer table. Parameter records describe early address-map
  construction, consistent with pre-MMU/pre-runtime execution.
- No aligned direct BL in the image targets `0x00103000` or `0x00103198`; the
  only aligned literal for `0x00103000` is reset-vector table entry `0x20`.
  The separate raw-section-1 helper at `0x00cc17a8` is outside the L2 arena
  and has three direct BL callers.
- Stock L2 allocator initialization at `0x00058868` has one direct caller at
  `0x00058b68` in the low initialization region. Static structure therefore
  supports reset helper first, stock initialization/allocator later.
- Owner Full differs from FJ-056 only in reset base, one loader flag, and
  slot-492 preload helper/parameters/cache block. It has no persistent mod
  bytes in L2 slots 493–510, unlike FJ-058 Micro.

## Why lifetime is not closed

Reset-vector placement cuts both ways. If a warm reset, resume, watchdog, or
other re-entry reaches vector 0 without the SD image being reloaded, helper
bytes must still be intact. If runtime L2 allocation first overwrites slot
492, that re-entry would execute allocator data. Available evidence does not
establish:

1. exact boot-ROM loading/entry and whether every reset reloads `ffboot.bin`;
2. sleep/resume/watchdog/warm-reset vector behavior;
3. indirect or computed references to the helper;
4. allocator initialization and first possible slot-492 overwrite relative to
   every helper use, including re-entry;
5. cache/TLB state and failure behavior if helper execution is interrupted;
6. recovery, no-flash, and no-NVRAM behavior on hardware.

Exact boot ROM, a revision-pinned primary boot/resume contract, or qualified
runtime trace is the missing artifact. Static absence of direct BLs is not a
no-re-entry proof.

## Six-ISP integration feasibility

Owner Full is the preferred foundation because all stock sections are present
at their normal addresses and no persistent Micro carrier occupies slots
493–510. The six known ISP sites can in principle branch directly to a
636-byte engine plus 260-byte table without Micro Hook1/Hook2/Hook3.

Placement remains blocked. Slot 492 cannot simultaneously be reset helper
and persistent runtime engine unless last-use/re-entry and allocator
exclusion are proven. Zero gaps elsewhere in the Full image, section-7
resource space, BSS, and the 80-byte raw-section-1 loader slot are not owned
persistent reservations. No qualified pre-publication transaction, rollback,
cache publication, recovery, Live View, JPEG, Cancel, or C1–C7 boundary is
established by the Full artifact.

Smallest next dependency: exact boot/resume/re-entry contract or boot ROM
identity plus a separately owned persistent placement for engine/table.
Until then hardware NOT_RUN, SD NOT_QUALIFIED, deployment BLOCKED, 0/107
camera-qualified.
