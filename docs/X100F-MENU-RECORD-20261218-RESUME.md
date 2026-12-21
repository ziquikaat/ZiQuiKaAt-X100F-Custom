# X100F 2.12 native Film menu record publication — 2026-12-18, MSI

## Scope and result

Continued the prior native mode-3/root boundary using the unchanged local analysis-only firmware image. This is a bounded synthetic ARM RAM audit, not a deployed patch. The existing 107-recipe pack remains unchanged.

- 88 replays: 64 successful native Film record publications, 20 hidden controls, 4 controls stopped before the first side effect.
- All 64 producer and publication wrapper frames return natively, with exact return identity and stack balance. The continuation stops before the outer return at 0x1363b0c; one separate exploratory inspection found saved caller 0x14bb13c without executing it.
- Native record occupies 40 bytes for Film key 13 at 0x1074208; 37 bytes of field coverage and 3 untouched padding bytes. Exact ordered 17 BSS reads and 24 writes, max 562 instructions. No unqualified synthetic BSS mutations. Four nonzero record canaries preserve padding and prove field overwrites.
- Independent oracle compares identity, fixed descriptor-derived fields, auxiliary row mapping, root indices, row count and flags against output. Source descriptor and synthetic root are unchanged, with full BSS readback.
- In this qualified context the probe at 0x11a8b38 was zero. Its actual hardware/state ownership is not established; six previously permitted pre-open stubs remain. No new stubs. Native initial snapshot retained.
- No renderer, LCD/EVF, preview, ISP, real JPEG, hardware apply, C-slot write, flash, SD, USB or boot payload. Do not treat publication as displayed UI or SD-boot acceptance.

## Reproducibility

New tools/x100f_menu_record_audit.py, tests/test_x100f_menu_record_audit.py.
22 representative replays first, then 88 grid; 322 project tests and 3 standalone packer tests PASS. All 368 existing checkpoint files verified byte-for-byte before STATUS append. All original inputs unchanged.

- DAT SHA256 c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89
- RAM image SHA256 0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5
- 107-recipe pack SHA256 3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028
- Packer SHA256 d6dc5e9aac85602c6412320637ea4049d1283c77aafa80cf21d76609c470cf98
- Audit SHA256 fb70634220b32f73f4cb3ad8304382d6c5c94035be12cce86fe2c766f8d6c420
- Tests SHA256 1461dea06c02592554d4179c61874c57bfbeab18f6bef2a9f5ed07ac2c85ac7e
- Evidence SHA256 39a73f16f81911ad5d0a8192ca109b267c220c03ffe3586f9f15b9c7189fc94f
- Evidence docs/evidence/menu-record-20261218-resume/result.json
- Checkpoint C:\Projects\ZiQuiKaAt-FujiOS-checkpoints\menu-record-pre-edit-20261218-144900.

## Next boundary

Qualify actual outer return and downstream caller, then establish consumer of published record, renderer ownership and safe display boundary separately. The next saved caller was only observed, not run. Deployment BLOCKED.
