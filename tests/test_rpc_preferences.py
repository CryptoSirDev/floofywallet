"""Desktop must not collect legacy RPC credentials."""
import unittest
from pathlib import Path
SOURCE = (Path(__file__).resolve().parents[1] / "floofywallet" / "desktop.py").read_text(encoding="utf-8")
class RPCPreferenceTests(unittest.TestCase):
    def test_no_legacy_fields(self):
        for name in ("self.core_url", "self.core_user", "self.core_password", "self.rpc_preferences"):
            self.assertNotIn(name, SOURCE)
    def test_no_legacy_persistence(self):
        self.assertNotIn("save_rpc_preferences", SOURCE)
        self.assertNotIn("QSettings", SOURCE)
    def test_gateway_diagnostics(self):
        self.assertIn("CoreDiagnosticWorker()", SOURCE)
        self.assertIn("GatewayReader().blockchain_info()", SOURCE)
