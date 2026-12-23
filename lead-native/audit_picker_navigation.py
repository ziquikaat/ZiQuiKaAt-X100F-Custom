"""Execute stock A32 menu count/navigation helpers. No firmware artifact or device execution."""
import argparse, hashlib, json, struct
from pathlib import Path
from arm_subset import CPU
from audit_recipes import read_stock

BASE=0x1114ec0
ALLOWED={(BASE+8,4),(BASE+12,4),(BASE+16,4)}
def make(b):
    c=CPU(b)
    c.code += [(0x136557c,0x13659ac),(0x13637a0,0x1363a94)]
    c.rom += [(0xe60000,0xea3000)]
    c.pages += [(0x1114000,0x1117000),(0x31000000,0x31001000)]
    return c
def count(c):
    return [c.run(0x1365648,[op],set()) for op in (0x43,0x44,0x45)]
def run(b,desc,values,status,synthetic=False,wrap=True):
    c=make(b);n=len(values)
    if synthetic:
        # The following addresses are private emulator fixture pages, NOT candidate camera RAM.
        row=0x31000100
        for a,v in [(desc+0x10,row),(desc+8,0 if wrap else 1)]:
            c.seed(a,v,4)
        for i,v in enumerate(values):
            c.seed(row+8*i,v,4);c.seed(row+8*i+4,0,4)
        c.seed(row+8*n,0x7ffffffe,4);c.seed(row+8*n+4,0,4)
    else:
        row=struct.unpack_from('<I',b,desc+0x10)[0]
        assert [struct.unpack_from('<I',b,row+8*i)[0] for i in range(n)]==values
        assert b[desc+8]==0
    c.seed(BASE,desc,4);c.seed(BASE+8,0,4)
    c.seed(BASE+12,0,4);c.seed(BASE+16,0,4)
    for i,flag in enumerate(status):c.seed(BASE+0x20+i,flag)
    expected=[n,n-status.count(3),n-status.count(3)-status.count(2)]
    actual=count(c);assert actual==expected,(actual,expected)
    c.seed(BASE+0x18,n,4)
    selectable=[i for i,s in enumerate(status) if s<=1]
    assert selectable and selectable[0]==0
    visits={}
    for op,direction in [(0x1d,1),(0x1e,-1)]:
        c.seed(BASE+8,0,4)
        idx=0
        seen=[]
        for _ in range(len(selectable)+1):
            old=selectable[idx];new=idx+direction
            if not wrap and (new<0 or new>=len(selectable)):
                assert c.run(0x13658a8,[op],ALLOWED)==0
                assert not c.writes and c.read(BASE+8,4)==old
                if new<0:break
                continue
            idx=new%len(selectable)
            assert c.run(0x13658a8,[op],ALLOWED)==1
            selected=selectable[idx]
            assert c.read(BASE+8,4)==selected
            assert c.read(BASE+12,4)==selected-status[:selected].count(3)
            assert c.read(BASE+16,4)==actual[1]
            assert all((a,w) in ALLOWED for a,w,_ in c.writes)
            seen.append(selected)
        visits[hex(op)]=seen
    return {'counts_43_44_45':actual,'row_count':n,'selectable_indices':selectable,
            'wrap':wrap,'visits':visits,'stock_descriptor':not synthetic,'status_bytes_fixture':True}
def resource_lookup(b):
    c=make(b)
    found={}
    for kind,prop,values,table in [
        (0xc,0x1e2,[0,1,2,3],0xe6d278),
        (0xd,0x1d6,[0,3,1,14,13,12,15,7,5],0xe67b44)]:
        items=[]
        for i,v in enumerate(values):
            words=[c.run(0x13637a0,[kind,prop,v,j],set()) for j in range(12)]
            assert words==list(struct.unpack_from('<12I',b,table+48*i))
            assert not c.writes
            items.append({'value':v,'words':[hex(w) for w in words]})
        found[hex(kind)]=items
    # First resource query matches the actual A32 lookup, not just guessed row IDs.
    # These caller edges are static: no renderer executed in this audit.
    def bl(p,t):
        from arm_subset import sx
        w=struct.unpack_from('<I',b,p)[0]
        assert w&0xff000000==0xeb000000 and p+8+4*sx(w&0xffffff,24)==t
    for site in (0x2318940,0x2318958,0x2318970):bl(site,0x13637a0)
    for site in (0x2318a3c,0x2318ad8):bl(site,0x22fabf4)
    bl(0x22fac08,0x25dadf8);bl(0x25dae50,0x25d51b0)
    for site,word in [(0x231893c,0xe3a03000),(0x2318954,0xe3a03002),
                      (0x231896c,0xe3a03003),(0x1363878,0xe5923014),
                      (0x1363884,0xe0811081),(0x1363888,0xe0830201),
                      (0x13638a0,0xe3530030),(0x1363a80,0xe5130030),
                      (0x1364444,0xe59a3000),(0x1364488,0xe2455030)]:
        assert struct.unpack_from('<I',b,site)[0]==word
    return {'actual_resource_lookup_A32':'156/156','record_stride_bytes':48,
            'fields_per_record':12,'stock_records':found,
            'consumer_static_sites':['0x2318940','0x2318958','0x2318970'],
            'resource_metadata_path':['0x22fabf4','0x25dadf8','0x25d51b0'],
            'resource_id_upper_comparison':'0xaf7',
            'resource_metadata_runtime_context':'UNKNOWN',
            'localized_text_or_bitmap_semantics':'UNKNOWN'}

def audit(b):
    # Exact code checkpoints, including boundary flags and status test.
    for p,w in [(0x13655b0,0xe794c003),(0x13655b4,0xe37c010a),
                (0x13655c0,0xe59cc004),(0x13655c8,0x1a000008),
                (0x1365624,0xe2833008),(0x13658bc,0xe592c018),
                (0x13658e8,0xe350001e),(0x13658f8,0xe5d53008),
                (0x136591c,0xe5d53008),(0x1365938,0xe5d11020),
                (0x136593c,0xe3510001),(0x136597c,0xe5843008),
                (0x1365994,0xe584000c),(0x13659a0,0xe5840010)]:
        assert struct.unpack_from('<I',b,p)[0]==w,hex(p)
    flags=[0]*50
    for i,v in {1:2,2:3,3:1,49:3}.items():flags[i]=v
    return {'stock_sha':hashlib.sha256(b).hexdigest(),
        'stock_DR':run(b,0xe8ebfc,[0,1,2,3],[0]*4),
        'stock_Film':run(b,0xe85e94,[0,3,1,14,13,12,15,7,5],[0]*9),
        'fixture_50':run(b,0x31000000,list(range(1,51)),[0]*50,True),
        'fixture_50_status':run(b,0x31000000,list(range(1,51)),flags,True),
        'fixture_50_clamp':run(b,0x31000000,list(range(1,51)),[0]*50,True,False),
        'resource_lookup':resource_lookup(b),
        'native_full_menu_renderer':'NOT_EXECUTED','actual_recipe_names':'NOT_TESTED',
        'stock_OK_BACK_event_identity':'UNKNOWN','refresh':'NOT_EXECUTED','camera':'NOT_RUN'}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--image',required=True,type=Path)
    print(json.dumps(audit(read_stock(p.parse_args().image)),indent=2))
