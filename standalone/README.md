# ZiQuiKaAt standalone recipe core - host prototype

This is an original freestanding C99 storage core and an offline Python packer.
It is not firmware, a camera executable, a Fujifilm DAT, or an SD-card installer.
No camera/SD drivers, firmware addresses, filesystem mapping or property setters
are supplied. The only persistence exercised is a mock two-slot storage adapter.

## Wire format ZQF1 (little endian)

16-byte header: magic ZQF1 (4), nonzero generation (u32), count (u16, 0..255),
desired recipe ID (u8, 0 means none), reserved zero (u8), CRC32 (u32 IEEE,
over header bytes 0..11 followed by the records). CRC is integrity detection,
not authentication. Each fixed 96-byte record: ID (1..255), film logical
enum (see FILMS in packer), WB logical enum, DR logical enum, grain logical
enum, highlight, shadow, color, sharpness, NR, R, B (each signed value
encoded plus 8; inactive monochrome color 255), Kelvin u16 (0 inactive,
5000 only in current evidence range), name byte count (1..80 UTF-8 bytes),
80 name bytes zero-padded, reserved zero. Exact size max 24,496 bytes.
Names/category/provenance remain in host JSON; this prototype carries name and
active color fields only. No raw DAT codes or file offsets are device APIs.
User's real JSON stays private. Unknown active values fail closed.

## Journal

Storage adapter must read a bounded snapshot or report absence, and replace
one slot without affecting the other; success requires durable flush. The core
validates both slots before choosing highest generation, rejects conflicting
same-generation snapshots and incompatible versions, never auto-initializes a
corrupt pair, refuses overflow, and writes only the inactive slot with exact
readback. Initial commit establishes one copy; a second commit establishes
redundancy. Failed or unverified writes are UNCERTAIN rather than success;
reload before deciding whether a commit took effect. Single writer required;
candidate must be disjoint from working buffers. A selected desired recipe
does not mean it was applied. Workspace is ~49 KB; no heap allocation in C.
Storage durability on a real camera or SD card is not verified.

## Host QA

Run from this directory with GCC/Clang on a host:
    cc -std=c99 -Wall -Wextra -Werror -pedantic recipe_core.c test_recipe_core.c -o test_recipe_core
    ./test_recipe_core
    python -B -m unittest test_recipe_pack -v

Optional Python-generated nonprivate synthetic .zqf or private file on the
same authorized host: pass its path to the test executable for C validation.
The packer refuses existing output and non-.zqf extensions:
    python -B recipe_pack.py PRIVATE_RECIPES.json --out NEW_PRIVATE.zqf
Do not put it on a camera SD card; the format is not understood by stock firmware.

## Hardware gates (all still unresolved)
1. Exact 2.11 firmware correspondence and authorized access to target execution
   evidence; the 2.12 research catalog is not interchangeable.
2. Confirm safe execution, actual reset/boot contract, physical memory bounds.
3. Confirm storage read/replace/flush behavior and power-fail isolation.
4. Confirm supported in-camera read/apply interfaces and full readback,
   including shared WB modes; no assumption DAT offsets are RAM addresses.
5. Independently prove recovery/stock startup, obtain separate approval,
   then target deployment/regression, 50 physical swaps and 24h retention.


## Logical recipe apply contract (host only)

recipe_apply.h/.c define a mock-only adapter for complete readback of active logical color fields and all nine shared WB modes. The selected recipe changes only its own mode's shared shifts. A successful result requires exact complete readback; a failed write/mismatch attempts one rollback and verifies the prior state, otherwise reports UNCERTAIN. The journal is not modified by apply. The contract assumes exclusive synchronous access and preservation of unmanaged settings (including C banks); no supported camera implementation exists. This is not proof of rollback after physical power loss.

Host test: gcc -std=c99 -Wall -Wextra -Werror -pedantic recipe_core.c recipe_apply.c test_recipe_apply.c -o test_recipe_apply; execute the host test. Never copy this executable to camera.


## Explicit startup runtime (mock only)

recipe_runtime.c combines zq_load/zq_commit and zq_apply_recipe. Selection persists desired ID, then attempts logical apply only after verified commit; restore reads the journal without a write. ID 0 disables restore; selecting it does not change current color settings. Report flags distinguish desired persistence and applied readback. Storage or apply uncertainty locks the current runtime session; no blind retry. zqr_init is for an explicitly new session, not proof of recovery. Uncertainty is not a durable marker and no real boot hook or power-cut guarantee is implemented. Requires exclusive writer/adapter. Host test: gcc -std=c99 -Wall -Wextra -Werror -pedantic recipe_core.c recipe_apply.c recipe_runtime.c test_recipe_runtime.c -o test_recipe_runtime; run on the host only.
