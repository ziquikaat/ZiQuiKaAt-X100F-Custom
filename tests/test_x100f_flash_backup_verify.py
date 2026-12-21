import hashlib,os,tempfile,unittest
from pathlib import Path
from tools.x100f_flash_backup_verify import Contract,TARGET,verify_pair,verify_stock_control

def sha(b):return hashlib.sha256(b).hexdigest()

class FlashBackupVerificationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        p=Path(self.tmp.name);self.a=p/"a.bin";self.b=p/"b.bin";self.dat=p/"update.dat"
        self.data=b"synthetic control"+bytes(range(100))
        self.control=self.data[:17]
        self.datdata=b"testhdr"+bytes(x^255 for x in self.data)+b"end"
        self.a.write_bytes(self.data);self.b.write_bytes(self.data);self.dat.write_bytes(self.datdata)
        self.contract=Contract(len(self.data),len(self.datdata),sha(self.datdata),0,len(self.control),sha(self.control),7)
    def test_exact_production_contract(self):
        self.assertEqual(TARGET.flash_bytes,64*1024*1024)
        self.assertEqual(TARGET.control_size,32768)
        self.assertEqual(TARGET.update_bytes,53544672)
    def test_stock_control(self):
        self.assertEqual(verify_stock_control(self.dat,self.contract),sha(self.control))
    def test_bad_stock_hash(self):
        self.dat.write_bytes(b"x"+self.datdata[1:])
        with self.assertRaisesRegex(ValueError,"SHA-256 mismatch"):verify_stock_control(self.dat,self.contract)
    def test_wrong_stock_size(self):
        self.dat.write_bytes(self.datdata[:-1])
        with self.assertRaisesRegex(ValueError,"size mismatch"):verify_stock_control(self.dat,self.contract)
    def test_pair_consistency_never_authorizes(self):
        r=verify_pair(self.a,self.b,self.contract,chunk=11)
        self.assertEqual(r["sha256"],sha(self.data));self.assertEqual(r["result"],"PASS_BYTES_ONLY")
        for k in ("independent_capture_verified","owner_camera_provenance_verified","calibration_coverage_verified","restore_procedure_verified","recovery_authorized","camera_io","sd_io"):
            self.assertFalse(r[k])
    def test_full_size_streaming_synthetic_only(self):
        size=TARGET.flash_bytes
        control=b"synthetic only - NOT a camera backup".ljust(TARGET.control_size,b"!")
        full=Contract(size,0,"",0,len(control),sha(control),0)
        for path in (self.a,self.b):
            with path.open("wb") as f:
                f.write(control);f.truncate(size)
        result=verify_pair(self.a,self.b,full)
        self.assertEqual(result["candidate_bytes"],size)
        self.assertFalse(result["recovery_authorized"])
        with self.b.open("r+b") as f:
            f.seek(size-1);f.write(b"x")
        with self.assertRaisesRegex(ValueError,"bytes differ"):
            verify_pair(self.a,self.b,full)
    def test_same_file_refused(self):
        with self.assertRaisesRegex(ValueError,"same file"):verify_pair(self.a,self.a,self.contract)
    def test_hardlink_refused(self):
        self.b.unlink();os.link(self.a,self.b)
        with self.assertRaisesRegex(ValueError,"same file"):verify_pair(self.a,self.b,self.contract)
    def test_short_refused(self):
        self.b.write_bytes(self.data[:-1])
        with self.assertRaisesRegex(ValueError,"full flash size"):verify_pair(self.a,self.b,self.contract)
    def test_extra_refused(self):
        self.b.write_bytes(self.data+b"x")
        with self.assertRaisesRegex(ValueError,"full flash size"):verify_pair(self.a,self.b,self.contract)
    def test_bad_control_even_when_equal(self):
        bad=b"x"+self.data[1:];self.a.write_bytes(bad);self.b.write_bytes(bad)
        with self.assertRaisesRegex(ValueError,"stock control mismatch"):verify_pair(self.a,self.b,self.contract)
    def test_tail_diff_refused(self):
        self.b.write_bytes(self.data[:-1]+b"x")
        with self.assertRaisesRegex(ValueError,"bytes differ"):verify_pair(self.a,self.b,self.contract,chunk=11)
    def test_directory_refused(self):
        with self.assertRaisesRegex(ValueError,"regular local file"):verify_pair(Path(self.tmp.name),self.b,self.contract)
if __name__=="__main__":unittest.main()
