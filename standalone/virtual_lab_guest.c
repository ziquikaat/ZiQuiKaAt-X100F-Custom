/* Original-code CPU virtual lab guest. Synthetic RAM only, NOT camera code. */
#include "recipe_scene.h"
#define OUT ((uint8_t *)(uintptr_t)0x110000u)
static const uint8_t *bytes;
static size_t length;
static zqs_scene scene;
static zq_color_state live;
static zqp_screen screen;
static uint8_t staged[ZQ_RECORD];
static unsigned initialized, shown, cleared, written, committed, temp, revoked, iso, fail_clear, fail_confirm, active_id;
static int same(const uint8_t *a,const uint8_t *b,unsigned n){for(unsigned i=0;i<n;i++){if(a[i]!=b[i])return 0;}return 1;}
static int check(void *p){(void)p;return revoked?-1:0;}
static int extent(void *p,unsigned slot,size_t *n){(void)p;if(slot==1)return 1;if(slot!=0)return -1;*n=length;return 0;}
static int read_at(void *p,unsigned slot,size_t off,uint8_t *out,size_t n){
    (void)p;if(slot||off>length||n>length-off||revoked)return -1;
    for(size_t i=0;i<n;i++){out[i]=bytes[off+i];}return 0;
}
static int get(void *p,zq_color_state *out){(void)p;*out=live;return 0;}
static int put(void *p,const zq_color_state *state){(void)p;if(temp)return -1;written++;live=*state;return 0;}
static int get_iso(void *p,unsigned *out){(void)p;*out=iso;return iso?0:-1;}
static int show(void *p,const uint8_t r[ZQ_RECORD]){
    (void)p;if(temp)return -1;temp=1;shown++;for(unsigned i=0;i<ZQ_RECORD;i++){staged[i]=r[i];}return 0;
}
static int clear(void *p){(void)p;cleared++;if(!temp||fail_clear)return -1;temp=0;return 0;}
static int confirm(void *p,const uint8_t r[ZQ_RECORD]){
    (void)p;committed++;return temp||fail_confirm||!same(live.fields,r+1,ZQ_ACTIVE_FIELDS)?-1:0;
}
static const zq_read_view view={0,check,extent,read_at};
static const zq_color_adapter color={0,get,put};
static const zqp_x100f_exposure exposure={0,get_iso};
static const zqs_preview preview={0,show,clear,confirm};
static void reset(void){
    const zq_color_state blank={0};live=blank;
    const uint8_t f[ZQ_ACTIVE_FIELDS]={0,0,0,0,8,8,8,8,8,9,9,0,0};
    for(unsigned i=0;i<ZQ_ACTIVE_FIELDS;i++){live.fields[i]=f[i];}
    for(unsigned i=0;i<ZQ_STOCK_WB_MODES;i++){live.wb[i][0]=live.wb[i][1]=9;}
    live.manual_kelvin=5000;live.protected_verified=1;
    for(unsigned i=0;i<ZQ_PROTECTED_DIGEST;i++){live.protected_digest[i]=(uint8_t)(64+i);}
    iso=800;zqs_init(&scene,&view,&color,&exposure,&preview);
}
static void word(unsigned i,uint32_t v){for(unsigned j=0;j<4;j++){OUT[i*4+j]=(uint8_t)(v>>(j*8));}}
static void snapshot(int rc){
    const zqp_screen blank={0};screen=blank;
    if(scene.opened&&!scene.locked){(void)zqs_view(&scene,&screen);}
    for(unsigned i=0;i<1024;i++){OUT[i]=0;}
    word(0,0x564d3031u);word(1,(uint32_t)rc);word(2,scene.opened);word(3,scene.locked);word(4,temp);
    word(5,zqs_shooting_allowed(&scene));word(6,screen.count);word(7,screen.position);word(8,screen.first_position);
    word(9,screen.rows);word(10,screen.selected_id);word(11,active_id);word(12,iso);word(13,shown);word(14,cleared);
    word(15,written);word(16,committed);word(17,revoked);word(18,live.protected_verified);
    for(unsigned i=0;i<ZQ_ACTIVE_FIELDS;i++){OUT[80+i]=live.fields[i];}
    for(unsigned i=0;i<ZQ_RECORD;i++){OUT[96+i]=temp?staged[i]:0;}
    for(unsigned i=0;i<ZQ_PROTECTED_DIGEST;i++){OUT[192+i]=live.protected_digest[i];}
    for(unsigned i=0;i<screen.rows&&i<ZQP_ROWS;i++){
        unsigned p=256+i*84;OUT[p]=screen.row[i].id;OUT[p+1]=screen.row[i].highlighted;OUT[p+2]=screen.row[i].active;
        OUT[p+3]=screen.row[i].name_length;
        for(unsigned j=0;j<screen.row[i].name_length&&j<80;j++){OUT[p+4+j]=(uint8_t)screen.row[i].name[j];}
    }
}
/* Operations: 0 init; 1 Fn3; 2 move; 3 preview; 4 OK; 5 Back; 6 quick;
 * 7 read-only simulated exposure; 8 remove virtual media permanently;
 * 9 inject clear/confirm failure; 10 read snapshot. No device API. */
uint32_t zq_qa_entry(const uint8_t *blob,unsigned n,unsigned op,unsigned arg){
    int rc=ZQS_BAD_EVENT;
    if(op==0&&!initialized){bytes=blob;length=n;reset();initialized=1;rc=ZQS_CLOSED;}
    else if(!initialized||bytes!=blob||length!=n){return 0;}
    else if(op==1)rc=zqs_fn3(&scene,(int)arg);
    else if(op==2&&arg<=ZQP_LAST)rc=zqs_move(&scene,(enum zqp_event)arg);
    else if(op==3)rc=zqs_preview_current(&scene);
    else if(op==4){
        unsigned id=temp?staged[0]:0;rc=zqs_ok(&scene,(int)arg);if(rc==ZQS_COMMITTED)active_id=id;
    }
    else if(op==5)rc=zqs_back(&scene,(int)arg);
    else if(op==6&&arg<ZQP_QUICK_COUNT)rc=zqs_quick(&scene,(enum zqp_quick_slot)arg);
    else if(op==7&&arg<=12800&&!scene.opened&&!scene.locked){iso=arg;rc=scene.result;}
    else if(op==8){revoked=1;rc=zqs_media_lost(&scene);}
    else if(op==9&&arg<=3){fail_clear=arg&1u;fail_confirm=(arg>>1)&1u;rc=scene.result;}
    else if(op==10)rc=scene.result;
    snapshot(rc);return 0x5a564d31u;
}
