#include "x100f_p1_active50_native.h"
#include "x100f_active50_resident_core.h"
#include "x100f_p2_filmsim.h"
#include "x100f_v2_sd_recipes.h"

#include <stddef.h>

extern const uint32_t g_zqp1_ui_desc[10];
extern uint32_t g_zqp2_fn3_fs_rows[];
extern uint32_t g_zqp2_iq_fs_rows[];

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
#define ZQP1_ADDR_ISP_SHADOW      UINT32_C(0x0112F560)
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
    uint8_t  chrome_blue;
    uint8_t  chrome_red;
} zqv2_snapshot_t;

volatile uint8_t g_zqp1_ui_open = 0u;
volatile uint8_t g_zqp1_overlay_active = 0u;
volatile uint8_t g_zqp1_back_pressed = 0u;
volatile uint8_t g_zqv2_user_touched_fs = 0u;

static uint8_t g_zqv2_sd_loaded = 0u;
static uint8_t g_zqv2_isp_loaded = 0u;
static uint8_t g_zqv2_in_hook = 0u;
static uint8_t g_zqv2_previewed = 0u;
static uint32_t g_zqv2_active_idx = 0u;
static uint32_t g_zqv2_focused_idx = 0u;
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

static uint32_t hw_get212(uint32_t prop, uint32_t bank, uint32_t src, uint32_t slot) {
    typedef uint32_t (*fn_t)(uint32_t, uint32_t, uint32_t, uint32_t);
    return ((fn_t)(uintptr_t)ZQP1_ADDR_GET212)(prop, bank, src, slot);
}

static uint32_t hw_set212(uint32_t prop, uint32_t val, uint32_t bank, uint32_t slot) {
    typedef uint32_t (*fn_t)(uint32_t, uint32_t, uint32_t, uint32_t);
    return ((fn_t)(uintptr_t)ZQP1_ADDR_SET212)(prop, val, bank, slot);
}

static void hw_wb_shift_r(int32_t sr) {
    typedef void (*fn_t)(int32_t);
    ((fn_t)(uintptr_t)ZQP1_ADDR_SET_WB_SHIFT_R)(sr);
}

static void hw_wb_shift_b(int32_t sb) {
    typedef void (*fn_t)(int32_t);
    ((fn_t)(uintptr_t)ZQP1_ADDR_SET_WB_SHIFT_B)(sb);
}

static __attribute__((noinline)) void hw_isp_refresh(void) {
    typedef void (*fn_u32)(uint32_t);
    typedef void (*fn_u32_u32)(uint32_t, uint32_t);
    const volatile uint8_t *s = (const volatile uint8_t *)(uintptr_t)ZQP1_ADDR_ISP_SHADOW;
    uint32_t mode = (uint32_t)s[0x00];
    uint32_t s3e  = (uint32_t)s[0x3E];
    ((fn_u32)(uintptr_t)ZQP1_ADDR_PUSH_DR)(mode);
    ((fn_u32)(uintptr_t)ZQP1_ADDR_PUSH_FILMSIM)(mode);
    ((fn_u32)(uintptr_t)ZQP1_ADDR_PUSH_WB)(mode);
    ((fn_u32)(uintptr_t)ZQP1_ADDR_PUSH_KELVIN)(mode);
    ((fn_u32_u32)(uintptr_t)ZQP1_ADDR_PUSH_WBFINE)(mode, s3e);
    ((fn_u32)(uintptr_t)ZQP1_ADDR_PUSH_COLOR)(mode);
    ((fn_u32)(uintptr_t)ZQP1_ADDR_PUSH_GRAIN)(mode);
    ((fn_u32)(uintptr_t)ZQP1_ADDR_PUSH_SHARP)(mode);
    ((fn_u32)(uintptr_t)ZQP1_ADDR_PUSH_HIGHLIGHT)(mode);
    ((fn_u32)(uintptr_t)ZQP1_ADDR_PUSH_SHADOW)(mode);
    ((fn_u32)(uintptr_t)ZQP1_ADDR_PUSH_NR)(mode);
}

