# Atlas keeps the finance records

*Last edited 31 December 2026.*

*State: installed.*

## FIN-01 v1

Replaced by version 2 below, after an independent review of the first implementation on 30 December 2026.

30 December 2026. Part of CONTINUITY-01, for the finance package of the roadmap. Requested by the owner on 30 December 2026: move the existing apps into Atlas side by side. Owner acceptance is pending.

**Outcome.** Atlas can take over the records of the separate finance app without losing or changing one, and hand them back in the exact form that app's calculations expect. This is storage and the import, behind the owner's sign-in. The calculations and the screen come later.

**Starting point.** Code: db71499. The older app is a desktop program that keeps its records in a folder of JSON files. The shapes were read from its source and from records its own code wrote on made-up input. In that app a positive transaction amount is money out. Atlas's finance package on sample data uses the opposite, positive is money in.

**Affected files.** atlas/ledger.py, atlas/ledger_shape.py, atlas/ledger_import.py, atlas/app.py, atlas/recovery.py, atlas/test_ledger.py, atlas/test_ledger_import.py, atlas/analysis_check.cjs, finance/older-records.json.

**Exclusions.** No real record is read, moved or kept in Git. The older app is not stopped, changed or replaced, and its calculation file is not copied into Atlas. No screen, no editing of records in Atlas, no bank connection, no sign-in or key carried over, no reminder email, no assistant notes. finance/finance.py stays as it is.

1. LEDGER-1. One sign rule. In Atlas a positive transaction amount is money in and a negative one is money out, in whole cents. The import turns each amount round once and the way back turns it round once. Example: the older app's "12.34" for a purchase is kept as -1234 and comes back as "12.34". Balances keep the sign the bank gave them.
2. LEDGER-2. Exact or refused. An amount that is not a whole number of cents, such as 1.005 or 0.30000000000000004, stops the import. Loans, budgets, daily totals and other sections that have no table yet are kept as written, not converted.
3. LEDGER-3. Nothing is dropped in silence. Transaction IDs stay the same to the character. Edited categories, names, notes, loan links, hidden rows, rules, categories, bills and decisions come back as they were. A field Atlas has no column for is kept beside the record. A file that is not carried is named and never opened.
4. LEDGER-4. All or nothing, and once. One bad record stops the whole import, and the message gives its section and place, never its content. The copy is only read. The same copy again adds nothing. A different copy is refused unless the import is told to replace what Atlas holds, and then the swap is one step. Afterwards every record is read back and compared.
5. LEDGER-5. No secrets. Only the six record files are opened. A field named like a password, token or key, or an address with a sign-in inside it, stops the import. The import says that sign-ins and keys were left out.
6. LEDGER-6. Only the owner. Every other sign-in is refused, for reading as well. The audit list and the command show counts, never an amount, a name, a description or a transaction ID.
7. LEDGER-7. The same answers. On made-up records the older app's own calculations give the same results from the original files and from what Atlas gives back. Example: spending by category, monthly history, bills, net worth and the runway are equal before and after.
8. LEDGER-8. A recovery copy of Atlas keeps the records.

**Rollback target.** Revert the implementation commit. The older app and its folder are untouched, so nothing has to be restored. The new tables can stay unused.

## FIN-01 v2

30 December 2026. An independent review of commit a0546268d183 found no lost or changed record and no sign error. It did find ways for a secret to get through, a misleading message after a lost answer, and that a nearly empty copy could replace a full one. LEDGER-3 to LEDGER-7 are tightened here. The rest of version 1 stands. Owner acceptance is pending.

Note of 30 December 2026, after the second look and before anything was pushed. LEDGER-4 no longer refuses a replacement that empties a smaller section, because clearing the last reimbursement or bill is ordinary use. It names them instead. LEDGER-5 says more exactly which text counts as a secret, because one refused merchant name would stop the whole import.

**Outcome.** As in version 1.

**Starting point.** Code: a0546268d183.

**Affected files.** atlas/ledger.py, atlas/ledger_shape.py, atlas/ledger_import.py, atlas/test_ledger.py, atlas/test_ledger_import.py.

**Exclusions.** As in version 1. The error text a bank connection gave and the web address of a bank are connection state, not records, and are left out. There is no way yet to force a replacement that empties the accounts or the transactions, or leaves out a file.

1. LEDGER-1. One sign rule. In Atlas a positive transaction amount is money in and a negative one is money out, in whole cents. The import turns each amount round once and the way back turns it round once. Example: the older app's "12.34" for a purchase is kept as -1234 and comes back as "12.34". Balances keep the sign the bank gave them.
2. LEDGER-2. Exact or refused. An amount that is not a whole number of cents, such as 1.005 or 0.30000000000000004, stops the import. Loans, budgets, daily totals and other sections that have no table yet are kept as written, not converted. A number too large to hold, such as 1e400, and a file nested more than 40 levels deep are refused in plain words, by the command and by Atlas.
3. LEDGER-3. Nothing is dropped in silence. Transaction IDs stay the same to the character. Edited categories, names, notes, loan links, hidden rows, rules, categories, bills and decisions come back as they were. A field Atlas has no column for is kept beside the record. The order of lists and of records in a section is kept, because the older app's rules can depend on it, and a copy in another order counts as another copy. The order of the fields inside one record means nothing. Every other file and folder in the copy is named as left out and never opened. The two connection fields are named as left out too, with how many there were.
4. LEDGER-4. All or nothing, and once. One bad record stops the whole import, and the message gives its section and place, never its content. The copy is only read. The same copy again adds nothing. A different copy is refused unless the import is told to replace what Atlas holds, and then the swap is one step. A replacement that leaves out a file, or empties the accounts or the transactions, is refused with the counts. One that empties another section is allowed, and the command names each such section with its count before and after, both before it sends the copy and once it is stored. Afterwards every record is read back and compared. If that fails, the command says "Stored, but not verified. Run it again". If the answer to the import is lost, it says that nobody knows whether the records were stored.
5. LEDGER-5. No secrets. Only the six record files are opened. At any depth, a field named like a password, token, key, cookie or session stops the import, however it is written. So does a value or a name that has the shape of a known key, a web address with a sign-in in it, or one with a token among its parameters, also when it is encoded more than once, and a piece of JSON with such a field inside a text. The message gives the place, never the value. Descriptions, names and notes may use words such as key, token, PIN, cookie and session, and signs such as & and = outside an address. A merchant name that only starts like a cloud key is not a secret. The import says that sign-ins and keys were left out.
6. LEDGER-6. Only the owner. Every other sign-in is refused, for reading as well. The audit list and the command show counts, never an amount, a name, a description or a transaction ID.
7. LEDGER-7. The same answers. On made-up records the older app's own calculations give the same results from the original files and from what Atlas gives back. Example: spending by category, monthly history, bills, net worth and the runway are equal before and after. The older calculation file is private, so this check never runs in verify.py or in the hosted checks. To run it, copy that app's analysis.js to a private folder, set ATLAS_OLDER_ANALYSIS to the copy's path and run `python -m unittest test_ledger` in the atlas folder with Node installed.
8. LEDGER-8. A recovery copy of Atlas keeps the records.

**Rollback target.** Revert the implementation commits. The older app and its folder are untouched, so nothing has to be restored. The new tables can stay unused.
