"""Durable submission intent; never stores keys or passwords; optional encrypted signed bytes."""
import os
import sqlite3
import time
from pathlib import Path
from contextlib import contextmanager
from dataclasses import dataclass
from decimal import Decimal
from .offline_signing import atoms, dsha
from .vault import _derive
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

class ReservedInputs(ValueError):
    pass

@dataclass(frozen=True)
class LocalTransaction:
    txid: str
    timestamp: int
    amount: Decimal
    state: str
    block_height: int = 0
    replacement_group: str = ""

class SubmissionJournal:
    def __init__(self, path=None):
        root = Path(os.environ.get('LOCALAPPDATA') or Path.home()/'.local/share') / 'FloofyWallet'
        self.path = Path(path) if path is not None else root/'submissions.sqlite3'
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS submissions (txid TEXT PRIMARY KEY, owner TEXT NOT NULL, created INTEGER NOT NULL, net_atoms TEXT NOT NULL, fee_atoms TEXT NOT NULL, state TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS reservations (prev_txid TEXT NOT NULL, vout INTEGER NOT NULL, txid TEXT NOT NULL REFERENCES submissions(txid), PRIMARY KEY(prev_txid,vout))')
            db.execute("CREATE TABLE IF NOT EXISTS recovery_payloads (txid TEXT PRIMARY KEY REFERENCES submissions(txid), salt BLOB NOT NULL, nonce BLOB NOT NULL, ciphertext BLOB NOT NULL)")
            db.execute('BEGIN IMMEDIATE')
            schema = "CREATE TABLE IF NOT EXISTS replacements (txid TEXT PRIMARY KEY REFERENCES submissions(txid), parent TEXT NOT NULL REFERENCES submissions(txid), root TEXT NOT NULL REFERENCES submissions(txid))"
            db.execute(schema)
            if any(r[2] and r[3] == 'u' for r in db.execute('PRAGMA index_list(replacements)')):
                db.execute('ALTER TABLE replacements RENAME TO replacements_old')
                db.execute(schema)
                db.execute('INSERT INTO replacements SELECT * FROM replacements_old ORDER BY rowid')
                db.execute('DROP TABLE replacements_old')
    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        try:
            db.execute('PRAGMA synchronous=FULL')
            db.execute('PRAGMA foreign_keys=ON')
            with db:
                yield db
        finally:
            db.close()
    def reserve(self, txid, owner, plan, *, raw=None, password=None):
        payload = None
        if raw is not None or password is not None:
            if not isinstance(raw, bytes) or not 0 < len(raw) <= 100000 or dsha(raw)[::-1].hex() != txid:
                raise ValueError("Invalid recovery transaction")
            salt, nonce = os.urandom(16), os.urandom(12)
            aad = ("floofy-recovery-v1:" + owner + ":" + txid).encode("ascii")
            payload = (txid, salt, nonce, AESGCM(_derive(password, salt)).encrypt(nonce, raw, aad))
        net = sum(atoms(v) for a,v in plan.outputs if a == owner) - sum(atoms(u.amount) for u in plan.inputs)
        try:
            with self.connect() as db:
                db.execute('BEGIN IMMEDIATE')
                db.execute('INSERT INTO submissions VALUES (?,?,?,?,?,?)',(txid,owner,int(time.time()),str(net),str(plan.fee_atoms),'Awaiting verification'))
                db.executemany('INSERT INTO reservations VALUES (?,?,?)',[(u.txid.lower(),u.vout,txid) for u in plan.inputs])
                if payload is not None:
                    db.execute("INSERT INTO recovery_payloads VALUES (?,?,?,?)", payload)
        except sqlite3.IntegrityError as exc:
            raise ReservedInputs('Funds already reserved by a previous submission.') from exc
    def stage_replacement(self, parent, owner, original, replacement, raw, password, *, incremental_rate, max_fee):
        """Atomically register an audited signed candidate, without authorizing relay."""
        from .fee_replacement import plan_fee_replacement
        from .signed_tx_audit import audit_signed_p2pkh
        old_raw = self.recovery_raw(parent, owner, password)
        fee = Decimal(replacement.fee_atoms) / Decimal(100000000)
        expected = plan_fee_replacement(original, old_raw, owner, fee, incremental_rate, max_fee=max_fee)
        if expected != replacement:
            raise ValueError('Replacement plan mismatch')
        audit_signed_p2pkh(raw, replacement.inputs, replacement.outputs, owner, sequence=replacement.sequence)
        txid = dsha(raw)[::-1].hex()
        salt, nonce = os.urandom(16), os.urandom(12)
        aad = ('floofy-recovery-v1:' + owner + ':' + txid).encode('ascii')
        ciphertext = AESGCM(_derive(password, salt)).encrypt(nonce, raw, aad)
        net = sum(atoms(v) for a,v in replacement.outputs if a == owner) - sum(atoms(u.amount) for u in replacement.inputs)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT owner,state,fee_atoms,net_atoms FROM submissions WHERE txid=?',(parent,)).fetchone()
            old_net = sum(atoms(v) for a,v in original.outputs if a == owner) - sum(atoms(u.amount) for u in original.inputs)
            if row is None or row[0] != owner or row[1] != 'Pending' or int(row[2]) != original.fee_atoms or int(row[3]) != old_net:
                raise ValueError('Original is not eligible')
            root_row = db.execute('SELECT root FROM replacements WHERE txid=?',(parent,)).fetchone()
            root = root_row[0] if root_row else parent
            if self._fee_parent(db, root) != parent:
                raise ValueError('Replacement already staged')
            reserved = set(db.execute('SELECT prev_txid,vout FROM reservations WHERE txid=?',(root,)))
            if reserved != {(u.txid.lower(),u.vout) for u in original.inputs}:
                raise ValueError('Reservation mismatch')
            db.execute('INSERT INTO submissions VALUES (?,?,?,?,?,?)',(txid,owner,int(time.time()),str(net),str(replacement.fee_atoms),'Awaiting verification'))
            db.execute('INSERT INTO recovery_payloads VALUES (?,?,?,?)',(txid,salt,nonce,ciphertext))
            db.execute('INSERT INTO replacements VALUES (?,?,?)',(txid,parent,root))
        return txid

    def recovery_raw(self, txid, owner, password):
        with self.connect() as db:
            row = db.execute("SELECT p.salt,p.nonce,p.ciphertext FROM recovery_payloads p JOIN submissions s ON s.txid=p.txid WHERE s.txid=? AND s.owner=? AND s.state NOT IN ('Confirmed','Rejected','Superseded')", (txid,owner)).fetchone()
        if row is None:
            raise ValueError("No recoverable transaction")
        salt, nonce, ciphertext = row
        aad = ("floofy-recovery-v1:" + owner + ":" + txid).encode("ascii")
        raw = AESGCM(_derive(password, salt)).decrypt(nonce, ciphertext, aad)
        if not 0 < len(raw) <= 100000 or dsha(raw)[::-1].hex() != txid:
            raise ValueError("Recovery transaction mismatch")
        return raw

    def is_replacement_member(self, txid):
        with self.connect() as db:
            return db.execute('SELECT 1 FROM replacements WHERE txid=? OR root=?',(txid,txid)).fetchone() is not None

    def recovery_group(self, txid, owner):
        """Return active members sharing a durable reservation, newest leaf last."""
        with self.connect() as db:
            row = db.execute('SELECT root FROM replacements WHERE txid=?',(txid,)).fetchone()
            root = row[0] if row else txid
            members = [root, *(r[0] for r in db.execute('SELECT txid FROM replacements WHERE root=? ORDER BY rowid',(root,)))]
            for member in members:
                if not db.execute("SELECT 1 FROM submissions WHERE txid=? AND owner=? AND state NOT IN ('Confirmed','Rejected','Superseded')",(member,owner)).fetchone():
                    raise ValueError('Inactive recovery group')
            if not db.execute('SELECT 1 FROM reservations WHERE txid=?',(root,)).fetchone():
                raise ValueError('No active reservation')
            return tuple(members)

    @staticmethod
    def _fee_parent(db, root):
        rows = list(db.execute('SELECT s.txid,s.state FROM replacements r JOIN submissions s ON s.txid=r.txid WHERE r.root=? ORDER BY r.rowid DESC',(root,)))
        rows += list(db.execute('SELECT txid,state FROM submissions WHERE txid=?',(root,)))
        for txid,state in rows:
            if state == 'Rejected - verifying':
                continue
            return txid if state == 'Pending' else None
        return None

    def fee_parent(self, txid, owner):
        members = self.recovery_group(txid, owner)
        with self.connect() as db:
            return self._fee_parent(db, members[0])

    def mark_pending(self, txid):
        with self.connect() as db:
            db.execute("UPDATE submissions SET state='Pending' WHERE txid=? AND state NOT IN ('Confirmed','Rejected','Superseded')",(txid,))
    def mark_rejected(self, txid):
        # Only an explicit RPC rejection can enter this state.
        with self.connect() as db:
            db.execute("UPDATE submissions SET state='Rejected - verifying' WHERE txid=? AND state='Awaiting verification'", (txid,))

    def reconcile(self, owner, reader):
        with self.connect() as db:
            ids = list(db.execute("SELECT txid,state FROM submissions WHERE owner=? AND state NOT IN ('Confirmed','Rejected','Superseded') AND txid NOT IN (SELECT txid FROM replacements UNION SELECT root FROM replacements)", (owner,)))
        if reader is None or not reader.reconciliation_ready():
            return
        self.reconcile_groups(owner, reader)
        for txid, previous in ids:
            state = reader.transaction_state(txid)
            if state is None and previous == 'Rejected - verifying':
                with self.connect() as db:
                    inputs = list(db.execute('SELECT prev_txid,vout FROM reservations WHERE txid=?', (txid,)))
                if inputs and reader.rejected_inputs_available(txid, owner, inputs) is True:
                    with self.connect() as db:
                        changed = db.execute("UPDATE submissions SET state='Rejected' WHERE txid=? AND state='Rejected - verifying'", (txid,)).rowcount
                        if changed:
                            db.execute('DELETE FROM reservations WHERE txid=?', (txid,))
                continue
            if state not in ('Confirmed', 'Pending'):
                continue
            with self.connect() as db:
                db.execute("UPDATE submissions SET state=? WHERE txid=? AND state NOT IN ('Confirmed','Rejected','Superseded')", (state, txid))
                if state == 'Confirmed':
                    db.execute('DELETE FROM recovery_payloads WHERE txid=?', (txid,))
                    db.execute('DELETE FROM reservations WHERE txid=?', (txid,))

    def reconcile_groups(self, owner, reader):
        # Only a sufficiently confirmed member resolves competing signed spends.
        with self.connect() as db:
            roots = [r[0] for r in db.execute("SELECT DISTINCT r.root FROM replacements r JOIN submissions s ON s.txid=r.root WHERE s.owner=? AND EXISTS (SELECT 1 FROM reservations WHERE txid=r.root)", (owner,))]
        for root in roots:
            with self.connect() as db:
                members = {root, *(r[0] for r in db.execute('SELECT txid FROM replacements WHERE root=?', (root,)))}
            states = {t: reader.transaction_state(t) for t in members}
            winners = [t for t, state in states.items() if state == 'Confirmed']
            if len(winners) != 1:
                continue
            winner = winners[0]
            with self.connect() as db:
                db.execute('BEGIN IMMEDIATE')
                current = {root, *(r[0] for r in db.execute('SELECT txid FROM replacements WHERE root=?', (root,)))}
                if current != members or not db.execute('SELECT 1 FROM reservations WHERE txid=?', (root,)).fetchone():
                    continue
                for t in members:
                    db.execute('UPDATE submissions SET state=? WHERE txid=? AND owner=?', ('Confirmed' if t == winner else 'Superseded', t, owner))
                    db.execute('DELETE FROM recovery_payloads WHERE txid=?', (t,))
                db.execute('DELETE FROM reservations WHERE txid=?', (root,))

    def available(self, utxos):
        with self.connect() as db:
            reserved = set(db.execute('SELECT prev_txid,vout FROM reservations'))
        return tuple(u for u in utxos if (u.txid.lower(),u.vout) not in reserved)
    def transactions(self, owner):
        with self.connect() as db:
            rows = db.execute('SELECT s.txid,s.created,s.net_atoms,s.state,COALESCE(r.root,(SELECT root FROM replacements WHERE root=s.txid LIMIT 1),\'\') FROM submissions s LEFT JOIN replacements r ON r.txid=s.txid WHERE s.owner=? ORDER BY s.created DESC',(owner,)).fetchall()
        return [LocalTransaction(t,ts,Decimal(n)/Decimal(100000000),s,replacement_group=g) for t,ts,n,s,g in rows]
    def merge(self, owner, history):
        # Explorer evidence is display-only; never unlock reserved inputs based on it.
        seen = {t.txid.lower() for t in history}
        return sorted([*history, *(t for t in self.transactions(owner) if t.txid not in seen)],key=lambda t:(t.timestamp,t.txid),reverse=True)
