# ZiQuiKaAt-FujiOS Virtual Lab v0.1 — MSI, 2026-12-18

## Run
Double-click Virtual-Lab.cmd at C:\Projects\ZiQuiKaAt-FujiOS. No admin, network, camera, USB or SD required. Uses the existing local Python/Tk/Pillow, Zig and Unicorn toolchain. Each launch compiles original C sources to a temporary freestanding ARM ELF, instantiates a fresh CPU and synthetic RAM, and removes the compiler image from disk. No device/boot image. The actual 107-recipe bundle is read-only and hash-checked. Closing the app discards the complete virtual shooting state.

## Architecture
- Original ARM guest: unchanged recipe_core/apply/compact/picker/scene/memory modules plus new virtual_lab_guest.c. Real CPU execution in Unicorn; input and output mailboxes, RX code, RW data/stack, RO recipe pack, per-event instruction/time/stack/return guards.
- Guest receives Fn3, navigation, quick picks, preview, OK, Back and simulated media loss. The guest performs independent logical readback of the synthetic active color state, and preserves synthetic protected fields.
- Python/Tk host provides original virtual camera display and input, with a calibration target or user-selected local JPEG/PNG. Preview transformation is illustrative RGB, not stock Fujifilm rendering/ISP. No real shutter, camera JPEG/RAW, optical controls, stock menu binary, full SoC boot, device drivers, persistent card IO or SD boot.
- The existing bounded stock firmware audit remains a separate track: native Film menu record publication is proven in synthetic contexts but actual downstream renderer ownership is unverified.

## Acceptance
- 107/107 actual recipe bundle entries applied via original C guest, 322 guest calls in application loop.
- 255/255 generated capacity fixtures applied, 766 calls in application loop.
- Preview/cancel, direct OK, OK repeat, quick shortcut, simulated media removal, failed clear/confirm lock and low ISO guard passed in applicable contexts; actual bundle immutable. Capacity fixtures use AUTO DR, so their low-ISO DR rejection is not applicable.
- Final hidden Tk smoke: Fn3 correct 1/107, click second row, no active mutation during preview, cancel, reopen, quick mono then commit. Real guest events, no real camera. Visual review on user's desktop is still recommended.
- 322 project and 3 packer tests PASS. 372 prior checkpoint files byte-verified before status append.
- CPU QA total 17.532 seconds on MSI (excluding compile and UI smoke). It is not a camera performance measurement.
- Evidence docs/evidence/virtual-lab-20261218/result.json. SHA256 230fa90e90a2cea445f11d64b6c5607ec1dfd6e6bab392083ec9f1a397983323.
- Guest source SHA256 6a66c65d2e046465dfc6e9b9fe9fe58e6185f7958d15008c916f018e47a65ee0.
- Host SHA256 024c9b39f8881a33eed45e9b414798a5f6d7b9449ef94bf523c119c8e194e325.
- UI SHA256 596b4f5a801ae51c7901acc385bb532d9726a8721de686a1c21ebffb81c78807.
- Pre-edit checkpoint C:\Projects\ZiQuiKaAt-FujiOS-checkpoints\virtual-lab-pre-edit-20261218-150015.

## Next
Keep interactive guest regression separate from full machine emulation. Qualify real stock outer caller and record consumer/renderer, model missing peripheral contracts only with evidence, and do not run hardware until independently approved with a recovery path. Actual SD-boot acceptance remains BLOCKED.
