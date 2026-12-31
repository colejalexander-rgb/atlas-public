# Hotels and flights as spending

*Last edited 31 December 2026.*

*State: installed. Waits for the owner's own use.*

## FIN-14 v1

31 December 2026. Requested by the owner on 31 December 2026. Follows [FIN-07](FIN-07.md) for how a change is stored and undone, and [FIN-02](FIN-02.md) for what counts as spending. Owner acceptance is pending.

**Outcome.** The older app counts every hotel, airline and own travel word as work travel, so none of it is in spending. The owner can switch that off on the Finance page, and on again. Until now it came from the older app's records, which win over the private settings, and nothing in Atlas could change it.

**Affected files.** atlas/ledger_edit.py, atlas/test_ledger_edit.py, atlas/page/script/210-finance.js, atlas/smoke_ledger_edit.py, finance/figures.js, finance/test_figures.js, finance/FIGURES.md, the user guide.

**Exclusions.** No arithmetic changes. The rule itself stays as it is, and so do the travel words. No choice by trip or by date.

1. TRAVEL-1. The card Spending says which way it stands, how many payments the rule leaves out in all the records and what they come to. It also names the refunds that spending would not take off by itself, because Atlas counts such money as income or as an unclassified credit until the owner marks it. If the setting is missing it says so. One press changes it, and Undo takes it back.
2. TRAVEL-2. It holds for all records, past months too. A row, or a text, that the owner marked keeps that choice. So a real work trip can be marked as a work expense, and it stays out of spending.
3. TRAVEL-3. Stored where the older app keeps it, in its form. Every other setting comes back exactly. Undo brings back what stood there, also when nothing did. A bank sync does not undo it.
4. TRAVEL-4. Undo, a page that is out of date, a press sent twice and the owner alone: as EDIT-6 to EDIT-8 of FIN-07. It works by keyboard, at 320 to 1440 px in both themes.

**Rollback target.** Revert the implementation commit. A setting already changed stays, in the older app's form.
