> **Historical snapshot from 27 December 2026.** Shift IDs were added later, see [gigcheck/README.md](../gigcheck/README.md#shift-ids). For the current state see [ROADMAP-STATUS.md](../ROADMAP-STATUS.md).

# Finance ↔ GigCheck actual-shift bridge

*Last edited 28 December 2026.*

Standalone proof, 27 December 2026. No bank or live application changes.

The published GigCheck Income Lab exports settled gross payout, bonus already included in gross, miles, minutes, rate, tolls and illustrative gross reserve plus computed results. It does not separately export base and tips or stable shift IDs. The existing Finance prototype expects separate base/bonus/tips, integer minutes, and a reserve on positive net. These differences are material: the same $100/60-mile/240-minute shift costs $21 and nets $79 pre-reserve; GigCheck reserves $20 of **gross** and shows $59 spendable. Finance's original example reserves $15.80 of net and shows $63.20. Neither is a personalized tax computation. Do not silently convert or add the outputs.

Bridge.py reads actual GigCheck CSV headers, validates each derived amount against its exact input math, preserves hundredths of a mile and a minute, pays careful attention to rounding and includes gross reserve/spendable exactly as GigCheck defines them. The bundled gig-core.js and finance.py copies are extracted unchanged from the two earlier published ZIPs for reproducible cross-language tests. No edits to either published artifact.

Import writes only gc_bridge_batches and gc_bridge_shifts analytical tables in a dedicated or isolated copy of a SQLite database. The exact normalized export is replay-idempotent (line ending changes are harmless), and equal distinct rows within one export remain distinct by ordinal; **any other overlapping date window is blocked** because the exported rows have no stable shift ID. This intentionally rejects partial or expanded exports that overlap an already imported period. It cannot detect two manually duplicated shifts in the first export. Owner must review overlaps manually. Do not combine these analytics with original Finance shifts or insert revenues into bank transactions: reconciliation remains driven by actual bank deposits. Keep estimates and actual deposits separate.

## Reproduce
Extract the ZIP to a new folder with Python 3 and Node installed.
- `python -m unittest -v`
- `node fixture.js` produces a synthetic CSV export using the exact GigCheck core. Included sample CSV and JSON files are already generated.
- Example use in Python: `import sqlite3, bridge; c=sqlite3.connect(":memory:"); bridge.setup(c); bridge.import_csv(c,open("sample-GigCheck-shifts.csv").read()); print(bridge.summarize(c))`.

Tests verify cross-language row cents/miles/minutes, including fractional elapsed time and negative net; exact normalized replay; equal distinct rows; conservative overlap rejection; modified computed result rejection; gross/net reserve discrepancy; and unchanged bank transaction and original shift tables. Synthetic sample includes an already-recorded bank deposit and confirms no duplicate bank cash. All tests passed; ZIP integrity verified. No real device, source merge, live SQLite migration or actual account tests.

## Next implementation step
When the actual projects are available, adopt one shared contract version with stable shift ID and revision ID generated at source, coverage interval, full fractional minutes, paid payout as gross inclusive bonus (never add it twice), explicit tip split if known (otherwise unknown), and explicit reserve basis and percentage. Store settled amounts and estimates independently; validate duplicates/overlaps before committing. Migrate against an isolated database copy with verified backup and comparison of prior account ending balances, retaining SimpleFIN. Preserve any user-selected tax reserve assumption, offering explicit choice of gross or net rather than silently changing either app. Bank deposits can be marked linked/reconciled to one or more shifts only with evidence, never inserted automatically by the adapter. No new subscriptions or paid services.
