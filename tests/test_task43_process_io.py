import tempfile, unittest
from pathlib import Path
from native.dli.experiments.task43_process_io import _read_bytes, _stat, snapshot, delta

def stat(pid, faults, start):
    fields=['S']+['0']*19
    fields[9]=str(faults); fields[19]=str(start)
    return str(pid)+' (name with ) parens) '+' '.join(fields)

class ProcessIoTests(unittest.TestCase):
    def test_exact_sum_keeps_faults_separate_from_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for pid,faults,read in [(7,3,400),(2,5,1200)]:
                d=root/str(pid);d.mkdir()
                (d/'stat').write_text(stat(pid,faults,99+pid))
                (d/'io').write_text('rchar: 99\nread_bytes: '+str(read)+'\n')
            result=snapshot([7,2],root)
            self.assertEqual((result['major_faults'],result['read_bytes']),(8,1600))
            self.assertEqual([x['pid'] for x in result['processes']],[2,7])

    def test_missing_process_and_duplicate_ids_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):snapshot([7],Path(tmp))
            with self.assertRaises(ValueError):snapshot([7,7],Path(tmp))

    def test_invalid_or_missing_fields_rejected(self):
        for content in ['rchar: 1\n','read_bytes: -1\n','read_bytes: 1\nread_bytes: 2\n']:
            with self.assertRaises(ValueError): _read_bytes(content)
        with self.assertRaises(ValueError): _stat('1 (bad) S')
        self.assertEqual(_stat(stat(7,3,99)),(3,99))

    def test_delta_rejects_reuse_and_decreasing_counters(self):
        before={'processes':[{'pid':7,'starttime_ticks':99,'major_faults':3,'read_bytes':400}]}
        after={'processes':[{'pid':7,'starttime_ticks':99,'major_faults':5,'read_bytes':600}]}
        self.assertEqual((delta(before,after)['major_faults'],delta(before,after)['read_bytes']),(2,200))
        after['processes'][0]['starttime_ticks']=100
        with self.assertRaises(ValueError): delta(before,after)
        after['processes'][0].update(starttime_ticks=99,read_bytes=399)
        with self.assertRaises(ValueError): delta(before,after)

if __name__ == '__main__':unittest.main()
