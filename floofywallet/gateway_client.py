"""Fixed HTTPS wallet API; never sends keys or credentials."""
import json
from urllib.parse import urlencode
from urllib.request import Request, build_opener, ProxyHandler
from urllib.error import HTTPError
from .core_reader import LocalCoreReader, CoreReadError, verify_outpoint_batch
from .core_broadcast import NoRedirect, CoreRPCError, SubmissionUncertain, SubmissionRejected
from .offline_signing import dsha, atoms
from .signed_tx_audit import audit_signed_p2pkh
from .signed_fee_check import check_signed_fee
from .network_params import MAINNET

GATEWAY = 'https://rpc.floofychain.com/api/wallet'

class GatewayReader(LocalCoreReader):
    def __init__(self):
        self.timeout = 15

    def request(self, route, query=None, payload=None):
        url = GATEWAY + '/' + route + ('?' + urlencode(query) if query else '')
        req = Request(url, data=None if payload is None else json.dumps(payload).encode(), headers={'Content-Type':'application/json','Accept':'application/json'})
        try:
            try:
                response = build_opener(ProxyHandler({}), NoRedirect()).open(req, timeout=self.timeout)
            except HTTPError as exc:
                if exc.code not in (400, 404, 422, 500, 502, 503):
                    raise
                response = exc
            with response:
                status = response.code
                body = response.read(1048577)
            if len(body) > 1048576:
                raise ValueError('Oversized response')
            data = json.loads(body)
            if not isinstance(data, dict):
                raise ValueError('Invalid response')
            if data.get('error') == 'core_rpc_error' and type(data.get('rpc_code')) is int:
                raise CoreRPCError(data['rpc_code'])
            if status != 200 or 'result' not in data or 'error' in data:
                raise ValueError('Gateway request failed')
            return data['result']
        except CoreRPCError:
            raise
        except Exception as exc:
            raise CoreReadError('Wallet Gateway unavailable or invalid response') from exc

    def _call(self, method, params):
        if method == 'getblockchaininfo' and not params:
            return self.request('status')
        if method == 'gettxout' and len(params) == 3 and params[2] is True:
            return self.request('utxo', {'txid':params[0], 'vout':params[1]})
        if method == 'decoderawtransaction' and len(params) == 1:
            return self.request('decode', payload={'hex':params[0]})
        raise CoreReadError('Unsupported gateway operation')

    def blockchain_info(self):
        info = super().blockchain_info()
        if self.request("genesis") != MAINNET.genesis_hash:
            raise CoreReadError("FloofyChain genesis hash mismatch")
        return info

    def reconciliation_ready(self):
        info = self.blockchain_info()
        return (info.get('chain') == 'main' and info.get('initialblockdownload') is False
                and type(info.get('blocks')) is int and info.get('blocks') == info.get('headers'))

    def transaction_state(self, txid):
        try:
            tx = self.request('transaction', {'txid':txid})
            if isinstance(tx, dict) and tx.get('txid') == txid:
                count = tx.get('confirmations', 0)
                if type(count) is int and count >= 6 and tx.get('blockhash'):
                    return 'Confirmed'
                if type(count) is int and count >= 0:
                    return 'Pending'
        except Exception:
            pass
        return None

    def rejected_inputs_available(self, txid, owner, inputs):
        return False  # Absence on one node cannot prove a signed transaction is safe to replace.

    def submit(self, raw, plan, owner, rate, journal=None, recovery_password=None):
        audit_signed_p2pkh(raw, plan.inputs, plan.outputs, owner, sequence=plan.sequence)
        if sum(atoms(u.amount) for u in plan.inputs)-sum(atoms(v) for _,v in plan.outputs) != plan.fee_atoms:
            raise ValueError('Fee mismatch')
        check_signed_fee(raw, plan.fee_atoms, rate)
        if not self.reconciliation_ready():
            raise ValueError('Gateway mainnet not ready')
        verify_outpoint_batch(self, plan.inputs, owner)
        txid = dsha(raw)[::-1].hex()
        if self.decode_raw_transaction(raw).get('txid') != txid:
            raise ValueError('Decoded transaction ID mismatch')
        if journal is not None:
            journal.reserve(txid, owner, plan, raw=raw, password=recovery_password) if recovery_password is not None else journal.reserve(txid, owner, plan)
        try:
            result = self.request('broadcast', payload={'hex':raw.hex()})
            if result != txid:
                raise ValueError('Unexpected transaction ID')
        except CoreRPCError as exc:
            if exc.code in (-22,-25,-26):
                raise SubmissionRejected(txid, exc.code) from exc
            raise SubmissionUncertain(txid) from exc
        except Exception as exc:
            raise SubmissionUncertain(txid) from exc
        if journal is not None:
            try:
                journal.mark_pending(txid)
            except Exception as exc:
                raise SubmissionUncertain(txid) from exc
        return txid

    def submit_replacement(self, parent, owner, original, replacement, raw, password, journal, *, incremental_rate, max_fee, rate):
        """Relay an explicitly approved candidate; never release reservations on failure."""
        if not self.reconciliation_ready():
            raise ValueError('Gateway mainnet not ready')
        old = self.request('transaction', {'txid':parent})
        if not isinstance(old, dict) or old.get('txid') != parent or type(old.get('confirmations', 0)) is not int or old.get('confirmations', 0) != 0 or old.get('blockhash'):
            raise ValueError('Original not verified as unconfirmed')
        # Verify input values against previous transactions, not gettxout (spent in mempool).
        from .offline_signing import p2pkh_script
        from decimal import Decimal
        for u in original.inputs:
            prev = self.request('transaction', {'txid':u.txid})
            if not isinstance(prev, dict) or prev.get('txid') != u.txid or type(prev.get('confirmations')) is not int or prev['confirmations'] < 1:
                raise ValueError('Previous transaction not verified')
            outputs = [v for v in prev.get('vout', []) if v.get('n') == u.vout]
            if len(outputs) != 1 or Decimal(str(outputs[0]['value'])) != u.amount or outputs[0]['scriptPubKey']['hex'].lower() != p2pkh_script(owner).hex():
                raise ValueError('Previous output mismatch')
        check_signed_fee(raw, replacement.fee_atoms, rate)
        txid = dsha(raw)[::-1].hex()
        if self.decode_raw_transaction(raw).get('txid') != txid:
            raise ValueError('Decoded transaction ID mismatch')
        journal.stage_replacement(parent, owner, original, replacement, raw, password, incremental_rate=incremental_rate, max_fee=max_fee)
        try:
            if self.request('broadcast', payload={'hex':raw.hex()}) != txid:
                raise ValueError('Unexpected transaction ID')
            journal.mark_pending(txid)
        except CoreRPCError as exc:
            if exc.code in (-22,-25,-26):
                journal.mark_rejected(txid)
                if exc.code == -25:
                    journal.reconcile(owner, self)
                raise SubmissionRejected(txid, exc.code) from exc
            raise SubmissionUncertain(txid) from exc
        except Exception as exc:
            raise SubmissionUncertain(txid) from exc
        return txid
