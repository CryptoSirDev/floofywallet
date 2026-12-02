import unittest
from unittest.mock import patch
from floofywallet.core_multi_script_smoke import build_fixture
from floofywallet.core_script_smoke import corrupt_signature, call_script_check
from floofywallet.signed_tx_audit import audit_signed_p2pkh
from floofywallet.keys import address_from_private
from floofywallet.core_script_smoke import KEY
from decimal import Decimal
from types import SimpleNamespace
import json

class MultiCoreSmokeTests(unittest.TestCase):
    def test_two_distinct_prevouts(self):
        raw, prevtxs = build_fixture()
        self.assertEqual(len(prevtxs), 2)
        self.assertNotEqual(prevtxs[0]['txid'], prevtxs[1]['txid'])
        inputs = [SimpleNamespace(txid=p['txid'], vout=p['vout'], amount=Decimal(str(p['amount']))) for p in prevtxs]
        audit_signed_p2pkh(bytes.fromhex(raw), inputs, [(address_from_private(KEY), Decimal('4.99000000'))], address_from_private(KEY))

    def test_negative_mutation_of_two_input_fixture(self):
        raw, _ = build_fixture()
        self.assertNotEqual(corrupt_signature(raw), raw)

    def test_rpc_receives_both_prevouts(self):
        raw, prevtxs = build_fixture()
        class Response:
            def __enter__(self): return self
            def __exit__(self, *a): pass
            def read(self, n): return json.dumps({'result': {'complete': True, 'hex': raw, 'errors': []}, 'error': None}).encode()
        reader = SimpleNamespace(url='http://127.0.0.1:22555', username='test', password='test', timeout=2)
        def fake_urlopen(req, timeout):
            payload = json.loads(req.data)
            self.assertEqual(payload['method'], 'signrawtransaction')
            self.assertEqual(payload['params'][1], prevtxs)
            self.assertEqual(payload['params'][2], [])
            return Response()
        with patch('floofywallet.core_script_smoke.urlopen', fake_urlopen):
            self.assertTrue(call_script_check(reader, raw, prevtxs).startswith('PASS:'))
