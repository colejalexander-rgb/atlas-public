# No missing weeks from a bank

*Last edited 31 December 2026.*

## FIN-09 v1

Replaced by version 2 below after a review of its code.

31 December 2026. A review of the bank feed found three faults and reproduced them with made-up records. Atlas works out how far back to ask from the newest row of any account, so while one bank works, the weeks another bank missed are never asked for and the sync reads as good. A sign-in problem at one bank keeps finished pending purchases of every other bank. After the computer's clock ran ahead, syncing waits until real time catches up. Corrects [FIN-06](FIN-06.md).

**Outcome.** When a bank answers again after a break, its missing weeks come in by themselves, as far back as SimpleFIN allows. Where that is not far enough, the page says which account and which days.

**Starting point.** Code: d6a4fd0.

**Affected files.** atlas/bank.py, atlas/bank_reads.py (new), atlas/bank_merge.py, atlas/ledger.py, atlas/recovery.py, their tests, atlas/smoke_bank.py, the user guide.

**Exclusions.** No change to amounts, signs, balances or any money formula. No change to the page's code or to what the owner's sign-in may do. A bank that is stuck but still sends its old rows, without reporting a problem, cannot be told from a quiet account. A pending row older than what was asked for stays, as before. No recheck of weeks lost before this change beyond the one longer look in GAP-3.

1. GAP-1. A day for each account. Atlas keeps, for each account it stores, the last day on which the bank answered for it in full. An account does not count as answered when it is left out of the answer, comes with a problem of its own or of its connection, or comes without any row although Atlas holds some from the days asked for. For an account that has no day yet, only the last 44 days decide that. A problem without a connection counts for all. An account without new purchases counts as answered. One that the owner left out, or whose type Atlas does not know, gets no new day.
2. GAP-2. The missing weeks. A sync asks for 44 days, and the first one ever for 89. If an account that now answers was last read too long ago for that to join on with a week to spare, or never, the same sync asks a second time, from that day, at most 89 days back. An account that does not answer causes no longer request, so a dead, closed or left-out one costs nothing. There is at most one second request in 24 hours.
3. GAP-3. After the update. A database without these days works at once. Its first sync takes the usual 44 days and one second request for 89. Accounts copied from the older app that the bank never gave cause no request and no warning.
4. GAP-4. Never worse than before. If the second request fails, or its answer is refused, the first answer is stored, the page says what may be missing and why, and Atlas tries again a day later. A disconnect between the two stops the second.
5. GAP-5. Said in plain words. When a break was longer than Atlas can ask for, the page names the account and the days that may be missing, for 30 days. While an account has not answered for more than 89 days, the page says so, unless its bank answers for its other accounts and no longer lists it, as after closing it. Leaving the account out ends the warning.
6. GAP-6. A longer look deletes no history. Only a pending row can go away when it is older than 44 days. A posted one stays, even if the bank no longer gives it.
7. GAP-7. Each bank by itself. A problem at one connection no longer keeps finished pending rows at another. A problem that names no connection, or an account that names none, is treated as before.
8. GAP-8. The clock. Times of earlier syncs later than one minute from now do not count, for the pause, the 20 in a day, the timer and the second request. A day of GAP-1 in the future counts as today.
9. GAP-9. Kept safe. The days are in the database beside the records and change only together with them. A backup, a full restore and bringing back Finance alone carry them. An older copy without them works. Disconnect keeps them with the records. No account name or ID of them reaches a log or the audit.

**Rollback target.** Revert the implementation commit. The added column can stay unused.

## FIN-09 v2

Replaced by version 3 below after a second review.

31 December 2026. A review of the bank feed found three faults and reproduced them with made-up records. Atlas works out how far back to ask from the newest row of any account, so while one bank works, the weeks another bank missed are never asked for and the sync reads as good. A sign-in problem at one bank keeps finished pending purchases of every other bank. After the computer's clock ran ahead, syncing waits until real time catches up. Corrects [FIN-06](FIN-06.md).

Changed from version 1 after an independent review of its code: a longer look must not add a purchase that Atlas already holds under another number (GAP-6), a first connection over held history starts with 44 days (GAP-2), a second answer that gives less than the first is not used (GAP-4), a shortened answer is told from a full one and a dropped hold does not make a quiet card look unread (GAP-1), and a new connection does not reset the 24 hours (GAP-2).

