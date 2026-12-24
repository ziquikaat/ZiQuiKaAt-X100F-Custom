#include "x100f_p1_active50_native.h"
#include "x100f_active50_resident_core.h"

#if !defined(ZQ_EXTENDED_FORMAT) || ZQ_EXTENDED_FORMAT != 1
#error "P1 Active-50 requires -DZQ_EXTENDED_FORMAT=1 (ZQF2, ZQ_WB_BIAS=9)"
#endif

/* Hardware-verified X100F 2.12 stock symbols (Owner Full bfbdda4c...4358 + P0-C):
 * - 0x00BE2500: GET212(prop, bank=0, src=0, slot)  -> working RAM getter
 * - 0x00BB6FFC: SET212(prop, val, bank=0, slot=7)  -> working RAM setter (0 NVRAM, 0 C1-C7)
 * - 0x014B8AC0: stock full 11-parameter ISP shadow push -> 0x0112F560 (0 NVRAM, 0 C1-C7)
 * - 0x00C161D8: stock full ISP shadow commit/recalc (0x42 forces WB/WBShift recalc)
 * - 0x01462440: stock rec_setparam() -> copies 0x0112F560 (0x524 B) to 0x019E84FC and
 *               sends IPC msg 0x020D to Task 3 (Live View ISP engine; 0 NVRAM, 0 C1-C7)
 * - 0x01114EC8: menu controller focused row index ([0x01114EC0 + 0x08])
 * - 0x0005BACC: TTBR0 shadow (P0-C measured 0x00108000)
 * - 0x0007F4F4: L2 coarse page-table bump count (P0-C measured 18 < 480)
 * - 0x00108004: L1 section entry for 0x00100000..0x001FFFFF (P0-C measured 0x00114C06)
 */

#define ZQP1_ADDR_GET212          UINT32_C(0x00BE2500)
#define ZQP1_ADDR_SET212          UINT32_C(0x00BB6FFC)
/* 11 BFS-audited pure Bank0->ISP-shadow pushers (0 NVRAM, 0 Bank0 reload, 0 C1-C7):
 * Extracted from 0x014B8AD0..0x014B8B2C, intentionally omitting 0x00C161D8 and
 * 0x014B8B3C which contain hidden 0x00B51098->0x00BB650C NVRAM reload paths. */
#define ZQP1_ADDR_PUSH_DR         UINT32_C(0x00C15538) /* 0x1E2 */
#define ZQP1_ADDR_PUSH_FILMSIM    UINT32_C(0x00C15458) /* 0x1D6 */
#define ZQP1_ADDR_PUSH_WB         UINT32_C(0x00C150E0) /* 0x1AE */
#define ZQP1_ADDR_PUSH_KELVIN     UINT32_C(0x00C0BBBC) /* 0x1AF */
#define ZQP1_ADDR_PUSH_WBFINE     UINT32_C(0x00C151C0) /* 0x1F1 */
#define ZQP1_ADDR_PUSH_COLOR      UINT32_C(0x00C15608) /* 0x1ED */
#define ZQP1_ADDR_PUSH_GRAIN      UINT32_C(0x00C0C2C8) /* 0x02A */
#define ZQP1_ADDR_PUSH_SHARP      UINT32_C(0x00C153C0) /* 0x1EE */
#define ZQP1_ADDR_PUSH_HIGHLIGHT  UINT32_C(0x00C15A34) /* 0x1EF */
#define ZQP1_ADDR_PUSH_SHADOW     UINT32_C(0x00C15ACC) /* 0x1F0 */
#define ZQP1_ADDR_PUSH_NR         UINT32_C(0x00C1599C) /* 0x1B0 */
#define ZQP1_ADDR_SET_WB_SHIFT_R  UINT32_C(0x00BF2E44)
#define ZQP1_ADDR_SET_WB_SHIFT_B  UINT32_C(0x00BF2ED8)
#define ZQP1_ADDR_REC_SETPARAM    UINT32_C(0x01462440)
#define ZQP1_ADDR_GET_TASK_ID     UINT32_C(0x00CCA5A8)
#define ZQP1_ADDR_GET_STRING_RAW  UINT32_C(0x025DAB10)
#define ZQP1_ADDR_SD_RW_FILE      UINT32_C(0x014D5D18)
#define ZQP1_ADDR_ISP_SHADOW      UINT32_C(0x0112F560)
#define ZQP1_ADDR_OSD_FILMSIM     UINT32_C(0x019D268C)
#define ZQP1_ADDR_REC_ERR_VAR     UINT32_C(0x011ACE20) /* 0x0119D998 + 0xF488 */
#define ZQP1_ADDR_FOCUSED_INDEX   UINT32_C(0x01114EC8)
#define ZQP1_ADDR_TTBR0_VAR       UINT32_C(0x0005BACC)
#define ZQP1_ADDR_L2_COUNT        UINT32_C(0x0007F4F4)
#define ZQP1_ADDR_L1_SEC1         UINT32_C(0x00108004)
#define ZQP1_EXPECT_TTBR0         UINT32_C(0x00108000)
#define ZQP1_EXPECT_L1_SEC1       UINT32_C(0x00114C06)
#define ZQP1_L2_CAP_SLOTS         UINT32_C(480)

#define ZQP1_WRITABLE_WB_MODES    9u
#define ZQP1_DBG_RING_CAP         19u

