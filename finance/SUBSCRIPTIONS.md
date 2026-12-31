# Subscriptions and price rises

*Last edited 31 December 2026.*

subscriptions.js finds the charges that come again and again, the ones that cost more than a year ago and the ones that are easy to have forgotten. The rules are Atlas's own. In a page load figures.js and plan.js first. Run `node test_subscriptions.js` for the checks. Nothing draws it yet.

`subscriptions(records, owner, { now })` takes the same three things as `figures` and gives one figure, `subscriptions`, with `value`, `unknown`, `doubts` and `complete` as in [FIGURES.md](FIGURES.md). **Never show the value without its doubts.**

| In the value | Holds |
|---|---|
| listed | Each recurring charge, the most expensive in a year first |
| rises, forgotten, started | Ids in listed: costs more than a year ago, has a reason to look, began in the last 60 days |
| stopped | What ended in the last year. In no total |
| totals | How many, and what they cost a month and a year: all, subscriptions, bills |
| through, since | The newest and the oldest day in the records |

The bills of [PLAN.md](PLAN.md) are something else. They look back 62 days and say what is due next. This looks back up to five years, so it also sees yearly charges and older prices. The two can differ.

## What counts as recurring

| Every | Days between two charges | Charges needed | Has stopped this many days after it was due |
|---|---|---|---|
| Week | 6 to 8 | 4 | 5 |
| 2 weeks | 12 to 16 | 4 | 7 |
| 4 weeks or month | 25 to 36, one in four may be missing | 3 | 10 |
| 2 months | 55 to 67 | 3 | 15 |
| Quarter | 84 to 98 | 3 | 20 |
| Half year | 172 to 192 | 3 | 30 |
| Year | 350 to 380 | 3 | 30 |

- Two charges are enough every month or less often, but not every 2 months, when the merchant charged nothing else and the amount is the same. For a year the amount may differ. `onlyTwice` marks them, so say that it is a guess.
- They fall within 5 days of one day of the month, or come every 28 days. After six monthly charges the day may have moved.
- If all charges of a merchant keep one pace, they are one. Otherwise each price is looked at by itself, and a new price that starts when another ends takes over from it.
- One new price at a merchant where much else is bought is seen as a rise from its second charge on, not its first.
- A price that more than doubles or halves is another charge.
- Groceries, restaurants, drinks and transport count only with a fixed price, not weekly, and after five charges.
- Work expenses, loans and card payments are not purchases here. A transfer counts when the owner entered it, such as a rent.

## The amount

A fixed charge has its last price. A charge whose amount changes most times has the average of the last year, with the lowest and highest in `varies`, and never a price rise. A difference up to 1 percent is no change by itself, but the price is compared with a year ago, so small steps add up. A change of plan looks like a price rise. The records cannot tell them apart.

## Easy to have forgotten

Nothing here knows whether a service is used. Each reason is only a reason to look.

| Reason | When |
|---|---|
| after_cancel | Charged after the day the owner marked it cancelled |
| twice | The same merchant charges the same price twice at the same pace |
| lone_card | Nothing else was bought with that card in 90 days |
| rare | Every quarter or less often, and entered nowhere |
| small | At most 15.00 a month, for half a year or longer, and entered nowhere. Not for home, utilities or insurance |

Entered means a commitment or a bill of the owner. A commitment that is kept is given the first two only.

## Not noticed

- a yearly charge seen once, and a free trial that has not charged yet
- a subscription paid through a card whose purchases never reach the records. A doubt names such a card
- one whose merchant is named differently each time, unless the owner entered a text that finds it
- a charge of changing amount at a merchant where other things are bought
