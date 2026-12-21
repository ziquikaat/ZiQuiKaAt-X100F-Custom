#include "preload_guard.h"
#include <stddef.h>
#include <stdint.h>

static uint32_t finish(zqpg_outcome *o,uint32_t result,uint32_t reason,uint32_t restored,uint32_t complete) {
    if(o!=NULL) {
        o->result=result; o->reason=reason;
        o->original_mask_restored=restored;
        o->modeled_publication_complete=complete;
        o->actual_handoff_permitted=0u;
    }
    return result;
}
static uint32_t usable(const zqpg_state *s) {
    return s->owner!=0u && s->lease!=0u && s->mask>=1u && s->mask<=3u &&
        s->core<2u && s->controllable==1u;
}
static uint32_t paired(const zqpg_state *s,const zqpg_state *initial) {
    return usable(s) && s->owner==initial->owner && s->lease==initial->lease;
}
static uint32_t consistent(const zqpg_state *s) {
    return (s->mask & (1u<<s->core))!=0u;
}
static uint32_t observe_once(const zqpg_adapter *a,zqpg_state *s) {
    s->owner=0u;s->lease=0u;s->mask=0u;s->core=2u;s->controllable=0u;
    return a->observe(a->ctx,s)==ZQPG_OK && usable(s);
}
/* Two independent coherent observations must agree; repeated false receipts
 * are still possible with an unqualified adapter. Never grant hardware rights. */
static uint32_t observe(const zqpg_adapter *a,zqpg_state *s) {
    zqpg_state again;
    if(!observe_once(a,s) || !observe_once(a,&again)) return 0u;
    return s->owner==again.owner && s->lease==again.lease &&
        s->mask==again.mask && s->core==again.core &&
        s->controllable==again.controllable;
}
static uint32_t restored(const zqpg_state *s,const zqpg_state *initial) {
    return paired(s,initial) && s->mask==initial->mask && consistent(s);
}
/* This path is entered only for known completion, never for unknown execution.
 * One explicit restore attempt; no repeat if it fails or ownership is lost. */
static uint32_t recover(const zqpg_adapter *a,const zqpg_state *initial,zqpg_outcome *o,uint32_t reason) {
    zqpg_state now;
    if(!observe(a,&now) || !paired(&now,initial))
        return finish(o,ZQPG_UNCERTAIN,ZQPG_OBSERVE_LOST,0u,0u);
    if(restored(&now,initial))
        return finish(o,ZQPG_RESTORED,reason,1u,0u);
    if(a->set_mask(a->ctx,initial->owner,initial->lease,initial->mask)!=ZQPG_OK)
        return finish(o,ZQPG_UNCERTAIN,ZQPG_RESTORE_UNKNOWN,0u,0u);
    if(!observe(a,&now) || !restored(&now,initial))
        return finish(o,ZQPG_UNCERTAIN,ZQPG_RESTORE_READBACK,0u,0u);
    return finish(o,ZQPG_RESTORED,reason,1u,0u);
}
static uint32_t overlaps(const void *a,size_t an,const void *b,size_t bn) {
    uintptr_t x=(uintptr_t)a,y=(uintptr_t)b;
    /* Subtraction only in ordered direction, avoiding end-address overflow. */
    return x<=y ? y-x<an : x-y<bn;
}
uint32_t zqpg_run(const zqpg_adapter *adapter,zqpg_outcome *out) {
    zqpg_adapter a;
    zqpg_state initial,now;
    uint32_t core,target,status;
    if(out==NULL) return ZQPG_REFUSED;
    if(adapter==NULL) return finish(out,ZQPG_REFUSED,ZQPG_BAD_ADAPTER,0u,0u);
    if(overlaps(adapter,sizeof(*adapter),out,sizeof(*out))) return ZQPG_REFUSED;
    if(adapter->abi!=ZQPG_ABI || adapter->bytes!=sizeof(*adapter) ||
        adapter->observe==NULL || adapter->set_mask==NULL || adapter->publish_cache==NULL)
        return finish(out,ZQPG_REFUSED,ZQPG_BAD_ADAPTER,0u,0u);
    a.abi=adapter->abi;a.bytes=adapter->bytes;a.ctx=adapter->ctx;
    a.observe=adapter->observe;a.set_mask=adapter->set_mask;a.publish_cache=adapter->publish_cache;
    if(!observe(&a,&initial) || !consistent(&initial))
        return finish(out,ZQPG_REFUSED,ZQPG_INITIAL,0u,0u);
    for(core=0u;core<2u;core++) {
        zqpg_cache_receipt proof;
        target=1u<<core;
        status=a.set_mask(a.ctx,initial.owner,initial.lease,target);
        if(status==ZQPG_REJECTED)
            return recover(&a,&initial,out,ZQPG_SET_REJECT);
        if(status!=ZQPG_OK)
            return finish(out,ZQPG_UNCERTAIN,ZQPG_SET_UNKNOWN,0u,0u);
        if(!observe(&a,&now) || !paired(&now,&initial))
            return finish(out,ZQPG_UNCERTAIN,ZQPG_OBSERVE_LOST,0u,0u);
        if(now.mask!=target || now.core!=core)
            return recover(&a,&initial,out,ZQPG_AFFINITY_MISMATCH);
        proof.owner=0u;proof.lease=0u;proof.core=2u;proof.barriers_verified=0u;
        status=a.publish_cache(a.ctx,initial.owner,initial.lease,core,&proof);
        if(status!=ZQPG_OK && status!=ZQPG_REJECTED)
            return finish(out,ZQPG_UNCERTAIN,ZQPG_CACHE_UNKNOWN,0u,0u);
        if(proof.owner!=initial.owner || proof.lease!=initial.lease)
            return finish(out,ZQPG_UNCERTAIN,ZQPG_CACHE_OWNER,0u,0u);
        if(status==ZQPG_REJECTED)
            return recover(&a,&initial,out,ZQPG_CACHE_REJECT);
        if(proof.core!=core || proof.barriers_verified!=1u)
            return recover(&a,&initial,out,ZQPG_CACHE_PROOF);
    }
    if(a.set_mask(a.ctx,initial.owner,initial.lease,initial.mask)!=ZQPG_OK)
        return finish(out,ZQPG_UNCERTAIN,ZQPG_RESTORE_UNKNOWN,0u,0u);
    if(!observe(&a,&now) || !restored(&now,&initial))
        return finish(out,ZQPG_UNCERTAIN,ZQPG_RESTORE_READBACK,0u,0u);
    return finish(out,ZQPG_MODEL_READY,ZQPG_MODEL_COMPLETE,1u,1u);
}
