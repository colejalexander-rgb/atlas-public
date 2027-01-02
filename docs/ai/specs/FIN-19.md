# Cash what-ifs on the Finance page

*Last edited 2 January 2027.*

*State: development. Waits for a look on the real records.*

## FIN-19 v1

2 January 2027. Issue 233 sections 1, 2 and 4, batch M4 of issue 242, the sprint the owner queued. Large: money figures.

**Outcome.** On Finance the owner tries no income, another amount, pay from a first payday, less spending and temporary earnings. The page shows the first day short, the lowest balance, what changed, the cash needed once, and what has to come in each month.

**Starting point.** Code: e9c3206. The page tries only one monthly income.

**Reuse.** The runway and the loan payments of plan.js and loans.js. No new package.

**Affected files.** apps/finance, the Finance page scripts and their checks.

**Exclusions.** Nothing is stored or sent. No figure on the other cards changes. No tax estimate beyond a typed share. The "Another income" box becomes part of this card.

1. WHATIF-1. Arithmetic. From 1,000 with bills of 800 on the 5th and 400 on the 12th: no income is 200 short on the 12th; 1,200 on the 15th ends at 1,000 but is still short; on the 10th it is never short; 250 on the 9th alone leaves 50.
2. WHATIF-2. Only a preview. It is labelled as one, and the records are the same after it.
3. WHATIF-3. Not known. Where the runway is not known, no figure is shown and the reason is. Its doubts stand beside every figure.
4. WHATIF-4. Once. A new pay replaces the saved income unless kept. A loan payment a commitment covers is not added again. A missing or past date adds nothing and is said.
5. WHATIF-5. Each month. Commitments, everyday spending, loan payments and a typed buffer are added. A yearly pay before tax needs a typed share.
6. WHATIF-6. Saved zero. An income of 0 holds after saving, reloading and on Today.
7. WHATIF-7. Phone and desktop: nothing scrolls sideways, controls are 44 pixels high and named.

**Rollback target.** Revert the merge commit.
