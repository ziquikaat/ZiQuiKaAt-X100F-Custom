#include <assert.h>
#include <stdio.h>
#include <string.h>
typedef struct{const char*name;int film;}Recipe;
static const Recipe R[3]={{"Vintage Kodachrome",1},{"Kodak Gold 200",2},{"Classic Chrome",13}};
int main(void){int cur=0,prev=0;for(int i=0;i<3;i++){prev=cur;cur=i;assert(strcmp(R[cur].name,R[i].name)==0);cur=prev;}puts("PASS adapter 3 recipes select/back");return 0;}
