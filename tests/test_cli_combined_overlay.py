from pathlib import Path
import tempfile
import unittest
from native.dli.experiments.cli_combined_overlay import apply


class CombinedOverlayTests(unittest.TestCase):
    def test_wrong_base_is_rejected_without_writing(self):
        with tempfile.TemporaryDirectory() as name:
            tree=Path(name);(tree/'src').mkdir()
            header=tree/'src/lmi_router.h';header.write_text('unrecognised')
            with self.assertRaisesRegex(ValueError,'pinned DLI-best'):
                apply(tree,tree/'missing-source')
            self.assertEqual(header.read_text(),'unrecognised')
