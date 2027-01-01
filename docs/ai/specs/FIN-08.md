# Run rate and daily spending

*Last edited 31 December 2026.*

*State: installed.*

## FIN-08 v1

Replaced by version 2 below, after an independent review on 30 December 2026.

30 December 2026. Requested by the owner on 30 December 2026: the financial run rate and daily expense tracking are the priority for Finance. Follows [FIN-02](FIN-02.md), [FIN-03](FIN-03.md) and [FIN-07](FIN-07.md). Owner acceptance is pending.

**Outcome.** Atlas works out from the finance records what a month costs and brings in and which way that is heading, what was spent on each day, and how much is left per day until the month is over. Beside each figure it says what was missing or old. This version is the arithmetic. The cards on the Finance page follow as FIN-09, once the page file is split.

**Affected files.** finance/pace.js, finance/test_pace.js, finance/PACE.md, finance/plan.js, verify.py.

**Exclusions.** No page, route, table or change to a record. No figure of finance/figures.js or finance/plan.js changes: plan.js only lets pace.js use some of its functions. No month-by-month record with a savings rate, no loan schedule and no forecast with loans: they come after this. These rules are new, so there is no answer of the older app to compare with.

1. PACE-1. Run rate. A month here ends on the last day the records reach, at the latest yesterday, and starts the day after the same day of the month before. So a rent on the 5th is in it once. Money out is purchases less refunds, the commitments the owner entered, and loan payments. A card payment is not in it, because the purchases are. Money in is income. Example: records up to 29 December give the month 30 November to 29 December.
2. PACE-2. Heading. The run rate is compared with the average of up to three such months before it that the records cover whole. A difference of up to 5 percent or 25.00, whichever is larger, is steady. Without one whole month before it the heading is Not known, and the run rate is still given.
3. PACE-3. Daily spending. Each of the last 60 days has what was spent, by the same rules as the Spending card, so the days of this month add up to its total. An estimate the owner typed in has no purchase behind it and is left out, with a doubt. A commitment's charge is shown apart from everyday spending, and so is a pending purchase. A day after the newest row says that nothing has come yet, and never 0. The daily averages are of everyday spending over 7 and 30 days up to the last day the records reach, at the latest yesterday.
4. PACE-4. Left per day. The monthly limit, less the safety buffer, what was spent, pending purchases, and the commitments and bills the owner entered that are still to come this month, shared over the days left with today included. A cent is never rounded up. If nothing is left, it is 0 and the amount over is given. Example: on 21 December a limit of 1,000.00, 400.00 spent before today and a bill of 50.00 on the 28th leave 550.00, which is 50.00 a day for 11 days.
5. PACE-5. Missing or old never looks complete. Every figure has a value, what is unknown, its doubts and whether it is complete, as in FIN-02. Without the private settings none is known. Without a monthly limit, or with no row from the last 7 days, what is left per day is Not known. Further doubts are named in PACE.md, such as a monthly commitment that is in the month twice or not at all, a debt payment that is neither a loan nor a card payment, and work expenses that are left out.
6. PACE-6. Whole cents and whole days. All sums are made in cents. The day is the day where it runs.
7. PACE-7. Text and volume cannot hang it: 20,000 rows with 100 commitments finish inside ten seconds. It loads in Node and, after figures.js and plan.js, in a page. It reaches no network, file or clock, and does not change what it is given.

**Rollback target.** Revert the implementation commit. Nothing reads the new file yet.

## FIN-08 v2

30 December 2026. Requested by the owner on 30 December 2026: the financial run rate and daily expense tracking are the priority for Finance. Follows [FIN-02](FIN-02.md), [FIN-03](FIN-03.md) and [FIN-07](FIN-07.md). An independent review of the first implementation found figures that were wrong and had no doubt. PACE-1 to PACE-5 are said more exactly. Owner acceptance is pending.

**Outcome.** Atlas works out from the finance records what a month costs and brings in and which way that is heading, what was spent on each day, and how much is left per day until the month is over. Beside each figure it says what was missing or old. This version is the arithmetic. The cards on the Finance page follow as FIN-09, once the page file is split.

**Affected files.** finance/pace.js, finance/test_pace.js, finance/PACE.md, finance/plan.js, verify.py.

**Exclusions.** No page, route, table or change to a record. No figure of finance/figures.js or finance/plan.js changes: plan.js only lets pace.js use some of its functions. No month-by-month record with a savings rate, no loan schedule and no forecast with loans: they come after this. These rules are new, so there is no answer of the older app to compare with.

1. PACE-1. Run rate. A month here ends on the last day the records reach, at the latest yesterday, and starts the day after the same day of the month before. An end on the 28th or later that is not the last day of its month moves back to the 27th, so that every fixed day of payment, also the last day of a month, is in it once. Money out is purchases less refunds, the commitments the owner entered, and loan payments. A card payment is not in it, because the purchases are. A payment that could be for a loan or for a card is not counted and is a doubt. A payment of a loan or a transfer that came back is taken off. One charge pays one commitment. Money in is income, and a doubt says when some of it looks like a commitment's payment coming back. Example: records up to 29 December give the month 28 November to 27 December.
2. PACE-2. Heading. The run rate is compared with the average of up to three such months before it that the records cover whole. A difference of up to 5 percent or 25.00, whichever is larger, is steady. Without one whole month before it the heading is Not known, and the run rate is still given. What is doubtful in an earlier month is a doubt too, one line for each cause.
3. PACE-3. Daily spending. Each of the last 60 days has what was spent, by the same rules as the Spending card, so the days of this month add up to its total. An estimate the owner typed in has no purchase behind it and is left out, with a doubt. A commitment's charge is shown apart from everyday spending, and so is a pending purchase. A day after the newest row, or before the first, has no amount and never 0. The daily averages are of everyday spending over 7 and 30 days up to the last day the records reach, at the latest yesterday.
4. PACE-4. Left per day. The monthly limit, less the safety buffer, what was spent, pending purchases, and the commitments and bills the owner entered that are still to come this month, shared over the days left with today included. A cent is never rounded up. If nothing is left, it is 0, also on the day the limit is passed, and the amount over is given. A commitment that nothing can find in the records is kept back until its day is over, with a doubt. Example: on 21 December a limit of 1,000.00, 400.00 spent before today and a bill of 50.00 on the 28th leave 550.00, which is 50.00 a day for 11 days.
5. PACE-5. Missing or old never looks complete. Every figure has a value, what is unknown, its doubts and whether it is complete, as in FIN-02. Without the private settings none is known. Without a monthly limit, or with no row from the last 7 days, what is left per day is Not known. A card whose balance shows purchases that were never listed is a doubt of all three. Further doubts are named in PACE.md, such as a monthly commitment that is in the month twice or not at all, a debt payment that could be either, and work expenses that are left out.
6. PACE-6. Whole cents and whole days. All sums are made in cents. The day is the day where it runs.
7. PACE-7. Text and volume cannot hang it: 20,000 rows with 100 commitments finish inside ten seconds. It loads in Node and, after figures.js and plan.js, in a page. It reaches no network, file or clock, and does not change what it is given.

**Rollback target.** Revert the implementation commit. Nothing reads the new file yet.
