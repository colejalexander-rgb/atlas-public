# The resale test on a page

*Last edited 31 December 2026.*

*State: installed. Waits for 20 real items looked up.*

## INCOME-02 v1

30 December 2026. Follows [INCOME-01](INCOME-01.md). The owner chose retail arbitrage as the first income test on 30 December 2026. Owner acceptance is pending.

**Outcome.** In a shop the owner types an item and its price, looks up what it sold for with one press, and reads at once whether it would be worth it. After 20 items Atlas says to keep going or to stop.

**Starting point.** Code: 71539da905be. The test exists as a spreadsheet of 15 columns and a command. No item has been entered.

**Affected files.** atlas/resale.py, atlas/app.py, atlas/sections.py, atlas/index.html, atlas/recovery.py, atlas/Dockerfile, verify.py, atlas/test_resale.py, atlas/smoke_resale.py, experiments/README.md, experiments/register.json.

**Exclusions.** No money, account, listing, message, automatic lookup or request to a shop or marketplace. No change to the rules, fees or limits of INCOME-01, no live stage and no button to buy. No AI.

1. RESALE-1. The same arithmetic. For the same entries the page and `python lab.py` give the same fees, amount left, answer and verdict. The page does no sums of its own.
2. RESALE-2. Few fields. With the usual costs set once, an item needs its name, condition, place, price, low sold price and number sold. Each usual cost can be changed for one item. An empty field is never taken as zero.
3. RESALE-3. The lookup is the owner's. The button opens the marketplace's sold items for the typed words in a new tab. Atlas itself sends nothing to it.
4. RESALE-4. The answer at once. Saving shows whether the item is worth it, what is left, what is left at 15 percent less, and the reason for a no. An unfinished item names what is missing and does not count.
5. RESALE-5. Fair count. The first 20 finished items count, in the order they were finished. One that was taken out still counts and says so. Lookup minutes run while the form is open and can be corrected.
6. RESALE-6. The verdict. Items done, passes, minutes and the verdict stand above the list. "Promising" always says that only the owner decides to buy.
7. RESALE-7. Private and safe. Only the owner's sign-in reads or writes it. What was typed stays on the page when saving fails, and saving again does not add it twice. A backup holds it.
8. RESALE-8. Sizes. At 320, 390, 768 and 1440 pixels in both themes nothing scrolls sideways, and every control has a label and is at least 44 pixels high.

**Rollback target.** Revert the implementation commit. The two tables stay and are not read.
