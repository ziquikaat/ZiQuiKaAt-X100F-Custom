#include "x100f_p2_filmsim.h"

volatile uint8_t g_zqp2_custom_sim = ZQP2_SIM_NONE;
volatile uint8_t g_zqp2_sd_sim_count = 0u;
volatile uint8_t g_zqp2_lv_dirty = 0u;
volatile uint8_t g_zqp2_chrome_blue = 0u;
volatile uint8_t g_zqp2_chrome_red = 0u;

#ifdef __arm__
#define ZQP2_REGION_A        __attribute__((section(".bss.zqv2_region_a")))
#define ZQP2_REGION_A_RODATA __attribute__((section(".rodata.zqv2_region_a"), aligned(4)))
#else
#define ZQP2_REGION_A
#define ZQP2_REGION_A_RODATA
#endif

static zqp2_isp_profile g_zqp2_sd_profiles[ZQP2_SD_SIM_MAX] ZQP2_REGION_A;

/* Verified stock Color (-4..+4 -> idx 0..8) gain curve from ZQP2IQ.BIN
 * (0x01896FD4 -> 0x9FC6..0x9FCE), Q7 where 128 = 1.000x. */
static const uint8_t zqp2_color_gain_q7[9] = {
    102u, 109u, 115u, 122u, 128u, 134u, 141u, 147u, 154u
};

/* Five baked X-Processor Pro hardware ISP Film Simulation profiles (immutable .rodata,
 * hardware-verified v2.2 calibration). Every 3x3 CCM row sums to exact 1024. */
