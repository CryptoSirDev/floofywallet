"""Regression checks for the read-only Core verification UI wiring."""
import unittest
from pathlib import Path

SOURCE = (Path(__file__).resolve().parents[1] / 'floofywallet' / 'desktop.py').read_text(encoding="utf-8")

class CoreSendIntegrationTests(unittest.TestCase):
    def test_core_worker_checks_wallet_script(self):
        self.assertIn('verify_outpoint_batch(reader, self.utxos, self.address)', SOURCE)
        self.assertIn('tuple(self.reported_utxos), self.wallet_address)', SOURCE)

    def test_async_verification_bound_to_snapshot(self):
        self.assertIn('self.core_check_revision == self.utxo_revision', SOURCE)
        self.assertIn('self.core_check_revision = self.utxo_revision', SOURCE)

    def test_refresh_and_lock_invalidate_snapshot(self):
        for marker in ('def lock_wallet(self):', 'def activate_wallet(self, path, address):',
                       'def loaded(self, summary, history, utxos, has_more):'):
            body = SOURCE.split(marker, 1)[1].split('\n    def ', 1)[0]
            self.assertIn('self.utxo_revision += 1', body)

    def test_batch_snapshot_bound_to_full_utxo_set(self):
        self.assertIn('tuple((u.txid, u.vout, u.amount) for u in self.reported_utxos) == snapshot', SOURCE)

    def test_stale_result_status_is_discarded(self):
        self.assertIn('Core result discarded: wallet or UTXOs changed.', SOURCE)

    def test_confirm_send_present(self):
        self.assertIn('Confirm send', SOURCE)

if __name__ == '__main__':
    unittest.main()