static const uint8_t zqp1_wb_source[ZQ_STOCK_WB_MODES] = {
    0u, 5u, 6u, 7u, 8u, 9u, 10u, 11u, 4u, 1u, 2u, 3u
};

static const uint16_t zqp1_kelvin_points[31] = {
    10000u, 9100u, 8300u, 7700u, 7100u, 6700u, 6300u, 5900u,
     5600u, 5300u, 5000u, 4800u, 4500u, 4300u, 4200u, 4000u,
     3800u, 3700u, 3600u, 3400u, 3300u, 3200u, 3100u, 3000u,
     2950u, 2850u, 2800u, 2700u, 2650u, 2550u, 2500u
};

typedef struct {
    uint32_t tag;
    uint32_t lr;
    uint32_t a0;
    uint32_t a1;
} zqp1_dbg_entry;

typedef struct {
    uint8_t magic[8];
    uint32_t open_cnt;
    uint32_t nav_cnt;
    uint32_t ok_cnt;
    uint32_t back_cnt;
    uint32_t err_cnt;
    uint32_t lookup_hit;
    uint32_t avail_hit;
    uint32_t curtok_hit;
    uint32_t hook8_hit;
    uint32_t refresh_cnt;
    uint32_t last_idx;
    uint32_t last_apply_rc;
    uint32_t last_rec_ret;
    uint32_t last_f488;
    uint32_t hook6_task;
    uint32_t hook8_task;
    uint32_t ring_total;
    uint32_t lv_before[4];
    uint32_t lv_after[4];
    uint32_t bank0_snap[4];
    uint32_t stock_str_ptr;
    uint8_t stock_str[24];
    uint8_t our_str[24];
    zqp1_dbg_entry ring[ZQP1_DBG_RING_CAP];
    uint8_t path[24];
    uint8_t end_magic[8];
} zqp1_dbg_log;

typedef char zqp1_dbg_size_check[(sizeof(zqp1_dbg_log) == 512u) ? 1 : -1];

typedef struct {
    zqr_resident res;
    uint8_t initialized;
    uint8_t in_hook;
    uint8_t dbg_dumped;
    uint8_t reserved;
    uint32_t open_count;
    uint32_t nav_count;
    uint32_t ok_count;
    uint32_t back_count;
    uint32_t err_count;
    zqp1_dbg_log dbg;
} zqp1_runtime;

static zqp1_runtime g_rt;
volatile uint8_t g_zqp1_ui_open = 0u;
volatile uint8_t g_zqp1_overlay_active = 0u;

static void dbg_push(uint32_t tag, uint32_t lr, uint32_t a0, uint32_t a1) {
    uint32_t slot = g_rt.dbg.ring_total % ZQP1_DBG_RING_CAP;
    g_rt.dbg.ring[slot].tag = tag;
    g_rt.dbg.ring[slot].lr = lr;
    g_rt.dbg.ring[slot].a0 = a0;
    g_rt.dbg.ring[slot].a1 = a1;
    g_rt.dbg.ring_total++;
}

#ifdef ZQP1_HOST_TEST
static zqp1_host_ops g_host_ops;

static uint32_t hw_get212(uint32_t prop, uint32_t bank, uint32_t src, uint32_t slot) {
    return g_host_ops.get212(prop, bank, src, slot);
}
static uint32_t hw_set212(uint32_t prop, uint32_t val, uint32_t bank, uint32_t slot) {
    return g_host_ops.set212(prop, val, bank, slot);
}
static void hw_isp_refresh(void) {
    g_host_ops.isp_refresh();
}
static void hw_wb_shift_r(int32_t sr) {
    if (g_host_ops.wb_shift_r) g_host_ops.wb_shift_r(sr);
}
static void hw_wb_shift_b(int32_t sb) {
    if (g_host_ops.wb_shift_b) g_host_ops.wb_shift_b(sb);
}
static uint32_t hw_rec_setparam(void) {
    if (g_host_ops.rec_setparam) g_host_ops.rec_setparam();
    return 0u;
}
static uint32_t hw_get_task_id(void) { return 1u; }
static uint32_t hw_read_rec_err(void) { return 0u; }
static void hw_snap_lv(uint32_t out[4]) {
    out[0] = 0u; out[1] = 0u; out[2] = 0u; out[3] = 0u;
}
static uint32_t hw_snap_bank0(void) { return 0u; }
static void hw_dump_dbg(void) {}
static uint32_t hw_read_focused_index(void) {
    return g_host_ops.read_focused_index();
}
static int hw_invariants_ok(void) {
    return g_host_ops.hw_invariants_ok();
}
static uint32_t hw_desc_handle(void) {
    return g_host_ops.desc_handle;
}
#else
typedef uint32_t (*fn_get212)(uint32_t, uint32_t, uint32_t, uint32_t);
typedef uint32_t (*fn_set212)(uint32_t, uint32_t, uint32_t, uint32_t);
typedef void (*fn_isp_u32)(uint32_t);
typedef void (*fn_isp_u32_u32)(uint32_t, uint32_t);
typedef void (*fn_wb_shift)(int32_t);
typedef uint32_t (*fn_rec_setparam)(void);
typedef uint32_t (*fn_get_task_id)(void);
typedef const uint8_t *(*fn_get_string_raw)(uint32_t, uint32_t);
typedef uint32_t (*fn_sd_rw_file)(const void *, uint32_t, void *, uint32_t);

