#include "recipe_picker.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

typedef struct {
    size_t n[2];
    int io, reads, writes, revoked, short_read, nested;
    size_t max_read;
    uint8_t bytes[2][ZQ_CAP];
} media;
static media card;
static zq_workspace workspace;
static zq_compact compact;
static int compact_mode;
static zqp_picker picker;
static zqp_screen screen;
static unsigned groups;
static int read_slot(void *ctx,unsigned slot,uint8_t *out,size_t cap,size_t *used) {
    media *m=ctx; m->reads++;
    if(m->io)return -1;
    if(!m->n[slot])return 1;
    if(m->n[slot]>cap)return -1;
    memcpy(out,m->bytes[slot],m->n[slot]);*used=m->n[slot];return 0;
}
static int replace_slot(void *ctx,unsigned slot,const uint8_t *p,size_t n) {
    media *m=ctx; (void)slot;(void)p;(void)n;m->writes++;return -1;
}
static const zq_storage store={&card,read_slot,replace_slot};
static int lease_check(void *ctx){
    media *m=ctx;return m->io||m->revoked?-1:0;
}
static int view_size(void *ctx,unsigned slot,size_t *n){
    media *m=ctx;if(slot>1)return -1;
    *n=m->n[slot];return *n?0:1;
}
static int view_read(void *ctx,unsigned slot,size_t offset,uint8_t *out,size_t n){
    media *m=ctx;m->reads++;
    if(n>m->max_read)m->max_read=n;
    if(m->nested)assert(zqp_event_handle(&picker,ZQP_BACK,0,0)==ZQP_BUSY);
    if(slot>1||offset>m->n[slot]||n>m->n[slot]-offset||m->short_read)return -1;
    memcpy(out,m->bytes[slot]+offset,n);return 0;
}
static const zq_read_view read_view={&card,lease_check,view_size,view_read};
static int open_picker(void){
    return compact_mode?zqp_open_compact(&picker,&read_view,&compact):
                        zqp_open(&picker,&store,&workspace);
}

typedef struct {
    zq_color_state live;
    int reads,writes,fail_one,fail_all,read_fail,nested;
} receiver;
static receiver camera;
static int read_color(void *ctx,zq_color_state *s){
    receiver *a=ctx;
    a->reads++;
    if(a->read_fail)return -1;
    *s=a->live;return 0;
}
static int write_color(void *ctx,const zq_color_state *s){
    receiver *a=ctx;a->writes++;
    if(a->nested)assert(zqp_event_handle(&picker,ZQP_BACK,0,0)==ZQP_BUSY);
    if(a->fail_one||a->fail_all){a->live.fields[0]=s->fields[0];a->fail_one=0;return -1;}
    a->live=*s;return 0;
}
static const zq_color_adapter adapter={&camera,read_color,write_color};

