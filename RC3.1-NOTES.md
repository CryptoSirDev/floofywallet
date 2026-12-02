# RC3.1 maintenance candidate

- Retain all signed replacement attempts in one reservation group, including explicit rejections. Allow another fee attempt from the eligible pending parent. Migrate the previous UNIQUE-parent table transactionally.
- On replacement RPC error -25, reconcile the group. A new broadcast still requires the parent to be verified unconfirmed. Unknown evidence preserves reservations; one confirmation blocks a new replacement, six resolve the group.
- Six regression tests cover repeated rejection, -25 with unknown/one/six confirmations, schema migration and confirmation of an earlier rejected candidate. Projection is withheld for unresolved groups, rather than double counted.
- Remove seven unused desktop imports. AST name-use inspection reports none remaining; pyflakes was unavailable and installation failed in this environment.
- Gateway responses in tests are simulated. Windows GUI, live Core RBF acceptance and independent security audit remain unverified. No VPS changes. Back up test journal and vault before upgrading; do not downgrade a migrated journal to RC3.

Windows: run build-windows.ps1 from a new extracted folder. Optional lint verification: `.\.build-venv\Scripts\python.exe -m pip install pyflakes` then `.\.build-venv\Scripts\python.exe -m pyflakes floofywallet\desktop.py`.
