# Finance

*Last edited 2 January 2027.*

## What it is for

Show what a month costs and brings in, what each day costs, and how long the cash lasts. Atlas only reads your bank. It never moves money.

**What good looks like**

- The run rate and daily spending come first. You named them the priority.
- Balances are right, and you use it for a normal week and accept it. This comes from [milestone 2](../ROADMAP-STATUS.md#milestones), which you approved.

## What works today

- Reads your bank every 6 hours and names days that may be missing.
- Shows the run rate, each day's spending, and what is left per day once a monthly limit is set.
- Shows month by month what came in, went out and was kept.
- Shows accounts, loans until they are paid off, bills, budget, subscriptions and price rises.
- Works out how long the cash lasts, with and without the loans.
- Asks on that card which cards leave purchases out and which repeating charges are not bills. One press saves, Undo takes it back and Finance > Settings changes it.
- Takes a balance you type for an account that no bank sends.
- Tries a what-if without changing a record: no income, later pay, less spending or temporary earnings. It shows the first day short and what has to come in each month.
- Shows on **Today** the day the cash runs out, what moved it since about a week ago, and when not to count on the date.
- Opens with the top cards first, and works your records out once for them, the rest and **Today**.
- Lets you correct categories, bills, loans and limits, and undo it. Enter 0 for no monthly income. A saved zero stays visible when you reopen the form.

**Worth knowing**

- A pending purchase can come back as a new row when the bank posts it. It then loses what you changed.
- A few purchases reach the bank days late, so the newest days can still grow.

**Waiting for you**

- Using the new parts for real: changing records and loans, typed balances, the travel switch, run rate, month by month, subscriptions and the cash date on Today.
- Your word on closing an old account.
- Your answers to the two questions, if Finance asks them.

**Not proven yet:** filling missing weeks after a real break at a real bank.

## What is next, in order

1. You confirm in Finance that income and commitments are right. Atlas asks again every 31 days.
2. A normal week of use. Then you say what is missing.

## What you decided

| Date | Decision |
|---|---|
| 31 Dec 2026 | The older Finance app is switched off. Nothing was deleted |
| 31 Dec 2026 | Build typed balances and the other-income box |
| 30 Dec 2026 | Run rate and daily spending are the priority |
| 30 Dec 2026 | Find subscriptions and price rises |

**Left out for now:** matching trips with repayments, importing statements, a chart of net worth over time, trends by category and reminder emails.

## What bothers you

It took about a second or more to open ([issue 236](https://github.com/colejalexander-rgb/atlas-public/issues/236)). The fix for that is in. Say if it still feels slow.

## Open questions

- What annoys you when you use it?
- Which one number should the top of the page answer?
- Do you miss anything from the older app, now that it is off?

## For whoever builds it

**Which file does what**

- `atlas/ledger.py` holds the records and answers the page. `atlas/ledger_shape.py` says what each column holds.
- `atlas/ledger_edit.py` stores what the owner changes, with what stood before, so the newest can be undone first.
- `atlas/bank.py` fetches from SimpleFIN Bridge, `atlas/bank_merge.py` merges and `atlas/bank_reads.py` notes days read in full.
- `apps/finance/figures.js` works out what is owed, owned and spent, inside the page. `apps/finance/plan.js` works out bills, budget and how long the cash lasts.
- `apps/finance/pace.js`, `apps/finance/loans.js`, `apps/finance/subscriptions.js` and `apps/finance/endday.js` add daily spending, loan payoff, price rises and the day the cash runs out.
- `atlas/page/script/210-finance.js` draws the screen, and files 215 to 220 add its cards.
- `atlas/ledger_import.py` and `atlas/ledger_settings.py` bring in the older app's records and settings.
- `atlas/test_ledger.py` holds the main tests. The figures have tests beside them in apps/finance.

**What must stay true**

- Only the owner's sign-in reads or writes finance records.
- In Atlas a positive amount is money in. The page's figures use the older app's way. `atlas/bank_merge.py` turns the bank's sign into the older app's, and only `atlas/ledger_shape.py` turns between that and Atlas's.
- The bank connection only reads. Its access address stays in a file beside the database, in no backup, log or answer.
- A change answers with a count only, so no name, text or amount reaches the audit list.
- Once the bank added records, or while an owner's change stands, another copy cannot be imported, even as a replacement.
- The figures keep the older app's arithmetic, function by function.

**Open problems**

- A stuck bank that keeps sending old rows is not noticed yet.

For the technical side, see [records and bank](../../ai/apps/RECORDS.md), [figures](../../ai/apps/FIGURES.md), [run rate](../../ai/apps/PACE.md), [loans](../../ai/apps/LOANS.md) and [bills, budget and cash](../../ai/apps/PLAN.md).
