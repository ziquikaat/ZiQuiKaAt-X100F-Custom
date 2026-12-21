# X100F 2.12: exported-settings comparison on MSI

Purpose: distinguish a normal repeat backup, changes immediately after an action, and changes still observable after a normal stock reboot. Compare existing exports only. This is not consent or a prerequisite sufficient by itself for trying SD boot.

When a camera test has been approved separately, use four independently captured X Acquire exports: two controls without intervening setting changes, one after the operation, and one after an ordinary stock reboot. Keep those four files private. Record the camera version from its screen, not from the export header. The comparator reports changed C1-C7 field names, shared WB axes and the count of other changed bytes; it prints neither the body marker nor raw setting values. Reusing the same path or hardlink is rejected. It cannot authenticate capture time/order or firmware version.

```powershell
python -B tools/x100f_export_delta.py --observed-version 2.12 before1.dat before2.dat after-action.dat after-reboot.dat
python -B -m unittest tests.test_x100f_export_delta tests.test_x100f_backup_inspect -v
```

A difference in the repeated control makes the result inconclusive. A difference after normal reboot is recorded, not classified as a specific hardware write. No exported difference is **not** proof of no internal writes. Fujifilm documents [X Acquire support for X100F](https://www.fujifilm-x.com/global/support/compatibility/cameras/x100f/) as settings backup/restore only; this path does not supply a firmware, bootloader or calibration rollback.

MSI host run: 15 tests passed, six new and nine existing. Synthetic files only; no camera, firmware, SD, or personal backup read/write. The separate SD boot gate remains open.
