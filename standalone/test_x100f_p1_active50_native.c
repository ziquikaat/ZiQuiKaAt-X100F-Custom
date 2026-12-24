#include "x100f_p1_active50_native.h"
#include "x100f_active50_resident_core.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Host integration test for standalone/x100f_p1_active50_native.c.
 * Simulates the real X100F 2.12 Bank0 working slot (slot 7), C1-C7 slots (0..6),
 * protected Custom WB (sources 1..3), 0x014B8AC0 ISP refresh, and the dedicated
 * I.Q. -> [17] RECIPE LIBRARY submenu flow (prop 0x07FE, Fn3 100% stock!).
 */

/* Provided by generated data object compiled alongside this test */
extern const uint8_t g_zqp1_pack_bytes[ZQP1_PACK_SIZE];
extern const uint32_t g_zqp1_menu_desc[10];
extern const uint16_t *const g_zqp1_utf16_ptrs[ZQP1_RECIPE_COUNT * 2u];
extern const uint16_t g_zqp1_iq_label_utf16[];

typedef struct {
    uint8_t bank0[8][0x220]; /* slots 0..6 = C1..C7, slot 7 = working Bank0 */
    uint8_t c1_c7_baseline[7][0x220];
    uint8_t custom_wb_baseline[6]; /* 0x1F4..0x1F6, 0x201..0x203 */
    uint32_t active_desc;
    uint32_t focused_index;
    uint32_t isp_refreshes;
    uint32_t isp_commits;
    uint32_t osd_syncs;
    uint32_t rec_setparams;
    uint32_t lv_stage;
    uint32_t set_calls;
    int hw_ok;
} sim_cam;

static sim_cam g_cam;

static void sim_init_camera(void) {
    unsigned s, i;
    memset(&g_cam, 0, sizeof(g_cam));
    g_cam.hw_ok = 1;

    /* Populate distinct C1-C7 presets (slots 0..6) to verify zero writes */
    for (s = 0; s < 7u; s++) {
        g_cam.bank0[s][0x1D6] = (uint8_t)(s % 3u);
        g_cam.bank0[s][0x1AE] = (uint8_t)(s % 5u);
        g_cam.bank0[s][0x1E2] = (uint8_t)(s % 3u);
        g_cam.bank0[s][0x1EF] = (uint8_t)(2u + (s % 4u));
        memcpy(g_cam.c1_c7_baseline[s], g_cam.bank0[s], sizeof(g_cam.bank0[s]));
    }

    /* Slot 7 baseline: Provia(0), Daylight(1), DR100(0), Grain Off(2),
     * Highlight 0(4), Shadow 0(4), Color 0(0), Sharpness 0(4), NR 0(4), Kelvin 5000K(10) */
    g_cam.bank0[7][0x1D6] = 0u;  /* Provia */
    g_cam.bank0[7][0x1D7] = 14u;
    g_cam.bank0[7][0x1D8] = 7u;
    g_cam.bank0[7][0x1AE] = 1u;  /* Daylight */
    g_cam.bank0[7][0x1E2] = 0u;  /* DR100 */
    g_cam.bank0[7][0x02A] = 2u;  /* Grain Off */
    g_cam.bank0[7][0x1EF] = 4u;  /* Highlight 0 */
    g_cam.bank0[7][0x1F0] = 4u;  /* Shadow 0 */
    g_cam.bank0[7][0x1ED] = 0u;  /* Color 0 */
    g_cam.bank0[7][0x1EE] = 4u;  /* Sharpness 0 */
    g_cam.bank0[7][0x1B0] = 4u;  /* NR 0 */
    g_cam.bank0[7][0x1AF] = 10u; /* Kelvin 5000K */
    for (i = 0; i < 12u; i++) {
        g_cam.bank0[7][0x1F3u + i] = 9u; /* R shift = 0 */
        g_cam.bank0[7][0x200u + i] = 9u; /* B shift = 0 */
    }
    /* Distinct Custom WB shift values (sources 1, 2, 3) to verify zero writes */
    g_cam.bank0[7][0x1F4] = 5u;
    g_cam.bank0[7][0x1F5] = 6u;
    g_cam.bank0[7][0x1F6] = 7u;
    g_cam.bank0[7][0x201] = 11u;
    g_cam.bank0[7][0x202] = 12u;
    g_cam.bank0[7][0x203] = 13u;
    g_cam.custom_wb_baseline[0] = g_cam.bank0[7][0x1F4];
    g_cam.custom_wb_baseline[1] = g_cam.bank0[7][0x1F5];
    g_cam.custom_wb_baseline[2] = g_cam.bank0[7][0x1F6];
    g_cam.custom_wb_baseline[3] = g_cam.bank0[7][0x201];
    g_cam.custom_wb_baseline[4] = g_cam.bank0[7][0x202];
    g_cam.custom_wb_baseline[5] = g_cam.bank0[7][0x203];
}

