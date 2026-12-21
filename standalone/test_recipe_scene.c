#include "recipe_scene.h"
#include "x100f_recipe_ram.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static uint8_t library[ZQ_CAP], saved[ZQ_CAP];
static size_t length;
static zqs_scene s;
static zqp_screen screen;
static zq_color_state live;
static unsigned iso,reads,writes,shows,clears,commits,temp;
static int revoked,show_fail,clear_fail,confirm_fail,show_mutates,confirm_mutates;
static int revoke_on_show,revoke_on_clear,revoke_on_iso,read_fail,write_fail,protected_write,mutate_on_iso,revoke_on_confirm;
static unsigned max_read,groups;
static uint8_t staged[ZQ_RECORD];

static int lease(void *ctx){(void)ctx;return revoked?-1:0;}
static int extent(void *ctx,unsigned slot,size_t *n){
    (void)ctx;if(slot>1)return -1;*n=length;return 0;
}
static int read_at(void *ctx,unsigned slot,size_t off,uint8_t *out,size_t n){
    (void)ctx;if(revoked||slot>1||off>length||n>length-off)return -1;
    if(n>max_read)max_read=(unsigned)n;
    memcpy(out,library+off,n);return 0;
}
static int get(void *ctx,zq_color_state *state){
    (void)ctx;reads++;if(read_fail)return -1;*state=live;return 0;
}
static int put(void *ctx,const zq_color_state *state){
    (void)ctx;assert(!temp);writes++;
    if(protected_write){live.protected_digest[0]^=1;return -1;}
    if(write_fail==1){write_fail=0;return -1;}
    if(write_fail==2){write_fail=0;live.fields[4]=(uint8_t)(live.fields[4]==8?9:8);return -1;}
    live=*state;return 0;
}
static int get_iso(void *ctx,unsigned *out){
    (void)ctx;if(revoke_on_iso)revoked=1;if(mutate_on_iso)live.protected_digest[0]^=1;
    *out=iso;return iso?0:-1;
}
static int show(void *ctx,const uint8_t r[ZQ_RECORD]){
    (void)ctx;assert(!temp);assert(zqs_back(&s,0)==ZQS_BUSY);assert(!zqs_shooting_allowed(&s));
    temp=1;shows++;memcpy(staged,r,ZQ_RECORD);
    if(show_mutates)live.protected_digest[0]^=1;
    if(revoke_on_show)revoked=1;
    return show_fail?-1:0;
}
static int clear(void *ctx){
    (void)ctx;assert(temp);clears++;
    if(clear_fail)return -1;
    temp=0;if(revoke_on_clear)revoked=1;return 0;
}
static int confirm(void *ctx,const uint8_t r[ZQ_RECORD]){
    (void)ctx;assert(!temp);commits++;
    assert(!memcmp(live.fields,r+1,ZQ_ACTIVE_FIELDS));
    if(confirm_mutates)live.protected_digest[1]^=1;
    if(revoke_on_confirm)revoked=1;
    return confirm_fail?-1:0;
}
static const zq_read_view view={0,lease,extent,read_at};
static const zq_color_adapter color={0,get,put};
static const zqp_x100f_exposure exposure={0,get_iso};
static const zqs_preview preview={0,show,clear,confirm};

