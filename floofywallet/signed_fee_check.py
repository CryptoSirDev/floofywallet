"""Check the actual signed transaction size against the chosen fee rate.

This is a local arithmetic guard, not a network fee quote or broadcast approval.
"""
from decimal import Decimal, ROUND_CEILING


def check_signed_fee(raw, fee_atoms, rate_per_kb):
    if not isinstance(raw, bytes) or not raw or len(raw) > 100000:
        raise ValueError('Invalid signed transaction')
    if type(fee_atoms) is not int or fee_atoms <= 0:
        raise ValueError('Invalid transaction fee')
    if not isinstance(rate_per_kb, Decimal) or not rate_per_kb.is_finite() or rate_per_kb <= 0:
        raise ValueError('Invalid fee rate')
    atoms_per_kb = rate_per_kb * Decimal(100000000)
    minimum = int((atoms_per_kb * len(raw) / 1000).to_integral_value(rounding=ROUND_CEILING))
    if fee_atoms < minimum:
        raise ValueError('Estimated fee is below the selected rate for the actual signed size; preview again')
    return len(raw), minimum