**Outcome.** When a bank answers again after a break, its missing weeks come in by themselves, as far back as SimpleFIN allows. Where that is not far enough, the page says which account and which days.

**Starting point.** Code: d6a4fd0.

**Affected files.** atlas/bank.py, atlas/bank_reads.py (new), atlas/bank_merge.py, atlas/ledger.py, atlas/recovery.py, their tests, atlas/smoke_bank.py, the user guide.

**Exclusions.** No change to amounts, signs, balances or any money formula. No change to the page's code or to what the owner's sign-in may do. A bank that is stuck but still sends its old rows, without reporting a problem, cannot be told from a quiet account. A pending row older than what was asked for stays, as before. No recheck of weeks lost before this change beyond the one longer look in GAP-3.

1. GAP-1. A day for each account. Atlas keeps, for each account it stores, the last day on which the bank answered for it in full. An account does not count as answered when it is left out of the answer, comes with a problem of its own or of its connection, or comes without any row although Atlas holds posted ones from the days asked for. For an account that has no day yet, only the last 44 days decide that. A problem without a connection counts for all. If only the longer request brings one, the answer counts as far back as its oldest row, because the bank may have shortened it. An account without new purchases counts as answered. One that the owner left out, or whose type Atlas does not know, gets no new day.
2. GAP-2. The missing weeks. A sync asks for 44 days. The first one ever asks for 89 if Atlas holds no bank rows and no imported history. If an account that now answers was last read too long ago for that to join on with a week to spare, or never, the same sync asks a second time, from that day, at most 89 days back. An account that does not answer causes no longer request, so a dead, closed or left-out one costs nothing. There is at most one second request in 24 hours, also after disconnecting and connecting again.
3. GAP-3. After the update. A database without these days works at once. Its first sync takes the usual 44 days and one second request for 89. Accounts copied from the older app that the bank never gave cause no request and no warning.
4. GAP-4. Never worse than before. If the second request fails, its answer is refused, or it lacks an account or a posted row that the first one gave in full, the first answer is stored, the page says what may be missing and why, and Atlas tries again a day later. A disconnect between the two stops the second.
5. GAP-5. Said in plain words. When a break was longer than Atlas can ask for, the page names the account and the days that may be missing, for 30 days. While an account has not answered for more than 89 days, the page says so, unless its bank answers for its other accounts and no longer lists it, as after closing it. Leaving the account out ends the warning.
6. GAP-6. A longer look counts nothing twice and deletes no history. A new posted row older than 44 days is not added if the account already holds a posted row of the same amount within 3 days that the bank did not name, such as an imported one or one whose number the bank changed. Each held row stands for one new row, so of two equal purchases the second still comes in. The page says how many were not added. For newer rows the check of FIN-06 stays. Only a pending row can go away when it is older than 44 days. A posted one stays, even if the bank no longer gives it. A posted row from before the first moment asked for is never taken as gone, whatever the owner's time zone.
7. GAP-7. Each bank by itself. A problem at one connection no longer keeps finished pending rows at another. A problem that names no connection, or an account that names none, is treated as before.
8. GAP-8. The clock. Times of earlier syncs later than one minute from now do not count, for the pause, the 20 in a day, the timer and the second request. A day of GAP-1 in the future counts as today.
9. GAP-9. Kept safe. The days are in the database beside the records and change only together with them. A backup, a full restore and bringing back Finance alone carry them. An older copy without them works. Disconnect keeps them with the records. No account name or ID of them reaches a log or the audit.

**Rollback target.** Revert the implementation commit. The added column can stay unused.

## FIN-09 v3

31 December 2026. A review of the bank feed found three faults and reproduced them with made-up records. Atlas works out how far back to ask from the newest row of any account, so while one bank works, the weeks another bank missed are never asked for and the sync reads as good. A sign-in problem at one bank keeps finished pending purchases of every other bank. After the computer's clock ran ahead, syncing waits until real time catches up. Corrects [FIN-06](FIN-06.md).

