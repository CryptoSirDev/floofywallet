# FloofyWallet 1.0.0 — release preparation

Feature freeze: RC3.1 functionality retained; version metadata, executable icon and packaging only.

## Windows release gate
- Back up test vault and local submission journal. Do not delete the journal.
- Build with `powershell -ExecutionPolicy Bypass -File .\build-windows.ps1`.
- Launch `dist\FloofyWallet\FloofyWallet.exe`, verify version 1.0.0 and existing test wallet.
- Offline recovery: with an eligible test transaction, disconnect network, recheck, ensure no reservation release; reconnect and recheck.
- Verify previous RBF group reservations actually released (inspect journal or test the specific available change output, not merely any successful send).
- Run `powershell -ExecutionPolicy Bypass -File .\package-windows.ps1` to generate the one-folder ZIP and its SHA-256 checksum. Extract to a different folder and smoke test. This is portable packaging, not portable data storage.
- Installer, Windows package validation and GitHub publishing remain pending. Do not publish until validated.

## Known limitations
Experimental, unsigned, no independent security audit. Use disposable test wallets and small amounts only. Live unknown-transaction retransmission and rejected replacement recovery have not been independently demonstrated on mainnet; automated coverage exists. Gateway/explorer are trust dependencies. Unknown transactions can remain reserved indefinitely. Never distribute vaults or WIF keys.
