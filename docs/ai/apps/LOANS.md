# Loans until they are paid off

*Last edited 2 January 2027.*

loans.js works out when each loan is paid off, what interest is still to come, what a larger payment changes, and how long the cash lasts when every loan stops once it is paid. The balance and its payments come from figures.js, the cash from the runway of plan.js, and pace.js shares its reading of the records. In a page load those three first, in that order. Run `node test_loans.js` for the checks. These rules are Atlas's own, not compared with the older app's forecast. The Finance page (atlas/page/script/216-loans.js) shows them, and the owner adds, changes and removes loans there ([RECORDS.md](RECORDS.md)). The amount typed for a larger payment is not kept or sent.

`loans(records, owner, { now, plan })` takes the same three things as `figures`. `plan` is what `plan()` gave for the same three, if it is at hand, so that it is not worked out twice. It gives two figures and `count`, the number of loans in the records. Each figure has `value`, `unknown`, `doubts` and `complete`, as in [FIGURES.md](FIGURES.md). **Never show a value without its doubts.**

| Figure | Holds | Not known without |
|---|---|---|
| loans | `rows`, one for each loan, and each is a figure of its own | a loan, words.cardNames and words.loanNames |
| cash | The day the cash ends or what is left after 24 months: `withEnds` when each loan stops, `goingOn` when they all went on, `loans` with what is counted for each, `openEnds` with the loans counted all the way because their end is not known, and `leftOut` with those that are not in it. Show the last two in the open | the same, all that the runway needs in [PLAN.md](PLAN.md), a transaction from the last 7 days |

`larger(loan, extra)` takes the value of a row and an amount on top of every payment. It gives the new day, how many payments fewer and how much less interest. If the loan would never be paid off without it, those two are null.

`claimed(records, owner, { now, loan })` says which payments out a loan would get if it were stored like that, for the form: `taken`, `after` the day of its balance, `spending` for those of them that count as something else than a loan payment, `shared` with another loan, and `other` for those that only hold the text. It is null without words.cardNames and words.loanNames.

## The payments still to come

- They start from the balance the net worth uses. That is the one after the last payment, and the interest since then is in the next one. Interest is worked out by the same code as the balance, and so rounded the same way.
- The first is the next due day from today on, today included. A payment on that day, or from 10 days before it, already pays for it. If the due day before was still open, that payment was for the older one. A payment of half the amount or less settles nothing.
- A payment on the day the balance is dated is taken to be in the balance.
- `never` is `interest` when the loan is not smaller after 600 payments, and `long` when it is smaller and still not paid off. Otherwise it is null.
- Not in it are fees, a rate that changes, a payment that changes, and a small rest that a lender may still ask for.

## The cash

It is the runway as it is, with a planned cancellation still counted. Only the loans differ. Each is counted with its own payments on its own days, and the commitment that pays it is taken out for it.

| A loan | Counts as |
|---|---|
| Its end is known | Its own payments, until the last. One that is due today and was not seen is taken off at once |
| It is paid off | Nothing, also when a commitment pays it. If clearly more was paid than was left, the commitment stays, with a doubt |
| It is never paid off, or later than in 24 months | Its payment for all 24 months |
| Its end is not known | Its payment for all 24 months, with a doubt. On the 1st if its due day is not known |
| Its payment is not known either | Nothing, with a doubt and a line on the card |

In `goingOn` no loan stops. The commitment of a loan that is paid off is still in it.

## Which commitment pays a loan

A commitment has to point to the loan and have its amount. A rent, insurance or second contract can name the same lender, and counting it as the loan would flatter the cash.

It points to a loan by its text, if that is in one of the loan's own texts or its lender, or the other way around, in whole words, or by a charge that the records matched to the loan. An everyday bank word does not count. A commitment of the kind loan that does neither, and was never seen in the records, can still point to one by the same name or amount, with a doubt. One that was seen without a match is another loan.

| The commitment's amount for a month | Then |
|---|---|
| Kind loan, within 5 percent of the loan's payment, 25.00 at most, or within 1.00 | It pays the loan. A difference of more than 1 percent and 1.00 is a doubt |
| Two or more of the kind loan that come to it together | They pay the loan |
| Kind loan, up to a quarter off, and it names a loan that is not paid off | It pays the loan, with a doubt. The loan's own amount is used |
| Another kind, within 1 percent or 1.00 | It pays the loan, with a doubt |
| Anything else | It stays, the loan is counted too, and a doubt says that this may be too much |

One commitment stands for one loan. When it fits several, the kind loan comes first, then a matched charge, then the closest amount. Which of two loans with the same payment it is does not matter, because both are counted with their own.

## What counts as a doubt here

The doubts of figures.js for the loans, and for the cash those of the runway and its warnings too. Further ones are:

- a due day since the last payment that nobody paid. Banks can be late, so this can stand for a few days after a due day
- a payment or a due day that is not entered, so that the last payment was used
- a last payment that is not about the amount entered
- a loan that is not known
- a commitment that pays a loan with another amount, or less often than monthly, and one that could pay it but has not its amount
- more paid than was left of a loan, by more than 25.00
- a commitment whose text fits a loan while none of its charges was matched to that loan
- a payment of a loan that the owner counts as spending, because it can be in the everyday spending as well

**No doubt is no promise.** A lender counts interest its own way, so the last payment can differ. A small difference in the amount is not mentioned.

The records must not be changed between a call of `pace` and one of `loans` with the same `now`, because the second uses what the first read.
