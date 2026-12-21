#include "recipe_scene.h"

static const uint8_t *bytes;
static size_t length;
static zqs_scene scene;
static zq_color_state live;
static zqp_screen screen;
static unsigned shown,cleared,written,committed,temp,revoked,force_clear_fail,force_confirm_fail,iso;
static uint8_t staged[ZQ_RECORD];
static int same(const uint8_t *a,const uint8_t *b,unsigned n){
    for(unsigned i=0;i<n;i++)if(a[i]!=b[i])return 0;return 1;
}
static int check(void *p){(void)p;return revoked?-1:0;}
static int extent(void *p,unsigned slot,size_t *n){
    (void)p;if(slot==1)return 1;if(slot!=0)return -1;*n=length;return 0;
}
static int read_at(void *p,unsigned slot,size_t off,uint8_t *out,size_t n){
    (void)p;if(slot||off>length||n>length-off||revoked)return -1;
    for(size_t i=0;i<n;i++)out[i]=bytes[off+i];return 0;
}
static int get(void *p,zq_color_state *out){(void)p;*out=live;return 0;}
static int put(void *p,const zq_color_state *state){
    (void)p;if(temp)return -1;written++;live=*state;return 0;
}
static int get_iso(void *p,unsigned *out){(void)p;*out=iso;return iso?0:-1;}
static int show(void *p,const uint8_t r[ZQ_RECORD]){
    (void)p;if(temp||zqs_back(&scene,0)!=ZQS_BUSY)return -1;
    temp=1;shown++;for(unsigned i=0;i<ZQ_RECORD;i++)staged[i]=r[i];return 0;
}
static int clear(void *p){
    (void)p;cleared++;if(!temp||force_clear_fail)return -1;temp=0;return 0;
}
static int confirm(void *p,const uint8_t r[ZQ_RECORD]){
    (void)p;committed++;return temp||force_confirm_fail||!same(live.fields,r+1,ZQ_ACTIVE_FIELDS)?-1:0;
}
static const zq_read_view view={0,check,extent,read_at};
static const zq_color_adapter color={0,get,put};
static const zqp_x100f_exposure exposure={0,get_iso};
static const zqs_preview preview={0,show,clear,confirm};
static void reset(void){
    const zq_color_state blank={0};live=blank;
    const uint8_t f[ZQ_ACTIVE_FIELDS]={0,0,0,0,8,8,8,8,8,9,9,0,0};
    for(unsigned i=0;i<ZQ_ACTIVE_FIELDS;i++)live.fields[i]=f[i];
    for(unsigned i=0;i<ZQ_STOCK_WB_MODES;i++)live.wb[i][0]=live.wb[i][1]=9;
    live.manual_kelvin=5000;live.protected_verified=1;
    for(unsigned i=0;i<ZQ_PROTECTED_DIGEST;i++)live.protected_digest[i]=(uint8_t)(64+i);
    shown=cleared=written=committed=temp=revoked=force_clear_fail=force_confirm_fail=0;iso=800;
    zqs_init(&scene,&view,&color,&exposure,&preview);
}
#define REQ(X,M,I) do{if(!(X))return UINT32_C(0x80000000)|((uint32_t)(M)<<16)|(uint32_t)(I);}while(0)
uint32_t zq_qa_entry(const uint8_t *blob,unsigned n,const uint8_t *foreign,unsigned fn){
    reset();bytes=foreign;length=fn;
    REQ(zqs_fn3(&scene,0)==ZQS_STORAGE&&!written&&!shown,1,0);
    reset();bytes=blob;length=n;
    unsigned count=blob[8]|((unsigned)blob[9]<<8);
    REQ(count==107||count==255,2,count);
    for(unsigned id=1;id<=count;id++){
        uint8_t r[ZQ_RECORD];
        REQ(zqs_fn3(&scene,0)==ZQS_READY&&!zqs_shooting_allowed(&scene),3,id);
        REQ((id==1?zqs_preview_current(&scene):zqs_move(&scene,ZQP_DOWN))==ZQS_PREVIEW,4,id);
        REQ(zq_compact_record(&scene.catalog,(uint8_t)id,r)==ZQ_OK&&same(r,staged,ZQ_RECORD),5,id);
        REQ(zqs_view(&scene,&screen)==ZQS_PREVIEW&&screen.count==count&&screen.selected_id==id,6,id);
        zq_color_state before=live;unsigned writes=written;
        REQ(zqs_ok(&scene,1)==ZQS_PREVIEW&&written==writes&&temp,7,id);
        REQ(zqs_ok(&scene,0)==ZQS_COMMITTED&&zqs_shooting_allowed(&scene)&&!temp,8,id);
        REQ(same(live.fields,r+1,ZQ_ACTIVE_FIELDS)&&zq_color_state_valid(&live),9,id);
        unsigned mode=r[2];
        for(unsigned i=0;i<ZQ_STOCK_WB_MODES;i++){
            REQ(live.wb[i][0]==(i==mode?r[10]:before.wb[i][0]),10,id);
            REQ(live.wb[i][1]==(i==mode?r[11]:before.wb[i][1]),11,id);
        }
        REQ(live.manual_kelvin==(mode==8?(unsigned)(r[12]|((unsigned)r[13]<<8)):before.manual_kelvin),12,id);
        REQ(same(live.protected_digest,before.protected_digest,ZQ_PROTECTED_DIGEST),13,id);
    }
    REQ(shown==count&&cleared==count&&committed==count,14,count);
    reset();REQ(zqs_fn3(&scene,0)==ZQS_READY,15,0);
    if(count==107){
        uint8_t ids[ZQP_QUICK_COUNT];
        REQ(zqs_quick_choices(&scene,ids)==ZQS_READY&&ids[0]==1&&ids[1]==2&&ids[2]==4&&ids[3]==7,16,0);
        REQ(zqs_quick(&scene,ZQP_QUICK_MONO)==ZQS_PREVIEW,17,0);
    }else REQ(zqs_preview_current(&scene)==ZQS_PREVIEW,18,0);
    zq_color_state before=live;
    REQ(zqs_back(&scene,0)==ZQS_CLOSED&&!temp&&!written&&zq_color_state_equal(&before,&live),19,0);
    reset();REQ(zqs_fn3(&scene,0)==ZQS_READY&&zqs_preview_current(&scene)==ZQS_PREVIEW,20,0);
    revoked=1;REQ(zqs_media_lost(&scene)==ZQS_STORAGE&&!written&&!temp&&cleared==1,21,0);
    reset();REQ(zqs_fn3(&scene,0)==ZQS_READY&&zqs_preview_current(&scene)==ZQS_PREVIEW,22,0);
    force_clear_fail=1;REQ(zqs_back(&scene,0)==ZQS_LOCKED&&!written&&!zqs_shooting_allowed(&scene),23,0);
    reset();REQ(zqs_fn3(&scene,0)==ZQS_READY&&zqs_preview_current(&scene)==ZQS_PREVIEW,24,0);
    force_confirm_fail=1;REQ(zqs_ok(&scene,0)==ZQS_LOCKED&&committed==1&&!temp&&!zqs_shooting_allowed(&scene),25,0);
    return UINT32_C(0x5A020000)|count;
}
