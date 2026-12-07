from pathlib import Path
import os
import subprocess
import tempfile
import unittest


class StageIdentityTests(unittest.TestCase):
    def guard(self,submitted,stage):
        path=Path(__file__).resolve().parents[1]/'native/dli/experiments/task43_mpg_eval.pbs'
        line=next(l for l in path.read_text().splitlines() if l.startswith('test "$PBS_O_WORKDIR"'))
        return subprocess.run(['bash','-c',line],env={**os.environ,'PBS_O_WORKDIR':str(submitted),'IN':str(stage)}).returncode

    def test_alias_to_same_directory_is_accepted(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);stage=root/'stage';stage.mkdir();alias=root/'alias';alias.symlink_to(stage,target_is_directory=True)
            self.assertEqual(self.guard(alias,stage),0)

    def test_distinct_directory_is_rejected(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);stage=root/'stage';stage.mkdir();other=root/'other';other.mkdir()
            self.assertNotEqual(self.guard(other,stage),0)
