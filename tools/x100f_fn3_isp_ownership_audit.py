"""FJ-001 Fn3/ISP ownership evidence audit (correction revision r2).

Read-only metadata audit for the exact X100F 2.12 analysis image and the
original scene source.

Scan semantics are deliberately bounded: the instruction scan matches only
aligned 32-bit words whose top byte is 0xeb (unconditional ARM BL encoding)
inside the two established spans, and the literal scan matches only aligned
32-bit words equal to a target address or that address with bit 0 set.
Matches are candidate instruction/literal sites, not CFG-verified callers,
not all callers/functions, and not exhaustive reachable edges. Conditional
ARM branches, Thumb/BLX, tail calls, data words that happen to match an
encoding, and indirect/table/task/interrupt paths are not proven or excluded
by this scan. Absence of a match proves only absence in these spans under
these encodings; reachability/invocation remains UNKNOWN.

The ordered() source checks are lexical regressions only. They are not
all-path behavior proof and not native ISP safety proof. This audit does not
execute stock code, prove physical input, or prove ISP output.
"""
import argparse, hashlib, json, struct
from pathlib import Path

IMAGE_SHA="0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5"
BASELINE={
 "standalone/x100f_native_recipe_scene.c":"7928d1d25e96d32492a98beafa6b8e8665bc5bc3d425259ffa19bbc6adbb8d14",
 "standalone/x100f_native_recipe_scene.h":"fa774b0ec995082e1b2999d5f52884ee7fdee1c82906ffba6c069b7b68ff7fde",
 "local-vault/host-extended-107.zqf":"3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028",
}
SPANS=((0xb51000,0xf63000),(0x135c000,0x19cb000))
TARGETS={
 "fn_dispatch_0x1477d28":0x1477d28,
 "fn_event_lookup_0xb533bc":0xb533bc,
 "fn_guard_0x147515c":0x147515c,
 "fn_assignment_helper_0x145ddf8":0x145ddf8,
 "mailbox_consumer_0x1425c74":0x1425c74,
 "isp_refresh_candidate_0x14b8ac0":0x14b8ac0,
 "film_publish_candidate_0xbff4fc":0xbff4fc,
 "film_build_candidate_0xbff658":0xbff658,
 "parameter_commit_candidate_0xbfea3c":0xbfea3c,
 "ui_wrapper_0xb51098":0xb51098,
 "storage_backend_0xcd431c":0xcd431c,
}
# Expected counts of bounded aligned unconditional ARM BL candidate sites.
EXPECTED_CANDIDATE_SITE_COUNTS={
 "fn_dispatch_0x1477d28":28,
 "fn_event_lookup_0xb533bc":83,
 "fn_guard_0x147515c":245,
 "fn_assignment_helper_0x145ddf8":29,
 "mailbox_consumer_0x1425c74":0,
 "isp_refresh_candidate_0x14b8ac0":4,
 "film_publish_candidate_0xbff4fc":2,
 "film_build_candidate_0xbff658":1,
 "parameter_commit_candidate_0xbfea3c":14,
 "storage_backend_0xcd431c":6,
}
# Expected counts of bounded aligned literal-word candidate sites
# (word == target or word == target|1), only where independently established.
EXPECTED_LITERAL_CANDIDATE_SITE_COUNTS={
 "mailbox_consumer_0x1425c74":0,
}
SCAN_SEMANTICS={
 "instruction_match":"aligned word with (word>>24)==0xeb only: unconditional ARM BL encoding",
 "literal_match":"aligned word equal to target or target|1 only",
 "matches_are":"candidate instruction/literal sites within bounded spans",
 "matches_are_not":[
   "all callers or all functions",
   "CFG-verified callers",
   "exhaustive reachable edges",
   "proof of execution, reachability, or invocation"],
 "not_proven_or_excluded_by_scan":[
   "conditional ARM branches",
   "Thumb/BLX encodings",
   "tail calls",
   "data words matching an encoding",
   "indirect/table/task/interrupt paths",
   "sites outside the bounded spans"],
 "absence_means":"absence in these spans under these encodings only",
 "mailbox_consumer_reachability":"UNKNOWN",
 "mailbox_consumer_invocation":"UNKNOWN",
 "ordered_checks":"lexical regressions only; not all-path or native ISP safety proof",
}

def digest(data): return hashlib.sha256(data).hexdigest()
def bl_target(pc,word):
    delta=word&0xffffff
    if delta&0x800000: delta-=0x1000000
    return pc+8+delta*4
def aligned_unconditional_arm_bl_candidate_sites(data,target,spans=SPANS):
    """Aligned unconditional-ARM-BL-encoding words targeting `target`.

    Candidate sites only: a matching data word would also be returned, and
    conditional/Thumb/BLX/tail/indirect paths are not scanned.
    """
    sites=[]
    for lo,hi in spans:
        for pc in range(lo,min(hi,len(data)-3),4):
            word=struct.unpack_from("<I",data,pc)[0]
            if (word>>24)==0xeb and bl_target(pc,word)==target:
                sites.append(pc)
    return sites
def aligned_literal_word_candidate_sites(data,target,spans=SPANS):
    """Aligned words equal to `target` or `target|1` within bounded spans.

    Candidate literal sites only: a matching data/code word would also be
    returned, and absence proves nothing outside these spans/encodings.
    """
    sites=[]
    for lo,hi in spans:
        for pc in range(lo,min(hi,len(data)-3),4):
            word=struct.unpack_from("<I",data,pc)[0]
            if word==target or word==(target|1):
                sites.append(pc)
    return sites
