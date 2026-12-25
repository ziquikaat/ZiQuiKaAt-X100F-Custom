#include "x100f_v2_sd_recipes.h"

#include <stddef.h>

/*
 * Freestanding C99 dynamic SD-card /RECIPE/ loader & universal .txt/.json parser.
 * Zero libc, zero heap, zero floating-point/VFP.
 */

#define ZQV2_FILM_ICON_ID     0x044Au
#define ZQV2_FILM_BAR_ICON_ID 0xFF000475u
#define ZQV2_ROW_SENTINEL     0x7FFFFFFEu

#ifdef __arm__
#define ZQV2_REGION_A __attribute__((section(".bss.zqv2_region_a")))
#else
#define ZQV2_REGION_A
#endif

static zqv2_recipe_t g_zqv2_recipes[ZQV2_MAX_RECIPES] ZQV2_REGION_A;
static uint32_t g_zqv2_count = 0u;

/* Dynamic UI tables & UTF-16LE string pools (mutable DRAM in Region A) */
uint32_t g_zqv2_ui_rows[(ZQV2_MAX_RECIPES + 1u) * 2u] ZQV2_REGION_A;
uint32_t g_zqv2_ui_disp[ZQV2_MAX_RECIPES * 12u] ZQV2_REGION_A;

static uint16_t g_zqv2_name_u16[ZQV2_MAX_RECIPES][ZQV2_NAME_MAX + 1u] ZQV2_REGION_A;
static uint16_t g_zqv2_desc_u16[ZQV2_MAX_RECIPES][ZQV2_DESC_MAX + 1u] ZQV2_REGION_A;
const uint16_t *g_zqp1_utf16_ptrs[ZQV2_MAX_RECIPES * 2u] ZQV2_REGION_A;

static uint8_t g_zqv2_index_buf[ZQV2_INDEX_BUF_SIZE];
static uint8_t g_zqv2_file_buf[ZQV2_READ_BUF_SIZE];

static char to_upper_ascii(char c) {
    if (c >= 'a' && c <= 'z') return (char)(c - ('a' - 'A'));
    return c;
}

static int is_space_or_punct(char c) {
    return c == ' ' || c == '\t' || c == '\r' || c == '\n' ||
           c == '"' || c == '\'' || c == ',' || c == '{' || c == '}';
}

static int eq_ci(const char *a, const char *b) {
    while (*a && *b) {
        if (to_upper_ascii(*a) != to_upper_ascii(*b)) return 0;
        a++;
        b++;
    }
    return (*a == '\0' && *b == '\0');
}

