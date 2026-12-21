"""Pure guard tests for native post-visibility continuation."""
import unittest
from tools import x100f_post_visibility_audit as p
from tools import x100f_menu_visibility_audit as v
from tools import x100f_film_policy_audit as b

class PostVisibilityTests(unittest.TestCase):
    def test_root_caller_code(self):
        self.assertTrue(p.allowed_code(v.RETURN))
        self.assertTrue(p.allowed_code(p.NOTIFY))
        self.assertTrue(p.allowed_code(p.CONTEXT_GET))
        self.assertFalse(p.allowed_code(p.NEXT_DISPATCH))
        self.assertFalse(p.allowed_code(p.NOTIFY+1))
        self.assertFalse(p.allowed_code(0xc03510))
    def test_copy_code_phase(self):
        self.assertTrue(p.allowed_code(p.COPY_ENTRY,True))
        self.assertFalse(p.allowed_code(p.COPY_ENTRY,False))
        self.assertFalse(p.allowed_code(v.RETURN,True))
        self.assertFalse(p.allowed_code(p.COPY_RANGE[1],True))
    def test_read_scope(self):
        self.assertTrue(p.allowed_read(v.ROOT,4))
        self.assertFalse(p.allowed_read(v.ROOT,1))
        self.assertFalse(p.allowed_read(0x11ac3e1,1))
        self.assertFalse(p.allowed_read(p.COPY_SRC,4))
    def test_copy_reads(self):
        self.assertTrue(p.allowed_read(p.COPY_SRC,4,True))
        self.assertTrue(p.allowed_read(p.COPY_DST-4,4,True))
        self.assertFalse(p.allowed_read(p.COPY_DST-3,4,True))
        self.assertFalse(p.allowed_read(p.COPY_DST,4,True))
        self.assertFalse(p.allowed_read(p.COPY_SRC,0,True))
    def test_empty_flag_only(self):
        self.assertTrue(p.allowed_write(p.FLAG,1,0))
        self.assertFalse(p.allowed_write(p.FLAG,1,1))
        self.assertFalse(p.allowed_write(p.FLAG,4,0))
        self.assertFalse(p.allowed_write(v.ROOT,4,0))
    def test_copy_write_isolation(self):
        self.assertTrue(p.allowed_write(p.COPY_DST,4,1,True))
        self.assertTrue(p.allowed_write(p.COPY_DST+p.COPY_SIZE-4,4,1,True))
        self.assertFalse(p.allowed_write(p.COPY_DST+p.COPY_SIZE-3,4,1,True))
        self.assertFalse(p.allowed_write(p.COPY_DST,4,1,False))
        self.assertFalse(p.allowed_write(p.COPY_SRC,4,1,True))
    def test_stack_and_owner(self):
        self.assertTrue(p.allowed_write(b.STACK,4,1))
        self.assertFalse(p.allowed_write(b.SP,4,1))
        self.assertFalse(p.allowed_write(0x11ac3e1,1,1))
        self.assertFalse(p.allowed_write(0x11ac3e1,1,0))
    def test_fixture_shape(self):
        self.assertEqual(len(p.REPRESENTATIVES),6)
        self.assertEqual(p.COPY_SRC+p.COPY_SIZE,p.COPY_DST)
        self.assertEqual(p.COPY_SIZE,1316)
        self.assertEqual(p.BOUNDARIES[0xc03688],"notification_owner_read_a")
        self.assertEqual(p.BOUNDARIES[p.WRAPPER_RETURN],"root_return_to_wrapper")
        self.assertGreaterEqual(p.LIMIT,1379)

if __name__=="__main__":unittest.main()

