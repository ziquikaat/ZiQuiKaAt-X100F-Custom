"""Exact-image static audit of the built-in UI scenario log.
No device connection, command invocation, firmware generation or modification.
"""
import argparse
import hashlib
import struct
from pathlib import Path
from audit_recipes import read_stock
from arm_subset import ror

RANGES = {
    (0x1367364,0x136746c):"214180bb7225f1aafada79b65f570e95a4acde7011203e36776bb8431a12437d",
    (0x1458210,0x1458244):"457afb5f774e75f0c7d74aca756ab5d5c547930062ca4f47da73fe22f44aa05c",
    (0x14a85e4,0x14a86d8):"1a4ef225187625e246a7e7088dbcdd944c1e50a62168e4346ae9d503af6c2f66",
    (0xbee388,0xbee3ec):"b3b0c617622aefa3e20f9f244cb94ab177cdc6789197dcbfad90e11a34f96206",
    (0xc1d860,0xc1dcdc):"78723c2bee3c1c94b10fa0ca80cee8abd5a969b77df73113a80ee78a099d0184",
    (0xc1d540,0xc1d794):"04867f2e3f1889e59924a99890a74cdfb9fab120db723de453c6b02ce471063c",
    (0xc1d794,0xc1d860):"0a45e41954bfc88a8ddf87a13b6e57553643b323a73f2239835d21f51aaab7e8",
    (0xc1dcdc,0xc1ded4):"c4184a5ca8fed10bb5dfe8129836a2df876dd5396b0ca6f5beec2c48ef6c3e2a",
    (0x14f3174,0x14f345c):"37bcacdb2d3edc599f6eb91fc530364e07071451fd080db76e03e7dc5888e414",
    (0x14f1e28,0x14f1f5c):"2ed6460ce190ace8f2353b1483efcdb5a67a22a3ba6fa4b7afd7a2beed50d899",
    (0x1899344,0x1899378):"f9f64bf4e79bd8f52faae4b09ea1dc1925ed644057b403dabd0ffb12659acb75",
}
def audit(b):
    w=lambda p:struct.unpack_from("<I",b,p)[0]
    for (a,z),expected in RANGES.items():
        assert hashlib.sha256(b[a:z]).hexdigest()==expected
        print(f"range {a:08x}-{z:08x} PASS")
    def bl(p,d):
        x=w(p)
        assert x&0xff000000==0xeb000000
        n=x&0xffffff
        if n&0x800000:n-=1<<24
        assert p+8+n*4==d,(hex(p),hex(d))
    def imm(p):
        x=w(p)
        return ror(x&255,2*((x>>8)&15))
    def mov16(p):
        x=w(p)
        return (x>>4&0xf000)|(x&0xfff)

    # Stock dispatcher records three original values and calls the logger
    # BEFORE the condition handler. The logger reads current row and col.
    assert w(0x13673a0)==0xe19220b3 and w(0x13673ac)==0xe19110b3
    bl(0x13673d0,0x1458210)
    assert w(0x1458224)==0xe18300bc and w(0x145822c)==0xe18310bc
    assert w(0x1458234)==0xe18320b1
    assert [mov16(a) for a in (0x1458220,0x1458228,0x1458230)]==[0xb486,0xb488,0xb48a]
    bl(0x145823c,0x14a85e4)
    assert w(0x14a8670)==0xe19310b4  # row halfword, base 0x1B8A91C
    assert w(0x14a86a8)==0xe19310b4  # column halfword, base 0x1B56060
    for a,s in [(0x183e158,b"("),(0x183d2fc,b","),(0x18430c0,b")")]:
        assert b[a:a+len(s)+1]==s+b"\0"
    bl(0x14a86cc,0xbee388)
    bl(0xbee3a0,0xcd2018)  # separate binary sink
    bl(0xbee3e4,0xc1d860)  # formatted log, conditional
    assert b[0xe45628:0xe4562d]==b"%s\r\n\0"
    bl(0xc1dcc8,0xc1d540)
    # Native buffer: pointer & cursor metadata are firmware-owned.
    bl(0x164b038,0xc1d794)
    assert w(0xc1d7f8)==0xe5820000
    assert (mov16(0xc1d7f4)<<16)|imm(0xc1d7f0)==0x04c85000
    assert imm(0xc1d800)==imm(0xc1d828)==0x7d000
    assert imm(0xc1d5fc)==0x7d000
    # Existing native log extraction advances read cursor, not a pure peek.
    bl(0x14f3260,0xc1dcdc)
    bl(0x14f3328,0xc1dcdc)
    bl(0x14f3af8,0x14f3174)
    bl(0x14f1f00,0x14f38c0)
    assert w(0x1899354)==0x14f1e28
    assert w(0x1899994)==0x14f7fc4
    assert w(0x1899b50)==0x14f8244
    print("PASS: native scenario telemetry and log extraction edges.")
    print("External transport, enable state, captured runtime logs, gate return coverage UNKNOWN.")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--image",type=Path,required=True)
    a=p.parse_args()
    audit(read_stock(a.image))
