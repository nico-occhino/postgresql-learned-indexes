import hashlib
from pathlib import Path
import tempfile
import subprocess
import sys
import unittest
from native.dli.experiments.prepare_mpg_budgets import verified_footprint


def fixture(root,listing='10 ./base/file\n20 ./global/file\n',reported=30):
    nodes=root/'nodes';nodes.mkdir()
    (nodes/'node.F-bytes.txt').write_text(str(reported)+'\n')
    (nodes/'node.snapshot-files.txt').write_text(listing)
    (nodes/'node.snapshot.sha256').write_text('a'*64+'  /outputs/snapshot-node.tar\n')
    (root/'SHA256SUMS').write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  ./nodes/'+p.name+'\n' for p in sorted(nodes.iterdir())))


class FootprintTests(unittest.TestCase):
    def test_isolated_standalone_entrypoint(self):
        script=Path(__file__).resolve().parents[1]/'native/dli/experiments/prepare_mpg_budgets.py'
        result=subprocess.run([sys.executable,'-I',str(script),'--help'],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)

    def test_verified_sum(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);fixture(root)
            self.assertEqual(verified_footprint(root)['bytes'],30)

    def test_unsealed_metadata_rejected(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);fixture(root)
            (root/'nodes/node.F-bytes.txt').write_text('40')
            with self.assertRaisesRegex(ValueError,'altered'):verified_footprint(root)

    def test_wal_or_duplicate_or_mismatched_sum_rejected(self):
        for listing,reported in [('30 ./pg_wal/file\n',30),('10 ./base/a\n20 ./base/a\n',30),('10 ./base/a\n',30)]:
            with self.subTest(listing=listing),tempfile.TemporaryDirectory() as name:
                root=Path(name);fixture(root,listing,reported)
                with self.assertRaises(ValueError):verified_footprint(root)
