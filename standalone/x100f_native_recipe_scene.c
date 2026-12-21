#include "x100f_native_recipe_scene.h"
#include "x100f_native_lease_lifecycle.h"
#if !defined(__arm__) || !defined(ZQ_X100F_212_NATIVE_TRANSACTION) || ZQ_X100F_212_NATIVE_TRANSACTION != 1
#error "Exact 2.12 source-only ARM transaction build required"
#endif
_Static_assert(sizeof(zqx100f_raw_color)==36,"raw layout changed");
typedef uint32_t (*stock_setter)(uint32_t,uint32_t,uint32_t,uint32_t);
typedef uint32_t (*stock_getter)(uint32_t,uint32_t,uint32_t,uint32_t);
#define SET212 ((stock_setter)(uintptr_t)UINT32_C(0x00bb6ffc))
#define GET212 ((stock_getter)(uintptr_t)UINT32_C(0x00be2500))
typedef zqx100f_native_recipe_session session;
typedef zqx100f_raw_color raw;
typedef struct {uint16_t prop;uint8_t old,new_value;} change;
static int same(const void *a,const void *b,size_t n){
    const uint8_t *x=a,*y=b;for(size_t i=0;i<n;i++)if(x[i]!=y[i])return 0;
    return 1;
}
/* Observing an unavailable/rejected exclusive lease on an initialized
 * session retires it irreversibly; no later check, stock access or
 * callback may re-admit it. Fresh/uninitialized/null storage is
 * rejected without a callback and without retiring. */
static int live(session *s){
    int ok;
    if(!s||!s->initialized||s->retired)return 0;
    ok=s->port.lease.check&&s->port.lease.epoch&&
       s->port.lease.check(s->port.lease.owner,s->port.lease.epoch)==0;
    return zqx100f_lease_observe(s->initialized,&s->retired,ok);
}
static int stop(session *s){s->retired=1;return -1;}
static int flags_clear(session *s){
    return live(s)&&!*(const volatile uint8_t *)(uintptr_t)0x011ace26u&&
           !*(const volatile uint8_t *)(uintptr_t)0x011b4cd5u&&
           !*(const volatile uint8_t *)(uintptr_t)0x011ace25u&&live(s);
}
static int digest(session *s,uint8_t d[ZQ_PROTECTED_DIGEST]){
    return live(s)&&s->port.protected_digest(s->port.lease.owner,s->port.lease.epoch,d)==0&&live(s)?0:-1;
}
static int snapshot(session *s,raw *r,zq_color_state *state){
    uint8_t d[ZQ_PROTECTED_DIGEST],after[ZQ_PROTECTED_DIGEST];
    zq_color_state c;
    /* Any incomplete/invalid/digest-inconsistent observation, including
     * a lease loss inside the raw-read path, is terminal for this
     * session even if a later lease check would succeed. */
    if(digest(s,d)||zqx100f_read_raw_212(&s->port.lease,r)||digest(s,after)||
       !same(d,after,sizeof d)||zqx100f_decode_raw(r,&c)||!live(s)){
        if(s&&s->initialized)s->retired=1;
        return -1;
    }
    for(unsigned i=0;i<sizeof d;i++)c.protected_digest[i]=d[i];
    c.protected_verified=1;
    if(!zq_color_state_valid(&c)){s->retired=1;return -1;}
    *state=c;return 0;
}
static int read_color(void *ctx,zq_color_state *out){
    session *s=ctx;raw r;
    if(!out||!live(s)||s->busy)return -1;
    s->busy=1;int rc=snapshot(s,&r,out);s->busy=0;
    if(rc)return stop(s);
    return 0;
}
/* No special film subtype or Custom WB writes. Restrict writable cells
 * to the exact selected stock WB source, working color and manual Kelvin. */
static uint8_t *cell(raw *r,unsigned p,unsigned src){
    switch(p){
    case 0x1d6:return &r->film;case 0x1ae:return &r->wb;
    case 0x1e2:return &r->dr;case 0x2a:return &r->grain;
    case 0x1ef:return &r->highlight;case 0x1f0:return &r->shadow;
    case 0x1ed:return &r->color;case 0x1ee:return &r->sharpness;
    case 0x1b0:return &r->nr;case 0x1af:return &r->kelvin;
    default:break;
    }
    if(src==0u||(src>=4u&&src<12u)){
        if(p==0x1f3u+src)return &r->wb_pair[src][0];
        if(p==0x200u+src)return &r->wb_pair[src][1];
    }
    return 0;
}
/* Returns ZQX100F_SNAPSHOT_MATCH, ZQX100F_SNAPSHOT_VALID_MISMATCH for
 * a complete valid snapshot whose values differ, or
 * ZQX100F_SNAPSHOT_OBSERVATION_FAILURE (already retired by snapshot). */
