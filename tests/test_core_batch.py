import unittest
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock
from floofywallet.core_reader import CoreReadError, verify_outpoint_batch
from floofywallet.base58check import encode
from floofywallet.network_params import MAINNET

class BatchTests(unittest.TestCase):
    def setUp(self):
        self.hash = bytes.fromhex("11" * 20)
        self.address = encode(bytes([MAINNET.p2pkh_prefix]) + self.hash)
        self.script = "76a914" + self.hash.hex() + "88ac"
        self.utxos = tuple(SimpleNamespace(txid=f"{n:064x}", vout=0,
            amount=Decimal("2.00000000")) for n in (1, 2))
        self.reader = Mock()
        self.reader.check_outpoint.return_value = {
            "amount": Decimal("2"), "confirmations": 12,
            "coinbase": False, "script_hex": self.script}

    def test_all_verified(self):
        self.assertEqual(len(verify_outpoint_batch(self.reader, self.utxos, self.address)), 2)
        self.assertEqual(self.reader.check_outpoint.call_count, 2)

    def test_duplicate_rejected(self):
        with self.assertRaisesRegex(CoreReadError, "Duplicate"):
            verify_outpoint_batch(self.reader, [self.utxos[0]] * 2, self.address)

    def test_spent_fails_closed(self):
        self.reader.check_outpoint.side_effect = [
            {"amount": Decimal("2"), "confirmations": 12,
             "coinbase": False, "script_hex": self.script}, None]
        with self.assertRaises(CoreReadError):
            verify_outpoint_batch(self.reader, self.utxos, self.address)

    def test_wrong_script_fails_closed(self):
        self.reader.check_outpoint.return_value["script_hex"] = "00"
        with self.assertRaises(CoreReadError):
            verify_outpoint_batch(self.reader, self.utxos, self.address)

    def test_empty_rejected(self):
        with self.assertRaises(CoreReadError):
            verify_outpoint_batch(self.reader, [], self.address)
