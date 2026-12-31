# Bills, budget and runway on the page

*Last edited 31 December 2026.*

*State: installed.*

## FIN-04 v1

30 December 2026. Requested by the owner on 30 December 2026: usable finance functions as soon as possible. Follows [FIN-02](FIN-02.md) and [FIN-03](FIN-03.md).

**Outcome.** Apps > Finance shows how long the cash lasts, the bills due, the budget and missed payments, worked out by finance/plan.js from the records Atlas holds.

**Affected files.** atlas/index.html, atlas/app.py, atlas/Dockerfile, .dockerignore, atlas/render.cjs, their tests, atlas/smoke_finance.py, a comment in finance/figures.js, one sentence in finance/PLAN.md.

**Exclusions.** No editing of bills, limits or commitments. No new route and no change to the arithmetic.

1. PLANPAGE-1. Runway. The day the cash ends and the months until then: as it is, after planned cancellations, and with bills and loans only.
2. PLANPAGE-2. Bills. What is due today and in the next 14 days, its total and the monthly total.
3. PLANPAGE-3. Budget. What is left this month and this week, and each category with a limit, the highest share used first. It is Not known when the records do not reach this month.
4. PLANPAGE-4. Missed payments show only when there are any, and are listed once, in Needs attention.
5. PLANPAGE-5. No value stands without its doubts and the age of its records. A figure that is Not known says why and what would make it known.
6. PLANPAGE-6. It works at 320, 390, 768 and 1440 px in both themes and by keyboard. Signing out removes it.

**Rollback target.** Revert the implementation commit. No record changes.
