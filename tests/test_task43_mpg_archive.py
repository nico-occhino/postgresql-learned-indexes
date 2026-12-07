import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from native.dli.experiments.validate_mpg_eval_archive import admit


def seal(root):
    files=sorted(p for p in root.rglob('*') if p.is_file() and p.name!='SHA256SUMS')
    (root/'SHA256SUMS').write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  ./'+p.relative_to(root).as_posix()+'\n' for p in files))


def fixture(root):
    (root/'eval').mkdir();(root/'build').mkdir()
    values={'cgroup-host.json':{'limit_verified':True,'requested_bytes':100},
            'cgroup-container.json':{'binding_verified':True,'observation':{'version':1,'memory_limit_bytes':100,'memory_plus_swap_limit_bytes':100}},
            'eval/gate.json':{'pass':True,'inconsistent_rows':0},
            'eval/passes.json':{'arm':'e1','knob':20000,'cgroup_limit_bytes':100,
                               'passes':[{'pass':p,'queries':2,'cgroup_peak':{'samples':1,'charged':40,'anon_plus_shmem':20}} for p in (1,2,3)]}}
    for name,value in values.items():(root/name).write_text(json.dumps(value)+'\n')
    (root/'eval/rows.jsonl').write_text(''.join(json.dumps({'pass':p,'query':q,'consistent':True,'recall30_g1':27,'build_recall30_g1':27})+'\n' for p in (1,2,3) for q in (0,1)))
    (root/'server.log').write_text('database system is shut down\n')
    seal(root)


class ArchiveAdmissionTests(unittest.TestCase):
    def test_complete_known_answer(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);fixture(root)
            self.assertEqual(admit(root,100)['queries_checked'],6)

    def test_missing_query_rejected_even_when_resealed(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);fixture(root)
            p=root/'eval/rows.jsonl';p.write_text('\n'.join(p.read_text().splitlines()[:-1])+'\n');seal(root)
            with self.assertRaisesRegex(ValueError,'missing, duplicate'):
                admit(root,100)

    def test_zero_samples_rejected(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);fixture(root)
            p=root/'eval/passes.json';value=json.loads(p.read_text());value['passes'][0]['cgroup_peak']['samples']=0
            p.write_text(json.dumps(value));seal(root)
            with self.assertRaisesRegex(ValueError,'missing memory sampling'):
                admit(root,100)

    def test_checksum_mismatch_rejected(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);fixture(root);(root/'server.log').write_text('changed')
            with self.assertRaisesRegex(ValueError,'checksum'):
                admit(root,100)
