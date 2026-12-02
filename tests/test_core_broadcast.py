import unittest
from unittest.mock import patch
from decimal import Decimal
from floofywallet.core_broadcast import LocalCoreSender, SubmissionUncertain
from floofywallet.network_params import MAINNET
from floofywallet.offline_signing import dsha
from test_send_end_to_end_offline import EndToEndOfflineSend

class BroadcastTests(unittest.TestCase):
    def setUp(self):
        fixture = EndToEndOfflineSend(); fixture.setUp()
        self.raw, self.plan, self.owner = fixture.sign(), fixture.plan, fixture.address
        self.sender = LocalCoreSender('http://127.0.0.1:6662','test','test')
        self.txid = dsha(self.raw)[::-1].hex()
    def run_case(self, response, genesis=MAINNET.genesis_hash, script='PASS: valid'):
        with patch.object(self.sender,'blockchain_info',return_value={'chain':'main','initialblockdownload':False}), patch('floofywallet.core_broadcast.verify_outpoint_batch'), patch('floofywallet.core_broadcast.validate_signed_with_core',return_value=script), patch.object(self.sender,'_submit_rpc',side_effect=[genesis,response]) as rpc:
            try: return self.sender.submit(self.raw,self.plan,self.owner,Decimal('0.01'))
            finally: self.calls = rpc.call_args_list
    def test_success(self):
        self.assertEqual(self.run_case(self.txid),self.txid)
        self.assertEqual(len(self.calls),2)
    def test_timeout_no_retry(self):
        with self.assertRaises(SubmissionUncertain): self.run_case(TimeoutError())
        self.assertEqual(len(self.calls),2)
    def test_wrong_chain_no_send(self):
        with self.assertRaises(ValueError): self.run_case(self.txid,genesis='wrong')
        self.assertEqual(len(self.calls),1)
    def test_script_failure_no_send(self):
        with self.assertRaises(ValueError): self.run_case(self.txid,script='INCONCLUSIVE')
        self.assertEqual(len(self.calls),1)
    def test_wrong_txid_uncertain(self):
        with self.assertRaises(SubmissionUncertain): self.run_case('wrong')
        self.assertEqual(len(self.calls),2)
