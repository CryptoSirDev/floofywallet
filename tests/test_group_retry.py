import unittest
from unittest.mock import Mock
from floofywallet.recovery import retry_latest
from floofywallet.core_broadcast import SubmissionUncertain
import test_replacement_journal as fixtures

class GroupRetryTests(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.ReplacementJournalTests(); self.f.setUp(); self.addCleanup(self.f.doCleanups)
        self.t=self.f.stage(); self.r=Mock()
        self.r.reconciliation_ready.return_value=True
        self.r.transaction_state.return_value=None
        self.r.decode_raw_transaction.return_value={'txid':self.t}
        self.r.request.return_value=self.t
    def retry(self,t=None):
        return retry_latest(self.r,self.f.j,t or self.t,self.f.owner,'test-password')
    def test_latest(self):
        self.assertEqual(self.retry(),'Pending')
        self.r.request.assert_called_once_with('broadcast',payload={'hex':self.f.j.recovery_raw(self.t,self.f.owner,'test-password').hex()})
        self.assertEqual(self.f.j.available(self.f.p.inputs),())
    def test_old(self):
        with self.assertRaises(ValueError): self.retry(self.f.txid)
        self.r.request.assert_not_called()
    def test_known(self):
        for state in ('Pending','Confirmed'):
            self.r.transaction_state.side_effect=lambda t: state if t==self.f.txid else None
            self.assertEqual(self.retry(),state)
        self.r.request.assert_not_called()
    def test_timeout(self):
        self.r.request.side_effect=TimeoutError()
        with self.assertRaises(SubmissionUncertain): self.retry()
        self.assertEqual(self.f.j.available(self.f.p.inputs),())
    def test_wrong_owner(self):
        with self.assertRaises(ValueError): retry_latest(self.r,self.f.j,self.t,'other','test-password')
        self.r.request.assert_not_called()
