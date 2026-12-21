"""Read-only X100F 2.12 backup candidate verifier; never captures or restores.
Checks exact stock DAT/control and two complete separately named file candidates.
Identical bytes alone do not prove two independent captures, body provenance,
calibration completeness, or a successful restore; those gates stay false.
"""
import argparse,hashlib,json,os,stat
from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class Contract:
    flash_bytes:int
    update_bytes:int
    update_sha256:str
    control_offset:int
    control_size:int
    control_sha256:str
    dat_flash_offset:int
    dat_xor:int=255

TARGET=Contract(67108864,53544672,
    "c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89",
    0,32768,"3aedb75f697de0b978b475b0e67f9fda7c505df1b4fc8239896b1679315348e4",
    604)
CHUNK=1024*1024

def demand(ok,detail):
    if not ok:raise ValueError(detail)

def _file(path):
    # This program accepts explicit regular local files, not a raw device.
    path=Path(path).resolve(strict=True)
    demand(stat.S_ISREG(path.stat().st_mode),"regular local file required")
    return path.open("rb")

def _snap(stream): 
    s=os.fstat(stream.fileno())
    demand(stat.S_ISREG(s.st_mode),"regular local file required")
    return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def _digest(data):return hashlib.sha256(data).hexdigest()

def verify_stock_control(update,contract=TARGET):
    with _file(update) as s:
        before=_snap(s)
        demand(before[2]==contract.update_bytes,"stock update size mismatch")
        h=hashlib.sha256()
        while True:
            block=s.read(CHUNK)
            if not block:break
            h.update(block)
        demand(h.hexdigest()==contract.update_sha256,"stock update SHA-256 mismatch")
        s.seek(contract.dat_flash_offset+contract.control_offset)
        raw=s.read(contract.control_size)
        demand(len(raw)==contract.control_size,"stock control truncated")
        control=_digest(bytes(x^contract.dat_xor for x in raw))
        demand(control==contract.control_sha256,"decoded stock control mismatch")
        demand(_snap(s)==before,"stock file changed during validation")
    return control

def verify_pair(first,second,contract=TARGET,chunk=CHUNK):
    demand(type(chunk) is int and 1<=chunk<=CHUNK,"invalid streaming block size")
    a_path,b_path=Path(first).resolve(strict=True),Path(second).resolve(strict=True)
    demand(not os.path.samefile(a_path,b_path),"same file/hardlink is not a second candidate")
    with _file(a_path) as a,_file(b_path) as b:
        a0,b0=_snap(a),_snap(b)
        demand(a0[:2]!=b0[:2],"same open file identity")
        demand(a0[2]==b0[2]==contract.flash_bytes,"full flash size mismatch")
        for stream in (a,b):
            stream.seek(contract.control_offset)
            control=stream.read(contract.control_size)
            demand(len(control)==contract.control_size and _digest(control)==contract.control_sha256,
                   "candidate stock control mismatch")
            stream.seek(0)
        h=hashlib.sha256();offset=0
        while offset<contract.flash_bytes:
            n=min(chunk,contract.flash_bytes-offset)
            ba=a.read(n);bb=b.read(n)
            demand(len(ba)==len(bb)==n,"candidate truncated while reading")
            demand(ba==bb,"candidate bytes differ; do not select or restore blindly")
            h.update(ba);offset+=n
        demand(a.read(1)==b.read(1)==b"","candidate grew while reading")
        demand(_snap(a)==a0 and _snap(b)==b0,"candidate file changed during validation")
    return {"candidate_bytes":offset,"sha256":h.hexdigest(),"byte_identical":True,
            "control_sha256":contract.control_sha256,"control_verified_on_both":True,
            "different_file_identity":True,"independent_capture_verified":False,
            "owner_camera_provenance_verified":False,"calibration_coverage_verified":False,
            "restore_procedure_verified":False,"recovery_authorized":False,
            "camera_io":False,"sd_io":False,"result":"PASS_BYTES_ONLY"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--stock-update",type=Path,required=True)
    p.add_argument("--first",type=Path)
    p.add_argument("--second",type=Path)
    a=p.parse_args()
    try:
        control=verify_stock_control(a.stock_update)
        if (a.first is None)!=(a.second is None):raise ValueError("supply both candidates or neither")
        report={"target":"x100f-212","stock_control_sha256":control,"stock_identity_verified":True,
                "result":"STOCK_CONTROL_ONLY","recovery_authorized":False,"camera_io":False,"sd_io":False}
        if a.first is not None:report.update(verify_pair(a.first,a.second))
        print(json.dumps(report,indent=2))
    except (OSError,ValueError) as exc:
        p.exit(2,"Refused: "+str(exc)+"\n")
if __name__=="__main__":main()
