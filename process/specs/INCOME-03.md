# What every income experiment shares

*Last edited 31 December 2026.*

*State: installed.*

## INCOME-03 v1

30 December 2026. Follows [INCOME-01](INCOME-01.md) and [INCOME-02](INCOME-02.md). The owner asked that evening for "a platform and eventually persistent agent for running various types of income experiments", and agreed to a small first piece with made-up data before reading the plan. Owner acceptance is pending, so this piece is kept easy to change or remove.

**Outcome.** Any income experiment can be written down with the same limits, the same way of counting and the same stop rules, and gets its verdict from one place. Retail arbitrage is the first one, and its answer does not change.

**Starting point.** Code: defeff22920c. The limits, the counting and the verdict exist once, inside the retail arbitrage test. A second experiment would need its own copy.

**Affected files.** New experiments/shared.py and experiments/test_shared.py. A part in experiments/README.md. The usual lines that name a spec.

**Exclusions.** No page, table, route, new label, agent, AI, connection or money, and no change to atlas/, lab.py or register.json. No second experiment is started, and still only one may be on paper. Nothing stores records yet: the caller hands them over.

**Words.** A record is one finished or unfinished try, such as one item looked up. The rules are an experiment's question, its limits and its two written rules.

1. SHARE-1. Written before the start. An experiment is refused, with the reason in words, when it lacks a question, a number of records, a number of passes, a limit on the owner's minutes, an end date or a written rule for continuing and for stopping, when a limit makes no sense, or when its budget is not 0. An hourly target is optional.
2. SHARE-2. The rules lock. Every record carries a mark of the rules it was made under. After a rule changes, earlier records no longer count and the verdict says how many were left out. Changing the name or the next step leaves the mark as it was.
3. SHARE-3. A record says where it is from. Without a date, a source or who entered it, it does not count and says what is missing. A record entered by an agent never counts, whatever it says.
4. SHARE-4. One verdict. Stop comes when money was spent beyond the budget, when the passes can no longer be reached, or when the minutes are used up or the end date has passed before the records are complete, or when the finished test misses a rule. Promising needs every rule met, and says that only the owner decides what follows. Otherwise it is keep going. Only the first records up to the agreed number count.
5. SHARE-5. The same answer. For the same made-up items, retail arbitrage gets the same verdict, counts, minutes and hourly figure here as from lab.py, for thousands of made-up tests that reach every one of its reasons.
6. SHARE-6. Another kind fits. A made-up experiment that has no money figures and no hourly target runs from its first record to promising and to stop with the same functions.

**Rollback target.** Revert the implementation commit. Nothing else uses the two files, and no data is stored.