static uint32_t hw_get212(uint32_t prop, uint32_t bank, uint32_t src, uint32_t slot) {
    return ((fn_get212)(uintptr_t)ZQP1_ADDR_GET212)(prop, bank, src, slot);
}
static uint32_t hw_set212(uint32_t prop, uint32_t val, uint32_t bank, uint32_t slot) {
    return ((fn_set212)(uintptr_t)ZQP1_ADDR_SET212)(prop, val, bank, slot);
}
static __attribute__((noinline)) void hw_isp_refresh(void) {
    const volatile uint8_t *s = (const volatile uint8_t *)(uintptr_t)ZQP1_ADDR_ISP_SHADOW;
    uint32_t mode = (uint32_t)s[0x00];
    uint32_t s3e  = (uint32_t)s[0x3E];
    ((fn_isp_u32)(uintptr_t)ZQP1_ADDR_PUSH_DR)(mode);
    ((fn_isp_u32)(uintptr_t)ZQP1_ADDR_PUSH_FILMSIM)(mode);
    ((fn_isp_u32)(uintptr_t)ZQP1_ADDR_PUSH_WB)(mode);
    ((fn_isp_u32)(uintptr_t)ZQP1_ADDR_PUSH_KELVIN)(mode);
    ((fn_isp_u32_u32)(uintptr_t)ZQP1_ADDR_PUSH_WBFINE)(mode, s3e);
    ((fn_isp_u32)(uintptr_t)ZQP1_ADDR_PUSH_COLOR)(mode);
    ((fn_isp_u32)(uintptr_t)ZQP1_ADDR_PUSH_GRAIN)(mode);
    ((fn_isp_u32)(uintptr_t)ZQP1_ADDR_PUSH_SHARP)(mode);
    ((fn_isp_u32)(uintptr_t)ZQP1_ADDR_PUSH_HIGHLIGHT)(mode);
    ((fn_isp_u32)(uintptr_t)ZQP1_ADDR_PUSH_SHADOW)(mode);
    ((fn_isp_u32)(uintptr_t)ZQP1_ADDR_PUSH_NR)(mode);
}
static void hw_wb_shift_r(int32_t sr) {
    ((fn_wb_shift)(uintptr_t)ZQP1_ADDR_SET_WB_SHIFT_R)(sr);
}
static void hw_wb_shift_b(int32_t sb) {
    ((fn_wb_shift)(uintptr_t)ZQP1_ADDR_SET_WB_SHIFT_B)(sb);
}
static uint32_t hw_rec_setparam(void) {
    return ((fn_rec_setparam)(uintptr_t)ZQP1_ADDR_REC_SETPARAM)();
}
static uint32_t hw_get_task_id(void) {
    return ((fn_get_task_id)(uintptr_t)ZQP1_ADDR_GET_TASK_ID)();
}
static uint32_t hw_read_rec_err(void) {
    return *(const volatile uint32_t *)(uintptr_t)ZQP1_ADDR_REC_ERR_VAR;
}
static void hw_snap_lv(uint32_t out[4]) {
    const volatile uint8_t *s = (const volatile uint8_t *)(uintptr_t)ZQP1_ADDR_ISP_SHADOW;
    out[0] = (uint32_t)s[0x00] | ((uint32_t)s[0x48] << 8) |
             ((uint32_t)s[0x57] << 16) | ((uint32_t)s[0x74] << 24);
    out[1] = (uint32_t)s[0x75] | ((uint32_t)s[0x58] << 8) |
             ((uint32_t)s[0x59] << 16) | ((uint32_t)s[0x5A] << 24);
    out[2] = *(const volatile uint32_t *)(uintptr_t)ZQP1_ADDR_OSD_FILMSIM;
    out[3] = *(const volatile uint32_t *)(uintptr_t)ZQP1_ADDR_FOCUSED_INDEX;
}
static uint32_t hw_snap_bank0(void) {
    uint32_t fs = hw_get212(0x1D6u, 0u, 0u, 7u) & 0xFFFFu;
    uint32_t wb = hw_get212(0x1AEu, 0u, 0u, 7u) & 0xFFu;
    uint32_t raw = *(const volatile uint8_t *)(uintptr_t)UINT32_C(0x01122F4E);
    return (raw << 24) | (wb << 16) | fs;
}
static void hw_dump_dbg(void) {
    static const uint8_t k_magic[8] = {'Z','Q','P','1','D','9',0,0};
    static const uint8_t k_end[8]   = {'E','N','D','_','D','9',0,0};
    static const uint8_t k_path[15] = {
        'A',':','\\','Z','Q','P','1','D','B','G','.','B','I','N',0
    };
    const uint8_t *sp;
    const uint8_t *op = (const uint8_t *)g_zqp1_utf16_ptrs[0];
    uint32_t i;
    for (i = 0u; i < 8u; i++) {
        g_rt.dbg.magic[i] = k_magic[i];
        g_rt.dbg.end_magic[i] = k_end[i];
    }
    for (i = 0u; i < 15u; i++) g_rt.dbg.path[i] = k_path[i];
    for (; i < 24u; i++) g_rt.dbg.path[i] = 0u;
    g_rt.dbg.open_cnt = g_rt.open_count;
    g_rt.dbg.nav_cnt = g_rt.nav_count;
    g_rt.dbg.ok_cnt = g_rt.ok_count;
    g_rt.dbg.back_cnt = g_rt.back_count;
    g_rt.dbg.err_cnt = g_rt.err_count;
    g_rt.dbg.bank0_snap[3] = hw_snap_bank0();
    sp = ((fn_get_string_raw)(uintptr_t)ZQP1_ADDR_GET_STRING_RAW)(0x0475u, 0u);
    g_rt.dbg.stock_str_ptr = (uint32_t)(uintptr_t)sp;
    for (i = 0u; i < 24u; i++) {
        g_rt.dbg.stock_str[i] = sp ? sp[i] : 0u;
        g_rt.dbg.our_str[i] = op ? op[i] : 0u;
    }
    (void)((fn_sd_rw_file)(uintptr_t)ZQP1_ADDR_SD_RW_FILE)(
        g_rt.dbg.path, 1u, &g_rt.dbg, (uint32_t)sizeof(g_rt.dbg)
    );
}
static uint32_t hw_read_focused_index(void) {
    return *(const volatile uint32_t *)(uintptr_t)ZQP1_ADDR_FOCUSED_INDEX;
}
static __attribute__((noinline)) int hw_invariants_ok(void) {
    uint32_t ttbr0 = *(const volatile uint32_t *)(uintptr_t)ZQP1_ADDR_TTBR0_VAR;
    uint32_t l2cnt = *(const volatile uint32_t *)(uintptr_t)ZQP1_ADDR_L2_COUNT;
    uint32_t l1sec = *(const volatile uint32_t *)(uintptr_t)ZQP1_ADDR_L1_SEC1;
    return (ttbr0 == ZQP1_EXPECT_TTBR0 &&
            l2cnt < ZQP1_L2_CAP_SLOTS &&
            l1sec == ZQP1_EXPECT_L1_SEC1)
               ? 1
               : 0;
}
static uint32_t hw_desc_handle(void) {
    return (uint32_t)(uintptr_t)&g_zqp1_menu_desc[0];
}
#endif

