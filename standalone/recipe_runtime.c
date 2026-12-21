#include "recipe_runtime.h"

void zqr_init(zq_runtime *r) {
    if(r){r->journal.valid=0;r->journal.length=0;r->uncertain=0;}
}
static zqr_report report(int result,int jr,uint8_t id,int desired,int applied) {
    zqr_report v={result,jr,id,desired,applied};return v;
}
static zqr_report load(zq_runtime *r,const zq_storage *s) {
    if(!r||!s)return report(ZQR_REJECTED,ZQ_INVALID,0,0,0);
    if(r->uncertain)return report(ZQR_LOCKED,ZQ_UNCERTAIN,0,0,0);
    int rc=zq_load(s,&r->journal);
    if(rc==ZQ_EMPTY)return report(ZQR_NO_SELECTION,rc,0,0,0);
    if(rc!=ZQ_OK)return report(ZQR_STORAGE_ERROR,rc,0,0,0);
    return report(ZQR_NO_SELECTION,ZQ_OK,r->journal.current[10],1,0);
}
static zqr_report apply(zq_runtime *r,const zq_color_adapter *a,zqr_report v) {
    if(!v.desired_id)return v;
    int rc=zq_apply_recipe(a,r->journal.current,r->journal.length,v.desired_id);
    switch(rc) {
        case ZQ_APPLIED:v.result=ZQR_APPLIED;v.applied_verified=1;break;
        case ZQ_ALREADY_APPLIED:v.result=ZQR_ALREADY;v.applied_verified=1;break;
        case ZQ_ROLLBACK_VERIFIED:v.result=ZQR_ROLLED_BACK;break;
        case ZQ_PRECHECK_FAILED:v.result=ZQR_PRECHECK_FAILED;break;
        case ZQ_APPLY_UNCERTAIN:v.result=ZQR_UNCERTAIN;r->uncertain=1;break;
        default:v.result=ZQR_REJECTED;break;
    }
    return v;
}
zqr_report zqr_restore(zq_runtime *r,const zq_storage *s,const zq_color_adapter *a) {
    zqr_report v=load(r,s);
    return v.desired_verified?apply(r,a,v):v;
}
zqr_report zqr_select(zq_runtime *r,const zq_storage *s,const zq_color_adapter *a,uint8_t id) {
    zqr_report v=load(r,s);
    if(!v.desired_verified)return v;
    if(id&&!zq_find(r->journal.current,r->journal.length,id)) {
        v.result=ZQR_REJECTED;return v;
    }
    if(id && (!a || !a->read || !a->write)) {
        v.result=ZQR_REJECTED;return v;
    }
    if(v.desired_id!=id) {
        size_t n=r->journal.length;
        for(size_t i=0;i<n;i++)r->candidate[i]=r->journal.current[i];
        r->candidate[10]=id;
        int rc=zq_commit(s,&r->journal,r->candidate,n);
        if(rc!=ZQ_OK) {
            if(rc==ZQ_UNCERTAIN)r->uncertain=1;
            return report(rc==ZQ_UNCERTAIN?ZQR_UNCERTAIN:ZQR_STORAGE_ERROR,rc,0,0,0);
        }
        v.desired_id=id;
    }
    return apply(r,a,v);
}
