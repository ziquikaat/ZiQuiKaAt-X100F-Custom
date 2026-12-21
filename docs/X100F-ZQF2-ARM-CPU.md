# ZQF2 portable recipe picker: ARM CPU QA (MSI)

This verifies our original compact/direct recipe application logic executed by
an ARM CPU emulator. It does not load Fujifilm firmware, model a camera,
provide a camera module, implement a native callback, or generate a boot
image. The transient CPU test executable is automatically discarded.

## Reproduce

From the FujiOS project directory on MSI, with the preverified local toolchain:

```powershell
$t = 'C:\Projects\ZiQuiKaAt-FujiOS-scratch\toolchains'
python -B standalone/run_recipe_arm_v2_test.py --zig "$t\zig-0.15.2\zig-x86_64-windows-0.15.2\zig.exe" --unicorn-site "$t\arm-emulation-20261217\site"
```

Defaults to reading the existing local-vault/host-extended-107.zqf, never
changes it, uses only an OS temporary directory, and can emit a new JSON
evidence file with --report. No firmware, photo, camera, or SD input. The
existing v1 host project remains unchanged.

## Scope checked

- ARM compact/direct with ZQF2 validates 107 actual and 255 synthetic presets.
  In the synthetic case IDs are serialized in reverse to test stable ID order.
  Compare menu names and preview (film, WB mode, Kelvin, R/B) with records.
- OK applies to a fake in-memory active color adapter, verifies all 13 fields,
  untouched WB groups, retained Kelvin, and protected data digest. Same-profile
  rollback detects a deliberately corrupt mock write; success closes the menu.
- A ZQF1 input is rejected by ZQF2; fixture pages are read-only in the emulator.
- Direct mode does not provide C1-C7 pin/save. Nothing here proves native
  rendering, settings writes, photo appearance, camera/SD boot or recovery.