static void rt_zero(void *dst, size_t n) {
    uint8_t *p = (uint8_t *)dst;
    size_t i;
    for (i = 0; i < n; i++) p[i] = 0u;
}

static int rt_eq(const void *a, const void *b, size_t n) {
    const uint8_t *x = (const uint8_t *)a;
    const uint8_t *y = (const uint8_t *)b;
    size_t i;
    for (i = 0; i < n; i++) {
        if (x[i] != y[i]) return 0;
    }
    return 1;
}

static int zqp1_lease_check(void *ctx) {
    (void)ctx;
    return hw_invariants_ok() ? 0 : -1;
}

static int zqp1_pin_check(void *owner, const uint8_t *pack, size_t len, uint32_t epoch) {
    (void)owner;
    if (pack != g_zqp1_pack_bytes || len != (size_t)ZQP1_PACK_SIZE ||
        epoch != ZQP1_BOOT_EPOCH) {
        return -1;
    }
    return hw_invariants_ok() ? 0 : -1;
}

static int get_slot_byte(uint32_t prop, uint32_t slot, uint8_t *out) {
    uint32_t v = hw_get212(prop, 0u, 0u, slot);
    if (v > 255u) return -1;
    *out = (uint8_t)v;
    return 0;
}

/* Exact 32-byte live snapshot of protected scope:
 * - Bytes  0..27: C1-C7 (slots 0..6) FilmSim(0x1D6), WB(0x1AE), DR(0x1E2), Highlight(0x1EF)
 * - Bytes 28..31: Protected Custom WB shift cells (0x1F4, 0x1F5, 0x1F6, 0x201)
 * Any unexpected drift in C1-C7 or Custom WB immediately fails closed. */
static int read_protected_digest(uint8_t out[ZQ_PROTECTED_DIGEST]) {
    uint32_t slot;
    for (slot = 0u; slot < 7u; slot++) {
        if (get_slot_byte(0x1D6u, slot, &out[slot * 4u + 0u]) != 0 ||
            get_slot_byte(0x1AEu, slot, &out[slot * 4u + 1u]) != 0 ||
            get_slot_byte(0x1E2u, slot, &out[slot * 4u + 2u]) != 0 ||
            get_slot_byte(0x1EFu, slot, &out[slot * 4u + 3u]) != 0) {
            return -1;
        }
    }
    if (get_slot_byte(0x1F4u, 7u, &out[28]) != 0 ||
        get_slot_byte(0x1F5u, 7u, &out[29]) != 0 ||
        get_slot_byte(0x1F6u, 7u, &out[30]) != 0 ||
        get_slot_byte(0x201u, 7u, &out[31]) != 0) {
        return -1;
    }
    return 0;
}

