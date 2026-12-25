#include "x100f_p1_active50_native.h"
#include "x100f_p2_filmsim.h"
#include "x100f_v2_sd_recipes.h"

#include <stddef.h>

/*
 * ZiQuiKaAt X100F Custom v2.0 — Native ARM32 Driver (Dynamic SD /RECIPE/ + 5 Hardware FilmSims)
 *
 * Uses the exact same 12 hardware-verified X100F 2.12 hooks as v5:
 *   - 5 new hardware ISP FilmSims in stock Fn3 & I.Q. -> FILM SIMULATION
 *   - I.Q. -> Page 3 -> [17] RECIPE LIBRARY dynamically loaded from A:\RECIPE\
 *     on first UI access via hardware-verified 0x014D5D18(path, mode=0, buf, len).
 *   - Supports custom hardware FilmSims (0x20..0x24) inside user recipes!
 *   - Zero NVRAM writes, zero C1-C7 writes, zero NOR Flash writes.
 */

#define ZQP1_ADDR_GET212          UINT32_C(0x00BE2500)
#define ZQP1_ADDR_SET212          UINT32_C(0x00BB6FFC)
#define ZQP1_ADDR_PUSH_DR         UINT32_C(0x00C15538)
#define ZQP1_ADDR_PUSH_FILMSIM    UINT32_C(0x00C15458)
#define ZQP1_ADDR_PUSH_WB         UINT32_C(0x00C150E0)
#define ZQP1_ADDR_PUSH_KELVIN     UINT32_C(0x00C0BBBC)
#define ZQP1_ADDR_PUSH_WBFINE     UINT32_C(0x00C151C0)
#define ZQP1_ADDR_PUSH_COLOR      UINT32_C(0x00C15608)
#define ZQP1_ADDR_PUSH_GRAIN      UINT32_C(0x00C0C2C8)
#define ZQP1_ADDR_PUSH_SHARP      UINT32_C(0x00C153C0)
#define ZQP1_ADDR_PUSH_HIGHLIGHT  UINT32_C(0x00C15A34)
#define ZQP1_ADDR_PUSH_SHADOW     UINT32_C(0x00C15ACC)
#define ZQP1_ADDR_PUSH_NR         UINT32_C(0x00C1599C)
#define ZQP1_ADDR_SET_WB_SHIFT_R  UINT32_C(0x00BF2E44)
#define ZQP1_ADDR_SET_WB_SHIFT_B  UINT32_C(0x00BF2ED8)
#define ZQP1_ADDR_REC_SETPARAM    UINT32_C(0x01462440)
#define ZQP1_ADDR_ACTIVE_DESC     UINT32_C(0x01114EC0)
#define ZQP1_ADDR_FOCUSED_INDEX   UINT32_C(0x01114EC8)
#define ZQP1_ADDR_DCACHE_CLEAN    UINT32_C(0x00058F84)
#define ZQP1_ADDR_SD_RW_FILE      UINT32_C(0x014D5D18)

#define ZQP2_PROP_FILMSIM         UINT32_C(0x000001D6)
#define ZQP2_REQ_FN3_FILMSIM      UINT32_C(0x0000000D)
#define ZQP2_DESC_IQ_FILMSIM      UINT32_C(0x00E69F1C)

typedef struct {
    uint8_t  valid;
    uint8_t  custom_sim;
    uint32_t film_sim;
    uint32_t wb_mode;
    uint32_t kelvin;
    uint32_t wb_r;
    uint32_t wb_b;
    uint32_t highlight;
    uint32_t shadow;
    uint32_t color;
    uint32_t sharpness;
    uint32_t nr;
    uint32_t dr_mode;
    uint32_t grain;
} zqv2_snapshot_t;

volatile uint8_t g_zqp1_ui_open = 0u;
volatile uint8_t g_zqp1_overlay_active = 0u;
volatile uint8_t g_zqp1_back_pressed = 0u;

