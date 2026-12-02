"""Read-only comparison of a locally signed transaction with Core decoding."""
from decimal import Decimal, InvalidOperation
from .core_reader import CoreReadError
from .offline_signing import dsha, atoms, p2pkh_script
from .signed_tx_audit import audit_signed_p2pkh

def compare_core_decoding(reader, raw, inputs, outputs, owner_address):
    """Cross-check Core's decoder; does not prove mempool or consensus acceptance."""
    audit_signed_p2pkh(raw, inputs, outputs, owner_address)
    decoded = reader.decode_raw_transaction(raw)
    if decoded.get("txid", "").lower() != dsha(raw)[::-1].hex():
        raise CoreReadError("Core transaction ID differs")
    vin, vout = decoded.get("vin"), decoded.get("vout")
    if not isinstance(vin, list) or not isinstance(vout, list):
        raise CoreReadError("Invalid Core transaction structure")
    if len(vin) != len(inputs) or len(vout) != len(outputs):
        raise CoreReadError("Core input/output counts differ")
    for actual, expected in zip(vin, inputs):
        if not isinstance(actual, dict) or not isinstance(actual.get("txid"), str) or type(actual.get("vout")) is not int:
            raise CoreReadError("Invalid Core input")
        if actual["txid"].lower() != expected.txid.lower() or actual["vout"] != expected.vout:
            raise CoreReadError("Core input differs")
    for actual, (address, amount) in zip(vout, outputs):
        try:
            if not isinstance(actual, dict) or isinstance(actual.get("value"), bool):
                raise CoreReadError("Invalid Core output")
            value = Decimal(str(actual["value"]))
            script = actual["scriptPubKey"]["hex"]
        except (KeyError, TypeError, ValueError, InvalidOperation, AttributeError) as exc:
            raise CoreReadError("Invalid Core output") from exc
        if not isinstance(script, str) or not value.is_finite() or value * 100000000 != atoms(amount) or script.lower() != p2pkh_script(address).hex():
            raise CoreReadError("Core output differs")
    return decoded["txid"]
