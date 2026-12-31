# Loans until they are paid off

*Last edited 31 December 2026.*

loans.js works out when each loan is paid off, what interest is still to come, what a larger payment changes, and how long the cash lasts when every loan stops once it is paid. The balance and its payments come from figures.js, the cash from the runway of plan.js, and pace.js shares its reading of the records. In a page load those three first, in that order. Run `node test_loans.js` for the checks. These rules are Atlas's own and were not compared with the older app's loan forecast. The Finance page shows them (atlas/page/script/216-loans.js).

`loans(records, owner, { now, plan })` takes the same three things as `figures`. `plan` is what `plan()` gave for the same three, if it is at hand, so that it is not worked out twice. It gives two figures and `count`, the number of loans in the records. Each figure has `value`, `unknown`, `doubts` and `complete`, as in [FIGURES.md](FIGURES.md). **Never show a value without its doubts.**

| Figure | Holds | Not known without |
|---|---|---|
| loans | `rows`, one for each loan, and each is a figure of its own | a loan, words.cardNames and words.loanNames |
| cash | The day the cash ends or what is left after 24 months: `withEnds` when each loan stops, `goingOn` when they all went on, and `loans` with what is counted for each | the same, all that the runway needs in [PLAN.md](PLAN.md), a transaction from the last 7 days |

`larger(loan, extra)` takes the value of a row and an amount on top of every payment. It gives the new day, how many payments fewer and how much less interest. If the loan would never be paid off without it, those two are null.

## The payments still to come

- They start from the balance the net worth uses. That is the one after the last payment, and the interest since then is in the next one. Interest is worked out by the same code as the balance, and so rounded the same way.
- The first is the next due day from today on, today included. A payment on that day, or from 10 days before it, already pays for it. If the due day before was still open, that payment was for the older one. A payment of half the amount or less settles nothing.
- A payment on the day the balance is dated is taken to be in the balance.
- `never` is `interest` when the loan is not smaller after 600 payments, and `long` when it is smaller and still not paid off. Otherwise it is null.
- Not in it are fees, a rate that changes, a payment that changes, and a small rest that a lender may still ask for.

## The cash

It is the runway as it is, with a planned cancellation still counted. Only the loans differ.

| A loan | Counts as |
|---|---|
| A commitment pays it | That commitment, on its own days and with its own amount. A monthly one comes as often as the loan has payments left, and the last is only what is left. One that comes less often stops when the loan does |
| No commitment pays it, or a cancelled one | Its own payments, until the last. One that is due today and was not seen is taken off at once |
| It is paid off | Nothing, also when a commitment pays it |
| It is never paid off, or later than in 24 months | Its payment for all 24 months |
| When it is paid off is not known | Its commitment for all 24 months, with a doubt. Without a commitment nothing, with a doubt |

A commitment due today counts as paid, as in the runway. In `goingOn` no commitment stops and no added loan does.

## Which commitment pays a loan

The charges of the commitment that the records matched to a loan tell it, and so does its text. The text fits a loan if it is part of one of the loan's own texts, or one of those is part of it, or if it is in the lender's name, or the other way around, in whole words. An everyday bank word does not count. Payments that fit several loans count for each of them.

- One loan in all: that commitment pays it.
- The text fits several and the charges only one: it pays that one if the amounts are alike, within 5 percent or 25.00.
- Anything else is not certain. The commitment stays as it is, the loans it could pay are not added, and a doubt names them.
- A commitment of the kind loan that fits none by its text is not certain either, if a loan has about its amount or its name. If none has, it is counted for all 24 months, with a doubt.

## What counts as a doubt here

The doubts of figures.js for the loans, and for the cash those of the runway and its warnings too. Further ones are:

- a due day since the last payment that nobody paid. Banks can be late, so this can stand for a few days after a due day
- a payment or a due day that is not entered, so that the last payment was used
- a last payment that is not about the amount entered
- a loan that is not known
- a commitment with another amount than the loan's payment, by more than 5 percent and more than 25.00
- a commitment whose text fits a loan while none of its charges was matched to that loan
- a payment of a loan that the owner counts as spending, because it can be in the everyday spending as well

**No doubt is no promise.** A lender counts interest its own way, so the last payment can differ. A small difference in the amount is not mentioned.

The records must not be changed between a call of `pace` and one of `loans` with the same `now`, because the second uses what the first read.