static void reset(void){
    memcpy(library,saved,length);
    const uint8_t f[ZQ_ACTIVE_FIELDS]={0,0,0,0,8,8,8,8,8,ZQ_WB_BIAS,ZQ_WB_BIAS,0,0};
    memset(&live,0,sizeof live);memcpy(live.fields,f,sizeof f);
    memset(live.wb,ZQ_WB_BIAS,sizeof live.wb);live.manual_kelvin=5000;
    live.protected_verified=1;memset(live.protected_digest,0x64,ZQ_PROTECTED_DIGEST);
    iso=800;reads=writes=shows=clears=commits=temp=max_read=0;
    revoked=show_fail=clear_fail=confirm_fail=show_mutates=confirm_mutates=0;
    revoke_on_show=revoke_on_clear=revoke_on_iso=read_fail=write_fail=protected_write=mutate_on_iso=revoke_on_confirm=0;
    zqs_init(&s,&view,&color,&exposure,&preview);
}
static void open(void){assert(zqs_fn3(&s,0)==ZQS_READY);assert(!zqs_shooting_allowed(&s));}
static void choose(unsigned id){
    assert(zqs_move(&s,ZQP_FIRST)==ZQS_PREVIEW);
    for(unsigned i=1;i<id;i++)assert(zqs_move(&s,ZQP_DOWN)==ZQS_PREVIEW);
    assert(zqs_view(&s,&screen)==ZQS_PREVIEW&&screen.selected_id==id);
}
static void fail_locked(void){
    assert(!zqs_shooting_allowed(&s));assert(zqs_fn3(&s,0)==ZQS_LOCKED);
    assert(zqs_back(&s,0)==ZQS_LOCKED);assert(zqs_ok(&s,0)==ZQS_LOCKED);
    assert(zqs_media_lost(&s)==ZQS_LOCKED);
}
static void all_records(void){
    reset();assert(zqs_shooting_allowed(&s));
    for(unsigned i=1;i<=107;i++){
        open();assert(zqs_view(&s,&screen)==ZQS_READY);
        if(i==1)assert(zqs_preview_current(&s)==ZQS_PREVIEW);
        else assert(zqs_move(&s,ZQP_DOWN)==ZQS_PREVIEW);
        const uint8_t *r=zq_find(library,length,(uint8_t)i);assert(r);
        assert(zqs_view(&s,&screen)==ZQS_PREVIEW&&screen.selected_id==i);
        assert(!memcmp(staged,r,ZQ_RECORD)&&temp);
        unsigned before=writes;zq_color_state prior=live;
        assert(zqs_ok(&s,1)==ZQS_PREVIEW&&writes==before);
        assert(zqs_ok(&s,0)==ZQS_COMMITTED&&zqs_shooting_allowed(&s)&&!temp);
        assert(zq_color_state_valid(&live)&&!memcmp(live.fields,r+1,ZQ_ACTIVE_FIELDS));
        for(unsigned j=0;j<ZQ_STOCK_WB_MODES;j++){
            assert(live.wb[j][0]==(j==r[2]?r[10]:prior.wb[j][0]));
            assert(live.wb[j][1]==(j==r[2]?r[11]:prior.wb[j][1]));
        }
        assert(live.manual_kelvin==(r[2]==8?(unsigned)(r[12]|((unsigned)r[13]<<8)):prior.manual_kelvin));
        assert(!memcmp(live.protected_digest,prior.protected_digest,ZQ_PROTECTED_DIGEST));
        assert(zqs_ok(&s,1)==ZQS_CLOSED && zqs_fn3(&s,1)==ZQS_COMMITTED);
        assert(!s.opened&&writes<=before+1);
    }
    assert(shows==107&&clears==107&&commits==107&&max_read<=96);
    assert(!memcmp(library,saved,length));
    printf("PASS 107/107 actual records: scene preview/OK/mocked publication, max read %u B, scene %zu B\n",max_read,sizeof(s));
    groups++;
}
static void quick_and_cancel(void){
    reset();zq_color_state baseline=live;
    open();assert(zqs_ok(&s,0)==ZQS_PREVIEW_REQUIRED && writes==0);
    uint8_t ids[ZQP_QUICK_COUNT];assert(zqs_quick_choices(&s,ids)==ZQS_READY);
    assert(ids[0]==1&&ids[1]==2&&ids[2]==4&&ids[3]==7&&!shows);
    for(unsigned i=0;i<ZQP_QUICK_COUNT;i++){
        assert(zqs_quick(&s,(enum zqp_quick_slot)i)==ZQS_PREVIEW);
        assert(staged[0]==ids[i]&&zq_color_state_equal(&baseline,&live)&&!writes);
    }
    assert(zqs_back(&s,1)==ZQS_PREVIEW&&temp);
    assert(zqs_back(&s,0)==ZQS_CLOSED&&!temp&&!writes&&zqs_shooting_allowed(&s));
    assert(zq_color_state_equal(&baseline,&live));groups++;
    open();assert(zqs_move(&s,ZQP_NEXT_PAGE)==ZQS_PREVIEW);
    assert(staged[0]==8&&zqs_ok(&s,0)==ZQS_COMMITTED&&commits==1);
    assert(writes<=1&&!s.picker.favorites);groups++;
    puts("PASS 4 quick looks, CANCEL preserves baseline, #8 direct no C-bank");
}
static void fault_cases(void){
    reset();zqs_init(&s,&view,&color,&exposure,0);
    assert(zqs_fn3(&s,0)==ZQS_UNBOUND&&!writes&&!reads);groups++;
    reset();open();show_fail=1;
    assert(zqs_preview_current(&s)==ZQS_PREVIEW_FAILED&&!temp&&clears==1&&!writes);
    assert(zqs_ok(&s,0)==ZQS_PREVIEW_REQUIRED);
    assert(zqs_back(&s,0)==ZQS_CLOSED);groups++;
    reset();open();assert(zqs_preview_current(&s)==ZQS_PREVIEW);clear_fail=1;
    assert(zqs_back(&s,0)==ZQS_LOCKED&&clears==1&&!writes);fail_locked();groups++;
    reset();open();show_mutates=1;
    assert(zqs_preview_current(&s)==ZQS_LOCKED&&clears==1&&!writes);fail_locked();groups++;
    reset();open();assert(zqs_preview_current(&s)==ZQS_PREVIEW);revoked=1;
    assert(zqs_ok(&s,0)==ZQS_STORAGE&&!temp&&!writes&&clears==1&&zqs_shooting_allowed(&s));groups++;
    reset();open();revoke_on_show=1;
    assert(zqs_preview_current(&s)==ZQS_STORAGE&&!temp&&!writes&&clears==1);groups++;
    reset();open();assert(zqs_preview_current(&s)==ZQS_PREVIEW);revoke_on_clear=1;
    assert(zqs_ok(&s,0)==ZQS_STORAGE&&!temp&&!writes);groups++;
    reset();open();assert(zqs_preview_current(&s)==ZQS_PREVIEW);revoked=1;
    assert(zqs_view(&s,&screen)==ZQS_STORAGE&&!temp&&!writes&&clears==1);groups++;
    reset();open();assert(zqs_preview_current(&s)==ZQS_PREVIEW);
    assert(zqs_media_lost(&s)==ZQS_STORAGE&&!temp&&!writes&&clears==1);groups++;
    reset();open();assert(zqs_preview_current(&s)==ZQS_PREVIEW);
    library[ZQ_HEADER+(size_t)(s.catalog.index[staged[0]]-1u)*ZQ_RECORD+15]^=1;
    assert(zqs_ok(&s,0)==ZQS_STORAGE&&!temp&&!writes);groups++;
    reset();open();choose(8);write_fail=1;
    assert(zqs_ok(&s,0)==ZQS_ROLLED_BACK&&!temp&&writes==1&&!commits);
    assert(zqs_back(&s,0)==ZQS_CLOSED);groups++;
    reset();open();choose(8);write_fail=2;
    assert(zqs_ok(&s,0)==ZQS_ROLLED_BACK&&!temp&&writes==2&&!commits);groups++;
    reset();open();choose(8);protected_write=1;
    assert(zqs_ok(&s,0)==ZQS_LOCKED&&writes==1&&!commits);fail_locked();groups++;
    reset();open();choose(8);confirm_fail=1;
    assert(zqs_ok(&s,0)==ZQS_LOCKED&&writes==1&&commits==1);fail_locked();groups++;
    reset();open();choose(8);confirm_mutates=1;
    assert(zqs_ok(&s,0)==ZQS_LOCKED&&writes==1&&commits==1);fail_locked();groups++;
    reset();open();choose(8);revoke_on_confirm=1;
    assert(zqs_ok(&s,0)==ZQS_LOCKED&&writes==1&&commits==1);fail_locked();groups++;
    puts("PASS preview failure, clear failure, media loss/corruption, rollback and publication lock");
}
static void dr_cases(void){
    const uint8_t *r;
    reset();unsigned dr=0;
    for(unsigned i=8;i<=107;i++){
        r=zq_find(library,length,(uint8_t)i);
        if(r&&r[3]==3){dr=i;break;}
    }
    assert(dr);open();choose(dr);
    unsigned count=shows;iso=200;
    assert(zqs_preview_current(&s)==ZQS_ISO_LOW&&shows==count&&!temp&&!writes);
    assert(zqs_ok(&s,0)==ZQS_PREVIEW_REQUIRED&&!writes);groups++;
    iso=0;assert(zqs_preview_current(&s)==ZQS_ISO_UNRESOLVED&&shows==count&&!temp);groups++;
    iso=800;assert(zqs_preview_current(&s)==ZQS_PREVIEW&&temp);
    iso=200;assert(zqs_ok(&s,0)==ZQS_ISO_LOW&&!temp&&!writes&&!commits);groups++;
    iso=800;revoke_on_iso=1;
    assert(zqs_preview_current(&s)==ZQS_STORAGE&&!temp&&!writes);groups++;
    reset();open();choose(dr);iso=200;mutate_on_iso=1;
    assert(zqs_preview_current(&s)==ZQS_LOCKED&&!temp&&!writes);fail_locked();groups++;
    reset();open();choose(dr);iso=200;mutate_on_iso=1;
    assert(zqs_ok(&s,0)==ZQS_LOCKED&&!temp&&!writes);fail_locked();groups++;
    puts("PASS DR400 preview/commit ISO gate, unknown ISO and revocation");
}
static void clamped_navigation(void){
    reset();open();choose(1);
    unsigned shown=shows,cleared=clears;
    assert(zqs_move(&s,ZQP_UP)==ZQS_PREVIEW&&shows==shown&&clears==cleared);
    assert(zqs_move(&s,ZQP_FIRST)==ZQS_PREVIEW&&shows==shown&&clears==cleared);
    assert(zqs_move(&s,ZQP_LAST)==ZQS_PREVIEW&&staged[0]==107&&shows==shown+1);
    shown=shows;cleared=clears;
    assert(zqs_move(&s,ZQP_DOWN)==ZQS_PREVIEW&&shows==shown&&clears==cleared);
    assert(zqs_move(&s,ZQP_NEXT_PAGE)==ZQS_PREVIEW&&shows==shown&&clears==cleared);
    revoked=1;
    assert(zqs_move(&s,ZQP_DOWN)==ZQS_STORAGE&&!temp&&!writes&&clears==cleared+1);
    assert(zqs_shooting_allowed(&s));groups++;

    reset();open();choose(1);
    live.protected_digest[0]^=1;
    assert(zqs_move(&s,ZQP_UP)==ZQS_LOCKED&&!temp&&!writes);
    fail_locked();groups++;
    puts("PASS list edge avoids repaint and still clears stale preview");
}
/* Exercise the actual boot-loaded view using the unchanged scene and existing
 * mocked color/preview callbacks. Reads are from the pinned real ZQF2 pack. */
