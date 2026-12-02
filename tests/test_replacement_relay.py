from decimal import Decimal as D
from unittest.mock import Mock
from test_replacement_journal import ReplacementJournalTests
from floofywallet.gateway_client import GatewayReader
from floofywallet.offline_signing import p2pkh_script, dsha
from floofywallet.core_broadcast import SubmissionUncertain, SubmissionRejected, CoreRPCError

class RelayTests(ReplacementJournalTests):
    def relay(self, failure=None, confirmed=False):
        r=GatewayReader(); r.reconciliation_ready=Mock(return_value=True)
        raw=self.sign(self.new); txid=dsha(raw)[::-1].hex()
        r.decode_raw_transaction=Mock(return_value={'txid':txid})
        def request(route, query=None, payload=None):
            if route=='broadcast':
                self.assertEqual(self.j.recovery_raw(txid,self.owner,'test-password'),raw)
                if failure: raise failure
                return txid
            if query['txid']==self.txid: return {'txid':self.txid,'confirmations':1 if confirmed else 0}
            return {'txid':query['txid'],'confirmations':10,'vout':[{'n':0,'value':10,'scriptPubKey':{'hex':p2pkh_script(self.owner).hex()}}]}
        r.request=Mock(side_effect=request)
        return r.submit_replacement(self.txid,self.owner,self.p,self.new,raw,'test-password',self.j,incremental_rate=D('.0001'),max_fee=D('.1'),rate=D('.001'))
    def test_relay_success(self):
        t=self.relay(); self.assertEqual({x.txid:x.state for x in self.j.transactions(self.owner)}[t],'Pending')
    def test_relay_timeout(self):
        with self.assertRaises(SubmissionUncertain): self.relay(TimeoutError())
        self.assertEqual(self.j.available(self.p.inputs),())
    def test_relay_rejection(self):
        with self.assertRaises(SubmissionRejected): self.relay(CoreRPCError(-26))
        self.assertEqual(self.j.available(self.p.inputs),())
    def test_relay_confirmed_parent(self):
        with self.assertRaises(ValueError): self.relay(confirmed=True)
        self.assertEqual(len(self.j.transactions(self.owner)),1)
