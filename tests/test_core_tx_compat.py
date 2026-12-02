import unittest
from unittest.mock import Mock
from decimal import Decimal
from types import SimpleNamespace
from floofywallet.keys import public_key_from_private
from floofywallet.base58check import encode
from floofywallet.network_params import MAINNET
from floofywallet.offline_signing import sign_p2pkh, dsha, p2pkh_script
from floofywallet.core_reader import CoreReadError, LocalCoreReader
from floofywallet.core_tx_compat import compare_core_decoding
import hashlib

class CoreDecodeTests(unittest.TestCase):
    def setUp(self):
        self.key = bytes.fromhex('01'*32)
        pub = public_key_from_private(self.key, compressed=True)
        h = hashlib.new('ripemd160', hashlib.sha256(pub).digest()).digest()
        self.address = encode(bytes([MAINNET.p2pkh_prefix])+h)
        self.inputs = [SimpleNamespace(txid='ab'*32,vout=1,amount=Decimal('3'))]
        self.outputs = [(self.address, Decimal('2.9'))]
        self.raw = sign_p2pkh(self.inputs,self.outputs,self.key)
        self.decoded = {'txid':dsha(self.raw)[::-1].hex(), 'vin':[{'txid':'ab'*32,'vout':1}], 'vout':[{'value':2.9,'scriptPubKey':{'hex':p2pkh_script(self.address).hex()}}]}
        self.reader=Mock()
        self.reader.decode_raw_transaction.return_value=self.decoded

    def test_valid_decode(self):
        self.assertEqual(compare_core_decoding(self.reader,self.raw,self.inputs,self.outputs,self.address),self.decoded['txid'])
    def test_wrong_txid(self):
        self.decoded['txid']='00'*32
        with self.assertRaises(CoreReadError): compare_core_decoding(self.reader,self.raw,self.inputs,self.outputs,self.address)
    def test_wrong_output(self):
        self.decoded['vout'][0]['value']=2.8
        with self.assertRaises(CoreReadError): compare_core_decoding(self.reader,self.raw,self.inputs,self.outputs,self.address)
    def test_wrong_input(self):
        self.decoded['vin'][0]['vout']=0
        with self.assertRaises(CoreReadError): compare_core_decoding(self.reader,self.raw,self.inputs,self.outputs,self.address)
    def test_missing_vout_rejected(self):
        self.decoded.pop('vout')
        with self.assertRaises(CoreReadError): compare_core_decoding(self.reader,self.raw,self.inputs,self.outputs,self.address)
    def test_invalid_input_shape_rejected(self):
        self.decoded['vin']=[None]
        with self.assertRaises(CoreReadError): compare_core_decoding(self.reader,self.raw,self.inputs,self.outputs,self.address)
    def test_boolean_output_rejected(self):
        self.decoded['vout'][0]['value']=True
        with self.assertRaises(CoreReadError): compare_core_decoding(self.reader,self.raw,self.inputs,self.outputs,self.address)
    def test_invalid_script_shape_rejected(self):
        self.decoded['vout'][0]['scriptPubKey']['hex']=None
        with self.assertRaises(CoreReadError): compare_core_decoding(self.reader,self.raw,self.inputs,self.outputs,self.address)

    def test_rpc_decoder_read_only(self):
        reader=LocalCoreReader('http://127.0.0.1:6662','test','test')
        reader._call=Mock(return_value=self.decoded)
        self.assertEqual(reader.decode_raw_transaction(self.raw),self.decoded)
        reader._call.assert_called_once_with('decoderawtransaction',[self.raw.hex()])
