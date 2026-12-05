import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from a11_a8_recount import recount_group


class RecountTests(unittest.TestCase):
    def test_independent_work_recall_and_both_counts(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            a8 = root / 'a8'
            run = root / 'a11' / 'run'
            a8.mkdir()
            run.mkdir(parents=True)
            old = []
            hashes = []
            for batch in range(21):
                directory = run / f'batch_{batch:02d}'
                directory.mkdir()
                new = []
                for query in range(1000):
                    old.append(json.dumps(dict(batch=batch, set='test', query=query,
                                               budget=1000, scored=1, recall30_g1=1)))
                    work = 2 if (batch, query) == (3, 4) else 1
                    recall = 2 if (batch, query) == (5, 6) else 1
                    new.append(json.dumps(dict(set='test', query=query, budget=1000,
                                               scored_total=work, recall30_g1=recall)))
                file = directory / 'rows.jsonl'
                file.write_text('\n'.join(new) + '\n')
                digest = hashlib.sha256(file.read_bytes()).hexdigest()
                hashes.append(f'{digest}  run/batch_{batch:02d}/rows.jsonl')
            a8_file = a8 / 'rows.jsonl'
            a8_file.write_text('\n'.join(old) + '\n')
            (a8 / 'SHA256SUMS').write_text(
                f'{hashlib.sha256(a8_file.read_bytes()).hexdigest()}  ./rows.jsonl\n')
            (root / 'a11' / 'SHA256SUMS').write_text('\n'.join(hashes) + '\n')
            part = {'workload': 'W1', 'arm': 'CLI', 'queries': 'all',
                    'job': 'synthetic', 'path': str(run)}
            summary, records = recount_group([part], a8, root)
            self.assertEqual(summary, {'shared_rows': 21000, 'equal_work': 20999,
                                       'equal_recall': 20999, 'equal_rows': 20998})
            self.assertEqual(records[0]['equal_rows'], 20998)


if __name__ == '__main__':
    unittest.main()
