#ifndef ZQ_RECIPE_SCENE_H
#define ZQ_RECIPE_SCENE_H
#include "recipe_picker.h"

/* Camera scene integration CONTRACT only; no native device implementation.
 * The caller owns one exclusive color/exposure/render/media scope from Fn3
 * until verified close, including consuming button press/release/repeats and
 * preventing shutter events from leaking while the scene owns input.
 * Each callback must be synchronous, bounded and must not change settings
 * outside its specified scope. No native hooks, addresses or persistent IO.
 */
typedef struct {
    void *context;
    /* Temporary live-view candidate, NOT the active shooting state. Return 0
     * only after independent confirmation of actual rendered live view.
     * Even on failure, clear must be callable once (without media access).
     * Never write C1-C7, SD, calibration, ISO, or persistent state. */
    int (*show)(void *,const uint8_t [ZQ_RECORD]);
    /* Remove temporary rendering override and confirm original live view.
     * Return nonzero if restoration is uncertain. */
    int (*clear)(void *);
    /* After verified active apply, confirm stock shooting live view reflects
     * the requested record with no preview override; no simulated receipt
     * can establish real ISP output or JPEG proof. */
    int (*confirm_committed)(void *,const uint8_t [ZQ_RECORD]);
} zqs_preview;

enum zqs_result {
    ZQS_CLOSED=0, ZQS_READY=1, ZQS_PREVIEW=2, ZQS_COMMITTED=3,
    ZQS_BUSY=-1, ZQS_UNBOUND=-2, ZQS_STORAGE=-3, ZQS_REJECTED=-4,
    ZQS_PREVIEW_REQUIRED=-5, ZQS_PREVIEW_FAILED=-6,
    ZQS_ISO_UNRESOLVED=-7, ZQS_ISO_LOW=-8, ZQS_LOCKED=-9,
    ZQS_ROLLED_BACK=-10, ZQS_BAD_EVENT=-11, ZQS_QUICK_UNAVAILABLE=-12
};
typedef struct {
    zqp_picker picker;
    zq_compact catalog;
    zq_color_state baseline;
    uint8_t candidate[ZQ_RECORD];
    const zq_read_view *view;
    const zq_color_adapter *color;
    const zqs_preview *preview;
    unsigned opened,busy,locked,staged,bound;
    int result;
} zqs_scene;
/* Only for fresh, independently qualified scope. Never reset uncertainty
 * merely by reinitializing; real recovery remains external. */
void zqs_init(zqs_scene *,const zq_read_view *,const zq_color_adapter *,
              const zqp_x100f_exposure *,const zqs_preview *);
/* Fn3 event (non-repeat) opens one bounded read-only library. No color write.
 * A second Fn3 while open is consumed, not forwarded. */
int zqs_fn3(zqs_scene *,int repeat);
int zqs_quick_choices(zqs_scene *,uint8_t [ZQP_QUICK_COUNT]);
/* Quick filter selection and All navigation both stage a temporary preview. */
int zqs_quick(zqs_scene *,enum zqp_quick_slot);
int zqs_move(zqs_scene *,enum zqp_event);
int zqs_view(zqs_scene *,zqp_screen *);
int zqs_preview_current(zqs_scene *);
int zqs_ok(zqs_scene *,int repeat);
int zqs_back(zqs_scene *,int repeat);
/* Lease revocation must clear preview before close; no reliance on card. */
int zqs_media_lost(zqs_scene *);
int zqs_shooting_allowed(const zqs_scene *);
#endif
