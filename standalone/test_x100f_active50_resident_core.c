#include "x100f_active50_resident_core.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    zq_color_state cam;
    int lease_ok;
    int pin_ok;
    int fail_refresh;
    int fail_write;
    int corrupt_protected_on_next_read;
    unsigned write_calls;
    unsigned refresh_calls;
    uint32_t expected_epoch;
    const uint8_t *expected_pack;
    size_t expected_len;
} mock_env;

static int mock_pin(void *ctx, const uint8_t *p, size_t n, uint32_t epoch) {
    mock_env *e = (mock_env *)ctx;
    return (e->pin_ok && p == e->expected_pack && n == e->expected_len &&
            epoch == e->expected_epoch)
               ? 0
               : -1;
}

static int mock_lease(void *ctx) {
    mock_env *e = (mock_env *)ctx;
    return e->lease_ok ? 0 : -1;
}

static int mock_read(void *ctx, zq_color_state *out) {
    mock_env *e = (mock_env *)ctx;
    *out = e->cam;
    if (e->corrupt_protected_on_next_read) {
        out->protected_digest[0] ^= 0xFFu;
        e->corrupt_protected_on_next_read = 0;
    }
    return 0;
}

static int mock_write(void *ctx, const zq_color_state *in) {
    mock_env *e = (mock_env *)ctx;
    e->write_calls++;
    if (e->fail_write) return -1;
    if (memcmp(in->protected_digest, e->cam.protected_digest, ZQ_PROTECTED_DIGEST) != 0) {
        return -1;
    }
    memcpy(e->cam.fields, in->fields, sizeof(e->cam.fields));
    memcpy(e->cam.wb, in->wb, sizeof(e->cam.wb));
    e->cam.manual_kelvin = in->manual_kelvin;
    return 0;
}

static int mock_refresh(void *ctx, const zqx100f_intent *intent) {
    mock_env *e = (mock_env *)ctx;
    if (!intent || intent->count == 0u) return -1;
    e->refresh_calls++;
    return e->fail_refresh ? -1 : 0;
}

static void init_baseline(zq_color_state *s) {
    static const uint8_t neutral[ZQ_ACTIVE_FIELDS] = {
        0u, 0u, 0u, 0u, 8u, 8u, 8u, 8u, 8u,
        (uint8_t)ZQ_WB_BIAS, (uint8_t)ZQ_WB_BIAS, 0u, 0u
    };
    unsigned i;
    memset(s, 0, sizeof(*s));
    memcpy(s->fields, neutral, sizeof(neutral));
    for (i = 0; i < ZQ_STOCK_WB_MODES; i++) {
        s->wb[i][0] = (uint8_t)ZQ_WB_BIAS;
        s->wb[i][1] = (uint8_t)ZQ_WB_BIAS;
    }
    s->manual_kelvin = 5000u;
    for (i = 0; i < ZQ_PROTECTED_DIGEST; i++) {
        s->protected_digest[i] = (uint8_t)(0xA0u + i);
    }
    s->protected_verified = 1u;
}

static uint8_t *load_file(const char *path, size_t *out_len) {
    FILE *fp = fopen(path, "rb");
    long sz;
    uint8_t *buf;
    if (!fp) return NULL;
    if (fseek(fp, 0, SEEK_END) != 0) { fclose(fp); return NULL; }
    sz = ftell(fp);
    if (sz <= 0 || fseek(fp, 0, SEEK_SET) != 0) { fclose(fp); return NULL; }
    buf = (uint8_t *)malloc((size_t)sz);
    if (!buf) { fclose(fp); return NULL; }
    if (fread(buf, 1, (size_t)sz, fp) != (size_t)sz) {
        free(buf);
        fclose(fp);
        return NULL;
    }
    fclose(fp);
    *out_len = (size_t)sz;
    return buf;
}

#define CHECK(cond) do { if (!(cond)) { fprintf(stderr, "FAIL line %d: %s\n", __LINE__, #cond); return 1; } } while (0)

