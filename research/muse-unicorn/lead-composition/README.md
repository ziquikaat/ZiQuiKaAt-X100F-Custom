# Lead composition runner — PR-local exact-source mirror

Source checkpoint: `16557a1b7f2a59f7416411f7ddc3438ff8f63b11` on the lead audit branch. The connector on the Muse side cannot read that branch; this folder mirrors only the runner and its Python dependency closure. No input binaries, firmware artifact or results are included, no original source modified.

Run on Muse host with Python, Unicorn, C toolchain, and **existing local** exact Owner Full image, FPUPDATE.DAT, catalog50.zqf, and V4 projection C directory (must contain v4_pack.c and v4_projection.c).

```sh
python research/muse-unicorn/lead-composition/lead-native-effective/verify_picker_composed.py \
  --image <OwnerFull-ffboot.bin> --dat <FPUPDATE.DAT> \
  --pack <catalog50.zqf> --src <V4-C-source-dir> \
  --out picker-composition-results.json
```

This is host input/layout + genuine native A32 Bank0 data slices and colour PREFIX + actual native Unicorn text raster; physical Fn3, actual menu identity, full refresh, camera framebuffer, placement/ownership and release are **not proven by this runner**. No SD/camera/flash/merge. Return results/trace or exact first traceback/PC/dependency, not a fabricated PASS.

Exact source blob manifest (relative to this folder):
- `lead-native-effective/verify_picker_composed.py`: `2b445ae6d9ec53ad34de2e15e1b97db7119c813e`
- `lead-native-effective/audit_recipes.py`: `a1c4fbd38fae08c38996c9b5ccb82d1ec220317b`
- `lead-native-effective/audit_active_recipe_path.py`: `b2a829beb5a0bae59f853b487812f5f6941f3135`
- `lead-native-effective/audit_bank0_staging.py`: `2d21d51a9612a67b08a92bf5871d243d6be83f48`
- `lead-native-effective/test_stock_order.py`: `7a0d4b79ddd1a70baaf51718f8db64dc27719a23`
- `lead-native-effective/audit_snapshot_lifecycle.py`: `9206b4a0a10fc4f3aaada226fac4fc02ba0dc900`
- `lead-native-effective/arm_subset.py`: `4627e03a13f10861c6e94dbb596fbf4b392da90d`
- `lead-native/diagnose_raster_entry.py`: `e9194158bbb45d388628b6605cbd5c64f2b6a4bf`
