"""Explicit, single-attempt submission of an audited local transaction."""
import base64
import json
from urllib.error import HTTPError
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from .core_reader import LocalCoreReader, verify_outpoint_batch, verify_p2pkh_outpoint
from .core_signed_validation import validate_signed_with_core
from .network_params import MAINNET
from .offline_signing import dsha, atoms
from .signed_tx_audit import audit_signed_p2pkh
from .signed_fee_check import check_signed_fee

class SubmissionUncertain(Exception):
    pass

class CoreRPCError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(f"Core RPC error {code}")

class SubmissionRejected(SubmissionUncertain):
    def __init__(self, txid, code):
        self.code = code
        super().__init__(txid)

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

class LocalCoreSender(LocalCoreReader):
    def _submit_rpc(self, method, params):
        if method not in ('getblockhash', 'sendrawtransaction', 'getrawtransaction', 'getmempoolentry', 'gettxout'):
            raise ValueError('Unsupported submission RPC')
        auth = base64.b64encode((self.username + ':' + self.password).encode()).decode()
        req = Request(self.url, data=json.dumps({'jsonrpc':'1.0','id':'floofy-send','method':method,'params':params}).encode(), headers={'Authorization':'Basic '+auth,'Content-Type':'application/json'}, method='POST')
        try:
            with build_opener(ProxyHandler({}), NoRedirect()).open(req, timeout=self.timeout) as response:
                body = response.read(262145)
        except HTTPError as exc:
            if exc.code not in (400, 404, 500):
                raise
            with exc:
                body = exc.read(262145)
        if len(body) > 262144:
            raise ValueError('Oversized RPC response')
        data = json.loads(body)
        if data.get('id') != 'floofy-send':
            raise ValueError('RPC response not accepted')
        error = data.get('error')
        if isinstance(error, dict) and type(error.get('code')) is int:
            raise CoreRPCError(error['code'])
        if error is not None:
            raise ValueError('Malformed RPC error')
        return data['result']

    def reconciliation_ready(self):
        info = self.blockchain_info()
        return (info.get('chain') == 'main' and info.get('initialblockdownload') is False
                and self._submit_rpc('getblockhash', [0]) == MAINNET.genesis_hash)

    def transaction_state(self, txid):
        # Missing txindex, RPC errors and absence are not proof of rejection.
        try:
            tx = self._submit_rpc('getrawtransaction', [txid, True])
            if isinstance(tx, dict) and tx.get('txid') == txid:
                count = tx.get('confirmations')
                if type(count) is int and count >= 6 and tx.get('blockhash'):
                    return 'Confirmed'
                if type(count) is int and count > 0:
                    return 'Pending'
        except Exception:
            pass
        try:
            entry = self._submit_rpc('getmempoolentry', [txid])
            if isinstance(entry, dict) and entry:
                return 'Pending'
        except Exception:
            pass
        return None

    def rejected_inputs_available(self, txid, owner, inputs):
        # Require explicit not-found responses and every input still spendable.
        # A timeout or unsupported RPC is never negative evidence.
        try:
            if not self.reconciliation_ready():
                return False
            for method, params in [('getrawtransaction', [txid, True]), ('getmempoolentry', [txid])]:
                try:
                    self._submit_rpc(method, params)
                    return False
                except CoreRPCError as exc:
                    if exc.code != -5:
                        return False
            tip = None
            for prev, vout in inputs:
                data = self._submit_rpc('gettxout', [prev, vout, True])
                verify_p2pkh_outpoint(data, owner, min_confirmations=6)
                block = data.get('bestblock')
                if not isinstance(block, str) or len(block) != 64 or (tip is not None and block != tip):
                    return False
                tip = block
            return bool(inputs) and self.reconciliation_ready()
        except Exception:
            return False

    def submit(self, raw, plan, owner, rate, journal=None):
        audit_signed_p2pkh(raw, plan.inputs, plan.outputs, owner, sequence=plan.sequence)
        if sum(atoms(u.amount) for u in plan.inputs)-sum(atoms(v) for _,v in plan.outputs) != plan.fee_atoms:
            raise ValueError('Fee mismatch')
        check_signed_fee(raw, plan.fee_atoms, rate)
        info = self.blockchain_info()
        if info.get('chain') != 'main' or info.get('initialblockdownload') is not False or self._submit_rpc('getblockhash',[0]) != MAINNET.genesis_hash:
            raise ValueError('Core is not on the synchronized FloofyChain mainnet')
        verify_outpoint_batch(self, plan.inputs, owner)
        if not validate_signed_with_core(self, raw, plan, owner).startswith('PASS:'):
            raise ValueError('Core could not verify the signature')
        txid = dsha(raw)[::-1].hex()
        if journal is not None:
            journal.reserve(txid, owner, plan)
        try:
            result = self._submit_rpc('sendrawtransaction',[raw.hex()])
            if not isinstance(result,str) or result.lower() != txid:
                raise ValueError('Unexpected transaction ID')
        except CoreRPCError as exc:
            if exc.code in (-22, -25, -26):
                if journal is not None:
                    try:
                        journal.mark_rejected(txid)
                    except Exception as journal_exc:
                        raise SubmissionUncertain(txid) from journal_exc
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
