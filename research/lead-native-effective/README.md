# Native effective-value slice experiment (offline, not for SD)

This branch replaces the V4.1 bank-writing concept, not its boot image. It contains a pure C effective-value selector and two executable tests against the exact original Owner Full 2.12 instruction bytes. No resident placement, new camera hook, SD artifact, or whole refresh is implemented. The C selector is not a camera-ready API. It returns a value only, and does not persist or mutate settings.

## Reproduce
Supply the private Owner Full image and the existing, validated 107-record ZQF2 pack. These are not checked in. The only alternative input accepted is the previously tested Fixed ACROS diagnostic SHA; the reader restores the original instruction in process memory, verifies the Owner Full hash, and never saves a firmware image. Supply the directory containing the existing recipe_core.c/.h, recipe_apply.h and x100f_recipe_projection.c/.h. Run from the repository root:

```sh
python research/lead-native-effective/audit_recipes.py --image OWNER_FULL --pack PRIVATE_ZQF2 --src C_SOURCE_DIRECTORY --out results.json
python research/lead-native-effective/test_session_native.py --image OWNER_FULL --pack PRIVATE_ZQF2 --src C_SOURCE_DIRECTORY --out session.json
```

Repeat the first with --mode 0x1d / 0x1f / 0x20 / 0x21 / 0x22 / 0x23 / 0x2c. Default = 0x24. Requires Python 3 and host C compiler only. The local ARM subset interpreter decodes instructions fetched from the original image, rejects out-of-model memory/unsupported operations, and compares the firmware converter against a separate bounded first-match table oracle. It is **not** independently cross-validated against Unicorn and does not emulate peripherals, caches, task scheduling or actual camera operation. It runs stock getter, converter, policy and shadow routes on synthetic RAM. No setter or backend stub substitutes for these executions. The native selector is invoked by the experiment after the actual getter returns; it is not injected into the firmware.

## Results
- All 107 valid recipes tested in eight numeric context models: 17,120 route slice executions, 856 reference-vs-overlay comparisons. Equality is NOT sufficient to prove a recipe is accepted; policy can alter or suppress the result.
- In 0x24, 0x21, 0x22, 0x23: 107/107 main numeric requests match (90 have no outstanding related film property; 17 have 1D7/1D8 related intent not consumed by the tested Film route). In 0x1d: 7/107; 0x1f: 97/107; 0x20 and 0x2c: 0/107. These numbers assume seed flags as shown, override off, not ordinary shooting context proof.
- Compiled C selector admits 28 observed exact callsites only in 0x24, override off, bank0/slot7, enabled, valid record. Eight negative admission controls pass. The C function does not qualify special film related-property semantics.
- Same synthetic RAM for 107 select/disable cycles: original software shadow restored after disabling each record; complete modeled settings and mirror windows unchanged; wrong-effective mutation detected. This test calls individual route slices in sequence; not a native transaction, not whole refresh, not proof of absence of downstream persistence.
- Film/Kelvin physical causal evidence is from earlier validated trials, not this experiment. No claims of JPEG, EXIF, Fn3, nonpersistent runtime, code/RAM ownership or 107 usable recipes on camera.

## Remaining integration
Qualify the actual shooting context, atomic session ownership and callback timing; use the native UI's positively evidenced Fn3->popup route, not the failed 0x2035 resolver suppression. Resolve the 17 related-property cases and prove whole-refresh publication without persistent storage. Do not retain V4.1's bank1 write mechanism or use unowned cave/append/padding. Independent full emulator cross-check before lead/owner consider a deployment. No merge/deploy or hardware trial authorized here.