typedef struct {
    zqp_favorites data;
    unsigned reads, writes, fail, corrupt, read_fail, post_read_fail, race;
} bank_receiver;
static bank_receiver bankdb;
static int bank_read(void *ctx,zqp_favorites *out){
    bank_receiver *db=ctx;db->reads++;
    if(db->read_fail)return -1;
    *out=db->data;return 0;
}
static int bank_compare(void *ctx,const zqp_favorites *expected,const zqp_favorites *next){
    bank_receiver *db=ctx;db->writes++;
    if(db->race){db->data.bank[2]=db->data.bank[0];db->race=0;return 1;}
    if(memcmp(expected,&db->data,sizeof *expected))return 1;
    if(db->fail)return 2;
    db->data=*next;
    if(db->post_read_fail)db->read_fail=1;
    if(db->corrupt)db->data.bank[0]=(zqp_pinned_bank){0};
    return 0;
}
static const zqp_bank_adapter banks={&bankdb,bank_read,bank_compare};
static void source(unsigned slot,const char *path){
    FILE *f=fopen(path,"rb");assert(f);
    card.n[slot]=fread(card.bytes[slot],1,ZQ_CAP,f);
    assert(!ferror(f)&&fgetc(f)==EOF);assert(fclose(f)==0);
}
static void baseline(void){
    memset(&camera,0,sizeof camera);
    const uint8_t fields[ZQ_ACTIVE_FIELDS]={0,0,0,0,8,8,8,8,8,8,8,0,0};
    memcpy(camera.live.fields,fields,sizeof fields);
    memset(camera.live.wb,8,sizeof camera.live.wb);
    camera.live.manual_kelvin=6500;camera.live.protected_verified=1;
    memset(camera.live.protected_digest,0x73,sizeof camera.live.protected_digest);
    zqp_init(&picker);card.io=card.writes=card.reads=card.revoked=card.short_read=card.nested=0;card.max_read=0;
}
static int event(enum zqp_event e){return zqp_event_handle(&picker,e,0,&adapter);}
static void display(void){zqp_view(&picker,&screen);}
static void draw_test_view(void){
    display();
    if(screen.pin_stage) {
        printf("SAVE #%u TO C%u | active:%u | %s%s\n",(unsigned)screen.pin_recipe_id,
               screen.pin_slot,(unsigned)screen.active_id,
               screen.pin_stage==2?"Confirm save":"Choose slot",
               screen.pin_overwrite?" | replace existing":"");
        for(unsigned i=0;i<ZQP_BANKS;i++) {
            printf("%cC%u ",i+1u==screen.pin_slot?'>':' ',i+1u);
            if(!screen.pinned_occupied[i])puts("(empty)");
            else if(!screen.pinned_ids[i])puts("(existing custom settings)");
            else printf("#%u\n",(unsigned)screen.pinned_ids[i]);
        }
        return;
    }
    printf("FUJIOS | PRESET [%u/%u] | active:%u\n",screen.position,screen.count,(unsigned)screen.active_id);
    for(unsigned i=0;i<screen.rows;i++){
        const zqp_row *r=&screen.row[i];
        printf("%c%03u %c %s\n",r->highlighted?'>':' ',(unsigned)r->id,r->active?'*':' ',r->name);
    }
    printf("WB %u  R%+d B%+d  %u K\n",(unsigned)screen.wb_mode,(int)screen.red,(int)screen.blue,(unsigned)screen.kelvin);
#ifdef ZQP_COMPACT_DIRECT
    puts("[UP/DOWN: move] [LEFT/RIGHT: page] [MENU/OK: apply] [DISP/BACK: close]");
#else
    puts("[UP/DOWN: move] [LEFT/RIGHT: page] [MENU/OK: apply] [S: save C1-C7 (optional)] [DISP/BACK: close]");
#endif
}
static void full(void) {
    baseline();
    assert(open_picker()==ZQP_VIEW);display();
    assert((compact_mode?card.max_read<=ZQ_RECORD:card.reads==2)&&camera.reads==0&&screen.count==255&&screen.selected_id==1);
    assert(screen.position==1&&screen.first_position==1&&screen.rows==7&&!screen.active_id);
    assert(screen.row[0].name_length==strlen(screen.row[0].name));
    for(unsigned i=1;i<=255;i++){
        display(); assert(screen.selected_id==i&&screen.position==i);
        assert(event(ZQP_DOWN)==ZQP_VIEW);
    }
    display(); assert(screen.selected_id==255&&screen.rows==3&&screen.first_position==253);
    draw_test_view();groups++;

    assert(event(ZQP_FIRST)==ZQP_VIEW);assert(event(ZQP_PREV_PAGE)==ZQP_VIEW);display();assert(screen.selected_id==1);
    assert(event(ZQP_NEXT_PAGE)==ZQP_VIEW);display();assert(screen.selected_id==8);
    for(unsigned i=0;i<40;i++)assert(event(ZQP_NEXT_PAGE)==ZQP_VIEW);
    display();assert(screen.selected_id==255);
    assert(event(ZQP_UP)==ZQP_VIEW);display();assert(screen.selected_id==254);
    assert(event(ZQP_LAST)==ZQP_VIEW);assert(event(ZQP_DOWN)==ZQP_VIEW);display();assert(screen.selected_id==255);
    assert(event(ZQP_BACK)==ZQP_CLOSED);
    assert(card.writes==0&&camera.reads==0&&camera.writes==0);groups++;
}
static void sparse(void) {
    baseline();assert(open_picker()==ZQP_VIEW);display();
    assert(screen.count==3&&screen.selected_id==3);
    assert(screen.row[0].id==3&&screen.row[1].id==40&&screen.row[2].id==255);
    assert(screen.row[2].name_length>strlen("Mau 255")&&screen.row[2].name[screen.row[2].name_length]=='\0');
    assert(event(ZQP_LAST)==ZQP_VIEW);display();assert(screen.wb_mode==8&&screen.kelvin==5000);
    assert(screen.red==-4&&screen.blue==4);
    assert(zqp_event_handle(&picker,ZQP_OK_KEY,0,0)==ZQP_BACKEND_MISSING);
    assert(card.writes==0&&camera.writes==0&&camera.reads==0);groups++;

    assert(event(ZQP_FIRST)==ZQP_VIEW);
    camera.nested=1;assert(event(ZQP_OK_KEY)==ZQP_APPLY_OK);camera.nested=0;
    assert(camera.writes==1&&camera.live.wb[0][0]==9&&camera.live.wb[0][1]==7);
    assert(zqp_event_handle(&picker,ZQP_OK_KEY,1,&adapter)==ZQP_APPLY_OK&&camera.writes==1);
    assert(event(ZQP_OK_KEY)==ZQP_ALREADY&&camera.writes==1);
    assert(event(ZQP_DOWN)==ZQP_VIEW);display();
    assert(screen.selected_id==40&&screen.active_id==3&&screen.row[0].active&&!screen.row[1].active);
    assert(screen.red==-2&&screen.blue==3);
    assert(event(ZQP_OK_KEY)==ZQP_APPLY_OK&&camera.writes==2);
    assert(camera.live.wb[0][0]==6&&camera.live.wb[0][1]==11);
    assert(event(ZQP_UP)==ZQP_VIEW);assert(event(ZQP_OK_KEY)==ZQP_APPLY_OK);
    assert(camera.live.wb[0][0]==9&&camera.live.wb[0][1]==7);
    assert(event(ZQP_LAST)==ZQP_VIEW);assert(event(ZQP_OK_KEY)==ZQP_APPLY_OK);
    assert(camera.writes==4&&camera.live.wb[8][0]==4&&camera.live.wb[8][1]==12);
    assert(camera.live.fields[1]==8&&camera.live.fields[11]==0x88&&camera.live.fields[12]==0x13);
    assert(camera.live.manual_kelvin==5000&&camera.live.protected_verified==1&&camera.live.protected_digest[0]==0x73);
    assert(camera.live.wb[0][0]==9&&camera.live.wb[0][1]==7);
    draw_test_view();assert(screen.active_id==255&&screen.row[2].active);groups++;

    assert(event(ZQP_BACK)==ZQP_CLOSED&&camera.writes==4);
    assert(open_picker()==ZQP_VIEW);display();
    assert(screen.active_id==255&&screen.selected_id==255&&camera.writes==4);
    zqp_invalidate_active(&picker);display();assert(!screen.active_id);
    zqp_media_changed(&picker);display();assert(!screen.opened&&!screen.count);
    assert(event(ZQP_OK_KEY)==ZQP_CLOSED&&camera.writes==4&&card.writes==0);groups++;
}
static void failure(void) {
    baseline();assert(open_picker()==ZQP_VIEW);
    assert(event(ZQP_LAST)==ZQP_VIEW);const zq_color_state initial=camera.live;
    camera.fail_one=1;assert(event(ZQP_OK_KEY)==ZQP_ROLLED_BACK);
    assert(camera.writes==2&&!memcmp(&initial,&camera.live,sizeof initial));
    display();assert(screen.selected_id==255&&!screen.active_id);
    camera.read_fail=1;assert(event(ZQP_OK_KEY)==ZQP_APPLY_REJECTED&&camera.writes==2);
    camera.read_fail=0;camera.fail_all=1;assert(event(ZQP_OK_KEY)==ZQP_UNCERTAIN);
    assert(event(ZQP_OK_KEY)==ZQP_LOCKED&&camera.writes==4);
    assert(event(ZQP_BACK)==ZQP_CLOSED);assert(open_picker()==ZQP_LOCKED);
    assert(camera.writes==4&&card.writes==0);groups++;
}
static void storage(const char *foreign) {
    baseline();size_t saved=card.n[0];card.n[0]=0;
    assert(open_picker()==ZQP_EMPTY);
    assert(event(ZQP_OK_KEY)==ZQP_EMPTY&&camera.writes==0);
    card.n[0]=saved;card.io=1;assert(open_picker()==ZQP_STORAGE_ERROR);
    display();assert(screen.store_status==ZQ_IO&&!screen.rows);
    card.io=0;source(1,foreign);assert(open_picker()==ZQP_STORAGE_ERROR);
    display();assert(screen.store_status==ZQ_INCOMPATIBLE&&!screen.rows);
    card.n[1]=card.n[0];memcpy(card.bytes[1],card.bytes[0],card.n[1]);card.bytes[1][10]=0;
    assert(zq_seal(card.bytes[1],card.n[1],zq_generation(card.bytes[0]))==ZQ_OK);
    assert(open_picker()==ZQP_STORAGE_ERROR);
    display();assert(screen.store_status==ZQ_CONFLICT&&!screen.rows);
    card.n[1]--;assert(open_picker()==ZQP_VIEW);
    assert((compact_mode?compact.slot:workspace.slot)==0&&camera.writes==0&&card.writes==0);groups++;
}
static void active_identity(void) {
    baseline();
    assert(open_picker()==ZQP_VIEW);
    assert(event(ZQP_FIRST)==ZQP_VIEW);assert(event(ZQP_OK_KEY)==ZQP_APPLY_OK);
    const size_t idx=(size_t)(picker.by_id[3]-1u);
    uint8_t *r=card.bytes[0]+ZQ_HEADER+idx*ZQ_RECORD;
    uint8_t previous=r[1];
    r[1]=1; /* same ID but different active color settings */
    assert(zq_seal(card.bytes[0],card.n[0],2)==ZQ_OK);
    assert(open_picker()==ZQP_VIEW);display();
    assert(!screen.active_id&&screen.selected_id==3&&camera.writes==1);
    r[1]=previous;
    assert(zq_seal(card.bytes[0],card.n[0],3)==ZQ_OK);
    groups++;
}
static void confirm_pin(void){
    assert(event(ZQP_OK_KEY)==ZQP_PIN_CONFIRM);
}
static void pin_tests(void){
    baseline();memset(&bankdb,0,sizeof bankdb);
    assert(open_picker()==ZQP_VIEW);
    assert(event(ZQP_OK_KEY)==ZQP_APPLY_OK&&camera.writes==1);
    assert(event(ZQP_PIN_MENU)==ZQP_PIN_UNAVAILABLE&&bankdb.writes==0);
    assert(zqp_bind_favorites(&picker,&banks));
    assert(event(ZQP_LAST)==ZQP_VIEW);assert(event(ZQP_PIN_MENU)==ZQP_PIN_CHOOSE);
    assert(event(ZQP_LAST)==ZQP_PIN_CHOOSE);display();
    assert(screen.pin_slot==7&&!screen.pin_overwrite&&screen.pin_recipe_id==255);
    confirm_pin();
    assert(zqp_event_handle(&picker,ZQP_OK_KEY,1,&adapter)==ZQP_PIN_CONFIRM);
    assert(event(ZQP_BACK)==ZQP_PIN_CHOOSE);assert(event(ZQP_BACK)==ZQP_VIEW);
    display();assert(!screen.pin_stage&&screen.active_id==3&&screen.selected_id==255);
    assert(camera.writes==1&&bankdb.writes==0&&card.writes==0);groups++;

    assert(event(ZQP_PIN_MENU)==ZQP_PIN_CHOOSE);assert(event(ZQP_LAST)==ZQP_PIN_CHOOSE);
    confirm_pin();assert(event(ZQP_OK_KEY)==ZQP_PIN_SAVED);display();
    assert(bankdb.data.bank[6].id==255&&bankdb.data.bank[6].fields[1]==8);
    assert(bankdb.data.bank[6].fields[9]==4&&bankdb.data.bank[6].fields[10]==12);
    assert(screen.active_id==3&&camera.writes==1&&card.writes==0);
    assert(event(ZQP_PIN_MENU)==ZQP_PIN_CHOOSE);confirm_pin();
    assert(event(ZQP_OK_KEY)==ZQP_PIN_SAVED&&bankdb.data.bank[0].id==255);
    assert(event(ZQP_PIN_MENU)==ZQP_PIN_CHOOSE);confirm_pin();
    unsigned writes=bankdb.writes;
    assert(event(ZQP_OK_KEY)==ZQP_PIN_ALREADY&&bankdb.writes==writes);
    zqp_init(&picker);assert(zqp_bind_favorites(&picker,&banks));
    assert(open_picker()==ZQP_VIEW);
    assert(event(ZQP_PIN_MENU)==ZQP_PIN_CHOOSE);display();
    assert(screen.pinned_ids[0]==255&&screen.pinned_ids[6]==255&&!screen.active_id);
    assert(event(ZQP_BACK)==ZQP_VIEW);
    assert(camera.writes==1&&card.writes==0);groups++;

    assert(event(ZQP_OK_KEY)==ZQP_ALREADY);
    assert(event(ZQP_PIN_MENU)==ZQP_PIN_CHOOSE);display();assert(screen.pin_overwrite);
    confirm_pin();assert(event(ZQP_OK_KEY)==ZQP_PIN_SAVED);
    assert(bankdb.data.bank[0].id==3);
    assert(event(ZQP_DOWN)==ZQP_VIEW);assert(event(ZQP_PIN_MENU)==ZQP_PIN_CHOOSE);
    assert(event(ZQP_LAST)==ZQP_PIN_CHOOSE);confirm_pin();
    zqp_favorites before=bankdb.data;
    bankdb.fail=1;assert(event(ZQP_OK_KEY)==ZQP_PIN_NOT_SAVED);bankdb.fail=0;
    assert(!memcmp(&before,&bankdb.data,sizeof before));
    display();assert(screen.active_id==3&&screen.pin_stage==1&&screen.pin_overwrite);
    assert(camera.writes==1&&card.writes==0);
    confirm_pin();assert(event(ZQP_OK_KEY)==ZQP_PIN_SAVED);
    assert(bankdb.data.bank[0].fields[1]==0&&bankdb.data.bank[6].fields[1]==0);
    assert(bankdb.data.bank[0].fields[9]==9&&bankdb.data.bank[0].fields[10]==7);
    assert(bankdb.data.bank[6].fields[9]==6&&bankdb.data.bank[6].fields[10]==11);
    assert(bankdb.data.bank[6].id==40);groups++;

    assert(event(ZQP_LAST)==ZQP_VIEW);assert(event(ZQP_PIN_MENU)==ZQP_PIN_CHOOSE);confirm_pin();
    bankdb.data.bank[3]=bankdb.data.bank[0];writes=bankdb.writes;
    assert(event(ZQP_OK_KEY)==ZQP_PIN_STALE&&bankdb.writes==writes);
    display();assert(screen.pin_stage==1&&screen.pinned_ids[3]==3);
    confirm_pin();bankdb.corrupt=1;assert(event(ZQP_OK_KEY)==ZQP_PIN_UNCERTAIN);bankdb.corrupt=0;
    assert(event(ZQP_PIN_MENU)==ZQP_PIN_UNCERTAIN&&bankdb.writes==writes+1);
    display();assert(screen.active_id==3&&!screen.pin_stage&&camera.writes==1&&card.writes==0);
    groups++;
}
static void pin_fault_tests(void) {
    baseline();memset(&bankdb,0,sizeof bankdb);
    assert(zqp_bind_favorites(&picker,&banks));
    assert(open_picker()==ZQP_VIEW);
    bankdb.data.bank[0].occupied=1; /* stock C1, no FujiOS ID */
    memcpy(bankdb.data.bank[0].fields,camera.live.fields,ZQ_ACTIVE_FIELDS);
    assert(event(ZQP_PIN_MENU)==ZQP_PIN_CHOOSE);display();
    assert(screen.pinned_occupied[0]&&!screen.pinned_ids[0]&&screen.pin_overwrite);
    confirm_pin();assert(event(ZQP_BACK)==ZQP_PIN_CHOOSE);
    assert(event(ZQP_BACK)==ZQP_VIEW&&bankdb.writes==0&&bankdb.data.bank[0].occupied);
    bankdb.read_fail=1;
    assert(event(ZQP_PIN_MENU)==ZQP_PIN_NOT_SAVED&&bankdb.writes==0);
    bankdb.read_fail=0;
    assert(event(ZQP_PIN_MENU)==ZQP_PIN_CHOOSE);confirm_pin();
    bankdb.read_fail=1;
    assert(event(ZQP_OK_KEY)==ZQP_PIN_NOT_SAVED&&bankdb.writes==0);
    bankdb.read_fail=0;confirm_pin();
    bankdb.race=1;
    assert(event(ZQP_OK_KEY)==ZQP_PIN_STALE&&bankdb.writes==1);
    display();assert(screen.pin_stage==1&&screen.pinned_occupied[2]);
    confirm_pin();bankdb.post_read_fail=1;
    assert(event(ZQP_OK_KEY)==ZQP_PIN_UNCERTAIN&&bankdb.writes==2);
    assert(event(ZQP_PIN_MENU)==ZQP_PIN_UNCERTAIN&&bankdb.writes==2);
    assert(event(ZQP_OK_KEY)==ZQP_APPLY_OK); /* saving is optional */
    assert(camera.writes==1&&card.writes==0);
    groups++;
}
static void compact_faults(const char *full_fixture,const char *sparse_fixture) {
    compact_mode=1;
    baseline();source(0,full_fixture);card.n[1]=0;
    card.nested=1;assert(open_picker()==ZQP_VIEW);display();card.nested=0;
    assert(screen.count==255&&card.max_read==ZQ_RECORD);
    assert(event(ZQP_LAST)==ZQP_VIEW);display();assert(screen.selected_id==255);
    card.revoked=1;assert(event(ZQP_OK_KEY)==ZQP_STORAGE_ERROR);
    display();assert(!screen.opened&&!screen.rows&&camera.writes==0);
    card.revoked=0;assert(open_picker()==ZQP_VIEW);
    card.short_read=1;display();assert(!screen.opened&&!screen.rows&&screen.outcome==ZQP_STORAGE_ERROR);
    assert(event(ZQP_OK_KEY)==ZQP_CLOSED&&camera.writes==0);
    card.short_read=0;groups++;
    assert(open_picker()==ZQP_VIEW);
    uint8_t *r=card.bytes[0]+ZQ_HEADER+((size_t)compact.index[1]-1u)*ZQ_RECORD;
    uint8_t old=r[1];r[1]=1;
    assert(zq_seal(card.bytes[0],card.n[0],compact.generation)==ZQ_OK);
    assert(event(ZQP_OK_KEY)==ZQP_STORAGE_ERROR&&camera.writes==0);
    r[1]=old;assert(zq_seal(card.bytes[0],card.n[0],compact.generation)==ZQ_OK);
    assert(open_picker()==ZQP_VIEW);assert(event(ZQP_OK_KEY)==ZQP_APPLY_OK);
#ifdef ZQP_COMPACT_DIRECT
    assert(!zqp_bind_favorites(&picker,&banks));
    assert(event(ZQP_PIN_MENU)==ZQP_PIN_UNAVAILABLE&&bankdb.writes==0);
    card.revoked=1;assert(event(ZQP_OK_KEY)==ZQP_STORAGE_ERROR);
    assert(camera.writes==1&&card.writes==0);card.revoked=0;groups++;
#else
    memset(&bankdb,0,sizeof bankdb);assert(zqp_bind_favorites(&picker,&banks));
    assert(event(ZQP_PIN_MENU)==ZQP_PIN_CHOOSE);confirm_pin();
    card.revoked=1;assert(event(ZQP_OK_KEY)==ZQP_STORAGE_ERROR&&bankdb.writes==0);
    assert(camera.writes==1&&card.writes==0);card.revoked=0;groups++;
#endif
    baseline();source(0,sparse_fixture);source(1,sparse_fixture);
    assert(open_picker()==ZQP_VIEW&&compact.slot==0);
    assert(zq_seal(card.bytes[1],card.n[1],compact.generation+1)==ZQ_OK);
    assert(open_picker()==ZQP_VIEW&&compact.slot==1);
    card.bytes[1][12]^=1;assert(open_picker()==ZQP_VIEW&&compact.slot==0);
    card.bytes[1][12]^=1;card.short_read=1;
    assert(open_picker()==ZQP_STORAGE_ERROR&&picker.store_status==ZQ_IO);
    card.short_read=0;groups++;
    printf("MEMORY workspace=%zu compact=%zu picker=%zu screen=%zu max_read=%zu\n",
           sizeof workspace,sizeof compact,sizeof picker,sizeof screen,card.max_read);
    assert(sizeof compact<2048 && sizeof compact+sizeof picker+sizeof screen<4096);
}
/* Actual temporary fixture files, never the user's SD. The test runner
 * owns the files and promises no writers, so this is a host-only lease. */
