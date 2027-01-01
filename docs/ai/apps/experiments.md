# Income experiments

*Last edited 31 December 2026.*

Ways of earning money, tried cheaply and honestly. An experiment starts on paper with a rule for continuing and one for stopping, and leaves a result either way. **The budget is $0.** Nothing has been bought, sold, posted or sent.

| Experiment | Stage | What happens next |
|---|---|---|
| Retail arbitrage, on paper | **paper**, do this now | Cole enters 20 items in Atlas. Nothing is bought |
| One small, useful tool or guide | waiting | Starts after the first result, if Cole approves a page for it |
| Grok Bot templates | parked | Read the terms again in March 2027 |

Why this order: [IDEAS.md](IDEAS.md). The exact rules: [register.json](../../../apps/experiments/register.json).

## The first test: 20 items on paper

Would buying discounted goods in shops and reselling them pay a fair hourly rate? You can find out without buying anything, on **Apps > Income experiments > Retail arbitrage** in Atlas. It works with the same rules as `lab.py`.

1. Set your usual costs once: sales tax percent, shipping, packaging, travel, return allowance and handling minutes. Type 0 for none. Empty means not known, and the item waits.
2. Pick a clearance item you could really buy today. Include ones that look bad, or the answer is too rosy.
3. Press **Check an item** and type its name, condition, shop and price.
4. Press **See what it sold for**. It opens eBay's sold items and keeps the item unfinished, in case the phone reloads Atlas. Look yourself, because eBay bans automated tools without permission.
5. Type a low recent price for the same condition with shipping included, not an asking price. Then how many sold in the last 14 days.
6. Press **Save item**. Change any cost that differs for this item, and correct the lookup minutes if the clock ran while you did something else.

A sheet also works: copy `arbitrage.csv` to `my-arbitrage.csv` (Git ignores it), fill a row per item and run `python lab.py my-arbitrage.csv` in apps/experiments. `sample-arbitrage.csv` shows made-up rows. The page and a sheet do not share items, so use one.

An item passes when at least $10.00 is left after every cost, something is left if it sells for 15% less, and at least 3 sold in the last 14 days.

| Verdict | When |
|---|---|
| **Promising** | 20 items are finished, at least 5 pass, and they pay $25.00 an hour or more for all the time, rejected items included. Then Cole decides whether to buy one |
| **Stop** | 5 passes are out of reach, 300 lookup minutes are used up, 31 January 2027 goes by, or the finished test misses a rule |
| **Keep going** | Anything else |

Only the first 20 finished items count, so more items cannot rescue a failed test. $25.00 is GigCheck's hourly target before tax. The other limits are Claude's suggestions. Change them before the test starts, never after seeing results.

Paper prices are not sales. The test does not show how long an item sits, how often buyers return things or how you like the work. The fee rate is for most eBay categories.

## Who does what

| An assistant may | Only Cole |
|---|---|
| Research public pages and note source and date | Spend money or open an account |
| Do the sums and record the result | Publish, list or post anything |
| Draft text for Cole to read | Contact people |
| Say when a stop rule is met | Take payments and give refunds |

## Rules for every experiment

1. On paper at once: one that needs your time, and up to two that do not. The register in apps/experiments holds only one.
2. Question, continue rule and stop rule are written before the first number.
3. A stopped experiment keeps its result. A clear no is worth having.
4. There is no live stage. Real money, even a little, needs a new decision by Cole and a change to apps/experiments.
5. No names, addresses, account details or passwords in these files.

When one ends, add a line to its `results` in register.json, such as `{"date": "2027-01-20", "text": "2 of 20 passed. Stopped."}`, and change its stage. `python lab.py` lists everything and refuses a register that breaks these rules.

If a paper test succeeds, the next step is one tiny real trial with its own limit. Only what earns money by hand is worth automating.

## What every experiment shares

[shared.py](../../../apps/experiments/shared.py) holds the limits, rules that lock (change a rule and the count starts again), records with date, source and who entered them (an agent's entry never counts) and one verdict ([INCOME-03](../specs/INCOME-03.md)). Atlas keeps your own experiments by these rules on **Apps > Income experiments** ([INCOME-04](../specs/INCOME-04.md), [INCOME-06](../specs/INCOME-06.md)). So far they have seen only made-up data.

## Surplus auctions

atlas/auctions.py shortlists open government surplus auctions in the states you name, by your highest bid and words to skip ([INCOME-05](../specs/INCOME-05.md)). It never bids. The last bid seen is not a final price, so results lean optimistic. It is off until you enter a free api.data.gov key under **Apps > Income experiments > Surplus auctions**, and has seen only made-up data.
