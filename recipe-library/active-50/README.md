# Owner catalog: 50 Pink & Pastel Portrait recipes

Original JSON and CSV preserved byte-for-byte. SHA256SUMS.txt covers those inputs, the checksummed snapshot, the ZQF2 pack and conversion report. Conversion uses the owner's approved nearest available Kelvin policy: 15 recipes adjusted; ties choose lower Kelvin. Original requested settings and exposure compensation recommendation are preserved in the snapshot; ZQF2 encodes the supported color/WB fields, not exposure compensation. FP1 values are retained as metadata; camera UI WB units are encoded, not FP1 x20 values.

Reproduce (choose a fresh output directory):

    python -B tools/import_pink_portrait_50.py --json recipe-library/active-50/x100f_50_pink_portrait_recipes_2026.json --csv recipe-library/active-50/x100f_50_pink_portrait_recipes_2026.csv --out /tmp/fujios-portrait-reproduction --nearest-kelvin

Host test (Linux GCC, no native device execution):

    gcc -std=c11 -Wall -Wextra -Werror -DZQ_EXTENDED_FORMAT=1 -DZQP_COMPACT_DIRECT -Istandalone standalone/recipe_core.c standalone/recipe_apply.c standalone/recipe_compact.c standalone/recipe_picker.c standalone/x100f_recipe_projection.c standalone/test_pink_portrait_50.c -o /tmp/test_pink50
    /tmp/test_pink50 recipe-library/active-50/host-extended-50.zqf

Repeat without -DZQP_COMPACT_DIRECT for the other compile profile (the test still exercises compact access). Validate all 50 names, selection, numeric projection, mock OK/readback, Back, rollback, invalid saved Kelvin and corrupted catalog rejection. None of this proves physical Fn3/menu binding, native ISP publication, non-persistence or hardware behavior. No firmware, SD payload, or flash changes.
