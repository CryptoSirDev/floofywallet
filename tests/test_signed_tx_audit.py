import unittest
from decimal import Decimal
from types import SimpleNamespace
from cryptography.exceptions import InvalidSignature
from floofywallet.keys import address_from_private
from floofywallet.offline_signing import sign_p2pkh
from floofywallet.signed_tx_audit import audit_signed_p2pkh

class SignedTxAuditTests(unittest.TestCase):
    def setUp(self):
        self.key = (1).to_bytes(32, 'big')
        self.addr = address_from_private(self.key)
        self.inputs = [SimpleNamespace(txid=f'{i:064x}', vout=0, amount=Decimal('2')) for i in (1, 2)]
        self.outputs = [(self.addr, Decimal('3.9'))]
        self.raw = sign_p2pkh(self.inputs, self.outputs, self.key)
    def test_valid_two_inputs(self):
        self.assertTrue(audit_signed_p2pkh(self.raw, self.inputs, self.outputs, self.addr))
    def test_truncated(self):
        with self.assertRaises(ValueError): audit_signed_p2pkh(self.raw[:-1], self.inputs, self.outputs, self.addr)
    def test_extra_data(self):
        with self.assertRaises(ValueError): audit_signed_p2pkh(self.raw + b'\x00', self.inputs, self.outputs, self.addr)
    def test_wrong_output(self):
        with self.assertRaises(ValueError): audit_signed_p2pkh(self.raw, self.inputs, [(self.addr, Decimal('3.8'))], self.addr)
    def test_wrong_outpoint(self):
        changed = list(self.inputs)
        changed[0] = SimpleNamespace(txid='ff'*32, vout=0, amount=Decimal('2'))
        with self.assertRaises(ValueError): audit_signed_p2pkh(self.raw, changed, self.outputs, self.addr)
    def test_tampered_signature(self):
        raw = bytearray(self.raw)
        raw[45] ^= 1
        with self.assertRaises((ValueError, InvalidSignature)):
            audit_signed_p2pkh(bytes(raw), self.inputs, self.outputs, self.addr)
