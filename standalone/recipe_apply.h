#ifndef ZQ_RECIPE_APPLY_H
#define ZQ_RECIPE_APPLY_H
#include "recipe_core.h"

/* Host-only logical contract. No firmware addresses, commands, or camera HAL.
 * A complete snapshot covers active color fields, all twelve stock WB shift
 * pairs, last manual Kelvin, and an independently read protected scope digest.
 * Current ZQF1 supports nine modes; the extra three Custom modes are preserved
 * and are not recipe choices. A native adapter must refuse unsupported current
 * state, incomplete readback, uncertain mapping, or unavailable exclusive lock.
 * The protected digest must reflect actual C1-C7 settings, measured Custom WB
 * calibration, and other settings outside the active color scope; not cached
 * or synthesized. Never write these protected settings on direct apply/rollback.
 * Host tests supply mocks; any native adapter is compile-only and
 * unqualified, with no hardware-qualified implementation. */
#define ZQ_ACTIVE_FIELDS 13u
#define ZQ_SHARED_MODES 9u  /* ZQF1 modes, unchanged */
#define ZQ_STOCK_WB_MODES 12u /* 3 extra Custom shift pairs, logical slots 9..11 */
#define ZQ_PROTECTED_DIGEST 32u
typedef struct {
    uint8_t fields[ZQ_ACTIVE_FIELDS]; /* record bytes 1..13 */
    uint8_t wb[ZQ_STOCK_WB_MODES][2]; /* normalized ZQ_WB_BIAS; not a native byte layout */
    uint16_t manual_kelvin; /* retained even when active mode is not Kelvin */
    uint8_t protected_digest[ZQ_PROTECTED_DIGEST];
    uint8_t protected_verified; /* 1 only with complete independently read scope */
} zq_color_state;
typedef struct {
    void *context;
    int (*read)(void *, zq_color_state *);
    /* Writes only allowed active-color state; digest is an assertion, not data
     * to restore. A mismatch must fail; never overwrite protected content. */
    int (*write)(void *, const zq_color_state *);
} zq_color_adapter;
/* Exact snapshot helpers used by temporary preview session; no IO. */
int zq_color_state_valid(const zq_color_state *);
int zq_color_state_equal(const zq_color_state *,const zq_color_state *);
enum zq_apply_result {
    ZQ_APPLIED=0, ZQ_ALREADY_APPLIED=1, ZQ_APPLY_INVALID=-1,
    ZQ_PRECHECK_FAILED=-2, ZQ_ROLLBACK_VERIFIED=-3,
    ZQ_APPLY_UNCERTAIN=-4
};
/* Does not mutate the recipe journal. Success requires complete readback.
 * A failed apply with verified unchanged state needs no rollback write.
 * If the post-write read fails or the snapshot is invalid, the result is
 * uncertain and no second write is attempted. Otherwise at most one
 * rollback is attempted from a complete valid observed state with the same
 * protected digest; uncertain requires operator recovery, not blind
 * retries. Does not guarantee rollback on power loss. */
/* Caller must validate full catalog and snapshot first. */
int zq_apply_record(const zq_color_adapter *, const uint8_t [ZQ_RECORD]);
int zq_apply_recipe(const zq_color_adapter *, const uint8_t *, size_t, uint8_t);
#endif
