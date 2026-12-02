import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from floofywallet.recovery import retry_broadcast
from floofywallet.core_broadcast import CoreRPCError, SubmissionRejected, SubmissionUncertain
from floofywallet.submission_journal import SubmissionJournal
from test_core_broadcast import BroadcastTests

class RetryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'journal.sqlite3'
        self.j = SubmissionJournal(self.path)
        self.f = BroadcastTests(); self.f.setUp()
        self.password = 'test-only-password'
        self.j.reserve(self.f.txid,self.f.owner,self.f.plan,raw=self.f.raw,password=self.password)
        self.r = Mock()
        self.r.reconciliation_ready.return_value = True
        self.r.transaction_state.return_value = None
        self.r.decode_raw_transaction.return_value = {'txid':self.f.txid}
        self.r.request.return_value = self.f.txid
    def retry(self, password=None):
        return retry_broadcast(self.r, SubmissionJournal(self.path), self.f.txid,self.f.owner,password or self.password)
    def reserved(self):
        self.assertEqual(self.j.available(self.f.plan.inputs), ())
        self.assertEqual(len(self.j.transactions(self.f.owner)),1)
    def test_exact_bytes_after_restart(self):
        self.assertEqual(self.retry(),'Pending')
        self.r.request.assert_called_once_with('broadcast',payload={'hex':self.f.raw.hex()})
        self.reserved()
    def test_known(self):
        for state in ('Pending','Confirmed'):
            self.r.transaction_state.return_value=state
            self.assertEqual(self.retry(),state)
        self.r.request.assert_not_called(); self.reserved()
    def test_wrong_password(self):
        with self.assertRaises(Exception): self.retry('wrong-test-password')
        self.r.request.assert_not_called(); self.reserved()
    def test_unsynced(self):
        self.r.reconciliation_ready.return_value=False
        with self.assertRaises(ValueError): self.retry()
        self.r.request.assert_not_called(); self.reserved()
    def test_wrong_decode(self):
        self.r.decode_raw_transaction.return_value={'txid':'wrong'}
        with self.assertRaises(ValueError): self.retry()
        self.r.request.assert_not_called(); self.reserved()
    def test_rejection(self):
        self.r.request.side_effect=CoreRPCError(-26)
        with self.assertRaises(SubmissionRejected): self.retry()
        self.r.request.assert_called_once(); self.reserved()
    def test_timeout(self):
        self.r.request.side_effect=TimeoutError()
        with self.assertRaises(SubmissionUncertain): self.retry()
        self.r.request.assert_called_once(); self.reserved()
    def test_wrong_result(self):
        self.r.request.return_value='wrong'
        with self.assertRaises(SubmissionUncertain): self.retry()
        self.reserved()
    def test_confirmed_record(self):
        with self.j.connect() as db: db.execute("UPDATE submissions SET state='Confirmed'")
        with self.assertRaises(ValueError): self.retry()
        self.r.request.assert_not_called()
    def test_concurrent_confirmation_not_overwritten(self):
        with self.j.connect() as db: db.execute("UPDATE submissions SET state='Confirmed'")
        self.j.mark_pending(self.f.txid)
        self.assertEqual(self.j.transactions(self.f.owner)[0].state,'Confirmed')
