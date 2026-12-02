import unittest
from cryptography.exceptions import InvalidSignature
from types import SimpleNamespace
from floofywallet.core_script_smoke import (
    KEY, FAKE_TXID, AMOUNT, OUTPUT, corrupt_signature, check_negative_result,
)
from floofywallet.offline_signing import sign_p2pkh
from floofywallet.keys import address_from_private
from floofywallet.signed_tx_audit import audit_signed_p2pkh

class NegativeControlTests(unittest.TestCase):
    def setUp(self):
        self.address = address_from_private(KEY)
        self.inputs = [SimpleNamespace(txid=FAKE_TXID, vout=0, amount=AMOUNT)]
        self.outputs = [(self.address, OUTPUT)]
        self.raw = sign_p2pkh(self.inputs, self.outputs, KEY)

    def test_corrupted_signature_is_different_same_length(self):
        changed = bytes.fromhex(corrupt_signature(self.raw.hex()))
        self.assertEqual(len(changed), len(self.raw))
        self.assertNotEqual(changed, self.raw)

    def test_corrupted_signature_fails_local_audit(self):
        with self.assertRaises((ValueError, InvalidSignature)):
            audit_signed_p2pkh(bytes.fromhex(corrupt_signature(self.raw.hex())),
                               self.inputs, self.outputs, self.address)

    def test_negative_control_rejects_complete_true(self):
        self.assertTrue(check_negative_result({'complete': True}).startswith('FAILED:'))

    def test_negative_control_accepts_explicit_rejection(self):
        self.assertTrue(check_negative_result({'complete': False}).startswith('PASS:'))
