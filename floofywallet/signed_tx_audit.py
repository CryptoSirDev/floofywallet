"""Strict read-only audit of locally signed legacy P2PKH transactions.

Does not authorize relay or establish FloofyChain consensus compatibility.
"""
import hashlib
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, utils
from .offline_signing import dsha, serialize, p2pkh_script, FINAL_SEQUENCE, validate_sequence
from .keys import SECP256K1_ORDER


def audit_signed_p2pkh(raw, inputs, outputs, owner_address, *, sequence=FINAL_SEQUENCE):
    if not isinstance(raw, bytes) or len(raw) > 100000 or not inputs or not outputs:
        raise ValueError('Invalid signed transaction')
    sequence = validate_sequence(sequence)
    pos = 0
    def take(n):
        nonlocal pos
        if n < 0 or pos + n > len(raw):
            raise ValueError('Truncated transaction')
        b = raw[pos:pos+n]
        pos += n
        return b
    def vi():
        n = take(1)[0]
        if n < 253: return n
        size = {253: 2, 254: 4, 255: 8}[n]
        value = int.from_bytes(take(size), 'little')
        if value < (253 if size == 2 else 65536 if size == 4 else 4294967296):
            raise ValueError('Noncanonical varint')
        return value
    version = int.from_bytes(take(4), 'little')
    if version != 1 or vi() != len(inputs):
        raise ValueError('Unexpected version or input count')
    scripts = []
    for u in inputs:
        if take(32) != bytes.fromhex(u.txid)[::-1] or int.from_bytes(take(4), 'little') != u.vout:
            raise ValueError('Outpoint mismatch')
        n = vi()
        if n > 200: raise ValueError('Oversized input script')
        scripts.append(take(n))
        if take(4) != sequence.to_bytes(4, 'little'): raise ValueError('Unexpected sequence')
    if vi() != len(outputs): raise ValueError('Output count mismatch')
    for address, amount in outputs:
        from .offline_signing import atoms
        if int.from_bytes(take(8), 'little') != atoms(amount):
            raise ValueError('Output value mismatch')
        n = vi()
        if take(n) != p2pkh_script(address):
            raise ValueError('Output script mismatch')
    if take(4) != b'\x00'*4 or pos != len(raw):
        raise ValueError('Unexpected locktime or trailing data')
    owner_script = p2pkh_script(owner_address)
    for i, script in enumerate(scripts):
        if len(script) < 2: raise ValueError('Missing signature')
        siglen = script[0]
        if not 8 <= siglen <= 74 or 1 + siglen >= len(script):
            raise ValueError('Invalid signature push')
        signature = script[1:1+siglen]
        publen = script[1+siglen]
        pub = script[2+siglen:]
        if publen != len(pub) or publen not in (33, 65) or signature[-1] != 1:
            raise ValueError('Invalid public key or sighash type')
        if hashlib.new('ripemd160', hashlib.sha256(pub).digest()).digest() != owner_script[3:23]:
            raise ValueError('Public key does not own outpoint')
        r, s = utils.decode_dss_signature(signature[:-1])
        if not (1 <= r < SECP256K1_ORDER and 1 <= s <= SECP256K1_ORDER // 2):
            raise ValueError('Noncanonical signature scalar')
        digest = dsha(serialize(inputs, outputs, [owner_script if j == i else b'' for j in range(len(inputs))], sequence=sequence) + b'\x01\x00\x00\x00')
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256K1(), pub).verify(
            signature[:-1], digest, ec.ECDSA(utils.Prehashed(hashes.SHA256())))
    return True
