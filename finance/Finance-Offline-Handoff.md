> **Historical snapshot from 27 December 2026.** Bills and runway were added later in bills.py. For the current state see [ROADMAP-STATUS.md](../ROADMAP-STATUS.md).

# Finance roadmap advance — standalone offline reference

*Last edited 29 December 2026.*

27 December 2026. No production changes, no data connectors or purchases.

## Delivered and verified
- Python 3 standard-library SQLite module and repeatable demo; no network or installation dependencies. Synthetic CSV imports four rows (including two identical purchases), exact reimport adds zero. Opening $1,500 + income $1,200 − outflows $550 = $2,150; reconciliation difference $0.
- Stable external IDs deduplicate overlapping statements only within the same account/source namespace. A changed record with an existing ID rolls back the entire batch. For records lacking IDs, exact file replay is idempotent; identical distinct rows are retained by ordinal. Other overlapping statement windows are rejected for manual review, rather than risking silently losing or duplicating transactions.
- Sample actual shift contract separates settled gross base, incentive, and tip amounts; full elapsed minutes, odometer miles, tolls, operating rate, and illustrative cash reserve. A $100 four-hour/60-mile shift at $0.35/mile yields $79 before reserve, $19.75/hr after vehicle costs, $63.20 spendable after illustrative 20% reserve. Gig shifts do not create bank transactions; link deposits explicitly in a future integration.
- Sample cash runway, salary and housing scenarios, upcoming illustrative bills, debt amortization with extra payments. HTML readout and JSON sample results generated from identical data; all inputs are synthetic, not Cole's real balance or personalised tax estimates.
- Seven standard-library unit tests passed, including overlap conflict rollback, distinct identical no-ID rows, shift idempotency and separation, scenarios, loan amortization, and rendered demo. HTML generated successfully. No physical iPhone visual or production service test.

## Run
Extract Finance-Offline-01.zip into a separate directory.
Run `python -m unittest -v` and `python demo.py` there (Python 3.10+). Open the included `finance-demo.html` in a browser; it is static and does not send any data. The demo regenerates its HTML and sample-results.json locally. Core functions use SQLite in memory by default, or a separately named local database via db(path). Do not point at the existing production database.

## Contracts
CSV header date,amount,description[,transaction_id]; ISO posting dates, signed USD amounts exact to two decimal places, positive = receipt, negative = spending. Caller supplies canonical account ID, immutable source namespace, inclusive statement start and end. All rows must consistently have stable IDs or lack them. Never assume bank CSV IDs equal SimpleFIN IDs; mapping and overlap remediation are explicit integration tasks. No fuzzy description-based automatic deduplication. Reconcile against independently reported statement beginning/end balances; a zero difference alone does not establish complete date coverage or correct categorization. Cross-account bank transfers remain account-specific and require separate transfer classification before computing household income.

Shift fields: shift_id, date, platform, minutes (full elapsed), miles (total business odometer mileage), gross_base, incentives, tips, tolls, vehicle_cost_per_mile, reserve (decimal fraction). Use a stable unique ID from the shift tracker and settled amounts; resubmission must match. Conflicting shift ID rejected; future edit workflow should retain revision history. Reserve is a planning assumption, not an actual tax calculation. Vehicle cost and depreciation assumptions must not be added a second time when evaluating cash flow. The demo's monthly spendable gig scenario is an input rather than a deposit generated from individual shifts.

Scenario caveats: flat monthly costs/incomes and one-time move cost; salary reserve is illustrative; no personalized taxes, benefits, inflation, investment return, or changes in interest rates modeled. Loan approximation assumes fixed APR/monthly compounding, rounded interest, equal monthly payments, no fees or daily-interest rules. Payments that do not cover interest are flagged.

## Production integration gate
The latest actual Finance Dashboard checkout and its database were not available when this was written. This is a standalone module, not a patched or verified production app. Keep the existing bank connection and source names. Before joining the two:
1. Inspect the actual checkout, its data model and current version, bank connection cursor/account mapping, importer tests, user-provided CSVs, and transaction ID semantics. Record Git status without touching user changes.
2. Back up existing database/config securely; use an isolated copy. Identify bank statement mappings, explicit linked account identities, transfer classification and exactly one active writer. Use current existing app conventions where stronger than this reference.
3. Integrate importer as preview/staging step; display duplicate/rejected/ambiguous rows and independently reconcile each account. Cross-source overlap remains blocked until mapping/reconciliation is approved. Only commit atomic staged rows on explicit import; test rollback, mixed currencies, dates, reimport, and source update conflict.
4. Check any existing bank connection against its current state; no reauthorization or wider-history backfill unless actually needed. Test existing sync and manual CSV as independent ingest paths in the copy.
5. Expose read-only planning and actual gig summary in the existing mobile portal; ensure no double counting between bank cash and analytical gig income. Confirm planned bills against actual dates and account data, and check on physical iPhone.
6. Compare before/after counts and balances, verify isolated restore, review the diff, then follow the existing migration and rollback procedure. No automatic financial action.
