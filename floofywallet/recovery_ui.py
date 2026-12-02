"""Read-only recovery eligibility and reconstruction of audited fee plans."""
from decimal import Decimal
from .addresses import encode_p2pkh
from .offline_signing import RBF_SEQUENCE, atoms
from .send_plan import FrozenInput, SendPlan
from .signed_tx_audit import audit_signed_p2pkh


def actions(journal, owner, txid):
    try:
        members = journal.recovery_group(txid, owner)
    except ValueError:
        return ()
    with journal.connect() as db:
        row = db.execute('SELECT s.state FROM submissions s JOIN recovery_payloads p ON p.txid=s.txid WHERE s.txid=? AND s.owner=?', (txid, owner)).fetchone()
    result = ('recheck',)
    if row and txid == members[-1]:
        result += ('retry',)
    if row and journal.fee_parent(txid, owner) == txid:
        result += ('increase',)
    return result


def reconstruct(reader, raw, owner, txid):
    if not reader.reconciliation_ready():
        raise ValueError('Gateway not ready')
    decoded = reader.decode_raw_transaction(raw)
    if decoded.get('txid') != txid:
        raise ValueError('TXID mismatch')
    inputs = []
    for vin in decoded['vin']:
        if vin['sequence'] != RBF_SEQUENCE:
            raise ValueError('Not replaceable')
        prev = reader.request('transaction', {'txid':vin['txid']})
        if prev.get('txid') != vin['txid'] or type(prev.get('confirmations')) is not int or prev['confirmations'] < 1:
            raise ValueError('Unverified previous output')
        matches = [v for v in prev['vout'] if v['n'] == vin['vout']]
        if len(matches) != 1:
            raise ValueError('Previous output mismatch')
        from .offline_signing import p2pkh_script
        if matches[0]['scriptPubKey']['hex'].lower() != p2pkh_script(owner).hex():
            raise ValueError('Previous output owner mismatch')
        inputs.append(FrozenInput(vin['txid'], vin['vout'], Decimal(str(matches[0]['value']))))
    outputs = []
    for i, v in enumerate(decoded['vout']):
        script = bytes.fromhex(v['scriptPubKey']['hex'])
        if v['n'] != i or len(script) != 25 or script[:3] != b'\x76\xa9\x14' or script[-2:] != b'\x88\xac':
            raise ValueError('Unsupported output')
        outputs.append((encode_p2pkh(script[3:23]), Decimal(str(v['value']))))
    fee = sum(atoms(u.amount) for u in inputs) - sum(atoms(v) for _,v in outputs)
    audit_signed_p2pkh(raw, inputs, outputs, owner, sequence=RBF_SEQUENCE)
    return SendPlan(tuple(inputs), tuple(outputs), fee, RBF_SEQUENCE)
