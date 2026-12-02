# RC3 Windows acceptance checklist

Use a disposable wallet, backed-up WIF, and small amounts only. Do not delete the journal or use your main wallet. No server changes required for these tests. This is an unsigned, unaudited release candidate, not a production release.

1. Extract into a fresh directory. Run `powershell -ExecutionPolicy Bypass -File .\build-windows.ps1`. Expect 336 automated tests and a successful build. Launch `dist\FloofyWallet\FloofyWallet.exe`.
2. Open a test vault, verify Dashboard, Receive, History, and Settings. Confirm the title is 1.0.0 for the final build (1.0.0-rc3.1 for the original candidate). Verify old confirmed transactions do not offer recovery actions.
3. Fund the test wallet with a small amount and wait for confirmation. Send 1 FLOOF to a second test address you control, retaining enough change. Record the TXID, fee, and projected balance. Verify one password authorization and no duplicate send.
4. Before the transaction confirms, open History > Recovery options. Recheck; Retry broadcast should report Pending for a known transaction without creating a new payment. Cancel any authorization prompt to verify no action occurs. A wrong password must not relay anything.
5. While the original is still unconfirmed, select Increase fee. Enter a total fee greater than the original (e.g. 0.02 FLOOF if original is around 0.00227 FLOOF). Verify the recipient, amount, and old/new fees. Cancel first; no new TXID should appear. Repeat and approve. Core may reject the replacement; record the exact message rather than repeatedly raising fees. Never exceed 0.1 FLOOF total fee. If the original confirms first, use a fresh small test send.
6. If accepted, record the replacement TXID and inspect both in the explorer. Only the fee and change should differ economically. Projected balance may be unavailable while a replacement group is unresolved; it must not deduct two payments. Older candidate should only offer Recheck.
7. Close and reopen the wallet while unresolved. Verify reservations persist and the same inputs cannot be selected for another send. Do not intentionally double-spend or delete local files.
8. Wait for six confirmations of the winning candidate. Verify the other candidate is Superseded, recovery options disappear, balance/history reconcile and remaining change is spendable. If the original wins instead, the same checks apply in reverse.
9. With the network disconnected, use Recheck on an active test transaction. It should report failure without releasing reservations. Reconnect and recheck. Do not deliberately induce a broadcast failure with significant funds.

Record screenshots or exact error messages for failures. Real Core fee policy, Windows GUI and end-to-end relay remain unverified until these checks pass. Transactions without a confirmed candidate may remain reserved indefinitely; there is no force-release or cancellation. Deep reorgs are not handled by the terminal-state policy.
