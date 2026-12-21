#include "x100f_native_color_read.h"

/* Not part of default scene/host builds. Deliberate exact-model native
 * compile only, with a qualified owner/boot integration still required.
 * No camera-linked executable or activation is supplied by this unit. */
#if !defined(__arm__) || !defined(ZQ_X100F_212_READ_ONLY_NATIVE) || ZQ_X100F_212_READ_ONLY_NATIVE != 1
#error "exact X100F 2.12 native read source requires explicit ARM research build"
#endif

typedef uint32_t (*stock_getter)(uint32_t,uint32_t,uint32_t,uint32_t);
#define STOCK_GETTER_212 ((stock_getter)(uintptr_t)UINT32_C(0x00be2500))
/* The existing exact-model property dispatch evidence established
 * arguments property, bank, source, slot; source 0 stored, 7 working.
 * Never use the UI wrapper, setter, source 1 or C1-C7 selectors. */
static int live(const zqx100f_native_read_lease *l) {
    return l&&l->epoch&&l->check&&l->check(l->owner,l->epoch)==0;
}
static int get_byte(const zqx100f_native_read_lease *l,uint32_t p,uint8_t *v) {
    if(!live(l))return -1;
    uint32_t x=STOCK_GETTER_212(p,0u,0u,7u);
    if(x>255u||!live(l))return -1;
    *v=(uint8_t)x;return 0;
}
static int sweep(const zqx100f_native_read_lease *l,zqx100f_raw_color *v) {
    if(get_byte(l,0x1d6,&v->film)||get_byte(l,0x1d7,&v->acros)||
       get_byte(l,0x1d8,&v->mono)||get_byte(l,0x1ae,&v->wb)||
       get_byte(l,0x1e2,&v->dr)||get_byte(l,0x2a,&v->grain)||
       get_byte(l,0x1ef,&v->highlight)||get_byte(l,0x1f0,&v->shadow)||
       get_byte(l,0x1ed,&v->color)||get_byte(l,0x1ee,&v->sharpness)||
       get_byte(l,0x1b0,&v->nr)||get_byte(l,0x1af,&v->kelvin))return -1;
    for(unsigned i=0;i<ZQ_STOCK_WB_MODES;i++)
        if(get_byte(l,0x1f3u+i,&v->wb_pair[i][0])||
           get_byte(l,0x200u+i,&v->wb_pair[i][1]))return -1;
    return live(l)?0:-1;
}
static int match(const zqx100f_raw_color *a,const zqx100f_raw_color *b) {
    const uint8_t *x=(const uint8_t *)a,*y=(const uint8_t *)b;
    for(size_t i=0;i<sizeof *a;i++)if(x[i]!=y[i])return 0;
    return 1;
}
static int copy_valid(const void *a,size_t n,const void *b,size_t m) {
    uintptr_t x=(uintptr_t)a,y=(uintptr_t)b;
    if(!x||!y||x>UINTPTR_MAX-(n-1u)||y>UINTPTR_MAX-(m-1u))return 0;
    return x<=y?y-x>=n:x-y>=m;
}
int zqx100f_read_raw_212(const zqx100f_native_read_lease *l,zqx100f_raw_color *out) {
    _Static_assert(sizeof(zqx100f_raw_color)==36,"unexpected raw struct layout");
    if(!copy_valid(l,sizeof *l,out,sizeof *out)||!live(l))return -1;
    zqx100f_raw_color a,b;
    if(sweep(l,&a)||sweep(l,&b)||!match(&a,&b)||!live(l))return -1;
    *out=a;
    return 0;
}
int zqx100f_read_logical_212(const zqx100f_native_read_lease *l,zq_color_state *out) {
    if(!copy_valid(l,sizeof *l,out,sizeof *out)||!live(l))return -1;
    zqx100f_raw_color raw;
    zq_color_state decoded;
    if(zqx100f_read_raw_212(l,&raw)||zqx100f_decode_raw(&raw,&decoded)||!live(l))return -1;
    *out=decoded;return 0;
}
