import unittest
from unittest.mock import Mock
from floofywallet.gateway_client import GatewayReader
from floofywallet.core_reader import CoreReadError
from floofywallet.network_params import MAINNET

class GatewayTests(unittest.TestCase):
    def setUp(self):
        self.reader = GatewayReader()
        self.reader.request = Mock()
    def test_routes(self):
        self.reader._call('gettxout',['a'*64,1,True])
        self.reader.request.assert_called_once_with('utxo',{'txid':'a'*64,'vout':1})
    def test_no_generic_rpc(self):
        with self.assertRaises(CoreReadError):
            self.reader._call('dumpprivkey',[])
        self.reader.request.assert_not_called()
    def test_confirmation(self):
        self.reader.request.return_value={'txid':'a'*64,'confirmations':6,'blockhash':'b'*64}
        self.assertEqual(self.reader.transaction_state('a'*64),'Confirmed')
    def test_absence_keeps_reservation(self):
        self.reader.request.side_effect=CoreReadError('offline')
        self.assertIsNone(self.reader.transaction_state('a'*64))
        self.assertFalse(self.reader.rejected_inputs_available('a'*64,'owner',[]))
    def test_unsynced(self):
        self.reader.request.side_effect=[{'chain':'main','blocks':1,'headers':2,'initialblockdownload':False}, MAINNET.genesis_hash]
        self.assertFalse(self.reader.reconciliation_ready())

    def test_correct_genesis(self):
        self.reader.request.side_effect=[{'chain':'main','blocks':2,'headers':2,'initialblockdownload':False}, MAINNET.genesis_hash]
        self.assertTrue(self.reader.reconciliation_ready())
    def test_wrong_genesis(self):
        self.reader.request.side_effect=[{'chain':'main'}, '0'*64]
        with self.assertRaises(CoreReadError):
            self.reader.reconciliation_ready()
    def test_missing_genesis(self):
        self.reader.request.side_effect=[{'chain':'main'}, CoreReadError('offline')]
        with self.assertRaises(CoreReadError):
            self.reader.blockchain_info()
