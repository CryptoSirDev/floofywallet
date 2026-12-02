"""Immutable pre-signing accounting check; no keys, network or broadcast."""
from dataclasses import dataclass
from decimal import Decimal
from .offline_signing import atoms, p2pkh_script, FINAL_SEQUENCE, validate_sequence

@dataclass(frozen=True)
class FrozenInput:
    txid: str
    vout: int
    amount: Decimal

@dataclass(frozen=True)
class SendPlan:
    inputs: tuple
    outputs: tuple
    fee_atoms: int
    sequence: int = FINAL_SEQUENCE

def make_send_plan(selected, destination, amount, change_address, change, expected_fee, *, sequence=FINAL_SEQUENCE):
    validate_sequence(sequence)
    # Copy mutable explorer UTXOs into an immutable accounting snapshot.
    # Later mutations to the source objects cannot silently change what is signed.
    selected = tuple(FrozenInput(u.txid, u.vout, u.amount) for u in selected)
    if not selected or len({(u.txid, u.vout) for u in selected}) != len(selected):
        raise ValueError('Empty or duplicate inputs')
    for u in selected:
        if not isinstance(u.txid, str) or len(u.txid) != 64:
            raise ValueError('Invalid input txid')
        try:
            bytes.fromhex(u.txid)
        except ValueError as exc:
            raise ValueError('Invalid input txid') from exc
        if type(u.vout) is not int or not 0 <= u.vout <= 0xffffffff:
            raise ValueError('Invalid input index')
        if not isinstance(u.amount, Decimal) or not u.amount.is_finite() or u.amount <= 0:
            raise ValueError('Invalid input amount')
    p2pkh_script(destination)
    p2pkh_script(change_address)
    if not isinstance(change, Decimal) or not change.is_finite() or change < 0:
        raise ValueError('Invalid change')
    outputs = ((destination, amount),) + (((change_address, change),) if change else ())
    total_in = sum(atoms(u.amount) for u in selected)
    total_out = sum(atoms(v) for _, v in outputs)
    fee = total_in - total_out
    if fee <= 0 or fee != atoms(expected_fee):
        raise ValueError('Input/output/fee mismatch')
    return SendPlan(selected, outputs, fee, sequence)
