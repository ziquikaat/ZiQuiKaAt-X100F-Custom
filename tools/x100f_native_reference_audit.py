"""Offline X100F 2.12 native-reference audit; no execution or camera access."""
import argparse
import json
import struct
from pathlib import Path
from tools.x100f_memory_ownership_audit import (
    IMAGE_SHA, DAT_SHA, digest, memory_map, require,
)

LABELS = (
    b"FileOpenErr ", b"FileReadErr ", b"FileCloseErr",
    b"\t$INPUT eMenuDisplayMode", b"KEYEVENTDISPBACK", b"KEYEVENTOK",
    b"UI_MENU_KIND_FUNC_FILM_SIM", b"UI:AUTOSET:ui_film_sim_val Error",
    b"MSG_TITLE_FNBN_FN3", b"UI_SETP_FILM_SIM_SELECT_FILMSIM",
)
# Function bounds and expected direct edges from focused read-only Ghidra
# inspection. These are candidate call edges, not a qualified native ABI.
WRAPPER = (0x16675f4, 0x16675f4 + 109*4)
TARGETS = {
    "open": 0xcc901c, "read": 0xcc9118, "close": 0xcc9178,
    "alternate_completion": 0xcc9230, "stat": 0xcc95d4,
    "drive_select": 0xcee498, "wait": 0x1666e4c,
}

def mov_pair(lo, hi):
    """Decode only adjacent unconditional A32 MOVW/MOVT of the same register."""
    if lo & 0xfff00000 != 0xe3000000 or hi & 0xfff00000 != 0xe3400000:
        return None
    reg = (lo >> 12) & 15
    if reg == 15 or ((hi >> 12) & 15) != reg:
        return None
    def imm(w):
        return ((w >> 4) & 0xf000) | (w & 0xfff)
    return reg, imm(lo) | (imm(hi) << 16)

def arm_bl(pc, word):
    """A32 BL only; signed displacement, including negative edge."""
    if word & 0xff000000 != 0xeb000000:
        return None
    disp = word & 0xffffff
    if disp & 0x800000:
        disp -= 0x1000000
    return (pc + 8 + disp*4) & 0xffffffff

def scan(image, spans, targets):
    result = []
    for a, b in spans:
        a = (a + 3) & ~3
        previous = 0
        for pc, (word,) in zip(range(a, b-3, 4), struct.iter_unpack(
                "<I", memoryview(image)[a:b-(b-a)%4])):
            if word & 0xfff00000 == 0xe3400000 and pc > a:
                pair = mov_pair(previous, word)
                if pair and pair[1] in targets:
                    result.append((pc-4, pc, pair[0], pair[1]))
            previous = word
    return result

def find_labels(image, spans, labels=LABELS):
    out = {}
    for label in labels:
        hits = []
        for a, b in spans:
            at = image.find(label, a, b)
            while at != -1:
                hits.append(at)
                at = image.find(label, at+1, b)
        require(len(hits) == 1, "missing or ambiguous label: " + label.decode())
        out[hits[0]] = label.decode()
    return out

def wrapper_edges(image, span, targets):
    a,b = span
    require(a%4 == b%4 == 0 and 0 <= a < b <= len(image), "bad wrapper bounds")
    out = {key: [] for key in targets}
    by_addr = {addr:key for key,addr in targets.items()}
    for pc in range(a,b,4):
        dest = arm_bl(pc,struct.unpack_from("<I", image,pc)[0])
        if dest in by_addr:
            out[by_addr[dest]].append(pc)
    return out

def audit(image, spans, md):
    labels = find_labels(image, spans)
    hits = scan(image, spans, labels)
    out = {label:[] for label in labels.values()}
    for a,b,reg,value in hits:
        ins = list(md.disasm(image[a:b+4],a))
        require(len(ins)==2 and [x.mnemonic for x in ins]==["movw","movt"]
                and [x.address for x in ins]==[a,b],
                "independent disassembly mismatch")
        out[labels[value]].append({"movw":hex(a),"movt":hex(b),"register":reg})
    edges = wrapper_edges(image, WRAPPER, TARGETS)
    for pcs in edges.values():
        for pc in pcs:
            ins = list(md.disasm(image[pc:pc+4],pc))
            require(len(ins)==1 and ins[0].mnemonic=="bl", "edge decode mismatch")
    require(all(edges.values()),"expected candidate edge missing")
    return {
        "model":"X100F", "version":"2.12", "image_sha256":IMAGE_SHA,
        "source_sha256":DAT_SHA, "initialized_regions":len(spans),
        "method":"adjacent unconditional A32 MOVW/MOVT exact-label and direct BL candidate edges; not exhaustive; data may match",
        "exact_refs":out, "exact_ref_count":len(hits),
        "wrapper_direct_edges":{k:[hex(v) for v in a] for k,a in edges.items()},
        "physical_hardware":False, "native_abi_qualified":False,
        "camera_io":False, "boot_authorized":False,
    }

def main():
    import sys
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("image","dat","recipe","locator","deps","out"):
        p.add_argument("--"+arg,type=Path,required=True)
    a=p.parse_args()
    require(digest(a.dat)==DAT_SHA,"original DAT identity")
    img=a.image.read_bytes()
    m=memory_map(img,json.loads(a.recipe.read_text()),json.loads(a.locator.read_text()))
    sys.path.insert(0,str(a.deps))
    import capstone
    md=capstone.Cs(capstone.CS_ARCH_ARM,capstone.CS_MODE_ARM | capstone.CS_MODE_LITTLE_ENDIAN)
    result=audit(img,m["initialized_intervals"],md)
    with a.out.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2)
        f.write("\n")
    print("Exact label candidate refs:",result["exact_ref_count"])
    print("Wrapper candidate edge counts:",{k:len(v) for k,v in result["wrapper_direct_edges"].items()})
    print("Static evidence only. Native gate blocked.")

if __name__=="__main__":
    main()
