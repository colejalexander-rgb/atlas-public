# Run rate and daily spending

*Last edited 30 December 2026.*

pace.js works out what a month costs and brings in, which way that is heading, what each day cost and how much is left per day until the month is over. It uses figures.js for what each row counts as and plan.js for the commitments. In a page load those two first, in that order. Run `node test_pace.js` for the checks. These rules are Atlas's own, so there is no answer of the older app to compare with. No page shows them yet.

`pace(records, owner, { now })` takes the same three things as `figures` and gives three figures. Each has `value`, `unknown`, `doubts` and `complete`, as in [FIGURES.md](FIGURES.md). **Never show a value without its doubts.**

| Figure | Holds | Not known without |
|---|---|---|
| runRate | The money out, in and the difference for the latest month, up to three months before it, their average and the heading. `entered` is the monthly income the owner typed in, to compare | the words of FIGURES.md, a posted transaction |
| daily | The last 60 days with everyday spending, commitments and pending purchases, and the average day over 7 and 30 days | the same |
| left | What is left of the monthly limit and per day, what is kept back, and today's share | the same, a monthly limit, a transaction from the last 7 days |

## What is a month

A month ends on the last day with a posted transaction, at the latest yesterday, because today is not over. It starts the day after the same day of the month before. A payment on a fixed day is in it once. If it ends on the last day of a calendar month, all of them do. A purchase can reach the bank feed days late, so the last days can still grow.

## What is money out

| Part | What is in it |
|---|---|
| everyday | Purchases less refunds that belong to no commitment. An amount below 0 means more came back than went out |
| bills | Charges that fit the text of a commitment, also a rent paid by transfer |
| loans | Payments that belong to a loan or a loan commitment, or that name a lender from the private settings |
| not counted | Card payments, transfers, ignored rows and work expenses. The purchases on a card count when they are made |

A commitment's text can take other purchases for itself, as [PLAN.md](PLAN.md) explains. Then they count as bills instead of everyday. The money out stays the same.

## What is kept back from the amount per day

Commitments and bills **the owner entered** that fall due this month and have not come. A charge from 10 days before the due day on is that payment. More than half the amount settles it, and a smaller part is taken off. A planned cancellation is still kept back. A loan payment is not, because the monthly limit is about spending. A bill whose day is over counts as paid, because it has no text to find it by. A bill with the name of a commitment is the same thing.

Recurring charges that Atlas only found are **not** kept back: a shop visited every month looks like one. Limits per category are not kept back either, so this can be more than "Free to spend" on the Budget card, which holds back needs that were not paid yet.

Today's purchases do not change today's share. They are taken off it, and off the days after.

## What counts as a doubt here

Each figure has the doubts of figures.js for its own period. Further doubts are:

- a monthly commitment that is in the latest month twice or not at all, and one that comes every few months and is in it whole
- work expenses and repayments that are left out, card credits nobody classified, and a debt payment that is neither a loan nor a card payment
- a card whose balance shows purchases its feed never listed. The runway counts them, the run rate does not
- an account whose first rows come after the first month compared
- the owner's own spending estimate. It has no purchase behind it, so days and run rate leave it out. What is left counts it
- a commitment whose everyday text fits more than one merchant
- a commitment that was due and has not come, or that has no date to keep it back for

**No doubt is no promise.** Not noticed are a single large purchase that makes one month unlike the others, and a purchase the bank has not sent yet.
