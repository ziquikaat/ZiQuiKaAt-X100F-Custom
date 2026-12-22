#include "native_session_bridge.h"
#include <string.h>
extern uint32_t zqn_effective(const uint8_t *,uint32_t,uint32_t,uint32_t,
  uint32_t,uint32_t,uint32_t,uint32_t,uint32_t);
int zqn_prepare(zqo_session *session,zqn_snapshot *out){
    if(!out)return ZQO_BAD_EVENT;
    memset(out,0,sizeof *out);
    zqx100f_intent expected,checked;uint8_t id=0;
    int rc=zqo_intent(session,&expected,&id);
    if(rc!=ZQO_STAGED && rc!=ZQO_SELECTED)return rc;
    const uint8_t *r=rc==ZQO_STAGED?session->candidate:session->selected_record;
    if(!id||r[0]!=id||zqx100f_project_record(r,&checked)!=0||
       memcmp(&checked,&expected,sizeof checked)!=0)return ZQO_MEDIA;
    memcpy(out->record,r,ZQ_RECORD);out->enabled=1;out->id=id;
    return rc;
}
uint32_t zqn_snapshot_effective(const zqn_snapshot *s,uint32_t mode,
  uint32_t override,uint32_t site,uint32_t property,uint32_t bank,
  uint32_t slot,uint32_t stock){
    if(!s||s->enabled!=1||s->id!=s->record[0]||!s->id)return stock;
    return zqn_effective(s->record,1,mode,override,site,property,bank,slot,stock);
}
