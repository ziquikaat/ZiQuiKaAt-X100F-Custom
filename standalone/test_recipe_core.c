#include "recipe_core.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
static zq_workspace w;
static uint8_t p[ZQ_CAP], before[ZQ_CAP];
typedef struct {uint8_t slot[2][ZQ_CAP];size_t n[2];int present[2];int cut,read_fail,corrupt;} mock;
static mock m, base;
static int read_slot(void *ctx,unsigned slot,uint8_t *p,size_t cap,size_t *n){
    mock *m=ctx;if(m->read_fail)return -1;if(!m->present[slot])return 1;
    assert(m->n[slot]<=cap);*n=m->n[slot];memcpy(p,m->slot[slot],*n);return 0;
}
static int replace(void *ctx,unsigned slot,const uint8_t *p,size_t n){
    mock *m=ctx;m->present[slot]=1;
    m->n[slot]=(m->cut>=0&&(size_t)m->cut<n)?(size_t)m->cut:n;
    memcpy(m->slot[slot],p,m->n[slot]);
    if(m->corrupt&&m->n[slot])m->slot[slot][m->n[slot]-1]^=1;
    return m->cut>=0?-1:0;
}
static zq_storage s={&m,read_slot,replace};
static size_t make(unsigned count,unsigned active){
    size_t n=ZQ_HEADER+count*ZQ_RECORD;memset(p,0,n);memcpy(p,"ZQF1",4);
    p[8]=(uint8_t)count;p[10]=(uint8_t)active;
    for(unsigned i=0;i<count;i++){
        uint8_t *r=p+ZQ_HEADER+i*ZQ_RECORD;r[0]=(uint8_t)(i+1);
        r[5]=r[6]=r[7]=r[8]=r[9]=8;r[10]=(uint8_t)(2+i%13);r[11]=8;
        r[14]=1;r[15]='A';
    }
    assert(zq_seal(p,n,1)==ZQ_OK);return n;
}
int main(int argc,char **argv){
    size_t n=make(255,255);assert(n==24496);
    assert(zq_validate(p,n)==ZQ_OK);
    for(unsigned i=1;i<=255;i++)assert(zq_find(p,n,(uint8_t)i)[0]==i);
    assert(zq_find(p,n,1)[10]!=zq_find(p,n,2)[10]);
    m.cut=-1;assert(zq_load(&s,&w)==ZQ_EMPTY);
    assert(zq_commit(&s,&w,p,n)==ZQ_OK&&w.slot==0&&zq_generation(w.current)==1);
    assert(zq_commit(&s,&w,p,n)==ZQ_OK&&w.slot==1&&zq_generation(w.current)==2);
    for(unsigned i=0;i<50;i++){assert(zq_load(&s,&w)==ZQ_OK);assert(w.current[10]==255);}
    m.slot[1][n-1]^=1;
    assert(zq_load(&s,&w)==ZQ_OK&&w.slot==0&&zq_generation(w.current)==1);
    m.read_fail=1;assert(zq_load(&s,&w)==ZQ_IO&&!w.valid);m.read_fail=0;
    memset(&m,0,sizeof(m));m.cut=-1;
    n=make(2,1);assert(zq_commit(&s,&w,p,n)==ZQ_OK);assert(zq_commit(&s,&w,p,n)==ZQ_OK);
    base=m;memcpy(before,w.current,n);
    unsigned cuts=0;
    for(size_t cut=0;cut<n;cut++){
        m=base;m.cut=(int)cut;p[10]=2;
        assert(zq_commit(&s,&w,p,n)==ZQ_UNCERTAIN&&!w.valid);
        assert(zq_load(&s,&w)==ZQ_OK&&w.length==n&&!memcmp(w.current,before,n));
        cuts++;
    }
    m=base;m.cut=(int)n;p[10]=2;
    assert(zq_commit(&s,&w,p,n)==ZQ_UNCERTAIN);
    assert(zq_load(&s,&w)==ZQ_OK&&w.current[10]==2&&zq_generation(w.current)==3);
    m=base;m.corrupt=1;p[10]=2;
    assert(zq_commit(&s,&w,p,n)==ZQ_UNCERTAIN);
    assert(zq_load(&s,&w)==ZQ_OK&&w.current[10]==1);
    m=base;m.slot[0][3]='2';assert(zq_load(&s,&w)==ZQ_INCOMPATIBLE);
    m=base;memcpy(m.slot[0],m.slot[1],n);m.slot[0][10]=2;
    assert(zq_seal(m.slot[0],n,2)==ZQ_OK);assert(zq_load(&s,&w)==ZQ_CONFLICT);
    n=make(2,1);p[ZQ_HEADER+ZQ_RECORD]=1;assert(zq_seal(p,n,1)==ZQ_INVALID);
    n=make(2,1);p[10]=3;assert(zq_seal(p,n,1)==ZQ_INVALID);
    n=make(2,1);p[ZQ_HEADER+10]=15;assert(zq_seal(p,n,1)==ZQ_INVALID);
    n=make(2,1);p[ZQ_HEADER+1]=6;assert(zq_seal(p,n,1)==ZQ_INVALID);
    n=make(2,1);p[ZQ_HEADER+15]=0x80;assert(zq_seal(p,n,1)==ZQ_INVALID);
    n=make(2,1);p[ZQ_HEADER+2]=8;assert(zq_seal(p,n,1)==ZQ_INVALID);
    n=make(2,1);p[n-1]^=1;assert(zq_validate(p,n)==ZQ_INVALID);
    if(argc==2){
        FILE *f=fopen(argv[1],"rb");assert(f);
        size_t len=fread(p,1,ZQ_CAP,f);assert(fgetc(f)==EOF&&!ferror(f));fclose(f);
        assert(zq_validate(p,len)==ZQ_OK);
        printf("Python binary interoperability PASS (%zu bytes)\n",len);
    }
    printf("PASS: 255 recipes, independent WB, 50 reopens, %u torn writes, final-commit ambiguity, corruption fallback, validation and conflict gates\n",cuts);
    return 0;
}
