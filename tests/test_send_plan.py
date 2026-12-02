import unittest
from decimal import Decimal
from types import SimpleNamespace
from floofywallet.send_plan import make_send_plan
from floofywallet.base58check import encode
from floofywallet.network_params import MAINNET

class SendPlanTests(unittest.TestCase):
    def setUp(self):
        self.addr = encode(bytes([MAINNET.p2pkh_prefix]) + bytes.fromhex('11'*20))
        self.other = encode(bytes([MAINNET.p2pkh_prefix]) + bytes.fromhex('22'*20))
        self.u = SimpleNamespace(txid='ab'*32, vout=0, amount=Decimal('2'))
    def plan(self, **kw):
        args=dict(selected=[self.u], destination=self.other, amount=Decimal('1'), change_address=self.addr, change=Decimal('0.99'), expected_fee=Decimal('0.01'))
        args.update(kw)
        return make_send_plan(**args)
    def test_balanced(self):
        self.assertEqual(self.plan().fee_atoms,1000000)
    def test_fee_mismatch(self):
        with self.assertRaises(ValueError): self.plan(change=Decimal('0.98'))
    def test_duplicate(self):
        with self.assertRaises(ValueError): self.plan(selected=[self.u,self.u])
    def test_zero_change(self):
        self.assertEqual(len(self.plan(change=Decimal('0'),expected_fee=Decimal('1')).outputs),1)
    def test_bad_address(self):
        with self.assertRaises(ValueError): self.plan(destination='invalid')
