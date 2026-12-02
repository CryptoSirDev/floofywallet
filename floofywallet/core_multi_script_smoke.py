"""Optional two-input Core script verification with fictional prevouts. Never broadcasts."""
import getpass
from decimal import Decimal
from types import SimpleNamespace
from .core_reader import LocalCoreReader
from .core_script_smoke import KEY, call_script_check, corrupt_signature
from .keys import address_from_private
from .offline_signing import sign_p2pkh, p2pkh_script


def build_fixture():
    address = address_from_private(KEY)
    inputs = [SimpleNamespace(txid='ab'*32, vout=0, amount=Decimal('2.00000000')),
              SimpleNamespace(txid='cd'*32, vout=1, amount=Decimal('3.00000000'))]
    raw = sign_p2pkh(inputs, [(address, Decimal('4.99000000'))], KEY).hex()
    prevtxs = [{'txid': u.txid, 'vout': u.vout,
                'scriptPubKey': p2pkh_script(address).hex(), 'amount': float(u.amount)}
               for u in inputs]
    return raw, prevtxs


def main():
    print('FloofyWallet — two fictional inputs, Core script check; NO BROADCAST')
    url = input('Local RPC URL [http://127.0.0.1:22555]: ').strip() or 'http://127.0.0.1:22555'
    username = input('RPC username: ').strip()
    password = getpass.getpass('RPC password (hidden): ')
    try:
        reader = LocalCoreReader(url, username, password)
        raw, prevtxs = build_fixture()
        positive = call_script_check(reader, raw, prevtxs)
        print('Two-input positive control:', positive)
        if not positive.startswith('PASS:'):
            print('Negative control skipped; positive control not established.')
            return 1
        negative = call_script_check(reader, corrupt_signature(raw), prevtxs, expect_invalid=True)
        print('Two-input negative control:', negative)
        print('NO BROADCAST. This is not a real UTXO spend test.')
        return 0 if negative.startswith('PASS:') else 1
    except (ValueError, TypeError) as exc:
        print('FAILED:', exc)
        return 1

if __name__ == '__main__':
    raise SystemExit(main())
