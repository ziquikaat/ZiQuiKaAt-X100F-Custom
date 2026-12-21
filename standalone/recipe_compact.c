#include "recipe_compact.h"

static uint32_t get32(const uint8_t *p) {
    return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);
}
static uint32_t update(uint32_t c,const uint8_t *p,size_t n) {
    for(size_t i=0;i<n;i++) {
        c^=p[i];
        for(unsigned j=0;j<8;j++)c=(c>>1)^((c&1)?UINT32_C(0xedb88320):0);
    }
    return c;
}
static int same(const uint8_t *a,const uint8_t *b,size_t n) {
    for(size_t i=0;i<n;i++)if(a[i]!=b[i])return 0;
    return 1;
}
static int read_exact(const zq_read_view *s,unsigned slot,size_t off,uint8_t *b,size_t n) {
    return s->check(s->context)==0 && s->read(s->context,slot,off,b,n)==0 &&
           s->check(s->context)==0;
}
/* Bounded summary of a fully validated slot. This avoids retaining a second
 * 1300-byte catalog on the stack: slot 0 is scanned into the caller catalog,
 * slot 1 is summary-scanned, and slot 1 is rescanned into the caller catalog
 * only when it is the chosen slot. The rescan must reproduce this summary. */
typedef struct {
    uint32_t generation,crc;
    size_t size;
    unsigned count;
    uint8_t desired;
} zq_summary;
/* out==NULL selects summary-only validation (duplicate detection uses a
 * 256-bit seen set). When expect!=NULL, identity must match the earlier
 * summary exactly; a changed snapshot is rejected, never substituted. */
static int scan(zq_compact *out,zq_summary *summary,const zq_read_view *s,
                unsigned slot,const zq_summary *expect) {
    if(out){const zq_compact empty={0};*out=empty;}
    size_t n=0;
    if(s->check(s->context)!=0)return ZQ_IO;
    int r=s->size(s->context,slot,&n);
    if(s->check(s->context)!=0)return ZQ_IO;
    if(r==1)return ZQ_EMPTY;
    if(r!=0)return ZQ_IO;
    if(n<ZQ_HEADER||n>ZQ_CAP)return ZQ_INVALID;
    uint8_t h[ZQ_HEADER],b[ZQ_RECORD];
    if(!read_exact(s,slot,0,h,sizeof h))return ZQ_IO;
    if(h[0]=='Z'&&h[1]=='Q'&&h[2]=='F'&&h[3]!=ZQ_VERSION_CHAR)return ZQ_INCOMPATIBLE;
    unsigned count=h[8]|((unsigned)h[9]<<8);
    if(!same(h,(const uint8_t *)ZQ_MAGIC,4)||h[11]||!get32(h+4)||count>ZQ_LIMIT||
       n!=ZQ_HEADER+(size_t)count*ZQ_RECORD)return ZQ_INVALID;
    if(expect&&(n!=expect->size||count!=expect->count||h[10]!=expect->desired||
                get32(h+4)!=expect->generation||get32(h+12)!=expect->crc))
        return ZQ_INVALID;
    uint32_t seen[8]={0};
    uint32_t crc=update(UINT32_MAX,h,12);
    for(unsigned i=0;i<count;i++) {
        if(!read_exact(s,slot,ZQ_HEADER+(size_t)i*ZQ_RECORD,b,sizeof b))return ZQ_IO;
        if(!zq_record_valid(b))return ZQ_INVALID;
        uint32_t bit=UINT32_C(1)<<(b[0]&31u);
        if(seen[b[0]>>5]&bit)return ZQ_INVALID;
        seen[b[0]>>5]|=bit;
        if(out) {
            out->index[b[0]]=(uint8_t)(i+1u);
            out->fingerprint[b[0]]=~update(UINT32_MAX,b,sizeof b);
        }
        crc=update(crc,b,sizeof b);
    }
    int desired_present=!h[10]||
        (seen[h[10]>>5]&(UINT32_C(1)<<(h[10]&31u)))!=0;
    if(!desired_present||~crc!=get32(h+12))return ZQ_INVALID;
    if(summary) {
        summary->generation=get32(h+4);summary->crc=get32(h+12);
        summary->size=n;summary->count=count;summary->desired=h[10];
    }
    if(out) {
        out->generation=get32(h+4);out->count=count;out->slot=slot;out->source=s;
        out->valid=1;
    }
    return ZQ_OK;
}
static int equal_files(const zq_read_view *s,size_t n) {
    uint8_t a[ZQ_RECORD],b[ZQ_RECORD];
    for(size_t pos=0;pos<n;) {
        size_t chunk=n-pos<sizeof a?n-pos:sizeof a;
        if(!read_exact(s,0,pos,a,chunk)||!read_exact(s,1,pos,b,chunk))return ZQ_IO;
        if(!same(a,b,chunk))return ZQ_CONFLICT;
        pos+=chunk;
    }
    return ZQ_OK;
}
int zq_compact_open(zq_compact *out,const zq_read_view *s) {
    if(!out)return ZQ_INVALID;
    const zq_compact empty={0};*out=empty;
    if(!s||!s->check||!s->size||!s->read)return ZQ_INVALID;
    zq_summary other={0};
    int x=scan(out,NULL,s,0,NULL),y=scan(NULL,&other,s,1,NULL),result=ZQ_OK;
    if(x==ZQ_IO||y==ZQ_IO)result=ZQ_IO;
    else if(x==ZQ_INCOMPATIBLE||y==ZQ_INCOMPATIBLE)result=ZQ_INCOMPATIBLE;
    else if(x==ZQ_EMPTY&&y==ZQ_EMPTY)result=ZQ_EMPTY;
    else if(x!=ZQ_OK&&y!=ZQ_OK)result=ZQ_INVALID;
    else if(x==ZQ_OK&&y==ZQ_OK&&out->generation==other.generation) {
        result=out->count!=other.count?ZQ_CONFLICT:
               equal_files(s,ZQ_HEADER+(size_t)out->count*ZQ_RECORD);
    }
    if(result!=ZQ_OK){*out=empty;return result;}
    if(x!=ZQ_OK||(y==ZQ_OK&&other.generation>out->generation)) {
        /* Chosen slot 1: rescan into the single caller catalog, requiring the
         * exact validated summary. Any change or lease loss rejects the open;
         * there is no fallback to the other snapshot. */
        result=scan(out,NULL,s,1,&other);
        if(result!=ZQ_OK){*out=empty;return result==ZQ_EMPTY?ZQ_IO:result;}
    }
    if(s->check(s->context)!=0){*out=empty;return ZQ_IO;}
    return ZQ_OK;
}
int zq_compact_record(const zq_compact *c,uint8_t id,uint8_t out[ZQ_RECORD]) {
    if(!c||!out||!c->valid||!id||!c->index[id])return ZQ_INVALID;
    const zq_read_view *s=c->source;
    uint8_t staged[ZQ_RECORD];
    if(!read_exact(s,c->slot,ZQ_HEADER+((size_t)c->index[id]-1u)*ZQ_RECORD,staged,ZQ_RECORD))return ZQ_IO;
    if(staged[0]!=id||!zq_record_valid(staged)||~update(UINT32_MAX,staged,ZQ_RECORD)!=c->fingerprint[id])
        return ZQ_INVALID;
    if(s->check(s->context)!=0)return ZQ_IO;
    for(unsigned i=0;i<ZQ_RECORD;i++)out[i]=staged[i];
    return ZQ_OK;
}