static const zqp2_isp_profile g_zqp2_profiles[ZQP2_BUILTIN_SIM_COUNT] ZQP2_REGION_A_RODATA = {
    /* 1: CLASSIC Neg. (tok 0x20) — v2.2 calibrated
     * Hard Superia-style S-curve, cool cyan-emerald shadows, brick-rust reds,
     * deep muted olive/emerald greens, restrained clean cyan-blue skies,
     * gentle highlight chroma roll-off (no orange blowout). */
    {
        /* 3x3 CCM (Q10, row sums = 1024) */
        {
            1125,  -38,  -63,
             -26, 1062,  -12,
              24, -128, 1128
        },
        /* 2x2 Cb/Cr (Q10): restrained Cb (0.84), rich brick Cr (1.11), subtle twist */
        860, 48, -56, 1135,
        /* 5-band Chroma-by-Luma: rich mids, smooth highlight desaturation roll-off */
        { 64u, 128u, 192u, 230u },
        { 80, 24, 0, -48, -160 },
        { 185u, 225u, 256u, 235u, 190u },
        /* gamma_luma_delta[28] (x32 in 14-bit): punchy shadows, crisp mid-highs, smooth shoulder */
        {
              0,  -4,  -9, -13, -17, -19, -20, -18,
            -14,  -9,  -3,   4,  11,  17,  20,  22,
             22,  20,  16,  12,   8,   5,   2,  -2,
             -4,  -4,  -2,   0
        },
        /* gamma_r_split[28] (x16): cool cyan-emerald shadows (-R), subtle creamy-warm highs (+R) */
        {
              0,  -6, -14, -20, -24, -24, -20, -15,
            -10,  -5,  -1,   3,   7,  10,  13,  15,
             16,  16,  14,  12,   9,   7,   5,   3,
              2,   1,   0,   0
        },
        /* gamma_b_split[28] (x16): cyan/emerald shadow lift (+B), gentle warm highlight roll (-B) */
        {
              0,   4,   9,  12,  14,  13,  10,   7,
              4,   1,  -2,  -5,  -8, -11, -13, -15,
            -15, -14, -12, -10,  -8,  -6,  -4,  -3,
             -2,  -1,   0,   0
        },
        /* tone22_delta[22] (x8 in Q9): shadow anchor + crisp midtone pop */
        {
             -6,  -6,  -5,  -4,  -3,  -2,  -1,   0,
              1,   2,   3,   3,   3,   2,   2,   1,
              0,  -1,  -1,  -1,   0,   0
        }
    },

    /* 2: ETERNA/CINEMA (tok 0x21) — v2.2 calibrated
     * Wide-DR cinema curve (open shadows without milky wash, soft rolled highlights),
     * subdued natural cinema saturation (~78%), clean creamy skin tones, subtle cool shadows. */
    {
        /* 3x3 CCM (Q10, row sums = 1024) */
        {
             978,   30,   16,
             -16, 1032,    8,
              20,  -84, 1088
        },
        /* 2x2 Cb/Cr (Q10): refined subdued cinema saturation (~0.77 / ~0.80) */
        788, -14, 12, 819,
        /* 5-band Chroma-by-Luma: clean mids, soft shadow & highlight roll-off */
        { 64u, 128u, 192u, 230u },
        { 48, 12, 0, -40, -144 },
        { 175u, 215u, 245u, 220u, 180u },
        /* gamma_luma_delta[28] (x32): open shadows (preserved black floor), flat mids, soft highs */
        {
              0,   6,  12,  17,  20,  22,  20,  17,
             13,   9,   4,   0,  -4,  -8, -11, -14,
            -18, -21, -23, -24, -24, -22, -19, -15,
            -11,  -7,  -3,   0
        },
        /* gamma_r_split[28] (x16): very subtle cool-teal shadows (-R), clean neutral-warm mids */
        {
              0,  -3,  -6,  -8,  -8,  -7,  -6,  -4,
             -2,  -1,   0,   1,   3,   4,   5,   5,
              4,   4,   3,   2,   1,   1,   0,   0,
              0,   0,   0,   0
        },
        /* gamma_b_split[28] (x16): gentle cool shadow lift (+B), soft warm roll (-B) */
        {
              0,   3,   6,   8,   9,   8,   6,   5,
              3,   1,   0,  -1,  -3,  -4,  -5,  -5,
             -5,  -4,  -4,  -3,  -2,  -2,  -1,  -1,
              0,   0,   0,   0
        },
        /* tone22_delta[22] (x8 in Q9): controlled shadow lift + smooth highlight compression */
        {
              5,   5,   5,   4,   3,   2,   1,   1,
              0,  -1,  -2,  -2,  -3,  -3,  -4,  -4,
             -4,  -3,  -3,  -2,  -1,   0
        }
    },

    /* 3: ETERNA BLEACH BYPASS (tok 0x22) — v2.2 calibrated
     * Silver-retention cinema stock: stark high contrast S-curve + true ~50% muted
     * earthy saturation (fixing v2.1's over-desaturation), deep metallic shadows. */
    {
        /* 3x3 CCM (Q10, row sums = 1024) */
        {
             958,   46,   20,
               6, 1010,    8,
              24,  -40, 1040
        },
        /* 2x2 Cb/Cr (Q10): authentic ~50% silver-retention saturation (0.57 / 0.61) */
        584, -10, 12, 625,
        /* 5-band Chroma-by-Luma: retains earthy midtone color, rolls off extremes */
        { 64u, 128u, 192u, 230u },
        { 40, 0, 0, -56, -176 },
        { 165u, 205u, 235u, 205u, 160u },
        /* gamma_luma_delta[28] (x32): hard silver-retention S-curve */
        {
              0,  -6, -13, -20, -26, -30, -30, -26,
            -20, -13,  -4,   6,  15,  23,  29,  33,
             34,  32,  28,  24,  19,  14,   9,   6,
              3,   1,   0,   0
        },
        /* gamma_r_split[28] (x16): subtle cool metallic shadow (-R), neutral-crisp highs */
        {
              0,  -3,  -6,  -8,  -9,  -8,  -7,  -5,
             -3,  -1,   0,   0,   1,   2,   2,   2,
              2,   2,   1,   1,   0,   0,   0,   0,
              0,   0,   0,   0
        },
        /* gamma_b_split[28] (x16): cool steely shadows (+B) */
        {
              0,   3,   6,   8,   9,   8,   6,   4,
              3,   1,   0,  -1,  -2,  -2,  -2,  -2,
             -2,  -1,  -1,   0,   0,   0,   0,   0,
              0,   0,   0,   0
        },
        /* tone22_delta[22] (x8 in Q9): deep shadow crush + bright mid-high punch */
        {
             -8,  -8,  -7,  -6,  -5,  -4,  -2,   0,
              2,   3,   4,   5,   5,   4,   4,   3,
              2,   1,   0,   0,   0,   0
        }
    },

    /* 4: NOSTALGIC Neg. (tok 0x23) — v2.2 calibrated
     * 1970s American New Color print aesthetic: refined creamy amber highlights
     * (without heavy yellow cast), rich open shadows, clean deep blues, earthy reds. */
    {
        /* 3x3 CCM (Q10, row sums = 1024) */
        {
            1088,   32,  -96,
             -24, 1064,  -16,
              28, -144, 1140
        },
        /* 2x2 Cb/Cr (Q10): warm rich Cr (1.12), clean deep Cb (0.91) */
        932, -52, 60, 1147,
        /* 5-band Chroma-by-Luma: rich shadow/mid color, smooth creamy highlight roll-off */
        { 64u, 128u, 192u, 230u },
        { 80, 24, 0, -48, -160 },
        { 195u, 230u, 256u, 245u, 210u },
        /* gamma_luma_delta[28] (x32): open rich shadows + smooth tonal roll */
        {
              0,   4,   8,  10,  10,   8,   6,   4,
              2,   0,  -2,  -2,   0,   2,   4,   4,
              2,   0,  -3,  -6,  -8, -10, -10,  -8,
             -6,  -4,  -2,   0
        },
        /* gamma_r_split[28] (x16): subtle cool deep shadow, refined amber upper-mids/highs (+R) */
        {
              0,  -2,  -4,  -5,  -4,  -1,   2,   5,
              8,  11,  14,  17,  20,  22,  24,  24,
             24,  22,  20,  18,  15,  12,   9,   6,
              4,   2,   1,   0
        },
        /* gamma_b_split[28] (x16): subtle cool deep shadow (+B), refined amber highs (-B) */
        {
              0,   2,   5,   6,   4,   1,  -2,  -5,
             -9, -12, -15, -18, -21, -23, -25, -26,
            -26, -24, -22, -19, -16, -13, -10,  -7,
             -4,  -2,  -1,   0
        },
        /* tone22_delta[22] (x8 in Q9): gentle shadow openness + soft shoulder */
        {
              2,   2,   2,   1,   1,   0,   0,   0,
              0,   0,   0,   0,  -1,  -1,  -2,  -2,
             -2,  -2,  -1,  -1,   0,   0
        }
    },

    /* 5: REALA ACE (tok 0x24) — v2.2 calibrated
     * True-to-life faithful color reproduction (neutral reds/greens/blues, accurate skin)
     * paired with crisp, hard tonality and clean highlight chroma roll-off. */
    {
        /* 3x3 CCM (Q10, row sums = 1024) */
        {
            1045,  -45,   24,
             -38, 1086,  -24,
              24, -142, 1142
        },
        /* 2x2 Cb/Cr (Q10): faithful true-to-life saturation (0.95 / 0.99), near-zero twist */
        973, -10, 15, 1014,
        /* 5-band Chroma-by-Luma: faithful midtone saturation, clean highlight roll-off */
        { 64u, 128u, 192u, 230u },
        { 80, 32, 0, -48, -160 },
        { 200u, 232u, 256u, 240u, 200u },
        /* gamma_luma_delta[28] (x32): crisp deeper shadows + clean punchy upper-mids */
        {
              0,  -3,  -8, -12, -14, -15, -14, -12,
             -8,  -4,   0,   4,   8,  12,  14,  16,
             16,  14,  12,  10,   7,   4,   2,   0,
             -1,  -1,   0,   0
        },
        /* gamma_r_split[28] (x16): virtually neutral (trace skin warmth only) */
        {
              0,   0,  -1,  -1,  -1,   0,   0,   0,
              1,   1,   2,   2,   2,   2,   1,   1,
              0,   0,   0,   0,   0,   0,   0,   0,
              0,   0,   0,   0
        },
        /* gamma_b_split[28] (x16): virtually neutral */
        {
              0,   0,   1,   1,   1,   0,   0,   0,
             -1,  -1,  -2,  -2,  -2,  -1,  -1,   0,
              0,   0,   0,   0,   0,   0,   0,   0,
              0,   0,   0,   0
        },
        /* tone22_delta[22] (x8 in Q9): crisp shadow anchor + clean highlight pop */
        {
             -4,  -4,  -3,  -3,  -2,  -1,   0,   0,
              1,   2,   2,   3,   3,   2,   2,   1,
              1,   0,   0,   0,   0,   0
        }
    }
};