static int read_raw_working_once(zqx100f_raw_color *v) {
    uint32_t i;
    if (get_slot_byte(0x1D6u, 7u, &v->film) != 0 ||
        get_slot_byte(0x1D7u, 7u, &v->acros) != 0 ||
        get_slot_byte(0x1D8u, 7u, &v->mono) != 0 ||
        get_slot_byte(0x1AEu, 7u, &v->wb) != 0 ||
        get_slot_byte(0x1E2u, 7u, &v->dr) != 0 ||
        get_slot_byte(0x02Au, 7u, &v->grain) != 0 ||
        get_slot_byte(0x1EFu, 7u, &v->highlight) != 0 ||
        get_slot_byte(0x1F0u, 7u, &v->shadow) != 0 ||
        get_slot_byte(0x1EDu, 7u, &v->color) != 0 ||
        get_slot_byte(0x1EEu, 7u, &v->sharpness) != 0 ||
        get_slot_byte(0x1B0u, 7u, &v->nr) != 0 ||
        get_slot_byte(0x1AFu, 7u, &v->kelvin) != 0) {
        return -1;
    }
    for (i = 0u; i < ZQ_STOCK_WB_MODES; i++) {
        if (get_slot_byte(0x1F3u + i, 7u, &v->wb_pair[i][0]) != 0 ||
            get_slot_byte(0x200u + i, 7u, &v->wb_pair[i][1]) != 0) {
            return -1;
        }
    }
    return 0;
}

static int read_raw_stable(zqx100f_raw_color *out) {
    zqx100f_raw_color a, b;
    if (read_raw_working_once(&a) != 0 ||
        read_raw_working_once(&b) != 0 ||
        !rt_eq(&a, &b, sizeof(a))) {
        return -1;
    }
    *out = a;
    return 0;
}

static int zqp1_color_read(void *ctx, zq_color_state *out) {
    zqx100f_raw_color raw;
    zq_color_state dec;
    uint8_t d0[ZQ_PROTECTED_DIGEST];
    uint8_t d1[ZQ_PROTECTED_DIGEST];
    uint32_t i;
    (void)ctx;

    if (!out || !hw_invariants_ok()) return -1;
    if (read_protected_digest(d0) != 0 ||
        read_raw_stable(&raw) != 0 ||
        read_protected_digest(d1) != 0 ||
        !rt_eq(d0, d1, sizeof(d0))) {
        return -1;
    }
    if (zqx100f_decode_raw(&raw, &dec) != 0) return -1;
    for (i = 0u; i < ZQ_PROTECTED_DIGEST; i++) dec.protected_digest[i] = d0[i];
    dec.protected_verified = 1u;
    if (!zq_color_state_valid(&dec)) return -1;
    *out = dec;
    return 0;
}

static int find_kelvin_raw(uint16_t k) {
    uint32_t i;
    for (i = 0u; i < 31u; i++) {
        if (zqp1_kelvin_points[i] == k) return (int)i;
    }
    return -1;
}

static int set_working_checked(uint32_t prop, uint8_t val) {
    uint32_t ok;
    uint32_t got;
    if (!hw_invariants_ok()) return -1;
    ok = hw_set212(prop, (uint32_t)val, 0u, 7u);
    if (ok != 1u) return -1;
    got = hw_get212(prop, 0u, 0u, 7u);
    return (got == (uint32_t)val) ? 0 : -1;
}

/* Write ONLY changed working Bank0/slot 7 bytes (0 C1-C7, 0 Custom WB, 0 NVRAM).
 * Restores all writable WB shift pairs (modes 0..8) and manual Kelvin so BACK
 * restores 100% bit-exact camera state even after previewing multiple WB modes. */
static int zqp1_color_write(void *ctx, const zq_color_state *goal) {
    zqx100f_raw_color cur;
    zqx100f_intent intent;
    uint8_t d_before[ZQ_PROTECTED_DIGEST];
    uint8_t d_after[ZQ_PROTECTED_DIGEST];
    int k_raw;
    uint32_t i;
    (void)ctx;

    if (!goal || !zq_color_state_valid(goal) || !hw_invariants_ok()) return -1;
    if (read_protected_digest(d_before) != 0 ||
        !rt_eq(d_before, goal->protected_digest, sizeof(d_before))) {
        return -1;
    }
    if (read_raw_stable(&cur) != 0) return -1;
    if (zqx100f_project_fields(goal->fields, &intent) != 0) return -1;
    k_raw = find_kelvin_raw(goal->manual_kelvin);
    if (k_raw < 0) return -1;

    /* 1. Write projected active color properties when changed. */
    for (i = 0u; i < intent.count; i++) {
        uint32_t prop = intent.value[i].property;
        uint8_t want = intent.value[i].storage;
        uint8_t have = 0u;
        if (get_slot_byte(prop, 7u, &have) != 0) return -1;
        if (have != want) {
            if (set_working_checked(prop, want) != 0) return -1;
        }
    }

    /* 2. Keep manual_kelvin (0x1AF) exact even when active WB != Kelvin. */
    if (cur.kelvin != (uint8_t)k_raw) {
        if (set_working_checked(0x1AFu, (uint8_t)k_raw) != 0) return -1;
    }

    /* 3. Keep all writable stock WB shift pairs (modes 0..8, NEVER Custom 9..11) exact. */
    for (i = 0u; i < ZQP1_WRITABLE_WB_MODES; i++) {
        uint32_t src = (uint32_t)zqp1_wb_source[i];
        uint8_t want_r = (uint8_t)(9 - ((int)goal->wb[i][0] - ZQ_WB_BIAS));
        uint8_t want_b = (uint8_t)(9 - ((int)goal->wb[i][1] - ZQ_WB_BIAS));
        if (cur.wb_pair[src][0] != want_r) {
            if (set_working_checked(0x1F3u + src, want_r) != 0) return -1;
        }
        if (cur.wb_pair[src][1] != want_b) {
            if (set_working_checked(0x200u + src, want_b) != 0) return -1;
        }
    }

    /* 4. Re-verify protected C1-C7 and Custom WB scope remained untouched. */
    if (read_protected_digest(d_after) != 0 ||
        !rt_eq(d_before, d_after, sizeof(d_before))) {
        return -1;
    }
    return 0;
}

