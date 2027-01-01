# A place for income experiments, with stop rules

*Last edited 31 December 2026.*

*State: installed.*

## INCOME-01 v1

29 December 2026. Roadmap AG6 and Cole's request of 28 December: a foundation for autonomous income and business experiments, with zero budget for now. Proposed scope. Owner acceptance is pending.

**Outcome.** Cole can see each income idea, what is known about it, what would make it worth continuing and what stops it. One idea, retail arbitrage, can be tested on paper: Cole types in what an item costs and what it recently sold for, and a command says keep going, stop or promising.

**Starting point.** Code: 36b6b4a. gigcheck holds a blank arbitrage sheet and a blank sales log. Nothing works out a margin or a verdict, and no document says what stops an experiment.

**Affected files.** A new experiments folder. The blank arbitrage sheet moves there from gigcheck. verify.py gets one more gate. Pointers in the README, roadmap, register and guides.

**Exclusions.** No money, accounts, listings, messages, web requests, scraping, Atlas page or AI provider. Publishing, outreach, payments and refunds stay with Cole. Fees are typed in from a dated source and are not looked up.

1. INCOME-1. The register refuses an experiment that has a budget above zero, an unknown stage, or no written continue rule or stop rule. It refuses two experiments in the paper stage at once, and a stopped one without a result. Test: experiments/test_lab.py.
2. INCOME-2. Buy at $20.00 plus $1.40 tax, sell at $55.00, shipping $8.00, packaging $1.00, travel $0.70, return allowance $2.00. Expect fees of $8.48, $13.42 left, and $6.38 left if it sells for 15% less, with the fee worked out again on the lower price. An item passes with at least $10.00 left, more than zero left at the lower price and at least 3 sales in 14 days. Test: experiments/test_lab.py.
3. INCOME-3. A blank or unreadable cell names the item and the column. That item is never a pass and never counts as looked at. A blank is not zero. The same item ID twice is refused. Test: experiments/test_lab.py.
4. INCOME-4. The verdict is promising only with 20 finished items, at least 5 passes and at least $25.00 an hour, counting the lookup time of every item, including the rejected ones. It is stop when 5 passes can no longer be reached, when the 300 lookup minutes are used up or the end date has passed before 20 items are finished, or when the finished test misses a rule. Otherwise it is keep going. Promising says that only Cole can decide to buy anything. Test: experiments/test_lab.py.

**Rollback target.** Revert the implementation commit. The moved sheet was blank, so there is no data to restore.