static uint8_t g_zqv2_sd_loaded = 0u;
static uint8_t g_zqv2_in_hook = 0u;
static uint32_t g_zqv2_active_idx = 0u;
static zqv2_snapshot_t g_zqv2_saved;

static uint8_t g_zqp2_fs_iq_open = 0u;
static uint8_t g_zqp2_fs_saved_sim = 0u;
static uint8_t g_zqp2_fs_saved_raw = 0u;

/* Stock Kelvin table (31 steps, index 0 = 10000K .. index 30 = 2500K) */
static const uint16_t zqv2_kelvin_points[31] = {
    10000u, 9100u, 8300u, 7700u, 7100u, 6700u, 6300u, 5900u,
     5600u, 5300u, 5000u, 4800u, 4500u, 4300u, 4200u, 4000u,
     3800u, 3700u, 3600u, 3400u, 3300u, 3200u, 3100u, 3000u,
     2950u, 2850u, 2800u, 2700u, 2650u, 2550u, 2500u
};

static uint32_t kelvin_to_index(uint16_t k) {
    uint32_t best = 10u; /* 5000K */
    uint32_t best_diff = 100000u;
    for (uint32_t i = 0u; i < 31u; i++) {
        uint32_t p = zqv2_kelvin_points[i];
        uint32_t d = (k >= p) ? (k - p) : (p - k);
        if (d < best_diff) {
            best_diff = d;
            best = i;
        }
    }
    return best;
}

/* Encode signed -4..+4 / -2..+4 into X100F Bank0 raw u32 token (0=0, 1=+1..4=+4, 5=-1..8=-4) */
static uint32_t encode_signed_param(int8_t v) {
    if (v >= 0) return (uint32_t)v;
    return (uint32_t)(4 - v); /* -1->5, -2->6, -3->7, -4->8 */
}

static uint32_t hw_get212(uint32_t prop, uint32_t bank, uint32_t src, uint32_t slot) {
    typedef uint32_t (*fn_t)(uint32_t, uint32_t, uint32_t, uint32_t);
    return ((fn_t)ZQP1_ADDR_GET212)(prop, bank, src, slot);
}

static uint32_t hw_set212(uint32_t prop, uint32_t val, uint32_t bank, uint32_t slot) {
    typedef uint32_t (*fn_t)(uint32_t, uint32_t, uint32_t, uint32_t);
    return ((fn_t)ZQP1_ADDR_SET212)(prop, val, bank, slot);
}

static void hw_wb_shift_r(int32_t sr) {
    typedef void (*fn_t)(int32_t);
    ((fn_t)ZQP1_ADDR_SET_WB_SHIFT_R)(sr);
}

static void hw_wb_shift_b(int32_t sb) {
    typedef void (*fn_t)(int32_t);
    ((fn_t)ZQP1_ADDR_SET_WB_SHIFT_B)(sb);
}

static void hw_isp_refresh(void) {
    typedef void (*fn_t)(void);
    ((fn_t)ZQP1_ADDR_PUSH_DR)();
    ((fn_t)ZQP1_ADDR_PUSH_FILMSIM)();
    ((fn_t)ZQP1_ADDR_PUSH_WB)();
    ((fn_t)ZQP1_ADDR_PUSH_KELVIN)();
    ((fn_t)ZQP1_ADDR_PUSH_WBFINE)();
    ((fn_t)ZQP1_ADDR_PUSH_COLOR)();
    ((fn_t)ZQP1_ADDR_PUSH_GRAIN)();
    ((fn_t)ZQP1_ADDR_PUSH_SHARP)();
    ((fn_t)ZQP1_ADDR_PUSH_HIGHLIGHT)();
    ((fn_t)ZQP1_ADDR_PUSH_SHADOW)();
    ((fn_t)ZQP1_ADDR_PUSH_NR)();
}

static uint32_t hw_rec_setparam(void) {
    typedef uint32_t (*fn_t)(void);
    return ((fn_t)ZQP1_ADDR_REC_SETPARAM)();
}

