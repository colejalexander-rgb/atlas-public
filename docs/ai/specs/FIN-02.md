# What is owed, owned and spent

*Last edited 1 January 2027.*

*State: installed.*

## FIN-02 v1

30 December 2026. Part of CONTINUITY-01, for the finance package of the roadmap. Requested by the owner on 30 December 2026: move the existing apps into Atlas side by side. Owner acceptance is pending.

**Outcome.** Atlas can work out, from the records FIN-01 keeps, the same figures as the older finance app for what is owed, what is owned and what was spent by category. Beside each figure it says what was missing or old. This is the arithmetic behind a screen, not the screen.

**Starting point.** Code: b95afa2baad5. FIN-01 hands the records back in the older app's own form and sign. That app's calculation file is plain JavaScript that needs no network, no file and no clock. It also holds personal settings as built-in defaults. Its working files were read, not its last commit.

**Affected files.** finance/figures.js, finance/test_figures.js, finance/figures-cases.json, finance/owner.sample.json, finance/FIGURES.md, verify.py, .gitignore.

**Exclusions.** The calculations are split by figure, because all of them would be too much to review at once. Left for FIN-03: bills, recurring charges, budget, runway, the ledger and history by month, missed payments, work trips, loan schedules, forecasts and suggestions. No screen, no route, no table. No real record or setting is read. The older app is not stopped, changed or replaced, and its files are not copied whole.

1. SUM-1. The same answers. From one set of records Atlas gives the same accounts, cards, cash, card debt, loan balances, retirement estimate, net worth, spending by category, monthly spending check and attention items as the unmodified older code, to the cent and in the same order. finance/figures-cases.json holds made-up records with the older code's own answers. Example: 6,100.60 of cash, 310.86 of card debt and a loan of 4,600.00 make a net worth of 1,189.74. No difference is tolerated, not even one cent. One difference since 1 January 2027: a payment due on a day its month lacks is named as that month's last day, not as a day such as 2026-11-31.
2. SUM-2. No fact about the owner is built in. Employer, reimbursement threshold, automatic work travel and every named merchant, bank, lender, card and airline come from a private file. finance/owner.sample.json shows its shape with made-up names, and Git ignores the real one. General words such as rent, grocery and hotel stay in the code. A setting the records already carry comes first.
3. SUM-3. A missing setting is said, never filled in. A figure that needs it is null and Not known, with the settings it lacks by name. Example: without the merchant names there is no spending figure at all, but cash is still given. Leaving a list empty on purpose counts as an answer. A setting of the wrong kind is refused in plain words.
4. SUM-4. Missing or old data never looks complete. Each figure has a list of doubts, and `complete` is true only when that list is empty. Doubts include a balance over three days old, without a date or not returned by the last update, an account without a balance or a type, another currency, an update that failed or is over two days old, a loan whose balance has no date, a payment that fits two loans, pending rows, a card that reports once a month, and records that start after the period does. No accounts or no transactions gives Not known, not zero.
5. SUM-5. Whole cents. Amounts come in as whole cents, and every sum shown is the exact sum in cents. Where the older arithmetic can still move a shown figure, FIGURES.md names the place, and the older answer is kept.
6. SUM-6. Text cannot hang it. Merchant names, account names and the owner's words are matched as plain text, never as a pattern somebody wrote. A 200,000 character description of any of the hostile shapes in the tests finishes inside two seconds. A merchant called constructor is an ordinary merchant.
7. SUM-7. The same file loads in Node and in a page, and cannot reach a network, a file or the clock. It does not change what it is given.
8. SUM-8. What is left out is said. The attention list names the checks it does not make yet.

**Rollback target.** Revert the implementation commit. Nothing reads the new files yet.
