# Typed balances and another income

*Last edited 31 December 2026.*

*State: practice. Waits for the folder move (DOCS-02) and its merge.*

## FIN-16 v1

31 December 2026. Requested by the owner on 31 December 2026. Follows [FIN-07](FIN-07.md) for how a change is stored and undone, [FIN-02](FIN-02.md) for what a balance counts for and [FIN-04](FIN-04.md) for how long the cash lasts. Owner acceptance is pending.

**Outcome.** An account that only statements filled, and the retirement balance, stood still since the older app's last copy, so net worth drifted. The owner now types a new balance and its day. The card How long the cash lasts also answers what another monthly income would change, without storing it.

**Affected files.** atlas/ledger_edit.py, atlas/bank.py, atlas/test_ledger_edit.py, atlas/page/script/210-finance.js, atlas/smoke_balances.py, finance/plan.js, finance/test_plan.js, the user guide.

**Exclusions.** No new table and no new field. No balance of an account that the bank feeds, which the next sync would overwrite. No statement import. Days that are over keep the cash less cards Atlas kept for them. The card Cash with the loans keeps the saved income.

1. BALANCE-1. Accounts. Each cash account and card that came from statements has Change the balance, a closed one too. Nothing else has it, and Atlas refuses it for any other account. The amount is whole cents. Cash can be below zero. A card takes what is owed, from 0, and is stored as the bank's merge stores a debt. A card that was paid too much opens empty, so that a credit is not saved as a debt. The day is a real one and not in the future. A newly typed balance takes today as its day, in view, until the owner changes it.
2. BALANCE-2. Retirement. The card Net worth has a form for the retirement balance, from 0, and its day, also when none is there yet. It is stored in the profile among the records, where every other setting stays as it is. It says what is added for each paycheck after that day, or that nothing is.
3. BALANCE-3. Every figure that reads these balances uses the new one: cash, cards, net worth, how long the cash lasts and the warning about old balances. The history of cash less cards has it from the day it is typed on. When a sync already kept today's figure, it is worked out again at once, after an undo and a change of an account's type too. After the owner disconnects the bank Atlas no longer knows the day a sync went by, so the figures already kept stay as they are.
4. BALANCE-4. Undo brings back the amount and the day that stood there. If the bank feeds the account by then, undo leaves the account as the bank has it. A bank sync does not undo a typed balance. A page that is out of date, a press sent twice, the owner alone, and nothing of it in a log: as EDIT-6 to EDIT-8 of FIN-07.
5. BALANCE-5. Another income. On How long the cash lasts the owner types a monthly income, 0 included, and sees the last day for the same three cases as the card, by the same arithmetic, and how many days longer or shorter that is. Only the page works it out. It is not stored or sent, and it is gone after signing out.
6. BALANCE-6. It works by keyboard, at 320, 390, 768 and 1440 px in both themes.

**Rollback target.** Revert the implementation commit. Balances already typed stay, in the older app's form.
