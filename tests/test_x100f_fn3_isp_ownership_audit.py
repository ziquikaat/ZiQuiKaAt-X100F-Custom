import struct
from tools.x100f_fn3_isp_ownership_audit import (
    SCAN_SEMANTICS,
    aligned_literal_word_candidate_sites,
    aligned_unconditional_arm_bl_candidate_sites,
    ordered,
)

def bl(pc,target,top=0xeb):
    return (top<<24) | (((target-pc-8)//4) & 0xffffff)

def test_candidate_sites_are_bounded_unconditional_arm_bl_encodings_only():
    data=bytearray(0x100)
    struct.pack_into("<I",data,0x40,bl(0x40,0x80))          # unconditional ARM BL candidate
    struct.pack_into("<I",data,0x44,bl(0x44,0x80,top=0x0b)) # conditional ARM BL: not scanned
    struct.pack_into("<I",data,0x48,bl(0x48,0x84))          # different target
    # A matching word is only a candidate site: this scan cannot distinguish
    # an instruction from a data word with the same encoding, and must not
    # be read as a CFG-verified caller.
    struct.pack_into("<I",data,0x80,bl(0x80,0x80))
    assert aligned_unconditional_arm_bl_candidate_sites(
        bytes(data),0x80,spans=((0,0x100),))==[0x40,0x80]
    # Bounded spans: sites outside the span are not reported.
    assert aligned_unconditional_arm_bl_candidate_sites(
        bytes(data),0x80,spans=((0,0x44),))==[0x40]

def test_aligned_literal_word_candidate_sites():
    data=bytearray(0x100)
    struct.pack_into("<I",data,0x40,0x1425c74)
    struct.pack_into("<I",data,0x44,0x1425c75)  # target|1
    struct.pack_into("<I",data,0x48,0x1425c78)  # different word
    struct.pack_into("<I",data,0x4c,0x1425c74)
    assert aligned_literal_word_candidate_sites(
        bytes(data),0x1425c74,spans=((0,0x100),))==[0x40,0x44,0x4c]
    assert aligned_literal_word_candidate_sites(
        bytes(data),0x1425c74,spans=((0,0x44),))==[0x40]
    # Absence in a bounded span is only absence there, under this encoding.
    assert aligned_literal_word_candidate_sites(
        bytes(data),0x1425c74,spans=((0x50,0x100),))==[]

def test_scan_semantics_labels_are_bounded_and_unknown():
    assert SCAN_SEMANTICS["mailbox_consumer_reachability"]=="UNKNOWN"
    assert SCAN_SEMANTICS["mailbox_consumer_invocation"]=="UNKNOWN"
    assert "candidate" in SCAN_SEMANTICS["matches_are"]
    joined=" ".join(SCAN_SEMANTICS["matches_are_not"])
    assert "all callers" in joined
    assert "CFG-verified callers" in joined
    assert "exhaustive reachable edges" in joined
    not_proven=" ".join(SCAN_SEMANTICS["not_proven_or_excluded_by_scan"])
    for phrase in ("conditional ARM","Thumb/BLX","tail calls","data words",
                   "indirect/table/task/interrupt"):
        assert phrase in not_proven
    assert "lexical regressions only" in SCAN_SEMANTICS["ordered_checks"]

def test_ordered_is_lexical_regression_only():
    assert ordered("clear apply confirm",["clear","apply","confirm"])
    assert not ordered("apply clear confirm",["clear","apply","confirm"])
    # Lexical order in text is not all-path behavior proof: unreachable or
    # conditionally skipped text would satisfy ordered() just the same.
    assert ordered("if(0){clear} apply confirm",["clear","apply","confirm"])