static uint32_t hw_read_focused_index(void) {
    return *(const volatile uint32_t *)ZQP1_ADDR_FOCUSED_INDEX;
}

static uint32_t hw_read_active_desc(void) {
    return *(const volatile uint32_t *)ZQP1_ADDR_ACTIVE_DESC;
}

static int hw_sd_read(char *path_mut, uint8_t *buf, uint32_t max_len) {
    typedef void (*clean_fn_t)(void *, uint32_t);
    typedef int (*sd_fn_t)(char *, uint32_t, void *, uint32_t);
    ((clean_fn_t)ZQP1_ADDR_DCACHE_CLEAN)(buf, max_len + 1u);
    __asm__ volatile ("dsb" ::: "memory");
    int rc = ((sd_fn_t)ZQP1_ADDR_SD_RW_FILE)(path_mut, 0u, buf, max_len);
    ((clean_fn_t)ZQP1_ADDR_DCACHE_CLEAN)(buf, max_len + 1u);
    __asm__ volatile ("dsb" ::: "memory");
    return rc;
}

static void ensure_sd_loaded(void) {
    if (g_zqv2_sd_loaded) return;
    g_zqv2_sd_loaded = 1u;
    (void)zqv2_load_from_sd(hw_sd_read);
}

static void capture_snapshot(zqv2_snapshot_t *s) {
    s->custom_sim = g_zqp2_custom_sim;
    s->film_sim   = hw_get212(0x1D6u, 0u, 0u, 7u);
    s->wb_mode    = hw_get212(0x1AEu, 0u, 0u, 7u);
    s->kelvin     = hw_get212(0x1AFu, 0u, 0u, 7u);
    s->wb_r       = hw_get212(0x1F1u, 0u, 0u, 7u);
    s->wb_b       = hw_get212(0x1F2u, 0u, 0u, 7u);
    s->highlight  = hw_get212(0x1EFu, 0u, 0u, 7u);
    s->shadow     = hw_get212(0x1F0u, 0u, 0u, 7u);
    s->color      = hw_get212(0x1EDu, 0u, 0u, 7u);
    s->sharpness  = hw_get212(0x1EEu, 0u, 0u, 7u);
    s->nr         = hw_get212(0x1B0u, 0u, 0u, 7u);
    s->dr_mode    = hw_get212(0x1E2u, 0u, 0u, 7u);
    s->grain      = hw_get212(0x02Au, 0u, 0u, 7u);
    s->valid      = 1u;
}

static void restore_snapshot(const zqv2_snapshot_t *s) {
    if (!s->valid) return;
    uint8_t prev = g_zqp2_custom_sim;
    g_zqp2_custom_sim = s->custom_sim;
    if (g_zqp2_custom_sim != prev) g_zqp2_lv_dirty = 1u;

    (void)hw_set212(0x1D6u, s->film_sim, 0u, 7u);
    (void)hw_set212(0x1AEu, s->wb_mode, 0u, 7u);
    (void)hw_set212(0x1AFu, s->kelvin, 0u, 7u);
    (void)hw_set212(0x1F1u, s->wb_r, 0u, 7u);
    (void)hw_set212(0x1F2u, s->wb_b, 0u, 7u);
    (void)hw_set212(0x1EFu, s->highlight, 0u, 7u);
    (void)hw_set212(0x1F0u, s->shadow, 0u, 7u);
    (void)hw_set212(0x1EDu, s->color, 0u, 7u);
    (void)hw_set212(0x1EEu, s->sharpness, 0u, 7u);
    (void)hw_set212(0x1B0u, s->nr, 0u, 7u);
    (void)hw_set212(0x1E2u, s->dr_mode, 0u, 7u);
    (void)hw_set212(0x02Au, s->grain, 0u, 7u);
    hw_isp_refresh();
    (void)hw_rec_setparam();
}

