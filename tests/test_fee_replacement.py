import unittest
from decimal import Decimal as D
from dataclasses import replace
from types import SimpleNamespace
from floofywallet.keys import address_from_private
from floofywallet.offline_signing import sign_p2pkh, RBF_SEQUENCE, FINAL_SEQUENCE
from floofywallet.send_plan import make_send_plan
from floofywallet.fee_replacement import plan_fee_replacement

class FeeReplacementTests(unittest.TestCase):
    def setUp(self):
        self.key = (1).to_bytes(32,'big')
        self.owner = address_from_private(self.key)
        self.dest = address_from_private((2).to_bytes(32,'big'))
        self.inputs = [SimpleNamespace(txid='ab'*32,vout=0,amount=D('10'))]
        self.plan = make_send_plan(self.inputs,self.dest,D('5'),self.owner,D('4.99'),D('.01'),sequence=RBF_SEQUENCE)
        self.raw = sign_p2pkh(self.plan.inputs,self.plan.outputs,self.key,sequence=RBF_SEQUENCE)
    def bump(self, fee=D('.02'), plan=None, raw=None, cap=D('.1')):
        return plan_fee_replacement(plan or self.plan,raw if raw is not None else self.raw,self.owner,fee,D('.0001'),max_fee=cap)
    def test_preserves_payment(self):
        p=self.bump()
        self.assertEqual(p.inputs,self.plan.inputs)
        self.assertEqual(p.outputs,((self.dest,D('5')),(self.owner,D('4.98'))))
        self.assertEqual(p.fee_atoms,2000000)
        self.assertEqual(p.sequence,RBF_SEQUENCE)
    def test_legacy_rejected(self):
        with self.assertRaises(ValueError): self.bump(plan=replace(self.plan,sequence=FINAL_SEQUENCE))
    def test_fee_bounds(self):
        for fee in (D('.01'),D('.01000001'),D('.2')):
            with self.subTest(fee=fee), self.assertRaises(ValueError): self.bump(fee)
    def test_dust(self):
        with self.assertRaises(ValueError): self.bump(D('5'),cap=D('6'))
    def test_accounting(self):
        with self.assertRaises(ValueError): self.bump(plan=replace(self.plan,fee_atoms=1))
    def test_tampered_raw(self):
        with self.assertRaises(ValueError): self.bump(raw=self.raw[:-1])
    def test_no_change(self):
        with self.assertRaises(ValueError): self.bump(plan=replace(self.plan,outputs=self.plan.outputs[:1]))
