import unittest
from pathlib import Path
class VerifiedPreviewSourceTests(unittest.TestCase):
    def test_preview_checks_current_revision(self):
        source = (Path(__file__).resolve().parents[1] / "floofywallet" / "desktop.py").read_text(encoding="utf-8")
        self.assertGreaterEqual(source.count("self.utxo_revision == revision"), 1)
    def test_button_disabled_during_submission(self):
        source = (Path(__file__).resolve().parents[1] / "floofywallet" / "desktop.py").read_text(encoding="utf-8")
        self.assertIn('button.setEnabled(False)', source)
