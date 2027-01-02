# Run rate and daily spending

*Last edited 2 January 2027.*

pace.js works out what a month costs and brings in, which way that is heading, what each day cost and how much is left per day until the month is over. It uses figures.js for what each row counts as and plan.js for the commitments. In a page load those two first, in that order. Run `node test_pace.js` for the checks. These rules are Atlas's own, not the older app's. atlas/page/script/215-pace.js shows them on the Finance page. There a day without records has no bar and is never said to be 0.

`pace(records, owner, { now })` takes the same three things as `figures` and gives three figures. Each has `value`, `unknown`, `doubts` and `complete`, as in [FIGURES.md](FIGURES.md). **Never show a value without its doubts.**

| Figure | Holds | Not known without |
|---|---|---|
| runRate | Money out, money in and the difference for the latest month, up to three months before it, their average and the heading. `entered` is the monthly income the owner typed in, to compare | the words of FIGURES.md, a posted transaction |
| daily | The last 60 days with everyday spending, commitments and pending purchases, and the average day over 7 and 30 days | the same |
| left | What is left of the monthly limit and per day, what is kept back, and today's share | the same, a monthly limit, a transaction from the last 7 days |

## What is a month

The run rate ends on the last day with a posted transaction, at the latest yesterday, because today is not over. It starts the day after the same day of the month before. If that end is the last day of a calendar month, all four months are calendar months. If it is the 28th or later without being the last day, it moves back to the 27th, because a payment on a last day would otherwise be in one month twice and in the next not at all. So every fixed day is in each month once, and the run rate can be up to three days behind `through`.

Pay every two weeks falls three times in some months. Purchases can reach the bank feed days late, so the last days can grow.

## What is money out

| Part | What is in it |
|---|---|
| everyday | Purchases less refunds that belong to no commitment. An amount below 0 means more came back than went out |
| bills | Charges that fit the text of a commitment, also a rent paid by transfer |
| loans | Payments that belong to a loan, that say loan or mortgage payment, that fit a loan commitment, or that name a lender from the private settings. One that came back is taken off: the same amount as a payment from the 31 days before |
| borrowed | Any other money that comes in from a lender, borrowed or paid back late or in part, and income whose text speaks of loan proceeds. It is neither money in nor less money out, and it is a doubt. What the owner says a row is, and pay by the employer's name, stands. Other income with the word loan counts, with a doubt |
| not counted | Card payments, transfers, ignored rows and work expenses. The purchases on a card count when they are made. A payment that could be for a loan or for a card is not counted either, with a doubt. That is one with a word that means a card payment, or autopay payment or e-payment, that also names a lender or a commitment. A loan commitment of about its amount settles it |

A commitment's text can take other purchases for itself, as [PLAN.md](PLAN.md) explains. Then they count as bills instead of everyday. The money out stays the same. A charge that fits several commitments pays one of them: first one not paid in the 10 days before, then one of about this amount, then the one due nearest to that day. Commitments with one text that are paid in parts can be mixed up. Then too much can be kept back. A text of its own for each prevents it.

Money that comes into an account that is neither cash nor a card, such as a loan's own, is the other side of a payment and counts nowhere here.

A refund to a bank account counts as money in, as on the Spending card. Only a refund to a card lowers the spending. A doubt names one that fits a commitment and has the amount of a charge from the 31 days before.

## What is kept back from the amount per day

Commitments and bills **the owner entered** that fall due this month and have not come. A charge from 10 days before the due day on is that payment. More than half the amount settles it, and a smaller part is taken off. A planned cancellation is still kept back. A loan payment is not, because the monthly limit is about spending. A bill whose day is over counts as paid, because it has no text to find it by. A commitment without a text is treated the same way, with a doubt. One that is cancelled from a later day is kept back until that day. A bill with the name of a commitment is the same thing.

Recurring charges that Atlas only found are **not** kept back: a shop visited every month looks like one. Limits per category are not kept back either, so this can be more than "Free to spend" on the Budget card, which holds back needs that were not paid yet.

Today's purchases do not change today's share. They are taken off it, and off the days after. Once nothing is left for the month the share is 0, and `over` says by how much. A pending purchase counts in the month it is dated in.

## What counts as a doubt here

Each figure has the doubts of figures.js for its own period. Further doubts are:

- a cause that is in several of the months compared is said once, with each month
- a monthly commitment that is in one of the months twice or not at all, and one that comes every few months and is in it whole
- work expenses and repayments that are left out, card credits nobody classified, a debt payment that could be for a loan or for a card, and payments to a card that is not here. If a payment does not say whose card it is, this is noticed only when no card is here at all
  Payments to such a card are a doubt of all three figures, because its purchases are missing from each
- a commitment's payment that looks as if it came back
- a card whose balance shows purchases its feed never listed. The runway counts them, and no figure here does
- an account whose first rows come after the first month compared
- the owner's own spending estimate. It has no purchase behind it, so days and run rate leave it out. What is left counts it
- a commitment whose everyday text fits more than one merchant
- a commitment that was due and has not come, or that has no date to keep it back for or no text to find it by

**No doubt is no promise.** Not noticed are a single large purchase that makes one month unlike the others, and a purchase the bank has not sent yet.

## The record by month

`record(records, owner, { now })` gives one figure of the same form, `record`. It counts money out and money in as the run rate does, but by calendar month, so the two agree only when the run rate ends on the last day of a month.

- `months` holds up to 24 whole months, the oldest first, each with `in`, `out`, `kept` and `rate`. A month is whole when the records start on its first day or before and hold a posted row on its last day or later, once that day is over. If the first row of a feed is from the 2nd, that month is left out, because nothing tells whether the 1st is missing.
- `soFar` is the month after it, up to the newest row. It has no rate, because the pay may still be to come.
- `rate` is what was kept as a share of the money in, in tenths of a percent. A month without money in has none.
- `together` adds up the last 12 whole months. Its rate comes from the sums, so a month with much pay weighs more.
- `why` marks a month that cannot be judged. It has no rate and `together` leaves it out: `empty` is a month without a single row, `beside` is one next to such a month, because nobody knows where the hole starts, `unpaid` is one that starts before the first row of an account that brings a tenth or more of the money in, when the other accounts brought less than half of what it brings in its middle month. It has to bring money in two months at least, or pay by the employer's name, so one large gift marks nothing, and `unbought` is one that starts before the first row of a card, when cards were paid more than twice what the cards here bought.
- More than 14 days in a row without a posted row are a doubt.
- `cut` says that there are older months than the 24.

A loan payment is money out in full, also the part that pays off the loan. So the savings rate is lower than the growth of the net worth would say. A refund to a bank account is money in, as on the Spending card.

The records must not be changed between a call of `pace` and one of `record` with the same `now`, because the second uses what the first read.
