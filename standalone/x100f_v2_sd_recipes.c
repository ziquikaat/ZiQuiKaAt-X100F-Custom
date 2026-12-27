#include "x100f_v2_sd_recipes.h"

#include <stddef.h>

/*
 * Freestanding C99 dynamic SD-card /RECIPE/ loader & universal .txt/.json parser.
 * Zero libc, zero heap, zero floating-point/VFP.
 */

#define ZQV2_FILM_ICON_ID     0x04F9u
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

uint16_t g_zqp2_sd_name_u16[ZQV2_SD_FS_MAX][ZQV2_SD_FS_NAME_MAX + 1u] ZQV2_REGION_A;
uint16_t g_zqp2_sd_desc_u16[ZQV2_SD_FS_MAX][ZQV2_SD_FS_DESC_MAX + 1u] ZQV2_REGION_A;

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

typedef struct {
    const char *key;
    uint8_t     val;
} zqv2_kv_t;

static int lookup_kv(const zqv2_kv_t *tbl, const char *s, uint8_t *out) {
    while (tbl->key != NULL) {
        if (eq_norm(s, tbl->key)) {
            *out = tbl->val;
            return 1;
        }
        tbl++;
    }
    return 0;
}

static int parse_film_sim(const char *val, uint8_t *out) {
    static const zqv2_kv_t tbl[] = {
        {"PROVIA", ZQV2_FS_PROVIA}, {"STD", ZQV2_FS_PROVIA}, {"STANDARD", ZQV2_FS_PROVIA},
        {"VELVIA", ZQV2_FS_VELVIA}, {"VIVID", ZQV2_FS_VELVIA},
        {"ASTIA", ZQV2_FS_ASTIA}, {"SOFT", ZQV2_FS_ASTIA},
        {"CLASSICCHROME", ZQV2_FS_CLASSIC_CHROME}, {"CHROME", ZQV2_FS_CLASSIC_CHROME}, {"CC", ZQV2_FS_CLASSIC_CHROME},
        {"PRONEGHI", ZQV2_FS_PRO_NEG_HI}, {"PROH", ZQV2_FS_PRO_NEG_HI},
        {"PRONEGSTD", ZQV2_FS_PRO_NEG_STD}, {"PROS", ZQV2_FS_PRO_NEG_STD},
        {"ACROS", ZQV2_FS_ACROS},
        {"ACROSYE", ZQV2_FS_ACROS_YE}, {"ACROS+YE", ZQV2_FS_ACROS_YE},
        {"ACROSR", ZQV2_FS_ACROS_R}, {"ACROS+R", ZQV2_FS_ACROS_R},
        {"ACROSG", ZQV2_FS_ACROS_G}, {"ACROS+G", ZQV2_FS_ACROS_G},
        {"MONOCHROME", ZQV2_FS_MONO}, {"MONO", ZQV2_FS_MONO}, {"BW", ZQV2_FS_MONO},
        {"MONOYE", ZQV2_FS_MONO_YE}, {"MONO+YE", ZQV2_FS_MONO_YE},
        {"MONOR", ZQV2_FS_MONO_R}, {"MONO+R", ZQV2_FS_MONO_R},
        {"MONOG", ZQV2_FS_MONO_G}, {"MONO+G", ZQV2_FS_MONO_G},
        {"SEPIA", ZQV2_FS_SEPIA},
        {"CLASSICNEG", ZQV2_FS_CLASSIC_NEG}, {"CLASSICNEGATIVE", ZQV2_FS_CLASSIC_NEG}, {"CN", ZQV2_FS_CLASSIC_NEG},
        {"ETERNA", ZQV2_FS_ETERNA}, {"ETERNACINEMA", ZQV2_FS_ETERNA},
        {"ETERNABLEACH", ZQV2_FS_ETERNA_BLEACH}, {"ETERNABLEACHBYPASS", ZQV2_FS_ETERNA_BLEACH}, {"BLEACH", ZQV2_FS_ETERNA_BLEACH},
        {"NOSTALGICNEG", ZQV2_FS_NOSTALGIC_NEG}, {"NOSTALGICNEGATIVE", ZQV2_FS_NOSTALGIC_NEG}, {"NN", ZQV2_FS_NOSTALGIC_NEG},
        {"REALAACE", ZQV2_FS_REALA_ACE}, {"REALA", ZQV2_FS_REALA_ACE},
        {"CUSTOM1", ZQV2_FS_SD1}, {"SD1", ZQV2_FS_SD1},
        {"CUSTOM2", ZQV2_FS_SD2}, {"SD2", ZQV2_FS_SD2},
        {"CUSTOM3", ZQV2_FS_SD3}, {"SD3", ZQV2_FS_SD3},
        {"CUSTOM4", ZQV2_FS_SD4}, {"SD4", ZQV2_FS_SD4},
        {"CUSTOM5", ZQV2_FS_SD5}, {"SD5", ZQV2_FS_SD5},
        {NULL, 0u}
    };
    return lookup_kv(tbl, val, out);
}

