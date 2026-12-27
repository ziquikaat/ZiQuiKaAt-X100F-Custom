#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "x100f_p2_filmsim.h"

static uint16_t rd_u16(const uint8_t *b, uint32_t off) {
    return (uint16_t)((uint32_t)b[off] | ((uint32_t)b[off + 1u] << 8));
}

static int16_t rd_s16(const uint8_t *b, uint32_t off) {
    return (int16_t)rd_u16(b, off);
}

static void wr_u16(uint8_t *b, uint32_t off, uint16_t v) {
    b[off] = (uint8_t)(v & 0xFFu);
    b[off + 1u] = (uint8_t)((v >> 8) & 0xFFu);
}

static void wr_u32(uint8_t *b, uint32_t off, uint32_t v) {
    b[off] = (uint8_t)(v & 0xFFu);
    b[off + 1u] = (uint8_t)((v >> 8) & 0xFFu);
    b[off + 2u] = (uint8_t)((v >> 16) & 0xFFu);
    b[off + 3u] = (uint8_t)((v >> 24) & 0xFFu);
}

/* Synthetic monotonic 28-pt 14-bit base curve matching stock 0..16383 shape
 * for BOTH Still JPEG (0x008A..0x032C) and Live View (0x133C..0x14A8) blocks. */
static void init_mock_isp(uint8_t out[0x1674], uint8_t in[0x180]) {
    uint32_t i;
    memset(out, 0, 0x1674);
    memset(in, 0, 0x180);

    in[ZQP2_IN_OFF_FILMSIM] = 0u; /* PROVIA base */
    in[ZQP2_IN_OFF_COLOR] = 4u;   /* Color 0 (neutral = 128/128) */
    /* LV compiled bits: Tone22(0x4) | CCM(0x8) | Gamma(0x10) | CbCr(0x40) | CL(0x400) */
    wr_u32(in, ZQP2_IN_OFF_LV_MASK, 0x045Cu);

    /* Still JPEG block */
    out[ZQP2_ISP_OFF_TONE22_EN] = 2u;
    for (i = 0u; i < 22u; i++) {
        wr_u16(out, ZQP2_ISP_OFF_TONE22 + i * 2u, 512u);
    }

    out[ZQP2_ISP_OFF_CCM_EN] = 1u;
    wr_u16(out, ZQP2_ISP_OFF_CCM + 0u, 1024u);
    wr_u16(out, ZQP2_ISP_OFF_CCM + 8u, 1024u);
    wr_u16(out, ZQP2_ISP_OFF_CCM + 16u, 1024u);

    for (i = 0u; i < 28u; i++) {
        uint16_t v = (i == 27u) ? 16383u : (uint16_t)((i * 16383u) / 27u);
        wr_u16(out, ZQP2_ISP_OFF_GAMMA_R + i * 2u, v);
        wr_u16(out, ZQP2_ISP_OFF_GAMMA_G + i * 2u, v);
        wr_u16(out, ZQP2_ISP_OFF_GAMMA_B + i * 2u, v);
    }

    out[ZQP2_ISP_OFF_CBCR_EN] = 1u;
    wr_u16(out, ZQP2_ISP_OFF_CBCR_M00, 1024u);
    wr_u16(out, ZQP2_ISP_OFF_CBCR_M11, 1024u);

    out[ZQP2_ISP_OFF_CL_EN] = 1u;
    for (i = 0u; i < 5u; i++) {
        wr_u16(out, ZQP2_ISP_OFF_CL_PAIRS + i * 4u + 2u, 256u);
    }

    /* Live View / Video block (r6 = out + 0x1338) */
    for (i = 0u; i < 22u; i++) {
        wr_u16(out, ZQP2_LV_OFF_TONE22 + i * 2u, 512u);
    }

    out[ZQP2_LV_OFF_CCM_EN] = 1u;
    wr_u16(out, ZQP2_LV_OFF_CCM + 0u, 1024u);
    wr_u16(out, ZQP2_LV_OFF_CCM + 8u, 1024u);
    wr_u16(out, ZQP2_LV_OFF_CCM + 16u, 1024u);

    for (i = 0u; i < 28u; i++) {
        uint16_t v = (i == 27u) ? 16383u : (uint16_t)((i * 16383u) / 27u);
        wr_u16(out, ZQP2_LV_OFF_GAMMA_R + i * 2u, v);
        wr_u16(out, ZQP2_LV_OFF_GAMMA_G + i * 2u, v);
        wr_u16(out, ZQP2_LV_OFF_GAMMA_B + i * 2u, v);
    }

    out[ZQP2_LV_OFF_CBCR_EN] = 1u;
    wr_u16(out, ZQP2_LV_OFF_CBCR_M00, 1024u);
    wr_u16(out, ZQP2_LV_OFF_CBCR_M11, 1024u);

    out[ZQP2_LV_OFF_CL_EN] = 1u;
    for (i = 0u; i < 5u; i++) {
        wr_u16(out, ZQP2_LV_OFF_CL_PAIRS + i * 4u + 2u, 256u);
    }
}