static uint32_t sim_get212(uint32_t prop, uint32_t bank, uint32_t src, uint32_t slot) {
    if (bank != 0u || src != 0u || slot >= 8u || prop >= 0x220u) return 0xFFFFFFFFu;
    return g_cam.bank0[slot][prop];
}

static uint32_t sim_set212(uint32_t prop, uint32_t val, uint32_t bank, uint32_t slot) {
    /* Hard guard: NEVER allow writes to C1-C7 (slots 0..6) or Custom WB (1..3) */
    if (bank != 0u || slot != 7u || prop >= 0x220u || val > 255u) {
        fprintf(stderr, "FORBIDDEN SET212(prop=0x%x, val=%u, bank=%u, slot=%u)\n",
                prop, val, bank, slot);
        abort();
    }
    if ((prop >= 0x1F4u && prop <= 0x1F6u) || (prop >= 0x201u && prop <= 0x203u)) {
        fprintf(stderr, "FORBIDDEN Custom WB write prop=0x%x\n", prop);
        abort();
    }
    g_cam.bank0[7][prop] = (uint8_t)val;
    g_cam.set_calls++;
    return 1u;
}

static void sim_isp_refresh(void) {
    if (g_cam.lv_stage != 0u && g_cam.lv_stage != 1u && g_cam.lv_stage != 3u) abort();
    g_cam.lv_stage = 1u;
    g_cam.isp_refreshes++;
}
static void sim_isp_commit(uint32_t mode) {
    (void)mode;
    abort(); /* Forbidden: 0x00C161D8 has hidden 0x00B51098->0x00BB650C NVRAM reload */
}
static void sim_wb_shift_r(int32_t sr) {
    if (g_cam.lv_stage != 1u || sr < -9 || sr > 9) abort();
    g_cam.lv_stage = 2u;
}
static void sim_wb_shift_b(int32_t sb) {
    if (g_cam.lv_stage != 2u || sb < -9 || sb > 9) abort();
    g_cam.lv_stage = 3u;
}
static void sim_osd_sync(uint32_t cmd, uint32_t prop) {
    (void)cmd; (void)prop;
    abort(); /* Forbidden: 0x014B8B3C has hidden 0x00B51098 NVRAM paths */
}
static void sim_rec_setparam(void) {
    /* Only full Recipe Library refresh (stage 3) calls rec_setparam directly. */
    if (g_cam.lv_stage != 3u) abort();
    g_cam.lv_stage = 0u;
    g_cam.rec_setparams++;
}
static uint32_t sim_read_focused(void) { return g_cam.focused_index; }
static uint32_t sim_read_active_desc(void) { return g_cam.active_desc; }
static int sim_hw_ok(void) { return g_cam.hw_ok; }

#define CHECK(c) do { if (!(c)) { fprintf(stderr, "FAIL line %d: %s\n", __LINE__, #c); return 1; } } while (0)