static int parse_wb(const char *val, uint8_t *wb_mode, uint16_t *kelvin) {
    static const zqv2_kv_t tbl[] = {
        {"AUTO", 0u}, {"AWB", 0u},
        {"DAYLIGHT", 1u}, {"FINE", 1u}, {"SUN", 1u},
        {"SHADE", 2u}, {"CLOUDY", 2u},
        {"FLUORESCENT1", 3u}, {"FL1", 3u},
        {"FLUORESCENT2", 4u}, {"FL2", 4u},
        {"FLUORESCENT3", 5u}, {"FL3", 5u},
        {"INCANDESCENT", 6u}, {"TUNGSTEN", 6u},
        {"UNDERWATER", 7u}, {"UW", 7u},
        {"KELVIN", 8u}, {"K", 8u},
        {NULL, 0u}
    };
    int k = 0;
    if (lookup_kv(tbl, val, wb_mode)) return 1;
    if (parse_signed_int(val, &k) && k >= 2500 && k <= 10000) {
        *wb_mode = 8u;
        *kelvin = (uint16_t)k;
        return 1;
    }
    return 0;
}

static int parse_level3(const char *val, uint8_t *out) {
    static const zqv2_kv_t tbl[] = {
        {"OFF", 0u}, {"0", 0u},
        {"WEAK", 1u}, {"1", 1u},
        {"STRONG", 2u}, {"2", 2u},
        {NULL, 0u}
    };
    return lookup_kv(tbl, val, out);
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

static void build_default_desc(const zqv2_recipe_t *r, char *desc_out) {
    uint32_t pos = 0u;
    desc_out[0] = '\0';
    append_str(desc_out, ZQV2_DESC_MAX, &pos, film_short_name(r->film_sim));
    append_str(desc_out, ZQV2_DESC_MAX, &pos, " R");
    append_signed(desc_out, ZQV2_DESC_MAX, &pos, (int)r->wb_r);
    append_str(desc_out, ZQV2_DESC_MAX, &pos, " B");
    append_signed(desc_out, ZQV2_DESC_MAX, &pos, (int)r->wb_b);
}

static int parse_recipe_ex(const char *text,
                           const char *fallback_name,
                           zqv2_recipe_t *out,
                           char *desc_out) {
    const char *p = text;
    int parsed_fields = 0;

    if (!text || !out) return 0;

    /* Initialize sensible stock defaults */
    {
        uint8_t *b = (uint8_t *)out;
        for (uint32_t i = 0u; i < sizeof(*out); i++) b[i] = 0u;
    }
    if (desc_out) desc_out[0] = '\0';
    out->film_sim = ZQV2_FS_PROVIA;
    out->wb_mode = 0u; /* AUTO */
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
            if (desc_out) copy_ascii(desc_out, ZQV2_DESC_MAX, val);
            parsed_fields++;
        } else if (eq_ci(key, "film") || eq_ci(key, "filmsim") || eq_ci(key, "film_simulation")) {
            if (parse_film_sim(val, &out->film_sim)) parsed_fields++;
        } else if (eq_ci(key, "wb") || eq_ci(key, "white_balance") || eq_ci(key, "wb_mode")) {
            if (parse_wb(val, &out->wb_mode, &out->kelvin)) parsed_fields++;
        } else if (eq_ci(key, "kelvin") || eq_ci(key, "wb_k") || eq_ci(key, "k")) {
            int k = 0;
            if (parse_signed_int(val, &k) && k >= 2500 && k <= 10000) {
                out->kelvin = (uint16_t)k;
                out->wb_mode = 8u;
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
            if (parse_level3(val, &out->grain)) parsed_fields++;
        } else if (eq_ci(key, "chrome_blue") || eq_ci(key, "color_chrome_blue") ||
                   eq_ci(key, "cc_blue") || eq_ci(key, "fx_blue")) {
            if (parse_level3(val, &out->chrome_blue)) parsed_fields++;
        } else if (eq_ci(key, "chrome_red") || eq_ci(key, "color_chrome") ||
                   eq_ci(key, "color_chrome_effect") || eq_ci(key, "cc_red")) {
            if (parse_level3(val, &out->chrome_red)) parsed_fields++;
        }
    }

    if (parsed_fields <= 0) return 0;
    if (out->name[0] == '\0') copy_ascii(out->name, ZQV2_NAME_MAX, "Custom Recipe");
    if (desc_out && desc_out[0] == '\0') build_default_desc(out, desc_out);
    out->valid = 1u;
    return 1;
}

int zqv2_parse_recipe_text(const char *text,
                           const char *fallback_name,
                           zqv2_recipe_t *out) {
    return parse_recipe_ex(text, fallback_name, out, NULL);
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
    }
    g_zqv2_ui_rows[g_zqv2_count * 2u]      = ZQV2_ROW_SENTINEL;
    g_zqv2_ui_rows[g_zqv2_count * 2u + 1u] = 0u;
}