int main(int argc, char **argv) {
    size_t pack_len = 0;
    uint8_t *pack;
    uint8_t *bad_pack;
    mock_env env;
    zqr_port port;
    zqr_resident res;
    uint32_t desc = 0, avail = 99, tok = 0;
    zq_color_state after_ok50;
    unsigned i;

    if (argc != 2) {
        fprintf(stderr, "usage: %s <host-extended-50.zqf>\n", argv[0]);
        return 2;
    }
    pack = load_file(argv[1], &pack_len);
    CHECK(pack != NULL && pack_len == 4816u);

    memset(&env, 0, sizeof(env));
    init_baseline(&env.cam);
    env.lease_ok = 1;
    env.pin_ok = 1;
    env.expected_epoch = 42u;
    env.expected_pack = pack;
    env.expected_len = pack_len;

    memset(&port, 0, sizeof(port));
    port.context = &env;
    port.lease_check = mock_lease;
    port.color.context = &env;
    port.color.read = mock_read;
    port.color.write = mock_write;
    port.refresh_live_view = mock_refresh;

    /* 1. Reject RO/XN 0x41000100 descriptor handle & unaligned handle */
    port.private_desc_handle = UINT32_C(0x41000100);
    CHECK(zqr_init(&res, pack, pack_len, 42u, &env, mock_pin, &port) == ZQR_ERR_INVALID);
    port.private_desc_handle = UINT32_C(0x00105002);
    CHECK(zqr_init(&res, pack, pack_len, 42u, &env, mock_pin, &port) == ZQR_ERR_INVALID);

    /* 2. Reject corrupted pack */
    port.private_desc_handle = UINT32_C(0x00106000);
    bad_pack = (uint8_t *)malloc(pack_len);
    CHECK(bad_pack != NULL);
    memcpy(bad_pack, pack, pack_len);
    bad_pack[pack_len - 1] ^= 0x01u;
    env.expected_pack = bad_pack;
    CHECK(zqr_init(&res, bad_pack, pack_len, 42u, &env, mock_pin, &port) == ZQR_ERR_INVALID);
    free(bad_pack);
    env.expected_pack = pack;

    /* 3. Clean init with real active-50 ZQF2 pack */
    CHECK(zqr_init(&res, pack, pack_len, 42u, &env, mock_pin, &port) == ZQR_OK);
    CHECK(res.count == 50u && res.state == ZQR_READY);

    /* 4. Closed state passes every hook through to stock untouched */
    CHECK(zqr_hook_lookup_desc(&res, ZQR_LR_LOOKUP_DESC, ZQR_REQ_FILM_MENU, &desc) == ZQR_PASSTHROUGH_STOCK);
    CHECK(zqr_hook_availability(&res, ZQR_LR_AVAILABILITY, ZQR_PROP_FILM_SIM, ZQR_TOKEN_BASE, &avail) == ZQR_PASSTHROUGH_STOCK);
    CHECK(zqr_hook_current_token(&res, ZQR_LR_CURRENT_TOKEN, 1u, 1u, ZQR_REQ_FILM_MENU, ZQR_PROP_FILM_SIM, &tok) == ZQR_PASSTHROUGH_STOCK);
    CHECK(zqr_hook_notify_entry(&res, ZQR_LR_NAV_NOTIFY, 0u) == ZQR_PASSTHROUGH_STOCK);

    /* 5. Fn3 Open -> all 50 rows available -> preview all 50 -> OK #50 */
    CHECK(zqr_fn3_open(&res) == ZQR_OK);
    CHECK(zqr_hook_lookup_desc(&res, ZQR_LR_LOOKUP_DESC, ZQR_REQ_FILM_MENU, &desc) == ZQR_HANDLED_SKIP_STOCK);
    CHECK(desc == port.private_desc_handle);
    /* Wrong LR passes through */
    CHECK(zqr_hook_lookup_desc(&res, UINT32_C(0x01360000), ZQR_REQ_FILM_MENU, &desc) == ZQR_PASSTHROUGH_STOCK);

    CHECK(zqr_hook_current_token(&res, ZQR_LR_CURRENT_TOKEN, 1u, 1u, ZQR_REQ_FILM_MENU, ZQR_PROP_FILM_SIM, &tok) == ZQR_HANDLED_SKIP_STOCK);
    CHECK(tok == ZQR_TOKEN_BASE + 0u);

    for (i = 0; i < 50u; i++) {
        CHECK(zqr_hook_availability(&res, ZQR_LR_AVAILABILITY, ZQR_PROP_FILM_SIM, ZQR_TOKEN_BASE + i, &avail) == ZQR_HANDLED_SKIP_STOCK);
        CHECK(avail == 0u);
    }
    /* Out-of-bounds token rejected */
    CHECK(zqr_hook_availability(&res, ZQR_LR_AVAILABILITY, ZQR_PROP_FILM_SIM, ZQR_TOKEN_BASE + 50u, &avail) == ZQR_ERR_INVALID);

    /* Navigate & Live View preview all 50 Pink & Pastel recipes */
    for (i = 0; i < 50u; i++) {
        CHECK(zqr_hook_notify_entry(&res, ZQR_LR_NAV_NOTIFY, i) == ZQR_HANDLED_SKIP_STOCK);
        CHECK(res.focused_index == i);
    }
    CHECK(env.refresh_calls == 50u);

    /* OK commits recipe #50 (index 49) without writing C1-C7 */
    CHECK(zqr_arm_ok(&res) == ZQR_OK);
    CHECK(zqr_hook_notify_entry(&res, ZQR_LR_CLOSE_NOTIFY, 49u) == ZQR_HANDLED_SKIP_STOCK);
    CHECK(res.state == ZQR_READY && res.has_committed == 1u && res.committed_index == 49u);
    after_ok50 = env.cam;

    /* 6. Reopen Fn3 retains index 49, OPEN notify skips stock, preview index 0,
     *    then BACK (0x22) restores exact #50 state */
    CHECK(zqr_fn3_open(&res) == ZQR_OK);
    CHECK(zqr_hook_notify_entry_ex(&res, ZQR_LR_OPEN_NOTIFY, 0u, ZQR_CLOSE_OK_B) == ZQR_HANDLED_SKIP_STOCK);
    CHECK(zqr_hook_current_token(&res, ZQR_LR_CURRENT_TOKEN, 1u, 1u, ZQR_REQ_FILM_MENU, ZQR_PROP_FILM_SIM, &tok) == ZQR_HANDLED_SKIP_STOCK);
    CHECK(tok == ZQR_TOKEN_BASE + 49u);
    CHECK(zqr_hook_notify_entry_ex(&res, ZQR_LR_NAV_NOTIFY, 0u, ZQR_CLOSE_OK_B) == ZQR_HANDLED_SKIP_STOCK);
    CHECK(!zq_color_state_equal(&env.cam, &after_ok50));
    /* Hardware-proven BACK reason 0x22 => exact restore */
    CHECK(zqr_hook_notify_entry_ex(&res, ZQR_LR_CLOSE_NOTIFY, 0u, ZQR_CLOSE_BACK_A) == ZQR_HANDLED_SKIP_STOCK);
    CHECK(res.state == ZQR_READY);
    CHECK(zq_color_state_equal(&env.cam, &after_ok50));

    /* 6b. Native hardware-proven OK reason 0x25 commits directly without zqr_arm_ok */
    CHECK(zqr_fn3_open(&res) == ZQR_OK);
    CHECK(zqr_hook_notify_entry_ex(&res, ZQR_LR_NAV_NOTIFY, 12u, ZQR_CLOSE_OK_B) == ZQR_HANDLED_SKIP_STOCK);
    CHECK(zqr_hook_notify_entry_ex(&res, ZQR_LR_CLOSE_NOTIFY, 12u, ZQR_CLOSE_OK_B) == ZQR_HANDLED_SKIP_STOCK);
    CHECK(res.state == ZQR_READY && res.has_committed == 1u && res.committed_index == 12u);

    /* 6c. Immediate Fn3 -> OK (0x25) without scrolling applies focused recipe #13 cleanly */
    {
        unsigned before_refreshes = env.refresh_calls;
        CHECK(zqr_fn3_open(&res) == ZQR_OK);
        CHECK(res.focused_index == 12u && res.preview_dirty == 0u);
        CHECK(zqr_hook_notify_entry_ex(&res, ZQR_LR_CLOSE_NOTIFY, 12u, ZQR_CLOSE_OK_B) == ZQR_HANDLED_SKIP_STOCK);
        CHECK(res.state == ZQR_READY && env.refresh_calls == before_refreshes + 1u);
    }

    /* 6d. BACK reason 0x24 restores baseline cleanly */
    {
        zq_color_state saved = env.cam;
        CHECK(zqr_fn3_open(&res) == ZQR_OK);
        CHECK(zqr_hook_notify_entry_ex(&res, ZQR_LR_NAV_NOTIFY, 0u, ZQR_CLOSE_OK_B) == ZQR_HANDLED_SKIP_STOCK);
        CHECK(!zq_color_state_equal(&env.cam, &saved));
        CHECK(zqr_hook_notify_entry_ex(&res, ZQR_LR_CLOSE_NOTIFY, 0u, ZQR_CLOSE_BACK_B) == ZQR_HANDLED_SKIP_STOCK);
        CHECK(res.state == ZQR_READY && zq_color_state_equal(&env.cam, &saved));
    }

    /* 7. Refresh failure rolls back cleanly */
    CHECK(zqr_fn3_open(&res) == ZQR_OK);
    env.fail_refresh = 1;
    CHECK(zqr_hook_notify_entry(&res, ZQR_LR_NAV_NOTIFY, 5u) == ZQR_ERR_UNCERTAIN);
    /* Refresh failed on baseline restore too => retired fail-closed */
    CHECK(res.state == ZQR_RETIRED);
    CHECK(zqr_fn3_open(&res) == ZQR_ERR_RETIRED);

    /* 8. Protected digest mismatch during BACK retires session irreversibly */
    env.fail_refresh = 0;
    CHECK(zqr_init(&res, pack, pack_len, 42u, &env, mock_pin, &port) == ZQR_OK);
    CHECK(zqr_fn3_open(&res) == ZQR_OK);
    CHECK(zqr_hook_notify_entry(&res, ZQR_LR_NAV_NOTIFY, 3u) == ZQR_HANDLED_SKIP_STOCK);
    env.corrupt_protected_on_next_read = 1;
    CHECK(zqr_hook_notify_entry(&res, ZQR_LR_CLOSE_NOTIFY, 3u) == ZQR_ERR_UNCERTAIN);
    CHECK(res.state == ZQR_RETIRED);

    /* 9. Lease loss retires session even if lease appears to recover */
    CHECK(zqr_init(&res, pack, pack_len, 42u, &env, mock_pin, &port) == ZQR_OK);
    CHECK(zqr_fn3_open(&res) == ZQR_OK);
    env.lease_ok = 0;
    CHECK(zqr_hook_notify_entry(&res, ZQR_LR_NAV_NOTIFY, 1u) == ZQR_ERR_RETIRED);
    env.lease_ok = 1;
    CHECK(zqr_fn3_open(&res) == ZQR_ERR_RETIRED);

    free(pack);
    printf("ACTIVE50 LEAN RESIDENT CORE PASS: 50/50 preview, OK #50, BACK exact restore, RO/XN & fail-closed guards verified\n");
    return 0;
}