static uint16_t rd_u16(const uint8_t *buf, uint32_t off) {
    return (uint16_t)((uint32_t)buf[off] | ((uint32_t)buf[off + 1u] << 8));
}

static void wr_u16(uint8_t *buf, uint32_t off, uint16_t v) {
    buf[off] = (uint8_t)(v & 0xFFu);
    buf[off + 1u] = (uint8_t)((v >> 8) & 0xFFu);
}

static uint16_t clamp_u16(int32_t v, int32_t lo, int32_t hi) {
    if (v < lo) return (uint16_t)lo;
    if (v > hi) return (uint16_t)hi;
    return (uint16_t)v;
}

static int16_t scale_q7_s13(int32_t v, int32_t gain_q7) {
    int32_t s = (v * gain_q7 + (v >= 0 ? 64 : -64)) >> 7;
    if (s < -4096) s = -4096;
    if (s > 4095) s = 4095;
    return (int16_t)s;
}

static void apply_ccm(uint8_t *out, uint32_t off, const zqp2_isp_profile *p) {
    uint32_t i;
    for (i = 0u; i < 9u; i++) {
        wr_u16(out, off + i * 2u, (uint16_t)p->ccm[i]);
    }
}

static void apply_gamma(
    uint8_t *out,
    uint32_t off_r,
    uint32_t off_g,
    uint32_t off_b,
    const zqp2_isp_profile *p
) {
    uint32_t i;
    uint16_t prev_r = 0u;
    uint16_t prev_g = 0u;
    uint16_t prev_b = 0u;
    if (rd_u16(out, off_g + 27u * 2u) == 0u) return;
    for (i = 0u; i < 28u; i++) {
        int32_t base = (int32_t)rd_u16(out, off_g + i * 2u);
        uint16_t ur, ug, ub;
        if (i == 0u || i == 27u) {
            /* Preserve exact black floor (0) and white ceiling (0x3FFF). */
            ur = ug = ub = (uint16_t)base;
        } else {
            int32_t g = base + (int32_t)p->gamma_luma_delta[i] * 32;
            int32_t r = g + (int32_t)p->gamma_r_split[i] * 16;
            int32_t b = g + (int32_t)p->gamma_b_split[i] * 16;
            ur = clamp_u16(r, (int32_t)prev_r, 16382);
            ug = clamp_u16(g, (int32_t)prev_g, 16382);
            ub = clamp_u16(b, (int32_t)prev_b, 16382);
        }
        wr_u16(out, off_r + i * 2u, ur);
        wr_u16(out, off_g + i * 2u, ug);
        wr_u16(out, off_b + i * 2u, ub);
        prev_r = ur;
        prev_g = ug;
        prev_b = ub;
    }
}

