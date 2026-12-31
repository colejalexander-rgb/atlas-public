# Subscriptions and price rises on the Finance page

*Last edited 31 December 2026.*

*State: installed. Waits for the owner's own use.*

## SUBS-02 v1

31 December 2026. Requested by the owner on 30 December 2026. Follows [SUBS-01](SUBS-01.md), whose figures it shows, and [FIN-09](FIN-09.md). Owner acceptance is pending.

**Outcome.** The owner sees on the Finance page what the charges that come again and again cost, which of them went up and which are worth a look because they are easy to have forgotten.

**Affected files.** atlas/page/script/217-subscriptions.js, atlas/page/script/210-finance.js, atlas/page/libraries.json, atlas/Dockerfile, .dockerignore, atlas/smoke_subscriptions.py, verify.py.

**Exclusions.** No new arithmetic, route, table or scope. No alert, nothing on the Today page, and nothing is cancelled with a company. The bills and the runway stay as they are.

1. SUBSVIEW-1. One card, "Subscriptions and repeating charges". Large stands what they cost a month, below it how many there are and what they cost a year, with subscriptions and bills apart.
2. SUBSVIEW-2. What went up is listed with the old and the new price, the day and what it adds a year. What is worth a look is listed with each reason, and the card says that Atlas cannot see whether something is used. Neither list is hidden when it is empty: it says that nothing was found.
3. SUBSVIEW-3. On demand all charges with price, pace, next day and what the owner entered, and those that stopped in the last year. A charge seen only twice says that it is a guess. One that changes has its lowest and highest amount.
4. SUBSVIEW-4. "Not a repeating charge" leaves one out by the change that Finance has for bills, with its undo, and the card says where to bring it back.
5. SUBSVIEW-5. The figure stands with why it is not known or what could make it wrong, how to make it known, and the age of the records. On records older than the other Finance cards allow it is Not known. A mistake in this part takes nothing else off the page.
6. SUBSVIEW-6. At 320, 390, 768 and 1440 pixels, in both themes, nothing scrolls sideways, every control is at least 44 pixels high and everything works with the keyboard.
7. SUBSVIEW-7. Only the owner's sign-in gets the card. Names from the bank are shown as text. Nothing is kept in the browser or sent but the change of SUBSVIEW-4.

**Rollback target.** Revert the implementation commit. No record, setting or stored shape changes.
