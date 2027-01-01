# Changing finance records

*Last edited 1 January 2027.*

*State: installed. Waits for the owner's own use.*

## FIN-07 v1

30 December 2026. Requested by the owner on 30 December 2026: since the bank feed is live, a copy from the older app is refused, so nothing wrong can be corrected. Build the smallest set that makes the Finance page usable every day. Follows [FIN-04](FIN-04.md), [FIN-05](FIN-05.md) and [FIN-06](FIN-06.md).

**Outcome.** The owner corrects transactions, limits, commitments, bills and accounts on the Finance page, and can undo it.

**Starting point.** Code: e0c915b.

**Affected files.** atlas/ledger_edit.py, atlas/ledger.py, atlas/bank_merge.py, atlas/app.py, atlas/recovery.py, atlas/index.html, their tests, atlas/smoke_ledger_edit.py, verify.py, the user guide.

**Exclusions.** No change to the arithmetic of finance/figures.js and finance/plan.js. No new field that the older app does not have, so there is no last day for a commitment. No editing of amounts, dates, names or notes of bank rows, loans, categories, private words or retirement figures. No payment.

1. EDIT-1. A transaction. The owner changes its category, or what it counts as, such as a transfer or ignored, and can put it back to automatic. Optionally the same for every row that holds a text, as a rule of the older app, newest first, which can be removed again.
2. EDIT-2. Budget. The monthly limit and a limit per category. An empty limit is none.
3. EDIT-3. Commitments and income. Add, change and remove a commitment: name, amount, due day, every so many months, the text to find it by, the date it counts from, and a planned or made cancellation with its date. Change the monthly income. An explicit zero is shown and reopens as 0.00. Missing income stays blank. Unreadable income asks for a correction. A blank edit cannot be saved as zero.
4. EDIT-4. Bills. Add, change and remove a bill the owner enters. Say of a found charge that it is not a bill, and take that back.
5. EDIT-5. Accounts. Set an account to checking, savings or credit card, or leave it out of cash and cards. Its transactions stay. The bank feed follows the choice.
6. EDIT-6. Undo and messages. Every change can be undone, the newest first, and a plain message follows each. A page that is out of date is refused and saves nothing. A press sent twice counts once.
7. EDIT-7. Kept safe. Changes are stored in the older app's own form, so its calculations read them unchanged and Atlas gives every record back exactly. A bank sync does not undo a change, and a change made during a sync stays. A pending row that gets a new ID when it posts loses its change, as in the older app. While a change stands, another copy from the older app is refused.
8. EDIT-8. Only the owner. Every other sign-in is refused. Limits and types are strict, money is whole cents, and no name, text or amount reaches a log or the audit. The page works at 320, 390, 768 and 1440 px in both themes and by keyboard, keeps nothing in the browser and empties on sign-out.

**Rollback target.** Revert the implementation commit. Changes already made stay, in the older app's form. The new table can stay unused.
