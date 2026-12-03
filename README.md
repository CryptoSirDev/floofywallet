# FloofyWallet v1.0.1

![Floofy mascot](floofywallet/assets/Floofy_Icon.png)

Open-source, non-custodial desktop wallet for FloofyChain (FLOOF), developed by **CryptoSirDev**.

**Experimental mainnet wallet — not independently audited. Use disposable wallets and small test amounts only.**

**Your FLOOF, your keys, your future.**

Version 1.0.1 is now available. This update clarifies mainnet terminology across the interface and adds the slogan to the welcome screen without changing transaction signing, encryption, RBF, Gateway communication or UTXO management.

## Downloads

**[View the v1.0.1 release](https://github.com/CryptoSirDev/floofywallet/releases/tag/v1.0.1)**

| File | Description |
| --- | --- |
| [FloofyWallet-1.0.1-Setup.exe](https://github.com/CryptoSirDev/floofywallet/releases/download/v1.0.1/FloofyWallet-1.0.1-Setup.exe) | Windows installer |
| [FloofyWallet-1.0.1-Windows.zip](https://github.com/CryptoSirDev/floofywallet/releases/download/v1.0.1/FloofyWallet-1.0.1-Windows.zip) | Portable Windows application |
| [SHA256SUMS.txt](https://github.com/CryptoSirDev/floofywallet/releases/download/v1.0.1/SHA256SUMS.txt) | SHA-256 integrity checksums |

[Previous releases](https://github.com/CryptoSirDev/floofywallet/releases)

### Installation

- **Installer:** download the setup executable, verify its checksum, and follow the installation wizard. A Start menu shortcut and optional desktop shortcut are provided.
- **Portable:** verify the ZIP checksum, extract the entire archive and run `FloofyWallet.exe`. Keep the application files together. The portable package does not require installation, but wallet data is still stored locally outside the application folder.
- No local FloofyChain Core installation is required.

The Windows binaries are unsigned; Windows may display a publisher or SmartScreen warning. A matching checksum verifies integrity against the published manifest, not publisher identity or security.

To verify a download in PowerShell, run the appropriate command and compare the hash with the corresponding entry in `SHA256SUMS.txt`:

```powershell
Get-FileHash .\FloofyWallet-1.0.1-Setup.exe -Algorithm SHA256
Get-FileHash .\FloofyWallet-1.0.1-Windows.zip -Algorithm SHA256
```

## Features

- Create a wallet or import a WIF private key.
- Password-encrypted local vault and local transaction signing.
- Receive and send FLOOF, with transaction previews.
- Explorer-reported balances and transaction history with automatic updates.
- Legacy P2PKH transactions.
- HTTPS Wallet Gateway integration for selected UTXO verification, network genesis checks, signed transaction compatibility and broadcast.
- Persistent input reservations and reconciliation for uncertain submissions.
- Opt-in Replace-by-Fee (RBF), transaction recheck and safe retry of signed transactions.
- Windows installer and portable distribution.

**BIP39 recovery phrases are not supported in this release.** Back up your WIF securely; never share your private key or wallet password.

## Transaction recovery

Open **History → Recovery options** for eligible local transactions:

| Action | Purpose |
| --- | --- |
| Recheck transaction | Check transaction status and reconcile local records. |
| Retry broadcast | Relay the same signed bytes when the transaction is unknown. |
| Increase fee | Prepare an opt-in RBF replacement, preserving the recipient and amount and reducing only change. |

The wallet retains the original transaction and replacement history. Once the group is resolved after six confirmations, the confirmed transaction is retained and the alternatives are marked as superseded.

Unknown transactions remain reserved. Never delete the submission journal to bypass reservations. Legacy transactions without encrypted signed bytes cannot be retried. Fee replacement requires a known unconfirmed parent and sufficient change. Local fee limits are provisional; Core decides relay acceptance. See [RC3-TEST-PLAN.md](RC3-TEST-PLAN.md) for recovery testing.

The projected balance is an estimate after pending outgoing transactions, including fees, when explorer history and balance agree. If data is incomplete or submission status is uncertain, the projection is unavailable. It is not a spendable balance.

## Security and limitations

- This release has not undergone an independent security audit. Do not use it to store significant funds.
- The explorer discovers address history and UTXOs; the gateway verifies known outpoints and relays transactions. These are trust and availability dependencies. The genesis check is not independent full-node validation.
- Never expose raw Core RPC publicly.
- Keep secure backups of private keys and local wallet data. Never distribute vaults or WIF keys. This release does not change the vault format.
- Some rejection and unknown-transaction recovery scenarios have only been tested using simulations.
- Windows binaries are not digitally signed. Build dependencies are not fully locked.

## Testing

The RC3.1 code passed 342 automated test executions, including inherited tests, and the desktop module passed Pyflakes. Manual testing covered mainnet sends and receives, RBF fee replacement, automatic reconciliation, reservation release, restart persistence, network interruption and recovery, Windows installation, uninstallation and reinstallation with wallet data preserved, and portable distribution.

These tests do not constitute a security audit or guarantee correct behavior in every network condition.

## Run from source

Python 3.10+ on Windows:

```powershell
python -m pip install -r requirements-desktop.txt
python -m floofywallet.desktop
```

### Run tests

```powershell
python -m unittest discover -s tests -v
```

### Build and package for Windows

From the source directory in PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File .\build-windows.ps1
powershell -ExecutionPolicy Bypass -File .\package-windows.ps1
```

The build script creates an isolated environment and a one-folder distribution under `dist/FloofyWallet`. The packaging script creates the portable ZIP and SHA-256 manifest under `release/`. Dependencies are downloaded from PyPI and are not fully locked.

With Inno Setup installed, build the installer:

```powershell
powershell -ExecutionPolicy Bypass -File .\build-installer.ps1
```

Test the resulting binaries on Windows before distribution. See [RELEASE-CHECKLIST.md](RELEASE-CHECKLIST.md) for release validation guidance.

## Roadmap

The next planned feature release, **1.1.0**, focuses on UI and usability improvements, including larger, consistent password and confirmation dialogs, clearer messages and a more polished interface. Security and stability fixes take priority.

## Feedback

Report reproducible problems or suggestions through [GitHub Issues](https://github.com/CryptoSirDev/floofywallet/issues). Never include private keys, passwords, wallet backups or other sensitive information in public reports.

## License and credits

MIT — see [LICENSE](LICENSE).

Developed by **CryptoSirDev** for the FloofyChain community.
