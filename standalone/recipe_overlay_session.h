#ifndef ZQ_RECIPE_OVERLAY_SESSION_H
#define ZQ_RECIPE_OVERLAY_SESSION_H
#include "recipe_picker.h"
#include "x100f_recipe_projection.h"

/* HOST-ONLY. Stores desired numeric intents, not hardware-applied receipts.
 * Caller owns stable read-only media lease and serialized access from open
 * through disable/revocation. No native addresses, storage write port,
 * active-color adapter, persistence or publication implementation.
 * Never route an intent to a device until every native field/context,
 * event, owned memory and refresh edge is independently qualified. */
enum zqo_result {
 ZQO_CLOSED=0, ZQO_OPEN=1, ZQO_STAGED=2, ZQO_SELECTED=3,
 ZQO_UNBOUND=-1, ZQO_BUSY=-2, ZQO_MEDIA=-3, ZQO_BAD_EVENT=-4,
 ZQO_ISO_UNKNOWN=-5, ZQO_ISO_LOW=-6, ZQO_NEED_STAGE=-7
};
typedef struct {
 zqp_picker picker;
 zq_compact catalog;
 const zq_read_view *view;
 zqp_x100f_exposure exposure;
 uint8_t candidate[ZQ_RECORD], selected_record[ZQ_RECORD];
 zqx100f_intent preview, selected;
 uint8_t preview_id, selected_id;
 unsigned opened,busy,bound;
} zqo_session;
void zqo_init(zqo_session *,const zq_read_view *,const zqp_x100f_exposure *);
int zqo_fn3(zqo_session *,int repeat);
int zqo_focus(zqo_session *,enum zqp_event);
int zqo_preview(zqo_session *);
int zqo_ok(zqo_session *,int repeat);
int zqo_back(zqo_session *,int repeat);
int zqo_view(zqo_session *,zqp_screen *);
int zqo_intent(zqo_session *,zqx100f_intent *,uint8_t *id);
void zqo_media_lost(zqo_session *);
void zqo_disable(zqo_session *);
#endif
