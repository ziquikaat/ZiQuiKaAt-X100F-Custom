# Source snapshot — 2026-12-21

Private, source-only export from the MSI working project. Target: Fujifilm X100F firmware 2.12. The original project directory is not a Git checkout and was left unchanged.

- Includes standalone source, host tools/tests, text research notes, the local FujiMod patch and the latest isolated FJ-050 experimental source.
- Excludes mutable local-vault (the canonical 107-recipe dataset and its two portable packs are now included separately in recipe-library/), raw evidence/firmware images, camera backups, generated SD boot binaries, logs, cache, and entire nested upstream checkouts. Some documented paths and tests require those separately held inputs; this snapshot is not a self-contained build or recovery kit.
- Upstream pins (check out separately, preserve their respective licenses):
  - https://github.com/justjake/fujimod — d2310b0f505337023f3e41883c2ecd9c15c56337
  - https://github.com/fujihack/fujihack — 3f14615cf0c92e8a9d35aca00f67bb8f4733b2b3
  - https://github.com/LUJUNRU123456/x100f-xpan-mod — see experiment reference attribution and provenance.
- FJ-050 is an owner-authorized one-look experiment, not a production release. Hardware NOT_RUN; SD staged locally but NOT_QUALIFIED; deployment BLOCKED; NO_NVRAM NOT_PROVEN; 0/107 recipes qualified. The known RAM ownership, loader failure and recovery gaps remain. Removing a battery is not proven to restore stock state.
- The project goal remains Fn3 recipe selection, live preview, correct JPEG and no C1–C7 autosave. Host success is not hardware qualification.
- No new license was assigned to the project; third-party license/provenance files are preserved. Do not assume that private access confers redistribution rights.