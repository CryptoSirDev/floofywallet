"""Offline legacy P2PKH transaction signing experiments.

No RPC, no broadcasting, and no GUI integration. Compatibility with the
FloofyChain Core consensus rules must be verified before real-fund use.
"""
import hashlib
from decimal import Decimal
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, utils
from .base58check import decode
from .keys import _check_private_key, public_key_from_private, SECP256K1_ORDER
from .network_params import MAINNET

FINAL_SEQUENCE = 0xffffffff
RBF_SEQUENCE = 0xfffffffd

def validate_sequence(sequence):
    if type(sequence) is not int or sequence not in (FINAL_SEQUENCE, RBF_SEQUENCE):
        raise ValueError('Unsupported input sequence')
    return sequence

SATOSHI = Decimal('100000000')

def dsha(data):
    return hashlib.sha256(hashlib.sha256(data).digest()).digest()

def varint(n):
    if not 0 <= n <= 0xffffffffffffffff:
        raise ValueError('Invalid length')
    if n < 253: return bytes([n])
    if n <= 65535: return b'\xfd' + n.to_bytes(2, 'little')
    if n <= 4294967295: return b'\xfe' + n.to_bytes(4, 'little')
    return b'\xff' + n.to_bytes(8, 'little')

def push(data):
    if len(data) < 76: return bytes([len(data)]) + data
    if len(data) <= 255: return b'\x4c' + bytes([len(data)]) + data
    raise ValueError('Script element too long')

def p2pkh_script(address):
    payload = decode(address)
    if len(payload) != 21 or payload[0] != MAINNET.p2pkh_prefix:
        raise ValueError('Only mainnet P2PKH addresses are supported')
    return bytes.fromhex('76a914') + payload[1:] + bytes.fromhex('88ac')

def atoms(amount):
    if not isinstance(amount, Decimal) or not amount.is_finite():
        raise ValueError('Amount must be a finite Decimal')
    value = amount * SATOSHI
    if value != value.to_integral_value() or not 0 < value <= 2100000000000000:
        raise ValueError('Invalid output amount')
    return int(value)

def serialize(inputs, outputs, scripts, *, version=1, locktime=0, sequence=FINAL_SEQUENCE):
    if not inputs or not outputs or len(scripts) != len(inputs):
        raise ValueError('Invalid transaction inputs or outputs')
    sequence = validate_sequence(sequence)
    out = version.to_bytes(4, 'little') + varint(len(inputs))
    for u, script in zip(inputs, scripts):
        if len(u.txid) != 64 or len(bytes.fromhex(u.txid)) != 32 or not 0 <= u.vout <= 0xffffffff:
            raise ValueError('Invalid outpoint')
        out += bytes.fromhex(u.txid)[::-1] + u.vout.to_bytes(4, 'little')
        out += varint(len(script)) + script + sequence.to_bytes(4, 'little')
    out += varint(len(outputs))
    for address, amount in outputs:
        script = p2pkh_script(address)
        out += atoms(amount).to_bytes(8, 'little') + varint(len(script)) + script
    return out + locktime.to_bytes(4, 'little')

def sign_p2pkh(inputs, outputs, private_key, *, compressed=True, sequence=FINAL_SEQUENCE):
    """Sign all inputs owned by one key, returning raw tx bytes, never transmitting."""
    if not inputs or not outputs:
        raise ValueError('At least one input and output required')
    scalar = _check_private_key(private_key)
    pub = public_key_from_private(private_key, compressed=compressed)
    owner_hash = hashlib.new('ripemd160', hashlib.sha256(pub).digest()).digest()
    owner_script = bytes.fromhex('76a914') + owner_hash + bytes.fromhex('88ac')
    if len({(u.txid, u.vout) for u in inputs}) != len(inputs):
        raise ValueError('Duplicate outpoint')
    for u in inputs:
        if not hasattr(u, 'amount') or not isinstance(u.amount, Decimal) or u.amount <= 0:
            raise ValueError('Missing input amount')
    total_in = sum((atoms(u.amount) for u in inputs), 0)
    total_out = sum((atoms(a) for _, a in outputs), 0)
    if total_out >= total_in:
        raise ValueError('No positive transaction fee')
    key = ec.derive_private_key(scalar, ec.SECP256K1())
    scripts = []
    for i in range(len(inputs)):
        sighash_tx = serialize(inputs, outputs, [owner_script if j == i else b'' for j in range(len(inputs))], sequence=sequence)
        digest = dsha(sighash_tx + (1).to_bytes(4, 'little'))
        der = key.sign(digest, ec.ECDSA(utils.Prehashed(hashes.SHA256())))
        r, s = utils.decode_dss_signature(der)
        s = min(s, SECP256K1_ORDER - s)
        der = utils.encode_dss_signature(r, s)
        scripts.append(push(der + b'\x01') + push(pub))
    return serialize(inputs, outputs, scripts, sequence=sequence)
