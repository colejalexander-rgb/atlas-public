# Bills, budget and runway

*Last edited 2 January 2027.*

plan.js works out the bills, the budget, the missed payments and how long the cash lasts, called the runway. Its arithmetic is the older finance app's, equal to the cent and the day. It shares figures.js, which a page loads first. Run `node test_plan.js` for the checks. atlas/page/script/210-finance.js draws them under Apps > Finance. The page only counts the missed payments that figures.js lists.

`plan(records, owner, { now })` takes the same three things as `figures` and gives four figures. Each has `value`, `unknown`, `doubts` and `complete`, as in [FIGURES.md](FIGURES.md). **Never show a value without its doubts.**

| Figure | Holds | Not known without |
|---|---|---|
| bills | Recurring charges found in the last 62 days, suggestions, bills the owner entered, their monthly total, and what is due today or in the next 14 days | the words of FIGURES.md, transactions |
| budget | What is left of the monthly limit, for the month, the week and each category | the same, and a monthly limit |
| missed | Debt payments that came in two of the last three months and are now more than 7 days late | the same |
| runway | Commitments, everyday spending and the day the cash ends, for 730 days: as it is, after planned cancellations, and with bills and loans only | the same, accounts, the first two lists below and one commitment |

A commitment is a fixed cost the owner entered, such as a rent, with a text to find its charges by.

## An everyday word as that text

A text shorter than 3 letters, or part of an everyday bank word such as mortgage, insurance, internet, electric or mobile, can take other purchases for itself. The records decide. If the charges it takes in the three months of the everyday average and since come from one merchant, it is like any other text. If they come from more than one, the runway is Not known. When the amount has to fit as well, or the commitment is cancelled, the runway is given with a doubt instead.

Two names are one merchant if they are equal, or one only adds words to the other, once numbers, everyday bank words and the text itself are left out. So "Beech insurance" and "Beech Home insurance" are one. A name of which nothing is left, such as "Insurance payment", counts as another merchant beside one that has a name. Any other text is not checked: "paper" takes both a paper room and a paper shop.

## Three more private settings

They stand under `plan` in the private file of FIGURES.md, with the same rules for words. Without the first two only the runway is Not known, without the third the bills carry a doubt, and a mistake here costs no more. ledger_settings.py refuses a file with a mistake. The page asks for the first two when missing, never choosing.

An answer changes only its own list, as a bank's name for a card or a merchant's matched name for a charge. A stored word that fits no choice stays until unticked. Only the owner saves, with the usual Finance undo. Storing settings again with `atlas/ledger_settings.py` replaces the answers, and undo cannot restore old ones. Answers never block an import.

| Setting | Holds |
|---|---|
| plan.unlistedCards | Text in the bank's name of a card whose purchases may be missing from its feed. What its balance shows and its rows do not is counted as spending |
| plan.neverBills | Text of charges that are never listed as a bill without a commitment. ATM, epayment and interest charge are always left out |
| plan.billWords | Words that make a single charge look like a bill, so it is suggested. Loan, lease, leasing, membership and monthly always do |

Only `plan(...).missing` names these three, not ledger_settings.py.

## What counts as a doubt here

Each figure has the doubts of figures.js for its own period. Further doubts are:

- a recurring charge from the day after it was expected. From that day it is no longer among the bills that are due
- a bill, limit or commitment that cannot be read, and one without a due day
- no monthly income entered, which counts as 0
- a commitment that was never seen in the records, or has no text to find it by
- a commitment without a date in the 730 days, or whose first is more than 31 days away for each month between two payments. Nothing is counted before it
- a commitment whose last charge differs from the amount entered by more than 5 percent of it and more than 25.00. A smaller difference is not mentioned. A payment made in parts gives this doubt too
- a commitment that took clearly more in the three whole months before this one than its schedule explains: more than one payment above its due dates, each taken as the amount and 5 percent or 25.00 more, whichever is larger. Its text may take another merchant's charges, or it comes more often
- a commitment entered as every 2 months or more whose last three payments came less than 25 days apart for each of those months. Two count if there are no more. Charges of half the amount or less are left out, and charges within 10 days are one payment
- a commitment that was due, today or before, and was not seen from 10 days before that day on. It gives a doubt on the few days between the due day and the charge as well
- a commitment cancelled from a day that is still to come
- a closed account that still has a balance
- one of the three months of the everyday average without a posted row, and an account with purchases whose first row comes after the first of them
- a card in plan.unlistedCards without a balance from 45 to 100 days ago

**A runway without a doubt is no promise that the entered numbers are right.** Not noticed are:

- a text that takes only another merchant's charges, at a similar amount
- small amounts, because a difference up to 25.00 a payment is not mentioned
- income that never arrives. Income is the owner's own forecast and is not checked against the records

## Where the older arithmetic can move a figure

Kept: floating point, so an exact half cent, or two sides of a limit that are exactly equal, can fall either way.

| Place | Example |
|---|---|
| The monthly part of a commitment that comes every few months | 0.29 every 2 months is 0.145, and 0.14 is used |
| Planned to date, room for this week, and the average, by the same division | A limit of 0.29 after 15 of 30 days is 0.14 |
| The day the cash ends | The daily amount is added up unrounded. 12.00 at 1.20 a day ends on day 11, not 10. 120.00 ends on day 100 |
| Whether two charges are alike, within 20 percent or 10.00 | 40.08 and 50.10 are exactly 20 percent apart and are not alike. 60.00 and 75.00 are |
| Whether a payment is the usual one, within 5 percent, and whether a charge fits a commitment, within 3 percent or 0.25 | The same, at the exact limit |

## Open notes on the older rules

For the owner to decide.

| Rule | What it does |
|---|---|
| The monthly total of the bills | Adds each recurring charge once, also one that comes every 20 or every 60 days. A bill the owner entered counts again beside the same charge found in the records |
| The 62 days | Are counted from the UTC day, all else from the local day. In the evening the first of them can fall away |
| Rows dated ahead, and rows neither pending nor posted | Count for the bills, and nowhere else. A doubt says so |
| The runway starts from | Cash less the cards, without savings kept elsewhere, and without loans |
| Expected income | Is spread evenly over the days, not on paydays |
| A usual payment day that does not exist in the next month, such as the 31st | Makes the payment missed as soon as that month is over, without the 7 days |
| A payment paid twice in one month | Covers the month after |

Different on purpose: a row without a real date is left out with a doubt, as the older code can fail on it, and the budget has no category color. Slow patterns for bracketed text were rewritten with the same answers.

## What-ifs

preview.js (FIN-19) works out the saved case and the tried one alike. Below zero is short. Nothing is stored.

## The day on Today

endday.js shows on Today the same day as the runway, what moved it since 7 to 14 days ago, and whether to trust it. It works the runway out again from the cash, rows and settings of then, and changes one thing at a time: late or early payments, balance, income, bills and loans, everyday spending and a bill without a next date. The order decides each one's days, not their sum.

- Nothing is stored by looking. Without what the comparison needs, such as an old bank balance, it says that what moved the day is not known, never zero.
- A change of more than 25.00 that no known payment explains is said as unknown, because an account or payments may be missing.
- The date is marked as not to be counted on when income or a bill cannot be read or is missing, when no or under half of a month's income came in for 35 days, when ended pay still counts, when a counted balance is old, when a late or early bill or loan is worth 7 days or more, or when the owner has not confirmed income and fixed costs in 31 days (`runway.checkedOn`).