static int zqp1_refresh_live_view(void *ctx, const zqx100f_intent *intent) {
    uint32_t rec_ret;
    uint32_t i;
    int32_t sr = 0;
    int32_t sb = 0;
    uint16_t prop_r;
    uint16_t prop_b;
    (void)ctx;
    if (!intent || intent->count == 0u || !hw_invariants_ok()) return -1;
    prop_r = (uint16_t)(0x1F3u + (uint32_t)intent->wb_source);
    prop_b = (uint16_t)(0x200u + (uint32_t)intent->wb_source);
    for (i = 0u; i < intent->count; i++) {
        if (intent->value[i].property == prop_r) sr = intent->value[i].internal;
        else if (intent->value[i].property == prop_b) sb = intent->value[i].internal;
    }
    g_rt.dbg.bank0_snap[0] = hw_snap_bank0();
    hw_snap_lv(g_rt.dbg.lv_before);
    hw_isp_refresh();
    g_rt.dbg.bank0_snap[1] = hw_snap_bank0();
    hw_wb_shift_r(sr);
    hw_wb_shift_b(sb);
    rec_ret = hw_rec_setparam();
    g_rt.dbg.bank0_snap[2] = hw_snap_bank0();
    g_rt.dbg.refresh_cnt++;
    g_rt.dbg.last_rec_ret = rec_ret;
    g_rt.dbg.last_f488 = hw_read_rec_err();
    hw_snap_lv(g_rt.dbg.lv_after);
    return hw_invariants_ok() ? 0 : -1;
}

static int ensure_initialized(void) {
    zqr_port port;
    if (g_rt.initialized) {
        return (g_rt.res.state == ZQR_RETIRED) ? -1 : 0;
    }
    if (!hw_invariants_ok()) return -1;

    rt_zero(&port, sizeof(port));
    port.context = &g_rt;
    port.lease_check = zqp1_lease_check;
    port.color.context = &g_rt;
    port.color.read = zqp1_color_read;
    port.color.write = zqp1_color_write;
    port.policy_allow = 0;
    port.refresh_live_view = zqp1_refresh_live_view;
    port.private_desc_handle = hw_desc_handle();

    if (zqr_init(&g_rt.res,
                 g_zqp1_pack_bytes,
                 (size_t)ZQP1_PACK_SIZE,
                 ZQP1_BOOT_EPOCH,
                 &g_rt,
                 zqp1_pin_check,
                 &port) != ZQR_OK) {
        g_rt.err_count++;
        return -1;
    }
    g_rt.initialized = 1u;
    return 0;
}

/* Hook 1 (0x00BEDC2C, LR==0x01477D4C, r0==2):
 * Returns 9 (Film Sim shortcut) to enter stock Fn menu guard 0x01478AD8,
 * or ZQP1_PASSTHROUGH_U32 if retired/unavailable. */
uint32_t zqp1_hook_fn3_slot(void) {
    if (g_rt.in_hook) return ZQP1_PASSTHROUGH_U32;
    g_rt.in_hook = 1u;
    if (ensure_initialized() != 0) {
        g_rt.in_hook = 0u;
        return ZQP1_PASSTHROUGH_U32;
    }
    g_rt.in_hook = 0u;
    return 9u;
}

/* Hook 2 (0x014AD610, LR==0x01478B1C, [0x011A8E84]==2):
 * Runs AFTER stock 0x0147515C mode guard already allowed menu open.
 * Captures verified baseline and opens private 50-Recipe session.
 * Returns 1 to jump to 0x014AD754 (Film Sim req 0x0D), or 0 for stock fallback. */
uint32_t zqp1_hook_fn3_launch(void) {
    int rc;
    if (g_rt.in_hook) return 0u;
    g_rt.in_hook = 1u;
    if (ensure_initialized() != 0) {
        g_rt.in_hook = 0u;
        return 0u;
    }
    /* Defensive recovery if a prior session was interrupted without close notify. */
    if (g_rt.res.state == ZQR_OPEN) {
        g_rt.res.state = ZQR_READY;
        g_rt.res.preview_dirty = 0u;
        g_rt.res.pending_ok = 0u;
        g_zqp1_ui_open = 0u;
    }
    rc = zqr_fn3_open(&g_rt.res);
    if (rc != ZQR_OK) {
        g_zqp1_ui_open = 0u;
        g_rt.err_count++;
        dbg_push(2u, 0u, (uint32_t)rc, g_rt.res.state);
        g_rt.in_hook = 0u;
        return 0u;
    }
    g_zqp1_ui_open = 1u;
    g_rt.open_count++;
    dbg_push(2u, 1u, g_rt.open_count, hw_get_task_id());
    g_rt.in_hook = 0u;
    return 1u;
}

