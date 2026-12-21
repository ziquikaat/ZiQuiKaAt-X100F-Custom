/* Portable ARM CPU QA only. No proprietary input, media or camera I/O. */
#include "recipe_picker.h"

#if !defined(ZQ_EXTENDED_FORMAT) || !ZQ_EXTENDED_FORMAT
#error ZQF2 QA must use the extended format in every unit
#endif
#if !defined(ZQP_COMPACT_DIRECT)
#error This fixture exercises the compact/direct ARM profile
#endif

typedef struct { const uint8_t *data; size_t n; } fixture;
static fixture media;
static zq_compact book;
static zqp_picker picker;
static zqp_screen screen;
static zq_color_state live;
static unsigned writes, inject;
static int equal(const uint8_t *a,const uint8_t *b,size_t n) {
    for(size_t i=0;i<n;i++)if(a[i]!=b[i])return 0;
    return 1;
}
static int check(void *ctx) {(void)ctx;return 0;}
static int size(void *ctx,unsigned slot,size_t *n) {
    fixture *m=ctx;
    if(slot==1)return 1;
    if(slot!=0)return -1;
    *n=m->n;return 0;
}
static int read_at(void *ctx,unsigned slot,size_t off,uint8_t *out,size_t n) {
    fixture *m=ctx;
    if(slot!=0 || off>m->n || n>m->n-off)return -1;
    for(size_t i=0;i<n;i++)out[i]=m->data[off+i];
    return 0;
}
static const zq_read_view view={&media,check,size,read_at};
static int color_out(void *ctx,zq_color_state *s) {(void)ctx;*s=live;return 0;}
static int color_in(void *ctx,const zq_color_state *s) {
    (void)ctx;writes++;live=*s;
    if(inject){inject=0;live.fields[4]=(uint8_t)(s->fields[4]==8 ? 9 : 8);}
    return 0;
}
static const zq_color_adapter colors={0,color_out,color_in};
static void reset(void) {
    const zq_color_state empty={0};live=empty;
    const uint8_t f[ZQ_ACTIVE_FIELDS]={0,0,0,0,8,8,8,8,8,9,9,0,0};
    for(unsigned i=0;i<ZQ_ACTIVE_FIELDS;i++)live.fields[i]=f[i];
    for(unsigned i=0;i<ZQ_STOCK_WB_MODES;i++){
        live.wb[i][0]=(uint8_t)(i==0?9:i);
        live.wb[i][1]=(uint8_t)(i==0?9:18-i);
    }
    live.manual_kelvin=6700u;live.protected_verified=1;
    for(unsigned i=0;i<ZQ_PROTECTED_DIGEST;i++)live.protected_digest[i]=(uint8_t)(i+64u);
    zqp_init(&picker);writes=inject=0;
}
static int colors_match(const zq_color_state *a,const zq_color_state *b) {
    if(!equal(a->fields,b->fields,ZQ_ACTIVE_FIELDS)||a->manual_kelvin!=b->manual_kelvin
       ||a->protected_verified!=b->protected_verified
       ||!equal(a->protected_digest,b->protected_digest,ZQ_PROTECTED_DIGEST))return 0;
    for(unsigned j=0;j<ZQ_STOCK_WB_MODES;j++)
        if(!equal(a->wb[j],b->wb[j],2))return 0;
    return 1;
}
/* R0..R3 are generic CPU-emulator args. Returned low bits are checked
 * record count; failures carry a stage ID and recipe ID, never data bytes. */
#define REQUIRE(X,S,I) do { if(!(X))return UINT32_C(0x80000000)|((uint32_t)(S)<<16)|(uint32_t)(I); }while(0)
uint32_t zq_qa_entry(const uint8_t *blob,unsigned n,const uint8_t *foreign,unsigned fn) {
    reset();
    /* Check cross-format fail closed on ARM itself. */
    media.data=foreign;media.n=fn;
    REQUIRE(zqp_open_compact(&picker,&view,&book)==ZQP_STORAGE_ERROR,1,0);
    REQUIRE(picker.store_status==ZQ_INCOMPATIBLE,2,0);
    media.data=blob;media.n=n;
    REQUIRE(zqp_open_compact(&picker,&view,&book)==ZQP_VIEW,3,0);
    const unsigned count=book.count;
    REQUIRE(count==107 || count==255,4,count);
    for(unsigned id=1;id<=count;id++){
        uint8_t r[ZQ_RECORD]={0};
        REQUIRE(zq_compact_record(&book,(uint8_t)id,r)==ZQ_OK,5,id);
        zqp_view(&picker,&screen);
        REQUIRE(screen.count==count&&screen.selected_id==id&&screen.position==id,6,id);
        REQUIRE(screen.kelvin==(unsigned)(r[12]|((unsigned)r[13]<<8))&&
                screen.red==(int)r[10]-9&&screen.blue==(int)r[11]-9&&screen.film==r[1]
                &&screen.wb_mode==r[2],7,id);
        unsigned shown=0;
        for(unsigned i=0;i<screen.rows;i++) {
            const zqp_row *row=&screen.row[i];
            if(row->id==id)
                shown=(unsigned)(row->highlighted&&row->name_length==r[14]
                    &&row->name[row->name_length]==0&&equal((const uint8_t *)row->name,r+15,r[14]));
        }
        REQUIRE(shown,19,id);
        zq_color_state before=live;
        int result=zqp_event_handle(&picker,ZQP_OK_KEY,0,&colors);
        REQUIRE(result==ZQP_APPLY_OK||result==ZQP_ALREADY,8,id);
        REQUIRE(picker.active_id==id&&equal(live.fields,r+1,ZQ_ACTIVE_FIELDS),9,id);
        const unsigned wb=r[2];
        for(unsigned q=0;q<ZQ_STOCK_WB_MODES;q++) {
            REQUIRE(live.wb[q][0]==(q==wb?r[10]:before.wb[q][0]),10,id);
            REQUIRE(live.wb[q][1]==(q==wb?r[11]:before.wb[q][1]),11,id);
        }
        REQUIRE(equal(live.protected_digest,before.protected_digest,ZQ_PROTECTED_DIGEST)
            && live.protected_verified==before.protected_verified,12,id);
        REQUIRE(live.manual_kelvin==(wb==8? screen.kelvin:before.manual_kelvin),13,id);
        if(id<count) REQUIRE(zqp_event_handle(&picker,ZQP_DOWN,0,&colors)==ZQP_VIEW,14,id);
    }
    /* Simulated silent write corruption: old state returned and UI stays open. */
    REQUIRE(zqp_event_handle(&picker,ZQP_FIRST,0,&colors)==ZQP_VIEW,15,1);
    zq_color_state before=live;unsigned old=writes;inject=1;
    REQUIRE(zqp_shooting_event_handle(&picker,ZQP_OK_KEY,0,&colors)==ZQP_ROLLED_BACK,16,1);
    REQUIRE(writes==old+2&&picker.opened&&colors_match(&live,&before),17,1);
    /* When verified, normal camera-shell policy would close the library. */
    int last=zqp_shooting_event_handle(&picker,ZQP_OK_KEY,0,&colors);
    REQUIRE((last==ZQP_APPLY_OK||last==ZQP_ALREADY)&&!picker.opened&&picker.active_id==1,18,1);
    return UINT32_C(0x5A020000)|count;
}
