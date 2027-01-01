# The strategy lab

*Last edited 1 January 2027.*

*State: off. Waits for the owner's switch.*

## INCOME-07 v1

1 January 2027. Follows [INCOME-06](INCOME-06.md). On 31 December the owner asked for "the infrastructure for success; ie running many many strategies in parallel as efficiently as possible until finding winning ones", and at midnight said to build the first version, switched off and with no real money. Owner acceptance of the result is pending.

**Outcome.** Atlas tests many rules for buying event contracts against past prices, throws out the lucky ones and follows survivors on paper. One page shows how many were tried and why each stopped.

**Starting point.** Code: 5a0af7ae. Atlas keeps experiments and their typed records and reads no market prices.

**Affected files.** New atlas/lab_engine.py, atlas/strategy_lab.py, atlas/test_strategy_lab.py, atlas/page/script/196-strategylab.js and atlas/smoke_strategylab.py. Small changes to atlas/app.py, atlas/recovery.py, the page 195-income.js and the Income experiments guide.

**Exclusions.** No account, key, order, money, AI call or message. No stocks or crypto. No forecast data yet.

1. LAB-1. Off until the owner's switch. Off asks nothing. The switch is a file beside the database, so a restored copy is off.
2. LAB-2. Once on, it reads the exchange's two public daily files, each day once, one request at a time, and keeps the weather series in strategy-lab.db, which is in no backup and no repository.
3. LAB-3. A rule is settings: hours before the end, side, price band, city or all. A fill is the first trade in the window, plus 2 cents. A day is one sample.
4. LAB-4. The newest third of the days picks nothing. Only the best 100 rules of the older days are looked at on it, once.
5. LAB-5. Every scored rule is kept and counted, and the bar for all days together is a one-sided 5% divided by that count. The same run on made-up markets with no edge voids the batch if any rule passes there.
6. LAB-6. At most 20 survivors go live on paper. A rule is frozen then, and every contract it would have bought afterwards is written once from the daily files and never changed. Four weeks and 300 trades, then a fresh 600 over the raised bar, then the owner's decision. Starting 1 March 2027 UTC, a rule still in its live or repeat period stops before promotion if its total gain since freezing is below 2 cents per trade. The comparison uses whole cents before rounding. Rules with no trades and rules that already left those periods keep their state.
7. LAB-7. Only the owner's sign-in reads or switches it.

**Departure from the approved plan.** The plan said each live prediction is locked before its outcome. The files are daily, so what is frozen beforehand is the rule: every eligible later trade counts and none is chosen afterwards.

**Data terms.** The exchange's data page states none. Its rulebook (17 February 2026 copy, read in part) publishes trades and prices and limits redistribution (rules 311(c) and 411(a)). The data stays on the owner's computer.

**Rollback target.** Revert the implementation commit. The three tables stay and are not read.

## Correction, 1 January 2027

LAB-1 says a restored copy is off. That holds for a copy restored elsewhere. The switch is a file in no backup, so a restore over the same folder leaves it as it was.

The lab view gives the next paper review and the conditions that end it before the catalogue of rules. A failed or stale read and an invalid control cannot headline a winner. Waiting for usable files and completing a screen with zero survivors are distinct states. The owner records a real experiment decision separately.
