"""Regression guards for offline-signing UI state."""
import unittest
from pathlib import Path

class SigningContextGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (Path(__file__).resolve().parents[1] / 'floofywallet' / 'desktop.py').read_text(encoding="utf-8")
    def test_fee_mode_is_pinned(self):
        self.assertIn('rate = Decimal("0.01000000")', self.source)
    def test_vault_path_is_pinned(self):
        self.assertIn('self.active_vault_path == path', self.source)
    def test_context_rechecked_after_password_dialog(self):
        after = self.source.split('password = self.password_dialog("Confirm send — wallet password")', 1)[1]
        self.assertIn('if password is None or not current():', after.split('wif = decrypt_wif',1)[0])
    def test_button_disabled_during_submission(self):
        self.assertIn('button.setEnabled(False)', self.source)