Changed from version 2 after a second independent review: nothing the bank sends is left out without a list the owner can check, a purchase from after the last day of an export is never taken for one in it, and history in a statement account of its own is pointed out (GAP-6).

**Outcome.** When a bank answers again after a break, its missing weeks come in by themselves, as far back as SimpleFIN allows. Where that is not far enough, the page says which account and which days.

**Starting point.** Code: d6a4fd0.

**Affected files.** atlas/bank.py, atlas/bank_reads.py (new), atlas/bank_merge.py, atlas/ledger.py, atlas/recovery.py, their tests, atlas/page/script/220-bank.js, atlas/smoke_bank.py, the user guide.

**Exclusions.** No change to amounts, signs, balances or any money formula. The page gains one list (GAP-6). No change to what the owner's sign-in may do. A bank that is stuck but still sends its old rows, without reporting a problem, cannot be told from a quiet account. A pending row older than what was asked for stays, as before, and so does one when the longer answer comes with a notice about its length. Such an old hold can stand beside its posted purchase. No recheck of weeks lost before this change beyond the one longer look in GAP-3.

1. GAP-1. A day for each account. Atlas keeps, for each account it stores, the last day on which the bank answered for it in full. An account does not count as answered when it is left out of the answer, comes with a problem of its own or of its connection, or comes without any row although Atlas holds posted ones from the days asked for. For an account that has no day yet, only the last 44 days decide that. A problem without a connection counts for all. If only the longer request brings one, the answer counts as far back as its oldest row, because the bank may have shortened it. An account without new purchases counts as answered. One that the owner left out, or whose type Atlas does not know, gets no new day.
2. GAP-2. The missing weeks. A sync asks for 44 days. The first one ever asks for 89 if Atlas holds no bank rows and no imported history. If an account that now answers was last read too long ago for that to join on with a week to spare, or never, the same sync asks a second time, from that day, at most 89 days back. An account that does not answer causes no longer request, so a dead, closed or left-out one costs nothing. There is at most one second request in 24 hours, also after disconnecting and connecting again.
3. GAP-3. After the update. A database without these days works at once. Its first sync takes the usual 44 days and one second request for 89. Accounts copied from the older app that the bank never gave cause no request and no warning.
4. GAP-4. Never worse than before. If the second request fails, its answer is refused, or it lacks an account or a posted row that the first one gave in full, the first answer is stored, the page says what may be missing and why, and Atlas tries again a day later. A disconnect between the two stops the second.
5. GAP-5. Said in plain words. When a break was longer than Atlas can ask for, the page names the account and the days that may be missing, for 30 days. While an account has not answered for more than 89 days, the page says so, unless its bank answers for its other accounts and no longer lists it, as after closing it. Leaving the account out ends the warning.
6. GAP-6. A longer look counts nothing twice and deletes no history. A new posted row older than 44 days is not added if the account already holds a posted row of the same amount within 3 days that the bank did not name: an imported one, or one whose number the bank changed. Each held row stands for one new row. An export can be off by the same number of days throughout, which has to show in at least two rows. A row from before the first or after the last day of the export, counted with that difference, is always added. What is not added is listed on the bank card for 30 days, by account, with the amount, its day and the day of the row it was taken for. Bank messages do not push the list away. If rows that were added also stand in an account of its own that only statements bring, the page says so for 30 days and removes nothing. For newer rows the check of FIN-06 stays. Only a pending row can go away when it is older than 44 days. A posted one stays, even if the bank no longer gives it. A posted row from before the first moment asked for is never taken as gone, whatever the owner's time zone.
7. GAP-7. Each bank by itself. A problem at one connection no longer keeps finished pending rows at another. A problem that names no connection, or an account that names none, is treated as before.
8. GAP-8. The clock. Times of earlier syncs later than one minute from now do not count, for the pause, the 20 in a day, the timer and the second request. A day of GAP-1 in the future counts as today.
9. GAP-9. Kept safe. The days are in the database beside the records and change only together with them. A backup, a full restore and bringing back Finance alone carry them. An older copy without them works. Disconnect keeps them with the records. No account name or ID of them reaches a log or the audit.

**Rollback target.** Revert the implementation commit. The added column can stay unused.
