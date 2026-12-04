import hashlib
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from native.dli.experiments.ivfflat_query_counter_overlay import apply


class IvfOverlayTests(unittest.TestCase):
    def test_mixed_source_profiles_fail_before_write(self):
        names = ("ivfscan.c", "ivfflat.c", "ivfflat.h")
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "src"
            src.mkdir()
            for name in names:
                (src / name).write_bytes(b"old")
            (src / names[1]).write_bytes(b"new")
            old = {name: hashlib.sha256(b"old").hexdigest() for name in names}
            new = {name: hashlib.sha256(b"new").hexdigest() for name in names}
            with patch("native.dli.experiments.ivfflat_query_counter_overlay.PINS", old), \
                 patch("native.dli.experiments.ivfflat_query_counter_overlay.DLI_BEST_PINS", new):
                with self.assertRaises(ValueError):
                    apply(d)
            self.assertEqual((src / names[1]).read_bytes(), b"new")

    def test_unknown_sources_fail_before_write(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "src"
            src.mkdir()
            for name in ("ivfscan.c", "ivfflat.c", "ivfflat.h"):
                (src / name).write_text("untrusted")
            with self.assertRaises(ValueError):
                apply(d)
            self.assertTrue(all(x.read_text() == "untrusted" for x in src.iterdir()))


if __name__ == "__main__":
    unittest.main()
