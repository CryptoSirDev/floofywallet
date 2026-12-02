"""Optional read-only Core 4.0.4 decoder check with a public fictional fixture.

Run: python -m floofywallet.core_decode_smoke
No wallet keys, no transactions sent, no persistent credentials.
"""
import getpass
from decimal import Decimal
from .core_reader import LocalCoreReader, CoreReadError
from .offline_signing import dsha, atoms, p2pkh_script

RAW_HEX = (
    '0100000001' + 'ab'*32 +
    '000000006a473044022072997132ec8c850b08c91524ed377877e41acab75c3929f7ff1cde001d799d3d'
    '022062fa91b02114f060e05764a177c92e71f69363e06ccca988017d56ced789003601210279be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798'
    'ffffffff01c07fdc0b000000001976a914751e76e8199196d454941c45d1b3a323f1433bd688ac00000000'
)
EXPECTED_TXID = 'a5eb17b35c3256fe3d648a22d7371698d6cbb263add9270d2401cb8d17c59d23'
EXPECTED_ADDRESS = 'FGWP1xKhDP5RmV525TmUoEwX9mTZwp3sJn'


def check_decoder(reader):
    """Check a decoder response, never calling a broadcast RPC method."""
    raw = bytes.fromhex(RAW_HEX)
    if len(raw) != 191 or dsha(raw)[::-1].hex() != EXPECTED_TXID:
        raise CoreReadError('Local fixture checksum/size mismatch')
    info = reader.blockchain_info()
    if info.get('chain') != 'main' or info.get('initialblockdownload') is not False:
        raise CoreReadError('Core is not ready on mainnet')
    result = reader.decode_raw_transaction(raw)
    if result.get('txid', '').lower() != EXPECTED_TXID:
        raise CoreReadError('Core returned a different TXID')
    if result.get('size') != len(raw):
        raise CoreReadError('Core returned a different serialized size')
    if len(result['vin']) != 1 or len(result['vout']) != 1:
        raise CoreReadError('Core input/output count mismatch')
    vin = result['vin'][0]
    if vin.get('txid', '').lower() != 'ab'*32 or vin.get('vout') != 0:
        raise CoreReadError('Core input mismatch')
    output = result['vout'][0]
    if Decimal(str(output.get('value'))) != Decimal('1.99000000'):
        raise CoreReadError('Core output amount mismatch')
    if output.get('scriptPubKey', {}).get('hex', '').lower() != p2pkh_script(EXPECTED_ADDRESS).hex():
        raise CoreReadError('Core output script mismatch')
    return EXPECTED_TXID


def main():
    print('FloofyWallet — read-only Core decoder check (fictional transaction)')
    print('RPC credentials are used locally, not saved or printed.')
    url = input('Local RPC URL [http://127.0.0.1:22555]: ').strip() or 'http://127.0.0.1:22555'
    username = input('RPC username: ').strip()
    password = getpass.getpass('RPC password (hidden): ')
    try:
        reader = LocalCoreReader(url, username, password)
        del password
        txid = check_decoder(reader)
    except (CoreReadError, ValueError, OSError, KeyError, TypeError) as exc:
        print('FAILED:', str(exc))
        return 1
    print('PASS: Core 4.0.4 decoder agrees with the fictional transaction.')
    print('Fixture TXID:', txid)
    print('NO BROADCAST. This does NOT prove consensus script validation.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
