import unittest
from decimal import Decimal
from types import SimpleNamespace
from floofywallet.keys import address_from_private
from floofywallet.offline_signing import sign_p2pkh, p2pkh_script, atoms, varint

class OfflineSigningTests(unittest.TestCase):
    def setUp(self):
        self.key = (1).to_bytes(32, 'big')
        self.addr = address_from_private(self.key)
        self.inputs = [SimpleNamespace(txid='11'*32, vout=0, amount=Decimal('3'))]
        self.outputs = [(self.addr, Decimal('2.9'))]

    def test_signed_transaction_serialized(self):
        tx = sign_p2pkh(self.inputs, self.outputs, self.key)
        self.assertEqual(tx[:5], b'\x01\x00\x00\x00\x01')
        self.assertIn(bytes.fromhex('76a914'), tx)

    def test_duplicate_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            sign_p2pkh(self.inputs * 2, self.outputs, self.key)

    def test_fee_required(self):
        with self.assertRaisesRegex(ValueError, 'fee'):
            sign_p2pkh(self.inputs, [(self.addr, Decimal('3'))], self.key)

    def test_non_p2pkh_rejected(self):
        with self.assertRaises(ValueError):
            p2pkh_script('invalid')

    def test_fractional_atomic_rejected(self):
        with self.assertRaises(ValueError):
            atoms(Decimal('0.000000001'))

    def test_varint_boundaries(self):
        self.assertEqual(varint(252), b'\xfc')
        self.assertEqual(varint(253), b'\xfd\xfd\x00')
