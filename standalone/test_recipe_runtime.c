#include "recipe_runtime.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static zq_runtime rt;
static zq_workspace seed;
static uint8_t b[ZQ_CAP];
typedef struct {
    uint8_t files[2][ZQ_CAP];
    size_t n[2];
    int write_count, cut;
} disk;
static disk d;
static int read_disk(void *ctx,unsigned i,uint8_t *out,size_t cap,size_t *n) {
    disk *x=ctx;if(!x->n[i])return 1;assert(x->n[i]<=cap);
    *n=x->n[i];memcpy(out,x->files[i],*n);return 0;
}
static int write_disk(void *ctx,unsigned i,const uint8_t *p,size_t n) {
    disk *x=ctx;++x->write_count;
    x->n[i]=x->cut>=0 && (size_t)x->cut<n?(size_t)x->cut:n;
    memcpy(x->files[i],p,x->n[i]);return x->cut>=0?-1:0;
}
static zq_storage st={&d,read_disk,write_disk};
typedef struct {zq_color_state cs;int writes, fail, rollback_fail;} camera;
static camera cam;
static int read_cam(void *ctx,zq_color_state *s){*s=((camera *)ctx)->cs;return 0;}
static int write_cam(void *ctx,const zq_color_state *s) {
    camera *c=ctx;++c->writes;
    if(c->rollback_fail && c->writes==2)return -1;
    c->cs=*s;
    if(c->fail && c->writes==1){c->cs.wb[7][0]^=1;return -1;}
    return 0;
}
static zq_color_adapter ca={&cam,read_cam,write_cam};
static void power_reset(void) {
    memset(&cam,0,sizeof cam);
    for(unsigned i=0;i<ZQ_STOCK_WB_MODES;i++)cam.cs.wb[i][0]=cam.cs.wb[i][1]=8;
    cam.cs.manual_kelvin=6500;cam.cs.protected_verified=1;
    memset(cam.cs.protected_digest,0xa5,sizeof cam.cs.protected_digest);
    for(unsigned i=4;i<=10;i++)cam.cs.fields[i]=8;
    cam.cs.wb[7][0]=5;
    zqr_init(&rt);
}
static void fill(void) {
    memset(&d,0,sizeof d);d.cut=-1;
    memset(b,0,sizeof b);memcpy(b,"ZQF1",4);b[8]=255;
    for(unsigned i=0;i<255;i++) {
        uint8_t *r=b+ZQ_HEADER+i*ZQ_RECORD;
        r[0]=(uint8_t)(i+1);r[2]=1;
        for(unsigned j=5;j<=11;j++)r[j]=8;
        r[10]=(uint8_t)(2+i%13);r[11]=(uint8_t)(14-i%13);
        r[14]=1;r[15]='A';
    }
    assert(zq_commit(&st,&seed,b,sizeof b)==ZQ_OK);
    assert(zq_commit(&st,&seed,b,sizeof b)==ZQ_OK);
    power_reset();
}
static void confirmed(zqr_report v,uint8_t id) {
    assert(v.result==ZQR_APPLIED||v.result==ZQR_ALREADY);
    assert(v.desired_verified&&v.applied_verified&&v.desired_id==id);
    assert(cam.cs.fields[1]==1&&cam.cs.wb[1][0]==2+(id-1)%13);
    assert(cam.cs.wb[7][0]==5);
}
int main(void) {
    fill();
    assert(zqr_restore(&rt,&st,&ca).result==ZQR_NO_SELECTION&&!cam.writes);
    for(unsigned i=1;i<=255;i++)confirmed(zqr_select(&rt,&st,&ca,(uint8_t)i),(uint8_t)i);
    int writes=d.write_count;
    for(unsigned i=0;i<50;i++) {
        power_reset();confirmed(zqr_restore(&rt,&st,&ca),255);
        assert(d.write_count==writes);
    }
    zqr_report v=zqr_select(&rt,&st,&ca,0);
    assert(v.result==ZQR_NO_SELECTION&&v.desired_verified&&!v.applied_verified);
    power_reset();assert(zqr_restore(&rt,&st,&ca).result==ZQR_NO_SELECTION&&!cam.writes);
    confirmed(zqr_select(&rt,&st,&ca,9),9);power_reset();
    d.cut=100;v=zqr_select(&rt,&st,&ca,10);
    assert(v.result==ZQR_UNCERTAIN&&!v.desired_verified&&!cam.writes);
    assert(zqr_restore(&rt,&st,&ca).result==ZQR_LOCKED&&!cam.writes);
    d.cut=-1;power_reset();confirmed(zqr_restore(&rt,&st,&ca),9);
    power_reset();cam.fail=1;
    v=zqr_select(&rt,&st,&ca,10);
    assert(v.result==ZQR_ROLLED_BACK&&v.desired_verified&&!v.applied_verified&&v.desired_id==10);
    power_reset();confirmed(zqr_restore(&rt,&st,&ca),10);
    power_reset();cam.fail=1;cam.rollback_fail=1;
    v=zqr_select(&rt,&st,&ca,11);
    assert(v.result==ZQR_UNCERTAIN&&v.desired_verified&&!v.applied_verified);
    int cw=cam.writes;assert(zqr_restore(&rt,&st,&ca).result==ZQR_LOCKED&&cam.writes==cw);
    power_reset();assert(zqr_select(&rt,&st,0,12).result==ZQR_REJECTED&&!cam.writes);
    puts("PASS: 255 durable intents, 50 mock cold starts, zero boot journal writes, torn commit refusal, fallback, disabled selection, rollback/uncertainty distinction");
    return 0;
}
