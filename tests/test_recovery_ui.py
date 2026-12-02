import unittest
from unittest.mock import Mock
import test_replacement_journal as fixtures
from floofywallet.recovery_ui import actions, reconstruct
from floofywallet.offline_signing import p2pkh_script

class RecoveryUITests(fixtures.ReplacementJournalTests):
    def test_actions_owner_and_latest(self):
        self.assertEqual(actions(self.j,self.owner,self.txid),('recheck','retry','increase'))
        self.assertEqual(actions(self.j,'wrong',self.txid),())
        t=self.stage()
        self.assertEqual(actions(self.j,self.owner,self.txid),('recheck',))
        self.assertEqual(actions(self.j,self.owner,t),('recheck','retry'))
    def test_reconstruct(self):
        r=Mock(); r.reconciliation_ready.return_value=True
        r.decode_raw_transaction.return_value={'txid':self.txid,'vin':[{'txid':u.txid,'vout':u.vout,'sequence':self.p.sequence} for u in self.p.inputs],'vout':[{'n':i,'value':str(v),'scriptPubKey':{'hex':p2pkh_script(a).hex()}} for i,(a,v) in enumerate(self.p.outputs)]}
        r.request.return_value={'txid':self.p.inputs[0].txid,'confirmations':10,'vout':[{'n':0,'value':'10','scriptPubKey':{'hex':p2pkh_script(self.owner).hex()}}]}
        self.assertEqual(reconstruct(r,self.raw,self.owner,self.txid),self.p)
        r.decode_raw_transaction.return_value['vout'][0]['value']='4'
        with self.assertRaises(ValueError): reconstruct(r,self.raw,self.owner,self.txid)