/* Normalize alphanumeric key/value: uppercase, ignore spaces/underscores/hyphens/dots/slashes */
static int eq_norm(const char *s, const char *target_upper_alnum) {
    const char *p = s;
    const char *q = target_upper_alnum;
    while (*p) {
        char c = to_upper_ascii(*p++);
        if ((c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '+' || c == '-') {
            if (*q != c) return 0;
            q++;
        }
    }
    return (*q == '\0');
}

static int parse_signed_int(const char *s, int *out) {
    int sign = 1;
    int val = 0;
    int any = 0;
    while (*s == ' ' || *s == '\t' || *s == '"' || *s == '\'') s++;
    if (*s == '+') {
        s++;
    } else if (*s == '-') {
        sign = -1;
        s++;
    }
    while (*s >= '0' && *s <= '9') {
        val = val * 10 + (*s - '0');
        any = 1;
        s++;
    }
    if (!any) return 0;
    *out = sign * val;
    return 1;
}

static int8_t clamp_i8(int v, int lo, int hi) {
    if (v < lo) return (int8_t)lo;
    if (v > hi) return (int8_t)hi;
    return (int8_t)v;
}

static void copy_ascii(char *dst, uint32_t max_len, const char *src) {
    uint32_t i = 0u;
    while (i < max_len && src[i] != '\0') {
        char c = src[i];
        if (c < 0x20 || c > 0x7E) c = ' ';
        dst[i++] = c;
    }
    dst[i] = '\0';
}

static void ascii_to_u16(uint16_t *dst, uint32_t max_len, const char *src) {
    uint32_t i = 0u;
    while (i < max_len && src[i] != '\0') {
        dst[i] = (uint16_t)(uint8_t)src[i];
        i++;
    }
    dst[i] = 0u;
}

static int parse_film_sim(const char *val, uint8_t *out) {
    if (eq_norm(val, "PROVIA") || eq_norm(val, "STD") || eq_norm(val, "STANDARD")) {
        *out = ZQV2_FS_PROVIA; return 1;
    }
    if (eq_norm(val, "VELVIA") || eq_norm(val, "VIVID")) {
        *out = ZQV2_FS_VELVIA; return 1;
    }
    if (eq_norm(val, "ASTIA") || eq_norm(val, "SOFT")) {
        *out = ZQV2_FS_ASTIA; return 1;
    }
    if (eq_norm(val, "CLASSICCHROME") || eq_norm(val, "CHROME") || eq_norm(val, "CC")) {
        *out = ZQV2_FS_CLASSIC_CHROME; return 1;
    }
    if (eq_norm(val, "PRONEGHI") || eq_norm(val, "PROH")) {
        *out = ZQV2_FS_PRO_NEG_HI; return 1;
    }
    if (eq_norm(val, "PRONEGSTD") || eq_norm(val, "PROS")) {
        *out = ZQV2_FS_PRO_NEG_STD; return 1;
    }
    if (eq_norm(val, "ACROS")) { *out = ZQV2_FS_ACROS; return 1; }
    if (eq_norm(val, "ACROSYE") || eq_norm(val, "ACROS+YE")) { *out = ZQV2_FS_ACROS_YE; return 1; }
    if (eq_norm(val, "ACROSR")  || eq_norm(val, "ACROS+R"))  { *out = ZQV2_FS_ACROS_R; return 1; }
    if (eq_norm(val, "ACROSG")  || eq_norm(val, "ACROS+G"))  { *out = ZQV2_FS_ACROS_G; return 1; }
    if (eq_norm(val, "MONOCHROME") || eq_norm(val, "MONO") || eq_norm(val, "BW")) {
        *out = ZQV2_FS_MONO; return 1;
    }
    if (eq_norm(val, "MONOYE") || eq_norm(val, "MONO+YE")) { *out = ZQV2_FS_MONO_YE; return 1; }
    if (eq_norm(val, "MONOR")  || eq_norm(val, "MONO+R"))  { *out = ZQV2_FS_MONO_R; return 1; }
    if (eq_norm(val, "MONOG")  || eq_norm(val, "MONO+G"))  { *out = ZQV2_FS_MONO_G; return 1; }
    if (eq_norm(val, "SEPIA")) { *out = ZQV2_FS_SEPIA; return 1; }
    /* 5 new X-Processor Pro hardware ISP FilmSim profiles */
    if (eq_norm(val, "CLASSICNEG") || eq_norm(val, "CLASSICNEGATIVE") || eq_norm(val, "CN")) {
        *out = ZQV2_FS_CLASSIC_NEG; return 1;
    }
    if (eq_norm(val, "ETERNA") || eq_norm(val, "ETERNACINEMA")) {
        *out = ZQV2_FS_ETERNA; return 1;
    }
    if (eq_norm(val, "ETERNABLEACH") || eq_norm(val, "ETERNABLEACHBYPASS") || eq_norm(val, "BLEACH")) {
        *out = ZQV2_FS_ETERNA_BLEACH; return 1;
    }
    if (eq_norm(val, "NOSTALGICNEG") || eq_norm(val, "NOSTALGICNEGATIVE") || eq_norm(val, "NN")) {
        *out = ZQV2_FS_NOSTALGIC_NEG; return 1;
    }
    if (eq_norm(val, "REALAACE") || eq_norm(val, "REALA")) {
        *out = ZQV2_FS_REALA_ACE; return 1;
    }
    return 0;
}

static int parse_wb(const char *val, uint8_t *wb_mode, uint16_t *kelvin) {
    int k = 0;
    if (eq_norm(val, "AUTO") || eq_norm(val, "AWB")) { *wb_mode = 3u; return 1; }
    if (eq_norm(val, "DAYLIGHT") || eq_norm(val, "FINE") || eq_norm(val, "SUN")) { *wb_mode = 6u; return 1; }
    if (eq_norm(val, "SHADE") || eq_norm(val, "CLOUDY")) { *wb_mode = 7u; return 1; }
    if (eq_norm(val, "FLUORESCENT1") || eq_norm(val, "FL1")) { *wb_mode = 8u; return 1; }
    if (eq_norm(val, "FLUORESCENT2") || eq_norm(val, "FL2")) { *wb_mode = 9u; return 1; }
    if (eq_norm(val, "FLUORESCENT3") || eq_norm(val, "FL3")) { *wb_mode = 10u; return 1; }
    if (eq_norm(val, "INCANDESCENT") || eq_norm(val, "TUNGSTEN")) { *wb_mode = 11u; return 1; }
    if (eq_norm(val, "UNDERWATER") || eq_norm(val, "UW")) { *wb_mode = 12u; return 1; }
    if (eq_norm(val, "KELVIN") || eq_norm(val, "K")) { *wb_mode = 15u; return 1; }
    if (parse_signed_int(val, &k) && k >= 2500 && k <= 10000) {
        *wb_mode = 15u;
        *kelvin = (uint16_t)k;
        return 1;
    }
    return 0;
}

static const char *film_short_name(uint8_t fs) {
    switch (fs) {
        case ZQV2_FS_PROVIA:         return "Provia";
        case ZQV2_FS_ASTIA:          return "Astia";
        case ZQV2_FS_VELVIA:         return "Velvia";
        case ZQV2_FS_SEPIA:          return "Sepia";
        case ZQV2_FS_MONO:           return "Mono";
        case ZQV2_FS_PRO_NEG_STD:    return "ProNegS";
        case ZQV2_FS_PRO_NEG_HI:     return "ProNegH";
        case ZQV2_FS_CLASSIC_CHROME: return "Chrome";
        case ZQV2_FS_ACROS:          return "Acros";
        case ZQV2_FS_CLASSIC_NEG:    return "ClassicNeg";
        case ZQV2_FS_ETERNA:         return "Eterna";
        case ZQV2_FS_ETERNA_BLEACH:  return "Bleach";
        case ZQV2_FS_NOSTALGIC_NEG:  return "Nostalgic";
        case ZQV2_FS_REALA_ACE:      return "RealaAce";
        default:                     return "Custom";
    }
}

static void append_str(char *dst, uint32_t max_len, uint32_t *pos, const char *s) {
    while (*s && *pos < max_len) {
        dst[(*pos)++] = *s++;
    }
    dst[*pos] = '\0';
}

static void append_signed(char *dst, uint32_t max_len, uint32_t *pos, int v) {
    if (*pos < max_len) dst[(*pos)++] = (v >= 0) ? '+' : '-';
    if (v < 0) v = -v;
    if (v >= 10 && *pos < max_len) dst[(*pos)++] = (char)('0' + (v / 10));
    if (*pos < max_len) dst[(*pos)++] = (char)('0' + (v % 10));
    dst[*pos] = '\0';
}

static void build_default_desc(zqv2_recipe_t *r) {
    uint32_t pos = 0u;
    r->desc[0] = '\0';
    append_str(r->desc, ZQV2_DESC_MAX, &pos, film_short_name(r->film_sim));
    append_str(r->desc, ZQV2_DESC_MAX, &pos, " R");
    append_signed(r->desc, ZQV2_DESC_MAX, &pos, (int)r->wb_r);
    append_str(r->desc, ZQV2_DESC_MAX, &pos, " B");
    append_signed(r->desc, ZQV2_DESC_MAX, &pos, (int)r->wb_b);
}

int zqv2_parse_recipe_text(const char *text,
                           const char *fallback_name,
                           zqv2_recipe_t *out) {
    const char *p = text;
    int parsed_fields = 0;

    if (!text || !out) return 0;

    /* Initialize sensible stock defaults */
    {
        uint8_t *b = (uint8_t *)out;
        for (uint32_t i = 0u; i < sizeof(*out); i++) b[i] = 0u;
    }
    out->film_sim = ZQV2_FS_PROVIA;
    out->wb_mode = 3u; /* AUTO */
    out->dr_mode = 1u; /* DR100 */
    out->grain = 0u;   /* OFF */
    out->kelvin = 5500u;
    if (fallback_name && fallback_name[0] != '\0') {
        copy_ascii(out->name, ZQV2_NAME_MAX, fallback_name);
    }

    while (*p != '\0') {
        char key[32];
        char val[48];
        uint32_t ki = 0u;
        uint32_t vi = 0u;

        /* Skip leading whitespace, JSON braces/commas, and comment lines */
        while (*p != '\0' && (is_space_or_punct(*p))) p++;
        if (*p == '\0') break;
        if (*p == '#' || (*p == '/' && p[1] == '/')) {
            while (*p != '\0' && *p != '\n') p++;
            continue;
        }

        /* Read key up to '=' or ':' or newline */
        while (*p != '\0' && *p != '=' && *p != ':' && *p != '\n' && *p != '\r') {
            char c = *p++;
            if (c != '"' && c != '\'' && ki < sizeof(key) - 1u) {
                key[ki++] = c;
            }
        }
        while (ki > 0u && (key[ki - 1u] == ' ' || key[ki - 1u] == '\t')) ki--;
        key[ki] = '\0';

        if (*p != '=' && *p != ':') {
            while (*p != '\0' && *p != '\n') p++;
            continue;
        }
        p++; /* skip '=' or ':' */

        /* Skip spaces before value */
        while (*p == ' ' || *p == '\t') p++;

        if (*p == '"' || *p == '\'') {
            char quote = *p++;
            while (*p != '\0' && *p != quote && *p != '\n' && *p != '\r') {
                if (vi < sizeof(val) - 1u) val[vi++] = *p;
                p++;
            }
            if (*p == quote) p++;
        } else {
            while (*p != '\0' && *p != '\n' && *p != '\r' && *p != ',' && *p != '}' && *p != '#') {
                if (vi < sizeof(val) - 1u) val[vi++] = *p;
                p++;
            }
        }
        while (vi > 0u && (val[vi - 1u] == ' ' || val[vi - 1u] == '\t')) vi--;
        val[vi] = '\0';

        if (ki == 0u || vi == 0u) continue;

        /* Match key */
        if (eq_ci(key, "name") || eq_ci(key, "title")) {
            copy_ascii(out->name, ZQV2_NAME_MAX, val);
            parsed_fields++;
        } else if (eq_ci(key, "desc") || eq_ci(key, "description") || eq_ci(key, "note")) {
            copy_ascii(out->desc, ZQV2_DESC_MAX, val);
            parsed_fields++;
        } else if (eq_ci(key, "film") || eq_ci(key, "filmsim") || eq_ci(key, "film_simulation")) {
            if (parse_film_sim(val, &out->film_sim)) parsed_fields++;
        } else if (eq_ci(key, "wb") || eq_ci(key, "white_balance") || eq_ci(key, "wb_mode")) {
            if (parse_wb(val, &out->wb_mode, &out->kelvin)) parsed_fields++;
        } else if (eq_ci(key, "kelvin") || eq_ci(key, "wb_k") || eq_ci(key, "k")) {
            int k = 0;
            if (parse_signed_int(val, &k) && k >= 2500 && k <= 10000) {
                out->kelvin = (uint16_t)k;
                out->wb_mode = 15u;
                parsed_fields++;
            }
        } else if (eq_ci(key, "wb_r") || eq_ci(key, "red") || eq_ci(key, "r")) {
            int v = 0;
            if (parse_signed_int(val, &v)) { out->wb_r = clamp_i8(v, -9, 9); parsed_fields++; }
        } else if (eq_ci(key, "wb_b") || eq_ci(key, "blue") || eq_ci(key, "b")) {
            int v = 0;
            if (parse_signed_int(val, &v)) { out->wb_b = clamp_i8(v, -9, 9); parsed_fields++; }
        } else if (eq_ci(key, "highlight") || eq_ci(key, "hl")) {
            int v = 0;
            if (parse_signed_int(val, &v)) { out->highlight = clamp_i8(v, -2, 4); parsed_fields++; }
        } else if (eq_ci(key, "shadow") || eq_ci(key, "sh")) {
            int v = 0;
            if (parse_signed_int(val, &v)) { out->shadow = clamp_i8(v, -2, 4); parsed_fields++; }
        } else if (eq_ci(key, "color") || eq_ci(key, "col")) {
            int v = 0;
            if (parse_signed_int(val, &v)) { out->color = clamp_i8(v, -4, 4); parsed_fields++; }
        } else if (eq_ci(key, "sharpness") || eq_ci(key, "sharp")) {
            int v = 0;
            if (parse_signed_int(val, &v)) { out->sharpness = clamp_i8(v, -4, 4); parsed_fields++; }
        } else if (eq_ci(key, "nr") || eq_ci(key, "noise_reduction")) {
            int v = 0;
            if (parse_signed_int(val, &v)) { out->nr = clamp_i8(v, -4, 4); parsed_fields++; }
        } else if (eq_ci(key, "dr") || eq_ci(key, "dynamic_range")) {
            if (eq_norm(val, "AUTO")) { out->dr_mode = 0u; parsed_fields++; }
            else if (eq_norm(val, "100") || eq_norm(val, "DR100")) { out->dr_mode = 1u; parsed_fields++; }
            else if (eq_norm(val, "200") || eq_norm(val, "DR200")) { out->dr_mode = 2u; parsed_fields++; }
            else if (eq_norm(val, "400") || eq_norm(val, "DR400")) { out->dr_mode = 3u; parsed_fields++; }
        } else if (eq_ci(key, "grain")) {
            if (eq_norm(val, "OFF") || eq_norm(val, "0")) { out->grain = 0u; parsed_fields++; }
            else if (eq_norm(val, "WEAK") || eq_norm(val, "1")) { out->grain = 1u; parsed_fields++; }
            else if (eq_norm(val, "STRONG") || eq_norm(val, "2")) { out->grain = 2u; parsed_fields++; }
        }
    }

    if (parsed_fields <= 0) return 0;
    if (out->name[0] == '\0') copy_ascii(out->name, ZQV2_NAME_MAX, "Custom Recipe");
    if (out->desc[0] == '\0') build_default_desc(out);
    out->valid = 1u;
    return 1;
}

static void strip_extension(char *dst, uint32_t max_len, const char *filename) {
    uint32_t i = 0u;
    uint32_t dot = max_len;
    while (i < max_len && filename[i] != '\0') {
        if (filename[i] == '.') dot = i;
        dst[i] = (filename[i] == '_') ? ' ' : filename[i];
        i++;
    }
    if (dot < i) i = dot;
    dst[i] = '\0';
}

static void rebuild_ui_tables(void) {
    for (uint32_t i = 0u; i < ZQV2_MAX_RECIPES; i++) {
        g_zqp1_utf16_ptrs[i] = g_zqv2_name_u16[i];
        g_zqp1_utf16_ptrs[ZQV2_MAX_RECIPES + i] = g_zqv2_desc_u16[i];
    }
    if (g_zqv2_count == 0u) {
        /* 0 recipes in /RECIPE -> 1 clean safe placeholder row */
        g_zqv2_ui_rows[0] = ZQV2_TOKEN_EMPTY;
        g_zqv2_ui_rows[1] = 0u;
        g_zqv2_ui_rows[2] = ZQV2_ROW_SENTINEL;
        g_zqv2_ui_rows[3] = 0u;

        for (uint32_t w = 0u; w < 12u; w++) g_zqv2_ui_disp[w] = 0u;
        g_zqv2_ui_disp[0] = ZQV2_FILM_ICON_ID;
        g_zqv2_ui_disp[2] = ZQV2_STR_NAME_BASE;
        g_zqv2_ui_disp[3] = ZQV2_STR_DESC_BASE;
        g_zqv2_ui_disp[4] = ZQV2_FILM_BAR_ICON_ID;

        ascii_to_u16(g_zqv2_name_u16[0], ZQV2_NAME_MAX, "No recipes in /RECIPE");
        ascii_to_u16(g_zqv2_desc_u16[0], ZQV2_DESC_MAX, "Add .txt/.json to /RECIPE");
        return;
    }

    for (uint32_t i = 0u; i < g_zqv2_count; i++) {
        g_zqv2_ui_rows[i * 2u]      = ZQV2_TOKEN_BASE + i;
        g_zqv2_ui_rows[i * 2u + 1u] = 0u;

        uint32_t *d = &g_zqv2_ui_disp[i * 12u];
        for (uint32_t w = 0u; w < 12u; w++) d[w] = 0u;
        d[0] = ZQV2_FILM_ICON_ID;
        d[2] = ZQV2_STR_NAME_BASE + i;
        d[3] = ZQV2_STR_DESC_BASE + i;
        d[4] = ZQV2_FILM_BAR_ICON_ID;

        ascii_to_u16(g_zqv2_name_u16[i], ZQV2_NAME_MAX, g_zqv2_recipes[i].name);
        ascii_to_u16(g_zqv2_desc_u16[i], ZQV2_DESC_MAX, g_zqv2_recipes[i].desc);
    }
    g_zqv2_ui_rows[g_zqv2_count * 2u]      = ZQV2_ROW_SENTINEL;
    g_zqv2_ui_rows[g_zqv2_count * 2u + 1u] = 0u;
}

static int try_load_one(zqv2_sd_read_fn sd_read, const char *filename) {
    char path[64];
    char fallback[ZQV2_NAME_MAX + 1u];
    uint32_t pos = 0u;

    if (g_zqv2_count >= ZQV2_MAX_RECIPES) return 0;
    append_str(path, (uint32_t)(sizeof(path) - 1u), &pos, "A:\\RECIPE\\");
    append_str(path, (uint32_t)(sizeof(path) - 1u), &pos, filename);

    for (uint32_t i = 0u; i < ZQV2_READ_BUF_SIZE; i++) g_zqv2_file_buf[i] = 0u;
    if (sd_read(path, g_zqv2_file_buf, ZQV2_READ_BUF_SIZE - 1u) != 0) {
        return 0;
    }
    g_zqv2_file_buf[ZQV2_READ_BUF_SIZE - 1u] = 0u;

    strip_extension(fallback, ZQV2_NAME_MAX, filename);
    if (zqv2_parse_recipe_text((const char *)g_zqv2_file_buf, fallback, &g_zqv2_recipes[g_zqv2_count])) {
        g_zqv2_count++;
        return 1;
    }
    return 0;
}

uint32_t zqv2_load_from_sd(zqv2_sd_read_fn sd_read) {
    char idx_path[32];
    uint32_t pos = 0u;

    g_zqv2_count = 0u;
    if (!sd_read) {
        rebuild_ui_tables();
        return 0u;
    }

    /* 1. Try A:\RECIPE\INDEX.TXT first (supports arbitrary filenames) */
    append_str(idx_path, (uint32_t)(sizeof(idx_path) - 1u), &pos, "A:\\RECIPE\\INDEX.TXT");
    for (uint32_t i = 0u; i < ZQV2_INDEX_BUF_SIZE; i++) g_zqv2_index_buf[i] = 0u;
    if (sd_read(idx_path, g_zqv2_index_buf, ZQV2_INDEX_BUF_SIZE - 1u) == 0) {
        const char *p = (const char *)g_zqv2_index_buf;
        g_zqv2_index_buf[ZQV2_INDEX_BUF_SIZE - 1u] = 0u;
        while (*p != '\0' && g_zqv2_count < ZQV2_MAX_RECIPES) {
            char fname[40];
            uint32_t fi = 0u;
            while (*p == ' ' || *p == '\t' || *p == '\r' || *p == '\n') p++;
            if (*p == '\0') break;
            if (*p == '#') {
                while (*p != '\0' && *p != '\n') p++;
                continue;
            }
            while (*p != '\0' && *p != '\r' && *p != '\n' && fi < sizeof(fname) - 1u) {
                fname[fi++] = *p++;
            }
            while (fi > 0u && (fname[fi - 1u] == ' ' || fname[fi - 1u] == '\t')) fi--;
            fname[fi] = '\0';
            if (fi > 0u) {
                (void)try_load_one(sd_read, fname);
            }
        }
    } else {
        /* 2. No INDEX.TXT -> auto-probe 01.TXT..50.TXT (or .JSON), stop after 3 consecutive misses */
        uint32_t misses = 0u;
        for (uint32_t slot = 1u; slot <= ZQV2_MAX_RECIPES && misses < 3u; slot++) {
            char fname[16];
            fname[0] = (char)('0' + (slot / 10u));
            fname[1] = (char)('0' + (slot % 10u));
            fname[2] = '.';
            fname[3] = 'T'; fname[4] = 'X'; fname[5] = 'T'; fname[6] = '\0';
            if (try_load_one(sd_read, fname)) {
                misses = 0u;
                continue;
            }
            fname[3] = 'J'; fname[4] = 'S'; fname[5] = 'O'; fname[6] = 'N'; fname[7] = '\0';
            if (try_load_one(sd_read, fname)) {
                misses = 0u;
            } else {
                misses++;
            }
        }
    }

    rebuild_ui_tables();
    return g_zqv2_count;
}

uint32_t zqv2_recipe_count(void) {
    return g_zqv2_count;
}

const zqv2_recipe_t *zqv2_get_recipe(uint32_t index) {
    if (index >= g_zqv2_count) return NULL;
    return &g_zqv2_recipes[index];
}

const uint16_t *zqv2_get_string(uint32_t str_id) {
    uint32_t rows = (g_zqv2_count == 0u) ? 1u : g_zqv2_count;
    if (str_id >= ZQV2_STR_NAME_BASE && str_id < ZQV2_STR_NAME_BASE + rows) {
        return g_zqv2_name_u16[str_id - ZQV2_STR_NAME_BASE];
    }
    if (str_id >= ZQV2_STR_DESC_BASE && str_id < ZQV2_STR_DESC_BASE + rows) {
        return g_zqv2_desc_u16[str_id - ZQV2_STR_DESC_BASE];
    }
    return NULL;
}
