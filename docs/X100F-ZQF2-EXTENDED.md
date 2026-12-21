# ZQF2 extended logical recipe format (MSI, 2026-12-18)

Host-only; not a firmware or SD boot artifact. No physical camera or SD access.
The existing redundant vault, 7 original recipes, 100 community recipes and original 84-record ZQF1 export are byte-identical. Source recipe metadata remains unchanged; the old portable_complete flag is a V1 flag, not a native apply authorization.

- New host-extended-107.zqf: 107 records, 10,288 bytes (16 + 107 x 96), CRC protected. Future 255-record limit remains 24,496 bytes.
- Compile every C translation unit with ZQ_EXTENDED_FORMAT=1 to select ZQF2. Default remains ZQF1. No mixed-format reader or silent bias conversion. V2 uses WB bias +9 (0..18); other tone-field encodings remain +8 as previously. Kelvin only accepts exact 31 values from the previously audited 2.12 table, 2,500..10,000 K, no rounding; inactive Kelvin is zero in the recipe and retained separately in the active state.
- A staged source can be packed only if all unresolved fields exactly match its old V1 Kelvin/WB restrictions, manual_settings_complete is true, and every other field passes the unchanged V1 validator. Other unresolved fields and any camera_apply_authorized != false are refused. No custom WB (mode 9..11) recipe choices or unsupported simulations added.
- C compact/direct and full profiles each ran all 107 actual records with the picker and mock read+write+readback; each also ran all 255 synthetic boundary records. Successful OK closes picker; no C1-C7 write on apply. Full profile optional C7 save tested separately with C1-C6 and active values preserved; compact/direct omits save. Fault injection verifies rollback and rejects corrupt files, invalid retained Kelvin, and mismatched formats.
- Regression: 188 existing host tests, 3 original packer tests, V1 full picker 36 groups, V1 direct 13 groups and associated runtime/core/apply suites passed.
- Native V2 ARM link/layout, runtime ownership, native color transaction, special film policy, ISP publication, SD boot and safe recovery are unqualified/not run. Exact host semantics are not camera proof. No deployment permission.

Reproduce on MSI: python -B standalone/run_recipe_extended_host_test.py --zig <verified Zig path>. The packer CLI reads identical validated vault snapshots and only creates a new file, never overwrites any existing .zqf. Checkpoint original C sources under C:/Projects/ZiQuiKaAt-FujiOS-checkpoints/kelvin-wb-v2-20261218. Evidence: evidence/kelvin-wb-v2-20261218/result.json.
