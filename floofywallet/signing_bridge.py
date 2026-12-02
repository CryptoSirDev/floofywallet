"""Offline-only bridge from a Core-checked accounting plan to audited signatures.

No GUI, RPC, disk storage or transaction broadcast. This is not Core consensus
validation and must not be used as authorization to transmit funds.
"""
from .keys import address_from_private
from .offline_signing import sign_p2pkh, atoms
from .signed_tx_audit import audit_signed_p2pkh
from .send_plan import SendPlan


def sign_verified_plan_offline(plan, private_key, owner_address, *,
                               verified_snapshot, current_snapshot, compressed=True):
    """Fail closed if inputs or owner differ from the checked snapshot."""
    if not isinstance(plan, SendPlan) or not plan.inputs or not plan.outputs:
        raise ValueError('Missing verified signing plan')
    if not isinstance(verified_snapshot, (tuple, list)) or not verified_snapshot:
        raise ValueError('No Core-verified UTXO snapshot')
    expected = tuple((u.txid, u.vout, u.amount) for u in plan.inputs)
    verified = tuple(verified_snapshot)
    current = tuple(current_snapshot) if current_snapshot is not None else ()
    if len(set(verified)) != len(verified) or verified != current:
        raise ValueError('Core verification is stale or contains duplicates')
    if len(set(expected)) != len(expected) or not set(expected).issubset(set(verified)):
        raise ValueError('Selected inputs not Core-verified')
    if address_from_private(private_key, compressed=compressed) != owner_address:
        raise ValueError('Private key does not match the verified owner')
    if sum(atoms(u.amount) for u in plan.inputs) - sum(atoms(v) for _, v in plan.outputs) != plan.fee_atoms:
        raise ValueError('Accounting plan changed')
    raw = sign_p2pkh(plan.inputs, plan.outputs, private_key, compressed=compressed, sequence=plan.sequence)
    audit_signed_p2pkh(raw, plan.inputs, plan.outputs, owner_address, sequence=plan.sequence)
    return raw
