#include "recipe_picker.h"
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
#if defined(ZQ_EXTENDED_FORMAT) && ZQ_EXTENDED_FORMAT
#ifndef ZQP_COMPACT_DIRECT
static zq_workspace full_workspace;
static int read_full(void *ctx,unsigned slot,uint8_t *out,size_t cap,size_t *n){
    (void)ctx;if(slot>1 || len>cap)return -1;
    memcpy(out,blob,len);*n=len;return 0;
}
static const zq_storage full_storage={0,read_full,0};
#endif
static void init(void){
    const uint8_t f[ZQ_ACTIVE_FIELDS]={0,0,0,0,8,8,8,8,8,9,9,0,0};
    memset(&live,0,sizeof live);memcpy(live.fields,f,sizeof f);
    for(unsigned i=0;i<ZQ_STOCK_WB_MODES;i++){
        live.wb[i][0]=(uint8_t)(i==0?9:i);
        live.wb[i][1]=(uint8_t)(i==0?9:18-i);
    }
    live.manual_kelvin=6700;live.protected_verified=1;
    memset(live.protected_digest,0x57,sizeof live.protected_digest);
    zqp_init(&picker);writes=reads=corrupt=0;
}
#ifndef ZQP_COMPACT_DIRECT
static zqp_favorites favorites;
static unsigned bank_writes;
static int bank_read(void *ctx,zqp_favorites *out){(void)ctx;*out=favorites;return 0;}
static int bank_replace(void *ctx,const zqp_favorites *old,const zqp_favorites *next){
    (void)ctx;if(memcmp(old,&favorites,sizeof favorites))return 1;
    bank_writes++;favorites=*next;return 0;
}
static const zqp_bank_adapter bank_adapter={0,bank_read,bank_replace};
#endif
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
        assert(zqp_open_compact(&picker,&view,&catalog)==ZQP_VIEW);
        if(id>1)assert(zqp_event_handle(&picker,ZQP_DOWN,0,&adapter)==ZQP_VIEW);
        zqp_view(&picker,&screen);
        assert(screen.count==count&&screen.selected_id==id&&screen.position==id);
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
#ifndef ZQP_COMPACT_DIRECT
    if(count==255){
        memset(&favorites,0,sizeof favorites);bank_writes=0;
        favorites.bank[0].occupied=1;favorites.bank[0].id=1;
        memcpy(favorites.bank[0].fields,zq_find(blob,len,1)+1,ZQ_ACTIVE_FIELDS);
        zqp_favorites old=favorites;zq_color_state active=live;unsigned prev_writes=writes;
        assert(zqp_bind_favorites(&picker,&bank_adapter));
        assert(zqp_open_compact(&picker,&view,&catalog)==ZQP_VIEW);
        assert(zqp_event_handle(&picker,ZQP_PIN_MENU,0,&adapter)==ZQP_PIN_CHOOSE);
        assert(zqp_event_handle(&picker,ZQP_LAST,0,&adapter)==ZQP_PIN_CHOOSE);
        assert(zqp_event_handle(&picker,ZQP_OK_KEY,0,&adapter)==ZQP_PIN_CONFIRM);
        assert(zqp_event_handle(&picker,ZQP_OK_KEY,0,&adapter)==ZQP_PIN_SAVED);
        assert(bank_writes==1&&favorites.bank[6].occupied&&favorites.bank[6].id==255);
        assert(!memcmp(favorites.bank[6].fields,zq_find(blob,len,255)+1,ZQ_ACTIVE_FIELDS));
        assert(!memcmp(favorites.bank,old.bank,6*sizeof favorites.bank[0]));
        assert(writes==prev_writes&&!memcmp(&active,&live,sizeof live));
        puts("PASS optional C7 save in mock full profile, active and C1-C6 unchanged");
    }
