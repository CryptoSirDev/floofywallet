import unittest
from decimal import Decimal
from floofywallet.signed_fee_check import check_signed_fee

class SignedFeeCheckTests(unittest.TestCase):
    def test_exact_fee(self):
        self.assertEqual(check_signed_fee(b'0' * 250, 250000, Decimal('0.01000000')), (250, 250000))
    def test_ceil_fractional_atoms(self):
        self.assertEqual(check_signed_fee(b'0' * 101, 102, Decimal('0.00001001')), (101, 102))
    def test_underpayment_rejected(self):
        with self.assertRaisesRegex(ValueError, 'below'):
            check_signed_fee(b'0' * 250, 249999, Decimal('0.01000000'))
    def test_invalid_rate_rejected(self):
        for rate in (Decimal('NaN'), Decimal('0'), Decimal('-1')):
            with self.subTest(rate=str(rate)), self.assertRaises(ValueError):
                check_signed_fee(b'0' * 250, 250000, rate)
    def test_invalid_fee_rejected(self):
        with self.assertRaises(ValueError):
            check_signed_fee(b'0', True, Decimal('0.01'))