static void apply_tone22(uint8_t *out, uint32_t off, const zqp2_isp_profile *p) {
    uint32_t i;
    for (i = 0u; i < 22u; i++) {
        int32_t v = (int32_t)rd_u16(out, off + i * 2u);
        v += (int32_t)p->tone22_delta[i] * 8;
        wr_u16(out, off + i * 2u, clamp_u16(v, 64, 4095));
    }
}

static void apply_cbcr(
    uint8_t *out,
    uint32_t off_m00,
    uint32_t off_m01,
    uint32_t off_m11,
    uint32_t off_m10,
    const zqp2_isp_profile *p,
    int32_t gain_q7
) {
    wr_u16(out, off_m00, (uint16_t)scale_q7_s13(p->cbcr_m00, gain_q7));
    wr_u16(out, off_m01, (uint16_t)scale_q7_s13(p->cbcr_m01, gain_q7));
    wr_u16(out, off_m11, (uint16_t)scale_q7_s13(p->cbcr_m11, gain_q7));
    wr_u16(out, off_m10, (uint16_t)scale_q7_s13(p->cbcr_m10, gain_q7));
}

static void apply_cl(
    uint8_t *out,
    uint32_t off_knees,
    uint32_t off_pairs,
    const zqp2_isp_profile *p
) {
    uint32_t i;
    for (i = 0u; i < 4u; i++) {
        out[off_knees + i] = p->cl_knees[i];
    }
    for (i = 0u; i < 5u; i++) {
        uint32_t off = off_pairs + i * 4u;
        wr_u16(out, off, (uint16_t)p->cl_off[i]);
        wr_u16(out, off + 2u, p->cl_gain[i]);
    }
}

