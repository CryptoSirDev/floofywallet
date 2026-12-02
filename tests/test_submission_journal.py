import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from decimal import Decimal
from floofywallet.submission_journal import SubmissionJournal, ReservedInputs
from floofywallet.core_broadcast import SubmissionUncertain
from floofywallet.explorer_client import AddressTransaction
from test_core_broadcast import BroadcastTests
from floofywallet.network_params import MAINNET

class JournalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/'journal.sqlite3'
        self.j = SubmissionJournal(self.path)
        self.fixture = BroadcastTests(); self.fixture.setUp()
        self.f = self.fixture
    def reserve(self):
        self.j.reserve(self.f.txid,self.f.owner,self.f.plan)
    def test_restart_and_conflict(self):
        self.reserve(); j = SubmissionJournal(self.path)
        self.assertEqual(j.available(self.f.plan.inputs),())
        self.assertEqual(j.transactions(self.f.owner)[0].state,'Awaiting verification')
        with self.assertRaises(ReservedInputs): j.reserve('a'*64,self.f.owner,self.f.plan)
        self.assertEqual(len(j.transactions(self.f.owner)),1)
    def test_pending_and_merge(self):
        self.reserve(); self.j.mark_pending(self.f.txid)
        self.assertEqual(self.j.merge(self.f.owner,[])[0].state,'Pending')
        t = AddressTransaction(self.f.txid,1,1,Decimal('-1'),Decimal(0),Decimal(1))
        self.assertEqual(self.j.merge(self.f.owner,[t]),[t])
        self.assertEqual(self.j.available(self.f.plan.inputs),())
        self.assertEqual(self.j.merge('other',[]),[])
    def test_timeout_persists_before_rpc(self):
        f=self.f
        def rpc(method,params):
            if method=='getblockhash': return MAINNET.genesis_hash
            self.assertEqual(SubmissionJournal(self.path).available(f.plan.inputs),())
            raise TimeoutError()
        with patch.object(f.sender,'blockchain_info',return_value={'chain':'main','initialblockdownload':False}), patch('floofywallet.core_broadcast.verify_outpoint_batch'), patch('floofywallet.core_broadcast.validate_signed_with_core',return_value='PASS: valid'), patch.object(f.sender,'_submit_rpc',side_effect=rpc):
            with self.assertRaises(SubmissionUncertain): f.sender.submit(f.raw,f.plan,f.owner,Decimal('0.01'),journal=self.j)
        self.assertEqual(SubmissionJournal(self.path).transactions(f.owner)[0].state,'Awaiting verification')
