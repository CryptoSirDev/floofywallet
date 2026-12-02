"""Reconstruct a replacement plan from authenticated bytes and verified prevouts."""
from decimal import Decimal
from .offline_signing import RBF_SEQUENCE, p2pkh_script, atoms
from .send_plan import FrozenInput, make_send_plan
from .fee_replacement import plan_fee_replacement


def preview_replacement(reader, journal, txid, owner, password, fee):
    if journal.fee_parent(txid, owner) != txid or not reader.reconciliation_ready():
        raise ValueError('Transaction not eligible')
    raw = journal.recovery_raw(txid, owner, password)
    tx = reader.request('transaction', {'txid':txid})
    if tx.get('txid') != txid or tx.get('confirmations',0) != 0 or tx.get('blockhash'):
        raise ValueError('Original not unconfirmed')
    decoded = reader.decode_raw_transaction(raw)
    if decoded.get('txid') != txid or len(decoded['vout']) != 2:
        raise ValueError('Unsupported transaction')
    inputs = []
    for v in decoded['vin']:
        if v['sequence'] != RBF_SEQUENCE:
            raise ValueError('Not replaceable')
        prev = reader.request('transaction', {'txid':v['txid']})
        if prev.get('txid') != v['txid'] or type(prev.get('confirmations')) is not int or prev['confirmations'] < 1:
            raise ValueError('Previous output not verified')
        out, = [o for o in prev['vout'] if o['n'] == v['vout']]
        if out['scriptPubKey']['hex'].lower() != p2pkh_script(owner).hex():
            raise ValueError('Previous output not owned')
        inputs.append(FrozenInput(v['txid'],v['vout'],Decimal(str(out['value']))))
    dest, change = decoded['vout']
    address, = dest['scriptPubKey']['addresses']
    amount = Decimal(str(dest['value']))
    change_amount = Decimal(str(change['value']))
    old_fee = sum(u.amount for u in inputs)-amount-change_amount
    original = make_send_plan(inputs,address,amount,owner,change_amount,old_fee,sequence=RBF_SEQUENCE)
    replacement = plan_fee_replacement(original,raw,owner,fee,Decimal('.0001'),max_fee=Decimal('.1'))
    return original,replacement
