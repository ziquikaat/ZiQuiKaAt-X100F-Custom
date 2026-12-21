import copy, unittest
from tools.build_x100f_community_presets import normalize,ADAPT
from standalone.recipe_pack import encode_record
def fixture():
    url="https://fujixweekly.com/example/"
    r={"v":1,"hash":"example","name":"Test source","source_url":url,"sensors":["X-Trans III"],
       "source_attribution":"Fuji X Weekly","film_simulation":"Classic Chrome","dynamic_range":"DR200",
       "highlight":-2,"shadow":1,"color":3,"sharpness":-2,"high_iso_nr":-4,
       "grain_roughness":"Weak","white_balance":"Daylight","white_balance_red":4,"white_balance_blue":-5,
       "clarity":0,"d_range_priority":"Off"}
    return {"reviewed":True,"source_attribution":"Fuji X Weekly","name":r["name"],"source_url":url,"sensors":r["sensors"],"film_sim":r["film_simulation"],"ofr":r}
class CommunityPresets(unittest.TestCase):
    def test_strict_pack(self):
        r,_=normalize(fixture(),{3200,5000});r["id"]=8
        self.assertEqual(len(encode_record(r)),96)
    def test_kelvin_preserved_staged(self):
        x=fixture();x["ofr"].update(white_balance="Kelvin",wb_kelvin=3200)
        r,_=normalize(x,{3200,5000})
        self.assertEqual(r["settings"]["white_balance"]["kelvin"],3200)
        self.assertFalse(r["settings"]["portable_complete"])
    def test_shift_preserved_staged(self):
        x=fixture();x["ofr"]["white_balance_blue"]=-9
        r,_=normalize(x,{5000})
        self.assertEqual(r["settings"]["white_balance"]["B"],-9)
        self.assertFalse(r["settings"]["portable_complete"])
    def test_reject_non_discrete_kelvin(self):
        x=fixture();x["ofr"].update(white_balance="Kelvin",wb_kelvin=3250)
        with self.assertRaises(ValueError):normalize(x,{3200,5000})
    def test_no_missing_features_except_explicit_adaptation(self):
        x=fixture();x["ofr"]["clarity"]=3
        with self.assertRaises(ValueError):normalize(x,{5000})
        url=next(iter(ADAPT));x["source_url"]=x["ofr"]["source_url"]=url
        r,_=normalize(x,{5000})
        self.assertEqual(r["settings"]["compatibility"],"adapted_missing_features")
        self.assertEqual(r["settings"]["adaptation_notes"]["clarity"]["source"],3)
    def test_no_custom_or_wrong_model(self):
        x=fixture();x["ofr"]["white_balance"]="Custom 1"
        with self.assertRaises(KeyError):normalize(x,{5000})
        x=fixture();x["film_sim"]=x["ofr"]["film_simulation"]="Classic Negative"
        with self.assertRaises(KeyError):normalize(x,{5000})
    def test_no_camera_apply(self):
        r,_=normalize(fixture(),{5000})
        self.assertIs(r["settings"]["camera_apply_authorized"],False)
        self.assertEqual(r["settings"]["native_apply_status"],"not_qualified")

