"""Desktop source syntax smoke test; does not require a GUI on CI."""
import ast
from pathlib import Path
import unittest


class DesktopSourceTests(unittest.TestCase):
    def test_desktop_module_parses(self):
        source = (Path(__file__).resolve().parents[1] / "floofywallet" / "desktop.py").read_text(encoding="utf-8")
        ast.parse(source, filename="desktop.py")

    def test_mainnet_welcome_copy(self):
        source = (Path(__file__).resolve().parents[1] / "floofywallet" / "desktop.py").read_text(encoding="utf-8")
        for text in ("Create new wallet", "Import existing wallet (WIF)", "Unlock wallet",
                     "Experimental mainnet release. Not independently audited.",
                     "Your FLOOF, your keys, your future."):
            self.assertIn(text, source)
        for text in ("Create test wallet", "Import test WIF", "No real funds.", "TEST PREVIEW"):
            self.assertNotIn(text, source)


if __name__ == "__main__":
    unittest.main()
