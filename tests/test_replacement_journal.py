import tempfile
import unittest
from decimal import Decimal as D
from pathlib import Path
from types import SimpleNamespace
from floofywallet.submission_journal import SubmissionJournal
from floofywallet.offline_signing import sign_p2pkh, dsha, RBF_SEQUENCE
from floofywallet.keys import address_from_private
from floofywallet.send_plan import make_send_plan
from floofywallet.fee_replacement import plan_fee_replacement
from floofywallet.projected_balance import outgoing_projection
from floofywallet.recovery import retry_broadcast

class ReplacementJournalTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.j=SubmissionJournal(Path(tmp.name)/'j.db')
        self.key=(1).to_bytes(32,'big'); self.owner=address_from_private(self.key)
        dest=address_from_private((2).to_bytes(32,'big'))
        self.p=make_send_plan([SimpleNamespace(txid='ab'*32,vout=0,amount=D('10'))],dest,D('5'),self.owner,D('4.99'),D('.01'),sequence=RBF_SEQUENCE)
        self.raw=self.sign(self.p); self.txid=dsha(self.raw)[::-1].hex()
        self.j.reserve(self.txid,self.owner,self.p,raw=self.raw,password='test-password')
        self.j.mark_pending(self.txid)
        self.new=plan_fee_replacement(self.p,self.raw,self.owner,D('.02'),D('.0001'),max_fee=D('.1'))
    def sign(self,p): return sign_p2pkh(p.inputs,p.outputs,self.key,sequence=p.sequence)
    def stage(self): return self.j.stage_replacement(self.txid,self.owner,self.p,self.new,self.sign(self.new),'test-password',incremental_rate=D('.0001'),max_fee=D('.1'))
    def test_persistence_single_reservation(self):
        t=self.stage(); j=SubmissionJournal(self.j.path)
        self.assertEqual(j.available(self.p.inputs),())
        with j.connect() as db: self.assertEqual(db.execute('SELECT count(*) FROM reservations').fetchone()[0],1)
        self.assertEqual({x.replacement_group for x in j.transactions(self.owner)},{self.txid})
        self.assertEqual(dsha(j.recovery_raw(t,self.owner,'test-password'))[::-1].hex(),t)
    def test_duplicate_candidate(self):
        self.stage()
        with self.assertRaises(ValueError): self.stage()
        self.assertEqual(len(self.j.transactions(self.owner)),2)
    def test_projection_unknown(self):
        self.stage(); local=self.j.transactions(self.owner)
        self.assertEqual(outgoing_projection(SimpleNamespace(balance=D('10'),txcount=0),[],local),(None,None))
    def test_retry_blocked(self):
        t=self.stage()
        for txid in (t,self.txid):
            with self.assertRaises(ValueError): retry_broadcast(None,self.j,txid,self.owner,'test-password')
    def test_reconcile_does_not_release_group(self):
        self.stage(); self.j.reconcile(self.owner,None)
        self.assertEqual(self.j.available(self.p.inputs),())
    def test_group_confirmed_original_or_replacement(self):
        t=self.stage()
        reader=SimpleNamespace(reconciliation_ready=lambda: True, transaction_state=lambda x: 'Confirmed' if x==t else None)
        self.j.reconcile(self.owner,reader)
        self.assertEqual(self.j.available(self.p.inputs),self.p.inputs)
        self.assertEqual({x.txid:x.state for x in self.j.transactions(self.owner)},{self.txid:'Superseded',t:'Confirmed'})
    def test_group_unknown_or_conflicting_evidence_keeps_reservation(self):
        self.stage()
        for state in (None,'Pending','Confirmed'):
            self.j.reconcile(self.owner,SimpleNamespace(reconciliation_ready=lambda: True,transaction_state=lambda x: state))
            self.assertEqual(self.j.available(self.p.inputs),())
    def test_group_original_wins(self):
        t=self.stage()
        self.j.reconcile(self.owner,SimpleNamespace(reconciliation_ready=lambda: True,transaction_state=lambda x: 'Confirmed' if x==self.txid else None))
        self.assertEqual({x.txid:x.state for x in self.j.transactions(self.owner)},{self.txid:'Confirmed',t:'Superseded'})
