#ifndef ZQ_X100F_NATIVE_RECIPE_SCENE_H
#define ZQ_X100F_NATIVE_RECIPE_SCENE_H
#include "x100f_native_color_read.h"
#include "x100f_recipe_ram.h"
#include "recipe_scene.h"

/* Source candidate only, not a boot hook. Every callback must be a qualified,
 * synchronous native operation under a real exclusive X100F 2.12 owner.
 * No mock/default owner. The owner must pin code, stack, pack and callbacks,
 * prevent input/shutter races, own the stock task and recover externally.
 * All return 0 only on independently verified success.
 * admit is read-only and qualifies BOTH directions of the complete raw
 * plan, including stock old-value mirrors, transient order, DR/ISO and ISP.
 * publish verifies actual active ISP state; must not persist settings.
 * show/clear own only a temporary ISP override, never active color.
 * claim consumes the exact Fn3 event and suppresses the stock action and
 * release/repeat; the owner routes other scene events and shutter gating.
 */
typedef struct {
    zqx100f_native_read_lease lease;
    int (*protected_digest)(void *,uint32_t,uint8_t [ZQ_PROTECTED_DIGEST]);
    int (*admit)(void *,uint32_t,const zqx100f_raw_color *,
                 const zqx100f_raw_color *,const zqx100f_intent *);
    int (*publish)(void *,uint32_t,const zqx100f_raw_color *);
    int (*show)(void *,uint32_t,const zqx100f_intent *);
    int (*clear)(void *,uint32_t);
    int (*confirm)(void *,uint32_t,const zqx100f_intent *);
    int (*claim)(void *,uint32_t,unsigned,unsigned,unsigned,int);
} zqx100f_native_recipe_port;
typedef struct {
    zqx100f_native_recipe_port port;
    zq_color_adapter color;
    zqs_preview preview;
    zqs_scene *scene;
    unsigned initialized,retired,busy,pending;
} zqx100f_native_recipe_session;
/* Fresh zeroed storage, stable nonaliasing objects, single task. Never
 * reinitialize after uncertainty. No activation/owner supplied here.
 * Once initialized, observing an unavailable/rejected exclusive lease
 * or an incomplete/invalid/digest-inconsistent snapshot retires the
 * session irreversibly: later operational/shutter admission is denied
 * even if the lease check succeeds again, and no compensation write
 * may follow an observation failure. Recovery is external; restoring
 * a flag is not recovery. ABI and state layout are unchanged. */
int zqx100f_bind_scene_212(zqx100f_native_recipe_session *,zqs_scene *,
                         zqram_view *,const zqp_x100f_exposure *,
                         const zqx100f_native_recipe_port *);
int zqx100f_fn3_request_212(zqx100f_native_recipe_session *,
                          unsigned event,unsigned assignment,unsigned request,int repeat);
int zqx100f_shooting_allowed_212(zqx100f_native_recipe_session *);
#endif
