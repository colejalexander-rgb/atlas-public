# Compare ways to earn, and one way from a role to cash

*Last edited 2 January 2027.*

*State: development. Waits for a look on the real records.*

## INCOME-08 v1

2 January 2027. Issue 233 sections 5 and 6, batch M5 of issue 242, the sprint the owner queued. Large: a new table, which backups hold.

**Outcome.** A Compare page in Income experiments has three places: an experiment, gig work, and a service or software idea. Each holds its evidence, days to first money, owner time, money in, costs, uncertainty, next free test, stop rule and the owner's choice. A role leads to a Finance pay what-if, to the comparison, and back.

**Starting point.** Code: 6f3e486 (FIN-19).

**Reuse.** income.py's verdicts, GigCheck's shifts, the FIN-19 what-if and the way Today opens a job. No new package.

**Affected files.** atlas/income.py, atlas/recovery.py (one table listed), the Income page, the what-if card, the posting view and their checks.

**Exclusions.** No idea is written into Atlas. Nothing spends, sends, asks a model or a marketplace, starts an experiment or switches anything on. No tax sums. Job Search gets no Finance record.

1. COMPARE-1. Figures. 300 in, 60 of costs and 600 minutes give 240 left and 24.00 an hour. Without evidence, a stop rule, money, costs or time, or with no time at all, the place is inconclusive and shows no hourly figure.
2. COMPARE-2. A met stop rule, or a linked experiment whose verdict is stop, blocks it: no preview, and "go on" is refused. The owner's choice is kept apart from this.
3. COMPARE-3. Gig work with no typed money uses GigCheck's shifts of the last 56 days. A shift saved twice counts once.
4. COMPARE-4. Only a press puts an amount in the what-if, marked as before tax. Pressed twice it is counted once. The records and the "As saved" column stay.
5. COMPARE-5. A correction replaces the old figure in the next preview. Figures typed over 30 days ago are called old. A change made elsewhere is refused, not overwritten.
6. COMPARE-6. The way from a role and back works on phone and desktop. A failed read keeps what is shown, calls it old and keeps the place.
7. COMPARE-7. Only the owner reads or writes it. A backup brings it back with the app.

**Rollback target.** Revert the merge commit.
