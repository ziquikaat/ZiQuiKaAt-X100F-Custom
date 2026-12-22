#ifndef ZQN_SESSION_BRIDGE_H
#define ZQN_SESSION_BRIDGE_H
#include "recipe_overlay_session.h"
/* Offline composition contract only. Caller must serialize session transitions
 * and prepare; consume the immutable, caller-owned snapshot for one native
 * evaluation. No firmware storage/refresh calls or RAM placement are defined. */
typedef struct {
    uint8_t record[ZQ_RECORD];
    uint32_t enabled;
    uint32_t id;
} zqn_snapshot;
int zqn_prepare(zqo_session *session, zqn_snapshot *out);
uint32_t zqn_snapshot_effective(const zqn_snapshot *snap,uint32_t mode,
  uint32_t override,uint32_t site,uint32_t property,uint32_t bank,
  uint32_t slot,uint32_t stock);
#endif
