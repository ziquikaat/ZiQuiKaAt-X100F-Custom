"""Offline, read-only R14 correction: request logger namespace & scenario 0x2F.
No firmware generation, forced state, target I/O, or refresh execution.
Uses the existing strict A32 subset interpreter (not a full-system emulator).
"""
import argparse
import hashlib
import struct
from pathlib import Path
from audit_recipes import read_stock
from arm_subset import CPU

KEYS = {
    1: "KEY_OK", 2: "KEY_UP", 3: "KEY_DOWN", 4: "KEY_LEFT",
    5: "KEY_RIGHT", 7: "KEY_S1", 8: "KEY_S2", 9: "KEY_DISP_BACK",
    0x3b: "KEY_8DIR_PUSH", 0x10: "KEY_DRIVE", 0x13: "KEY_CONTINUOUS",
    0x15: "KEY_DIAL_UP", 0x16: "KEY_DIAL_DOWN",
    0x33: "KEY_8DIR_UP", 0x37: "KEY_8DIR_DOWN",
    0x2007: "KEY_WHEELDIAL_CW", 0x2008: "KEY_WHEELDIAL_CCW",
    0x2035: "KEY_FUNCTION2", 0x203c: "KEY_DELETE",
}
# R14's names are real names, but from a different namespace.
FUNCTIONS = {
    2: "X_DISP_SWITCH_INFO_NEXT_F", 3: "X_REC_WB_OK_F",
    0x10: "SETUP_Q_CUSTOM_Q4_SET_F", 0x13: "SETUP_Q_CUSTOM_Q7_SET_F",
    0x33: "X_REC_D_MENU_AF_SINGLE", 0x37: "X_REC_D_MENU_FNUM_CONT_A_M",
}

def audit(b):
    def w(p): return struct.unpack_from("<I", b, p)[0]
    def h(p): return struct.unpack_from("<H", b, p)[0]
    def bl(p, dst):
        x = w(p)
        assert x & 0xff000000 == 0xeb000000, hex(p)
        off = x & 0xffffff
        if off & 0x800000: off -= 0x1000000
        assert p + 8 + 4*off == dst, hex(p)

    # Active request -> actual request logger -> event-name lookup.
    # Logger is conditional on its enable gates, not proof of physical origin.
    assert w(0x14a671c) == 0xe895000f  # LDM r5,{r0-r3}, r5=active record
    assert w(0x14a66dc) == 0xe30d5998
    assert w(0x14a66e0) == 0xe3405119
    bl(0x14a6720, 0xbeffb8)
    assert w(0xbeffc8) == 0xe1a04000  # save request code
    assert w(0xbf0048) == 0xe6ff5074  # UXTH r5,r4
    assert w(0xbf004c) == 0xe1a00005
    bl(0xbf0050, 0xb681fc)
    bl(0xbf0068, 0xb681fc)
    bl(0xbf00d0, 0xc1d860)

    for entry, cases in [(0xb681fc, KEYS), (0xb90a74, FUNCTIONS)]:
        for code, expected in cases.items():
            cpu = CPU(b)
            cpu.code = [(0xb60000, 0xba2000)]
            cpu.rom = []
            ptr = cpu.run(entry, [code], [])
            assert 0xd00000 <= ptr < 0xf00000
            name = bytes(b[ptr:ptr+180]).split(b"\0", 1)[0].decode("ascii")
            assert name == expected, (hex(entry), hex(code), name, expected)
            assert not cpu.writes
            print(f"{entry:08x}\t{code:04x}\t{ptr:08x}\t{name}")

    # Scenario dictionary and exact cells owning the two synthetic emitters.
    s = 0x2f
    matrix, cond, stride = w(0x1886b60+4*s), w(0x188bb40+4*s), h(0x1871d00+2*s)
    assert (matrix, cond, stride) == (0x1872544, 0x188bac8, 5)
    for row, idx, handler, dispatch, caller, code in (
        (13, 15, 0x13a59a0, 0x136f74c, 0x13a59c4, 3),
        (14, 16, 0x13a59e8, 0x136f77c, 0x13a5a0c, 2),
    ):
        p = matrix+4*(row*stride+1)
        assert struct.unpack_from("<Hh",b,p)==(idx,1)
        assert w(cond+4*idx)==handler
        bl(dispatch,0x1367364)
        assert w(caller-12)==0xe3a00000|code
        assert w(caller-8)==0xe3a01e13  # r1=0x130 (normalized by emitter)
        assert w(caller-4)==0xe3a02000
        bl(caller,0x14a678c)
        assert w(caller+4)==0xe3a00000|code
        assert w(caller+8)==0xe3a01e13
        assert w(caller+12)==0xe3a02b02  # r2=0x800
        bl(caller+16,0x14a678c)
        print(f"scenario={s:#x} row={row} col=1 cond={idx} handler={handler:#x}")
    # These dispatcher compare/gate bytes implement input 0x15/0x2007
    # -> row 13, 0x16/0x2008 -> row 14. No claim about runtime column 1.
    assert hashlib.sha256(b[0x136f6f4:0x136f784]).hexdigest()==(
        "57c1bdbe452add285c986aa10b8f48f5264a96d61051e7e78500b0b588de6067")
    # Stage 4 entries for actual key-name events in scenario 0x46.
    s = 0x46
    m,c,st = w(0x1886b60+4*s),w(0x188bb40+4*s),h(0x1871d00+2*s)
    assert (m,c,st)==(0x1876b34,0x188dd58,38)
    for row, code, compare, site in [(0,7,0x13775ec,0x1377614),
                                      (4,8,0x13776b8,0x13776f8),
                                      (28,1,0x1377b9c,0x1377bc8),
                                      (30,9,0x1377c04,0x1377c2c)]:
        assert w(compare)==0xe3530000|code
        assert w(site)==0xe1c328bc
        assert w(site-4)==0xe3a02000|row
        assert w(site+4)==0xe3a00046
        bl(site+8,0x1367364)
        idx,action=struct.unpack_from("<Hh",b,m+4*(row*st+32))
        assert action==-4
        assert w(c+4*idx)==(0x13c9208 if row in (0,4) else 0x13d0958)
        print(f"scenario=0x46 row={row} code={code:#x} col=32 action=-4")
    for row in (0,4):
        idx,action=struct.unpack_from("<Hh",b,m+4*(row*st+22))
        assert (idx,action)==(13,1)
        assert w(c+4*idx)==0x13c8d68
    assert [w(p) for p in range(0x13c8d9c,0x13c8dac,4)]==[
        0xe3063060,0xe34031b5,0xe3a02004,0xe1c328bc]
    print("PASS: event namespace and conditional stage transitions; shooting reachability UNKNOWN.")

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--image",type=Path,required=True)
    a=p.parse_args()
    audit(read_stock(a.image))
