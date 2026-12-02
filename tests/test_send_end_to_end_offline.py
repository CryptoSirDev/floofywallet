"""End-to-end local signing checks using public, fictional inputs only."""
import unittest
from decimal import Decimal
from types import SimpleNamespace

from floofywallet.keys import address_from_private
from floofywallet.send_plan import make_send_plan
from floofywallet.signing_bridge import sign_verified_plan_offline
from floofywallet.signed_fee_check import check_signed_fee
from floofywallet.signed_tx_audit import audit_signed_p2pkh


class EndToEndOfflineSend(unittest.TestCase):
    def setUp(self):
        self.key = (1).to_bytes(32, 'big')
        self.address = address_from_private(self.key)
        self.utxos = [
            SimpleNamespace(txid=f'{i:064x}', vout=0, amount=Decimal('2.0'))
            for i in (1, 2, 3)
        ]
        self.snapshot = tuple((u.txid, u.vout, u.amount) for u in self.utxos)
        self.plan = make_send_plan(
            self.utxos, self.address, Decimal('4.0'), self.address,
            Decimal('1.99'), Decimal('0.01'))

    def sign(self, **kwargs):
        params = dict(verified_snapshot=self.snapshot, current_snapshot=self.snapshot)
        params.update(kwargs)
        return sign_verified_plan_offline(self.plan, self.key, self.address, **params)

    def test_three_inputs_two_outputs_sign_audit_and_fee(self):
        raw = self.sign()
        audit_signed_p2pkh(raw, self.plan.inputs, self.plan.outputs, self.address)
        size, minimum = check_signed_fee(raw, self.plan.fee_atoms, Decimal('0.01'))
        self.assertGreater(size, 400)
        self.assertLessEqual(minimum, self.plan.fee_atoms)

    def test_one_stale_outpoint_rejects_complete_transaction(self):
        altered = list(self.snapshot)
        altered[1] = (altered[1][0], 1, altered[1][2])
        with self.assertRaisesRegex(ValueError, 'stale'):
            self.sign(current_snapshot=tuple(altered))

    def test_one_changed_amount_rejects_complete_transaction(self):
        altered = list(self.snapshot)
        altered[1] = (altered[1][0], altered[1][1], Decimal('1.99'))
        with self.assertRaisesRegex(ValueError, 'stale'):
            self.sign(current_snapshot=tuple(altered))

    def test_signed_size_rejects_insufficient_rate(self):
        raw = self.sign()
        with self.assertRaisesRegex(ValueError, 'below'):
            check_signed_fee(raw, self.plan.fee_atoms, Decimal('100'))
