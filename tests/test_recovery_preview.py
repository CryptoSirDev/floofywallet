from decimal import Decimal as D
from unittest.mock import Mock
import test_replacement_journal as base
from floofywallet.recovery_preview import preview_replacement
from floofywallet.offline_signing import p2pkh_script, RBF_SEQUENCE

class PreviewTests(base.ReplacementJournalTests):
    def preview(self, confirmed=0, destination=None, fee=D('.02')):
        r=Mock(); r.reconciliation_ready.return_value=True
        u=self.p.inputs[0]; dest=self.p.outputs[0][0]
        r.decode_raw_transaction.return_value={'txid':self.txid,'vin':[{'txid':u.txid,'vout':u.vout,'sequence':RBF_SEQUENCE}], 'vout':[{'value':5,'scriptPubKey':{'addresses':[destination or dest]}},{'value':4.99}]}
        r.request.side_effect=lambda route,query: {'txid':self.txid,'confirmations':confirmed} if query['txid']==self.txid else {'txid':u.txid,'confirmations':10,'vout':[{'n':u.vout,'value':10,'scriptPubKey':{'hex':p2pkh_script(self.owner).hex()}}]}
        return preview_replacement(r,self.j,self.txid,self.owner,'test-password',fee)
    def test_preview_matches_original(self):
        self.assertEqual(self.preview(),(self.p,self.new))
        self.assertEqual(len(self.j.transactions(self.owner)),1)
    def test_confirmed_refused(self):
        with self.assertRaises(ValueError): self.preview(confirmed=1)
    def test_altered_destination_refused(self):
        with self.assertRaises(ValueError): self.preview(destination=self.owner)
    def test_excessive_fee_refused(self):
        with self.assertRaises(ValueError): self.preview(fee=D('.11'))
