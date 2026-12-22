/* Offline-tested pure value projection, NOT a live camera hook.
 * Caller must independently qualify state ownership, synchronization,
 * invocation context and whole-refresh publication/persistence.
 * Does not write settings, invoke firmware, or hold global recipe state.
 */
#include "x100f_recipe_projection.h"
typedef struct { uint32_t site; uint16_t property; } zqn_site;
static const zqn_site sites[]={
 {0xc154b4,0x1d6},{0xc1513c,0x1ae},{0xc19304,0x1e2},{0xc0c2dc,0x2a},
 {0xc15a48,0x1ef},{0xc15ae0,0x1f0},{0xc1561c,0x1ed},{0xc153d4,0x1ee},
 {0xc159b0,0x1b0},{0xc0bc18,0x1af},
 {0xc19a68,0x1f3},{0xc19c98,0x200},{0xc19a90,0x1f8},{0xc19cc0,0x205},
 {0xc19ba8,0x1f7},{0xc19dd8,0x204},{0xc19ab8,0x1f9},{0xc19ce8,0x206},
 {0xc19b08,0x1fb},{0xc19d38,0x208},{0xc19b30,0x1fc},{0xc19d60,0x209},
 {0xc19b80,0x1fe},{0xc19db0,0x20b},{0xc19b58,0x1fd},{0xc19d88,0x20a},
 {0xc19ae0,0x1fa},{0xc19d10,0x207}
};
/* The return value is a candidate effective getter byte, not an apply result.
 * mode=0x24, override=0 are deliberately the only admitted paper contexts.
 * Slot is separately checked even though audited getter resolves to slot7.
 * Input record is validated via the existing public projection; no mutation.
 */
uint32_t zqn_effective(const uint8_t *record, uint32_t enabled, uint32_t mode,
                       uint32_t override, uint32_t site, uint32_t property,
                       uint32_t bank, uint32_t slot, uint32_t stock) {
    if(!record||enabled!=1||mode!=0x24||override||bank||slot!=7||stock>255)
        return stock;
    unsigned valid=0;
    for(unsigned i=0;i<sizeof sites/sizeof sites[0];i++)
        if(sites[i].site==site && sites[i].property==property){valid=1;break;}
    if(!valid)return stock;
    zqx100f_intent intent;
    if(zqx100f_project_record(record,&intent))return stock;
    for(unsigned i=0;i<intent.count;i++)
        if(intent.value[i].property==property)return intent.value[i].storage;
    return stock;
}