static void test_profiles_math_invariants(void) {
    uint8_t id;
    for (id = 1u; id <= ZQP2_BUILTIN_SIM_COUNT; id++) {
        const zqp2_isp_profile *p = zqp2_get_profile(id);
        int r;
        assert(p != NULL);
        /* Every 3x3 CCM row MUST sum to exact 1024 (neutral gray preserved). */
        for (r = 0; r < 3; r++) {
            int sum = (int)p->ccm[r * 3] + (int)p->ccm[r * 3 + 1] + (int)p->ccm[r * 3 + 2];
            assert(sum == 1024);
        }
        /* Gamma endpoints must keep exact black=0, white=16383 deltas == 0. */
        assert(p->gamma_luma_delta[0] == 0 && p->gamma_luma_delta[27] == 0);
        assert(p->gamma_r_split[0] == 0 && p->gamma_r_split[27] == 0);
        assert(p->gamma_b_split[0] == 0 && p->gamma_b_split[27] == 0);
        /* Y-knees strictly ascending */
        assert(p->cl_knees[0] < p->cl_knees[1] &&
               p->cl_knees[1] < p->cl_knees[2] &&
               p->cl_knees[2] < p->cl_knees[3]);
    }
    assert(zqp2_get_profile(0u) == NULL);
    assert(zqp2_get_profile(ZQP2_BUILTIN_SIM_COUNT + 1u) == NULL);
}

static void test_stock_noop_and_non_provia_guard(void) {
    uint8_t out[0x1674], snap[0x1674], in[0x180];
    init_mock_isp(out, in);
    memcpy(snap, out, sizeof(out));

    /* g_zqp2_custom_sim == 0: 100% bit-identical */
    g_zqp2_custom_sim = ZQP2_SIM_NONE;
    zqp2_apply_still_isp(out, in);
    zqp2_apply_lv_isp(out, in, 0x045Cu);
    assert(memcmp(out, snap, sizeof(out)) == 0);

    /* Non-PROVIA FilmSim (e.g. ACROS=10 or Velvia=5): untouched even if custom_sim set */
    g_zqp2_custom_sim = ZQP2_SIM_CLASSIC_NEG;
    in[ZQP2_IN_OFF_FILMSIM] = 10u;
    zqp2_apply_still_isp(out, in);
    zqp2_apply_lv_isp(out, in, 0x045Cu);
    assert(memcmp(out, snap, sizeof(out)) == 0);

    /* Isolation: zqp2_apply_still_isp updates Still ONLY (LV untouched) */
    in[ZQP2_IN_OFF_FILMSIM] = 0u;
    zqp2_apply_still_isp(out, in);
    assert(memcmp(out + ZQP2_ISP_OFF_CCM, snap + ZQP2_ISP_OFF_CCM, 18u) != 0);
    assert(memcmp(out + 0x1338u, snap + 0x1338u, 0x180u) == 0);

    /* WB-only LV update (lv_mask == 1): leaves LV color blocks untouched */
    zqp2_apply_lv_isp(out, in, 0x0001u);
    assert(memcmp(out + 0x1338u, snap + 0x1338u, 0x180u) == 0);

    /* Isolation: zqp2_apply_lv_isp updates LV ONLY (Still untouched) */
    init_mock_isp(out, in);
    memcpy(snap, out, sizeof(out));
    zqp2_apply_lv_isp(out, in, 0x045Cu);
    assert(memcmp(out, snap, 0x0400u) == 0);
    assert(memcmp(out + ZQP2_LV_OFF_CCM, snap + ZQP2_LV_OFF_CCM, 18u) != 0);

    g_zqp2_custom_sim = ZQP2_SIM_NONE;
}