def ordered(text,needles):
    """Lexical substring-order regression only; not behavior proof."""
    pos=-1
    for needle in needles:
        nxt=text.find(needle,pos+1)
        if nxt<0: return False
        pos=nxt
    return True
def require(ok,msg):
    if not ok: raise AssertionError(msg)

def audit(image_path,project):
    data=Path(image_path).read_bytes(); project=Path(project)
    require(digest(data)==IMAGE_SHA,"exact image identity")
    xrefs={}
    for name,target in TARGETS.items():
        sites=aligned_unconditional_arm_bl_candidate_sites(data,target)
        literals=aligned_literal_word_candidate_sites(data,target)
        xrefs[name]={
          "target":hex(target),
          "bounded_aligned_unconditional_arm_bl_candidate_site_count":len(sites),
          "bounded_aligned_unconditional_arm_bl_candidate_sites":[hex(x) for x in sites],
          "bounded_aligned_literal_word_candidate_site_count":len(literals),
          "bounded_aligned_literal_word_candidate_sites":[hex(x) for x in literals]}
        if name in EXPECTED_CANDIDATE_SITE_COUNTS:
            require(len(sites)==EXPECTED_CANDIDATE_SITE_COUNTS[name],
                    name+" candidate site count changed")
        if name in EXPECTED_LITERAL_CANDIDATE_SITE_COUNTS:
            require(len(literals)==EXPECTED_LITERAL_CANDIDATE_SITE_COUNTS[name],
                    name+" literal candidate site count changed")
    baseline={}
    for rel,want in BASELINE.items():
        got=digest((project/rel).read_bytes()); baseline[rel]=got
        require(got==want,rel+" baseline changed")
    scene=(project/"standalone/recipe_scene.c").read_text(encoding="utf-8")
    native=(project/"standalone/x100f_native_recipe_scene.c").read_text(encoding="utf-8")
    zqs_ok=scene[scene.index("int zqs_ok"):]
    lifecycle_lexical={
      "lexical_zqs_ok_clear_before_apply_before_confirm":ordered(
        zqs_ok,["clear_stage(s)","zqp_shooting_event_handle","confirm_committed"]),
      "lexical_native_show_pending_before_port_show":ordered(
        native,["s->pending=1;","s->port.show"]),
      "lexical_native_confirm_requires_not_pending":"s->busy||s->pending" in native,
      "lexical_native_clear_clears_pending_before_port_clear":ordered(
        native,["s->busy=1;s->pending=0;","s->port.clear"]),
    }
    require(all(lifecycle_lexical.values()),"scene lifecycle lexical ordering changed")
    mailbox=xrefs["mailbox_consumer_0x1425c74"]
    return {
      "model":"X100F","firmware":"2.12","image_sha256":IMAGE_SHA,
      "image_size":len(data),"code_spans":[list(x) for x in SPANS],
      "evidence_revision":"r2-correction-20261219",
      "scan_semantics":SCAN_SEMANTICS,
      "xrefs":xrefs,"baseline_sha256":baseline,
      "lifecycle_lexical_regressions_only":lifecycle_lexical,
      "claims":{
        "physical_fn3_ingress_qualified":False,
        "mailbox_consumer_bounded_aligned_unconditional_arm_bl_candidate_sites":
          mailbox["bounded_aligned_unconditional_arm_bl_candidate_site_count"],
        "mailbox_consumer_bounded_aligned_literal_word_candidate_sites":
          mailbox["bounded_aligned_literal_word_candidate_site_count"],
        "mailbox_consumer_reachability":"UNKNOWN",
        "mailbox_consumer_invocation":"UNKNOWN",
        "temporary_isp_override_qualified":False,
        "film_refresh_candidates":"REJECTED_AS_UNQUALIFIED",
        "actual_frame_publication_qualified":False,
        "native_isp_safety_proven":False,
        "hardware_qualified_recipes":0,
        "hardware":"NOT_RUN","deployment":"BLOCKED"},
      "limits":[
        "Candidate sites are bounded aligned unconditional ARM BL / literal-word encoding matches, not all callers, not CFG-verified callers, and not exhaustive reachable edges.",
        "Conditional ARM, Thumb/BLX, tail calls, matching data words, and indirect/table/task/interrupt paths are not proven or excluded by this scan.",
        "Absence of mailbox candidate sites proves only absence in these spans under these encodings; consumer reachability/invocation is UNKNOWN (possibly unreachable, another encoding, or another span).",
        "ordered() checks are lexical regressions only, not all-path behavior or native ISP safety proof.",
        "Film/refresh candidates are REJECTED AS UNQUALIFIED; that is not proof of actual persistent writes on a reachable branch.",
        "No claim is made about source bugs outside the reviewed lifecycle slice.",
        "Candidate names are exploratory; callback return/readback is not ISP proof.",
        "Static/host evidence is not native execution or camera acceptance."]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--image",type=Path,required=True)
    p.add_argument("--project",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args(); result=audit(a.image,a.project)
    with a.out.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2); f.write("\n")
    print(json.dumps({"status":"PASS",
                      "scope":"bounded static/source/host checks only",
                      "hardware":"NOT_RUN",
                      "deployment":"BLOCKED"},indent=2))
if __name__=="__main__": main()
