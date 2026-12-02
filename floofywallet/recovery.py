"""Explicit retry of an existing signed transaction; never constructs a payment."""
from .core_broadcast import CoreRPCError, SubmissionRejected, SubmissionUncertain


def retry_broadcast(reader, journal, txid, owner, password):
    """One explicit attempt. Absence or rejection never releases reservations."""
    if getattr(journal, 'is_replacement_member', lambda _: False)(txid):
        raise ValueError('Replacement group requires group-aware recovery')
    raw = journal.recovery_raw(txid, owner, password)
    if not reader.reconciliation_ready():
        raise ValueError('Gateway mainnet not ready')
    state = reader.transaction_state(txid)
    if state in ('Pending', 'Confirmed'):
        return state  # Already observed; normal reconciliation owns state changes.
    if reader.decode_raw_transaction(raw).get('txid') != txid:
        raise ValueError('Decoded transaction ID mismatch')
    # Recheck the durable intent immediately before transmission. No new reservation.
    if journal.recovery_raw(txid, owner, password) != raw:
        raise ValueError('Recovery transaction changed')
    try:
        result = reader.request('broadcast', payload={'hex': raw.hex()})
        if result != txid:
            raise ValueError('Unexpected transaction ID')
    except CoreRPCError as exc:
        if exc.code in (-22, -25, -26):
            raise SubmissionRejected(txid, exc.code) from exc
        raise SubmissionUncertain(txid) from exc
    except Exception as exc:
        raise SubmissionUncertain(txid) from exc
    try:
        journal.mark_pending(txid)
    except Exception as exc:
        raise SubmissionUncertain(txid) from exc
    return 'Pending'


def retry_latest(reader, journal, txid, owner, password):
    """Explicit retry of the latest signed candidate, never an older fee version.

    A known member prevents relay; unknown evidence never releases funds.
    """
    members = journal.recovery_group(txid, owner)
    if txid != members[-1]:
        raise ValueError('Select the latest replacement')
    raw = journal.recovery_raw(txid, owner, password)
    if not reader.reconciliation_ready():
        raise ValueError('Gateway mainnet not ready')
    states = [reader.transaction_state(t) for t in members]
    if 'Confirmed' in states:
        return 'Confirmed'
    if 'Pending' in states:
        return 'Pending'
    if reader.decode_raw_transaction(raw).get('txid') != txid:
        raise ValueError('Decoded transaction ID mismatch')
    if journal.recovery_group(txid, owner) != members or journal.recovery_raw(txid, owner, password) != raw:
        raise ValueError('Recovery group changed')
    try:
        if reader.request('broadcast', payload={'hex':raw.hex()}) != txid:
            raise ValueError('Unexpected transaction ID')
        journal.mark_pending(txid)
    except CoreRPCError as exc:
        if exc.code in (-22,-25,-26):
            raise SubmissionRejected(txid, exc.code) from exc
        raise SubmissionUncertain(txid) from exc
    except Exception as exc:
        raise SubmissionUncertain(txid) from exc
    return 'Pending'