static void test_all_five_hardware_profiles(void) {
    uint8_t id;
    for (id = 1u; id <= ZQP2_BUILTIN_SIM_COUNT; id++) {
        uint8_t out[0x1674], in[0x180];
        uint32_t i;
        uint16_t pr = 0u, pg = 0u, pb = 0u;
        init_mock_isp(out, in);

        g_zqp2_custom_sim = id;
        zqp2_apply_still_isp(out, in);
        zqp2_apply_lv_isp(out, in, 0x045Cu);

        /* Verify Still JPEG and Live View blocks match bit-for-bit across all 5 stages! */
        assert(memcmp(out + ZQP2_ISP_OFF_CCM, out + ZQP2_LV_OFF_CCM, 18u) == 0);
        assert(memcmp(out + ZQP2_ISP_OFF_GAMMA_R, out + ZQP2_LV_OFF_GAMMA_R, 56u) == 0);
        assert(memcmp(out + ZQP2_ISP_OFF_GAMMA_G, out + ZQP2_LV_OFF_GAMMA_G, 56u) == 0);
        assert(memcmp(out + ZQP2_ISP_OFF_GAMMA_B, out + ZQP2_LV_OFF_GAMMA_B, 56u) == 0);
        assert(memcmp(out + ZQP2_ISP_OFF_TONE22, out + ZQP2_LV_OFF_TONE22, 44u) == 0);
        assert(memcmp(out + ZQP2_ISP_OFF_CBCR_M00, out + ZQP2_LV_OFF_CBCR_M00, 8u) == 0);
        assert(memcmp(out + ZQP2_ISP_OFF_CL_KNEES, out + ZQP2_LV_OFF_CL_KNEES, 4u) == 0);
        assert(memcmp(out + ZQP2_ISP_OFF_CL_PAIRS, out + ZQP2_LV_OFF_CL_PAIRS, 20u) == 0);

        /* Verify strict monotonicity and endpoints on all 3 independent RGB curves */
        assert(rd_u16(out, ZQP2_ISP_OFF_GAMMA_R) == 0u);
        assert(rd_u16(out, ZQP2_ISP_OFF_GAMMA_G) == 0u);
        assert(rd_u16(out, ZQP2_ISP_OFF_GAMMA_B) == 0u);
        assert(rd_u16(out, ZQP2_ISP_OFF_GAMMA_R + 27u * 2u) == 16383u);
        assert(rd_u16(out, ZQP2_ISP_OFF_GAMMA_G + 27u * 2u) == 16383u);
        assert(rd_u16(out, ZQP2_ISP_OFF_GAMMA_B + 27u * 2u) == 16383u);
        for (i = 0u; i < 28u; i++) {
            uint16_t r = rd_u16(out, ZQP2_ISP_OFF_GAMMA_R + i * 2u);
            uint16_t g = rd_u16(out, ZQP2_ISP_OFF_GAMMA_G + i * 2u);
            uint16_t b = rd_u16(out, ZQP2_ISP_OFF_GAMMA_B + i * 2u);
            assert(r >= pr && r <= 16383u);
            assert(g >= pg && g <= 16383u);
            assert(b >= pb && b <= 16383u);
            pr = r; pg = g; pb = b;
        }

        /* Verify 22-pt tone curve stayed in valid Q9 range [64..4095] */
        for (i = 0u; i < 22u; i++) {
            uint16_t t = rd_u16(out, ZQP2_ISP_OFF_TONE22 + i * 2u);
            assert(t >= 64u && t <= 4095u);
        }

        /* Every profile must roll off bright highlight chroma (cl_gain[4] <= 1.0x) */
        assert(rd_u16(out, ZQP2_ISP_OFF_CL_PAIRS + 4u * 4u + 2u) <= 256u);

        /* Signature color-science sanity checks (Still JPEG + Live View) */
        if (id == ZQP2_SIM_CLASSIC_NEG) {
            assert(rd_u16(out, ZQP2_ISP_OFF_GAMMA_R + 4u * 2u) <
                   rd_u16(out, ZQP2_ISP_OFF_GAMMA_B + 4u * 2u));
            assert(rd_u16(out, ZQP2_ISP_OFF_GAMMA_R + 16u * 2u) >
                   rd_u16(out, ZQP2_ISP_OFF_GAMMA_B + 16u * 2u));
        } else if (id == ZQP2_SIM_ETERNA) {
            assert(rd_s16(out, ZQP2_ISP_OFF_CBCR_M00) < 850);
            assert(rd_s16(out, ZQP2_ISP_OFF_CBCR_M11) < 850);
            assert(rd_u16(out, ZQP2_ISP_OFF_TONE22 + 0u) > 512u);
            assert(rd_u16(out, ZQP2_ISP_OFF_TONE22 + 14u * 2u) < 512u);
        } else if (id == ZQP2_SIM_BLEACH_BYPASS) {
            assert(rd_s16(out, ZQP2_ISP_OFF_CBCR_M00) < 650);
            assert(rd_s16(out, ZQP2_ISP_OFF_CBCR_M11) < 680);
            assert(rd_u16(out, ZQP2_ISP_OFF_TONE22 + 0u) < 512u);
        } else if (id == ZQP2_SIM_NOSTALGIC_NEG) {
            assert(rd_u16(out, ZQP2_ISP_OFF_GAMMA_R + 15u * 2u) >
                   rd_u16(out, ZQP2_ISP_OFF_GAMMA_B + 15u * 2u));
        }
    }

    /* Color knob (-4..+4) scales BOTH Still JPEG and Live View 2x2 Cb/Cr monotonically */
    {
        uint8_t out_lo[0x1674], out_mid[0x1674], out_hi[0x1674], in[0x180];
        g_zqp2_custom_sim = ZQP2_SIM_CLASSIC_NEG;
        init_mock_isp(out_lo, in);  in[ZQP2_IN_OFF_COLOR] = 0u; zqp2_apply_still_isp(out_lo, in);  zqp2_apply_lv_isp(out_lo, in, 0x045Cu);
        init_mock_isp(out_mid, in); in[ZQP2_IN_OFF_COLOR] = 4u; zqp2_apply_still_isp(out_mid, in); zqp2_apply_lv_isp(out_mid, in, 0x045Cu);
        init_mock_isp(out_hi, in);  in[ZQP2_IN_OFF_COLOR] = 8u; zqp2_apply_still_isp(out_hi, in);  zqp2_apply_lv_isp(out_hi, in, 0x045Cu);
        assert(rd_s16(out_lo, ZQP2_ISP_OFF_CBCR_M00) < rd_s16(out_mid, ZQP2_ISP_OFF_CBCR_M00));
        assert(rd_s16(out_mid, ZQP2_ISP_OFF_CBCR_M00) < rd_s16(out_hi, ZQP2_ISP_OFF_CBCR_M00));
        assert(rd_s16(out_lo, ZQP2_ISP_OFF_CBCR_M11) < rd_s16(out_mid, ZQP2_ISP_OFF_CBCR_M11));
        assert(rd_s16(out_mid, ZQP2_ISP_OFF_CBCR_M11) < rd_s16(out_hi, ZQP2_ISP_OFF_CBCR_M11));
        assert(rd_s16(out_lo, ZQP2_LV_OFF_CBCR_M00) < rd_s16(out_mid, ZQP2_LV_OFF_CBCR_M00));
        assert(rd_s16(out_mid, ZQP2_LV_OFF_CBCR_M00) < rd_s16(out_hi, ZQP2_LV_OFF_CBCR_M00));
        assert(rd_s16(out_lo, ZQP2_LV_OFF_CBCR_M11) < rd_s16(out_mid, ZQP2_LV_OFF_CBCR_M11));
        assert(rd_s16(out_mid, ZQP2_LV_OFF_CBCR_M11) < rd_s16(out_hi, ZQP2_LV_OFF_CBCR_M11));
    }
    g_zqp2_custom_sim = ZQP2_SIM_NONE;
}

