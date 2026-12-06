import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest

from native.dli.experiments.audit_fpg_timing_failure import audit


class TimingFailureAuditTests(unittest.TestCase):
    def fixture(self, root):
        (root/'run/W1').mkdir(parents=True)
        base = dict(workload='W1', arm='hnsw', batch=0, set='val_cor_0.01', query=0)
        records = {
            'run/W1/coverage.jsonl': [{**base, 'pass': False, 'raw_count': 99,
                                      'missing_gold_ids': [1], 'gold_count': 30}],
            'run/W1/oracle.jsonl': [{**base, 'ids': list(range(1,31))}],
            'run/W1/batches.jsonl': [{'arm':'hnsw', 'batch':0, 'live_count':100}],
            'run/W1/rows.jsonl': [], 'run/W1/runtime.jsonl': [],
        }
        for name, rows in records.items():
            (root/name).write_text(''.join(json.dumps(r)+'\n' for r in rows))
        (root/'config.json').write_text(json.dumps({'grids':{'hnsw':[80,1000]}}))
        (root/'server.log').write_text('database system is shut down\n')
        files = sorted(p for p in root.rglob('*') if p.is_file())
        (root/'SHA256SUMS').write_text(''.join(
            hashlib.sha256(p.read_bytes()).hexdigest()+'  ./'+p.relative_to(root).as_posix()+'\n'
            for p in files))
        source = b'if (sc->distance < so->previousDistance)\ncontinue;\n'
        tarpath = root/'source.tar.gz'
        with tarfile.open(tarpath,'w:gz') as tar:
            member = tarfile.TarInfo('pgvector/src/hnswscan.c')
            member.size = len(source)
            tar.addfile(member,io.BytesIO(source))
        return tarpath

    def test_integrity_pass_does_not_accept_coverage_failure(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            result = audit(root,self.fixture(root))
            self.assertTrue(result['checksums_pass'])
            self.assertFalse(result['complete_timing_projection_available'])
            self.assertEqual(result['coverage_passed'],0)
            self.assertEqual(result['failures'][0]['missing_gold_ids'],[1])
            self.assertTrue(result['verdict'].startswith('STOP'))

    def test_rejects_modified_evidence(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            tarpath = self.fixture(root)
            (root/'run/W1/coverage.jsonl').write_text('{}\n')
            with self.assertRaisesRegex(ValueError,'checksum'):
                audit(root,tarpath)

    def test_rejects_path_outside_archive(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            tarpath = self.fixture(root)
            with (root/'SHA256SUMS').open('a') as f:
                f.write('0'*64+'  ../outside\n')
            with self.assertRaisesRegex(ValueError,'unsafe'):
                audit(root,tarpath)