static uint16_t crc16_ccitt(const uint8_t *data, uint32_t len) {
    uint16_t crc = 0xFFFFu;
    uint32_t i;
    for (i = 0u; i < len; i++) {
        uint8_t b;
        crc ^= (uint16_t)((uint16_t)data[i] << 8);
        for (b = 0u; b < 8u; b++) {
            crc = (crc & 0x8000u) ? (uint16_t)((crc << 1) ^ 0x1021u) : (uint16_t)(crc << 1);
        }
    }
    return crc;
}

int zqp2_load_isp_blob(uint8_t custom_sim_id, const uint8_t *buf, uint32_t len) {
    zqp2_isp_profile tmp;
    uint32_t i, off = 8u;
    uint16_t ver;
    if (custom_sim_id < ZQP2_SIM_SD_FIRST || custom_sim_id > ZQP2_SIM_SD_LAST) return 0;
    if (!buf || len < ZQP2_ISP_BLOB_SIZE) return 0;
    if (buf[0] != 'Z' || buf[1] != 'Q' || buf[2] != 'I') return 0;
    ver = rd_u16(buf, 4u);
    if (!((buf[3] == '1' && ver == 1u) || (buf[3] == '2' && ver == 2u))) return 0;
    if (rd_u16(buf, 6u) != crc16_ccitt(buf + 8u, ZQP2_ISP_BLOB_SIZE - 8u)) return 0;

    for (i = 0u; i < 9u; i++, off += 2u) tmp.ccm[i] = (int16_t)rd_u16(buf, off);
    tmp.cbcr_m00 = (int16_t)rd_u16(buf, off); off += 2u;
    tmp.cbcr_m01 = (int16_t)rd_u16(buf, off); off += 2u;
    tmp.cbcr_m10 = (int16_t)rd_u16(buf, off); off += 2u;
    tmp.cbcr_m11 = (int16_t)rd_u16(buf, off); off += 2u;
    for (i = 0u; i < 4u; i++, off++) tmp.cl_knees[i] = buf[off];
    for (i = 0u; i < 5u; i++, off += 2u) tmp.cl_off[i] = (int16_t)rd_u16(buf, off);
    for (i = 0u; i < 5u; i++, off += 2u) tmp.cl_gain[i] = rd_u16(buf, off);
    for (i = 0u; i < 28u; i++, off++) tmp.gamma_luma_delta[i] = (int8_t)buf[off];
    for (i = 0u; i < 28u; i++, off++) tmp.gamma_r_split[i] = (int8_t)buf[off];
    for (i = 0u; i < 28u; i++, off++) tmp.gamma_b_split[i] = (int8_t)buf[off];
    for (i = 0u; i < 22u; i++, off++) tmp.tone22_delta[i] = (int8_t)buf[off];

    /* Enforce hardware ISP safety invariants before committing to RAM */
    for (i = 0u; i < 3u; i++) {
        int32_t s = (int32_t)tmp.ccm[i * 3u] + (int32_t)tmp.ccm[i * 3u + 1u] + (int32_t)tmp.ccm[i * 3u + 2u];
        if (s != 1024) return 0;
    }
    if (tmp.gamma_luma_delta[0] != 0 || tmp.gamma_luma_delta[27] != 0 ||
        tmp.gamma_r_split[0] != 0    || tmp.gamma_r_split[27] != 0    ||
        tmp.gamma_b_split[0] != 0    || tmp.gamma_b_split[27] != 0) {
        return 0;
    }
    if (!(tmp.cl_knees[0] < tmp.cl_knees[1] &&
          tmp.cl_knees[1] < tmp.cl_knees[2] &&
          tmp.cl_knees[2] < tmp.cl_knees[3])) {
        return 0;
    }
    for (i = 0u; i < 5u; i++) {
        if (tmp.cl_gain[i] > 512u) return 0;
    }

    {
        uint8_t sd_idx = (uint8_t)(custom_sim_id - ZQP2_SIM_SD_FIRST);
        g_zqp2_sd_profiles[sd_idx] = tmp;
        if ((uint8_t)(sd_idx + 1u) > g_zqp2_sd_sim_count) {
            g_zqp2_sd_sim_count = (uint8_t)(sd_idx + 1u);
        }
    }
    return 1;
}

static int is_color_filmsim(uint8_t fs) {
    /* Exclude Mono/Sepia (1..3) and ACROS (10..13) in in_params[0x52] */
    return (fs == 0u || (fs >= 4u && fs <= 9u));
}

