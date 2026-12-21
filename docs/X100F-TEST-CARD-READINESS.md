# X100F test card and SD boot readiness (MSI, 2026-12-17)

Read-only check of E: via the recorded CR 3002 USB reader: 31,914,983,424 bytes, MBR/FAT32, healthy. The volume identifier stayed stable within the check; historic reader/geometry match alone is not proof of card identity across sessions. Root contained only the Windows system directory. Zero boot/updater names, other entries, or redirected entries. Did not traverse the system directory, edit volume attributes, write or format the card.

`python -B tools/x100f_test_card_readiness.py E` repeats the check only for the explicitly selected letter and expected reader/geometry. Six fixture tests passed; an unexpected card is not scanned. A clean root is a card-preparation observation only, not permission to copy firmware or try booting.

Existing `evidence/sd-preload-helper-20261217/run-instruction-bounded.log` ends with PASS_HELPER_ONLY. It checked an isolated helper with synthetic dependencies. The actual camera cache routine was not executed. No whole stock-equivalent startup, storage-write behavior, or exact-body recovery was verified, and the settings-export comparator cannot prove them. The SD boot gate stays closed. No boot payload generated or copied, no camera test performed.
