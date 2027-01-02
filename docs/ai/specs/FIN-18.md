# Finance asks its two questions

*Last edited 2 January 2027.*

*State: planned. Waits for its merge and the owner's answers.*

## FIN-18 v1

Issue 235, items 1 to 8 of its list, queued by the owner as batch M1 of issue 242.

**Outcome.** When Atlas does not know which cards leave purchases out, or which repeating charges are not bills, the card How long the cash lasts asks in plain words and one press saves the answer. Undo takes it back, and Finance > Settings changes it later. No Finance card shows an internal setting name, a script or a file.

**Starting point.** Code: main at be29522.

**Rules**

- The answer is stored in the private settings as `plan.unlistedCards` or `plan.neverBills`. Only that list changes, and every other setting stays. Atlas never chooses an answer.
- A card is stored as its bank's name, so cards of one bank answer together, and the page says so. A charge is stored as the merchant's name as Atlas matches it. A name that the settings cannot hold is listed with the reason and cannot be ticked.
- A word already stored that fits none of the choices shown stays unless the owner unticks it.
- The owner's sign-in alone saves. A save goes through the same change and undo as every other change in Finance, is refused when records or settings changed since the page read them, and counts once when repeated.
- Settings stored again with `atlas/ledger_settings.py` replace the answers, and an undo cannot bring an old answer back over them.
- An answer does not stop another import of the records, as it changes none of them.
- How the figures are worked out is unchanged.

**Left out.** Items 9 to 15 of the issue, and a page for the `words` and `profile` lists.

**Affected files.** atlas/ledger.py, atlas/ledger_edit.py, apps/finance/figures.js, plan.js and subscriptions.js (words only, and a check whether a name can be stored), atlas/page/script/205, 210 to 218 and 250, their tests and the pages about Finance.

**Dependencies.** None added.

**Way back.** Undo each answer, then revert the merge commit. No table changes. An answer left in the settings is read by the older page as before.

1. ASK-1. With made-up records and no `plan` part, the card asks both questions. One press on each "none" answer gives a date, and Undo brings the question back. Test: atlas/smoke_ledger_edit.py.
2. ASK-2. A chosen card or charge is stored, and the other settings read back unchanged. Settings changes it. Test: atlas/test_ledger_edit.py and atlas/smoke_ledger_edit.py.
3. ASK-3. A stale page, a repeated request, another sign-in, a secret and an import or a new settings file in between behave as the rules say. Test: atlas/test_ledger_edit.py.
4. ASK-4. With every setting missing, no Finance card shows `words.`, `profile.`, `plan.` or a `.py` file. Test: atlas/smoke_finance.py.
