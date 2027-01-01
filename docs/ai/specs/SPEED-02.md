# Finance saves quickly with years of data

*Last edited 1 January 2027.*

*State: installed. Waits for a look at a real save.*

## SPEED-02 v1

1 January 2027. The owner agreed on 31 December 2026 to fixing the small known faults, and this is one: saving in Finance gets slow after years of data. Refines FIN-01 and FIN-07. Large by the rule, because it is about how records are written. Owner acceptance is pending.

**Outcome.** One change in Finance is saved in well under a second with 10,000 transactions, and the disk gets only what changed.

**Starting point.** Code: 5821492c4ca3. Measured with 10,000 made-up transactions through the real interface: one change takes 1.8 seconds on a fast computer, and no other save gets through meanwhile. Two thirds of that is the look for passwords and keys in every text of every record. Besides, each save deletes and writes all 14,000 rows again, whatever changed.

**Reuse.** Remembering answers is part of Python. No new package.

**Affected files.** atlas/ledger.py, atlas/ledger_shape.py and their tests.

**Exclusions.** No change to what is stored or its form, to what counts as a secret, to an amount, to undo, or to what a request or an answer looks like. Every save still lays out all records, reads them back and compares.

1. QUICK-1. Only what differs. A save writes and removes only the rows that differ from what is there. A save that changes nothing writes no row of the records.
2. QUICK-2. The same result. After any change, import, sync or undo the tables hold exactly what a complete rewrite would have left, in the same order. That holds for a record added, changed, removed or moved, for two that change places, for a section that comes or goes and for a file that comes or goes. Rows of a section that Atlas no longer knows go at the next save.
3. QUICK-3. All or nothing, as before. If the records do not come back unchanged, the save is refused and nothing of it stays.
4. QUICK-4. The same guard. Every text and every name is still judged, and the answer is the same as without remembering. Only the answer for a text or a name of at most 200 characters is remembered, with that text, also when it was refused. That is in the memory of the running program and for a limited number of them. It reaches no file, log or database.
5. QUICK-5. Fast. With 10,000 made-up transactions one change takes a third of the time or less than before, except the first after a start. Measured by hand and recorded in the pull request.

**Rollback target.** Revert the implementation commit. Stored data has the same form before and after, so neither way needs a step.
