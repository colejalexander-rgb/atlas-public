# Bills, budget and runway

*Last edited 31 December 2026.*

*State: installed.*

## FIN-03 v1

Replaced by version 2 below before any code was written, because the Finance screen (FIN-05) came first.

30 December 2026. Part of CONTINUITY-01, for the finance package of the roadmap. Requested by the owner on 30 December 2026: move the existing apps into Atlas side by side. Owner acceptance is pending.

**Outcome.** Atlas can work out, from the records FIN-01 keeps, the same bills, recurring charges, budget, missed payments and runway as the older finance app. The runway is how long the cash lasts. Beside each figure it says what was missing or old. This is the arithmetic behind a screen, not the screen.

**Starting point.** Code: a1f450495185. FIN-02 gives accounts, spending and the first attention items, and reads the private settings. Its older source is the same calculation file, read from the working files.

**Affected files.** finance/plan.js, finance/test_plan.js, finance/plan-cases.json, finance/PLAN.md, finance/figures.js, finance/FIGURES.md, finance/owner.sample.json, verify.py.

**Exclusions.** Left for FIN-04, because all of it would be too much to review at once: the ledger and history by month, work trips and reimbursements, loan schedules, forecasts, net worth by month, budget suggestions and suggested loans or pay. No screen, no route, no table, no reminder. No real record or setting is read. The older app is not stopped, changed or replaced.

1. PLAN-1. The same answers. From one set of records Atlas gives the same recurring charges, suggestions, manual bills, monthly total, bills due in the next 14 days, budget, missed payments and runway as the unmodified older code, to the cent, to the day and in the same order. finance/plan-cases.json holds made-up records with the older code's own answers. Example: a 40.00 charge on 1 November and 1 December is one recurring charge, expected next on 31 December.
2. PLAN-2. No fact about the owner is built in. Two more private lists, under `plan` in the private file, name the cards whose purchases may be missing from the feed and the charges that are never a bill. The sample words are made up and unrelated to the real ones. Commitments, amounts and choices come only from the records.
3. PLAN-3. A missing setting is said, never filled in. Without the private lists, a filled-in runway or a monthly limit, the figure that needs it is Not known, and the others are still given. An amount that cannot be read is never taken as 0 in silence. Unknown setting names, and words that are too short or too general, are refused. A commitment whose own text is too short or too general makes the runway Not known, because it would take other purchases for itself.
4. PLAN-4. Missing or stopped data never looks complete. Bills, budget and runway carry the doubts FIN-02 has for their own period. Further doubts are a recurring charge that did not come when it was expected, a bill or commitment that cannot be read or has no due day, a commitment never seen in the records, a month without rows in the average, and a card with too few balances to tell what its feed left out.
5. PLAN-5. Whole cents and whole days. PLAN.md names every place where the older arithmetic can move a shown figure. The older answer is kept.
6. PLAN-6. Text and volume cannot hang it. The hostile shapes of FIN-02, in descriptions, names and commitment texts, finish inside two seconds each, and 20,000 rows of one merchant finish inside ten.
7. PLAN-7. The same file loads in Node and, after figures.js, in a page. It cannot reach a network, a file or the clock, and does not change what it is given.
8. PLAN-8. The attention list now holds the missed payments, in the older app's place, and names the checks that are still left out.

**Rollback target.** Revert the implementation commit. Nothing reads the new files yet.

## FIN-03 v2

Replaced by version 3 below, after an independent review of the first implementation on 30 December 2026.

30 December 2026. The Finance page now shows the attention list and Atlas stores the private settings, so three parts of version 1 no longer hold: the affected files, PLAN-8 and the way back. PLAN-1, PLAN-3 and PLAN-4 are said more exactly. Owner acceptance is pending.

**Outcome.** As in version 1.

**Starting point.** Code: a1f450495185. FIN-05 shows FIN-02's figures on the page and keeps the private settings behind the owner's sign-in. The older app's calculation file has not changed since version 1.