typedef struct { FILE *slot[2]; size_t size[2],max_read; unsigned reads; } fixture_files;
static int file_check(void *ctx){
    fixture_files *f=ctx;
    return !f->slot[0]||!f->slot[1]?-1:0;
}
static int fixture_size(void *ctx,unsigned slot,size_t *n){
    fixture_files *f=ctx;if(slot>1||!f->slot[slot])return -1;
    *n=f->size[slot];return 0;
}
static int fixture_read(void *ctx,unsigned slot,size_t offset,uint8_t *out,size_t n){
    fixture_files *f=ctx;
    if(slot>1||offset>f->size[slot]||n>f->size[slot]-offset||n>ZQ_RECORD)return -1;
    f->reads++;if(n>f->max_read)f->max_read=n;
    if(fseek(f->slot[slot],(long)offset,SEEK_SET)!=0)return -1;
    return fread(out,1,n,f->slot[slot])==n&&!ferror(f->slot[slot])?0:-1;
}
static void fixture_file_tests(const char *first,const char *second){
    baseline();fixture_files ff={0};
    ff.slot[0]=fopen(first,"rb");ff.slot[1]=fopen(second,"rb");
    for(unsigned i=0;i<2;i++){
        assert(ff.slot[i]&&fseek(ff.slot[i],0,SEEK_END)==0);
        long size=ftell(ff.slot[i]);assert(size>=0);ff.size[i]=(size_t)size;
    }
    const zq_read_view fs={&ff,file_check,fixture_size,fixture_read};
    assert(zqp_open_compact(&picker,&fs,&compact)==ZQP_STORAGE_ERROR);
    assert(picker.store_status==ZQ_CONFLICT); /* packer gives both generation 1 */
    assert(fclose(ff.slot[1])==0);ff.slot[1]=fopen(first,"rb");assert(ff.slot[1]);
    ff.size[1]=ff.size[0];
    assert(zqp_open_compact(&picker,&fs,&compact)==ZQP_VIEW);
    display();assert(screen.count==255&&screen.selected_id==1);
    assert(event(ZQP_LAST)==ZQP_VIEW);display();assert(screen.selected_id==255);
    assert(event(ZQP_OK_KEY)==ZQP_APPLY_OK);display();assert(screen.active_id==255);
    assert(event(ZQP_BACK)==ZQP_CLOSED);
    assert(camera.writes==1&&card.writes==0&&ff.max_read==ZQ_RECORD);
    assert(fclose(ff.slot[0])==0&&fclose(ff.slot[1])==0);
    printf("FILE_BACKED_PASS calls=%u max_read=%zu no fixture writes\n",ff.reads,ff.max_read);
    groups++;
}
static int shooting_event(enum zqp_event e,int repeat,const zq_color_adapter *a) {
    return zqp_shooting_event_handle(&picker,e,repeat,a);
}
static void shooting_exit_tests(const char *full_fixture,const char *sparse_fixture) {
    baseline();source(0,full_fixture);card.n[1]=0;
    memset(&bankdb,0,sizeof bankdb);assert(zqp_bind_favorites(&picker,&banks));
    bankdb.data.bank[0].occupied=1;
    memcpy(bankdb.data.bank[0].fields,camera.live.fields,ZQ_ACTIVE_FIELDS);
    const zqp_favorites before=bankdb.data;
    assert(open_picker()==ZQP_VIEW);
    assert(shooting_event(ZQP_LAST,0,&adapter)==ZQP_VIEW);
    assert(shooting_event(ZQP_OK_KEY,1,&adapter)==ZQP_VIEW&&camera.writes==0);
    assert(shooting_event(ZQP_OK_KEY,0,&adapter)==ZQP_APPLY_OK);
    display();
    assert(!screen.opened&&!screen.rows&&screen.active_id==255&&screen.outcome==ZQP_APPLY_OK);
    assert(!picker.store&&!picker.compact&&camera.writes==1&&bankdb.writes==0&&card.writes==0);
    assert(!memcmp(&before,&bankdb.data,sizeof before));
    int reads=card.reads;
    assert(shooting_event(ZQP_OK_KEY,1,&adapter)==ZQP_APPLY_OK&&card.reads==reads&&camera.writes==1);
    assert(open_picker()==ZQP_VIEW);display();assert(screen.selected_id==255);
    assert(shooting_event(ZQP_OK_KEY,0,&adapter)==ZQP_ALREADY);
    display();assert(!screen.opened&&screen.active_id==255&&camera.writes==1);
    groups++;
    baseline();source(0,sparse_fixture);card.n[1]=0;
    memset(&bankdb,0,sizeof bankdb);assert(zqp_bind_favorites(&picker,&banks));
    assert(open_picker()==ZQP_VIEW);
    assert(shooting_event(ZQP_LAST,0,&adapter)==ZQP_VIEW);
    assert(shooting_event(ZQP_PIN_MENU,0,&adapter)==ZQP_PIN_CHOOSE);
    assert(shooting_event(ZQP_LAST,0,&adapter)==ZQP_PIN_CHOOSE);
    assert(shooting_event(ZQP_OK_KEY,0,&adapter)==ZQP_PIN_CONFIRM);
    assert(shooting_event(ZQP_OK_KEY,1,&adapter)==ZQP_PIN_CONFIRM&&bankdb.writes==0);
    assert(shooting_event(ZQP_BACK,0,&adapter)==ZQP_PIN_CHOOSE);
    assert(shooting_event(ZQP_OK_KEY,0,&adapter)==ZQP_PIN_CONFIRM);
    assert(shooting_event(ZQP_OK_KEY,0,&adapter)==ZQP_PIN_SAVED);
    display();assert(screen.opened&&!screen.pin_stage&&!screen.active_id);
    assert(bankdb.data.bank[6].id==255&&bankdb.writes==1&&camera.writes==0);
    assert(shooting_event(ZQP_BACK,0,&adapter)==ZQP_CLOSED&&camera.writes==0);
    groups++;
    baseline();source(0,sparse_fixture);card.n[1]=0;
    assert(open_picker()==ZQP_VIEW);
    assert(shooting_event(ZQP_PIN_MENU,0,&adapter)==ZQP_PIN_UNAVAILABLE);
    assert(shooting_event(ZQP_OK_KEY,0,0)==ZQP_BACKEND_MISSING&&camera.writes==0);
    display();assert(screen.opened&&!screen.active_id);
    camera.fail_one=1;
    assert(shooting_event(ZQP_OK_KEY,0,&adapter)==ZQP_ROLLED_BACK);
    display();assert(screen.opened&&!screen.active_id);
    camera.fail_all=1;
    /* A change to a distinct film ensures partial-write failure is uncertain. */
    assert(shooting_event(ZQP_LAST,0,&adapter)==ZQP_VIEW);
    assert(shooting_event(ZQP_OK_KEY,0,&adapter)==ZQP_UNCERTAIN);
    display();assert(screen.opened&&!screen.active_id&&picker.uncertain);
    assert(shooting_event(ZQP_OK_KEY,0,&adapter)==ZQP_LOCKED);
    assert(shooting_event(ZQP_BACK,0,&adapter)==ZQP_CLOSED);
    assert(open_picker()==ZQP_LOCKED);
    groups++;
}
static int interactive(const char *fixture) {
    baseline();source(0,fixture);compact_mode=1;
    memset(&bankdb,0,sizeof bankdb);assert(zqp_bind_favorites(&picker,&banks));
    puts("FujiOS host simulation, no connected hardware.");
    puts("U/D move, P/N page, H/E first/last, O MENU/OK, B DISP/BACK, S save C1-C7, A reopen, Q quit.");
    assert(open_picker()==ZQP_VIEW);
    draw_test_view();
    char line[32];
    while(fgets(line,sizeof line,stdin)) {
        if(line[0]=='q'||line[0]=='Q')break;
        switch(line[0]){
            case 'u':case 'U':event(ZQP_UP);break;
            case 'd':case 'D':event(ZQP_DOWN);break;
            case 'p':case 'P':event(ZQP_PREV_PAGE);break;
            case 'n':case 'N':event(ZQP_NEXT_PAGE);break;
            case 'h':case 'H':event(ZQP_FIRST);break;
            case 'e':case 'E':event(ZQP_LAST);break;
            case 'o':case 'O':shooting_event(ZQP_OK_KEY,0,&adapter);break;
            case 'b':case 'B':event(ZQP_BACK);break;
            case 's':case 'S':event(ZQP_PIN_MENU);break;
            case 'a':case 'A':open_picker();break;
            default:continue;
        }
        display();
        if(screen.opened)draw_test_view();
        else if(screen.outcome==ZQP_APPLY_OK||screen.outcome==ZQP_ALREADY)
            printf("SHOOTING (host mock) | verified active #%u. A reopens the library.\n",(unsigned)screen.active_id);
        else puts("Closed. No automatic apply. A reopens the menu.");
    }
    return 0;
}
#ifdef ZQP_COMPACT_DIRECT
static void direct_shooting_tests(const char *fixture){
    baseline();source(0,fixture);card.n[1]=0;
    memset(&bankdb,0,sizeof bankdb);
    assert(!zqp_bind_favorites(&picker,&banks));
    assert(zqp_open(&picker,&store,&workspace)==ZQP_BACKEND_MISSING);
    assert(open_picker()==ZQP_VIEW);
    assert(shooting_event(ZQP_LAST,0,&adapter)==ZQP_VIEW);
    assert(shooting_event(ZQP_PIN_MENU,0,&adapter)==ZQP_PIN_UNAVAILABLE);
    assert(bankdb.writes==0&&camera.writes==0);
    assert(shooting_event(ZQP_OK_KEY,1,&adapter)==ZQP_PIN_UNAVAILABLE&&camera.writes==0);
    assert(shooting_event(ZQP_OK_KEY,0,&adapter)==ZQP_APPLY_OK);
    display();assert(!screen.opened&&!screen.rows&&screen.active_id==255);
    assert(camera.writes==1&&bankdb.writes==0&&card.writes==0);
    assert(shooting_event(ZQP_OK_KEY,1,&adapter)==ZQP_APPLY_OK&&camera.writes==1);
    assert(open_picker()==ZQP_VIEW);display();assert(screen.selected_id==255);
    assert(shooting_event(ZQP_OK_KEY,0,&adapter)==ZQP_ALREADY&&camera.writes==1);
    display();assert(!screen.opened);groups++;
}
#endif
int main(int argc,char **argv){
    if(argc==5 && !strcmp(argv[4],"--interactive"))return interactive(argv[1]);
    assert(argc==4);
#ifdef ZQP_COMPACT_DIRECT
    compact_mode=1;
    card.n[1]=0;source(0,argv[1]);full();
    source(0,argv[2]);sparse();failure();active_identity();storage(argv[3]);
    compact_faults(argv[1],argv[2]);fixture_file_tests(argv[1],argv[2]);
    direct_shooting_tests(argv[1]);
    assert(groups==13);
    printf("DIRECT_PROFILE_PASS %u groups; C1-C7 unavailable, no camera or SD access.\n",groups);
    return 0;
#endif
    for(compact_mode=0;compact_mode<=1;compact_mode++){
        card.n[1]=0;source(0,argv[1]);full();
        source(0,argv[2]);sparse();failure();active_identity();pin_tests();pin_fault_tests();
        storage(argv[3]);
    }
    compact_faults(argv[1],argv[2]);fixture_file_tests(argv[1],argv[2]);
    for(compact_mode=0;compact_mode<=1;compact_mode++)
        shooting_exit_tests(argv[1],argv[2]);
    assert(groups==36);
    printf("PICKER_PASS %u scenario groups. No real camera or SD access.\n",groups);
    return 0;
}
