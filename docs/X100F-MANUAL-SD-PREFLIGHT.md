# X100F 2.12 manual SD boot: evidence checklist

**Current decision: NO-GO for the owner's camera.** This is an evidence checklist, not a command, flash procedure, boot artifact or test authorization.

- Candidate must be tied to the exact model, version, reviewed stock-equivalent RAM-only revision and manifest hash. Establish that the tested dedicated non-photo medium contains no updater, no automatic boot and no flash operation. An exact-model recovery plan must be documented separately.
- Require a real observation that distinguishes an SD RAM session from an ordinary internal start. The version screen and matching menus do not distinguish two paths that load the same build.
- On the same test unit with a separately approved safe procedure, record five ordered observations: (1) ordinary start without the card; (2) ordinary start with the card; (3) manual SD RAM session; (4) ordinary start with the card still inserted; (5) ordinary start without the card. Starts 1, 2, 4 and 5 must be shown to use stock. This tests that inserting a card alone does not enable automatic boot.
- Use two unchanged stock exports to check repeatability, then compare observable C1–C7 and WB mode/R/B before and after. It is not a whole-device storage or calibration check. Prefer separately recorded evidence for every step.
- [XPan report](https://github.com/justjake/fujimod/issues/998) is exact-model proof reported for a modified build, not proof this checklist passed for a stock-equivalent candidate. [FujiMod Recovery](https://fujimod.com/recovery/) is not the benchmark: its procedure ends by reflashing.

A metadata-only validator sketch rejected 15 synthetic cases as expected (wrong model/hash, missing or reused evidence, autostart with card inserted, incomplete WB, settings drift and similar). This is procedural QA, not a camera test. No user-device test or writes in this review.
