import unittest
from decimal import Decimal
from types import SimpleNamespace
from dataclasses import replace
from cryptography.exceptions import InvalidSignature
from floofywallet.keys import address_from_private
from floofywallet.offline_signing import RBF_SEQUENCE, FINAL_SEQUENCE, sign_p2pkh
from floofywallet.send_plan import make_send_plan
from floofywallet.signing_bridge import sign_verified_plan_offline
from floofywallet.signed_tx_audit import audit_signed_p2pkh

class RBFSequenceTests(unittest.TestCase):
    def setUp(self):
        self.key = (1).to_bytes(32, 'big')
        self.owner = address_from_private(self.key)
        self.inputs = [SimpleNamespace(txid=f'{i:064x}', vout=0, amount=Decimal('2')) for i in (1,2)]
        self.plan = make_send_plan(self.inputs, self.owner, Decimal('1'), self.owner, Decimal('2.99'), Decimal('.01'), sequence=RBF_SEQUENCE)
        self.snapshot = tuple((u.txid,u.vout,u.amount) for u in self.inputs)
    def sign(self, plan):
        return sign_verified_plan_offline(plan,self.key,self.owner,verified_snapshot=self.snapshot,current_snapshot=self.snapshot)
    def test_all_inputs_signal_rbf(self):
        raw = self.sign(self.plan)
        pos = 5
        for _ in self.inputs:
            pos += 36
            pos += 1 + raw[pos]
            self.assertEqual(raw[pos:pos+4], b'\xfd\xff\xff\xff')
            pos += 4
        self.assertTrue(audit_signed_p2pkh(raw,self.plan.inputs,self.plan.outputs,self.owner,sequence=RBF_SEQUENCE))
    def test_legacy_default(self):
        raw = self.sign(replace(self.plan,sequence=FINAL_SEQUENCE))
        self.assertTrue(audit_signed_p2pkh(raw,self.plan.inputs,self.plan.outputs,self.owner))
    def test_wrong_expected_sequence(self):
        with self.assertRaisesRegex(ValueError,'sequence'):
            audit_signed_p2pkh(self.sign(self.plan),self.plan.inputs,self.plan.outputs,self.owner)
    def test_sequence_is_signed(self):
        raw = bytearray(self.sign(self.plan)); pos=5
        for _ in self.inputs:
            pos += 36; pos += 1+raw[pos]; raw[pos]=255; pos+=4
        with self.assertRaises(InvalidSignature):
            audit_signed_p2pkh(bytes(raw),self.plan.inputs,self.plan.outputs,self.owner)
    def test_unsupported_sequence(self):
        for seq in (0, -1, True, 0xfffffffe, 2**32):
            with self.subTest(seq=seq), self.assertRaises(ValueError):
                sign_p2pkh(self.inputs,self.plan.outputs,self.key,sequence=seq)
