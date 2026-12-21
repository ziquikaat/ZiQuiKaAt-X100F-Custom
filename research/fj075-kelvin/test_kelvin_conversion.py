import copy
# Abstract native rows: storage, unsupported, internal, kelvin.
ROWS=[[i,2147483646,30-i,k] for i,k in enumerate((10000,9100,8300,7700,7100,6700,6300,5900,5600,5300,5000,4800,4500,4300,4200,4000,3800,3700,3600,3400,3300,3200,3100,3000,2950,2850,2800,2700,2650,2550,2500))]
def conv(rows,v,src,dst):
    for i,row in enumerate(rows):
        cols=(i,)+tuple(row)
        if cols[src]==v:return cols[dst]
    return None
def variant(name):
    r=copy.deepcopy(ROWS)
    if name=='one':r[10][2]=0
    if name=='swap':r[10][2],r[30][2]=0,20
    return r
def test_stock():
    r=variant('stock');assert conv(r,10,1,3)==20 and conv(r,30,1,3)==0
def test_one_word_duplicate_reverse():
    r=variant('one');assert conv(r,10,1,3)==0 and conv(r,30,1,3)==0
    assert conv(r,0,3,1)==10 and conv(r,20,3,1) is None
    assert len({x[2] for x in r})==30
def test_swap_bijective():
    r=variant('swap');assert conv(r,10,1,3)==0 and conv(r,30,1,3)==20
    assert conv(r,0,3,1)==10 and conv(r,20,3,1)==30
    assert conv(r,0,3,4)==5000 and conv(r,20,3,4)==2500
    for col in (0,2,3):assert len({x[col] for x in r})==31

UNSUPPORTED=2147483646
def convert_ref(rows,v,src,dst):
    if not 0<=src<=4 or not 0<=dst<=4:return 0,1
    for i,row in enumerate(rows):
        cols=(i,)+tuple(row)
        if cols[src]==v:
            return (0,1) if cols[dst]==UNSUPPORTED else (cols[dst],0)
    return 0,1
def test_full_domain_and_negatives():
    counts={}
    for name in ('stock','one','swap'):
        r=variant(name);ok=err=0
        for src in range(5):
            keys={((i,)+tuple(row))[src] for i,row in enumerate(ROWS)}|{((i,)+tuple(row))[src] for i,row in enumerate(r)}|{0xdeadbeef}
            for v in keys:
                for dst in range(5):
                    _,e=convert_ref(r,v,src,dst);err+=e;ok+=not e
        counts[name]=(ok,err)
    assert counts=={'stock':(500,150),'one':(496,154),'swap':(500,150)},counts
    assert convert_ref(ROWS,10,1,2)==(0,1)  # unsupported destination
    assert convert_ref(ROWS,999,1,3)==(0,1) # missing key
    assert convert_ref(ROWS,10,-1,3)==(0,1) and convert_ref(ROWS,10,1,5)==(0,1)
if __name__=='__main__':
    test_stock();test_one_word_duplicate_reverse();test_swap_bijective();test_full_domain_and_negatives();print('4/4 PASS')