/* Hook 3 (0x00BEC034): returns private 40 B descriptor pointer, or 0 for stock. */
uint32_t zqp1_hook_lookup_desc(uint32_t lr, uint32_t req_id) {
    uint32_t out_desc = 0u;
    int rc;
    if (!g_rt.initialized || g_rt.in_hook || g_rt.res.state != ZQR_OPEN) return 0u;
    g_rt.in_hook = 1u;
    rc = zqr_hook_lookup_desc(&g_rt.res, lr, req_id, &out_desc);
    if (rc == ZQR_HANDLED_SKIP_STOCK) {
        g_rt.dbg.lookup_hit++;
        if (g_rt.dbg.lookup_hit <= 4u) dbg_push(3u, lr, req_id, out_desc);
    }
    g_rt.in_hook = 0u;
    return (rc == ZQR_HANDLED_SKIP_STOCK) ? out_desc : 0u;
}

/* Hook 4 (0x014CA15C): returns availability (0=ok, 2=grayed), or 0xFFFFFFFF for stock. */
uint32_t zqp1_hook_availability(uint32_t lr, uint32_t prop_id, uint32_t token) {
    uint32_t out_avail = 2u;
    int rc;
    if (!g_rt.initialized || g_rt.in_hook || g_rt.res.state != ZQR_OPEN) {
        return ZQP1_PASSTHROUGH_U32;
    }
    g_rt.in_hook = 1u;
    rc = zqr_hook_availability(&g_rt.res, lr, prop_id, token, &out_avail);
    if (rc == ZQR_HANDLED_SKIP_STOCK) g_rt.dbg.avail_hit++;
    g_rt.in_hook = 0u;
    return (rc == ZQR_HANDLED_SKIP_STOCK) ? out_avail : ZQP1_PASSTHROUGH_U32;
}

/* Hook 5 (0x014C8348): returns current token (0x100..0x131), or 0xFFFFFFFF for stock. */
uint32_t zqp1_hook_current_token(
    uint32_t lr,
    uint32_t arg0,
    uint32_t arg1,
    uint32_t req_id,
    uint32_t prop_id
) {
    uint32_t out_tok = 0u;
    int rc;
    if (!g_rt.initialized || g_rt.in_hook || g_rt.res.state != ZQR_OPEN) {
        return ZQP1_PASSTHROUGH_U32;
    }
    g_rt.in_hook = 1u;
    rc = zqr_hook_current_token(&g_rt.res, lr, arg0, arg1, req_id, prop_id, &out_tok);
    if (rc == ZQR_HANDLED_SKIP_STOCK) g_rt.dbg.curtok_hit++;
    g_rt.in_hook = 0u;
    return (rc == ZQR_HANDLED_SKIP_STOCK) ? out_tok : ZQP1_PASSTHROUGH_U32;
}

static int is_recipe_color_prop(uint32_t p) {
    if (p == 0x1D6u || p == 0x1D7u || p == 0x1D8u ||
        p == 0x1AEu || p == 0x1AFu || p == 0x1E2u ||
        p == 0x02Au || p == 0x1EFu || p == 0x1F0u ||
        p == 0x1EDu || p == 0x1EEu || p == 0x1B0u) {
        return 1;
    }
    if ((p >= 0x1F3u && p <= 0x1FBu) || (p >= 0x200u && p <= 0x208u)) {
        return 1;
    }
    return 0;
}

static __attribute__((noinline)) void restamp_active_intent_locked(void) {
    const zqx100f_intent *it = &g_rt.res.last_intent;
    uint32_t i;
    int32_t sr = 0;
    int32_t sb = 0;
    uint16_t prop_r;
    uint16_t prop_b;
    if (it->count == 0u || !hw_invariants_ok()) return;
    prop_r = (uint16_t)(0x1F3u + (uint32_t)it->wb_source);
    prop_b = (uint16_t)(0x200u + (uint32_t)it->wb_source);
    for (i = 0u; i < it->count; i++) {
        (void)hw_set212(it->value[i].property, (uint32_t)it->value[i].storage, 0u, 7u);
        if (it->value[i].property == prop_r) sr = it->value[i].internal;
        else if (it->value[i].property == prop_b) sb = it->value[i].internal;
    }
    hw_isp_refresh();
    hw_wb_shift_r(sr);
    hw_wb_shift_b(sb);
    if (hw_get_task_id() == 1u) {
        (void)hw_rec_setparam();
    }
}

