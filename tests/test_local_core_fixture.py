import unittest
from unittest.mock import Mock
from check_local_core import make_fixture
from floofywallet.offline_signing import dsha, p2pkh_script
from floofywallet.core_tx_compat import compare_core_decoding


class FixtureTests(unittest.TestCase):
    def test_fixture_audits_against_mock_core(self):
        raw, inputs, outputs, address = make_fixture()
        reader = Mock()
        reader.decode_raw_transaction.return_value = {
            'txid': dsha(raw)[::-1].hex(),
            'vin': [{'txid': inputs[0].txid, 'vout': inputs[0].vout}],
            'vout': [{'value': 1.99, 'scriptPubKey': {'hex': p2pkh_script(address).hex()}}],
        }
        self.assertEqual(compare_core_decoding(reader, raw, inputs, outputs, address), dsha(raw)[::-1].hex())
        reader.decode_raw_transaction.assert_called_once_with(raw)

    def test_fixture_is_repeatable_except_ecdsa_signature(self):
        _, inputs, outputs, address = make_fixture()
        self.assertEqual(inputs[0].txid, 'ab' * 32)
        self.assertEqual(outputs[0][0], address)
