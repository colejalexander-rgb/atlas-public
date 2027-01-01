# The day the cash runs out, on Today

*Last edited 1 January 2027.*

*State: practice. Waits for its merge and the update on the desktop.*

## FIN-17 v1

31 December 2026. Requested by the owner on 31 December 2026, as part of the plan for January 2027. Follows [FIN-03](FIN-03.md) and [FIN-04](FIN-04.md) for how long the cash lasts, [FIN-07](FIN-07.md) for how a change is stored and undone, and [ORBIT-01](ORBIT-01.md) for Today. Owner acceptance is pending.

**Outcome.** Today shows the day the cash runs out, what moved it since a week ago, and whether the date can be trusted. Until now that day stood only inside Finance, and nothing said why it had changed.

**Affected files.** finance/endday.js, finance/test_endday.js, finance/PLAN.md, atlas/ledger.py, atlas/ledger_edit.py, atlas/test_ledger_edit.py, atlas/page/script/210-finance.js, atlas/page/script/250-today.js, atlas/page/style/130-today.css, atlas/smoke_endday.py, atlas/smoke_today.py, atlas/Dockerfile, the user guide.

**Exclusions.** No new arithmetic for the day itself: it is the one on the card How long the cash lasts, as it is, without planned cancellations. No new table. No alert and no history of the day. Loans that end count as on that card, not as on Cash with the loans. No forecast of income.

1. ENDDAY-1. The day. The card How long the cash lasts on Today shows the same day as the card in Finance, with the months until then, and the cash less cards it starts from. Where Finance says Not known, Today says so with the first reason. It leads to Finance.
2. ENDDAY-2. What moved it. The day is worked out again as Atlas would have had it a week ago: from the cash less cards kept on the newest day that is at least 7 and at most 14 days old, the rows up to that day, and the settings as they stood at its end. Then one thing after the other is set to today's: the balance, the monthly income, the bills and loans entered, and the everyday spending. Each that moves the day is named with its amounts and the days sooner or later. Together they are the whole difference. A day more than 24 months away is named as that, without a number of days.
3. ENDDAY-3. The balance is compared with what was planned for today, so a week that went as planned moves nothing. When the owner typed a balance or changed an account in that time, it says that this part can be a correction. When income is entered, it says that income counts evenly by day, so a payday moves the day too.
4. ENDDAY-4. Without a balance kept on such a day, or without what the calculation needs, it says that what moved the day is not known. It never shows a change as zero for that reason.
5. ENDDAY-5. Trust. Today says first that the date cannot be trusted, and why, when no monthly income is entered or it cannot be read, when income is entered but none came in for 35 days, when a bill or loan entered cannot be read, or when the owner has not said in the last 31 days that income and fixed costs are right. Other things that could make it wrong are counted, and Finance lists them.
6. ENDDAY-6. On the card in Finance one press says that the monthly income and the commitments are right as they stand. The day of that press is stored with them, in the settings of the cash calculation. Changing the stored income or a commitment clears the confirmation as part of the same change. Undo restores the terms and the prior confirmation together. A no-op leaves it in place. Confirmation can be undone. A page that is out of date, a press sent twice and the owner alone: as EDIT-6 to EDIT-8 of FIN-07.
7. ENDDAY-7. The settings of a week ago come from the changes Atlas keeps for undo, taken back on the page on a copy. Atlas gives them to the owner only, and only the settings. Nothing is stored by looking.
8. ENDDAY-8. It works by keyboard, at 320 to 1440 px in both themes. With 5,000 rows Today stays usable while it is worked out.

**Rollback target.** Revert the implementation commit. The stored day stays in the settings, and nothing else reads it.

## FIN-17 v2

1 January 2027. Before the merge an independent reader tried version 1 on made-up records. A rent that was booked a day or two late or early moved the day by a month, and Today blamed the balance. So did a bank that had stopped answering, and a new account read as money saved. Outcome, exclusions, data and rollback target are those of version 1.

**Affected files.** As version 1, without atlas/ledger.py and atlas/smoke_today.py, and with .dockerignore, atlas/page/libraries.json and process/check.py, and finance/figures.js, which hands out one test it already had.

1. ENDDAY-1. As version 1.
2. ENDDAY-2. As version 1, with two more parts that can move the day. Before the balance: payments that came earlier or later than planned, by name. At the end: a bill that comes every few months without a next date, which counts from the current month on. The end of the earlier day is that of the place where the owner is, also in the week the clocks change.
3. ENDDAY-3. As version 1. The balance is compared after those payments were put right. When more than $25.00 of the change in cash since then is not in the payments Atlas knows, it says how much, because an account may be new or gone, or payments may be missing. A row can reach Atlas up to 3 days after its date, and that alone is not called unknown. A payment whose row came after the earlier day is called booked after its day. The planned balance goes on below zero when the cash was to run out within the week.
4. ENDDAY-4. As version 1. When a bank balance is more than 3 days old, or 35 for a card that reports once a month, what moved the day is not known either.
5. ENDDAY-5. As version 1. Today also says that the date cannot be trusted when the income that came in during 35 days is less than half of a month's income as entered, when the pay is entered as ended but still counted, when a counted bank balance that is not zero is as old as in ENDDAY-4, and when a bill or loan is due and not booked yet, or was paid before its day, if that alone is worth 7 days or more. It says whether the date should then be sooner or later.
6. ENDDAY-6. As version 1.
7. ENDDAY-7. As version 1.
8. ENDDAY-8. As version 1.

**Known limits.** The day itself stays the one in Finance, so around a late payment it is off until the payment is seen, and says so. Only a bill with a text to find it by, which was seen before, can be found late or early. One paid more than 10 days before its day counts as the one before. Part of a payment counts as the payment. Between two bills with the same text a payment goes to the one not paid yet, then to the one of its amount, then to the nearest day. Cash that changed for an unknown reason goes unmentioned when it is within $25.00 of what late rows would explain. On the day a row arrives, a payment can still be called not booked until the balance has it.
