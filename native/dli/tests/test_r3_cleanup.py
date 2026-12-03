import io, json, unittest
from native.dli.experiments.r3_validation import reconcile_constant_r_cleanup

class Cursor:
    def __init__(self, value): self.value=value
    def fetchone(self): return ({'buffer_live':self.value,'levels':[]},)

class DB:
    def __init__(self, counts): self.counts=iter(counts); self.vacuums=0
    def execute(self, query):
        if query.startswith('VACUUM'):
            self.vacuums+=1
            return None
        return Cursor(next(self.counts))

class CleanupTests(unittest.TestCase):
    def test_equal_counts(self):
        db=DB([10]); out=io.StringIO()
        reconcile_constant_r_cleanup(db,10,{'arm':'e1','batch':1},out)
        self.assertFalse(json.loads(out.getvalue())['vacuum_retried']); self.assertEqual(db.vacuums,0)
    def test_retry_resolves(self):
        db=DB([12,10]); out=io.StringIO()
        reconcile_constant_r_cleanup(db,10,{'arm':'e1','batch':1},out)
        self.assertTrue(json.loads(out.getvalue())['vacuum_retried']); self.assertEqual(db.vacuums,1)
    def test_retry_fails_closed(self):
        db=DB([12,11]); out=io.StringIO()
        with self.assertRaises(ValueError): reconcile_constant_r_cleanup(db,10,{},out)
        self.assertEqual(db.vacuums,1)
    def test_shortage_fails_without_retry(self):
        db=DB([9]); out=io.StringIO()
        with self.assertRaises(ValueError): reconcile_constant_r_cleanup(db,10,{},out)
        self.assertEqual(db.vacuums,0)

if __name__=='__main__': unittest.main()
