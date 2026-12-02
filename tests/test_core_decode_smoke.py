import unittest
from copy import deepcopy
from decimal import Decimal
from floofywallet.core_decode_smoke import check_decoder, EXPECTED_TXID, EXPECTED_ADDRESS
from floofywallet.core_reader import CoreReadError
from floofywallet.offline_signing import p2pkh_script

class FakeReader:
    def __init__(self):
        self.info = {'chain':'main','initialblockdownload':False}
        self.response = {'txid':EXPECTED_TXID,'size':191,
                         'vin':[{'txid':'ab'*32,'vout':0}],
                         'vout':[{'value':Decimal('1.99000000'),
                                  'scriptPubKey':{'hex':p2pkh_script(EXPECTED_ADDRESS).hex()}}]}
    def blockchain_info(self): return self.info
    def decode_raw_transaction(self, raw):
        assert len(raw)==191
        return self.response

class DecoderSmokeTests(unittest.TestCase):
    def test_expected_fixture(self):
        self.assertEqual(check_decoder(FakeReader()), EXPECTED_TXID)
    def test_bad_txid(self):
        r=FakeReader();r.response['txid']='00'*32
        with self.assertRaises(CoreReadError):check_decoder(r)
    def test_bad_script(self):
        r=FakeReader();r.response['vout'][0]['scriptPubKey']['hex']='00'
        with self.assertRaises(CoreReadError):check_decoder(r)
    def test_wrong_chain(self):
        r=FakeReader();r.info['chain']='test'
        with self.assertRaises(CoreReadError):check_decoder(r)
    def test_wrong_size(self):
        r=FakeReader();r.response['size']=192
        with self.assertRaises(CoreReadError):check_decoder(r)
