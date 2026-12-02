"""Optional Core script check for an already-signed transaction. NEVER broadcast.

Uses signrawtransaction with an empty key list, and accepts success only if Core
reports complete, no errors, and identical serialized bytes. No private keys
are passed to Core. A PASS is not mempool or consensus acceptance.
"""
from .core_script_smoke import call_script_check
from .offline_signing import p2pkh_script


def validate_signed_with_core(reader, raw, plan, owner_address):
    if not isinstance(raw, bytes) or not 1 <= len(raw) <= 100000:
        raise ValueError('Invalid signed transaction')
    if not plan.inputs or len(plan.inputs) > 100:
        raise ValueError('Invalid input count')
    script = p2pkh_script(owner_address).hex()
    prevtxs = []
    for entry in plan.inputs:
        if not isinstance(entry.txid, str) or len(entry.txid) != 64:
            raise ValueError('Invalid prevout TXID')
        bytes.fromhex(entry.txid)
        if type(entry.vout) is not int or entry.vout < 0:
            raise ValueError('Invalid prevout index')
        prevtxs.append({'txid': entry.txid, 'vout': entry.vout,
                        'scriptPubKey': script, 'amount': float(entry.amount)})
    # call_script_check explicitly restricts the RPC to signrawtransaction,
    # empty privkeys and no broadcasting; it checks byte-for-byte equality.
    return call_script_check(reader, raw.hex(), prevtxs)
