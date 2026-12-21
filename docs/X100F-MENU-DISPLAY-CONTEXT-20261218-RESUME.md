# X100F 2.12 native Film caller: display-context continuation

Accepted offline synthetic ARM audit, 2026-12-18. Pinned input identity matches previous menu dispatch audit. Existing independent guest/VNC sessions left running. No physical camera, SD, USB, persistent writes, firmware edits or boot payload.

## Verified
- 22 representative cases completed with expected boundaries; 16 reached the new continuation.
- 88-case grid: 64 entered the native downstream route, 20 stopped at the prior root return, 4 stopped before unqualified side effects. No unexpected result.
- Native branch selected 0x14b9160; original calls synchronized Film shadow, obtained raw property 895 (UI_SETP_PLAY_DISPMODE) using the stock getter and synchronized the returned value to a separate synthetic byte. 192 actual native returns, 128 exact byte stores, 64 property reads across the grid, with stack balance per call.
- Four canary cases with property values 1, 2, 3, 1; entire synthetic BSS compared against independent expected mutation. At most 105 new instructions. No new stubs, injected returns, or unqualified control-flow side effects.
- STOP before instruction 0x14b91c0. This is playback display context, not proof of LCD rendering, ISP or JPEG. Physical ownership of the second destination, earlier snapshot sources and publication probe remain unverified. Earlier isolated pre-open fixture still includes six pre-existing stubs.
- 335 project tests + 3 standalone packer tests PASS.

## Next frontier
Separate one-case exploratory probe reached 0xbfeb48 via a byte read at shadow+73, then reached 0x14b91c8 using the same two inactive guard reads and one candidate synthetic byte update. Not yet accepted across guards or grid; destination ownership/semantics remain unresolved. Next qualify argument, write, stack and whole-BSS oracle in a new bounded audit. Do not deploy to camera: full stock boot, hardware support, native renderer/ISP, real preset application, SD boot and recovery verification remain unproven.

## Files
- tools/x100f_menu_display_context_audit.py
- tests/test_x100f_menu_display_context_audit.py
- docs/evidence/menu-display-context-20261218-resume/representatives.json and result.json
- Checkpoint: display-context-pre-edit-20261218-154039 (387 files checked)
