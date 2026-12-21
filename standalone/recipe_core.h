#ifndef ZQ_RECIPE_CORE_H
#define ZQ_RECIPE_CORE_H
#include <stddef.h>
#include <stdint.h>

/* Private ZiQuiKaAt format, not a Fujifilm DAT or a device address map.
 * HAL is hypothetical: no camera implementation or deployment permission. */
/* Format profile is compile-time and must match across all translation units.
 * Default ZQF1 retains its original byte encoding; ZQF2 is host-only. */
#if defined(ZQ_EXTENDED_FORMAT) && ZQ_EXTENDED_FORMAT
#define ZQ_MAGIC "ZQF2"
#define ZQ_VERSION_CHAR '2'
#define ZQ_WB_BIAS 9
#else
#define ZQ_MAGIC "ZQF1"
#define ZQ_VERSION_CHAR '1'
#define ZQ_WB_BIAS 8
#endif
#define ZQ_LIMIT 255u
#define ZQ_HEADER 16u
#define ZQ_RECORD 96u
#define ZQ_CAP (ZQ_HEADER + ZQ_LIMIT * ZQ_RECORD)
enum zq_result { ZQ_OK=0, ZQ_EMPTY=1, ZQ_INVALID=-1, ZQ_IO=-2,
                 ZQ_CONFLICT=-3, ZQ_UNCERTAIN=-4, ZQ_INCOMPATIBLE=-5 };
typedef struct {
    void *context;
    /* read: 0 success, 1 absent, negative failure. Never exceed capacity. */
    int (*read)(void *, unsigned, uint8_t *, size_t, size_t *);
    /* replace only requested slot, durably flush before returning success.
       Interrupted/failed replacement may damage that slot, not the other. */
    int (*replace)(void *, unsigned, const uint8_t *, size_t);
} zq_storage;
typedef struct {
    uint8_t current[ZQ_CAP], scratch[ZQ_CAP];
    size_t length;
    unsigned slot;
    int valid;
} zq_workspace;
/* Encoded records contain portable logical codes, NOT physical field IDs.
   Selection is a desired recipe, not evidence the camera applied it. */
/* Shared logical record validator for bounded read-only catalog. */
int zq_wb_valid(unsigned value);
int zq_kelvin_valid(unsigned value);
int zq_fields_valid(const uint8_t *fields); /* 13 logical color fields, not raw firmware */
int zq_record_valid(const uint8_t *record);
int zq_seal(uint8_t *blob, size_t length, uint32_t generation);
int zq_validate(const uint8_t *blob, size_t length);
int zq_load(const zq_storage *storage, zq_workspace *ws);
int zq_commit(const zq_storage *storage, zq_workspace *ws,
              uint8_t *candidate, size_t length);
const uint8_t *zq_find(const uint8_t *blob, size_t length, uint8_t id);
uint32_t zq_generation(const uint8_t *blob);
#endif
