import tempfile
import unittest
from pathlib import Path
from native.dli.experiments.ivfflat_query_counter_overlay import apply


class IvfOverlayTests(unittest.TestCase):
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