**Affected files.** finance/plan.js, finance/test_plan.js, finance/plan-cases.json, finance/PLAN.md, finance/figures.js, finance/test_figures.js, finance/figures-cases.json, finance/FIGURES.md, finance/owner.sample.json, atlas/ledger.py, atlas/test_ledger_settings.py, atlas/smoke_finance.py, verify.py.

**Exclusions.** As in version 1. No code of the page and no table changes, and there is no new route. The one that stores the private settings takes a part called `plan` beside `profile` and `words`, for the owner only as before. The page does show two changes by itself, both in its card Needs attention: the missed payments, and the names of what is not checked yet. plan.js is not in the page or in the container image yet.

1. PLAN-1. The same answers, as in version 1. Two things are left out: the color of a category, as in FIN-02, and a row without a real date, on which the older code can stop with an error. The second is said as a doubt. Example: a 40.00 charge on 1 November and 1 December is one recurring charge, expected next on 31 December.
2. PLAN-2. No fact about the owner is built in, as in version 1. The two lists are `plan.unlistedCards` and `plan.neverBills`. Settings stored before this version stay valid.
3. PLAN-3. A missing setting is said, never filled in, as in version 1. The runway is Not known without either list or without one commitment that can be read, and the budget without a monthly limit. A missing income counts as 0 and is a doubt. The figures FIN-02 gives never depend on the two new lists.
4. PLAN-4. Missing or stopped data never looks complete, as in version 1. A recurring charge is late from the day after it was expected, because from that day it is no longer among the bills that are due.
5. PLAN-5. Whole cents and whole days, as in version 1.
6. PLAN-6. Text and volume cannot hang it, as in version 1.
7. PLAN-7. The same file loads in Node and, after figures.js, in a page. It cannot reach a network, a file or the clock, and does not change what it is given.
8. PLAN-8. The attention list holds the missed payments, in the older app's place: after a sum that does not add up and before the age of the last update. It names what it still leaves out. Without the settings that tell which row is a debt payment, it says that missed payments were not checked.

**Rollback target.** Revert the implementation commit. The page then shows the attention list as before. Settings stored with a `plan` part have to be stored again without it, because the earlier version refuses a name it does not know.

## FIN-03 v3

Replaced by version 4 below, after a second review on 30 December 2026.

30 December 2026. An independent review compared 7,500 made-up sets with the older code and found no different figure. It did find a runway that looks complete while a commitment is clearly wrong, everyday texts such as mortgage that make the whole runway Not known, and one bad word that costs the figures of FIN-02. PLAN-2, PLAN-3 and PLAN-4 change here. No figure the older app gives changes: only doubts and reasons are added. Owner acceptance is pending.

**Outcome.** As in version 1. A runway without a doubt is one the owner can rely on.

**Starting point.** Code: a1f450495185. The reviewed implementation follows version 2 and was never published.

**Affected files.** As in version 2, and atlas/ledger_settings.py.

**Exclusions.** As in version 2. Only a text that fits everyday bank words is checked for more than one merchant. A payment made in parts, or a commitment entered twice, is not recognized.

1. PLAN-1. The same answers, as in version 2. Where Atlas gives a figure, it is the older app's to the cent and the day. Example: a 40.00 charge on 1 November and 1 December is one recurring charge, expected next on 31 December.
2. PLAN-2. No fact about the owner is built in, as in version 2. A third list, `plan.billWords`, holds words that make a single charge look like a bill, beside the general ones in the code.
3. PLAN-3. A missing or bad setting costs only the figures that need it, with the reason named. A `plan` part with an unknown name, a list of the wrong kind or a word that is too general leaves every figure of FIN-02, the budget and the missed payments as they were. Without plan.unlistedCards or plan.neverBills the runway is Not known. Without plan.billWords the bills carry a doubt. The command that stores the settings still refuses such a file. For a commitment whose text fits everyday bank words, such as mortgage or insurance, the records decide:
   - the charges it takes since the start of the three months of the everyday average come from one merchant: it is like any other commitment
   - they come from more than one merchant: the runway is Not known, because the text takes other purchases for itself
   - they do, but the amount has to fit as well, or the commitment is cancelled: the figure is given with a doubt.
   Two names are one merchant if they are equal, or one only adds words to the other, once numbers, everyday bank words and the text itself are left out. A name of which nothing is left counts as another merchant beside one that has a name.
