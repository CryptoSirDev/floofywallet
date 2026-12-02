import unittest
from unittest.mock import Mock
from test_submission_journal import JournalTests

class ReconciliationTests(JournalTests):
    def test_confirmed_releases(self):
        self.reserve(); reader=Mock(); reader.reconciliation_ready.return_value=True
        reader.transaction_state.return_value='Confirmed'
        self.j.reconcile(self.f.owner,reader)
        self.assertEqual(self.j.available(self.f.plan.inputs),tuple(self.f.plan.inputs))
        self.assertEqual(self.j.transactions(self.f.owner)[0].state,'Confirmed')
    def test_unknown_keeps(self):
        self.reserve(); reader=Mock(); reader.reconciliation_ready.return_value=True
        reader.transaction_state.return_value=None
        self.j.reconcile(self.f.owner,reader)
        self.assertEqual(self.j.available(self.f.plan.inputs),())
    def test_pending_keeps(self):
        self.reserve(); reader=Mock(); reader.reconciliation_ready.return_value=True
        reader.transaction_state.return_value='Pending'
        self.j.reconcile(self.f.owner,reader)
        self.assertEqual(self.j.available(self.f.plan.inputs),())
        self.assertEqual(self.j.transactions(self.f.owner)[0].state,'Pending')
