"""Cryptographic audit of the exact transaction decoded by real FloofyChain Qt.

The outpoint is fictional. This test does not prove spendability or consensus acceptance.
"""
import unittest
from decimal import Decimal
from types import SimpleNamespace
from cryptography.exceptions import InvalidSignature
from floofywallet.signed_tx_audit import audit_signed_p2pkh
from tests.test_core_qt_reference import RAW_HEX, CORE_ADDRESS

class CoreQtSignatureFixtureTests(unittest.TestCase):
    def setUp(self):
        self.raw = bytes.fromhex(RAW_HEX)
        self.inputs = (SimpleNamespace(txid='ab'*32, vout=0, amount=Decimal('2')),)
        self.outputs = ((CORE_ADDRESS, Decimal('1.99')),)

    def test_real_core_fixture_signature_verifies(self):
        self.assertTrue(audit_signed_p2pkh(self.raw, self.inputs, self.outputs, CORE_ADDRESS))

    def test_real_core_fixture_wrong_output_amount_rejected(self):
        with self.assertRaises(ValueError):
            audit_signed_p2pkh(self.raw, self.inputs, ((CORE_ADDRESS, Decimal('1.98')),), CORE_ADDRESS)

    def test_real_core_fixture_mutated_signature_rejected(self):
        corrupted = bytearray(self.raw)
        corrupted[49] ^= 1
        with self.assertRaises((ValueError, InvalidSignature)):
            audit_signed_p2pkh(bytes(corrupted), self.inputs, self.outputs, CORE_ADDRESS)