static void apply_recipe_index(uint32_t idx) {
    const zqv2_recipe_t *r = zqv2_get_recipe(idx);
    if (!r || !r->valid) return;

    uint8_t prev_custom = g_zqp2_custom_sim;
    if (r->film_sim >= ZQV2_FS_CLASSIC_NEG && r->film_sim <= ZQV2_FS_REALA_ACE) {
        g_zqp2_custom_sim = (uint8_t)((r->film_sim - ZQV2_FS_CLASSIC_NEG) + 1u);
        (void)hw_set212(0x1D6u, 0u, 0u, 7u); /* PROVIA stock base */
    } else {
        g_zqp2_custom_sim = 0u;
        (void)hw_set212(0x1D6u, (uint32_t)r->film_sim, 0u, 7u);
    }
    if (g_zqp2_custom_sim != prev_custom) g_zqp2_lv_dirty = 1u;

    (void)hw_set212(0x1AEu, (uint32_t)r->wb_mode, 0u, 7u);
    if (r->wb_mode == 15u) {
        (void)hw_set212(0x1AFu, kelvin_to_index(r->kelvin), 0u, 7u);
    }
    hw_wb_shift_r((int32_t)r->wb_r);
    hw_wb_shift_b((int32_t)r->wb_b);
    (void)hw_set212(0x1EFu, encode_signed_param(r->highlight), 0u, 7u);
    (void)hw_set212(0x1F0u, encode_signed_param(r->shadow), 0u, 7u);
    (void)hw_set212(0x1EDu, encode_signed_param(r->color), 0u, 7u);
    (void)hw_set212(0x1EEu, encode_signed_param(r->sharpness), 0u, 7u);
    (void)hw_set212(0x1B0u, encode_signed_param(r->nr), 0u, 7u);
    (void)hw_set212(0x1E2u, (uint32_t)r->dr_mode, 0u, 7u);
    (void)hw_set212(0x02Au, (uint32_t)r->grain, 0u, 7u);

    hw_isp_refresh();
    (void)hw_rec_setparam();
    g_zqv2_active_idx = idx;
    g_zqp1_overlay_active = 1u;
}

/* ==================== Hook Callbacks (ABI-identical to v5 trampolines) ==================== */

uint32_t zqp1_hook_availability(uint32_t lr, uint32_t prop_id, uint32_t token) {
    (void)lr;
    if (prop_id == 0x01F0u) {
        ensure_sd_loaded();
        if (token == ZQV2_TOKEN_EMPTY) return 1u;
        if (token >= ZQV2_TOKEN_BASE && token < ZQV2_TOKEN_BASE + zqv2_recipe_count()) {
            return 1u;
        }
        return 0u;
    }
    if (token == 0x01F0u) {
        ensure_sd_loaded();
        return 1u;
    }
    if (prop_id == ZQP2_PROP_FILMSIM &&
        token >= ZQV2_FS_CLASSIC_NEG && token <= ZQV2_FS_REALA_ACE) {
        return 1u;
    }
    return ZQP1_PASSTHROUGH_U32;
}

uint32_t zqp1_hook_current_token(
    uint32_t lr,
    uint32_t arg0,
    uint32_t arg1,
    uint32_t req_id,
    uint32_t prop_id
) {
    (void)lr; (void)arg0; (void)arg1; (void)req_id;
    if (prop_id == ZQP2_PROP_FILMSIM) {
        if (g_zqp2_custom_sim >= ZQP2_SIM_CLASSIC_NEG &&
            g_zqp2_custom_sim <= ZQP2_SIM_REALA_ACE) {
            return ZQV2_FS_CLASSIC_NEG + (uint32_t)(g_zqp2_custom_sim - 1u);
        }
        return ZQP1_PASSTHROUGH_U32;
    }
    if (prop_id != 0x01F0u) return ZQP1_PASSTHROUGH_U32;
    ensure_sd_loaded();
    if (zqv2_recipe_count() == 0u) return ZQV2_TOKEN_EMPTY;
    return ZQV2_TOKEN_BASE + g_zqv2_active_idx;
}

