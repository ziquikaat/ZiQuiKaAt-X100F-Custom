import copy
import struct
import unittest
import zlib
from recipe_pack import pack, HEADER, RECORD

def recipe(i, film="PROVIA", color=0, mode="AUTO", kelvin=None, red=-2, blue=1):
    return {"id":i,"name":"Recipe "+str(i),"settings":{
        "schema":"ziquikaat.x100f.recipe.v1","portable_complete":True,
        "unresolved_fields":[],"camera_apply_authorized":False,
        "film_simulation":film,"dynamic_range":100,"grain_effect":"OFF",
        "highlight_tone":0,"shadow_tone":0,"color":color,"sharpness":0,
        "noise_reduction":0,"white_balance":{"mode":mode,"kelvin":kelvin,"R":red,"B":blue}}}

class PackTests(unittest.TestCase):
    def test_full_capacity_and_independent_wb(self):
        rs=[recipe(i,red=(i%13)-6) for i in range(1,256)]
        raw=pack(rs,255)
        self.assertEqual(len(raw),24496)
        self.assertEqual(struct.unpack("<4sIHBB",raw[:12]),(b"ZQF1",1,255,255,0))
        self.assertEqual(struct.unpack_from("<I",raw,12)[0],zlib.crc32(raw[:12]+raw[16:]))
        for i,r in enumerate(rs):
            self.assertEqual(raw[HEADER+i*RECORD],r["id"])
            self.assertEqual(raw[HEADER+i*RECORD+10]-8,r["settings"]["white_balance"]["R"])
    def test_mono_kelvin(self):
        raw=pack([recipe(1,film="ACROS",color=None,mode="KELVIN",kelvin=5000)],1)
        self.assertEqual(raw[17],11)
        self.assertEqual(raw[23],255)
        self.assertEqual(struct.unpack_from("<H",raw,28)[0],5000)
    def test_negative(self):
        rs=[recipe(1),recipe(2,"ACROS",None),recipe(3,mode="KELVIN",kelvin=5000)]
        cases=[lambda a:a[0]["settings"]["white_balance"].update(R=7),
               lambda a:a[0]["settings"].update(portable_complete=False),
               lambda a:a[0]["settings"].update(camera_apply_authorized=True),
               lambda a:a[1].update(id=1),
               lambda a:a[1]["settings"].update(color=0),
               lambda a:a[2]["settings"]["white_balance"].update(kelvin=4500),
               lambda a:a[0].update(name="a"*81),
               lambda a:a[0]["settings"].update(dynamic_range=True),
               lambda a:a[0]["settings"].update(unresolved_fields=["unknown"])]
        for alter in cases:
            with self.subTest(alter=alter):
                changed=copy.deepcopy(rs);alter(changed)
                with self.assertRaises(ValueError):pack(changed)
        with self.assertRaises(ValueError):pack(rs,4)
if __name__=="__main__":unittest.main()
