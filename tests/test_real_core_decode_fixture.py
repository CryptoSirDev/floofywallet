"""Real FloofyChain Qt decoderawtransaction output fixture (read-only)."""
import unittest
from decimal import Decimal
from floofywallet.offline_signing import dsha, atoms, p2pkh_script
RAW = bytes.fromhex("0100000001abababababababababababababababababababababababababababababababab000000006a473044022072997132ec8c850b08c91524ed377877e41acab75c3929f7ff1cde001d799d3d022062fa91b02114f060e05764a177c92e71f69363e06ccca988017d56ced789003601210279be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798ffffffff01c07fdc0b000000001976a914751e76e8199196d454941c45d1b3a323f1433bd688ac00000000")
CORE_TXID = "a5eb17b35c3256fe3d648a22d7371698d6cbb263add9270d2401cb8d17c59d23"
CORE_SCRIPT = "76a914751e76e8199196d454941c45d1b3a323f1433bd688ac"
CORE_ADDRESS = "FGWP1xKhDP5RmV525TmUoEwX9mTZwp3sJn"
class RealCoreFixture(unittest.TestCase):
    def test_core_txid_and_size(self):
        self.assertEqual(len(RAW), 191)
        self.assertEqual(dsha(RAW)[::-1].hex(), CORE_TXID)
    def test_core_output_and_address(self):
        self.assertEqual(int.from_bytes(RAW[-38:-30], 'little'), atoms(Decimal('1.99000000')))
        self.assertEqual(RAW[-29:-4].hex(), CORE_SCRIPT)
        self.assertEqual(p2pkh_script(CORE_ADDRESS).hex(), CORE_SCRIPT)
