# Income experiments

*Last edited 31 December 2026.*

A place to try ways of earning money, cheaply and honestly. An experiment starts on paper, has a rule for continuing and a rule for stopping, and leaves a result either way.

**Today:** the budget is $0. Nothing has been bought, sold, posted or sent.

| Experiment | Stage | What happens next |
|---|---|---|
| Retail arbitrage, on paper | **paper**, the one to do now | Cole enters 20 items in Atlas, under Apps > Income experiments > Retail arbitrage. Nothing is bought |
| One small, useful tool or guide | waiting | Starts after the first result, if Cole approves a page for it |
| Grok Bot templates | parked | Read the terms again in March 2027 |

Why this order: [IDEAS.md](IDEAS.md). The exact rules: [register.json](register.json).

## The first test: 20 items on paper

The question is whether buying discounted goods in shops and reselling them would pay a fair hourly rate. You can find out without buying anything.

The way in is the page in Atlas: **Apps > Income experiments > Retail arbitrage**. It does the typing and the sums with the same rules, `lab.py`, so there is no sheet to fill.

1. Set your usual costs once: sales tax in percent, shipping, packaging, travel, return allowance and handling minutes. Type 0 when there is none. An empty field means "not known yet", and the item waits.
2. In the shop, pick an item that is on clearance and that you could really buy today. Include the ones that look bad. Leaving them out makes the answer too rosy.
3. Press **Check an item** and type its name, condition, shop and price.
4. Press **See what it sold for**. It opens eBay's sold items for those words, and keeps what you typed as a not finished item, in case the phone reloads Atlas meanwhile. Look them up yourself: eBay's rules ban automated tools without its permission, so neither Atlas nor an assistant does it for you.
5. Type a low recent price for the same condition, with shipping included. Not the best one, and not an asking price. Then type how many sold in the last 14 days.
6. Press **Save item**. The answer shows at once. Change any cost that differs for this item, and correct the lookup minutes if the clock ran while you did something else.

A sheet still works. Copy `arbitrage.csv` to `my-arbitrage.csv`, which Git ignores, fill a row for each item and run `python lab.py my-arbitrage.csv` in this folder. `sample-arbitrage.csv` shows filled rows with made-up items. The page and a sheet do not share items, so use one of them for the test.

An item passes when all three are true:

- at least $10.00 is left after every cost
- something is still left if it sells for 15% less
- at least 3 sold in the last 14 days

| Verdict | When |
|---|---|
| **Promising** | 20 items are finished, at least 5 pass, and they pay $25.00 an hour or more for all the time, including the rejected items. Then Cole decides whether to buy one item |
| **Stop** | 5 passes are out of reach, 300 lookup minutes are used up, 31 January 2027 goes by, or the finished test misses a rule |
| **Keep going** | Anything else |

Only the first 20 finished items count. Adding more does not rescue a failed test.

The $25.00 is the hourly target GigCheck already uses, before tax. The other limits are Claude's suggestions. Change them before the test starts, not after seeing results.

**What it cannot tell you.** Paper prices are not sales. The test does not show how long an item sits, how often buyers return things or how you like the work. Fees are for most eBay categories. Some differ.

## Who does what

| An assistant may | Only Cole |
|---|---|
| Research from public pages and note the source and date | Spend money or open an account |
| Do the sums and record the result | Publish, list or post anything |
| Draft text for Cole to read | Contact people |
| Say when a stop rule is met | Take payments and give refunds |

## Rules for every experiment

1. On paper at once: one that needs your time, and up to two that do not. The register in this folder still holds only one.
2. The question, continue rule and stop rule are written before the first number.
3. A stopped experiment keeps its result. A clear no is worth having.
4. There is no "live" stage yet. Real money, even a small amount, needs a new decision by Cole and a change to this folder.
5. No names, addresses, account details or passwords in these files.

When one ends, add a line to its `results` in register.json, such as `{"date": "2027-01-20", "text": "2 of 20 passed. Stopped."}`, and change its stage. `python lab.py` lists everything and refuses a register that breaks these rules.

## What every experiment shares

[shared.py](shared.py) holds what any experiment needs, so that the next one does not need its own copy ([INCOME-03](../process/specs/INCOME-03.md)):

- **Limits.** How many records finish it, how many must pass, your minutes, the end date and, where it fits, an hourly target. The budget is 0.
- **Rules that lock.** Each record is marked with the rules it was made under. Change a rule and the count starts again.
- **Records.** A date, a source and who entered it. What an agent enters never counts.
- **One verdict.** Keep going, stop or promising, always worked out the same way.

Retail arbitrage gives the same answer through it as through `lab.py`. Atlas keeps your own experiments with these rules ([INCOME-04](../process/specs/INCOME-04.md)). Their page is **Apps > Income experiments** ([INCOME-06](../process/specs/INCOME-06.md)). They have only seen made-up data.

## Surplus auctions

atlas/auctions.py collects open auctions of the government's surplus in the states you name, and shortlists them by your highest bid and the words you skip ([INCOME-05](../process/specs/INCOME-05.md)). It never bids. The last bid it saw is not a final price, so results lean optimistic. It is off until you type a free key from api.data.gov, and has only seen made-up data. The key and your choices go in under **Apps > Income experiments > Surplus auctions**.

## Later

If a paper test succeeds, the next step is one tiny real trial with its own limit. Only after something earns money by hand is it worth letting an assistant run parts of it.

**Decide whether another hour is worthwhile.** Compare proceeds after costs, time spent and cash tied up against an ordinary shift using the same time horizon. Count unsuccessful attempts. Choose a stopping condition before the paper trial. An attractive estimate is a reason to check the assumptions. Spending and external actions require separate authorization.