static int try_load_one(zqv2_sd_read_fn sd_read, const char *filename) {
    char path[64];
    char fallback[ZQV2_NAME_MAX + 1u];
    char desc_buf[ZQV2_DESC_MAX + 1u];
    uint8_t *file_buf = ((uint8_t *)g_zqv2_ui_disp) + ZQV2_INDEX_BUF_SIZE;
    uint32_t pos = 0u;

    if (g_zqv2_count >= ZQV2_MAX_RECIPES) return 0;
    append_str(path, (uint32_t)(sizeof(path) - 1u), &pos, "A:\\RECIPE\\");
    append_str(path, (uint32_t)(sizeof(path) - 1u), &pos, filename);

    for (uint32_t i = 0u; i < ZQV2_READ_BUF_SIZE; i++) file_buf[i] = 0u;
    if (sd_read(path, file_buf, ZQV2_READ_BUF_SIZE - 1u) != 0) {
        return 0;
    }
    file_buf[ZQV2_READ_BUF_SIZE - 1u] = 0u;

    strip_extension(fallback, ZQV2_NAME_MAX, filename);
    if (parse_recipe_ex((const char *)file_buf, fallback, &g_zqv2_recipes[g_zqv2_count], desc_buf)) {
        ascii_to_u16(g_zqv2_desc_u16[g_zqv2_count], ZQV2_DESC_MAX, desc_buf);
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

    /* 1. Try A:\RECIPE\INDEX.TXT first (supports arbitrary filenames).
     * Reuse g_zqv2_ui_disp (2,400 B in Region A, written only later in rebuild_ui_tables). */
    {
        uint8_t *idx_buf = (uint8_t *)g_zqv2_ui_disp;
        append_str(idx_path, (uint32_t)(sizeof(idx_path) - 1u), &pos, "A:\\RECIPE\\INDEX.TXT");
        for (uint32_t i = 0u; i < ZQV2_INDEX_BUF_SIZE; i++) idx_buf[i] = 0u;
        if (sd_read(idx_path, idx_buf, ZQV2_INDEX_BUF_SIZE - 1u) == 0) {
            const char *p = (const char *)idx_buf;
            idx_buf[ZQV2_INDEX_BUF_SIZE - 1u] = 0u;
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
    }

    rebuild_ui_tables();
    return g_zqv2_count;
}

uint32_t zqv2_load_sd_filmsims(zqv2_sd_read_fn sd_read, zqv2_isp_commit_fn commit_fn) {
    uint8_t isp_buf[192] __attribute__((aligned(32)));
    uint32_t loaded = 0u;
    uint32_t slot;
    if (!sd_read || !commit_fn) return 0u;
    for (slot = 0u; slot < ZQV2_SD_FS_MAX; slot++) {
        char path[28];
        char name_buf[ZQV2_SD_FS_NAME_MAX + 1u];
        char desc_buf[ZQV2_SD_FS_DESC_MAX + 1u];
        uint32_t pos = 0u;
        uint32_t i;

        append_str(path, (uint32_t)(sizeof(path) - 1u), &pos, "A:\\FILMSIM\\0");
        path[pos++] = (char)('1' + slot);
        path[pos] = '\0';
        append_str(path, (uint32_t)(sizeof(path) - 1u), &pos, ".ISP");

        for (i = 0u; i < 192u; i++) isp_buf[i] = 0u;
        if (sd_read(path, isp_buf, 192u) != 0) continue;
        if (!commit_fn((uint8_t)(6u + loaded), isp_buf, 192u)) continue;

        name_buf[0] = '\0';
        if (isp_buf[3] == '2' && isp_buf[164] >= 0x20u && isp_buf[164] <= 0x7Eu) {
            isp_buf[164u + ZQV2_SD_FS_NAME_MAX] = 0u;
            copy_ascii(name_buf, ZQV2_SD_FS_NAME_MAX, (const char *)&isp_buf[164]);
        }
        if (name_buf[0] == '\0') {
            uint32_t np = 0u;
            append_str(name_buf, ZQV2_SD_FS_NAME_MAX, &np, "CUSTOM FILM ");
            name_buf[np++] = (char)('1' + slot);
            name_buf[np] = '\0';
        }
        pos = 0u;
        append_str(desc_buf, ZQV2_SD_FS_DESC_MAX, &pos, "SD /FILMSIM/0");
        desc_buf[pos++] = (char)('1' + slot);
        desc_buf[pos] = '\0';
        append_str(desc_buf, ZQV2_SD_FS_DESC_MAX, &pos, ".ISP");

        ascii_to_u16(g_zqp2_sd_name_u16[loaded], ZQV2_SD_FS_NAME_MAX, name_buf);
        ascii_to_u16(g_zqp2_sd_desc_u16[loaded], ZQV2_SD_FS_DESC_MAX, desc_buf);
        loaded++;
    }
    return loaded;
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
