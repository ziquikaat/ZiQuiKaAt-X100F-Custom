#include "x100f_p2_filmsim.h"

volatile uint8_t g_zqp2_custom_sim = ZQP2_SIM_NONE;

/* Verified stock Color (-4..+4 -> idx 0..8) gain curve from ZQP2IQ.BIN
 * (0x01896FD4 -> 0x9FC6..0x9FCE), Q7 where 128 = 1.000x. */
static const uint8_t zqp2_color_gain_q7[9] = {
    102u, 109u, 115u, 122u, 128u, 134u, 141u, 147u, 154u
};

/* Five genuine X-Processor Pro hardware ISP Film Simulation profiles.
 * Every 3x3 CCM row sums to exact 1024 (neutral gray preserved).
 * Gamma deltas operate on top of the stock DR/ISO-aware 28-pt 14-bit curve
 * already compiled by 0x014E1388, unlocking independent R/G/B split-toning. */
static const zqp2_isp_profile g_zqp2_profiles[ZQP2_CUSTOM_SIM_COUNT] = {
    /* 1: CLASSIC Neg. (tok 0x20)
     * Hard street S-curve, cool cyan-emerald shadows, warm brick-red mids/highs,
     * restrained cyans/blues, punchy warm reds. */
    {
        /* 3x3 CCM (Q10, row sums = 1024) */
        {
            1147,  -61,  -62,
             -46, 1101,  -31,
              56, -220, 1188
        },
        /* 2x2 Cb/Cr (Q10): restrained Cb (0.87), rich Cr (1.14), subtle axis twist */
        891, 56, -67, 1167,
        /* 5-band Chroma-by-Luma */
        { 64u, 128u, 192u, 230u },
        { 96, 32, 0, -64, -192 },
        { 172u, 215u, 256u, 280u, 340u },
        /* gamma_luma_delta[28] (x32 in 14-bit): crushed shadows, snappy mid-highs, creamy top */
        {
              0,  -4, -10, -14, -18, -20, -22, -20,
            -16, -10,  -4,   4,  12,  18,  22,  24,
             24,  22,  18,  14,  10,   6,   2,  -2,
             -4,  -4,  -2,   0
        },
        /* gamma_r_split[28] (x16): cool shadows (-R), warm brick mids/highs (+R) */
        {
              0,  -8, -18, -26, -30, -30, -26, -20,
            -14,  -8,  -2,   4,  10,  16,  22,  26,
             28,  28,  26,  22,  18,  14,  10,   6,
              4,   2,   1,   0
        },
        /* gamma_b_split[28] (x16): cyan/emerald shadow lift (+B), warm highlight roll (-B) */
        {
              0,   4,  10,  14,  16,  14,  12,   8,
              4,   0,  -4,  -8, -12, -16, -20, -22,
            -24, -24, -22, -18, -14, -10,  -8,  -6,
             -4,  -2,  -1,   0
        },
        /* tone22_delta[22] (x8 in Q9): shadow anchor + crisp midtone pop */
        {
             -6,  -6,  -5,  -4,  -3,  -2,  -1,   0,
              1,   2,   3,   3,   3,   2,   2,   1,
              0,  -1,  -1,  -1,   0,   0
        }
    },

    /* 2: ETERNA/CINEMA (tok 0x21)
     * Soft wide-DR cinema curve (lifted shadows + rolled highlights), subdued
     * saturation, gentle teal-blue shadows, creamy skin highlights. */
    {
        /* 3x3 CCM (Q10, row sums = 1024) */
        {
             968,   36,   20,
             -20, 1034,   10,
              26,  -97, 1095
        },
        /* 2x2 Cb/Cr (Q10): subdued cinema saturation (~0.72 / ~0.76) */
        737, -20, 15, 778,
        /* 5-band Chroma-by-Luma: gentle shadow & highlight desaturation */
        { 64u, 128u, 192u, 230u },
        { 64, 16, 0, -48, -160 },
        { 150u, 195u, 235u, 210u, 175u },
        /* gamma_luma_delta[28] (x32): lifted open shadows, flat mids, soft rolled highlights */
        {
              0,   8,  16,  22,  26,  28,  26,  22,
             18,  12,   6,   0,  -4,  -8, -12, -16,
            -20, -24, -26, -28, -28, -26, -22, -18,
            -14,  -9,  -4,   0
        },
        /* gamma_r_split[28] (x16): subtle cool teal shadow (-R), clean neutral-warm mids */
        {
              0,  -4,  -9, -12, -13, -12, -10,  -7,
             -4,  -2,   0,   2,   4,   6,   7,   7,
              6,   5,   4,   3,   2,   1,   0,   0,
              0,   0,   0,   0
        },
        /* gamma_b_split[28] (x16): gentle blue-teal shadow lift (+B), soft warm roll (-B) */
        {
              0,   5,  10,  13,  14,  12,  10,   8,
              5,   2,   0,  -2,  -4,  -6,  -7,  -8,
             -8,  -7,  -6,  -5,  -4,  -3,  -2,  -1,
             -1,   0,   0,   0
        },
        /* tone22_delta[22] (x8 in Q9): shadow lift + highlight compression */
        {
              8,   8,   7,   6,   5,   4,   2,   1,
              0,  -1,  -2,  -3,  -3,  -4,  -4,  -4,
             -4,  -3,  -3,  -2,  -1,   0
        }
    },

    /* 3: ETERNA BLEACH BYPASS (tok 0x22)
     * Silver-retention cinema stock: stark high contrast S-curve + ~50% desaturation,
     * deep metallic shadows, bright steely highlights. */
    {
        /* 3x3 CCM (Q10, row sums = 1024) */
        {
             942,   61,   21,
              10, 1004,   10,
              31,  -41, 1034
        },
        /* 2x2 Cb/Cr (Q10): silver-retention low saturation (~0.48 / ~0.52) */
        492, -10, 10, 532,
        /* 5-band Chroma-by-Luma */
        { 64u, 128u, 192u, 230u },
        { 48, 0, 0, -64, -192 },
        { 120u, 165u, 210u, 180u, 130u },
        /* gamma_luma_delta[28] (x32): hard silver-retention S-curve */
        {
              0,  -6, -14, -22, -28, -32, -32, -28,
            -22, -14,  -4,   6,  16,  24,  30,  34,
             36,  34,  30,  26,  20,  14,  10,   6,
              3,   1,   0,   0
        },
        /* gamma_r_split[28] (x16): subtle cool metallic shadow (-R), neutral-crisp highs */
        {
              0,  -4,  -8, -11, -12, -11,  -9,  -6,
             -4,  -2,   0,   0,   1,   2,   2,   2,
              2,   2,   1,   1,   0,   0,   0,   0,
              0,   0,   0,   0
        },
        /* gamma_b_split[28] (x16): cool steely shadows (+B) */
        {
              0,   4,   8,  10,  11,  10,   8,   6,
              4,   2,   0,  -1,  -2,  -2,  -2,  -2,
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

    /* 4: NOSTALGIC Neg. (tok 0x23)
     * 1970s American New Color print aesthetic: warm amber-gold highlights,
     * rich open shadows with subtle cool depth, warm earthy reds. */
    {
        /* 3x3 CCM (Q10, row sums = 1024) */
        {
            1101,   26, -103,
             -26, 1070,  -20,
              36, -169, 1157
        },
        /* 2x2 Cb/Cr (Q10): warm rich Cr (1.18), gentler Cb (0.88) */
        901, -67, 77, 1208,
        /* 5-band Chroma-by-Luma */
        { 64u, 128u, 192u, 230u },
        { 96, 32, 0, -48, -160 },
        { 190u, 225u, 256u, 275u, 260u },
        /* gamma_luma_delta[28] (x32): open rich shadows + smooth tonal roll */
        {
              0,   4,   8,  10,  10,   8,   6,   4,
              2,   0,  -2,  -2,   0,   2,   4,   4,
              2,   0,  -3,  -6,  -8, -10, -10,  -8,
             -6,  -4,  -2,   0
        },
        /* gamma_r_split[28] (x16): subtle cool deep shadow, strong amber highlights (+R) */
        {
              0,  -3,  -6,  -6,  -4,   0,   4,   8,
             12,  16,  20,  24,  28,  32,  34,  36,
             36,  34,  32,  28,  24,  20,  16,  12,
              8,   4,   2,   0
        },
        /* gamma_b_split[28] (x16): cool deep shadow touch (+B), warm amber highlights (-B) */
        {
              0,   3,   5,   4,   2,  -2,  -6, -10,
            -14, -18, -22, -26, -30, -34, -36, -38,
            -38, -36, -32, -28, -24, -20, -16, -12,
             -8,  -4,  -2,   0
        },
        /* tone22_delta[22] (x8 in Q9): gentle shadow openness + soft shoulder */
        {
              2,   2,   2,   1,   1,   0,   0,   0,
              0,   0,   0,   0,  -1,  -1,  -2,  -2,
             -2,  -2,  -1,  -1,   0,   0
        }
    },

    /* 5: REALA ACE (tok 0x24)
     * Ultra-faithful true-to-life color reproduction paired with crisp, hard
     * tonality and clean neutral highlights/shadows. */
    {
        /* 3x3 CCM (Q10, row sums = 1024) */
        {
            1060,  -67,   31,
             -56, 1131,  -51,
              41, -225, 1208
        },
        /* 2x2 Cb/Cr (Q10): clean natural fidelity (0.965 / 1.120) */
        988, -26, 46, 1147,
        /* 5-band Chroma-by-Luma */
        { 64u, 128u, 192u, 230u },
        { 96, 48, 0, -48, -160 },
        { 195u, 225u, 256u, 270u, 290u },
        /* gamma_luma_delta[28] (x32): crisp deeper shadows + clean punchy upper-mids */
        {
              0,  -3,  -8, -12, -14, -15, -14, -12,
             -8,  -4,   0,   4,   8,  12,  14,  16,
             16,  14,  12,  10,   7,   4,   2,   0,
             -1,  -1,   0,   0
        },
        /* gamma_r_split[28] (x16): ultra-neutral with subtle clean warmth in skin mids */
        {
              0,  -1,  -2,  -3,  -2,  -1,   0,   1,
              2,   3,   4,   4,   4,   4,   3,   2,
              1,   0,   0,   0,   0,   0,   0,   0,
              0,   0,   0,   0
        },
        /* gamma_b_split[28] (x16): clean neutral blue */
        {
              0,   1,   2,   2,   1,   0,   0,  -1,
             -2,  -2,  -3,  -3,  -3,  -2,  -2,  -1,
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

const zqp2_isp_profile *zqp2_get_profile(uint8_t custom_sim_id) {
    if (custom_sim_id == 0u || custom_sim_id > ZQP2_CUSTOM_SIM_COUNT) {
        return (const zqp2_isp_profile *)0;
    }
    return &g_zqp2_profiles[custom_sim_id - 1u];
}

void zqp2_apply_isp_profile(uint8_t *out_isp_regs, const uint8_t *in_params) {
    uint8_t sid = g_zqp2_custom_sim;
    const zqp2_isp_profile *p;
    uint32_t i;
    uint8_t color_idx;
    int32_t gain_q7;

    if (!out_isp_regs || !in_params) return;
    if (sid == ZQP2_SIM_NONE || sid > ZQP2_CUSTOM_SIM_COUNT) return;
    /* Only apply when base FilmSim in in_params is PROVIA (0).
     * Leaves ACROS/Monochrome/other stock modes completely untouched. */
    if (in_params[ZQP2_IN_OFF_FILMSIM] != 0u) return;

    p = &g_zqp2_profiles[sid - 1u];

    /* 1. 3x3 Linear RGB Color Correction Matrix (Q10, signed 16-bit in out_isp_regs) */
    if (out_isp_regs[ZQP2_ISP_OFF_CCM_EN] != 0u) {
        for (i = 0u; i < 9u; i++) {
            wr_u16(out_isp_regs, ZQP2_ISP_OFF_CCM + i * 2u, (uint16_t)p->ccm[i]);
        }
    }

    /* 2. Independent R, G, B 28-pt 14-bit Base Gamma Curves (split-toning in silicon!)
     * Applied cleanly on top of the stock DR100/200/400/ISO-aware curve in gamma_G,
     * with strict monotonic clamping so curves never invert under any DR/ISO mode. */
    if (rd_u16(out_isp_regs, ZQP2_ISP_OFF_GAMMA_G + 27u * 2u) != 0u) {
        uint16_t prev_r = 0u;
        uint16_t prev_g = 0u;
        uint16_t prev_b = 0u;
        for (i = 0u; i < 28u; i++) {
            int32_t base = (int32_t)rd_u16(out_isp_regs, ZQP2_ISP_OFF_GAMMA_G + i * 2u);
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
            wr_u16(out_isp_regs, ZQP2_ISP_OFF_GAMMA_R + i * 2u, ur);
            wr_u16(out_isp_regs, ZQP2_ISP_OFF_GAMMA_G + i * 2u, ug);
            wr_u16(out_isp_regs, ZQP2_ISP_OFF_GAMMA_B + i * 2u, ub);
            prev_r = ur;
            prev_g = ug;
            prev_b = ub;
        }
    }

    /* 3. 22-pt Highlight/Shadow/DR Tone Gain Curve (Q9: 512 = 1.0x)
     * Delta applied on top of stock curve so Highlight/Shadow/DR knobs stay live. */
    if (out_isp_regs[ZQP2_ISP_OFF_TONE22_EN] != 0u) {
        for (i = 0u; i < 22u; i++) {
            int32_t v = (int32_t)rd_u16(out_isp_regs, ZQP2_ISP_OFF_TONE22 + i * 2u);
            v += (int32_t)p->tone22_delta[i] * 8;
            wr_u16(out_isp_regs, ZQP2_ISP_OFF_TONE22 + i * 2u, clamp_u16(v, 64, 4095));
        }
    }

    /* 4. 2x2 Global YCbCr Chroma Matrix (scaled natively by user Color -4..+4 knob!) */
    if (out_isp_regs[ZQP2_ISP_OFF_CBCR_EN] != 0u) {
        color_idx = in_params[ZQP2_IN_OFF_COLOR];
        gain_q7 = (color_idx < 9u) ? (int32_t)zqp2_color_gain_q7[color_idx] : 128;
        wr_u16(out_isp_regs, ZQP2_ISP_OFF_CBCR_M00, (uint16_t)scale_q7_s13(p->cbcr_m00, gain_q7));
        wr_u16(out_isp_regs, ZQP2_ISP_OFF_CBCR_M01, (uint16_t)scale_q7_s13(p->cbcr_m01, gain_q7));
        wr_u16(out_isp_regs, ZQP2_ISP_OFF_CBCR_M11, (uint16_t)scale_q7_s13(p->cbcr_m11, gain_q7));
        wr_u16(out_isp_regs, ZQP2_ISP_OFF_CBCR_M10, (uint16_t)scale_q7_s13(p->cbcr_m10, gain_q7));
    }

    /* 5. 5-Band Chroma-by-Luma Roll-off Curve */
    if (out_isp_regs[ZQP2_ISP_OFF_CL_EN] != 0u) {
        for (i = 0u; i < 4u; i++) {
            out_isp_regs[ZQP2_ISP_OFF_CL_KNEES + i] = p->cl_knees[i];
        }
        for (i = 0u; i < 5u; i++) {
            uint32_t off = ZQP2_ISP_OFF_CL_PAIRS + i * 4u;
            wr_u16(out_isp_regs, off, (uint16_t)p->cl_off[i]);
            wr_u16(out_isp_regs, off + 2u, p->cl_gain[i]);
        }
    }
}
