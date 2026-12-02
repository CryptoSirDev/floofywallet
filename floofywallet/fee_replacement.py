"""Offline replacement planning only. No journal mutation or relay authorization."""
from decimal import Decimal, ROUND_CEILING
from .offline_signing import RBF_SEQUENCE, SATOSHI, atoms
from .send_plan import SendPlan, make_send_plan
from .signed_tx_audit import audit_signed_p2pkh
from .coin_selection import DUST_FLOOF


def plan_fee_replacement(original, raw, owner, new_fee, incremental_rate, *, max_fee):
    """Preserve all inputs and payment; reduce only the explicit change output.

    Rates are FLOOF/kB. Caller must independently verify original input amounts,
    current relay policy, journal identity and user authorization before signing.
    No dust removal or additional inputs in this conservative first version.
    """
    if not isinstance(original, SendPlan) or original.sequence != RBF_SEQUENCE:
        raise ValueError('Original does not opt in to RBF')
    if len(original.outputs) != 2 or original.outputs[1][0] != owner or original.outputs[0][0] == owner:
        raise ValueError('Unambiguous change output required')
    audit_signed_p2pkh(raw, original.inputs, original.outputs, owner, sequence=RBF_SEQUENCE)
    if sum(atoms(u.amount) for u in original.inputs) - sum(atoms(v) for _,v in original.outputs) != original.fee_atoms:
        raise ValueError('Original accounting mismatch')
    fee = atoms(new_fee)
    if fee > atoms(max_fee) or fee <= original.fee_atoms:
        raise ValueError('Replacement fee outside approved range')
    rate = atoms(incremental_rate)
    # Conservative maximum legacy size: uncompressed pubkeys and maximum signature.
    size = 18 + 181 * len(original.inputs) + 34 * len(original.outputs)
    minimum_delta = int((Decimal(rate) * size / 1000).to_integral_value(rounding=ROUND_CEILING))
    if fee - original.fee_atoms < minimum_delta or fee * len(raw) <= original.fee_atoms * size:
        raise ValueError('Replacement fee or fee rate too low')
    change = original.outputs[1][1] - Decimal(fee-original.fee_atoms)/SATOSHI
    if change < DUST_FLOOF:
        raise ValueError('Insufficient non-dust change')
    destination, amount = original.outputs[0]
    return make_send_plan(original.inputs, destination, amount, owner, change, new_fee, sequence=RBF_SEQUENCE)
