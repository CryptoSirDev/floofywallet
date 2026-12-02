"""Offline compatibility smoke test against a locally running FloofyChain Core.

Uses a fabricated, unspendable outpoint and a fixed public TEST key.
Never submits transactions or touches wallet.dat.
"""
import argparse
from decimal import Decimal
from types import SimpleNamespace
from getpass import getpass
from floofywallet.keys import address_from_private
from floofywallet.offline_signing import sign_p2pkh
from floofywallet.core_reader import LocalCoreReader
from floofywallet.core_tx_compat import compare_core_decoding


def make_fixture():
    test_key = (1).to_bytes(32, 'big')  # Public test vector; never fund it!
    address = address_from_private(test_key)
    inputs = (SimpleNamespace(txid='ab' * 32, vout=0, amount=Decimal('2.00000000')),)
    outputs = ((address, Decimal('1.99000000')),)
    return sign_p2pkh(inputs, outputs, test_key), inputs, outputs, address


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', default='http://127.0.0.1:8332')
    parser.add_argument('--user', required=True)
    args = parser.parse_args()
    password = getpass('Local Core RPC password (not stored): ')
    raw, inputs, outputs, address = make_fixture()
    reader = LocalCoreReader(args.url, args.user, password)
    txid = compare_core_decoding(reader, raw, inputs, outputs, address)
    print('PASS: local Core decoded the offline test transaction:', txid)
    print('No transaction was broadcast. This does not establish spendability or consensus acceptance.')


if __name__ == '__main__':
    main()
