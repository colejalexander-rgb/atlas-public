# Income experiments

*Last edited 2 January 2027.*

Ways of earning money, tried cheaply and honestly. An experiment starts on paper with a rule for continuing and one for stopping, and leaves a result either way. **The budget is $0.** Nothing has been bought, sold, posted or sent.

| Experiment | Stage | What happens next |
|---|---|---|
| Retail arbitrage, on paper | **paper**, do this now | Cole enters 20 items in Atlas. Nothing is bought |
| One small, useful tool or guide | waiting | Starts after the first result, if Cole approves a page for it |
| Grok Bot templates | parked | Read the terms again in March 2027 |

Sources: [IDEAS.md](IDEAS.md). The exact rules: [register.json](../../../apps/experiments/register.json).

## The first test: 20 items on paper

Would buying discounted goods in shops and reselling them pay a fair hourly rate? **Apps > Income experiments > Retail arbitrage** finds out without buying anything: set the usual costs once (0 for none, empty means not known), then check items the owner could really buy, bad-looking ones too. The owner looks each sold price up, because eBay bans automated tools, and types a low recent price with shipping for the same condition.

Or use a sheet: copy `arbitrage.csv` to `my-arbitrage.csv` (Git ignores it) and run `python lab.py my-arbitrage.csv` in apps/experiments. The page and a sheet do not share items.

An item passes when at least $10.00 is left after every cost, something is left if it sells for 15% less, and at least 3 sold in the last 14 days.

| Verdict | When |
|---|---|
| **Promising** | 20 items are finished, at least 5 pass, and they pay $25.00 an hour or more for all the time, rejected items included. Then Cole decides whether to buy one |
| **Stop** | 5 passes are out of reach, 300 lookup minutes are used up, 31 January 2027 goes by, or the finished test misses a rule |
| **Keep going** | Anything else |

Only the first 20 finished items count, so more items cannot rescue a failed test. $25.00 is GigCheck's hourly target before tax. The other limits are Claude's suggestions. Change them before the test starts, never after seeing results.

Paper prices are not sales: the test shows no waiting time or returns. The fee rate fits most eBay categories.

## Who does what

An assistant researches public pages with source and date, does the sums, drafts text and says when a stop rule is met. Only Cole spends money, opens accounts, publishes, contacts people, takes payments or gives refunds.

## Rules for every experiment

1. On paper at once: one that needs your time, and up to two that do not. One with its verdict takes no room. The register in apps/experiments holds only one.
2. Question, continue rule and stop rule are written before the first number.
3. A stopped experiment keeps its result. A clear no is worth having.
4. There is no live stage. Real money, even a little, needs a new decision by Cole and a change to apps/experiments.
5. No names, addresses, account details or passwords in these files.

When one ends, add a line to its `results` in register.json, such as `{"date": "2027-01-20", "text": "2 of 20 passed. Stopped."}`, and change its stage. `python lab.py` lists everything and refuses a register that breaks these rules.

After a paper success comes one tiny real trial with its own limit.

## What every experiment shares

[shared.py](../../../apps/experiments/shared.py) holds the limits and the one verdict, and Atlas keeps the owner's experiments by them (atlas/income.py). Only the owner's sign-in reads or writes, and a backup holds it all.

- An experiment starts only with a question, numbers of records and passes, a limit on minutes, an end date, both written rules and a budget of 0. Changing a rule that has records starts a new round: old records stay but do not count.
- A record without date, source or who entered it does not count, and an agent's never does. None is added before the start, after the verdict, for a future day or after the end date. Sent again it is added once.
- Money spent beyond the budget stops a test. A stopped experiment keeps its rules and records, needs a sentence on the outcome and cannot be changed.
- Progress that is not known is never shown as zero.

For the resale page (atlas/resale.py): it gives the same sums and verdict as lab.py, takes no empty field as zero, sends nothing to any marketplace, and counts the first 20 finished items, also ones taken out. Only the owner decides to buy.

## The comparison

`/v1/income/compare` holds three places: one experiment, temporary gig work and one idea (INCOME-08). An hourly figure needs a name, evidence, a stop rule, money, costs and time. A failed stop rule blocks a place. Gig work with no typed money reads GigCheck's last 56 days.

## Surplus auctions

atlas/auctions.py shortlists open government surplus auctions ([INCOME-05](../specs/INCOME-05.md)). It never bids, is off without the owner's free api.data.gov key, and the last bid seen is not a final price.

## Strategy lab

atlas/strategy_lab.py tests many rules for buying event contracts against past prices and follows the survivors on paper (INCOME-07). No account, order, money, AI call or message, and only the owner reads or switches it.

- Off until the owner's switch, a file beside the database that is in no backup. Once on, it reads the exchange's two public daily files once each, one request at a time, into strategy-lab.db, which is in no backup or repository. The data stays on the owner's computer, as the exchange limits passing it on.
- The newest third of the days picks nothing, and only the best 100 rules of the older days are tried on it, once. A fill is the first trade in the window plus 2 cents, and a day is one sample.
- Every scored rule is counted and the bar is a one-sided 5% divided by that count. The same run on made-up markets with no edge voids the batch if any rule passes.
- At most 20 survivors go on paper, each frozen then: every later contract it would have bought is written once and never changed. Four weeks and 300 trades, then a fresh 600 over the raised bar, then the owner's decision. From 1 March 2027 UTC a rule still there stops when its gain since freezing is below 2 cents a trade.
- A failed or stale read or an invalid control never headlines a winner.