static void apply_color_chrome_overlay(
    uint8_t *out,
    uint32_t off_ccm,
    uint32_t off_cl_pairs,
    int do_ccm,
    int do_cl
) {
    uint8_t cb = g_zqp2_chrome_blue;
    uint8_t cr = g_zqp2_chrome_red;
    if (cb > 2u) cb = 2u;
    if (cr > 2u) cr = 2u;
    if (cb == 0u && cr == 0u) return;

    if (do_ccm) {
        if (cb > 0u) {
            int32_t lv = (int32_t)cb;
            int32_t b0 = (int16_t)rd_u16(out, off_ccm + 12u) + 10 * lv;
            int32_t b1 = (int16_t)rd_u16(out, off_ccm + 14u) + 18 * lv;
            int32_t b2 = (int16_t)rd_u16(out, off_ccm + 16u) - 28 * lv;
            wr_u16(out, off_ccm + 12u, (uint16_t)(int16_t)b0);
            wr_u16(out, off_ccm + 14u, (uint16_t)(int16_t)b1);
            wr_u16(out, off_ccm + 16u, (uint16_t)(int16_t)b2);
        }
        if (cr > 0u) {
            int32_t lv = (int32_t)cr;
            int32_t r0 = (int16_t)rd_u16(out, off_ccm + 0u) - 22 * lv;
            int32_t r1 = (int16_t)rd_u16(out, off_ccm + 2u) + 14 * lv;
            int32_t r2 = (int16_t)rd_u16(out, off_ccm + 4u) + 8 * lv;
            wr_u16(out, off_ccm + 0u, (uint16_t)(int16_t)r0);
            wr_u16(out, off_ccm + 2u, (uint16_t)(int16_t)r1);
            wr_u16(out, off_ccm + 4u, (uint16_t)(int16_t)r2);
        }
    }
    if (do_cl) {
        int32_t d3 = (int32_t)cb * 12 + (int32_t)cr * 14;
        int32_t d4 = (int32_t)cb * 18 + (int32_t)cr * 22;
        int32_t g3 = (int32_t)rd_u16(out, off_cl_pairs + 3u * 4u + 2u) - d3;
        int32_t g4 = (int32_t)rd_u16(out, off_cl_pairs + 4u * 4u + 2u) - d4;
        wr_u16(out, off_cl_pairs + 3u * 4u + 2u, clamp_u16(g3, 96, 512));
        wr_u16(out, off_cl_pairs + 4u * 4u + 2u, clamp_u16(g4, 80, 512));
    }
}

const zqp2_isp_profile *zqp2_get_profile(uint8_t custom_sim_id) {
    if (custom_sim_id >= 1u && custom_sim_id <= ZQP2_BUILTIN_SIM_COUNT) {
        return &g_zqp2_profiles[custom_sim_id - 1u];
    }
    if (custom_sim_id >= ZQP2_SIM_SD_FIRST &&
        custom_sim_id < (uint8_t)(ZQP2_SIM_SD_FIRST + g_zqp2_sd_sim_count)) {
        return &g_zqp2_sd_profiles[custom_sim_id - ZQP2_SIM_SD_FIRST];
    }
    return (const zqp2_isp_profile *)0;
}

static const zqp2_isp_profile *resolve_active_profile(
    const uint8_t *out_isp_regs,
    const uint8_t *in_params,
    int32_t *out_gain_q7
) {
    const zqp2_isp_profile *p;
    uint8_t color_idx;
    if (!out_isp_regs || !in_params) return (const zqp2_isp_profile *)0;
    p = zqp2_get_profile(g_zqp2_custom_sim);
    if (!p) return (const zqp2_isp_profile *)0;
    /* Only apply when base FilmSim in in_params is PROVIA (0).
     * Leaves ACROS/Monochrome/other stock modes completely untouched. */
    if (in_params[ZQP2_IN_OFF_FILMSIM] != 0u) return (const zqp2_isp_profile *)0;
    color_idx = in_params[ZQP2_IN_OFF_COLOR];
    *out_gain_q7 = (color_idx < 9u) ? (int32_t)zqp2_color_gain_q7[color_idx] : 128;
    return p;
}

