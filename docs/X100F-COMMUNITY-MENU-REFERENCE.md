# X100F 2.12 - community X-T30 reference and exact native menu audit
MSI, 2026-12-18. Owner-authorized offline research. No camera or SD
access, firmware patch, boot artifact, stock settings write or PC UI.
Preserve the existing 107-preset pack and direct-apply goal.

## Community reference
Public ngunhunju/xt30-firmware main, pinned commit
473952159ea89701249a2f6b57639d8c0f4fd89d. GitHub API on MSI confirmed
repo/license and tree; ten downloaded reference-only files verified to
Git tree blob SHA-1. MIT repo, review third-party notices before reuse.
No upstream Python imported or executed, no boot files or releases downloaded.
Reference:
https://github.com/ngunhunju/xt30-firmware/tree/473952159ea89701249a2f6b57639d8c0f4fd89d
Their X-T30 2.01 mod expands existing native menu descriptors, routes
WB R/B through per-slot save, recall, dirty check and nested menu state,
and uses post-commit WB application. Author reports hardware verification
of v2.02 and warns of hangs/battery removal/settings loss. Not independent
X100F evidence. Their DEV_CONTEXT still lists SD Recipe Loader beyond
seven slots as planned. Different hardware/addresses/descriptor layout:
X-T30 pointers at +20/+24 whereas exact X100F layout uses +16/+20.
No port of X-T30 binary, addresses, C-bank storage or effects to X100F.

## Exact-model data and stock CPU results
- Original scanner tools/x100f_menu_table_audit.py verifies source DAT,
  decoded image, ten initialized spans and exact UI setting catalog.
  Four independently documented XPan stock IMAGE SIZE descriptor anchors
  found with matching property, aligned section 5 pointers, paired
  value list and 48B display row termination. Same structural scan:
  five Film Simulation descriptors (property 470), three ACROS (471),
  three MONO (472). No table edit. Candidate counts are for this strict
  layout, not proof all UI paths discovered.
- One Film Simulation descriptor shares the kind and parent pointer of
  XPan's documented Fn family IMAGE SIZE descriptor. Parent property 6,
  exact 28-value paired table; child key 0x18 (row index 6) selects the
  15-row stock film list; control key 0x3d selects stock IMAGE SIZE.
  Header word 1 is not necessarily row count (e.g. parent word 0x10,
  actual 28 rows). Do not force a 255-row table or reuse raw property ID
  as recipe ID. Separate Fn assignment, rendering and live-apply semantics.
- Independently identified stock menu registry and resolver. 133 unique
  byte keys, in-section descriptor pointers, zero-pointer sentinel.
  Registry key 4 resolves the same 28-entry parent; key 3 resolves a
  different 16-entry parent. No proof that pressing physical Fn3 invokes
  either specific code path in shooting context.
- tools/x100f_menu_resolver_audit.py executed the complete stock ARM
  lookup only on isolated Unicorn, all 256 possible byte keys: 133
  mapped, 123 return zero, 815 max instructions, exact register/stack
  readback; only write was saved FP in synthetic stack. RX code and
  read-only registry, no actual camera/peripherals. This is native
  code in CPU emulation, not a working camera menu.
- Six new focused read-only Ghidra decompilations completed. Direct
  menu descend/ascend candidate handles commands 0x16/0x17, follows
  selected child pointer and restores parent, maintaining stack and
  selection state. 31 direct BL candidate call sites in exact span scan.
  Root dispatcher resolves registry, initializes current descriptor and
  delegates menu command/notification. One helper calls known UI setter
  with bank 0 and property 0x3c5 (exact catalog QUICK_MENU_POS) in a
  particular context. Potential persistent setting write; do not use
  unrestricted stock transition as the Recipe Library adapter.
  Indirect jump-table decompile function body count can underrepresent
  true flow; all names/signatures/contexts remain candidates. Full
  command execution, renderer, bounds, event ownership and persistence
  not tested. No decompiled stock source redistributed.

## QA and gate
7 new descriptor unit groups + 3 registry unit groups passed.
205/205 host Python tests + 3/3 packer. 256/256 isolated stock lookup.
Original DAT, private decoded image, actual 107-record pack and packer
unchanged SHA-256. Private exact-reference/registry reports retained in
re-analysis-x100f-212-20261217. No real X100F live view or JPEG.
Deployment BLOCKED. Next: trace physical Fn dispatch to registry/open,
recover real key/scene lifecycle, separate read-only rendering from
stock persistence, qualify async SD and live ISP publication. Keep
the tested compact library scene and original preset data unchanged.
See docs/evidence/community-menu-reference-20261218/result.json.
