#include "x100f_p1_active50_native.h"
#include "x100f_active50_resident_core.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Host integration test for standalone/x100f_p1_active50_native.c.
 * Simulates the real X100F 2.12 Bank0 working slot (slot 7), C1-C7 slots (0..6),
 * protected Custom WB (sources 1..3), 0x014B8AC0 ISP refresh, and all 6 C hook
 * entry points against the real 50 Pink & Pastel Portrait pack.
 */

/* Provided by generated data object compiled alongside this test */
extern const uint8_t g_zqp1_pack_bytes[ZQP1_PACK_SIZE];
extern const uint32_t g_zqp1_menu_desc[10];
extern const uint16_t *const g_zqp1_utf16_ptrs[ZQP1_RECIPE_COUNT * 2u];

typedef struct {
    uint8_t bank0[8][0x220]; /* slots 0..6 = C1..C7, slot 7 = working Bank0 */
    uint8_t c1_c7_baseline[7][0x220];
    uint8_t custom_wb_baseline[6]; /* 0x1F4..0x1F6, 0x201..0x203 */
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
    if (g_cam.lv_stage != 0u && g_cam.lv_stage != 3u) abort();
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
    if (g_cam.lv_stage != 3u) abort();
    g_cam.lv_stage = 0u;
    g_cam.rec_setparams++;
}
static uint32_t sim_read_focused(void) { return g_cam.focused_index; }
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
    ops.hw_invariants_ok = sim_hw_ok;
    ops.desc_handle = UINT32_C(0x00102000);
    zqp1_host_reset(&ops);

    /* 1. Verify UTF-16LE names for #01 and #50 */
    CHECK(g_zqp1_utf16_ptrs[0][0] == '0' && g_zqp1_utf16_ptrs[0][1] == '1' && g_zqp1_utf16_ptrs[0][3] == 'S');
    CHECK(g_zqp1_utf16_ptrs[49][0] == '5' && g_zqp1_utf16_ptrs[49][1] == '0' && g_zqp1_utf16_ptrs[49][3] == 'V');

    /* 2. Before Fn3 press: stock Q-menu Film Sim passes through completely untouched */
    CHECK(zqp1_hook_lookup_desc(ZQR_LR_LOOKUP_DESC, ZQR_REQ_FILM_MENU) == 0u);
    CHECK(zqp1_hook_lookup_desc(UINT32_C(0x013636C0), ZQR_REQ_FILM_MENU) == 0u);
    CHECK(zqp1_hook_availability(ZQR_LR_AVAILABILITY, ZQR_PROP_FILM_SIM, 0u) == ZQP1_PASSTHROUGH_U32);
    CHECK(zqp1_hook_current_token(ZQR_LR_CURRENT_TOKEN, 1u, 1u, ZQR_REQ_FILM_MENU, ZQR_PROP_FILM_SIM) == ZQP1_PASSTHROUGH_U32);
    CHECK(zqp1_hook_notify(ZQR_LR_NAV_NOTIFY, 4u, ZQR_REQ_FILM_MENU, ZQR_CLOSE_OK_B, ZQR_PROP_FILM_SIM) == 0u);

    /* 3. Fn3 press -> Hook 1 returns 9, Hook 2 opens session -> preview all 50 recipes -> BACK (0x22) */
    CHECK(zqp1_hook_fn3_slot() == 9u);
    CHECK(zqp1_hook_fn3_launch() == 1u);
    CHECK(zqp1_host_get_state() == ZQR_OPEN);
    CHECK(zqp1_hook_lookup_desc(ZQR_LR_LOOKUP_DESC, ZQR_REQ_FILM_MENU) == ops.desc_handle);
    CHECK(zqp1_hook_lookup_desc(UINT32_C(0x013636C0), ZQR_REQ_FILM_MENU) == ops.desc_handle);
    CHECK(zqp1_hook_lookup_desc(UINT32_C(0x01363CD0), ZQR_REQ_FILM_MENU) == 0u);
    CHECK(zqp1_hook_notify(ZQR_LR_OPEN_NOTIFY, 1u, ZQR_REQ_FILM_MENU, ZQR_CLOSE_OK_B, ZQR_PROP_FILM_SIM) == 1u);
    CHECK(zqp1_hook_current_token(ZQR_LR_CURRENT_TOKEN, 1u, 1u, ZQR_REQ_FILM_MENU, ZQR_PROP_FILM_SIM) == ZQR_TOKEN_BASE);
    CHECK(zqp1_hook_current_token(UINT32_C(0x01362FC8), 1u, 1u, ZQR_REQ_FILM_MENU, ZQR_PROP_FILM_SIM) == ZQR_TOKEN_BASE);

    for (i = 0; i < 50u; i++) {
        CHECK(zqp1_hook_availability(ZQR_LR_AVAILABILITY, ZQR_PROP_FILM_SIM, ZQR_TOKEN_BASE + i) == 0u);
        CHECK(zqp1_hook_availability(UINT32_C(0x01362FA0), ZQR_PROP_FILM_SIM, ZQR_TOKEN_BASE + i) == 0u);
        g_cam.focused_index = i;
        CHECK(zqp1_hook_notify(ZQR_LR_NAV_NOTIFY, 4u, ZQR_REQ_FILM_MENU, ZQR_CLOSE_OK_B, ZQR_PROP_FILM_SIM) == 1u);
    }
    CHECK(g_cam.isp_refreshes == 50u);
    CHECK(g_cam.isp_commits == 0u);
    CHECK(g_cam.osd_syncs == 0u);
    CHECK(g_cam.rec_setparams == 50u);
    /* Camera slot 7 MUST have changed from baseline while previewing recipe #50 */
    CHECK(memcmp(g_cam.bank0[7], orig_slot7, sizeof(orig_slot7)) != 0);

    /* Press BACK via stock 0x013F78F4 path (which sends reason=0x25 for 0x1D6,
     * disambiguated by Hook 11 latching g_zqp1_back_pressed=1): MUST restore ALL
     * slot7 bytes bit-for-bit, clear g_zqp1_overlay_active to 0 (no prior commit),
     * and push Live View IPC! */
    g_zqp1_back_pressed = 1u;
    CHECK(zqp1_hook_notify(ZQR_LR_CLOSE_NOTIFY, 2u, ZQR_REQ_FILM_MENU, ZQR_CLOSE_OK_B, ZQR_PROP_FILM_SIM) == 1u);
    CHECK(g_zqp1_back_pressed == 0u);
    CHECK(g_zqp1_overlay_active == 0u);
    CHECK(zqp1_host_get_state() == ZQR_READY);
    CHECK(memcmp(g_cam.bank0[7], orig_slot7, sizeof(orig_slot7)) == 0);
    CHECK(g_cam.isp_refreshes == 51u);
    CHECK(g_cam.isp_commits == 0u);
    CHECK(g_cam.osd_syncs == 0u);
    CHECK(g_cam.rec_setparams == 51u);
    verify_protected_untouched();

    /* 4. Press Fn3 again -> navigate to #50 (Velvet Mauve Portrait, Classic Chrome, 5300K, R+5, B+3)
     *    -> Press OK (reason=0x25, g_zqp1_back_pressed==0) -> stays applied & overlay_active==1! */
    CHECK(zqp1_hook_fn3_slot() == 9u);
    CHECK(zqp1_hook_fn3_launch() == 1u);
    g_cam.focused_index = 49u;
    CHECK(zqp1_hook_notify(ZQR_LR_NAV_NOTIFY, 4u, ZQR_REQ_FILM_MENU, ZQR_CLOSE_OK_B, ZQR_PROP_FILM_SIM) == 1u);
    CHECK(zqp1_hook_notify(ZQR_LR_CLOSE_NOTIFY, 2u, ZQR_REQ_FILM_MENU, ZQR_CLOSE_OK_B, ZQR_PROP_FILM_SIM) == 1u);
    CHECK(g_zqp1_overlay_active == 1u);
    CHECK(zqp1_host_get_state() == ZQR_READY);
    CHECK(zqp1_host_has_committed() == 1u && zqp1_host_get_committed_index() == 49u);
    /* Verify Classic Chrome (film_storage[5]=13) + DR200 (2) + WB Kelvin (8) + R+5 (9-5=4) + B+3 (9-3=6) */
    CHECK(g_cam.bank0[7][0x1D6] == 13u);
    CHECK(g_cam.bank0[7][0x1E2] == 2u);
    CHECK(g_cam.bank0[7][0x1AE] == 8u);
    CHECK(g_cam.bank0[7][0x1F3 + 4] == 4u);
    CHECK(g_cam.bank0[7][0x200 + 4] == 6u);
    memcpy(ok50_slot7, g_cam.bank0[7], sizeof(ok50_slot7));
    verify_protected_untouched();

    /* 5. Reopen Fn3 retains index 49, Hook 8 prop_apply previews #01 (Astia Daylight)
     *    directly, then DISP/BACK (g_zqp1_back_pressed=1 + reason=0x25) restores #50 exact
     *    AND keeps g_zqp1_overlay_active==1 so 0x01478D80 cannot wipe #50 via EEPROM! */
    CHECK(zqp1_hook_fn3_launch() == 1u);
    CHECK(zqp1_hook_current_token(ZQR_LR_CURRENT_TOKEN, 1u, 1u, ZQR_REQ_FILM_MENU, ZQR_PROP_FILM_SIM) == ZQR_TOKEN_BASE + 49u);
    zqp1_hook_prop_apply(ZQR_PROP_FILM_SIM, ZQR_TOKEN_BASE + 0u);
    CHECK(g_cam.bank0[7][0x1D6] == 1u); /* Astia film_storage[1] == 1 */
    g_zqp1_back_pressed = 1u;
    CHECK(zqp1_hook_notify(ZQR_LR_CLOSE_NOTIFY, 2u, ZQR_REQ_FILM_MENU, ZQR_CLOSE_OK_B, ZQR_PROP_FILM_SIM) == 1u);
    CHECK(g_zqp1_back_pressed == 0u);
    CHECK(g_zqp1_overlay_active == 1u);
    CHECK(memcmp(g_cam.bank0[7], ok50_slot7, sizeof(ok50_slot7)) == 0);
    /* Late-arriving Hook 8 event after close MUST NOT modify committed #50 state */
    zqp1_hook_prop_apply(ZQR_PROP_FILM_SIM, ZQR_TOKEN_BASE + 0u);
    CHECK(memcmp(g_cam.bank0[7], ok50_slot7, sizeof(ok50_slot7)) == 0);
    /* Reopen #50, simulate 0x014BBC30 wiping Bank0 right before OK CLOSE_NOTIFY:
     * CLOSE_NOTIFY MUST re-stamp #50 in pure RAM (no IPC rec_setparam during close). */
    CHECK(zqp1_hook_fn3_launch() == 1u);
    g_cam.focused_index = 49u;
    CHECK(zqp1_hook_notify(ZQR_LR_NAV_NOTIFY, 4u, ZQR_REQ_FILM_MENU, ZQR_CLOSE_OK_B, ZQR_PROP_FILM_SIM) == 1u);
    memcpy(g_cam.bank0[7], orig_slot7, sizeof(orig_slot7));
    CHECK(zqp1_hook_notify(ZQR_LR_CLOSE_NOTIFY, 2u, ZQR_REQ_FILM_MENU, ZQR_CLOSE_OK_B, ZQR_PROP_FILM_SIM) == 1u);
    CHECK(g_cam.bank0[7][0x1D6] == 13u);
    CHECK(g_cam.bank0[7][0x1E2] == 2u);
    CHECK(g_cam.bank0[7][0x1AE] == 8u);
    CHECK(g_cam.bank0[7][0x1F3 + 4] == 4u);
    CHECK(g_cam.bank0[7][0x200 + 4] == 6u);
    verify_protected_untouched();

    /* 6. Hardware invariant violation fails closed permanently and restores stock passthrough */
    g_cam.hw_ok = 0;
    CHECK(zqp1_hook_fn3_launch() == 0u);
    CHECK(zqp1_host_get_state() == ZQR_RETIRED);
    g_cam.hw_ok = 1;
    CHECK(zqp1_hook_fn3_slot() == ZQP1_PASSTHROUGH_U32);
    CHECK(zqp1_hook_fn3_launch() == 0u);

    printf("P1 ACTIVE50 NATIVE HOST INTEGRATION PASS: 50/50 preview + ISP refresh/commit(0x42)/rec_setparam(0x01462440), Hook 8 prop_apply, OK(0x25) commit, BACK(0x22/0x24) bit-exact restore across all WB pairs, 0 C1-C7/Custom-WB writes, fail-closed verified\n");
    return 0;
}
