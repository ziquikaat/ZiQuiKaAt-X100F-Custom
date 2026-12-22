#ifndef ZQ_RECIPE_SELECTION_BOUNDARY_H
#define ZQ_RECIPE_SELECTION_BOUNDARY_H
#include "recipe_overlay_session.h"

/* Host-only bridge. This is a SYNTHETIC fixture identity, not an available
 * camera menu ID, property, ABI, or authority to read native RAM. The 40-byte
 * shape is only a test envelope; actual ingress/ownership remains unqualified.
 * A single caller owns this object and serializes operations. No device I/O.
 * The copied catalog is private host storage, not a device RAM reservation.
 * Initialize a fresh object once; revoke before disposal. Tokens are scoped
 * to that object lifetime, not cryptographic authentication. */
#define ZQSB_RECORD_BYTES 40u
#define ZQSB_FIXTURE_MODE 0x01u
#define ZQSB_FIXTURE_ID 0xf0u
#define ZQSB_FIXTURE_SUBTYPE 0x95u
#define ZQSB_FIXTURE_PROPERTY 0xf095u
#define ZQSB_ROW_COUNT 3u
enum zqsb_result {
 ZQSB_OPEN=1, ZQSB_STAGED=2, ZQSB_SELECTED=3, ZQSB_CLOSED=4, ZQSB_IGNORED=5,
 ZQSB_INPUT=-1, ZQSB_PACK=-2, ZQSB_STALE=-3, ZQSB_RECORD=-4,
 ZQSB_STATE=-5, ZQSB_POLICY=-6
};
enum zqsb_event { ZQSB_OK_EVENT, ZQSB_BACK_EVENT };
typedef struct {
 zqo_session session;
 zq_read_view view;
 zqp_x100f_exposure exposure;
 uint8_t pack[ZQ_CAP];
 size_t pack_size;
 uint64_t serial, token, revision;
 uint8_t staged_id;
 unsigned bound, phase;
} zqsb_adapter;
/* Full validation and copy. The source may not overlap the adapter object.
 * Failure leaves no usable session. The caller verifies the source pack pin. */
int zqsb_init(zqsb_adapter *,const uint8_t *,size_t,const zqp_x100f_exposure *);
int zqsb_start(zqsb_adapter *,uint64_t *token);
/* Focus from a separate synthetic record. Successful focus issues a new
 * revision. Invalid current-session input revokes the session, not merely OK. */
int zqsb_focus(zqsb_adapter *,uint64_t token,const uint8_t *,size_t,uint64_t *revision);
/* OK requires the current focus revision. Back on the current session cancels.
 * Repeat events never commit. No event is inferred from a snapshot. */
int zqsb_event_handle(zqsb_adapter *,uint64_t token,uint64_t revision,enum zqsb_event,int repeat);
int zqsb_intent(zqsb_adapter *,uint64_t token,zqx100f_intent *,uint8_t *);
void zqsb_revoke(zqsb_adapter *);
#endif