/* Hook 6 (0x014C9248): returns 1 to skip stock notify, or 0 for stock passthrough. */
uint32_t zqp1_hook_notify(
    uint32_t lr,
    uint32_t cmd,
    uint32_t req_id,
    uint32_t reason,
    uint32_t prop_id
) {
    uint32_t idx;
    int rc;

    if (!g_rt.initialized || g_rt.in_hook || g_rt.res.state != ZQR_OPEN) return 0u;
    if (prop_id != ZQR_PROP_FILM_SIM || req_id != ZQR_REQ_FILM_MENU) return 0u;

    g_rt.in_hook = 1u;
    g_rt.dbg.hook6_task = hw_get_task_id();
    if (lr == ZQR_LR_OPEN_NOTIFY) {
        rc = zqr_hook_notify_entry_ex(&g_rt.res, lr, 0u, reason);
        dbg_push(61u, lr, cmd, (uint32_t)rc);
        g_rt.in_hook = 0u;
        return (rc == ZQR_PASSTHROUGH_STOCK) ? 0u : 1u;
    }
    if (lr == ZQR_LR_NAV_NOTIFY) {
        idx = hw_read_focused_index();
        rc = zqr_hook_notify_entry_ex(&g_rt.res, lr, idx, reason);
        g_rt.dbg.last_idx = idx;
        g_rt.dbg.last_apply_rc = (uint32_t)rc;
        dbg_push(64u, lr, idx, (uint32_t)rc);
        if (rc == ZQR_HANDLED_SKIP_STOCK) {
            g_rt.nav_count++;
            g_zqp1_overlay_active = 1u;
        } else {
            g_rt.err_count++;
        }
        g_rt.in_hook = 0u;
        /* Never forward private 0x100..0x131 tokens to stock 0x014C9248. */
        return 1u;
    }
    if (lr == ZQR_LR_CLOSE_NOTIFY) {
        idx = g_rt.res.focused_index;
        rc = zqr_hook_notify_entry_ex(&g_rt.res, lr, idx, reason);
        g_zqp1_ui_open = 0u;
        dbg_push(62u, lr, (idx << 16) | (reason & 0xFFFFu), (uint32_t)rc);
        if (rc == ZQR_HANDLED_SKIP_STOCK) {
            if (reason == ZQR_CLOSE_OK_A || reason == ZQR_CLOSE_OK_B) {
                g_rt.ok_count++;
                g_zqp1_overlay_active = 1u;
                /* Re-stamp committed recipe in case stock reloaded Bank0 on OK. */
                restamp_active_intent_locked();
            } else {
                g_rt.back_count++;
                g_zqp1_overlay_active = g_rt.res.has_committed;
            }
        } else {
            g_rt.err_count++;
            g_zqp1_overlay_active = 0u;
            if (g_rt.res.state == ZQR_OPEN) g_rt.res.state = ZQR_READY;
        }
        if (!g_rt.dbg_dumped) {
            g_rt.dbg_dumped = 1u;
            hw_dump_dbg();
        }
        g_rt.in_hook = 0u;
        return 1u;
    }
    dbg_push(69u, lr, cmd, reason);
    g_rt.in_hook = 0u;
    return 0u;
}

/* Hook 8 (0x014BE8EC): intercepts private tokens 0x100..0x131 for prop 0x1D6.
 * Prevents stock 0x014BE8EC (called by 0x013A12F0 on scroll and 0x013A4FDC on OK)
 * from mapping 0x100..0x131 -> Provia(0) and overwriting our Live View preview or
 * calling 0x00B51098 NVRAM write. Also applies & refreshes Live View if needed. */
void zqp1_hook_prop_apply(uint32_t prop_id, uint32_t token) {
    uint32_t idx;
    if (prop_id != ZQR_PROP_FILM_SIM ||
        token < ZQR_TOKEN_BASE ||
        token >= ZQR_TOKEN_BASE + ZQP1_RECIPE_COUNT) {
        return;
    }
    if (!g_rt.initialized || g_rt.in_hook || g_rt.res.state != ZQR_OPEN) {
        return;
    }
    idx = token - ZQR_TOKEN_BASE;
    g_rt.in_hook = 1u;
    g_rt.dbg.hook8_hit++;
    g_rt.dbg.hook8_task = hw_get_task_id();
    dbg_push(8u, token, idx, g_rt.res.focused_index | ((uint32_t)g_rt.res.preview_dirty << 8));
    if (!g_rt.res.preview_dirty || g_rt.res.focused_index != (uint8_t)idx) {
        int rc = zqr_hook_notify_entry_ex(
            &g_rt.res, ZQR_LR_NAV_NOTIFY, idx, ZQR_CLOSE_OK_B
        );
        g_rt.dbg.last_idx = idx;
        g_rt.dbg.last_apply_rc = (uint32_t)rc;
        if (rc == ZQR_HANDLED_SKIP_STOCK) {
            g_rt.nav_count++;
            g_zqp1_overlay_active = 1u;
        } else {
            g_rt.err_count++;
        }
    }
    g_rt.in_hook = 0u;
}

/* Hook 9 (0x00B51098 post-return): stock 0x00BE2490 reloads Bank0 from NVRAM on
 * every unrelated property save (menu cursor 0x3C5, OK close, shutter, etc.).
 * After stock finishes saving cleanly to NVRAM (0 recipe pollution in NVRAM),
 * re-stamp ONLY our active recipe's color bytes into Bank0 slot 7 + ISP shadow. */
void zqp1_hook_after_nvram_set(uint32_t prop_id) {
    if (!g_rt.initialized || g_rt.in_hook || !g_zqp1_overlay_active || !hw_invariants_ok()) {
        return;
    }
    if (!g_zqp1_ui_open && is_recipe_color_prop(prop_id)) {
        g_zqp1_overlay_active = 0u;
        return;
    }
    g_rt.in_hook = 1u;
    restamp_active_intent_locked();
    g_rt.in_hook = 0u;
}

#ifdef ZQP1_HOST_TEST
void zqp1_host_reset(const zqp1_host_ops *ops) {
    rt_zero(&g_rt, sizeof(g_rt));
    g_zqp1_ui_open = 0u;
    g_zqp1_overlay_active = 0u;
    g_host_ops = *ops;
}
uint8_t zqp1_host_get_state(void) {
    return g_rt.res.state;
}
uint8_t zqp1_host_get_committed_index(void) {
    return g_rt.res.committed_index;
}
uint8_t zqp1_host_has_committed(void) {
    return g_rt.res.has_committed;
}
#endif