static uint16_t test_crc16(const uint8_t *d, uint32_t len) {
    uint16_t c = 0xFFFFu;
    uint32_t i;
    for (i = 0u; i < len; i++) {
        uint8_t b;
        c ^= (uint16_t)((uint16_t)d[i] << 8);
        for (b = 0u; b < 8u; b++) c = (c & 0x8000u) ? (uint16_t)((c << 1) ^ 0x1021u) : (uint16_t)(c << 1);
    }
    return c;
}

static void test_isp_blob_loader_and_color_chrome(void) {
    uint8_t blob[ZQP2_ISP_BLOB_SIZE];
    const zqp2_isp_profile *orig = zqp2_get_profile(ZQP2_SIM_CLASSIC_NEG);
    uint32_t i, off = 8u;
    assert(orig != NULL);

    /* Pack current Classic Neg profile into valid ZQI1 blob with modified cbcr_m00 = 850 */
    memset(blob, 0, sizeof(blob));
    blob[0] = 'Z'; blob[1] = 'Q'; blob[2] = 'I'; blob[3] = '1';
    wr_u16(blob, 4u, 1u);
    for (i = 0u; i < 9u; i++, off += 2u) wr_u16(blob, off, (uint16_t)orig->ccm[i]);
    wr_u16(blob, off, (uint16_t)850); off += 2u;
    wr_u16(blob, off, (uint16_t)orig->cbcr_m01); off += 2u;
    wr_u16(blob, off, (uint16_t)orig->cbcr_m10); off += 2u;
    wr_u16(blob, off, (uint16_t)orig->cbcr_m11); off += 2u;
    for (i = 0u; i < 4u; i++, off++) blob[off] = orig->cl_knees[i];
    for (i = 0u; i < 5u; i++, off += 2u) wr_u16(blob, off, (uint16_t)orig->cl_off[i]);
    for (i = 0u; i < 5u; i++, off += 2u) wr_u16(blob, off, orig->cl_gain[i]);
    for (i = 0u; i < 28u; i++, off++) blob[off] = (uint8_t)orig->gamma_luma_delta[i];
    for (i = 0u; i < 28u; i++, off++) blob[off] = (uint8_t)orig->gamma_r_split[i];
    for (i = 0u; i < 28u; i++, off++) blob[off] = (uint8_t)orig->gamma_b_split[i];
    for (i = 0u; i < 22u; i++, off++) blob[off] = (uint8_t)orig->tone22_delta[i];
    assert(off == ZQP2_ISP_BLOB_SIZE);
    wr_u16(blob, 6u, test_crc16(blob + 8u, ZQP2_ISP_BLOB_SIZE - 8u));

    /* Built-in baked slots 1..5 MUST remain immutable */
    assert(zqp2_load_isp_blob(ZQP2_SIM_CLASSIC_NEG, blob, sizeof(blob)) == 0);

    /* Corrupt CRC on SD slot 6 must be rejected */
    blob[6] ^= 0xFFu;
    assert(zqp2_load_isp_blob(ZQP2_SIM_SD_FIRST, blob, sizeof(blob)) == 0);
    blob[6] ^= 0xFFu;

    /* Valid blob appends cleanly into SD slot 6 without touching baked NC */
    assert(zqp2_load_isp_blob(ZQP2_SIM_SD_FIRST, blob, sizeof(blob)) == 1);
    assert(g_zqp2_sd_sim_count == 1u);
    assert(zqp2_get_profile(ZQP2_SIM_SD_FIRST)->cbcr_m00 == 850);
    assert(zqp2_get_profile(ZQP2_SIM_CLASSIC_NEG)->cbcr_m00 == orig->cbcr_m00);

    /* Color Chrome Blue/Red deepens CCM while keeping row sums == 1024 and LV == Still parity */
    {
        uint8_t out[0x1674], in[0x180];
        init_mock_isp(out, in);
        g_zqp2_custom_sim = ZQP2_SIM_NONE;
        g_zqp2_chrome_blue = 2u;
        g_zqp2_chrome_red = 1u;
        zqp2_apply_still_isp(out, in);
        zqp2_apply_lv_isp(out, in, 0x045Cu);
        assert(rd_s16(out, ZQP2_ISP_OFF_CCM + 0u) + rd_s16(out, ZQP2_ISP_OFF_CCM + 2u) + rd_s16(out, ZQP2_ISP_OFF_CCM + 4u) == 1024);
        assert(rd_s16(out, ZQP2_ISP_OFF_CCM + 12u) + rd_s16(out, ZQP2_ISP_OFF_CCM + 14u) + rd_s16(out, ZQP2_ISP_OFF_CCM + 16u) == 1024);
        assert(memcmp(out + ZQP2_ISP_OFF_CCM, out + ZQP2_LV_OFF_CCM, 18u) == 0);
        assert(rd_u16(out, ZQP2_ISP_OFF_CL_PAIRS + 4u * 4u + 2u) < 256u);
        g_zqp2_chrome_blue = 0u;
        g_zqp2_chrome_red = 0u;
    }
}

int main(void) {
    test_profiles_math_invariants();
    test_stock_noop_and_non_provia_guard();
    test_all_five_hardware_profiles();
    test_isp_blob_loader_and_color_chrome();
    puts("test_x100f_p2_filmsim: ALL PASS");
    return 0;
}
