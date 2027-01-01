# The page Income experiments

*Last edited 1 January 2027.*

*State: installed. Waits for the owner's own use.*

## INCOME-06 v1

30 December 2026. Follows [INCOME-04](INCOME-04.md) and [INCOME-05](INCOME-05.md). The owner asked that evening for "income experiments" in place of the label "retail arbitrage test", and said to build the plan that this page is part of. Owner acceptance of the result is pending.

**Outcome.** Every income experiment is on one page: what runs, what each one's limits and records say, and the way to start, record and end one. Retail arbitrage and the surplus auctions open from it.

**Starting point.** Code: INCOME-04, INCOME-05 and the page in parts (REF-01). The app is called Resale test and holds only that test.

**Affected files.** New atlas/page/script/195-income.js, atlas/page/style/085-income.css and atlas/smoke_income.py. The name changes in other parts of the page, atlas/sections.py, atlas/crew.py, experiments/register.json, the tests that use it, the guides and the roadmap. verify.py runs the new check.

**Exclusions.** No change to a rule, a sum, a route or a record. No agent, AI or money. The name `resale` stays in the tables, the routes and the restore command.

1. EXP-1. One name. The app and the agents' topic are called Income experiments. The test inside is called Retail arbitrage and works as before, with every record.
2. EXP-2. One list. Every experiment shows its stage, its count, its time used and its verdict in Atlas's own words. What runs comes first and what has ended comes last.
3. EXP-3. Written and started. The owner writes an experiment, saves it unfinished, sees what is missing, starts it, parks it, changes it and ends it with a sentence. A change that needs a new round says so before it is made.
4. EXP-4. Records. The owner adds a record, sees at once what it did to the verdict, and can correct one. Records of an earlier round are shown as not counted.
5. EXP-5. Surplus auctions. The owner types the key, chooses states, a highest bid and words to skip, and gets the shortlist, each lot with its link and the way to look up a resale price. The last bid seen is never called a final price. The key is not shown again.
6. EXP-6. Nothing typed is lost. A failed save keeps the form, a second try cannot add twice, a change made elsewhere is told, and what is old is called old.
7. EXP-7. The owner only. Another sign-in is offered nothing of it, and signing out clears it.
8. EXP-8. Every screen. It works at 320, 390, 768 and 1440 pixels in both themes and by keyboard, with controls of at least 44 pixels and nothing cut off.
9. EXP-9 (1 January 2027). The tested one first. The experiment on paper that still runs, or else one on paper with its answer, comes first and stands open: Atlas's verdict, counts and end date, and its presses. For retail arbitrage one press opens the form to check an item. Its rules and records are in a fold, and New experiment stays below the list. Progress that is not known is never shown as zero.

**Rollback target.** Revert the implementation commit. No record is touched.
