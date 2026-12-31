# Month by month, with the savings rate

*Last edited 31 December 2026.*

*State: installed. Waits for the owner's own use.*

## FIN-10 v1

31 December 2026. Requested by the owner on 30 December 2026 as the step after [FIN-09](FIN-09.md). It uses the rules of [FIN-08](FIN-08.md) for what is money out and money in. Owner acceptance is pending.

**Outcome.** The owner sees for each month what came in, what went out, what was kept and which share of the income that is, and the same for the last twelve months together. Beside it stands what was missing.

**Affected files.** finance/pace.js, finance/test_pace.js, finance/PACE.md, atlas/page/script/215-pace.js, atlas/page/style/070-finance.css, atlas/smoke_pace.py.

**Exclusions.** No figure of FIN-08 changes, but for money that comes in from a lender: there it lowered the money out or counted as income. No route, table or change to a record. No loan schedule and no forecast. The older app has a record by month too. Its rules are private and were not compared, so an amount here can differ from the one there.

1. RECORD-1. A month is a calendar month. It is whole when the records start on its first day or before and hold a posted row on its last day or later, once that day is over. Up to 24 whole months are given, the newest first on the page. The month after the last whole one is given apart as so far. A month in which the records start is left out, and the day they start is said. A month without one posted row is a hole and not a month of 0. It, the months beside it, and a month in which the pay or the purchases of an account connected later are missing are marked, and count for no rate.
2. RECORD-2. Money out and money in are those of the run rate: purchases less refunds, commitments and loan payments, and income. Card payments, transfers and work expenses are not in them, and nor is money from a lender that is not the return of a payment made shortly before, which is a doubt here and in the run rate. Kept is money in less money out.
3. RECORD-3. The savings rate is kept as a share of money in, in tenths of a percent, below 0 when more went out than came in. A month without money in has none, and neither has the month so far. The rate of the last twelve whole months, or fewer, comes from their sums and not from an average of rates.
4. RECORD-4. Without the private settings, or without one whole month, it is Not known. The doubts are those of the run rate for these months, one line for each cause, naming up to three of its months and how many more.
5. RECORD-5. The page shows the rate of the last months large, with what was kept, and a table of the months in whole dollars. The newest six stand open and the earlier ones on demand. PACEVIEW-4 to PACEVIEW-6 hold for this card too.
6. RECORD-6. 20,000 rows with 100 commitments finish inside ten seconds.

**Rollback target.** Revert the implementation commit. No record, setting or stored shape changes.
