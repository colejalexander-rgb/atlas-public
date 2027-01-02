# Income experiments

*Last edited 2 January 2027.*

## What it is for

In your words: "a platform and eventually persistent agent for running various types of income experiments". Each one starts on paper with a budget of $0 and a rule for when to stop.

**What good looks like**

- You and AI work as a team: "how can we generate the most income together, human + AI".
- The first experiment ends in a clear keep going or stop. This is [milestone 7](../ROADMAP-STATUS.md#milestones), which you approved.

## What works today

- **Your own experiments:** write the question and the rules, add results, and Atlas says keep going, stop or promising.
- **Compare:** an experiment, gig work and one idea side by side: evidence, time, costs and a stop rule. An amount an hour shows only when they hold. A press tries one in Finance's what-if.
- **Retail arbitrage:** the 20-item test on paper, with costs, fees and your time counted. No real item is in it yet.

**Built**

- **Surplus auctions (switched off):** reads open government auctions in the states you choose. It waits for a free key and has never read the real list.
- **Strategy lab (switched on):** tests thousands of rules for buying weather contracts on past prices, then follows the survivors on paper. One switch, on its own page.

**Not built:** the agent. It may later suggest ideas, sort data and report.

## What is next, in order

The strategy lab runs. It uses no real money.

1. Wait for it to screen its rules.
2. Then it is clear whether any rule survives, and whether the 20-item test still happens. Until then you don't have to look anything up.

## What you decided

| Date | Decision |
|---|---|
| 1 Jan 2027 | Build the first version of a lab that tests many strategies, switched off, with no real money |
| 31 Dec 2026 | Surplus auctions and prediction markets are the two ideas to test on paper, but first the way to test many strategies at once |
| 31 Dec 2026 | No sign-up bonuses, and no work that is all your own hours |
| 31 Dec 2026 | No custom spreadsheets or small apps for others, unless AI manages them |
| 30 Dec 2026 | It is a platform for many experiments, not one resale test |
| 30 Dec 2026 | Retail arbitrage goes first, because collecting listings and values is a simple start. The choices of 31 December put this back in question |
| 30 Dec 2026 | One experiment that needs your time at once, and up to two that don't |
| 30 Dec 2026 | Atlas may read the government's surplus auctions |
| 28 Dec 2026 | Hard to automate is fine |

**Always yours:** starting an experiment, spending, opening accounts, publishing, and contacting people.

**Parked by Claude's advice:** selling Grok bots. Kalshi's rules limit collecting its prices, so a test of prediction markets needs another source. [The reasons for the first ideas](../../ai/apps/IDEAS.md).

## What bothers you

- Ideas that everyone already has: "creativity is key, the good ideas are always saturated".
- Nothing is on record about the page itself.

## Open questions

- What do you know well enough to spot a wrong answer quickly? The less crowded ideas probably start there.
- If the 20-item test goes ahead, are its limits right for you? They are 5 good items, $10 left on each and $25 an hour. Change them before the first item, not after.

## For whoever builds it

**Which file does what**

- `atlas/income.py` keeps the experiments, their limits, records, verdict and the comparison (`197-compare.js`).
- `apps/experiments/shared.py` holds what every experiment shares: limits, a mark of its rules, records and one verdict.
- `atlas/resale.py` is the retail arbitrage test, and `apps/experiments/lab.py` works out each item.
- `atlas/auctions.py` reads public surplus auctions and makes a shortlist by plain rules.
- `atlas/strategy_lab.py` tests rules for weather contracts on paper, with scoring in `atlas/lab_engine.py`.
- `atlas/page/script/195-income.js` is the app page, `atlas/page/script/190-resale.js` the resale test and `atlas/page/script/196-strategylab.js` the lab.
- `atlas/test_income.py` holds the main tests, with `atlas/test_resale.py`, `atlas/test_auctions.py` and `atlas/test_strategy_lab.py`.

**What must stay true**

- Nothing here spends, buys, bids, orders, posts or contacts anyone.
- Only the owner's sign-in reads or writes these records.
- Changing a rule that has records needs the owner's word for a new round. A stopped experiment cannot be changed.
- No marketplace is asked about resale items. The owner looks each sold price up.
- The auction reader is off without the owner's key, which stays in a file beside the database. Listing text is text only.
- The strategy lab only reads public daily files. It never signs in, orders or pays.

For the technical side, see [the rules of every experiment](../../ai/apps/experiments.md).
