"""Cross-check against the exact decoderawtransaction output reported by Core Qt.
This is a fictional outpoint, not a network acceptance or spend test.
"""
import unittest
from decimal import Decimal
from floofywallet.offline_signing import dsha, p2pkh_script, atoms

RAW_HEX = ('0100000001' + 'ab'*32 + '000000006a473044022072997132ec8c850b08c91524ed377877e41acab75c3929f7ff1cde001d799d3d022062fa91b02114f060e05764a177c92e71f69363e06ccca988017d56ced789003601210279be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798ffffffff01c07fdc0b000000001976a914751e76e8199196d454941c45d1b3a323f1433bd688ac00000000')
TXID = 'a5eb17b35c3256fe3d648a22d7371698d6cbb263add9270d2401cb8d17c59d23'
ADDRESS = 'FGWP1xKhDP5RmV525TmUoEwX9mTZwp3sJn'

class CoreQtReference(unittest.TestCase):
    def test_txid_matches_actual_core_qt(self):
        raw = bytes.fromhex(RAW_HEX)
        self.assertEqual(len(raw), 191)
        self.assertEqual(dsha(raw)[::-1].hex(), TXID)

    def test_output_matches_actual_core_qt(self):
        raw = bytes.fromhex(RAW_HEX)
        output = atoms(Decimal('1.99000000')).to_bytes(8, 'little') + bytes([25]) + p2pkh_script(ADDRESS)
        self.assertEqual(raw[-(len(output)+4):-4], output)
