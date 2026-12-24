#ifndef ZQ_X100F_ACTIVE50_RESIDENT_CORE_H
#define ZQ_X100F_ACTIVE50_RESIDENT_CORE_H

#include "x100f_recipe_projection.h"
#include "x100f_recipe_ram.h"

/* Freestanding Lean 7-module Resident Adapter for X100F 2.12 Active-50 Recipe Library.
 *
 * Designed to plug behind the stock menu controller (0x1363AE4) via four clean
 * function-entry hook dispatchers rather than duplicating recipe_picker.c /
 * recipe_scene.c:
 *   1. 0x00BEC034 (descriptor lookup, scoped LR=0x01366430)
 *   2. 0x014CA15C (row availability, scoped LR=0x01366A9C)
 *   3. 0x014C8348 (current selection token, scoped LR=0x01366BA8)
 *   4. 0x014C9248 (notify callee entry, scoped LR=0x013661F0 nav &
 *                  LR=0x01366568 close — replacing R15-rejected mid-function hooks)
 *
 * Host/compile-only freestanding C99 core:
 * - Zero heap allocation, zero C1-C7 writes, zero NVRAM writes.
 * - Does NOT prove RAM reservation/L2 exclusion, native ISP publication, or
 *   hardware acceptance. Requires P0-A/P0-C qualification before any device build.
 */

#define ZQR_TOKEN_BASE         UINT32_C(0x100)
#define ZQR_TOKEN_NONE         UINT32_C(0x7FFFFFFE)
#define ZQR_REQ_FILM_MENU      UINT32_C(0x0D)
#define ZQR_REQ_IQ_MENU        UINT32_C(0x32)
#define ZQR_PROP_IQ_MENU       UINT32_C(0x0006)
#define ZQR_TOK_IQ_RECIPE_LIB  UINT32_C(0x01F0)
#define ZQR_PROP_FILM_SIM      UINT32_C(0x1D6)
#define ZQR_PROP_RECIPE_LIB    UINT32_C(0x07FE)
#define ZQR_LR_LOOKUP_DESC     UINT32_C(0x01366430)
#define ZQR_LR_OPEN_NOTIFY     UINT32_C(0x013664FC)
#define ZQR_LR_AVAILABILITY    UINT32_C(0x01366A9C)
#define ZQR_LR_CURRENT_TOKEN   UINT32_C(0x01366BA8)
#define ZQR_LR_BADGE_TOKEN     UINT32_C(0x01362FC8)
#define ZQR_LR_NAV_NOTIFY      UINT32_C(0x013661F0)
#define ZQR_LR_CLOSE_NOTIFY    UINT32_C(0x01366568)
#define ZQR_LR_SUBMENU_NOTIFY  UINT32_C(0x01366EE8)

/* Hardware-proven P0-C close reasons at 0x014C9248(r0=2, r2=reason):
 * 0x22/0x24 -> stock 0x00C036C0(1) -> 0x00BB65C0(1) rollback (BACK/Cancel).
 * 0x23/0x25 -> stock 0x00C036C0(0) -> 0x00BB65C0(0) commit (OK/Confirm). */
#define ZQR_CLOSE_BACK_A       UINT32_C(0x22)
#define ZQR_CLOSE_OK_A         UINT32_C(0x23)
#define ZQR_CLOSE_BACK_B       UINT32_C(0x24)
#define ZQR_CLOSE_OK_B         UINT32_C(0x25)

enum zqr_state {
    ZQR_FRESH   = 0,
    ZQR_READY   = 1,
    ZQR_OPEN    = 2,
    ZQR_RETIRED = 3
};

enum zqr_result {
    ZQR_OK                  =  0,
    ZQR_PASSTHROUGH_STOCK   =  1,
    ZQR_HANDLED_SKIP_STOCK  =  2,
    ZQR_ERR_INVALID         = -1,
    ZQR_ERR_STATE           = -2,
    ZQR_ERR_POLICY          = -3,
    ZQR_ERR_APPLY           = -4,
    ZQR_ERR_UNCERTAIN       = -5,
    ZQR_ERR_RETIRED         = -6
};

typedef struct {
    void *context;
    /* Exclusive nonblocking owner lease check: 0=live, non-zero=revoked/unavailable. */
    int (*lease_check)(void *context);
    /* Active-color read/write contract (Bank0/slot7; NEVER C1-C7 or NVRAM). */
    zq_color_adapter color;
    /* Optional ISO/DR policy check: return 0 to allow, non-zero to refuse. */
    int (*policy_allow)(void *context, const zqx100f_intent *intent);
    /* Mandatory Live View / ISP refresh publication callback after verified apply.
     * Return 0 on confirmed refresh, non-zero on failure. */
    int (*refresh_live_view)(void *context, const zqx100f_intent *intent);
    /* Optional private descriptor address returned to 0x00BEC034 caller. */
    uint32_t private_desc_handle;
} zqr_port;

typedef struct {
    zqram_view ram;
    zq_compact catalog;
    zqr_port port;
    uint8_t ordered_ids[ZQ_LIMIT];
    uint8_t count;
    uint8_t state;
    uint8_t focused_index;
    uint8_t committed_index;
    uint8_t has_committed;
    uint8_t pending_ok;
    uint8_t preview_dirty;
    uint8_t reserved;
    uint32_t session_id;
    zq_color_state baseline;
    zqx100f_intent last_intent;
} zqr_resident;

/* Initialize resident core against a boot-pinned immutable ZQF2 pack.
 * Validates pack CRC, every record, and records ordered recipe IDs (1..255). */
int zqr_init(
    zqr_resident *r,
    const uint8_t *pack,
    size_t pack_len,
    uint32_t boot_epoch,
    void *pin_owner,
    zqram_pin_check pin_check,
    const zqr_port *port
);

/* Permanently retire resident core (fail-closed; no rearm in this boot session). */
void zqr_retire(zqr_resident *r);

/* Open Recipe Library session on Fn3 press: captures verified baseline snapshot. */
int zqr_fn3_open(zqr_resident *r);

/* Arm OK confirmation before closing menu (next close commits instead of rollback). */
int zqr_arm_ok(zqr_resident *r);

/* Clean Function-Entry Hook 1: 0x00BEC034 descriptor lookup. */
int zqr_hook_lookup_desc(
    zqr_resident *r,
    uint32_t lr,
    uint32_t req_id,
    uint32_t *out_desc
);

/* Clean Function-Entry Hook 2: 0x014CA15C row availability. */
int zqr_hook_availability(
    zqr_resident *r,
    uint32_t lr,
    uint32_t prop_id,
    uint32_t token,
    uint32_t *out_avail
);

/* Clean Function-Entry Hook 3: 0x014C8348 current token provider. */
int zqr_hook_current_token(
    zqr_resident *r,
    uint32_t lr,
    uint32_t arg0,
    uint32_t arg1,
    uint32_t req_id,
    uint32_t prop_id,
    uint32_t *out_token
);

/* Clean Function-Entry Hook 4: 0x014C9248 notify callee entry.
 * Handles LR=0x013664FC (open skip), LR=0x013661F0 (navigation preview), and
 * LR=0x01366568 (close: OK commit on 0x23/0x25 or pending_ok, BACK exact
 * baseline restore on 0x22/0x24). All other callers pass through untouched. */
int zqr_hook_notify_entry_ex(
    zqr_resident *r,
    uint32_t lr,
    uint32_t native_index,
    uint32_t close_reason
);

int zqr_hook_notify_entry(
    zqr_resident *r,
    uint32_t lr,
    uint32_t native_index
);

#endif
