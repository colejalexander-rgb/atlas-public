# No missing weeks from a bank

*Last edited 31 December 2026.*

## FIN-09 v1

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
