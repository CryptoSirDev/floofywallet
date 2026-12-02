# FloofyWallet 1.0.0

Experimental non-custodial desktop wallet for FloofyChain (FLOOF). **Not audited; use disposable test wallets and small test amounts only.**

## Features

- Create a wallet or import a WIF private key; encrypted local vault. Back up the WIF securely. BIP39 recovery phrases are not supported in this release.
- Receive, view explorer-reported balances and history, preview and sign legacy P2PKH transactions locally.
- Verify selected UTXOs, network genesis and signed transaction compatibility through the fixed HTTPS Wallet Gateway; broadcast locally signed transactions.
- Persistent input reservations and reconciliation for uncertain submissions. Do not delete the submission journal to bypass reservations.

No local Core installation is required for the desktop client. The explorer discovers address history and UTXOs; the gateway verifies known outpoints and relays transactions. These services remain trust and availability dependencies. The genesis check is not independent full-node validation. Never expose raw Core RPC publicly.

The dashboard shows an estimated balance after pending outgoing transactions (including fees) when the explorer history and balance agree. If data is incomplete or submission status is uncertain, the projection is unavailable. This is not a spendable balance.

## Recovery

History offers Recovery options for active local reservations. Retry relays the same signed bytes; Increase fee uses opt-in RBF and reduces change only. Unknown transactions remain reserved. Legacy transactions without encrypted signed bytes cannot be retried. Fee replacement requires a known unconfirmed parent and sufficient change. Local fee limits are provisional; Core decides relay acceptance. See RC3-TEST-PLAN.md for recovery testing.

## Run on Windows

Python 3.10+:

```powershell
python -m pip install -r requirements-desktop.txt
python -m floofywallet.desktop
```

Keep existing vault backups; never distribute vaults or WIF keys. This release does not change the vault format.

## Tests

```powershell
python -m unittest discover -s tests -v
```

## Build a Windows executable

Run `build-windows.ps1` in PowerShell from the extracted source directory. The script creates an isolated build environment and a one-folder distribution under `dist/FloofyWallet`. Keep the entire folder together. The executable is unsigned and must be tested on Windows before distribution. The build downloads dependencies from PyPI; versions are not fully locked.

## License

MIT — see LICENSE.

## Package for Windows

After a successful build, run `package-windows.ps1` to create the ZIP and SHA-256 manifest in `release/`. See `RELEASE-CHECKLIST.md` for outstanding release gates.
