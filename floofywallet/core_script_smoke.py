"""Optional local Core script check of a deterministic, fictional P2PKH spend.

Never broadcasts, unlocks the wallet, or sends private keys. The RPC may still
reject a fabricated prevout; report that as INCONCLUSIVE, never as success.
"""
import base64
import getpass
import json
from decimal import Decimal
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from .core_reader import LocalCoreReader
from .offline_signing import sign_p2pkh, p2pkh_script
from .keys import address_from_private
from types import SimpleNamespace

KEY = (1).to_bytes(32, 'big')  # public test vector, NEVER a real wallet secret
FAKE_TXID = 'ab' * 32
AMOUNT = Decimal('2.00000000')
OUTPUT = Decimal('1.99000000')

def check_result(result, original_hex):
    """PASS only if Core reports complete AND returns identical signed bytes."""
    if not isinstance(result, dict):
        return 'INCONCLUSIVE: unexpected Core response'
    if result.get('complete') is not True:
        return 'INCONCLUSIVE: Core did not validate the fictional prevout: ' + repr(result.get('errors', []))[:400]
    if not isinstance(result.get('hex'), str) or result['hex'].lower() != original_hex.lower():
        return 'INCONCLUSIVE: Core changed the signed transaction'
    if result.get('errors'):
        return 'INCONCLUSIVE: Core returned script errors'
    return 'PASS: Core reported complete and preserved the original signed transaction'

def corrupt_signature(raw_hex):
    """Alter a DER signature scalar, preserving transaction framing.

    This is a negative control: a Core that accepts both valid and tampered
    signatures is not demonstrating meaningful signature verification.
    """
    raw = bytearray.fromhex(raw_hex)
    # The deterministic test vector uses a standard DER-encoded ECDSA signature.
    # Locate its signature inside the scriptSig, not in arbitrary output data.
    if len(raw) < 45 or raw[4] not in (1, 2):
        raise ValueError('Unexpected test transaction layout')
    script_len = raw[41]
    script_start = 42
    if not 70 <= script_len <= 110 or raw[script_start + 1] != 0x30:
        raise ValueError('Unexpected P2PKH signature layout')
    der_start = script_start + 1
    if raw[der_start + 2] != 0x02:
        raise ValueError('Unexpected DER integer')
    r_len = raw[der_start + 3]
    if not 1 <= r_len <= 33:
        raise ValueError('Unexpected DER integer size')
    # Flip a low-order byte of R, retaining DER structure and encoded length.
    raw[der_start + 4 + r_len - 1] ^= 1
    return raw.hex()


def check_negative_result(result):
    if not isinstance(result, dict):
        return 'INCONCLUSIVE: unexpected negative-control response'
    if result.get('complete') is True:
        return 'FAILED: Core accepted a deliberately tampered signature'
    if result.get('complete') is False:
        return 'PASS: Core rejected the deliberately tampered signature'
    return 'INCONCLUSIVE: Core did not report negative-control completeness'


def call_script_check(reader, raw_hex, prevtx, *, expect_invalid=False):
    # Intentionally isolated from LocalCoreReader's read-only method allowlist.
    # Only the explicit signrawtransaction method is permitted; no privkeys.
    payload = json.dumps({'jsonrpc':'1.0','id':'floofy-script-smoke',
                          'method':'signrawtransaction',
                          'params':[raw_hex, prevtx if isinstance(prevtx, list) else [prevtx], [], 'ALL']}).encode()
    auth = base64.b64encode((reader.username + ':' + reader.password).encode()).decode()
    request = Request(reader.url, data=payload, method='POST', headers={
        'Content-Type':'application/json', 'Authorization':'Basic '+auth})
    try:
        with urlopen(request, timeout=reader.timeout) as response:
            data = response.read(262145)
    except (HTTPError, URLError, OSError, TimeoutError):
        return 'INCONCLUSIVE: Core RPC rejected the script check (no funds affected)'
    if len(data) > 262144:
        return 'INCONCLUSIVE: oversized Core response'
    try:
        result = json.loads(data)
    except (ValueError, UnicodeError):
        return 'INCONCLUSIVE: invalid Core response'
    if not isinstance(result, dict) or result.get('error'):
        return 'INCONCLUSIVE: Core returned an RPC error (possibly requires wallet unlock)'
    return (check_negative_result(result.get('result')) if expect_invalid
            else check_result(result.get('result'), raw_hex))

def main():
    print('FloofyWallet — fictional offline signature check; NO BROADCAST')
    url = input('Local RPC URL [http://127.0.0.1:22555]: ').strip() or 'http://127.0.0.1:22555'
    username = input('RPC username: ').strip()
    password = getpass.getpass('RPC password (hidden): ')
    try:
        reader = LocalCoreReader(url, username, password)
        address = address_from_private(KEY)
        input_utxo = SimpleNamespace(txid=FAKE_TXID, vout=0, amount=AMOUNT)
        raw_hex = sign_p2pkh([input_utxo], [(address, OUTPUT)], KEY).hex()
        prevtx = {'txid':FAKE_TXID, 'vout':0,
                  'scriptPubKey':p2pkh_script(address).hex(), 'amount':float(AMOUNT)}
        positive = call_script_check(reader, raw_hex, prevtx)
        print('Positive control:', positive)
        if not positive.startswith('PASS:'):
            print('Negative control skipped: positive control not established.')
            return 1
        negative = call_script_check(reader, corrupt_signature(raw_hex), prevtx,
                                     expect_invalid=True)
        print('Negative control:', negative)
        print('No transaction transmitted. This is not a real UTXO spend test.')
        return 0 if negative.startswith('PASS:') else 1
    except (ValueError, TypeError) as exc:
        print('FAILED:', exc)
        return 1

if __name__ == '__main__':
    raise SystemExit(main())
