import unittest
from types import SimpleNamespace
from floofywallet.projected_balance import outgoing_projection
from decimal import Decimal as D
from unittest.mock import Mock
import test_replacement_journal as fixtures
from floofywallet.gateway_client import GatewayReader
from floofywallet.core_broadcast import CoreRPCError, SubmissionRejected
from floofywallet.fee_replacement import plan_fee_replacement
from floofywallet.offline_signing import dsha, p2pkh_script
from floofywallet.recovery_ui import actions
from floofywallet.submission_journal import SubmissionJournal

class RejectedReplacementRegression(unittest.TestCase):
    def setUp(self):
        self.f = fixtures.ReplacementJournalTests()
        self.f.setUp(); self.addCleanup(self.f.doCleanups)
        self.r = GatewayReader()
        self.r.reconciliation_ready = Mock(return_value=True)
        self.confirmations = 0
        self.unknown = False
        self.candidates = []

    def submit(self, fee, code=None, after=0, unknown=False):
        f = self.f
        plan = plan_fee_replacement(f.p, f.raw, f.owner, D(fee), D('.0001'), max_fee=D('.1'))
        raw = f.sign(plan); txid = dsha(raw)[::-1].hex()
        self.candidates.append(txid)
        self.r.decode_raw_transaction = Mock(return_value={'txid':txid})
        def request(route, query=None, payload=None):
            if route == 'broadcast':
                self.confirmations = after; self.unknown = unknown
                if code is not None: raise CoreRPCError(code)
                return txid
            t = query['txid']
            if t == f.txid:
                if self.unknown: raise CoreRPCError(-5)
                return {'txid':t, 'confirmations':self.confirmations, **({'blockhash':'ab'*32} if self.confirmations else {})}
            if t == f.p.inputs[0].txid:
                return {'txid':t,'confirmations':10,'vout':[{'n':0,'value':10,'scriptPubKey':{'hex':p2pkh_script(f.owner).hex()}}]}
            raise CoreRPCError(-5)
        self.r.request = Mock(side_effect=request)
        return self.r.submit_replacement(f.txid,f.owner,f.p,plan,raw,'test-password',f.j,incremental_rate=D('.0001'),max_fee=D('.1'),rate=D('.001'))

    def test_two_rejections_then_success(self):
        f = self.f
        for fee in ('.02','.03'):
            with self.assertRaises(SubmissionRejected): self.submit(fee,-26)
            self.assertIn('increase',actions(f.j,f.owner,f.txid))
        t = self.submit('.04')
        j = SubmissionJournal(f.j.path)
        self.assertEqual(j.recovery_group(t,f.owner),(f.txid,*self.candidates))
        with j.connect() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM reservations').fetchone()[0],1)
        self.assertEqual(j.available(f.p.inputs),())
        self.assertEqual(j.fee_parent(t,f.owner),t)
        self.assertEqual(outgoing_projection(SimpleNamespace(balance=D('10'),txcount=0),[],j.transactions(f.owner)),(None,None))
        self.assertEqual([x.state for x in j.transactions(f.owner) if x.txid in self.candidates[:2]],['Rejected - verifying']*2)

    def test_minus25_original_confirmed(self):
        f = self.f
        with self.assertRaises(SubmissionRejected): self.submit('.02',-25,after=6)
        self.assertEqual({x.txid:x.state for x in f.j.transactions(f.owner)},{f.txid:'Confirmed',self.candidates[0]:'Superseded'})
        self.assertEqual(actions(f.j,f.owner,f.txid),())

    def test_minus25_unknown(self):
        f = self.f
        with self.assertRaises(SubmissionRejected): self.submit('.02',-25,unknown=True)
        self.assertEqual(f.j.available(f.p.inputs),())
        with self.assertRaises(CoreRPCError): self.submit('.03')
        self.r.request.assert_called_once()

    def test_minus25_one_confirmation_blocks_new_relay(self):
        f = self.f
        with self.assertRaises(SubmissionRejected): self.submit('.02',-25,after=1)
        self.assertEqual(f.j.available(f.p.inputs),())
        with self.assertRaises(ValueError): self.submit('.03')
        self.r.request.assert_called_once()

    def test_migrate_rc3_database_with_existing_rejection(self):
        f = self.f
        with self.assertRaises(SubmissionRejected): self.submit('.02',-26)
        with f.j.connect() as db:
            db.execute('ALTER TABLE replacements RENAME TO new_schema')
            db.execute('CREATE TABLE replacements (txid TEXT PRIMARY KEY REFERENCES submissions(txid), parent TEXT NOT NULL UNIQUE REFERENCES submissions(txid), root TEXT NOT NULL REFERENCES submissions(txid))')
            db.execute('INSERT INTO replacements SELECT * FROM new_schema')
            db.execute('DROP TABLE new_schema')
        f.j = SubmissionJournal(f.j.path)
        self.assertEqual(f.j.recovery_group(f.txid,f.owner),(f.txid,self.candidates[0]))
        t = self.submit('.03')
        self.assertEqual(f.j.recovery_group(t,f.owner),(f.txid,*self.candidates))
        self.assertEqual(f.j.available(f.p.inputs),())

    def test_earlier_rejected_candidate_can_confirm(self):
        f = self.f
        with self.assertRaises(SubmissionRejected): self.submit('.02',-26)
        self.submit('.03')
        self.r.transaction_state = Mock(side_effect=lambda t: 'Confirmed' if t == self.candidates[0] else None)
        f.j.reconcile(f.owner,self.r)
        self.assertEqual({x.txid:x.state for x in f.j.transactions(f.owner)},{f.txid:'Superseded',self.candidates[0]:'Confirmed',self.candidates[1]:'Superseded'})
