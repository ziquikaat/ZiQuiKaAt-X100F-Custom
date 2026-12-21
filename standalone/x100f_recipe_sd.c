#include "x100f_recipe_sd.h"

#define ZQSD_MAX_TIMEOUT_MS UINT32_C(60000)
#define ZQSD_MAX_POLLS UINT32_C(4096)

static int lease_ok(zqsd_view *v) {
    return v->port.check_lease(v->port.context,v->epoch)==0;
}
static int check(void *ctx) {
    zqsd_view *v=(zqsd_view *)ctx;
    if(!v||v->state!=ZQSD_IDLE)return -1;
    if(!lease_ok(v)){v->state=ZQSD_RETIRED;return -1;}
    return 0;
}
static int receipt_matches(const zqsd_view *v,const zqsd_receipt *r) {
    const zqsd_request *req=&v->request;
    return req->epoch==v->epoch&&req->sequence==v->next_sequence
        &&req->op==v->expected_op&&req->slot==v->expected_slot
        &&req->offset==v->expected_offset&&req->length==v->expected_length
        &&r->epoch==v->epoch&&r->sequence==v->next_sequence
        &&r->op==v->expected_op&&r->slot==v->expected_slot
        &&r->result<=ZQSD_IO_ERROR&&r->bytes!=UINT32_MAX;
}

/* Keep all async-owned storage outside the caller's stack and never publish
 * read data until the exact terminal receipt and renewed lease are proven. */
static int request(zqsd_view *v,uint32_t op,unsigned slot,uint32_t offset,
                   uint32_t n,zqsd_receipt *out) {
    if(!out||slot>1||check(v)!=0)return -1;
    if(v->next_sequence==UINT32_MAX){v->state=ZQSD_RETIRED;return -1;}
    zqsd_request *r=&v->request;
    r->epoch=v->epoch;r->sequence=++v->next_sequence;
    r->op=op;r->slot=slot;r->offset=offset;r->length=n;
    v->expected_op=op;v->expected_slot=slot;
    v->expected_offset=offset;v->expected_length=n;
    for(size_t i=0;i<sizeof r->data;i++)r->data[i]=0;
    uint32_t start=v->port.ticks_ms(v->port.context);
    v->state=ZQSD_IN_FLIGHT; /* before submit, including synchronous completion */
    int s=v->port.submit(v->port.context,r);
    if(s==ZQSD_NOT_QUEUED){
        v->state=lease_ok(v)?ZQSD_IDLE:ZQSD_RETIRED;
        return -1;
    }
    if(s!=ZQSD_ACCEPTED){v->state=ZQSD_QUARANTINED;return -1;}
    for(uint32_t i=0;i<v->poll_limit;i++){
        if(!lease_ok(v)||(uint32_t)(v->port.ticks_ms(v->port.context)-start)>=v->timeout_ms)
            break;
        zqsd_receipt got={0,0,UINT32_MAX,UINT32_MAX,UINT32_MAX,UINT32_MAX};
        int p=v->port.poll(v->port.context,r,&got);
        if(p==ZQSD_TERMINAL){
            if(!receipt_matches(v,&got)){v->state=ZQSD_QUARANTINED;return -1;}
            /* Port has surrendered every reference by contract. Do not
             * expose receipt/buffer if lease changed during completion. */
            if(!lease_ok(v)){v->state=ZQSD_RETIRED;return -1;}
            if((uint32_t)(v->port.ticks_ms(v->port.context)-start)>=v->timeout_ms){
                v->state=ZQSD_RETIRED;return -1;
            }
            v->state=ZQSD_IDLE;
            *out=got;return 0;
        }
        if(p!=ZQSD_PENDING)break;
        if(i+1u<v->poll_limit)v->port.cooperate(v->port.context);
    }
    /* No abort/reuse/free on timeout, removal or ambiguous submit/poll. */
    v->state=ZQSD_QUARANTINED;
    return -1;
}

static int size_file(void *ctx,unsigned slot,size_t *n) {
    zqsd_view *v=(zqsd_view *)ctx;
    zqsd_receipt r;
    if(!n||request(v,ZQSD_SIZE,slot,0,0,&r)!=0)return -1;
    if(r.result==ZQSD_ABSENT&&r.bytes==0)return 1;
    if(r.result!=ZQSD_OK)return -1;
    #if SIZE_MAX < UINT32_MAX
    if(r.bytes>SIZE_MAX)return -1;
    #endif
    *n=(size_t)r.bytes;return 0;
}
static int read_file(void *ctx,unsigned slot,size_t off,uint8_t *dst,size_t n) {
    zqsd_view *v=(zqsd_view *)ctx;
    if(!dst||!n||n>ZQ_RECORD||off>ZQ_CAP||n>ZQ_CAP-off)return -1;
    zqsd_receipt r;
    if(request(v,ZQSD_READ,slot,(uint32_t)off,(uint32_t)n,&r)!=0||
       r.result!=ZQSD_OK||r.bytes!=n)return -1;
    for(size_t i=0;i<n;i++)dst[i]=v->request.data[i];
    return 0;
}

int zqsd_init(zqsd_view *v,const zqsd_port *p,uint32_t epoch,
              uint32_t timeout_ms,uint32_t poll_limit) {
    if(!v||v->state!=ZQSD_FRESH||!p||!epoch||
       !timeout_ms||timeout_ms>ZQSD_MAX_TIMEOUT_MS||
       !poll_limit||poll_limit>ZQSD_MAX_POLLS||
       !p->check_lease||!p->submit||!p->poll||!p->ticks_ms||!p->cooperate)
        return -1;
    if(p->check_lease(p->context,epoch)!=0)return -1;
    v->port=*p;v->epoch=epoch;v->next_sequence=0;
    v->timeout_ms=timeout_ms;v->poll_limit=poll_limit;
    v->view.context=v;v->view.check=check;
    v->view.size=size_file;v->view.read=read_file;v->state=ZQSD_IDLE;
    return 0;
}
const zq_read_view *zqsd_read_view(zqsd_view *v) {
    return v&&check(v)==0?&v->view:0;
}
int zqsd_drain(zqsd_view *v) {
    if(!v||v->state!=ZQSD_QUARANTINED)return -1;
    zqsd_receipt r={0,0,UINT32_MAX,UINT32_MAX,UINT32_MAX,UINT32_MAX};
    int p=v->port.poll(v->port.context,&v->request,&r);
    if(p==ZQSD_PENDING)return 0;
    if(p!=ZQSD_TERMINAL||!receipt_matches(v,&r))return -1;
    v->state=ZQSD_RETIRED;return 1;
}