typedef struct {
    const uint8_t *base;
    size_t n;
    uint32_t epoch;
    unsigned checks,fail_at;
} ram_pin;
static int ram_pinned(void *ctx,const uint8_t *base,size_t n,uint32_t epoch){
    ram_pin *p=ctx;
    p->checks++;
    return revoked||base!=p->base||n!=p->n||epoch!=p->epoch||
           (p->fail_at&&p->checks>=p->fail_at)?-1:0;
}
static void ram_catalog(void){
    reset();
    zqram_view ram={0};
    ram_pin pin={saved,length,42,0,0};
    assert(zqram_init(&ram,saved,length,42,&pin,ram_pinned)==0);
    const zq_read_view *rv=zqram_read_view(&ram);
    assert(rv&&ram.state==ZQRAM_READY);
    size_t extent_value=0;
    assert(rv->size(rv->context,0,&extent_value)==0&&extent_value==length);
    extent_value=1;
    assert(rv->size(rv->context,1,&extent_value)==1&&extent_value==1);
    uint8_t record[ZQ_RECORD];
    assert(rv->read(rv->context,1,0,record,1)==-1);
    assert(rv->read(rv->context,0,length,record,1)==-1);
    assert(rv->read(rv->context,0,0,record,ZQ_RECORD+1u)==-1);
    assert(rv->read(rv->context,0,SIZE_MAX,record,1)==-1);
    assert(rv->read(rv->context,0,0,saved,1)==-1);
    assert(rv->read(rv->context,0,0,(uint8_t *)&ram,1)==-1);
    assert(zqram_init(&ram,saved,length,42,&pin,ram_pinned)==-1);
    zqs_init(&s,rv,&color,&exposure,&preview);open();
    assert(s.catalog.count==107&&s.catalog.slot==0);
    uint8_t ids[ZQP_QUICK_COUNT];
    assert(zqs_quick_choices(&s,ids)==ZQS_READY);
    assert(ids[0]==1&&ids[1]==2&&ids[2]==4&&ids[3]==7);
    for(unsigned i=0;i<ZQP_QUICK_COUNT;i++){
        assert(zqs_quick(&s,(enum zqp_quick_slot)i)==ZQS_PREVIEW);
        assert(staged[0]==ids[i]&&!writes);
    }
    assert(zqs_back(&s,0)==ZQS_CLOSED&&!temp&&!writes);
    for(unsigned id=1;id<=107;id++){
        open();
        if(id==1)assert(zqs_preview_current(&s)==ZQS_PREVIEW);
        else assert(zqs_move(&s,ZQP_DOWN)==ZQS_PREVIEW);
        const uint8_t *r=zq_find(saved,length,(uint8_t)id);
        assert(r&&zqs_view(&s,&screen)==ZQS_PREVIEW&&screen.selected_id==id);
        assert(!memcmp(staged,r,ZQ_RECORD));
        assert(zqs_ok(&s,0)==ZQS_COMMITTED&&zqs_shooting_allowed(&s));
        assert(!memcmp(live.fields,r+1,ZQ_ACTIVE_FIELDS)&&!temp);
    }
    assert(commits==107&&writes<=107&&!memcmp(saved,library,length));
    open();assert(zqs_preview_current(&s)==ZQS_PREVIEW);
    unsigned before=writes;
    zqram_revoke(&ram);
    assert(zqs_ok(&s,0)==ZQS_STORAGE&&!temp&&writes==before);
    assert(zqram_read_view(&ram)==0&&zqram_init(&ram,saved,length,42,&pin,ram_pinned)==-1);
    puts("PASS RAM-backed 107/107 scene preview/OK, 4 Quick Looks, Back, range/revocation; color adapters mock");
    groups++;
    zqram_view bad={0},mid={0},changed={0},wrong={0};
    ram_pin p2={library,length,9,0,0};
    reset();library[length-1]^=1;
    assert(zqram_init(&bad,library,length,9,&p2,ram_pinned)==-1&&bad.state==ZQRAM_RETIRED);
    memcpy(library,saved,length);
    assert(zqram_init(&wrong,library,length,10,&p2,ram_pinned)==-1&&wrong.state==ZQRAM_RETIRED);
    assert(zqram_init(&mid,library,length,9,&p2,ram_pinned)==0);
    rv=zqram_read_view(&mid);assert(rv);
    memset(record,0x55,sizeof record);p2.fail_at=p2.checks+2;
    assert(rv->read(rv->context,0,ZQ_HEADER,record,sizeof record)==-1);
    for(size_t i=0;i<sizeof record;i++)assert(record[i]==0x55);
    assert(mid.state==ZQRAM_RETIRED);
    p2.fail_at=0;
    assert(zqram_init(&changed,library,length,9,&p2,ram_pinned)==0);
    library[4]^=1; /* deliberately break the immutable-owner contract */
    assert(zqram_read_view(&changed)==0&&changed.state==ZQRAM_RETIRED);
    memcpy(library,saved,length);assert(!memcmp(saved,library,length));
    puts("PASS RAM invalid pack/epoch, pin loss during copy, changed header");
    groups++;
}
int main(int argc,char **argv){
    assert(argc==2);
    FILE *f=fopen(argv[1],"rb");assert(f);length=fread(saved,1,sizeof saved,f);
    assert(!ferror(f)&&fgetc(f)==EOF&&fclose(f)==0);
    assert(length==10288);
    all_records();quick_and_cancel();fault_cases();dr_cases();clamped_navigation();ram_catalog();
    printf("SCENE_PASS %u groups; all adapters mock; no camera/JPEG/SD proof\n",groups);
    return 0;
}