4. PLAN-4. Missing or stopped data never looks complete, as in version 2. Take 10,000.00 of cash, a rent of 1,000.00 on the 5th and 200.00 a month of other spending on 30 December 2026. The runway then has these further doubts:
   - A commitment has no date in the 730 days, or its first is more than 31 days away for each month between two payments. Example: a rent whose next date is in 2126 counts as nothing.
   - The last recorded charge differs from the amount entered by more than 5 percent and more than 25.00, so a power bill that goes up and down a little gives no doubt. Example: a rent entered as 1,000.00 and charged at 1,500.00.
   - A commitment was due, today or before, and was not seen from 10 days before that day on. It is left out as if it were paid. This holds for every kind of commitment, so one that stopped months ago is in doubt as well.
   - A commitment is marked cancelled from a day that is still to come, and no longer counts.
   - A closed account still has a balance, which counts.
   - An account with purchases has its first row after the first month of the everyday average.
   An ordinary owner with fresh records, whose commitments came as entered, has no doubt at all.
5. PLAN-5. Whole cents and whole days, as in version 1.
6. PLAN-6. Text and volume cannot hang it, as in version 1.
7. PLAN-7. The same file loads in Node and, after figures.js, in a page. It cannot reach a network, a file or the clock, and does not change what it is given.
8. PLAN-8. The attention list holds the missed payments, as in version 2.

**Rollback target.** As in version 2.

## FIN-03 v4

30 December 2026. A second review found no different figure, but two cases in which the records contradict the entered commitment and the runway has no doubt: a rent that is charged monthly and entered as every few months, and a text that takes another merchant's charges as well. Only PLAN-4 changes. Owner acceptance is pending.

**Outcome.** As in version 1. A runway without a doubt means that none of the checks below found anything. It is no promise that the entered numbers are right.

**Starting point.** Code: a1f450495185. The reviewed implementation follows version 3 and was never published.

**Affected files.** finance/plan.js, finance/PLAN.md and finance/test_plan.js.

**Exclusions.** As in version 3. These mistakes are not noticed:
   - a text that takes only another merchant's charges, at a similar amount
   - small amounts, because a difference up to 25.00 a payment is not mentioned
   - income that never arrives. Income is the owner's own forecast and is not checked against the records.

1. PLAN-1. The same answers, as in version 3.
2. PLAN-2. No fact about the owner is built in, as in version 3.
3. PLAN-3. A missing or bad setting costs only the figures that need it, as in version 3.
4. PLAN-4. Missing or stopped data never looks complete, as in version 3. A commitment that is not cancelled has two further doubts:
   - It took clearly more in the three whole months before this one than its schedule explains. That is more than one payment above the due dates in those months, each payment taken as the amount entered and 5 percent or 25.00 more, whichever is larger. Example: a rent of 1,000.00 a month whose text took 6,000.00 in three months. 4,200.00 would still be explained.
   - It is entered as every 2 months or more, and its last payments came less than 25 days apart for each of those months. The last three payments count, or two if there are no more. Only charges of more than half the amount count, and charges within 10 days are one payment. Example: a rent entered as every 2 months and charged on the 5th of each month.
5. PLAN-5. Whole cents and whole days, as in version 1.
6. PLAN-6. Text and volume cannot hang it, as in version 1.
7. PLAN-7. The same file loads in Node and, after figures.js, in a page. It cannot reach a network, a file or the clock, and does not change what it is given.
8. PLAN-8. The attention list holds the missed payments, as in version 2.

**Rollback target.** As in version 2.
