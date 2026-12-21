#ifndef ZQ_X100F_NATIVE_COLOR_READ_H
#define ZQ_X100F_NATIVE_COLOR_READ_H
#include "x100f_recipe_projection.h"

/* Exact 2.12 read-only native adapter, not an activation mechanism.
 * The boot/runtime owner is still unimplemented. It must independently
 * hold the exact image, stock getter ABI, active bank0 working slot,
 * valid task context and stable exclusive color scope for the *entire*
 * call; check must be nonblocking and confirm that same live lease.
 * No callback may change settings. A synthetic receipt is not evidence. */
typedef struct {
    void *owner;
    uint32_t epoch;
    int (*check)(void *owner,uint32_t epoch);
} zqx100f_native_read_lease;
/* Two bank0/source0/slot7 reads, all-or-nothing publication on matching
 * complete snapshots and verified lease. This reads stored state, not
 * ISP or JPEG. No custom-bank slot is selected. No direct write. */
int zqx100f_read_raw_212(const zqx100f_native_read_lease *,zqx100f_raw_color *);
/* Decode only. protected_verified is still zero; this cannot satisfy
 * zq_color_adapter's independently verified read contract by itself. */
int zqx100f_read_logical_212(const zqx100f_native_read_lease *,zq_color_state *);
#endif
