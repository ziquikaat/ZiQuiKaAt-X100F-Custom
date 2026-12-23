"""Read-only stock picker-descriptor audit. No modification, runtime UI or refresh claim."""
import argparse, hashlib, json, struct
from pathlib import Path
from audit_recipes import read_stock
from arm_subset import CPU

def audit(b):
    def u32(p): return struct.unpack_from('<I', b, p)[0]
    def u16(p): return struct.unpack_from('<H', b, p)[0]
    def exact(p,v): assert u32(p)==v,(hex(p),hex(u32(p)),hex(v))
    directory=0xea2b04
    entries={}
    for i in range(134):
        p=directory+8*i
        key,ptr=b[p],u32(p+4)
        if ptr==0:
            assert key==255 and i==133
            break
        assert key not in entries and b[ptr]==key
        entries[key]=ptr
    assert len(entries)==133
    cpu=CPU(b)
    for k in range(256):
        result=cpu.run(0xbec034,[k],set())
        assert result==entries.get(k,0),(k,result)
        assert not cpu.writes
    # Native init counts linked descriptors (+0x0c), NOT selectable options.
    for p,v in [(0x136642c,0xebe21700),(0x1366430,0xe5840000),
                (0x136643c,0xe590c00c),(0x1366450,0xe59cc00c),
                (0x136646c,0xe58427fc),
                (0xb51574,0xe5943010),(0xb51578,0xe0830182),
                (0xb5157c,0xe1d410b2),(0xb51580,0xe7932182),
                (0xb51588,0xe5900004),(0xb51768,0xe372010a),
                (0xb51784,0xe2833008),(0xb51798,0xe5932008),
                (0xb5179c,0xe372010a),(0xb51930,0xe7911180),
                (0xb51934,0xe584100c),(0xb5193c,0xe5923010),
                (0xb51940,0xe7933181),(0xb51944,0xe5843010),
                (0x1366e2c,0xe5913010),(0x1366e30,0xe0833180),
                (0x1366e34,0xe5933004),(0x1366e78,0xe5933004),
                (0x1366e7c,0xe58c3000)]:
        exact(p,v)
    result={}
    for k,desc,prop,rows,expected in [
        (12,0xe8ebfc,0x1e2,0xe83a08,[0,1,2,3]),
        (13,0xe85e94,0x1d6,0xe7e9d8,[0,3,1,14,13,12,15,7,5])]:
        assert entries[k]==desc and u16(desc+2)==prop and u32(desc+16)==rows
        assert u32(desc+12)==0
        items=[]
        for i,v in enumerate(expected):
            a=rows+8*i
            assert u32(a)==v
            items.append({'index':i,'value':v,'child_descriptor':hex(u32(a+4))})
        assert u32(rows+8*len(expected))==0x7ffffffe
        result[hex(k)]={'descriptor':hex(desc),'property':hex(prop),'parent_or_previous':hex(u32(desc+12)),
                        'option_table':hex(rows),'items':items,'sentinel':hex(rows+8*len(expected)),
                        'auxiliary_pointer_0x14':hex(u32(desc+20))}
    assert u32(0xe7ea0c)==0xe915a0 and u32(0xe7ea14)==0xe84b88
    assert u32(0xe915ac)==0xe85e94 and u32(0xe84b94)==0xe85e94
    return {'stock_sha':hashlib.sha256(b).hexdigest(),
            'actual_leaf_lookup_A32':'256/256', 'directory_records':133,'directory_end':hex(directory+133*8),
            'menus':result,'linked_descriptor_count_is_NOT_option_count':True,
            'scope':'descriptor lookup and instruction/data checks only',
            'renderer_label_contract':'UNKNOWN','50_native_rows':'NOT_EXECUTED',
            'OK_BACK_and_refresh':'UNKNOWN','hardware':'NOT_RUN'}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--image',required=True,type=Path)
    print(json.dumps(audit(read_stock(p.parse_args().image)),indent=2))
