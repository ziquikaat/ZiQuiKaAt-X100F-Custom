import copy,json,tempfile,unittest
from pathlib import Path
from tools import x100f_sd_route_audit as a

class Tests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.root=Path(self.t.name)
        self.f={"id":a.ID,"body_id":"x100f","version":a.REFERENCE,"update":{"sha256":a.SOURCE_HASH,"size":a.SOURCE_SIZE}}
        self.p={"firmware_id":a.ID,"model":"X100F","version":a.REFERENCE,"tracks":[
            {"id":t,"stages":[{"id":i,"result":"pass"} for i in ids]}
            for t,ids in a.RELEVANT.items()]}
        self.r={"firmware_id":a.ID,"source_sha256":a.SOURCE_HASH,"source_size":a.SOURCE_SIZE,"generation":"xpp",
            "plan":{"size":100,"entry":0,"regions":[{"name":"test","address":1,"source":{"dat_offset":0,"size":8,"decoded_size":8,"sha256":"1"*64,"compression":"raw"}}]},"packaging":{},"file_api":None}
    def write(self,rows=None):
        for p,v in [("firmware/x100f/2.12/firmware.json",self.f),
                    ("progress/x100f/2.12/progress.generated.json",self.p),
                    ("recovery/recipes.generated.json",[self.r] if rows is None else rows)]:
            p=self.root/"catalog"/p;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v))
    def test_version_mismatch_even_all_catalog_pass(self):
        self.write()
        d=a.audit(self.root,"2.11");self.assertEqual(d["gate"],"BLOCKED_VERSION_MISMATCH")
        self.assertFalse(d["camera_execution_permitted"]);self.assertFalse(d["flash_permitted"])
    def test_exact_version_not_owner_proof(self):
        self.write()
        d=a.audit(self.root,"2.12");self.assertEqual(d["gate"],"BLOCKED_OWNER_HARDWARE_UNQUALIFIED")
        self.assertFalse(d["sd_write_permitted"]);self.assertFalse(d["generation_permitted"])
    def test_source_identity(self):
        self.r["source_sha256"]="0"*64;self.write()
        with self.assertRaises(ValueError):a.audit(self.root,"2.11")
    def test_outside_image_and_source(self):
        self.r["plan"]["regions"][0]["address"]=99;self.write()
        with self.assertRaises(ValueError):a.audit(self.root,"2.12")
        self.r["plan"]["regions"][0]["address"]=1
        self.r["plan"]["regions"][0]["source"]["dat_offset"]=a.SOURCE_SIZE
        self.write()
        with self.assertRaises(ValueError):a.audit(self.root,"2.12")
    def test_duplicate_reference(self):
        self.write([self.r,copy.deepcopy(self.r)])
        with self.assertRaises(ValueError):a.audit(self.root,"2.12")
    def test_missing_stage(self):
        self.p["tracks"][0]["stages"].pop();self.write()
        with self.assertRaises(ValueError):a.audit(self.root,"2.12")
if __name__=="__main__":unittest.main()
