#include "x100f_v2_sd_recipes.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

typedef struct {
    const char *path;
    const char *content;
} mock_file_t;

static const mock_file_t *g_mock_fs = NULL;

static int mock_sd_read(char *path_mut, uint8_t *buf, uint32_t max_len) {
    if (!g_mock_fs) return -1;
    for (int i = 0; g_mock_fs[i].path != NULL; i++) {
        if (strcmp(g_mock_fs[i].path, path_mut) == 0) {
            size_t len = strlen(g_mock_fs[i].content);
            if (len >= max_len) len = max_len - 1u;
            memcpy(buf, g_mock_fs[i].content, len);
            buf[len] = 0u;
            return 0;
        }
    }
    return -1;
}

static void assert_u16_eq(const uint16_t *u16, const char *ascii) {
    assert(u16 != NULL);
    size_t n = strlen(ascii);
    for (size_t i = 0; i < n; i++) {
        assert(u16[i] == (uint16_t)(uint8_t)ascii[i]);
    }
    assert(u16[n] == 0u);
}

static void test_empty_folder(void) {
    static const mock_file_t empty_fs[] = { { NULL, NULL } };
    g_mock_fs = empty_fs;
    assert(zqv2_load_from_sd(mock_sd_read) == 0u);
    assert(zqv2_recipe_count() == 0u);
    assert(zqv2_get_recipe(0u) == NULL);
    assert(g_zqv2_ui_rows[0] == ZQV2_TOKEN_EMPTY);
    assert(g_zqv2_ui_rows[2] == 0x7FFFFFFEu);
    assert_u16_eq(zqv2_get_string(ZQV2_STR_NAME_BASE), "No recipes in /RECIPE");
}

static void test_index_txt_and_json_with_custom_filmsims(void) {
    static const mock_file_t fs[] = {
        {
            "A:\\RECIPE\\INDEX.TXT",
            "# User recipe list\n"
            "Kodak_Gold.txt\n"
            "Classic_Cuban.json\n"
            "Missing_File.txt\n"
        },
        {
            "A:\\RECIPE\\Kodak_Gold.txt",
            "name = Kodak Gold 200\n"
            "film = CLASSIC_NEG\n"
            "wb = 5500K\n"
            "wb_r = +3\n"
            "wb_b = -5\n"
            "highlight = -1\n"
            "shadow = +2\n"
            "color = +2\n"
            "sharpness = -1\n"
            "nr = -3\n"
            "dr = 200\n"
            "grain = WEAK\n"
        },
        {
            "A:\\RECIPE\\Classic_Cuban.json",
            "{\n"
            "  \"name\": \"Classic Cuban Neg\",\n"
            "  \"desc\": \"Warm vintage street\",\n"
            "  \"film\": \"REALA_ACE\",\n"
            "  \"wb\": \"AUTO\",\n"
            "  \"wb_r\": 4,\n"
            "  \"wb_b\": -5,\n"
            "  \"highlight\": -2,\n"
            "  \"shadow\": 1,\n"
            "  \"color\": 4,\n"
            "  \"dr\": \"400\",\n"
            "  \"grain\": \"STRONG\"\n"
            "}\n"
        },
        { NULL, NULL }
    };
    g_mock_fs = fs;
    assert(zqv2_load_from_sd(mock_sd_read) == 2u);
    assert(zqv2_recipe_count() == 2u);

    const zqv2_recipe_t *r0 = zqv2_get_recipe(0u);
    assert(r0 != NULL);
    assert(strcmp(r0->name, "Kodak Gold 200") == 0);
    assert(r0->film_sim == ZQV2_FS_CLASSIC_NEG);
    assert(r0->wb_mode == 15u && r0->kelvin == 5500u);
    assert(r0->wb_r == 3 && r0->wb_b == -5);
    assert(r0->highlight == -1 && r0->shadow == 2 && r0->color == 2);
    assert(r0->sharpness == -1 && r0->nr == -3);
    assert(r0->dr_mode == 2u && r0->grain == 1u);
    assert_u16_eq(zqv2_get_string(ZQV2_STR_NAME_BASE + 0u), "Kodak Gold 200");
    assert_u16_eq(zqv2_get_string(ZQV2_STR_DESC_BASE + 0u), "ClassicNeg R+3 B-5");

    const zqv2_recipe_t *r1 = zqv2_get_recipe(1u);
    assert(r1 != NULL);
    assert(strcmp(r1->name, "Classic Cuban Neg") == 0);
    assert(r1->film_sim == ZQV2_FS_REALA_ACE);
    assert(r1->wb_mode == 3u && r1->wb_r == 4 && r1->wb_b == -5);
    assert(r1->dr_mode == 3u && r1->grain == 2u);
    assert_u16_eq(zqv2_get_string(ZQV2_STR_NAME_BASE + 1u), "Classic Cuban Neg");
    assert_u16_eq(zqv2_get_string(ZQV2_STR_DESC_BASE + 1u), "Warm vintage street");

    assert(g_zqv2_ui_rows[0] == ZQV2_TOKEN_BASE + 0u);
    assert(g_zqv2_ui_rows[2] == ZQV2_TOKEN_BASE + 1u);
    assert(g_zqv2_ui_rows[4] == 0x7FFFFFFEu);
}

static void test_auto_probe_without_index(void) {
    static const mock_file_t fs[] = {
        { "A:\\RECIPE\\01.TXT", "film=ETERNA\nwb=DAYLIGHT\n" },
        { "A:\\RECIPE\\02.JSON", "{\"film\":\"NOSTALGIC_NEG\",\"wb_r\":2,\"wb_b\":-2}" },
        { NULL, NULL }
    };
    g_mock_fs = fs;
    assert(zqv2_load_from_sd(mock_sd_read) == 2u);
    assert(zqv2_get_recipe(0u)->film_sim == ZQV2_FS_ETERNA);
    assert(zqv2_get_recipe(1u)->film_sim == ZQV2_FS_NOSTALGIC_NEG);
}

int main(void) {
    test_empty_folder();
    test_index_txt_and_json_with_custom_filmsims();
    test_auto_probe_without_index();
    printf("test_x100f_v2_sd_recipes: ALL PASS\n");
    return 0;
}
