from unittest.mock import Mock
from test_submission_journal import JournalTests
from floofywallet.submission_journal import SubmissionJournal

class RejectedTests(JournalTests):
    def test_explicit_rejection_releases_after_restart(self):
        self.reserve(); self.j.mark_rejected(self.f.txid)
        j=SubmissionJournal(self.path)
        reader=Mock(); reader.reconciliation_ready.return_value=True
        reader.transaction_state.return_value=None
        reader.rejected_inputs_available.return_value=True
        j.reconcile(self.f.owner,reader)
        self.assertEqual(j.transactions(self.f.owner)[0].state,'Rejected')
        self.assertEqual(j.available(self.f.plan.inputs),tuple(self.f.plan.inputs))
    def test_failed_verification_keeps(self):
        self.reserve(); self.j.mark_rejected(self.f.txid)
        reader=Mock(); reader.reconciliation_ready.return_value=True
        reader.transaction_state.return_value=None
        reader.rejected_inputs_available.return_value=False
        self.j.reconcile(self.f.owner,reader)
        self.assertEqual(self.j.available(self.f.plan.inputs),())
    def test_uncertain_never_releases(self):
        self.reserve(); reader=Mock(); reader.reconciliation_ready.return_value=True
        reader.transaction_state.return_value=None
        self.j.reconcile(self.f.owner,reader)
        reader.rejected_inputs_available.assert_not_called()
