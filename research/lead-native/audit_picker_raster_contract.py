"""Read-only UI geometry and raster boundary audit, not device execution."""
import argparse,hashlib,json,struct
from pathlib import Path
from arm_subset import CPU,sx
from audit_recipes import read_stock

def audit(b,metrics):
    def w(p):return struct.unpack_from('<I',b,p)[0]
    def eq(p,v):assert w(p)==v,(hex(p),hex(w(p)),hex(v))
    def bl(p,t):
        x=w(p);assert x>>24==0xeb and p+8+sx(x&0xffffff,24)*4==t
    c=CPU(b);c.code=[(0x25d4790,0x25d4800)]
    c.pages=[(0x112e000,0x112f000),(0x30000000,0x30004000)]
    modes={}
    for v in range(256):
        c.seed(0x112e9fd,v)
        dims=[c.run(p,[],set()) for p in (0x25d4790,0x25d47c8)]
        assert dims==([1024,768] if v in (1,2) else [720,480])
        modes[str(v)]=dims
    # Direct text path limits and stock text raster callers.
    for p,v in [(0x25d71ac,0xe3520031),(0x25d7408,0xe2822001),(0x25d740c,0xe5c32000),
        (0x25d5c2c,0xe3a02000),(0x25d5c30,0xe5c32000)]:
        eq(p,v)
    for p,t in [(0x25d5834,0x25db90c),(0x25d9950,0x25db90c),(0x25db90c+0x184,0x25dbdf8),
        (0x25d6430,0x25d4790),(0x25d6450,0x25d47c8),(0x25d7200,0x25d50d4),
        (0x25d73f0,0x25d62b4),(0x2318a30,0x22fcd3c),(0x22fcd70,0x25d3898)]:
        # Native call at 25DBA90 is raster wrapper, not measure wrapper.
        bl(p,t)
    for p,v in [(0x25db978,0xe5913004),(0x25db9c8,0xe30130d4),(0x25db9d0,0xe5953008),
        (0x25db9d8,0xe30120d8),(0x25db9e0,0xe595200c),(0x25db9e8,0xe0020392),
        (0x25db9ec,0xe5953000),(0x25db9f0,0xe1530102),
        (0x25d5818,0xe0030392),(0x25d581c,0xe1a03103),(0x25d5824,0xe50b5028),
        (0x25d5830,0xe3a02000),(0x25d994c,0xe3a02000),
        (0x23189b0,0xe3a03078),(0x23189d0,0xe3a03f46),
        (0x23189c4,0xe1a03183),(0x23189e4,0xe1a03183)]:
        eq(p,v)
    assert metrics['fixtures']['image_sha256']==hashlib.sha256(b).hexdigest()
    assert metrics['fixtures']['pack_sha256']=='9b5617e46beaff2f56cb8d5779974e48b77d79d085e4797b5e09b87cf4bea269'
    rows=metrics['names'];assert len(rows)==50
    for r in rows:
        assert [int(x,16) for x in r['code_units']]==[ord(x)+0xe100 for x in r['name']]
        assert (r['return'],r['pc'],r['width'],r['height'])==(1,'0x40000000',20*len(r['name']),36)
    return dict(owner_sha=hashlib.sha256(b).hexdigest(),viewport_mode_byte='0x112e9fd',
        native_dimension_query_cases='256/256',width_height_queries=['0x25d4790','0x25d47c8'],
        mode_1_2=[1024,768],other_modes=[720,480],
        special_render_mode4_static=[1920,1080],actual_picker_mode='UNKNOWN',
        raw_raster=dict(entry='0x25db90c',caller_sites=['0x25d5834','0x25d9950'],r0='native u16 code units',r1='u32 descriptor: capacity bytes, buffer pointer, padding field A, padding field B',r2='0 at both native callers',capacity_gate='capacity >= 4*(measured_width+pad_A)*(measured_height+pad_B)',raster_lower='0x25dbdf8',pixel_layout='UNKNOWN',native_raster_execution='NOT_RUN'),
        raw_text_scratch=dict(counter='0x20be78c',slot_count=50,bytes_per_slot=130,accept='counter <= 49',success_increment='0x25d740c',reset_store='0x25d5c30',reset_context='UNKNOWN'),
        stock_row_origins=[120,280],stock_row_increment=24,
        metric_rows_verified='50/50 record consistency (Muse execution, not independently rerun)',
        conditional_no_margin_fit=dict(width_720_x120=sum(r['width']<=600 for r in rows),width_720_x280=sum(r['width']<=440 for r in rows),
            too_wide_at_x280=[{k:r[k] for k in ('index','name','width')} for r in rows if r['width']>440]),
        note='Widths/row coordinates in native logical units. Conditional geometry only, not actual picker clipping or style proof. No device execution.')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--image',type=Path,required=True);p.add_argument('--metrics',type=Path,required=True);a=p.parse_args()
    print(json.dumps(audit(read_stock(a.image),json.loads(a.metrics.read_text())),indent=2))
