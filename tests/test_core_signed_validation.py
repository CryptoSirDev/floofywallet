import unittest
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch
from floofywallet.core_signed_validation import validate_signed_with_core
from floofywallet.keys import address_from_private

ADDRESS = address_from_private((1).to_bytes(32, 'big'))

class SignedValidationTests(unittest.TestCase):
    def test_multiple_prevouts_passed_without_keys(self):
        plan = SimpleNamespace(inputs=(SimpleNamespace(txid='ab'*32, vout=0, amount=Decimal('1.5')),
                                              SimpleNamespace(txid='cd'*32, vout=1, amount=Decimal('2.5'))))
        with patch('floofywallet.core_signed_validation.call_script_check', return_value='PASS: verified') as call:
            result = validate_signed_with_core(object(), b'\x01\x02', plan, ADDRESS)
        self.assertEqual(result, 'PASS: verified')
        self.assertEqual(len(call.call_args.args[2]), 2)
        self.assertEqual(call.call_args.args[2][0]['amount'], 1.5)
    def test_rejects_bad_raw(self):
        with self.assertRaises(ValueError):
            validate_signed_with_core(None, b'', SimpleNamespace(inputs=()), ADDRESS)
    def test_rejects_invalid_txid(self):
        plan = SimpleNamespace(inputs=(SimpleNamespace(txid='bad', vout=0, amount=Decimal('1')),))
        with self.assertRaises(ValueError):
            validate_signed_with_core(None, b'abc', plan, ADDRESS)

if __name__ == '__main__': unittest.main()
