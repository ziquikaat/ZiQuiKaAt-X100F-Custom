#ifndef ZQ_RECIPE_RUNTIME_H
#define ZQ_RECIPE_RUNTIME_H
#include "recipe_apply.h"

/* Host-only integration of the original journal and logical apply adapter.
 * These functions NEVER implement a camera boot hook, hardware HAL or SD
 * driver. Callers explicitly initiate each operation; no retry or timer. */
typedef struct {
    zq_workspace journal;
    uint8_t candidate[ZQ_CAP];
    int uncertain;
} zq_runtime;

enum zqr_result {
    ZQR_APPLIED=0, ZQR_NO_SELECTION=1, ZQR_ALREADY=2,
    ZQR_STORAGE_ERROR=-1, ZQR_REJECTED=-2, ZQR_ROLLED_BACK=-3,
    ZQR_UNCERTAIN=-4, ZQR_PRECHECK_FAILED=-5, ZQR_LOCKED=-6
};
typedef struct {
    int result;
    int journal_result;
    uint8_t desired_id;
    int desired_verified;
    int applied_verified;
} zqr_report;

/* Initialize only a fresh explicitly authorized session. This is not a
 * recovery/reset operation and cannot prove prior uncertain device state. */
void zqr_init(zq_runtime *);
zqr_report zqr_restore(zq_runtime *, const zq_storage *, const zq_color_adapter *);
zqr_report zqr_select(zq_runtime *, const zq_storage *, const zq_color_adapter *, uint8_t);
#endif
