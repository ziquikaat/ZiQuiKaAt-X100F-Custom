#include "recipe_picker.h"
#include "x100f_recipe_projection.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static uint8_t blob[ZQ_CAP], other[ZQ_CAP];
static size_t len;
static zq_compact catalog;
static zqp_picker picker;
static zqp_screen screen;
static zq_color_state live;
static unsigned writes, reads, corrupt, lease_revoked;
static int check(void *ctx){(void)ctx;return lease_revoked?-1:0;}
static int size(void *ctx,unsigned slot,size_t *n){
    (void)ctx;if(slot>1)return -1;*n=len;return 0;
}
static int read_at(void *ctx,unsigned slot,size_t off,uint8_t *p,size_t n){
    (void)ctx;if(slot>1||off>len||n>len-off)return -1;
    memcpy(p,blob+off,n);return 0;
}
static const zq_read_view view={0,check,size,read_at};
static int get_color(void *ctx,zq_color_state *out){(void)ctx;reads++;*out=live;return 0;}
static int put_color(void *ctx,const zq_color_state *in){
    (void)ctx;writes++;live=*in;
    if(corrupt){corrupt=0;live.fields[4]=(uint8_t)(in->fields[4]==8?9:8);}
    return 0;
}
static const zq_color_adapter adapter={0,get_color,put_color};
static void load(const char *path){
    FILE *f=fopen(path,"rb");assert(f);
    len=fread(blob,1,sizeof blob,f);
    assert(!ferror(f)&&fgetc(f)==EOF&&fclose(f)==0);
}
static int read_iso(void *ctx,unsigned *iso){(void)ctx;*iso=800;return 0;}
static const zqp_x100f_exposure exposure={0,read_iso};
static void init(void){
    const uint8_t f[ZQ_ACTIVE_FIELDS]={0,0,0,0,8,8,8,8,8,9,9,0,0};
    memset(&live,0,sizeof live);memcpy(live.fields,f,sizeof f);
    for(unsigned i=0;i<ZQ_STOCK_WB_MODES;i++){
        live.wb[i][0]=(uint8_t)(i==0?9:i);
        live.wb[i][1]=(uint8_t)(i==0?9:18-i);
    }
    live.manual_kelvin=6700;live.protected_verified=1;
    memset(live.protected_digest,0x57,sizeof live.protected_digest);
    zqp_init_x100f(&picker,&exposure);writes=reads=corrupt=0;
}
static void exercise(const char *path,unsigned count){
    load(path);
    assert(zq_validate(blob,len)==ZQ_OK);
    assert(zq_compact_open(&catalog,&view)==ZQ_OK&&catalog.count==count);
    memcpy(other,blob,len);
    init();
    for(unsigned id=1;id<=count;id++){
        const uint8_t *r=zq_find(blob,len,(uint8_t)id);
        uint8_t copy[ZQ_RECORD];
        assert(r&&zq_compact_record(&catalog,(uint8_t)id,copy)==ZQ_OK);
        assert(!memcmp(copy,r,ZQ_RECORD));
        zqx100f_intent intent;
        assert(zqx100f_project_record(r,&intent)==0&&intent.count==(r[2]==8u?12u:11u));
        assert(zqp_open_compact(&picker,&view,&catalog)==ZQP_VIEW);
        if(id>1)assert(zqp_event_handle(&picker,ZQP_DOWN,0,&adapter)==ZQP_VIEW);
        zqp_view(&picker,&screen);
        assert(screen.count==count&&screen.selected_id==id&&screen.position==id);
        unsigned found=0;
        for(unsigned j=0;j<screen.rows;j++) if(screen.row[j].highlighted){
            assert(screen.row[j].id==id&&screen.row[j].name_length==r[14]);
            assert(!memcmp(screen.row[j].name,r+15,r[14]));found++;
        }
        assert(found==1);
        unsigned k=r[12]|((unsigned)r[13]<<8), mode=r[2];
        assert(screen.wb_mode==mode&&screen.film==r[1]&&screen.kelvin==k);
        assert(screen.red==(int)r[10]-9&&screen.blue==(int)r[11]-9);
        zq_color_state before=live;
        int result=zqp_shooting_event_handle(&picker,ZQP_OK_KEY,0,&adapter);
        assert(result==ZQP_APPLY_OK||result==ZQP_ALREADY);
        assert(!picker.opened&&picker.active_id==id);
        assert(!memcmp(live.fields,r+1,ZQ_ACTIVE_FIELDS));
        for(unsigned i=0;i<ZQ_STOCK_WB_MODES;i++){
            assert(live.wb[i][0]==(i==mode?r[10]:before.wb[i][0]));
            assert(live.wb[i][1]==(i==mode?r[11]:before.wb[i][1]));
        }
        assert(live.manual_kelvin==(mode==8?k:before.manual_kelvin));
        assert(live.protected_verified==1&&!memcmp(live.protected_digest,before.protected_digest,ZQ_PROTECTED_DIGEST));
    }
    assert(!memcmp(other,blob,len));
    printf("PASS picker direct OK + complete mock readback: %u/%u; mock writes=%u\n",count,count,writes);

    assert(zqp_open_compact(&picker,&view,&catalog)==ZQP_VIEW);
    zq_color_state back_before=live;unsigned back_writes=writes;
    assert(zqp_event_handle(&picker,ZQP_FIRST,0,&adapter)==ZQP_VIEW);
    assert(zqp_shooting_event_handle(&picker,ZQP_BACK,0,&adapter)==ZQP_CLOSED);
    assert(writes==back_writes&&!memcmp(&back_before,&live,sizeof live));
    puts("PASS Back without writes");
    /* Silent partial write must cause verified rollback and no shooting close. */
    assert(zqp_open_compact(&picker,&view,&catalog)==ZQP_VIEW);
    assert(zqp_event_handle(&picker,ZQP_FIRST,0,&adapter)==ZQP_VIEW);
    zq_color_state before=live;unsigned prev=writes;corrupt=1;
    assert(zqp_shooting_event_handle(&picker,ZQP_OK_KEY,0,&adapter)==ZQP_ROLLED_BACK);
    assert(picker.opened&&writes==prev+2&&!memcmp(&before,&live,sizeof live));
    live.manual_kelvin=6500;prev=writes;
    assert(zqp_shooting_event_handle(&picker,ZQP_OK_KEY,0,&adapter)==ZQP_APPLY_REJECTED);
    assert(writes==prev&&picker.opened);
    blob[len-1]^=1;
    assert(zq_validate(blob,len)==ZQ_INVALID);
    assert(zq_compact_open(&catalog,&view)==ZQ_INVALID);
    puts("PASS rollback, invalid retained Kelvin refusal, corrupted catalog refusal");
}

int main(int argc,char **argv){assert(argc==2);exercise(argv[1],50);return 0;}