void zqp2_apply_still_isp(uint8_t *out_isp_regs, const uint8_t *in_params) {
    int32_t gain_q7 = 128;
    const zqp2_isp_profile *p = resolve_active_profile(out_isp_regs, in_params, &gain_q7);
    if (p) {
        /* Still JPEG / Burst / RAW Convert block (out_isp_regs + 0x008A..0x032C) */
        if (out_isp_regs[ZQP2_ISP_OFF_CCM_EN] != 0u) {
            apply_ccm(out_isp_regs, ZQP2_ISP_OFF_CCM, p);
        }
        apply_gamma(
            out_isp_regs,
            ZQP2_ISP_OFF_GAMMA_R,
            ZQP2_ISP_OFF_GAMMA_G,
            ZQP2_ISP_OFF_GAMMA_B,
            p
        );
        if (out_isp_regs[ZQP2_ISP_OFF_TONE22_EN] != 0u) {
            apply_tone22(out_isp_regs, ZQP2_ISP_OFF_TONE22, p);
        }
        if (out_isp_regs[ZQP2_ISP_OFF_CBCR_EN] != 0u) {
            apply_cbcr(
                out_isp_regs,
                ZQP2_ISP_OFF_CBCR_M00,
                ZQP2_ISP_OFF_CBCR_M01,
                ZQP2_ISP_OFF_CBCR_M11,
                ZQP2_ISP_OFF_CBCR_M10,
                p,
                gain_q7
            );
        }
        if (out_isp_regs[ZQP2_ISP_OFF_CL_EN] != 0u) {
            apply_cl(out_isp_regs, ZQP2_ISP_OFF_CL_KNEES, ZQP2_ISP_OFF_CL_PAIRS, p);
        }
    }
    if (out_isp_regs && in_params && is_color_filmsim(in_params[ZQP2_IN_OFF_FILMSIM])) {
        apply_color_chrome_overlay(
            out_isp_regs,
            ZQP2_ISP_OFF_CCM,
            ZQP2_ISP_OFF_CL_PAIRS,
            out_isp_regs[ZQP2_ISP_OFF_CCM_EN] != 0u,
            out_isp_regs[ZQP2_ISP_OFF_CL_EN] != 0u
        );
    }
}

void zqp2_apply_lv_isp(
    uint8_t *out_isp_regs,
    const uint8_t *in_params,
    uint32_t lv_mask
) {
    int32_t gain_q7 = 128;
    const zqp2_isp_profile *p = resolve_active_profile(out_isp_regs, in_params, &gain_q7);
    if (p) {
        if ((lv_mask & 0x0008u) != 0u && out_isp_regs[ZQP2_LV_OFF_CCM_EN] != 0u) {
            apply_ccm(out_isp_regs, ZQP2_LV_OFF_CCM, p);
        }
        if ((lv_mask & 0x0010u) != 0u) {
            apply_gamma(
                out_isp_regs,
                ZQP2_LV_OFF_GAMMA_R,
                ZQP2_LV_OFF_GAMMA_G,
                ZQP2_LV_OFF_GAMMA_B,
                p
            );
        }
        if ((lv_mask & 0x0004u) != 0u) {
            apply_tone22(out_isp_regs, ZQP2_LV_OFF_TONE22, p);
        }
        if ((lv_mask & 0x0040u) != 0u && out_isp_regs[ZQP2_LV_OFF_CBCR_EN] != 0u) {
            apply_cbcr(
                out_isp_regs,
                ZQP2_LV_OFF_CBCR_M00,
                ZQP2_LV_OFF_CBCR_M01,
                ZQP2_LV_OFF_CBCR_M11,
                ZQP2_LV_OFF_CBCR_M10,
                p,
                gain_q7
            );
        }
        if ((lv_mask & 0x0400u) != 0u && out_isp_regs[ZQP2_LV_OFF_CL_EN] != 0u) {
            apply_cl(out_isp_regs, ZQP2_LV_OFF_CL_KNEES, ZQP2_LV_OFF_CL_PAIRS, p);
        }
    }
    if (out_isp_regs && in_params && is_color_filmsim(in_params[ZQP2_IN_OFF_FILMSIM])) {
        apply_color_chrome_overlay(
            out_isp_regs,
            ZQP2_LV_OFF_CCM,
            ZQP2_LV_OFF_CL_PAIRS,
            ((lv_mask & 0x0008u) != 0u && out_isp_regs[ZQP2_LV_OFF_CCM_EN] != 0u),
            ((lv_mask & 0x0400u) != 0u && out_isp_regs[ZQP2_LV_OFF_CL_EN] != 0u)
        );
    }
}