uint32_t zqp1_hook_notify(
    uint32_t lr,
    uint32_t cmd,
    uint32_t req_id,
    uint32_t reason,
    uint32_t prop_id
) {
    (void)lr;
    if (g_zqv2_in_hook) return ZQP1_PASSTHROUGH_U32;
    g_zqv2_in_hook = 1u;

    /* Native Fn3 / I.Q. Film Simulation menu open/close tracking */
    if (req_id == ZQP2_REQ_FN3_FILMSIM ||
        (req_id == 0x32u && hw_read_active_desc() == ZQP2_DESC_IQ_FILMSIM)) {
        if (cmd == 1u) {
            g_zqp2_fs_iq_open = 1u;
            g_zqp2_fs_saved_sim = g_zqp2_custom_sim;
            g_zqp2_fs_saved_raw = (uint8_t)hw_get212(ZQP2_PROP_FILMSIM, 0u, 0u, 7u);
            g_zqp1_back_pressed = 0u;
        } else if (cmd == 2u && g_zqp2_fs_iq_open) {
            g_zqp2_fs_iq_open = 0u;
            if (g_zqp1_back_pressed || reason == 0x22u || reason == 0x24u) {
                uint8_t prev = g_zqp2_custom_sim;
                g_zqp2_custom_sim = g_zqp2_fs_saved_sim;
                if (g_zqp2_custom_sim != prev) g_zqp2_lv_dirty = 1u;
                (void)hw_set212(ZQP2_PROP_FILMSIM, (uint32_t)g_zqp2_fs_saved_raw, 0u, 7u);
            }
            g_zqp1_back_pressed = 0u;
        }
        g_zqv2_in_hook = 0u;
        return ZQP1_PASSTHROUGH_U32;
    }

    /* RECIPE LIBRARY submenu */
    if (prop_id == 0x01F0u || g_zqp1_ui_open) {
        if (cmd == 1u && prop_id == 0x01F0u) {
            ensure_sd_loaded();
            g_zqp1_ui_open = 1u;
            g_zqp1_back_pressed = 0u;
            capture_snapshot(&g_zqv2_saved);
        } else if (cmd == 2u && g_zqp1_ui_open) {
            g_zqp1_ui_open = 0u;
            if (g_zqp1_back_pressed || reason == 0x22u || reason == 0x24u) {
                restore_snapshot(&g_zqv2_saved);
            } else if (zqv2_recipe_count() > 0u) {
                uint32_t idx = hw_read_focused_index();
                if (idx < zqv2_recipe_count()) {
                    apply_recipe_index(idx);
                }
            }
            g_zqp1_back_pressed = 0u;
        }
    }

    g_zqv2_in_hook = 0u;
    return ZQP1_PASSTHROUGH_U32;
}

uint32_t zqp1_hook_filmsim_apply(uint32_t token) {
    uint8_t prev = g_zqp2_custom_sim;
    if (token >= ZQV2_FS_CLASSIC_NEG && token <= ZQV2_FS_REALA_ACE) {
        g_zqp2_custom_sim = (uint8_t)((token - ZQV2_FS_CLASSIC_NEG) + 1u);
        if (g_zqp2_custom_sim != prev) g_zqp2_lv_dirty = 1u;
        (void)hw_set212(ZQP2_PROP_FILMSIM, 0u, 0u, 7u);
        return 1u; /* skip stock */
    }
    if (prev != 0u) {
        g_zqp2_custom_sim = 0u;
        g_zqp2_lv_dirty = 1u;
    }
    return 0u; /* passthrough to stock */
}

void zqp1_hook_prop_apply(uint32_t prop_id, uint32_t token) {
    if (prop_id == 0x01F0u) {
        if (token >= ZQV2_TOKEN_BASE && token < ZQV2_TOKEN_BASE + zqv2_recipe_count()) {
            apply_recipe_index(token - ZQV2_TOKEN_BASE);
        }
    }
}