#endif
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
static int quick_open(unsigned compact) {
#ifndef ZQP_COMPACT_DIRECT
    if(!compact)return zqp_open(&picker,&full_storage,&full_workspace);
#else
    (void)compact;
#endif
    return zqp_open_compact(&picker,&view,&catalog);
}
static void test_beginner(const char *path,unsigned compact) {
    uint8_t quick[ZQP_QUICK_COUNT];
    const uint8_t expected[ZQP_QUICK_COUNT]={1,2,4,7};
    load(path);init();zqp_init_x100f(&picker,0);
    memcpy(other,blob,len);
    const zq_color_state before=live;
    assert(quick_open(compact)==ZQP_VIEW);
    assert(zqp_beginner_view(&picker,quick)==ZQP_VIEW);
    assert(!memcmp(quick,expected,sizeof quick));
    for(unsigned i=0;i<ZQP_QUICK_COUNT;i++){
        assert(zqp_beginner_focus(&picker,(enum zqp_quick_slot)i)==ZQP_VIEW);
        zqp_view(&picker,&screen);
        assert(screen.count==107&&screen.selected_id==expected[i]&&!screen.active_id);
    }
    /* All retains its normal reachability; focus and cancel are read-only. */
    assert(zqp_event_handle(&picker,ZQP_LAST,0,&adapter)==ZQP_VIEW);
    zqp_view(&picker,&screen);assert(screen.count==107&&screen.selected_id==107);
    assert(zqp_shooting_event_handle(&picker,ZQP_BACK,0,&adapter)==ZQP_CLOSED);
    assert(!reads&&!writes&&!memcmp(&before,&live,sizeof live));
    assert(quick_open(compact)==ZQP_VIEW);
    assert(zqp_beginner_focus(&picker,ZQP_QUICK_CLASSIC)==ZQP_VIEW);
    assert(zqp_shooting_event_handle(&picker,ZQP_OK_KEY,1,&adapter)==ZQP_VIEW);
    assert(!reads&&!writes);
    assert(zqp_shooting_event_handle(&picker,ZQP_OK_KEY,0,&adapter)==ZQP_APPLY_OK);
    assert(!picker.opened&&picker.active_id==4&&writes==1u);
    assert(!memcmp(live.fields,zq_find(blob,len,4)+1,ZQ_ACTIVE_FIELDS)&&!memcmp(other,blob,len));
    /* Reused recipe IDs with unsupported DR or the opposite color intent
     * cannot be promoted simply because the user's catalog reuses numeric IDs. */
    blob[ZQ_HEADER+3]=3u; /* natural -> DR400 */
    blob[ZQ_HEADER+ZQ_RECORD+10]=ZQ_WB_BIAS-1; /* warm -> red negative */
    blob[ZQ_HEADER+3u*ZQ_RECORD+1]=0u; /* classic -> Provia */
    assert(zq_seal(blob,len,1)==ZQ_OK);
    assert(quick_open(compact)==ZQP_VIEW);
    assert(zqp_beginner_view(&picker,quick)==ZQP_VIEW&&!quick[0]&&!quick[1]&&!quick[2]&&quick[3]==7);
    zqp_view(&picker,&screen);
    assert(zqp_beginner_focus(&picker,ZQP_QUICK_WARM)==ZQP_QUICK_UNAVAILABLE);
    zqp_screen after;zqp_view(&picker,&after);
    assert(after.selected_id==screen.selected_id&&after.position==screen.position&&writes==1u);
    if(compact) {
        lease_revoked=1;
        assert(zqp_beginner_view(&picker,quick)==ZQP_STORAGE_ERROR);
        for(unsigned i=0;i<ZQP_QUICK_COUNT;i++)assert(!quick[i]);
        assert(!picker.opened&&writes==1u);
        lease_revoked=0;
    }
    puts(compact?"PASS beginner quick + all/cancel/OK compact":"PASS beginner quick + all/cancel/OK full journal");
}
static unsigned iso_reads,iso_floor;
static int iso_error,revoke_on_iso;
static int read_iso(void *context,unsigned *out) {
    (void)context;iso_reads++;
    assert(zqp_event_handle(&picker,ZQP_BACK,0,&adapter)==ZQP_BUSY);
    if(revoke_on_iso)lease_revoked=1;
    *out=iso_floor;return iso_error;
}
static const zqp_x100f_exposure exposure={0,read_iso};
static int guarded(int repeat) {
    return zqp_shooting_event_handle(&picker,ZQP_OK_KEY,repeat,&adapter);
}
static void test_exact_body_dr(const char *path) {
    load(path);
    const uint8_t *original=zq_find(blob,len,1);
    assert(original);
    uint8_t item[ZQ_RECORD];memcpy(item,original,sizeof item);
    memset(blob,0,sizeof blob);memcpy(blob,ZQ_MAGIC,4);blob[8]=4;
    len=ZQ_HEADER+4u*ZQ_RECORD;
    for(unsigned i=0;i<4u;i++) {
        item[0]=(uint8_t)(i+1);item[3]=(uint8_t)i;
        memcpy(blob+ZQ_HEADER+i*ZQ_RECORD,item,sizeof item);
    }
    assert(zq_seal(blob,len,1)==ZQ_OK);
    init();zqp_init_x100f(&picker,0);
    assert(zqp_open_compact(&picker,&view,&catalog)==ZQP_VIEW);
    assert(zqp_event_handle(&picker,ZQP_LAST,0,&adapter)==ZQP_VIEW);
    assert(guarded(0)==ZQP_DR_ISO_UNRESOLVED&&!reads&&!writes&&picker.opened);
    assert(zqp_event_handle(&picker,ZQP_BACK,0,&adapter)==ZQP_CLOSED);
    init();zqp_init_x100f(&picker,&exposure);iso_reads=0;iso_error=-1;iso_floor=0;
    assert(zqp_open_compact(&picker,&view,&catalog)==ZQP_VIEW);
    int rc=guarded(0);assert(rc==ZQP_APPLY_OK||rc==ZQP_ALREADY);
    assert(!picker.opened&&picker.active_id==1&&iso_reads==0&&live.fields[2]==0);
    assert(zqp_open_compact(&picker,&view,&catalog)==ZQP_VIEW);
    assert(zqp_event_handle(&picker,ZQP_DOWN,0,&adapter)==ZQP_VIEW);
    assert(guarded(0)==ZQP_APPLY_OK);
    assert(!picker.opened&&picker.active_id==2&&iso_reads==0&&live.fields[2]==1);
    assert(zqp_open_compact(&picker,&view,&catalog)==ZQP_VIEW);
    assert(zqp_event_handle(&picker,ZQP_DOWN,0,&adapter)==ZQP_VIEW);
    zq_color_state before=live;const unsigned q=reads,w=writes;
    iso_floor=800;assert(guarded(0)==ZQP_DR_ISO_UNRESOLVED);
    iso_error=0;iso_floor=0;assert(guarded(0)==ZQP_DR_ISO_UNRESOLVED);
    iso_floor=399;assert(zqp_event_handle(&picker,ZQP_OK_KEY,0,&adapter)==ZQP_DR_ISO_TOO_LOW);
    assert(guarded(1)==ZQP_DR_ISO_TOO_LOW);
    zqp_view(&picker,&screen);
    assert(screen.opened&&screen.selected_id==3&&screen.active_id==2&&iso_reads==3);
    assert(reads==q&&writes==w&&!memcmp(&before,&live,sizeof live));
    iso_floor=400;assert(guarded(0)==ZQP_APPLY_OK);
    assert(!picker.opened&&picker.active_id==3&&live.fields[2]==2);
    assert(zqp_open_compact(&picker,&view,&catalog)==ZQP_VIEW);
    assert(zqp_event_handle(&picker,ZQP_LAST,0,&adapter)==ZQP_VIEW);
    before=live;const unsigned q2=reads,w2=writes;
    iso_floor=799;assert(guarded(0)==ZQP_DR_ISO_TOO_LOW);
    zqp_view(&picker,&screen);
    assert(screen.opened&&screen.selected_id==4&&screen.active_id==3);
    assert(reads==q2&&writes==w2&&!memcmp(&before,&live,sizeof live));
    iso_floor=800;assert(guarded(0)==ZQP_APPLY_OK);
    assert(!picker.opened&&picker.active_id==4&&live.fields[2]==3);
#ifndef ZQP_COMPACT_DIRECT
    /* Deliberate bank save stores a recipe, not a shooting operation. */
    iso_error=-1;iso_floor=0;const unsigned p_i=iso_reads,p_r=reads,p_w=writes;
    memset(&favorites,0,sizeof favorites);bank_writes=0;
    assert(zqp_bind_favorites(&picker,&bank_adapter));
    assert(zqp_open_compact(&picker,&view,&catalog)==ZQP_VIEW);
    assert(zqp_event_handle(&picker,ZQP_PIN_MENU,0,&adapter)==ZQP_PIN_CHOOSE);
    assert(guarded(0)==ZQP_PIN_CONFIRM&&guarded(0)==ZQP_PIN_SAVED);
    assert(picker.opened&&bank_writes==1&&favorites.bank[0].fields[2]==3);
    assert(iso_reads==p_i&&reads==p_r&&writes==p_w);
    puts("PASS explicit SAVE unaffected by unresolved ISO; not shooting apply");
#endif
    assert(zqp_open_compact(&picker,&view,&catalog)==ZQP_VIEW);
    before=live;const unsigned before_r=reads,before_w=writes;
    iso_error=0;iso_floor=800;revoke_on_iso=1;
    assert(guarded(0)==ZQP_STORAGE_ERROR);
    assert(!picker.opened&&reads==before_r&&writes==before_w);
    assert(!memcmp(&before,&live,sizeof live));
    lease_revoked=0;revoke_on_iso=0;
    puts("PASS ISO callback revoked compact SD lease; no color I/O");
    puts("PASS X100F DR: AUTO/100 unchanged; 399/400, 799/800, missing/unknown ISO; zero color I/O on refusal");
}
int main(int argc,char **argv){
    assert(argc==4);
    unsigned kelvins=0;
    for(unsigned i=0;i<=11000;i++)kelvins+=(unsigned)zq_kelvin_valid(i);
    assert(kelvins==31&&zq_kelvin_valid(2500)&&zq_kelvin_valid(10000)&&!zq_kelvin_valid(6500));
    for(unsigned i=0;i<256;i++)assert(zq_wb_valid(i)==(i<=18));
    exercise(argv[1],107);exercise(argv[2],255);
    test_exact_body_dr(argv[2]);
    test_beginner(argv[1],1);
#ifndef ZQP_COMPACT_DIRECT
    test_beginner(argv[1],0);
#endif
    load(argv[3]);
    assert(zq_validate(blob,len)==ZQ_INCOMPATIBLE);
    assert(zq_compact_open(&catalog,&view)==ZQ_INCOMPATIBLE);
    puts("PASS ZQF2 refuses ZQF1, full + compact");
    return 0;
}
#else
int main(int argc,char **argv){
    assert(argc==3);
    load(argv[1]);assert(zq_validate(blob,len)==ZQ_OK);
    assert(zq_compact_open(&catalog,&view)==ZQ_OK);
    load(argv[2]);assert(zq_validate(blob,len)==ZQ_INCOMPATIBLE);
    assert(zq_compact_open(&catalog,&view)==ZQ_INCOMPATIBLE);
    /* Keep declarations above common to both compile profiles. */
    (void)other;(void)picker;(void)screen;(void)adapter;(void)writes;
    puts("PASS ZQF1 accepts original catalog and refuses ZQF2, full + compact");
    return 0;
}
#endif
