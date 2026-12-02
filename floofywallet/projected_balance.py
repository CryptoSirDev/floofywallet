"""Display-only projection; never used for coin selection or spendability."""
from decimal import Decimal


def outgoing_projection(summary, history, local):
    """Return (outgoing debit, projected balance), or None if no known pending send.

    A None balance means the explorer snapshot or submission state is uncertain.
    Only confirmed history consistent with the reported balance permits arithmetic.
    """
    confirmed = {t.txid.lower(): t for t in history if t.block_height > 0}
    pending = {t.txid.lower(): t.amount for t in history
               if not t.block_height and t.amount < 0 and t.txid.lower() not in confirmed}
    # Until group reconciliation is integrated, do not count competing candidates.
    grouped = {t.txid.lower() for t in local if getattr(t, 'replacement_group', '')}
    for key in grouped:
        pending.pop(key, None)
    uncertain = any(getattr(t, "replacement_group", "") and (t.state not in ("Confirmed", "Superseded") or (t.state == "Confirmed" and t.txid.lower() not in confirmed)) for t in local)
    for t in local:
        key = t.txid.lower()
        if key in grouped or key in confirmed or t.amount >= 0 or t.state == 'Rejected':
            continue
        if t.state == 'Pending':
            pending[key] = t.amount
        elif t.state in ('Awaiting verification', 'Rejected - verifying', 'Confirmed'):
            uncertain = True
    if not pending:
        return (None, None) if uncertain else None
    debit = -sum(pending.values(), Decimal(0))
    consistent = (len(confirmed) == summary.txcount
                  and len(confirmed) == sum(t.block_height > 0 for t in history)
                  and sum((t.amount for t in confirmed.values()), Decimal(0)) == summary.balance)
    if uncertain or not consistent or debit > summary.balance:
        return debit, None
    return debit, summary.balance - debit
