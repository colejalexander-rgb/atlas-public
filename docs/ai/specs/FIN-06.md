# Live bank data

*Last edited 31 December 2026.*

*State: installed.*

## FIN-06 v1

30 December 2026. Requested by the owner on 30 December 2026: get Atlas on live data as soon as possible. Follows [FIN-01](FIN-01.md) and [FIN-05](FIN-05.md).

**Outcome.** The owner connects Atlas once to SimpleFIN Bridge, the read-only service the older finance app uses. From then on the Finance page has current accounts and transactions, by itself and with a Sync button.

**Affected files.** atlas/bank.py, atlas/bank_merge.py, atlas/ledger.py, atlas/app.py, atlas/index.html, their tests, atlas/smoke_bank.py, verify.py.

**Exclusions.** No payment and no other bank service. No editing of records. The older app is not touched, and its saved bank access is not read.

1. BANK-1. Connect. The owner pastes a one-time setup token on the Finance page. Atlas exchanges it for the access address and starts the first sync. Until then Atlas asks nothing outside. Only the owner's sign-in can connect, sync or disconnect.
2. BANK-2. The access address stays private. It is in a file of its own beside the database, as the ChatGPT sign-in is. It is in no answer, log, audit entry, database or recovery copy. A program that copies the whole disk copies it too. After a restore the owner connects again. Disconnect deletes it and keeps the records.
3. BANK-3. Fixed hosts. Atlas talks https to bridge.simplefin.org and beta-bridge.simplefin.org only, follows no redirect, and limits time and size.
4. BANK-4. The same merge as the older app, over the records Atlas holds. A purchase keeps its ID, so nothing appears twice. A pending row that is gone goes away only when the bank answered without an error for that account. An account the bank left out stays, marked as missing. The owner's edits, categories, rules, bills and imported history stay. Amounts follow LEDGER-1. The first answer has to join on to the records from the older app: if accounts or rows Atlas already holds come back under new numbers, nothing is stored and the page says so.
5. BANK-5. All or nothing. A failed or damaged answer changes no record and is told on the page in plain words, with the time of the last good sync. Old numbers never look new.
6. BANK-6. How often. Atlas syncs every 6 hours while connected, and when the owner presses Sync, at most once in 5 minutes and 20 times in a day. One sync runs at a time.
7. BANK-7. After a sync a copy from the older app no longer replaces the records, because it would undo what the bank gave.

**Rollback target.** Disconnect, then revert the implementation commit. The records stay.
