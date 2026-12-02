import unittest
from pathlib import Path

class OfflineSigningUiSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (Path(__file__).resolve().parents[1] / 'floofywallet' / 'desktop.py').read_text(encoding="utf-8")
    def test_bridge_is_called(self):
        self.assertIn('raw = sign_verified_plan_offline(', self.source)
    def test_stale_revision_rejected(self):
        self.assertIn('self.utxo_revision == revision', self.source)
    def test_vault_reauthentication(self):
        self.assertIn('decrypt_wif(load_vault(path), password)', self.source)
    def test_button_disabled_during_submission(self):
        self.assertIn('button.setEnabled(False)', self.source)