static __attribute__((noinline)) void hw_push_filmsim_only(void) {
    typedef void (*fn_u32)(uint32_t);
    const volatile uint8_t *s = (const volatile uint8_t *)(uintptr_t)ZQP1_ADDR_ISP_SHADOW;
    uint32_t mode = (uint32_t)s[0x00];
    ((fn_u32)(uintptr_t)ZQP1_ADDR_PUSH_FILMSIM)(mode);
}

static uint32_t hw_rec_setparam(void) {
    typedef uint32_t (*fn_t)(void);
    return ((fn_t)(uintptr_t)ZQP1_ADDR_REC_SETPARAM)();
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

static void ensure_ui_sentinel(void) {
    if (g_zqv2_ui_rows[0] == 0u) {
        (void)zqv2_load_from_sd(NULL); /* pure RAM: initializes safe placeholder + 0x7FFFFFFE sentinel */
    }
}

static void ensure_isp_loaded(void) {
    uint32_t n;
    uint32_t i;
    if (g_zqv2_isp_loaded) return;
    g_zqv2_isp_loaded = 1u;
    n = zqv2_load_sd_filmsims(hw_sd_read, zqp2_load_isp_blob);
    for (i = 0u; i < n && i < ZQV2_SD_FS_MAX; i++) {
        uint32_t row = 14u + i;
        uint32_t tok = ZQV2_FS_SD1 + i;
        g_zqp2_fn3_fs_rows[row * 2u]      = tok;
        g_zqp2_fn3_fs_rows[row * 2u + 1u] = 0u;
        g_zqp2_iq_fs_rows[row * 2u]       = tok;
        g_zqp2_iq_fs_rows[row * 2u + 1u]  = 0u;
    }
    g_zqp2_fn3_fs_rows[(14u + n) * 2u]      = 0x7FFFFFFEu;
    g_zqp2_fn3_fs_rows[(14u + n) * 2u + 1u] = 0u;
    g_zqp2_iq_fs_rows[(14u + n) * 2u]       = 0x7FFFFFFEu;
    g_zqp2_iq_fs_rows[(14u + n) * 2u + 1u]  = 0u;
}

static void ensure_sd_loaded(void) {
    ensure_isp_loaded();
    if (g_zqv2_sd_loaded) return;
    g_zqv2_sd_loaded = 1u;
    (void)zqv2_load_from_sd(hw_sd_read);
}

/* Exact X100F 2.12 storage tables (matching x100f_recipe_projection.c) */
static const uint8_t zqv2_color_storage[9] = { 10u, 9u, 7u, 8u, 0u, 6u, 5u, 4u, 3u };
static const uint8_t zqv2_wb_source[9]     = {  0u, 5u, 6u, 7u, 8u, 9u, 10u, 11u, 4u };

static void capture_snapshot(zqv2_snapshot_t *s) {
    uint32_t wb = hw_get212(0x1AEu, 0u, 0u, 7u);
    uint32_t src = (wb < 9u) ? (uint32_t)zqv2_wb_source[wb] : 0u;
    s->custom_sim  = g_zqp2_custom_sim;
    s->chrome_blue = g_zqp2_chrome_blue;
    s->chrome_red  = g_zqp2_chrome_red;
    s->film_sim   = hw_get212(0x1D6u, 0u, 0u, 7u);
    s->wb_mode    = wb;
    s->kelvin     = hw_get212(0x1AFu, 0u, 0u, 7u);
    s->wb_r       = hw_get212(0x1F3u + src, 0u, 0u, 7u);
    s->wb_b       = hw_get212(0x200u + src, 0u, 0u, 7u);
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
    uint32_t wb = (s->wb_mode < 9u) ? s->wb_mode : 0u;
    uint32_t src = (uint32_t)zqv2_wb_source[wb];
    uint8_t prev = g_zqp2_custom_sim;
    uint8_t prev_cb = g_zqp2_chrome_blue;
    uint8_t prev_cr = g_zqp2_chrome_red;
    g_zqp2_custom_sim = s->custom_sim;
    g_zqp2_chrome_blue = s->chrome_blue;
    g_zqp2_chrome_red = s->chrome_red;
    if (g_zqp2_custom_sim != prev || g_zqp2_chrome_blue != prev_cb || g_zqp2_chrome_red != prev_cr) {
        g_zqp2_lv_dirty = 1u;
    }

    if (s->film_sim >= 7u && s->film_sim <= 10u) (void)hw_set212(0x1D8u, s->film_sim, 0u, 7u);
    if (s->film_sim >= 14u && s->film_sim <= 17u) (void)hw_set212(0x1D7u, s->film_sim, 0u, 7u);
    (void)hw_set212(0x1D6u, s->film_sim, 0u, 7u);
    (void)hw_set212(0x1AEu, wb, 0u, 7u);
    (void)hw_set212(0x1AFu, s->kelvin, 0u, 7u);
    (void)hw_set212(0x1F3u + src, s->wb_r, 0u, 7u);
    (void)hw_set212(0x200u + src, s->wb_b, 0u, 7u);
    (void)hw_set212(0x1EFu, s->highlight, 0u, 7u);
    (void)hw_set212(0x1F0u, s->shadow, 0u, 7u);
    (void)hw_set212(0x1EDu, s->color, 0u, 7u);
    (void)hw_set212(0x1EEu, s->sharpness, 0u, 7u);
    (void)hw_set212(0x1B0u, s->nr, 0u, 7u);
    (void)hw_set212(0x1E2u, s->dr_mode, 0u, 7u);
    (void)hw_set212(0x02Au, s->grain, 0u, 7u);
    hw_isp_refresh();
    hw_wb_shift_r(9 - (int32_t)s->wb_r);
    hw_wb_shift_b(9 - (int32_t)s->wb_b);
    (void)hw_rec_setparam();
}

static void apply_recipe_index(uint32_t idx, uint32_t send_ipc) {
    const zqv2_recipe_t *r = zqv2_get_recipe(idx);
    if (!r || !r->valid) return;

    uint8_t prev_custom = g_zqp2_custom_sim;
    uint8_t prev_cb = g_zqp2_chrome_blue;
    uint8_t prev_cr = g_zqp2_chrome_red;
    uint32_t wb = (r->wb_mode < 9u) ? (uint32_t)r->wb_mode : 0u;
    uint32_t src = (uint32_t)zqv2_wb_source[wb];
    uint32_t is_color_fs = 1u;

    if (r->film_sim >= ZQV2_FS_CLASSIC_NEG && r->film_sim <= ZQV2_FS_SD5) {
        uint8_t sid = (uint8_t)((r->film_sim - ZQV2_FS_CLASSIC_NEG) + 1u);
        if (sid <= ZQP2_BUILTIN_SIM_COUNT ||
            sid < (uint8_t)(ZQP2_SIM_SD_FIRST + g_zqp2_sd_sim_count)) {
            g_zqp2_custom_sim = sid;
        } else {
            g_zqp2_custom_sim = 0u; /* SD slot not loaded -> safe PROVIA fallback */
        }
        (void)hw_set212(0x1D6u, 0u, 0u, 7u); /* PROVIA stock base */
    } else {
        g_zqp2_custom_sim = 0u;
        if (r->film_sim >= 7u && r->film_sim <= 10u) {
            (void)hw_set212(0x1D8u, (uint32_t)r->film_sim, 0u, 7u);
            is_color_fs = 0u;
        } else if (r->film_sim >= 14u && r->film_sim <= 17u) {
            (void)hw_set212(0x1D7u, (uint32_t)r->film_sim, 0u, 7u);
            is_color_fs = 0u;
        } else if (r->film_sim == ZQV2_FS_SEPIA) {
            is_color_fs = 0u;
        }
        (void)hw_set212(0x1D6u, (uint32_t)r->film_sim, 0u, 7u);
    }
    g_zqp2_chrome_blue = is_color_fs ? r->chrome_blue : 0u;
    g_zqp2_chrome_red  = is_color_fs ? r->chrome_red  : 0u;
    if (g_zqp2_custom_sim != prev_custom || g_zqp2_chrome_blue != prev_cb || g_zqp2_chrome_red != prev_cr) {
        g_zqp2_lv_dirty = 1u;
    }

    (void)hw_set212(0x1AEu, wb, 0u, 7u);
    if (wb == 8u) {
        (void)hw_set212(0x1AFu, kelvin_to_index(r->kelvin), 0u, 7u);
    }
    (void)hw_set212(0x1F3u + src, (uint32_t)(9 - (int32_t)r->wb_r), 0u, 7u);
    (void)hw_set212(0x200u + src, (uint32_t)(9 - (int32_t)r->wb_b), 0u, 7u);
    (void)hw_set212(0x1EFu, (uint32_t)(4 - (int32_t)r->highlight), 0u, 7u);
    (void)hw_set212(0x1F0u, (uint32_t)(4 - (int32_t)r->shadow), 0u, 7u);
    if (is_color_fs) {
        (void)hw_set212(0x1EDu, (uint32_t)zqv2_color_storage[(int32_t)r->color + 4], 0u, 7u);
    }
    (void)hw_set212(0x1EEu, (uint32_t)(4 - (int32_t)r->sharpness), 0u, 7u);
    (void)hw_set212(0x1B0u, (uint32_t)((int32_t)r->nr + 4), 0u, 7u);
    (void)hw_set212(0x1E2u, (uint32_t)r->dr_mode, 0u, 7u);
    (void)hw_set212(0x02Au, (uint32_t)(2u - (uint32_t)r->grain), 0u, 7u);

    hw_isp_refresh();
    hw_wb_shift_r((int32_t)r->wb_r);
    hw_wb_shift_b((int32_t)r->wb_b);
    if (send_ipc) {
        (void)hw_rec_setparam();
    }
    g_zqv2_active_idx = idx;
    g_zqv2_user_touched_fs = 1u;
    g_zqp1_overlay_active = 1u;
}

/* ==================== Hook Callbacks (ABI-identical to v5 trampolines) ==================== */

uint32_t zqp1_hook_availability(uint32_t lr, uint32_t prop_id, uint32_t token) {
    (void)lr;
    if (g_zqv2_in_hook) return ZQP1_PASSTHROUGH_U32;
    if (prop_id == ZQP2_PROP_FILMSIM &&
        token >= ZQV2_FS_CLASSIC_NEG && token <= ZQV2_FS_SD5) {
        g_zqv2_in_hook = 1u;
        ensure_isp_loaded();
        g_zqv2_in_hook = 0u;
        if (token <= ZQV2_FS_REALA_ACE) return 0u;
        return ((token - ZQV2_FS_SD1) < (uint32_t)g_zqp2_sd_sim_count) ? 0u : 2u;
    }
    if (prop_id == ZQR_PROP_IQ_MENU && token == 0x01F0u) {
        ensure_ui_sentinel();
        return 0u; /* 0 = selectable */
    }
    if (prop_id == ZQR_PROP_RECIPE_LIB) {
        ensure_ui_sentinel();
        if (token == ZQV2_TOKEN_EMPTY) return 0u;
        if (token >= ZQV2_TOKEN_BASE && token < ZQV2_TOKEN_BASE + zqv2_recipe_count()) {
            return 0u;
        }
        return 2u; /* 2 = grayed out */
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
    (void)arg0; (void)arg1;
    if (g_zqv2_in_hook) return ZQP1_PASSTHROUGH_U32;
    if (prop_id == ZQP2_PROP_FILMSIM) {
        g_zqv2_in_hook = 1u;
        ensure_isp_loaded();
        g_zqv2_in_hook = 0u;
        if (g_zqp2_custom_sim >= ZQP2_SIM_CLASSIC_NEG &&
            g_zqp2_custom_sim <= ZQP2_SIM_SD_LAST &&
            (req_id == ZQP2_REQ_FN3_FILMSIM || req_id == ZQR_REQ_IQ_MENU)) {
            return ZQV2_FS_CLASSIC_NEG + (uint32_t)(g_zqp2_custom_sim - 1u);
        }
        return ZQP1_PASSTHROUGH_U32;
    }
    if (prop_id != ZQR_PROP_RECIPE_LIB) return ZQP1_PASSTHROUGH_U32;
    if (lr == ZQR_LR_BADGE_TOKEN) return 0xFFFFFFFFu;
    ensure_ui_sentinel();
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
    if (g_zqv2_in_hook) return 0u;

    /* 0a) Entering I.Q. -> [3] FILM SIMULATION or [17] RECIPE LIBRARY (cmd==22) */
    if (cmd == 22u && prop_id == ZQR_PROP_IQ_MENU && lr == ZQR_LR_SUBMENU_NOTIFY) {
        uint32_t active = hw_read_active_desc();
        if (active == ZQP2_DESC_IQ_FILMSIM) {
            uint32_t raw_fs = hw_get212(ZQP2_PROP_FILMSIM, 0u, 0u, 7u);
            g_zqp2_fs_saved_sim = g_zqp2_custom_sim;
            g_zqp2_fs_saved_raw = (raw_fs <= 255u) ? (uint8_t)raw_fs : 0u;
            g_zqp2_fs_iq_open = 1u;
            return 0u;
        }
        if (active != (uint32_t)(uintptr_t)g_zqp1_ui_desc) {
            return 0u; /* Other stock I.Q. submenu: 100% passthrough */
        }
        g_zqv2_in_hook = 1u;
        ensure_sd_loaded();
        g_zqp1_ui_open = 1u;
        g_zqp1_back_pressed = 0u;
        g_zqv2_previewed = 0u;
        g_zqv2_focused_idx = g_zqv2_active_idx;
        capture_snapshot(&g_zqv2_saved);
        g_zqv2_in_hook = 0u;
        return 1u;
    }

    /* 0b) Exiting Fn3 or I.Q. -> [3] FILM SIMULATION */
    if (prop_id == ZQP2_PROP_FILMSIM && g_zqp2_fs_iq_open &&
        ((lr == ZQR_LR_SUBMENU_NOTIFY && cmd == 23u) || lr == ZQR_LR_CLOSE_NOTIFY)) {
        g_zqp2_fs_iq_open = 0u;
        if (reason != ZQR_CLOSE_OK_A && reason != ZQR_CLOSE_OK_B) {
            if (g_zqp2_custom_sim != g_zqp2_fs_saved_sim) {
                uint8_t want_raw = (g_zqp2_fs_saved_sim != ZQP2_SIM_NONE)
                                       ? 0u
                                       : g_zqp2_fs_saved_raw;
                g_zqp2_custom_sim = g_zqp2_fs_saved_sim;
                g_zqp2_lv_dirty = 1u;
                g_zqv2_in_hook = 1u;
                (void)hw_set212(ZQP2_PROP_FILMSIM, (uint32_t)want_raw, 0u, 7u);
                hw_push_filmsim_only();
                g_zqv2_in_hook = 0u;
            }
        }
        return 0u;
    }

    if (!g_zqp1_ui_open) return 0u;
    if (prop_id != ZQR_PROP_RECIPE_LIB || req_id != ZQR_REQ_IQ_MENU) return 0u;

    g_zqv2_in_hook = 1u;
    if (lr == ZQR_LR_NAV_NOTIFY) {
        uint32_t idx = hw_read_focused_index();
        if (idx < zqv2_recipe_count()) {
            g_zqv2_focused_idx = idx;
            g_zqv2_previewed = 1u;
            apply_recipe_index(idx, 1u);
        }
        g_zqv2_in_hook = 0u;
        return 1u;
    }
    if ((lr == ZQR_LR_SUBMENU_NOTIFY && cmd == 23u) || lr == ZQR_LR_CLOSE_NOTIFY) {
        uint32_t eff_reason = g_zqp1_back_pressed ? ZQR_CLOSE_BACK_A : reason;
        uint32_t idx = g_zqv2_focused_idx;
        g_zqp1_ui_open = 0u;
        g_zqp1_back_pressed = 0u;
        if (eff_reason != ZQR_CLOSE_OK_A && eff_reason != ZQR_CLOSE_OK_B) {
            if (g_zqv2_previewed) {
                restore_snapshot(&g_zqv2_saved);
            }
        } else if (idx < zqv2_recipe_count()) {
            apply_recipe_index(idx, g_zqv2_previewed ? 0u : 1u);
        }
        g_zqv2_previewed = 0u;
        g_zqv2_in_hook = 0u;
        return 1u;
    }

    g_zqv2_in_hook = 0u;
    return 0u;
}

uint32_t zqp1_hook_filmsim_apply(uint32_t token) {
    uint8_t prev = g_zqp2_custom_sim;
    if (g_zqv2_in_hook) return 0u;
    g_zqv2_user_touched_fs = 1u;
    if (token >= ZQV2_FS_CLASSIC_NEG && token <= ZQV2_FS_SD5) {
        uint8_t next_sim = (uint8_t)((token - ZQV2_FS_CLASSIC_NEG) + 1u);
        g_zqv2_in_hook = 1u;
        ensure_isp_loaded();
        if (next_sim > ZQP2_BUILTIN_SIM_COUNT &&
            next_sim >= (uint8_t)(ZQP2_SIM_SD_FIRST + g_zqp2_sd_sim_count)) {
            g_zqv2_in_hook = 0u;
            return 0u;
        }
        if (next_sim != prev || g_zqp2_chrome_blue || g_zqp2_chrome_red) g_zqp2_lv_dirty = 1u;
        g_zqp2_custom_sim = next_sim;
        g_zqp2_chrome_blue = 0u;
        g_zqp2_chrome_red = 0u;
        (void)hw_set212(ZQP2_PROP_FILMSIM, 0u, 0u, 7u);
        hw_push_filmsim_only();
        g_zqv2_in_hook = 0u;
        return 1u; /* skip stock */
    }
    if (prev != 0u || g_zqp2_chrome_blue || g_zqp2_chrome_red) {
        g_zqp2_custom_sim = 0u;
        g_zqp2_chrome_blue = 0u;
        g_zqp2_chrome_red = 0u;
        g_zqp2_lv_dirty = 1u;
    }
    return 0u; /* passthrough to stock */
}

void zqp1_hook_prop_apply(uint32_t prop_id, uint32_t token) {
    if (g_zqv2_in_hook || !g_zqp1_ui_open) return;
    if (prop_id == ZQR_PROP_RECIPE_LIB) {
        if (token >= ZQV2_TOKEN_BASE && token < ZQV2_TOKEN_BASE + zqv2_recipe_count()) {
            uint32_t idx = token - ZQV2_TOKEN_BASE;
            g_zqv2_focused_idx = idx;
            g_zqv2_in_hook = 1u;
            g_zqv2_previewed = 1u;
            apply_recipe_index(idx, 1u);
            g_zqv2_in_hook = 0u;
        }
    }
}
