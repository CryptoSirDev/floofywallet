import unittest
from decimal import Decimal
from types import SimpleNamespace
from floofywallet.keys import address_from_private
from floofywallet.send_plan import make_send_plan
from floofywallet.signing_bridge import sign_verified_plan_offline

class SigningBridgeTests(unittest.TestCase):
    def setUp(self):
        self.key = (1).to_bytes(32, 'big')
        self.owner = address_from_private(self.key)
        self.u = SimpleNamespace(txid='11'*32, vout=0, amount=Decimal('2'))
        self.plan = make_send_plan([self.u], self.owner, Decimal('1'), self.owner,
                                   Decimal('0.99'), Decimal('0.01'))
        self.snapshot = ((self.u.txid, self.u.vout, self.u.amount),)
    def sign(self, **changes):
        args=dict(plan=self.plan, private_key=self.key, owner_address=self.owner,
                  verified_snapshot=self.snapshot, current_snapshot=self.snapshot)
        args.update(changes)
        return sign_verified_plan_offline(**args)
    def test_signs_and_audits_offline(self):
        self.assertGreater(len(self.sign()), 100)
    def test_stale_snapshot_rejected(self):
        with self.assertRaisesRegex(ValueError, 'stale'):
            self.sign(current_snapshot=())
    def test_wrong_key_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Private key'):
            self.sign(private_key=(2).to_bytes(32, 'big'))
    def test_unverified_input_rejected(self):
        with self.assertRaisesRegex(ValueError, 'not Core-verified'):
            self.sign(verified_snapshot=(('22'*32, 0, Decimal('2')),),
                      current_snapshot=(('22'*32, 0, Decimal('2')),))
    def test_duplicate_snapshot_rejected(self):
        with self.assertRaisesRegex(ValueError, 'duplicates'):
            self.sign(verified_snapshot=self.snapshot*2, current_snapshot=self.snapshot*2)
