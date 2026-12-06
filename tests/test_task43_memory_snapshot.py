from pathlib import Path
import tempfile
import unittest
from native.dli.experiments.task43_memory_snapshot import snapshot, require_cap


class MemorySnapshotTests(unittest.TestCase):
    def files(self, root, values):
        for name,value in values.items():
            (root/name).write_text(str(value))

    def test_v1_charge_and_swap_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.files(root,{'memory.usage_in_bytes':80,'memory.limit_in_bytes':100,
                'memory.memsw.limit_in_bytes':100,'memory.stat':'total_rss 30\ntotal_cache 50\ntotal_pgmajfault 7\n'})
            observed=snapshot(root)
            self.assertEqual((observed['charged_bytes'],observed['file_cache_bytes'],observed['major_faults']),(80,50,7))
            self.assertIsNone(observed['peak_charged_bytes'])
            self.assertTrue(require_cap(observed,100))
            (root/'memory.memsw.limit_in_bytes').unlink()
            with self.assertRaises(ValueError):
                require_cap(snapshot(root),100)

    def test_v2_unlimited_and_swap_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.files(root,{'memory.current':80,'memory.max':'max','memory.swap.max':0,
                'memory.stat':'anon 20\nfile 60\npgmajfault 5\n'})
            with self.assertRaises(ValueError):
                require_cap(snapshot(root),100)
            (root/'memory.max').write_text('100')
            self.assertTrue(require_cap(snapshot(root),100))
            (root/'memory.swap.max').write_text('100')
            with self.assertRaises(ValueError):
                require_cap(snapshot(root),100)

    def test_malformed_statistics_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.files(root,{'memory.current':80,'memory.max':100,'memory.stat':'anon 1\nanon 2\n'})
            with self.assertRaises(ValueError): snapshot(root)
