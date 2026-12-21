import unittest
from tools.x100f_preload_transaction_model import Adapter,CacheReceipt,Outcome,Receipt,State,transact

class SyntheticAdapter:
    def __init__(self,mask=3,core=0,fail=None,mode=None):
        self.state=State(77,mask,core,True)
        self.fail=fail;self.mode=mode;self.calls=[];self.index=0
    def _fault(self,name):
        self.index+=1;self.calls.append(name)
        if self.fail==self.index:
            if self.mode=="exception":raise RuntimeError("injected")
            return self.mode
    def observe(self):
        f=self._fault("observe")
        if f=="owner":return State(88,self.state.mask,self.state.core,True)
        if f=="uncontrolled":return State(77,self.state.mask,self.state.core,False)
        if f=="wrong_core":return State(77,self.state.mask,1-self.state.core,True)
        if f=="wrong_mask":return State(77,3,self.state.core,True)
        if f=="unknown":return None
        return self.state
    def set_affinity(self,mask):
        f=self._fault("set:"+str(mask))
        if f=="reject":return Receipt.REJECTED
        if f=="unknown":return Receipt.UNKNOWN
        self.state=State(77,mask,0 if mask&1 else 1,True)
        if f=="partial_reject":return Receipt.REJECTED
        if f=="no_effect":self.state=State(77,3,0,True)
        return Receipt.OK
    def publish_cache(self,core):
        f=self._fault("cache:"+str(core))
        if f=="reject":return CacheReceipt(Receipt.REJECTED,77,core,False)
        if f=="unknown":return CacheReceipt(Receipt.UNKNOWN,77,core,False)
        if f=="missing":return None
        return CacheReceipt(Receipt.OK,88 if f=="owner" else 77,
                            1-core if f=="wrong_core" else core,f!="no_barrier")

class PreloadTransactionModelTests(unittest.TestCase):
    def run_case(self,mask=3,core=0,fail=None,mode=None):
        a=SyntheticAdapter(mask,core,fail,mode);r=transact(a)
        self.assertFalse(r.actual_handoff_permitted)
        return a,r
    def test_nominal_all_legal_initial_masks(self):
        for mask,core in [(1,0),(2,1),(3,0),(3,1)]:
            with self.subTest(mask=mask,core=core):
                a,r=self.run_case(mask,core)
                self.assertEqual(r.result,"MODEL_READY")
                self.assertTrue(r.original_mask_restored)
                self.assertTrue(r.modeled_publication_complete)
                self.assertEqual(a.state.mask,mask)
                self.assertEqual([c for c in a.calls if c.startswith("cache:")],["cache:0","cache:1"])
    def test_initial_zero_mask_refused(self):
        a,r=self.run_case(0)
        self.assertEqual(r.result,"REFUSED");self.assertEqual(a.calls,["observe"])
    def test_initial_core_not_allowed_refused(self):
        a,r=self.run_case(1,1)
        self.assertEqual(r.result,"REFUSED");self.assertEqual(a.calls,["observe"])
    def test_initial_owner_uncontrolled_refused(self):
        a,r=self.run_case(fail=1,mode="uncontrolled")
        self.assertEqual(r.result,"REFUSED");self.assertEqual(a.calls,["observe"])
    def test_first_affinity_reject(self):
        a,r=self.run_case(fail=2,mode="reject")
        self.assertEqual(r.result,"REJECTED_RESTORED")
        self.assertEqual(a.calls,["observe","set:1","observe"])
    def test_partial_affinity_reject_must_restore(self):
        for fail in (2,5):
            with self.subTest(fail=fail):
                a,r=self.run_case(fail=fail,mode="partial_reject")
                self.assertEqual(r.result,"REJECTED_RESTORED")
                self.assertEqual(a.state.mask,3)
                self.assertFalse(r.modeled_publication_complete)
    def test_cache_rejection_rolls_back(self):
        for fail in (4,7):
            with self.subTest(fail=fail):
                a,r=self.run_case(fail=fail,mode="reject")
                self.assertEqual(r.result,"REJECTED_RESTORED");self.assertEqual(a.state.mask,3)
    def test_wrong_mask_and_wrong_core_restore(self):
        for fail,mode in [(2,"no_effect"),(3,"wrong_core"),(6,"wrong_core")]:
            with self.subTest(fail=fail):
                a,r=self.run_case(fail=fail,mode=mode)
                self.assertEqual(r.result,"REJECTED_RESTORED");self.assertEqual(a.state.mask,3)
    def test_cache_proof_required(self):
        for fail in (4,7):
            for mode in ("no_barrier","wrong_core"):
                with self.subTest(fail=fail,mode=mode):
                    a,r=self.run_case(fail=fail,mode=mode)
                    self.assertEqual(r.result,"REJECTED_RESTORED");self.assertEqual(a.state.mask,3)
    def test_cache_owner_mismatch_never_restores_blindly(self):
        for fail in (4,7):
            with self.subTest(fail=fail):
                a,r=self.run_case(fail=fail,mode="owner")
                self.assertEqual(r.result,"UNCERTAIN_STOP");self.assertEqual(len(a.calls),fail)
    def test_unknown_or_exception_never_continues(self):
        for fail in range(1,10):
            for mode in ("unknown","exception"):
                with self.subTest(fail=fail,mode=mode):
                    a,r=self.run_case(fail=fail,mode=mode)
                    self.assertFalse(r.modeled_publication_complete)
                    self.assertEqual(len(a.calls),fail)
                    self.assertEqual(r.result,"REFUSED" if fail==1 else "UNCERTAIN_STOP")
    def test_readback_ownership_loss_stops(self):
        for fail in (3,6,9):
            for mode in ("owner","uncontrolled"):
                with self.subTest(fail=fail,mode=mode):
                    a,r=self.run_case(fail=fail,mode=mode)
                    self.assertEqual(r.result,"UNCERTAIN_STOP");self.assertEqual(len(a.calls),fail)
    def test_final_restore_reject_never_handoff(self):
        a,r=self.run_case(fail=8,mode="reject")
        self.assertEqual(r.result,"UNCERTAIN_STOP");self.assertEqual(len(a.calls),8)
    def test_final_restore_readback_not_original_stops(self):
        a,r=self.run_case(mask=1,fail=8,mode="no_effect")
        self.assertEqual(r.result,"UNCERTAIN_STOP");self.assertEqual(len(a.calls),9)
    def test_missing_cache_receipt_stops(self):
        a,r=self.run_case(fail=4,mode="missing")
        self.assertEqual(r.result,"UNCERTAIN_STOP");self.assertEqual(len(a.calls),4)
    def test_rollback_unknown_never_retries(self):
        a=SyntheticAdapter(fail=4,mode="reject")
        original=a.set_affinity
        def fail_restore(mask):
            if mask==3:
                a.calls.append("set:3");return Receipt.UNKNOWN
            return original(mask)
        a.set_affinity=fail_restore
        r=transact(a);self.assertEqual(r.result,"UNCERTAIN_STOP")
        self.assertEqual(a.calls[-1],"set:3");self.assertEqual(a.calls.count("set:3"),1)
        self.assertFalse(r.actual_handoff_permitted)
if __name__=="__main__":unittest.main()
