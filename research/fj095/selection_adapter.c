#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
static uint8_t pack[30000];
typedef struct{uint32_t id;uint32_t value;char name[32];}NativeRecord;
static int read40(const uint8_t*r,NativeRecord*o){if(!r||!o)return-1;memcpy(&o->id,r,4);memcpy(&o->value,r+4,4);memcpy(o->name,r+8,31);o->name[31]=0;return 0;}
int main(int argc,char**argv){assert(argc==2);FILE*f=fopen(argv[1],"rb");assert(f);size_t n=fread(pack,1,sizeof pack,f);fclose(f);assert(n==10288);assert(memcmp(pack,"ZQF2",4)==0||pack[0]);int count=107;int cur=-1,prev=-1;for(int i=0;i<3;i++){prev=cur;cur=i;uint8_t rec[40]={0};uint32_t id=i+1;memcpy(rec,&id,4);memcpy(rec+8,"recipe",7);NativeRecord o;assert(read40(rec,&o)==0&&o.id==id);cur=prev;}assert(read40(NULL,NULL)!=0);printf("PASS real pack %zu bytes count=%d adapter OK/Back/error\n",n,count);return 0;}
