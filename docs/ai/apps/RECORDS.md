# Finance records, bank and changes

*Last edited 2 January 2027.*

Atlas keeps the finance records, takes new ones from the bank and lets the owner correct them. atlas/ledger.py, ledger_edit.py and the bank*.py files do this. The figures worked out from them are in [FIGURES.md](FIGURES.md).

## For every change

- Only the owner's sign-in reads or writes. Another sign-in sees the made-up page, marked as such. Signing out removes everything.
- No amount, name, description, account or transaction ID reaches a log, the audit, the address bar or the browser's storage. Audit and commands show counts. A backup keeps the records, and Finance can be brought back alone.
- Never pay or move money.
- Amounts are whole cents. In Atlas positive is money in, and in the older app's form it is money out. Only ledger_shape.py turns the sign, once each way. An amount that is not whole cents is refused, never rounded. Balances keep the bank's sign.
- Nothing is dropped in silence. IDs, order, edits and fields Atlas has no column for come back as they were.

## A copy from the older app

The import stops whole at the first bad record and names its section and place, never its content. It opens only the six record files. Anything that looks like a password, token, key, cookie or a sign-in in an address stops it, at any depth, without being shown. Ordinary words such as key or PIN in a description do not. The same copy again adds nothing. A different one needs the word to replace, and is still refused if it leaves out a file or empties accounts or transactions. It is also refused after a bank sync, or while a change of the owner stands. Every record is read back and compared. The check against the older app's own calculations never runs in hosted checks, because that file is private (ATLAS_OLDER_ANALYSIS in test_ledger.py).

## The bank (SimpleFIN Bridge, read only)

- Nothing is asked before the owner pastes a setup token. The access address is a password: it is only in bank.json beside the database, never in the database, an answer, a log or a backup. After a restore the owner connects again. Disconnect deletes it and keeps the records.
- Only https to bridge.simplefin.org and beta-bridge.simplefin.org. No redirect while the token is exchanged. Later, a "not ready" redirect is followed only to those hosts' accounts path, with Atlas's own sign-in and its own dates, at most 4 more times and 8 minutes. A redirect is shown without its query or anything that could be secret.
- Every 6 hours, by hand at most once in 5 minutes, 20 questions a day.
- A failed or damaged answer changes no record. The page says so, with the time of the last good sync.
- A purchase keeps its ID. A pending row goes only when the bank answered without an error for its account. A posted bank row of the last 44 days goes when its account answered without an error and no longer gives it. Older ones stay. Nothing goes if the answer is empty, or if over half of 10 or more rows would. An account left out stays, marked missing. The owner's edits and imported history stay.
- The first answer has to join on to the older records. If known accounts or rows come back under new numbers, nothing is stored.

### No missing weeks

- Atlas keeps for each account the last day the bank answered for it in full. A sync asks for 44 days. An account that answers after a longer break causes one more request, at most 89 days back and one in 24 hours. Closed or silent accounts cause none.
- The longer look never makes things worse: if it fails or gives less, the first answer is stored and the page says what may be missing.
- It counts nothing twice. An older new row that matches an imported one of the same amount within 10 days (3 for a renumbered bank row) is not added, and the card lists it for 30 days.
- Days that may be missing are named by account. One connection's problem does not affect another. A clock that ran ahead does not block syncing.
- Not noticed: a stuck bank that keeps sending old rows without a problem. A real second purchase of the same amount can be left out, and the list shows it.

## Changes by the owner

- Every change is stored in the older app's form, so the arithmetic and the export read it unchanged. A bank sync never undoes one. A pending row that gets a new ID on posting loses its change.
- Every change can be undone, newest first. A page that is out of date saves nothing, and a press sent twice counts once.
- Bank rows' amounts, dates and names cannot be edited. A transaction's category or kind can, also as a rule for rows that hold a text.
- A typed balance is only for a cash account or card that came from statements, never one the bank feeds, and for the retirement balance. Its day is not in the future. A card takes what is owed, never below 0. Undo leaves a bank-fed account as the bank has it.
- A loan needs a name, balance, its day and a rate from 0 to 100. Payment and due day may be empty. At most 100. Its text shows which payments it would take, and a short or everyday word is refused.
- An empty field is "not entered", never 0. A typed 0 stays 0, but a loan's monthly payment of 0 means not entered. A stored amount that cannot be read shows as an empty box.
- The work travel switch holds for all records, and a row the owner marked keeps that choice.
- "Income and fixed costs are right" is dated. Changing income or a commitment clears it in the same change, and undo restores both.

## On the page

- The first line says when the copy was made, when the bank was last heard and the newest transaction. A month after the last record is Not known, not $0.00. The page never calls a figure up to date.
- One reading and one plan serve every card and Today while records, settings and day are the same, ten minutes at most, never past sign-out. Daily review to Daily spending is drawn first, the rest after; a redraw draws all at once.
- A value stands with its doubts and the age of the records. A figure that is Not known says why and how to make it known. A mistake in one card takes nothing else off the page.
