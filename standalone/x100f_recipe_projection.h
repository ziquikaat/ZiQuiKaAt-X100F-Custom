#ifndef ZQ_X100F_RECIPE_PROJECTION_H
#define ZQ_X100F_RECIPE_PROJECTION_H
#include "recipe_apply.h"

/* Original X100F 2.12 property-domain bridge. Numeric encoding only, not
 * a stock call schedule, a camera write port or proof of live ISP output.
 * Must never pass these IDs/bytes to the broad UI wrapper (which can
 * persist settings). The eventual owner must qualify live policy and
 * publication separately. No C1-C7 write and no other model. */
#define ZQX100F_MAX_VALUES 13u
typedef struct {
    uint16_t property;
    uint8_t storage, reserved;
    int32_t internal;
} zqx100f_value;
typedef struct {
    uint8_t count, needs_special_policy, wb_source, reserved;
    zqx100f_value value[ZQX100F_MAX_VALUES];
} zqx100f_intent;
/* Explicit chosen film variant, selected WB pair, and Kelvin only when
 * active; inactive mono color omitted. Special films remain unqualified
 * for actual apply. Output is cleared on invalid input. */
int zqx100f_project_record(const uint8_t record[ZQ_RECORD],zqx100f_intent *out);
int zqx100f_project_fields(const uint8_t fields[ZQ_ACTIVE_FIELDS],zqx100f_intent *out);

/* Actual native storage bytes must be obtained under an independent
 * serialized owner lease. These are logical inputs, not a memory layout.
 * wb_pair in stock source order AUTO,CUSTOM1..3,KELVIN,CLEAR,... */
typedef struct {
    uint8_t film, acros, mono, wb, dr, grain, highlight, shadow, color;
    uint8_t sharpness, nr, kelvin;
    uint8_t wb_pair[ZQ_STOCK_WB_MODES][2];
} zqx100f_raw_color;
/* Decode a raw observation, not a verified transaction snapshot.
 * protected_verified remains zero deliberately; the true caller must
 * independently read the complete protected scope. Inconsistent special
 * subtype, unsupported Custom active WB, or unknown codes fail closed. */
int zqx100f_decode_raw(const zqx100f_raw_color *raw,zq_color_state *out);
#endif
