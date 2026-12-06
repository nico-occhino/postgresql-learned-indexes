import tempfile
from pathlib import Path
import unittest
from native.dli.experiments.validate_fpg_runtime_build import admit,digest


class RuntimeReceiptTests(unittest.TestCase):
    def test_complete_receipt_then_tamper(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)
            files={'runtime.tar.gz':b'fixture archive','build-environment.txt':b'glibc 2.43\npostgres (PostgreSQL) 18.6\n',
                   'glibc-requirements.txt':b'runtime/bin/postgres\n (GLIBC_2.43) memcpy\n'}
            for entry in ('configure.log','postgresql-build.log','postgresql-install.log','extensions-build.log','extensions-install.log'):
                files[entry]=b'fixture log'
            names=['runtime/bin/postgres','runtime/bin/pg_config']+['runtime/lib/postgresql/'+x+'.so' for x in ('vector','lmi','task43_counter')]
            files['binaries.sha256']=''.join('a'*64+'  '+n+'\n' for n in names).encode()
            for n,data in files.items():(root/n).write_bytes(data)
            (root/'SHA256SUMS').write_text(''.join(digest(root/n)+'  '+n+'\n' for n in files))
            self.assertTrue(admit(root)['build_archive_pass'])
            self.assertTrue(admit(root)['native_smoke_pending'])
            (root/'runtime.tar.gz').write_bytes(b'tampered')
            with self.assertRaises(ValueError):admit(root)
