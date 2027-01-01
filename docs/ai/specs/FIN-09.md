# Run rate and daily spending on the Finance page

*Last edited 1 January 2027.*

*State: installed. Waits for the owner's own use.*

## FIN-09 v1

30 December 2026. Requested by the owner on 30 December 2026. Follows [FIN-08](FIN-08.md), whose figures it shows, and [FIN-05](FIN-05.md). Owner acceptance is pending.

**Outcome.** The owner opens Finance and sees first how much is left to spend per day, what a month costs and brings in and where that is heading, and what each day cost. Beside each figure stands what was missing or old.

**Affected files.** atlas/page/script/215-pace.js, atlas/page/script/210-finance.js, atlas/page/style/070-finance.css, atlas/page/libraries.json, atlas/Dockerfile, .dockerignore, atlas/test_ui.cjs, atlas/smoke_pace.py.

**Exclusions.** No new arithmetic: finance/pace.js stays as it is. No route, table, scope or change to a record. Nothing on the Today page. No month-by-month record with a savings rate and no loans: they come after this.

1. PACEVIEW-1. Left per day. The amount per day stands large, with the last day it is for. Below it: what is left today, the monthly limit, the safety buffer, what was spent, what is pending and what is still to come, each payment by name and date on demand. Past the limit the amount over stands large, not a 0. Without a limit it is Not known and says where to set one.
2. PACEVIEW-2. Run rate. The money out of a month stands large, with the first and last day of that month. A table gives money out, money in and the difference, for that month and for the average of the months before it. The three parts of the money out and the months compared are given too. A sentence says whether each of the three goes up, goes down or is steady, and by how much. Without months before it says that it is not known.
3. PACEVIEW-3. Daily spending. The average of everyday spending over 7 days stands large, beside that of 30. A bar stands for each of the last 30 or 60 days. A day without records has no bar and is never said to be 0. Touch, a mouse and the arrow keys read each day, with its bills and pending purchases apart, and its purchases are listed below. The same days are in a list, for a reader without the picture.
4. PACEVIEW-4. Each figure stands with why it is not known or what could make it wrong, how to make it known, and the age of the records. A mistake in this part takes nothing else off the page.
5. PACEVIEW-5. At 320, 390, 768 and 1440 pixels, in both themes, nothing scrolls sideways, every control is at least 44 pixels high and everything works with the keyboard. A redraw leaves the keyboard where it was. 5,000 transactions still show inside three seconds on a phone four times slower than the computer that tests it.
6. PACEVIEW-6. Only the owner's sign-in gets these cards. Names from the bank are shown as text. Nothing is kept in the browser or sent, and signing out removes it.

**Rollback target.** Revert the implementation commit. No record, setting or stored shape changes.

The Finance overview leads with posted spending and separately labelled pending spending, the run-rate period, the budget limit status and the cash warning. It uses the existing daily and run-rate figures. A day outside the coverage of the records is unknown. The detailed charts and transactions stay available.
