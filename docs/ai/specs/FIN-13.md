# Adding and changing loans

*Last edited 31 December 2026.*

*State: installed. Waits for the owner's own use.*

## FIN-13 v1

31 December 2026. Requested by the owner on 30 December 2026 as part of the loans, the step that [FIN-11](FIN-11.md) left out. Follows [FIN-07](FIN-07.md) for how a change is stored and undone, and [FIN-02](FIN-02.md) for what a loan's balance means. Owner acceptance is pending.

**Outcome.** The owner adds a loan on the Finance page, corrects one, enters a new balance from a statement and removes one, and can undo it. Until now a loan could only come from the older app.

**Affected files.** atlas/ledger_edit.py, atlas/test_ledger_edit.py, atlas/page/script/210-finance.js, atlas/page/script/216-loans.js, atlas/smoke_loans.py, finance/loans.js, finance/test_loans.js, finance/LOANS.md, the user guide.

**Exclusions.** No arithmetic changes. A stored monthly payment of 0 now reads as not entered. No new field that the older app does not have. What only that app uses, such as the kind of loan, the first amount borrowed or the account it is paid from, is kept and not shown. No single payment is put to a loan by hand. No payment is made.

1. LOANEDIT-1. Fields. Name, lender, interest rate, the balance and the day it was true, the monthly payment, the due day, and the text on the bank charge. A name, a balance, its day and a rate are needed, because without them the loan is Not known. A balance may be 0. The day is a real one and not in the future. The rate goes from 0 to 100 percent with up to three decimals. The payment and the due day may stay empty, as FIN-11 can take them from the last payment. Money is whole cents.
2. LOANEDIT-2. Changing a loan leaves every field that is not shown as it was. When a new balance is typed and its day is still the old one, the day becomes today, in view, and can be changed. The form says that payments after that day come off the balance.
3. LOANEDIT-3. The text. The form says how many payments out the loan would get, by the same matching as the figures, how many of them came after the day of the balance, and whether they count as loan payments or as something else. Payments that hold the text and are not taken for this loan are named with the reasons there can be. A text that is too short is refused, and the page also refuses an everyday bank word. More texts can be given with commas between them.
4. LOANEDIT-4. Stored in the older app's own form, so the figures read it unchanged and every record comes back exactly. A bank sync does not undo it. At most 100 loans.
5. LOANEDIT-5. Undo, a page that is out of date, a press sent twice, the owner alone, and nothing of it in a log: as EDIT-6 to EDIT-8 of FIN-07.
6. LOANEDIT-6. On the page. Each loan on the Loans card has Change. Add a loan stands on the card Accounts and cards also when there is no loan yet. A loan that is Not known can be put right there, also without the private settings or when the entry cannot be read. A stored amount that cannot be read is an empty box, never 0. It works at 320, 390, 768 and 1440 px in both themes and by keyboard.

**Rollback target.** Revert the implementation commit. Loans already changed stay, in the older app's form.
