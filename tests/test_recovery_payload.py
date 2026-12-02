import tempfile
import unittest
from pathlib import Path
from cryptography.exceptions import InvalidTag
from floofywallet.submission_journal import SubmissionJournal, ReservedInputs
from test_core_broadcast import BroadcastTests

class RecoveryPayloadTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'journal.sqlite3'
        self.j = SubmissionJournal(self.path)
        self.f = BroadcastTests(); self.f.setUp()
        self.password = 'test-only-password'
    def reserve(self):
        f = self.f
        self.j.reserve(f.txid,f.owner,f.plan,raw=f.raw,password=self.password)
    def test_restart(self):
        self.reserve(); f=self.f
        self.assertEqual(SubmissionJournal(self.path).recovery_raw(f.txid,f.owner,self.password),f.raw)
        self.assertNotIn(f.raw,self.path.read_bytes())
    def test_wrong_password(self):
        self.reserve()
        with self.assertRaises(InvalidTag): self.j.recovery_raw(self.f.txid,self.f.owner,'wrong-test-password')
    def test_wrong_owner(self):
        self.reserve()
        with self.assertRaises(ValueError): self.j.recovery_raw(self.f.txid,'other',self.password)
    def test_invalid_txid(self):
        with self.assertRaises(ValueError): self.j.reserve('a'*64,self.f.owner,self.f.plan,raw=self.f.raw,password=self.password)
        self.assertEqual(self.j.available(self.f.plan.inputs),tuple(self.f.plan.inputs))
    def test_legacy_record(self):
        self.j.reserve(self.f.txid,self.f.owner,self.f.plan)
        with self.assertRaises(ValueError): self.j.recovery_raw(self.f.txid,self.f.owner,self.password)
    def test_tamper(self):
        self.reserve()
        with self.j.connect() as db: db.execute('UPDATE recovery_payloads SET ciphertext=zeroblob(length(ciphertext))')
        with self.assertRaises(InvalidTag): self.j.recovery_raw(self.f.txid,self.f.owner,self.password)
