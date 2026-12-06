import os
from pathlib import Path
import tarfile
import tempfile
import unittest
from native.dli.experiments.hnsw_query_counter_overlay import apply as counters
from native.dli.experiments.hnsw_stop_overlay import apply


@unittest.skipUnless(os.environ.get('PGVECTOR_SOURCE_TAR'),'requires pinned source archive')
class StopOverlayTests(unittest.TestCase):
    def test_pinned_overlay_and_reject_reapplication(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)
            with tarfile.open(os.environ['PGVECTOR_SOURCE_TAR']) as tar:
                tar.extractall(root,filter='data')
            tree=next(root.iterdir())
            counters(tree);apply(tree)
            source=(tree/'src/hnswscan.c').read_text()
            self.assertIn('so->diag_skipped++;',source)
            self.assertIn('so->diag_exhausted = true;',source)
            self.assertIn('HNSW diagnostic returned=',source)
            self.assertLess(source.index('so->diag_tuple_limit |='),source.index('\t\t\t\tif (pairingheap_is_empty(so->discarded))'))
            with self.assertRaises(ValueError):apply(tree)
