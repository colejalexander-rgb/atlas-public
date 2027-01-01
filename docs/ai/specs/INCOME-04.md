# Income experiments that Atlas keeps

*Last edited 1 January 2027.*

*State: installed. Waits for the owner's own use.*

## INCOME-04 v1

30 December 2026. Follows [INCOME-03](INCOME-03.md). The owner read the plan for the platform that evening and said to build it. That covers its shape, and more than one experiment at a time: one that needs the owner's time and up to two that do not. Owner acceptance of the result is pending.

**Outcome.** The owner's own income experiments are kept in Atlas, beside retail arbitrage, each with its limits, its records and the verdict so far. The page for it is the next step.

**Starting point.** Code: defeff22920c with INCOME-03. The shared rules exist and nothing keeps an experiment or a record.

**Affected files.** New atlas/income.py and atlas/test_income.py. Small changes to experiments/shared.py and its test, atlas/app.py, atlas/recovery.py, atlas/test_recovery_tables.py, atlas/Dockerfile, .dockerignore, install/restore_app.py and experiments/README.md.

**Exclusions.** No page and no new label yet. No agent, scope for one, AI, connection, account or money: the budget is 0 and cannot be set. No change to lab.py, register.json, resale.py or the arbitrage records.

**Replaces** in INCOME-01 and INCOME-03: the rule that only one experiment may be on paper. The register in Git keeps that rule for itself.

1. STORE-1. One list. The owner reads every experiment at once: those of the register and their own, with stage, limits, verdict and what is missing before a start. Retail arbitrage shows the same verdict and counts as its own page, from its own records.
2. STORE-2. Written, then started. An experiment can be saved unfinished. It starts only when its rules are complete, and the answer says in words what is missing.
3. STORE-3. Room. At most one that needs the owner's time and two that do not may be on paper without an answer. One that has its answer, stop or promising, takes no room. Every start or change made here is held to this.
4. STORE-4. Records. A record names its day, source, result and minutes. A new one is refused before the start, after the answer, for a day in the future or after the end date. A mistake can be corrected until the experiment is stopped, because one wrong figure can end a test. Sent again, a record is never added twice.
5. STORE-5. Rules lock. Changing a rule that has records needs the owner's word for a new round. The older records stay, and no longer count.
6. STORE-6. The end is kept. Stopping needs a sentence on what came of it. A stopped experiment keeps its rules, records and outcome and cannot be changed.
7. STORE-7. Private and safe. Only the owner's sign-in reads or writes any of it. A backup holds it, and it can be brought back alone as the app income, without touching another app.

**Rollback target.** Revert the implementation commit. The two tables stay and are not read.

An experiment with no observations shows that it is awaiting evidence. A built-in experiment with zero observations does not imply owner participation. Starting, changing and ending owner experiments still use the existing confirmation and record forms.
