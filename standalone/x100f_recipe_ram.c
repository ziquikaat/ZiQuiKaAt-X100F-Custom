#include "x100f_recipe_ram.h"

static int valid_range(const void *p,size_t n) {
    return p && n && (uintptr_t)p<=UINTPTR_MAX-(n-1u);
}
static int overlaps(const void *a,size_t n,const void *b,size_t m) {
    uintptr_t x=(uintptr_t)a,y=(uintptr_t)b;
    return x<=y?y-x<n:x-y<m;
}
static int valid_output(const zqram_view *v,void *out,size_t n) {
    return valid_range(out,n)&&!overlaps(out,n,v->pack,v->length)
        &&!overlaps(out,n,v,sizeof *v);
}
static int retire(zqram_view *v) {
    v->state=ZQRAM_RETIRED;
    return -1;
}
static int check(void *ctx) {
    zqram_view *v=ctx;
    if(!v||v->state!=ZQRAM_READY)return -1;
    if(v->pinned(v->owner,v->pack,v->length,v->boot_epoch)!=0)return retire(v);
    /* Reject header replacement, including a resealed pack, in addition to the
     * loader's immutable-range contract and compact record fingerprints. */
    for(size_t i=0;i<ZQ_HEADER;i++)if(v->pack[i]!=v->header[i])return retire(v);
    return 0;
}
static int size_file(void *ctx,unsigned slot,size_t *out) {
    zqram_view *v=ctx;
    if(check(v)!=0||slot>1||!valid_output(v,out,sizeof *out))return -1;
    if(slot==1)return 1;
    *out=v->length;
    return 0;
}
static int read_file(void *ctx,unsigned slot,size_t off,uint8_t *out,size_t n) {
    zqram_view *v=ctx;
    if(check(v)!=0||slot||!n||n>ZQ_RECORD||off>v->length||n>v->length-off||
       !valid_output(v,out,n))return -1;
    /* No pack pointer escapes. Publish nothing if pin revoked during copy. */
    uint8_t tmp[ZQ_RECORD];
    for(size_t i=0;i<n;i++)tmp[i]=v->pack[off+i];
    if(check(v)!=0)return -1;
    for(size_t i=0;i<n;i++)out[i]=tmp[i];
    return 0;
}
int zqram_init(zqram_view *v,const uint8_t *pack,size_t n,uint32_t epoch,
               void *owner,zqram_pin_check pinned) {
    if(!v||v->state!=ZQRAM_FRESH)return -1;
    if(n<ZQ_HEADER||n>ZQ_CAP||!valid_range(pack,n)||!epoch||!pinned||
       overlaps(pack,n,v,sizeof *v))return retire(v);
    if(pinned(owner,pack,n,epoch)!=0)return retire(v);
    if(zq_validate(pack,n)!=ZQ_OK||pinned(owner,pack,n,epoch)!=0)return retire(v);
    v->pack=pack;v->length=n;v->owner=owner;v->pinned=pinned;v->boot_epoch=epoch;
    for(size_t i=0;i<ZQ_HEADER;i++)v->header[i]=pack[i];
    v->view.context=v;v->view.check=check;v->view.size=size_file;v->view.read=read_file;
    v->state=ZQRAM_READY;
    return check(v);
}
const zq_read_view *zqram_read_view(zqram_view *v) {
    return check(v)==0?&v->view:0;
}
void zqram_revoke(zqram_view *v) {
    if(v)v->state=ZQRAM_RETIRED;
}
