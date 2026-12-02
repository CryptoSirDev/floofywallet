RC3 development checkpoint (not a release): encrypted signed transaction persistence only. New desktop submissions store the signed bytes atomically with the reservation, encrypted with AES-GCM and a password-derived scrypt key. Existing records remain readable but cannot be retransmitted from this data alone. No retry UI or RBF implementation yet. Do not distribute as a finished release. No server changes.

Dev2: explicit retry backend in recovery.py. It retransmits only the original encrypted journal payload, verifies network and decoded TXID, skips known transactions, never releases reservations on rejection/timeout and never automatically retries. UI and RBF still pending. No live broadcasts performed in tests.

Dev3: new desktop send plans explicitly opt in to BIP125 with sequence 0xfffffffd on every input. Serialization, signature preimages and submission audits use the same immutable plan sequence. Legacy defaults preserved. Fee replacement and recovery UI are not implemented. Offline tests only; no live relay validation.

Dev4: offline fee replacement planner only. Audits original signed bytes against supplied plan, preserves inputs and recipient, reduces explicit change, enforces fee cap and conservative incremental fee/rate checks. Rejects ambiguous self-payments, missing change and dust. Input values and live policy still require independent verification; no replacement signing integration, journal linkage or broadcast yet.

Dev5: atomic encrypted replacement staging and shared reservation, conservative projection (unknown while group unresolved). Group retry and ordinary reconciliation deliberately blocked until group-aware reconciliation is implemented. No UI or broadcast integration.

## Development 6
Group reconciliation resolves only when exactly one candidate is reported Confirmed by the gateway (six confirmations under current GatewayReader policy). The other candidates become Superseded, encrypted payloads are removed and the shared reservation is released atomically. Unknown, pending or contradictory evidence retains reservations. This does not resolve a group with no confirmed candidate; retry and replacement broadcast integration remain outstanding. Deep reorganizations are not handled by this terminal-state policy.

Development 7: gateway replacement submission verifies the parent is unconfirmed and previous output values/scripts, checks signed fee and decoded TXID, stages the audited candidate before relay, and preserves reservations on rejection/uncertainty. Caller must explicitly authorize the signed candidate and supply independently verified incremental relay policy. No UI integration or live Core validation yet. Group retry and unknown-group recovery remain blocked. Tests use simulated gateway responses.

## Development 8
Explicit latest-candidate retry for unresolved groups. No release on absence; any known member blocks relay. No UI yet.

Development 9: History recovery controls, owner/latest eligibility, audited reconstruction from Gateway previous outputs, explicit total fee confirmation. Local conservative fee floor 0.01 FLOOF/kB, maximum total fee 100 FLOOF. Actual Core policy may differ. GUI operations are synchronous and Windows GUI has not been exercised in this environment. No live broadcasts performed. Unknown reservations are never forcibly released.

Development 9: History recovery menu, explicit retry authorization, and fee preview reconstructed from authenticated signed bytes and confirmed previous outputs. Fixed provisional incremental rate 0.0001 FLOOF/kB and total fee cap 0.1 FLOOF; Core remains final policy authority. GUI network calls are synchronous, as in existing Send. PyQt5 unavailable in development environment; GUI execution and real Core acceptance still require Windows testing. Unknown or rejected payments can remain reserved indefinitely; no forced release. Not a production release.

RC3 acceptance candidate: removed duplicate recovery UI and inconsistent 100 FLOOF fee path. Single eligibility-filtered menu uses 0.1 FLOOF total cap, 0.0001 incremental rate and 0.01 relay fee floor. Recheck verifies gateway readiness. Updated version labels and added static regression test. 336 automated tests passed; Windows GUI and live Core still unverified. See RC3-TEST-PLAN.md.
