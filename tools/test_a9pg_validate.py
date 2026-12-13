import hashlib
from pathlib import Path
import tempfile
import unittest

import numpy as np

from a9pg_validate import replay


class Validation(unittest.TestCase):
    def test_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            batches = []
            for b in range(21):
                folder = root / f'batch_{b:02d}'
                folder.mkdir()
                ins = np.arange(1, 31) if not b else np.array([30+b])
                dels = np.array([b]) if b else np.array([])
                ins.astype('<u4').tofile(folder / 'insert.u32')
                dels.astype('<u4').tofile(folder / 'delete.u32')
                active = np.arange(b+1, b+31, dtype='<u4')
                active.astype('<u8').tofile(folder / 'gold')
                np.array([0, 30], dtype='<u8').tofile(folder / 'offsets')
                panel = dict(n=1, queries='test.queries.f32', stored_gold=f'{folder.name}/gold',
                             tie=f'{folder.name}/gold', tie_offsets=f'{folder.name}/offsets')
                batches.append(dict(index=b, inserts=len(ins), deletes=len(dels), live_count=30,
                                    live_sha256=hashlib.sha256(active.tobytes()).hexdigest(),
                                    sets={'test': panel}))
            replay(root, dict(batches=batches), 50, 1)
            batches[5]['live_sha256'] = 'corrupt'
            with self.assertRaisesRegex(ValueError, 'live 5'):
                replay(root, dict(batches=batches), 50, 1)