static void verify_protected_untouched(void) {
    unsigned s;
    for (s = 0; s < 7u; s++) {
        if (memcmp(g_cam.bank0[s], g_cam.c1_c7_baseline[s], sizeof(g_cam.bank0[s])) != 0) {
            fprintf(stderr, "C%u WAS MODIFIED!\n", s + 1u);
            abort();
        }
    }
    if (g_cam.bank0[7][0x1F4] != g_cam.custom_wb_baseline[0] ||
        g_cam.bank0[7][0x1F5] != g_cam.custom_wb_baseline[1] ||
        g_cam.bank0[7][0x1F6] != g_cam.custom_wb_baseline[2] ||
        g_cam.bank0[7][0x201] != g_cam.custom_wb_baseline[3] ||
        g_cam.bank0[7][0x202] != g_cam.custom_wb_baseline[4] ||
        g_cam.bank0[7][0x203] != g_cam.custom_wb_baseline[5]) {
        fprintf(stderr, "CUSTOM WB WAS MODIFIED!\n");
        abort();
    }
}

int main(void) {
    zqp1_host_ops ops;
    uint8_t orig_slot7[0x220];
    uint8_t ok50_slot7[0x220];
    unsigned i;

    sim_init_camera();
    memcpy(orig_slot7, g_cam.bank0[7], sizeof(orig_slot7));

    memset(&ops, 0, sizeof(ops));
    ops.get212 = sim_get212;
    ops.set212 = sim_set212;
    ops.isp_refresh = sim_isp_refresh;
    ops.isp_commit = sim_isp_commit;
    ops.wb_shift_r = sim_wb_shift_r;
    ops.wb_shift_b = sim_wb_shift_b;
    ops.osd_sync = sim_osd_sync;
    ops.rec_setparam = sim_rec_setparam;
    ops.read_focused_index = sim_read_focused;
    ops.read_active_desc = sim_read_active_desc;
    ops.hw_invariants_ok = sim_hw_ok;
    ops.desc_handle = UINT32_C(0x00102000);
    zqp1_host_reset(&ops);

    /* 1. Verify UTF-16LE names (#01, #50) and I.Q. row label "RECIPE LIBRARY" */
    CHECK(g_zqp1_utf16_ptrs[0][0] == '0' && g_zqp1_utf16_ptrs[0][1] == '1' && g_zqp1_utf16_ptrs[0][3] == 'S');
    CHECK(g_zqp1_utf16_ptrs[49][0] == '5' && g_zqp1_utf16_ptrs[49][1] == '0' && g_zqp1_utf16_ptrs[49][3] == 'V');
    CHECK(g_zqp1_iq_label_utf16[0] == 'R' && g_zqp1_iq_label_utf16[7] == 'L' && g_zqp1_iq_label_utf16[14] == 0);

    /* 2. Stock Film Sim (0x1D6) tokens pass through 100% untouched when no custom sim active */
    CHECK(zqp1_hook_availability(ZQR_LR_AVAILABILITY, ZQR_PROP_FILM_SIM, 0u) == ZQP1_PASSTHROUGH_U32);
    CHECK(zqp1_hook_current_token(ZQR_LR_CURRENT_TOKEN, 1u, 1u, ZQR_REQ_FILM_MENU, ZQR_PROP_FILM_SIM) == ZQP1_PASSTHROUGH_U32);
    CHECK(zqp1_hook_notify(ZQR_LR_CLOSE_NOTIFY, 2u, ZQR_REQ_FILM_MENU, ZQR_CLOSE_OK_B, ZQR_PROP_FILM_SIM) == 0u);
    CHECK(zqp1_hook_notify(ZQR_LR_NAV_NOTIFY, 4u, ZQR_REQ_FILM_MENU, ZQR_CLOSE_OK_B, ZQR_PROP_FILM_SIM) == 0u);
    /* Entering stock I.Q. -> FILM SIMULATION (active_desc = 0x00E69F1C != ours): passthrough! */
    g_cam.active_desc = UINT32_C(0x00E69F1C);
    CHECK(zqp1_hook_notify(ZQR_LR_SUBMENU_NOTIFY, 22u, ZQR_REQ_IQ_MENU, ZQR_CLOSE_OK_B, ZQR_PROP_IQ_MENU) == 0u);
    CHECK(g_zqp1_ui_open == 0u);
    CHECK(zqp1_hook_notify(ZQR_LR_SUBMENU_NOTIFY, 23u, ZQR_REQ_IQ_MENU, ZQR_CLOSE_OK_B, ZQR_PROP_FILM_SIM) == 0u);

    /* 2b. P2-B Native FilmSim integration: tokens 0x20..0x24 in Fn3 & I.Q. */
    for (i = 0; i < ZQP2_CUSTOM_SIM_COUNT; i++) {
        CHECK(zqp1_hook_availability(ZQR_LR_AVAILABILITY, ZQR_PROP_FILM_SIM, ZQP2_FS_TOK_BASE + i) == 0u);
    }
    /* Select CLASSIC Neg. (0x20) via Hook 5b: pure RAM only (ZERO rec_setparam!), latches lv_dirty */
    g_cam.bank0[7][0x1D6] = 3u; /* Start on Velvia */
    g_zqp2_lv_dirty = 0u;
    CHECK(zqp1_hook_filmsim_apply(ZQP2_FS_TOK_BASE + 0u) == 1u);
    CHECK(g_zqp2_custom_sim == ZQP2_SIM_CLASSIC_NEG);
    CHECK(g_zqp2_lv_dirty == 1u);
    CHECK(g_cam.bank0[7][0x1D6] == 0u); /* Valid stock PROVIA base */
    CHECK(g_cam.isp_refreshes == 1u && g_cam.rec_setparams == 0u);

    /* Switching between two custom FilmSims (0x20 -> 0x21) latches lv_dirty without rec_setparam */
    g_zqp2_lv_dirty = 0u;
    CHECK(zqp1_hook_filmsim_apply(ZQP2_FS_TOK_BASE + 1u) == 1u);
    CHECK(g_zqp2_custom_sim == ZQP2_SIM_ETERNA);
    CHECK(g_zqp2_lv_dirty == 1u);
    CHECK(g_cam.rec_setparams == 0u);
    /* Switch back to CLASSIC Neg. (0x20) */
    g_zqp2_lv_dirty = 0u;
    CHECK(zqp1_hook_filmsim_apply(ZQP2_FS_TOK_BASE + 0u) == 1u);
    CHECK(g_zqp2_custom_sim == ZQP2_SIM_CLASSIC_NEG);
    CHECK(g_zqp2_lv_dirty == 1u);

    /* Fn3 (req=0x0D) and I.Q. (req=0x32) report 0x20; EDIT/SAVE CUSTOM (req=0x52) stays stock! */
    CHECK(zqp1_hook_current_token(ZQR_LR_BADGE_TOKEN, 1u, 1u, ZQR_REQ_IQ_MENU, ZQR_PROP_FILM_SIM) == ZQP2_FS_TOK_BASE);
    CHECK(zqp1_hook_current_token(ZQR_LR_CURRENT_TOKEN, 1u, 1u, ZQR_REQ_FILM_MENU, ZQR_PROP_FILM_SIM) == ZQP2_FS_TOK_BASE);
    CHECK(zqp1_hook_current_token(ZQR_LR_CURRENT_TOKEN, 1u, 1u, 0x52u, ZQR_PROP_FILM_SIM) == ZQP1_PASSTHROUGH_U32);

    /* Fn3 BACK rollback: started on CLASSIC Neg., previewed Velvia (0x03), pressed BACK -> restores CLASSIC Neg.! */
    g_zqp2_lv_dirty = 0u;
    CHECK(zqp1_hook_filmsim_apply(3u) == 0u);
    CHECK(g_zqp2_custom_sim == ZQP2_SIM_NONE);
    CHECK(g_zqp2_lv_dirty == 1u);
    g_zqp2_lv_dirty = 0u;
    CHECK(zqp1_hook_notify(ZQR_LR_CLOSE_NOTIFY, 2u, ZQR_REQ_FILM_MENU, ZQR_CLOSE_BACK_A, ZQR_PROP_FILM_SIM) == 0u);
    CHECK(g_zqp2_custom_sim == ZQP2_SIM_CLASSIC_NEG);
    CHECK(g_zqp2_lv_dirty == 1u);
    CHECK(g_cam.bank0[7][0x1D6] == 0u);
    CHECK(g_cam.rec_setparams == 0u);

    /* Switch from CLASSIC Neg. to stock PROVIA (0x00) -> clears custom_sim & latches lv_dirty (no rec_setparam)! */
    g_zqp2_lv_dirty = 0u;
    CHECK(zqp1_hook_filmsim_apply(0u) == 0u);
    CHECK(g_zqp2_custom_sim == ZQP2_SIM_NONE);
    CHECK(g_zqp2_lv_dirty == 1u);
    CHECK(g_cam.rec_setparams == 0u);

    /* I.Q. -> FILM SIMULATION: start on Classic Chrome (13), preview ETERNA (0x21 -> Bank0=0),
     * press LEFT/cancel -> restores custom_sim=0 AND exact Classic Chrome (13) in pure RAM! */
    g_cam.bank0[7][0x1D6] = 13u;
    g_cam.active_desc = UINT32_C(0x00E69F1C);
    CHECK(zqp1_hook_notify(ZQR_LR_SUBMENU_NOTIFY, 22u, ZQR_REQ_IQ_MENU, ZQR_CLOSE_OK_B, ZQR_PROP_IQ_MENU) == 0u);
    g_zqp2_lv_dirty = 0u;
    CHECK(zqp1_hook_filmsim_apply(ZQP2_FS_TOK_BASE + 1u) == 1u);
    CHECK(g_zqp2_custom_sim == ZQP2_SIM_ETERNA);
    CHECK(g_zqp2_lv_dirty == 1u);
    CHECK(g_cam.bank0[7][0x1D6] == 0u);
    g_zqp2_lv_dirty = 0u;
    CHECK(zqp1_hook_notify(ZQR_LR_SUBMENU_NOTIFY, 23u, ZQR_REQ_IQ_MENU, ZQR_CLOSE_BACK_A, ZQR_PROP_FILM_SIM) == 0u);
    CHECK(g_zqp2_custom_sim == ZQP2_SIM_NONE);
    CHECK(g_zqp2_lv_dirty == 1u);
    CHECK(g_cam.bank0[7][0x1D6] == 13u);
    CHECK(g_cam.rec_setparams == 0u);

    /* Restore baseline slot7 FilmSim (PROVIA=0) and reset counters before Recipe Library section */
    g_cam.bank0[7][0x1D6] = 0u;
    g_cam.lv_stage = 0u;
    g_cam.isp_refreshes = 0u;
    g_cam.rec_setparams = 0u;

    /* 3. Viewing I.Q. Page 3: row [17] RECIPE LIBRARY is enabled (0) with clean badge (0x7FFFFFFE) */
    CHECK(zqp1_hook_availability(ZQR_LR_AVAILABILITY, ZQR_PROP_IQ_MENU, ZQR_TOK_IQ_RECIPE_LIB) == 0u);
    CHECK(zqp1_hook_current_token(ZQR_LR_BADGE_TOKEN, 1u, 1u, ZQR_REQ_IQ_MENU, ZQR_PROP_RECIPE_LIB) == ZQR_TOKEN_NONE);
    CHECK(zqp1_host_get_state() == ZQR_READY);

    /* 4. Enter I.Q. -> [17] RECIPE LIBRARY while REALA ACE (0x24) is active:
     *    previewing 50/50 recipes clears custom_sim, then BACK restores REALA ACE & exact baseline! */
    CHECK(zqp1_hook_filmsim_apply(ZQP2_FS_TOK_BASE + 4u) == 1u);
    CHECK(g_zqp2_custom_sim == ZQP2_SIM_REALA_ACE);
    g_cam.lv_stage = 0u;
    g_cam.isp_refreshes = 0u;
    g_cam.rec_setparams = 0u;
    g_cam.active_desc = ops.desc_handle;
    CHECK(zqp1_hook_notify(ZQR_LR_SUBMENU_NOTIFY, 22u, ZQR_REQ_IQ_MENU, ZQR_CLOSE_OK_B, ZQR_PROP_IQ_MENU) == 1u);
    CHECK(zqp1_host_get_state() == ZQR_OPEN);
    CHECK(g_zqp1_ui_open == 1u);
    /* Stock 0x013669DC calls 0x014C8348 with arg1=22 (cmd=22), req_id=0x32, prop_id=0x07FE */
    CHECK(zqp1_hook_current_token(ZQR_LR_CURRENT_TOKEN, 0u, 22u, ZQR_REQ_IQ_MENU, ZQR_PROP_RECIPE_LIB) == ZQR_TOKEN_BASE);

    for (i = 0; i < 50u; i++) {
        CHECK(zqp1_hook_availability(ZQR_LR_AVAILABILITY, ZQR_PROP_RECIPE_LIB, ZQR_TOKEN_BASE + i) == 0u);
        CHECK(zqp1_hook_availability(UINT32_C(0x01362FA0), ZQR_PROP_RECIPE_LIB, ZQR_TOKEN_BASE + i) == 0u);
        g_cam.focused_index = i;
        CHECK(zqp1_hook_notify(ZQR_LR_NAV_NOTIFY, 4u, ZQR_REQ_IQ_MENU, ZQR_CLOSE_OK_B, ZQR_PROP_RECIPE_LIB) == 1u);
        CHECK(g_zqp2_custom_sim == ZQP2_SIM_NONE);
    }
    CHECK(g_cam.isp_refreshes == 50u);
    CHECK(g_cam.isp_commits == 0u);
    CHECK(g_cam.osd_syncs == 0u);
    CHECK(g_cam.rec_setparams == 50u);
    CHECK(memcmp(g_cam.bank0[7], orig_slot7, sizeof(orig_slot7)) != 0);

    /* Press DISP/BACK inside submenu: cmd=23, reason=0x22 (plus Hook 8 latch) -> exact baseline + REALA ACE restore! */
    g_zqp1_back_pressed = 1u;
    g_cam.active_desc = UINT32_C(0x00E70C20); /* popped back to parent I.Q. */
    CHECK(zqp1_hook_notify(ZQR_LR_SUBMENU_NOTIFY, 23u, ZQR_REQ_IQ_MENU, ZQR_CLOSE_BACK_A, ZQR_PROP_RECIPE_LIB) == 1u);
    CHECK(g_zqp1_back_pressed == 0u);
    CHECK(g_zqp1_ui_open == 0u);
    CHECK(g_zqp1_overlay_active == 0u);
    CHECK(g_zqp2_custom_sim == ZQP2_SIM_REALA_ACE);
    CHECK(zqp1_host_get_state() == ZQR_READY);
    CHECK(memcmp(g_cam.bank0[7], orig_slot7, sizeof(orig_slot7)) == 0);
    CHECK(g_cam.isp_refreshes == 51u);
    CHECK(g_cam.rec_setparams == 51u);
    verify_protected_untouched();

    /* 5. Re-enter I.Q. -> [17] RECIPE LIBRARY -> pick #50 -> Press OK (cmd=23, reason=0x25) -> stays applied & clears custom_sim! */
    g_cam.active_desc = ops.desc_handle;
    CHECK(zqp1_hook_notify(ZQR_LR_SUBMENU_NOTIFY, 22u, ZQR_REQ_IQ_MENU, ZQR_CLOSE_OK_B, ZQR_PROP_IQ_MENU) == 1u);
    g_cam.focused_index = 49u;
    CHECK(zqp1_hook_notify(ZQR_LR_NAV_NOTIFY, 4u, ZQR_REQ_IQ_MENU, ZQR_CLOSE_OK_B, ZQR_PROP_RECIPE_LIB) == 1u);
    g_cam.active_desc = UINT32_C(0x00E70C20);
    CHECK(zqp1_hook_notify(ZQR_LR_SUBMENU_NOTIFY, 23u, ZQR_REQ_IQ_MENU, ZQR_CLOSE_OK_B, ZQR_PROP_RECIPE_LIB) == 1u);
    CHECK(g_zqp1_ui_open == 0u);
    CHECK(g_zqp1_overlay_active == 1u);
    CHECK(g_zqp2_custom_sim == ZQP2_SIM_NONE);
    CHECK(zqp1_host_get_state() == ZQR_READY);
    CHECK(zqp1_host_has_committed() == 1u && zqp1_host_get_committed_index() == 49u);
    /* Verify Classic Chrome (13) + DR200 (2) + WB Kelvin (8) + R+5 (4) + B+3 (6) */
    CHECK(g_cam.bank0[7][0x1D6] == 13u);
    CHECK(g_cam.bank0[7][0x1E2] == 2u);
    CHECK(g_cam.bank0[7][0x1AE] == 8u);
    CHECK(g_cam.bank0[7][0x1F3 + 4] == 4u);
    CHECK(g_cam.bank0[7][0x200 + 4] == 6u);
    memcpy(ok50_slot7, g_cam.bank0[7], sizeof(ok50_slot7));
    verify_protected_untouched();

    /* 6. Re-enter retains cursor at #50, Hook 5 prop_apply previews #01, then LEFT/BACK restores #50 exact
     *    and keeps g_zqp1_overlay_active == 1! */
    g_cam.active_desc = ops.desc_handle;
    CHECK(zqp1_hook_notify(ZQR_LR_SUBMENU_NOTIFY, 22u, ZQR_REQ_IQ_MENU, ZQR_CLOSE_OK_B, ZQR_PROP_IQ_MENU) == 1u);
    CHECK(zqp1_hook_current_token(ZQR_LR_CURRENT_TOKEN, 0u, 22u, ZQR_REQ_IQ_MENU, ZQR_PROP_RECIPE_LIB) == ZQR_TOKEN_BASE + 49u);
    zqp1_hook_prop_apply(ZQR_PROP_RECIPE_LIB, ZQR_TOKEN_BASE + 0u);
    CHECK(g_cam.bank0[7][0x1D6] == 1u); /* Astia */
    /* Simulate LEFT arrow exit (reason=0x22 without DISP/BACK latch) */
    CHECK(zqp1_hook_notify(ZQR_LR_SUBMENU_NOTIFY, 23u, ZQR_REQ_IQ_MENU, ZQR_CLOSE_BACK_A, ZQR_PROP_RECIPE_LIB) == 1u);
    CHECK(g_zqp1_ui_open == 0u);
    CHECK(g_zqp1_overlay_active == 1u);
    CHECK(memcmp(g_cam.bank0[7], ok50_slot7, sizeof(ok50_slot7)) == 0);
    /* Late prop_apply after close MUST NOT alter committed #50 */
    zqp1_hook_prop_apply(ZQR_PROP_RECIPE_LIB, ZQR_TOKEN_BASE + 0u);
    CHECK(memcmp(g_cam.bank0[7], ok50_slot7, sizeof(ok50_slot7)) == 0);

    /* 7. Half-press shutter direct exit from submenu (LR=ZQR_LR_CLOSE_NOTIFY, cmd=2, reason=0x22)
     *    restores #50 cleanly and clears g_zqp1_ui_open! */
    g_cam.active_desc = ops.desc_handle;
    CHECK(zqp1_hook_notify(ZQR_LR_SUBMENU_NOTIFY, 22u, ZQR_REQ_IQ_MENU, ZQR_CLOSE_OK_B, ZQR_PROP_IQ_MENU) == 1u);
    zqp1_hook_prop_apply(ZQR_PROP_RECIPE_LIB, ZQR_TOKEN_BASE + 0u);
    CHECK(g_cam.bank0[7][0x1D6] == 1u);
    CHECK(zqp1_hook_notify(ZQR_LR_CLOSE_NOTIFY, 2u, ZQR_REQ_IQ_MENU, ZQR_CLOSE_BACK_A, ZQR_PROP_RECIPE_LIB) == 1u);
    CHECK(g_zqp1_ui_open == 0u);
    CHECK(g_zqp1_overlay_active == 1u);
    CHECK(memcmp(g_cam.bank0[7], ok50_slot7, sizeof(ok50_slot7)) == 0);

    /* 8. Simulate 0x014BBC30 Bank0 wipe right before OK cmd=23 -> restamp_active_intent_locked restores #50! */
    g_cam.active_desc = ops.desc_handle;
    CHECK(zqp1_hook_notify(ZQR_LR_SUBMENU_NOTIFY, 22u, ZQR_REQ_IQ_MENU, ZQR_CLOSE_OK_B, ZQR_PROP_IQ_MENU) == 1u);
    g_cam.focused_index = 49u;
    CHECK(zqp1_hook_notify(ZQR_LR_NAV_NOTIFY, 4u, ZQR_REQ_IQ_MENU, ZQR_CLOSE_OK_B, ZQR_PROP_RECIPE_LIB) == 1u);
    memcpy(g_cam.bank0[7], orig_slot7, sizeof(orig_slot7));
    CHECK(zqp1_hook_notify(ZQR_LR_SUBMENU_NOTIFY, 23u, ZQR_REQ_IQ_MENU, ZQR_CLOSE_OK_B, ZQR_PROP_RECIPE_LIB) == 1u);
    CHECK(g_cam.bank0[7][0x1D6] == 13u);
    CHECK(g_cam.bank0[7][0x1E2] == 2u);
    CHECK(g_cam.bank0[7][0x1AE] == 8u);
    CHECK(g_cam.bank0[7][0x1F3 + 4] == 4u);
    CHECK(g_cam.bank0[7][0x200 + 4] == 6u);
    verify_protected_untouched();

    /* 9. Hardware invariant violation fails closed permanently (I.Q. row [17] & custom FilmSims grayed=2) */
    g_cam.hw_ok = 0;
    CHECK(zqp1_hook_availability(ZQR_LR_AVAILABILITY, ZQR_PROP_FILM_SIM, ZQP2_FS_TOK_BASE) == 2u);
    CHECK(zqp1_hook_filmsim_apply(ZQP2_FS_TOK_BASE) == 1u); /* Never passes 0x20 to stock! */
    CHECK(g_zqp2_custom_sim == ZQP2_SIM_NONE);
    g_cam.active_desc = ops.desc_handle;
    CHECK(zqp1_hook_notify(ZQR_LR_SUBMENU_NOTIFY, 22u, ZQR_REQ_IQ_MENU, ZQR_CLOSE_OK_B, ZQR_PROP_IQ_MENU) == 1u);
    CHECK(g_zqp1_ui_open == 0u);
    CHECK(zqp1_host_get_state() == ZQR_RETIRED);
    g_cam.hw_ok = 1;
    CHECK(zqp1_hook_availability(ZQR_LR_AVAILABILITY, ZQR_PROP_IQ_MENU, ZQR_TOK_IQ_RECIPE_LIB) == 2u);

    printf("P1+P2-B HOST INTEGRATION PASS: native Fn3/I.Q. 5x custom FilmSims (avail/cur_tok/apply/BACK/PROVIA-refresh), I.Q. row [17] Recipe Library coexistence, 50/50 preview + OK/BACK/LEFT/shutter restore, 0 C1-C7/Custom-WB writes, fail-closed verified\n");
    return 0;
}
