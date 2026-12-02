# Core Qt reference (8 November 2026)

A fictional transaction was decoded in the user's real FloofyChain Core Qt. Its TXID was `a5eb17b35c3256fe3d648a22d7371698d6cbb263add9270d2401cb8d17c59d23`, size 191 bytes, with one input and a P2PKH output of 1.99000000 FLOOF.

`tests/test_core_qt_actual_fixture.py` cross-checks local TXID, output value and script against that response. This confirms decoding compatibility for this fixture only, not consensus signature validity or mempool acceptance. No real funds or keys involved.

Next: validate signatures against Core with a spendable test UTXO, integrate offline signing in Send, Windows testing, packaging. Broadcasting remains disabled.
