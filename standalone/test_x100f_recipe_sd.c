/* Narrow host-only check of the new ownership contract, not camera evidence. */
#include "x100f_recipe_sd.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

enum { GOOD, WAIT, BAD_ID, SHORT, LOST, ABSENT, UNSURE, MISSING_RESULT };
typedef struct { unsigned now,live,mode,submits; zqsd_request *r; } fixture;
static int lease(void *c,uint32_t e){fixture *f=c;return f->live&&e==7?0:-1;}
static int send(void *c,zqsd_request *r){
    fixture *f=c;f->r=r;f->submits++;
    return f->mode==UNSURE?ZQSD_SUBMIT_UNCERTAIN:ZQSD_ACCEPTED;
}
static int poll(void *c,const zqsd_request *r,zqsd_receipt *a){
    fixture *f=c;assert(r==f->r);
    if(f->mode==WAIT)return ZQSD_PENDING;
    if(f->mode==MISSING_RESULT){
        a->epoch=r->epoch;a->sequence=r->sequence;a->op=r->op;a->slot=r->slot;
        a->bytes=r->length; /* result deliberately absent */
        return ZQSD_TERMINAL;
    }
    *a=(zqsd_receipt){r->epoch,r->sequence,r->op,r->slot,ZQSD_OK,
        r->op==ZQSD_SIZE?10288:r->length};
    if(r->op==ZQSD_READ)memset(f->r->data,0x53,r->length);
    if(f->mode==BAD_ID)a->sequence++;
    if(f->mode==SHORT)a->bytes--;
    if(f->mode==LOST)f->live=0;
    if(f->mode==ABSENT){a->result=ZQSD_ABSENT;a->bytes=0;}
    return ZQSD_TERMINAL;
}
static uint32_t ticks(void *c){return ((fixture *)c)->now;}
static void yield_worker(void *c){((fixture *)c)->now++;}
static void setup(zqsd_view *v,fixture *f){
    memset(v,0,sizeof *v);memset(f,0,sizeof *f);f->live=1;
    zqsd_port p={f,lease,send,poll,ticks,yield_worker};
    assert(zqsd_init(v,&p,7,3,4)==0);
}
int main(void){
    zqsd_view v;fixture f;uint8_t b[ZQ_RECORD];size_t n=0;
    setup(&v,&f);
    const zq_read_view *r=zqsd_read_view(&v);assert(r);
    assert(r->size(r->context,0,&n)==0&&n==10288);
    assert(r->read(r->context,0,16,b,sizeof b)==0&&b[0]==0x53&&b[sizeof b-1]==0x53);
    unsigned sent=f.submits;
    assert(r->read(r->context,0,ZQ_CAP,b,1)<0&&f.submits==sent);
    f.mode=ABSENT;assert(r->size(r->context,1,&n)==1);
    f.mode=SHORT;memset(b,0x31,sizeof b);
    assert(r->read(r->context,0,0,b,sizeof b)<0&&b[0]==0x31&&b[sizeof b-1]==0x31);
    f.mode=WAIT;
    assert(r->read(r->context,0,0,b,sizeof b)<0&&v.state==ZQSD_QUARANTINED);
    assert(b[0]==0x31&&zqsd_read_view(&v)==0);
    f.mode=BAD_ID;assert(zqsd_drain(&v)<0&&v.state==ZQSD_QUARANTINED);
    f.mode=GOOD;assert(zqsd_drain(&v)==1&&v.state==ZQSD_RETIRED);
    assert(b[0]==0x31&&zqsd_read_view(&v)==0);
    setup(&v,&f);r=zqsd_read_view(&v);f.mode=LOST;
    assert(r->read(r->context,0,0,b,sizeof b)<0&&b[0]==0x31&&v.state==ZQSD_RETIRED);
    setup(&v,&f);r=zqsd_read_view(&v);f.mode=UNSURE;
    assert(r->read(r->context,0,0,b,sizeof b)<0&&v.state==ZQSD_QUARANTINED);
    f.mode=GOOD;assert(zqsd_drain(&v)==1&&v.state==ZQSD_RETIRED);
    setup(&v,&f);r=zqsd_read_view(&v);f.mode=MISSING_RESULT;
    assert(r->read(r->context,0,0,b,sizeof b)<0&&v.state==ZQSD_QUARANTINED&&b[0]==0x31);
    f.mode=GOOD;assert(zqsd_drain(&v)==1&&v.state==ZQSD_RETIRED);
    puts("PASS: exact read, missing file, bounds, short read, timeout/late completion, lease loss, ambiguous submit, incomplete receipt");
    return 0;
}