static int verify(session *s,const raw *expected,const zq_color_state *goal){
    raw actual;zq_color_state state;
    int observed=snapshot(s,&actual,&state)==0;
    int match=observed&&same(&actual,expected,sizeof actual)&&
              zq_color_state_equal(&state,goal);
    return zqx100f_snapshot_classify(observed,match);
}
static int publish(session *s,const raw *r){
    return flags_clear(s)&&s->port.publish(s->port.lease.owner,s->port.lease.epoch,r)==0&&flags_clear(s)?0:-1;
}
static int guarded_set(session *s,unsigned p,unsigned v){
    /* Absolute stock ARM ABI, working slot only. Never UI wrapper/persist. */
    if(!flags_clear(s))return -1;
    uint32_t ok=SET212(p,v,0u,7u);
    if(!flags_clear(s)||ok!=1u)return -1;
    uint32_t got=GET212(p,0u,0u,7u);
    return flags_clear(s)&&got==v?0:-1;
}
/* Compensate only if every observed byte belongs to the exact attempted
 * forward prefix and protected scope is still intact. Never speculate
 * after a revoked owner or inconsistent raw read. */
static int rollback(session *s,const raw *before,const zq_color_state *base,
                    const change *c,unsigned attempted,unsigned src){
    raw current,allowed=*before;zq_color_state observed;
    if(!flags_clear(s)||snapshot(s,&current,&observed)||
       !same(base->protected_digest,observed.protected_digest,ZQ_PROTECTED_DIGEST))return stop(s);
    for(unsigned i=0;i<attempted;i++){
        uint8_t *a=cell(&allowed,c[i].prop,src),*x=cell(&current,c[i].prop,src);
        if(!a||!x||(*x!=c[i].old&&*x!=c[i].new_value))return stop(s);
        *a=*x;
    }
    if(!same(&current,&allowed,sizeof current))return stop(s);
    while(attempted){
        const change *x=&c[--attempted];
        /* Even if already old, the final owner publication and snapshot
         * must verify restoration. */
        uint8_t *v=cell(&current,x->prop,src);
        if(!v||(*v!=x->old&&guarded_set(s,x->prop,x->old)))return stop(s);
    }
    if(verify(s,before,base)||publish(s,before)||verify(s,before,base))return stop(s);
    return -1; /* forward failed, baseline restored */
}
static int transaction(session *s,const zq_color_state *goal){
    raw before,expected;zq_color_state base,decoded;zqx100f_intent plan;
    change changes[ZQX100F_MAX_VALUES];unsigned n=0;
    if(snapshot(s,&before,&base))return stop(s);
    /* First native candidate: normal color films only, including baseline. */
    if(!zq_color_state_valid(goal)||base.fields[0]>=6u||goal->fields[0]>=6u||
       !same(base.protected_digest,goal->protected_digest,ZQ_PROTECTED_DIGEST)||
       zqx100f_project_fields(goal->fields,&plan)||plan.needs_special_policy||
       !plan.count||plan.count>ZQX100F_MAX_VALUES)return -1;
    expected=before;
    for(unsigned i=0;i<plan.count;i++){
        const zqx100f_value *v=&plan.value[i];
        uint8_t *p=cell(&expected,v->property,plan.wb_source);
        if(!p)return -1;
        if(*p!=v->storage){changes[n++]=(change){v->property,*p,v->storage};*p=v->storage;}
    }
    if(zqx100f_decode_raw(&expected,&decoded))return -1;
    for(unsigned i=0;i<ZQ_PROTECTED_DIGEST;i++)decoded.protected_digest[i]=base.protected_digest[i];
    decoded.protected_verified=1;
    /* Reject any other WB or Kelvin changes, including protected Custom. */
    if(!zq_color_state_equal(&decoded,goal))return -1;
    if(!n)return 0;
    if(!flags_clear(s)||s->port.admit(s->port.lease.owner,s->port.lease.epoch,&before,&expected,&plan)||
       !flags_clear(s))return -1;
    if(verify(s,&before,&base))return stop(s);
    unsigned attempted=0;
    while(attempted<n){
        const change *x=&changes[attempted++];
        if(guarded_set(s,x->prop,x->new_value)){
            if(s->retired)return stop(s);
            goto failed;
        }
    }
    /* Observation failure is terminal: never take another snapshot or
     * write compensation from unvalidated state. Only a complete valid
     * mismatch may enter rollback's exact-prefix/digest/owner checks. */
    {
        int v=verify(s,&expected,goal);
        if(v==ZQX100F_SNAPSHOT_OBSERVATION_FAILURE)return stop(s);
        if(zqx100f_compensation_allowed(v))goto failed;
    }
    if(publish(s,&expected)){
        if(s->retired)return stop(s);
        goto failed;
    }
    {
        int v=verify(s,&expected,goal);
        if(v==ZQX100F_SNAPSHOT_OBSERVATION_FAILURE)return stop(s);
        if(zqx100f_compensation_allowed(v))goto failed;
    }
    return 0;
failed:
    return rollback(s,&before,&base,changes,attempted,plan.wb_source);
}
static int write_color(void *ctx,const zq_color_state *goal){
    session *s=ctx;
    if(!live(s)||s->busy||s->pending||!goal)return -1;
    s->busy=1;int rc=transaction(s,goal);s->busy=0;
    return rc;
}
static int show(void *ctx,const uint8_t r[ZQ_RECORD]){
    session *s=ctx;zqx100f_intent p;raw current;zq_color_state state;
    if(!live(s)||s->busy||s->pending||zqx100f_project_record(r,&p)||p.needs_special_policy)return -1;
    s->busy=1;
    if(snapshot(s,&current,&state)){s->busy=0;return stop(s);}
    if(state.fields[0]>=6u){s->busy=0;return -1;}
    s->pending=1;
    int rc=s->port.show(s->port.lease.owner,s->port.lease.epoch,&p);
    s->busy=0;return rc==0&&live(s)?0:-1;
}
static int clear(void *ctx){
    session *s=ctx;
    if(!s||s->busy)return -1;
    if(!s->pending)return live(s)?0:-1;
    /* Lease loss is uncertain; never call stock on a stale owner. */
    if(!live(s))return stop(s);
    s->busy=1;s->pending=0;
    int rc=s->port.clear(s->port.lease.owner,s->port.lease.epoch);
    s->busy=0;return rc==0&&live(s)?0:stop(s);
}
static int confirm(void *ctx,const uint8_t r[ZQ_RECORD]){
    session *s=ctx;zqx100f_intent p;
    if(!live(s)||s->busy||s->pending||zqx100f_project_record(r,&p)||p.needs_special_policy)return -1;
    s->busy=1;int rc=s->port.confirm(s->port.lease.owner,s->port.lease.epoch,&p);
    s->busy=0;return rc==0&&live(s)?0:stop(s);
}
int zqx100f_bind_scene_212(session *s,zqs_scene *scene,zqram_view *ram,
                         const zqp_x100f_exposure *exposure,const zqx100f_native_recipe_port *p){
    if(!s||s->initialized||s->retired||!scene||!ram||!exposure||!exposure->read_min_effective_iso||
       !p||!p->lease.owner||!p->lease.epoch||!p->lease.check||!p->protected_digest||
       !p->admit||!p->publish||!p->show||!p->clear||!p->confirm||!p->claim)return -1;
    s->initialized=1;s->port=*p;s->scene=scene;
    if(!live(s)||ram->owner!=p->lease.owner||ram->boot_epoch!=p->lease.epoch)return stop(s);
    const zq_read_view *v=zqram_read_view(ram);
    if(!v)return stop(s);
    s->color=(zq_color_adapter){s,read_color,write_color};
    s->preview=(zqs_preview){s,show,clear,confirm};
    zqs_init(scene,v,&s->color,exposure,&s->preview);
    return scene->bound&&live(s)?0:stop(s);
}
int zqx100f_fn3_request_212(session *s,unsigned event,unsigned assignment,unsigned request,int repeat){
    if(!live(s)||s->busy||event!=4u||assignment!=9u||request!=13u)return ZQS_BAD_EVENT;
    s->busy=1;
    int claimed=s->port.claim(s->port.lease.owner,s->port.lease.epoch,event,assignment,request,repeat);
    s->busy=0;
    if(claimed||!live(s))return ZQS_LOCKED;
    return zqs_fn3(s->scene,repeat);
}
int zqx100f_shooting_allowed_212(session *s){
    return live(s)&&!s->busy&&!s->pending&&zqs_shooting_allowed(s->scene);
}
