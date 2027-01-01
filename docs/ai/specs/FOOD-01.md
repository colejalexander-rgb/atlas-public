# The Food app

*Last edited 1 January 2027.*

*State: off. Waits for the owner's press of the update, then their own kitchen.*

## FOOD-01 v1

1 January 2027. Requested by the owner on 31 December 2026: "new app idea. food shopping/cooking. two interconnected goals", one, "give me recipes to use the ingredients on hand", two, "help me maintain food stocks at the cheapest price possible", and then "just make a plan and build it all". Owner acceptance is pending.

**Outcome.** The owner opens Food, sees what they can cook from what is there, and what to buy and where it was cheapest. Keeping the list of the kitchen true takes almost no work, because that is where such apps are given up.

**Starting point.** Code: 59a7d0c4ccb1. Atlas has a topic named Recipes for agents and no app behind it.

**Affected files.** New atlas/food.py (records and routes), atlas/food_book.py (common foods and the first recipes), atlas/food_receipt.py (reads the text of a receipt), atlas/food_sums.py (amounts, prices and order), atlas/page/script/235-food.js, atlas/page/style/095-food.css and their tests. The name is added in atlas/app.py, atlas/sections.py, atlas/crew.py, atlas/recovery.py, the parts of the page that list the apps, the checks that name them, the guides and ARCHITECTURE.md.

**Reuse.** [Grocy](https://github.com/grocy/grocy) (MIT) keeps exact amounts of everything and is a service of its own in PHP. [Mealie](https://github.com/mealie-recipes/mealie) and [Tandoor](https://github.com/TandoorRecipes/recipes) (both AGPL) are recipe managers, also services of their own. Each would be a second sign-in, a second backup and more upkeep, and none works from a yes or no kitchen and receipts. So nothing is taken from them. The recipes are written for Atlas.

**Prices of shops.** Kroger's public service was looked at, because it gives prices by store. Its [rules of use](https://developer.kroger.com/documentation/public/getting-started/acceptable-use), read on 1 January 2027, forbid comparing prices among retailers and storing data from searches, and its [terms](https://developer.kroger.com/terms) forbid keeping copies. That is exactly what goal two needs, so it is not used. No other shop with a permitted service was found. Prices come from the owner's receipts and from shelves they look at.

**Receipts.** An iPhone reads printed text into any text box by itself (Scan Text). The picture stays on the phone and Atlas gets only text, so no AI reads a receipt and nothing goes to a provider.

**Exclusions.** Nothing is bought or ordered. No request to the outside, no AI, key or timer. No stock-taking, no expiry dates, no diet or health advice, no allergy check. No alert on the phone and no change to Today.

1. FOOD-1. The kitchen is a yes or no. Each food is a button, and one press says that it is there or not. Foods are grouped by where they are kept and do not move when pressed. The owner can add a food of their own.
2. FOOD-2. Nothing to keep up. No amounts, dates or levels are kept for the kitchen, and cooking asks for no press. The owner, 31 December 2026: "kitchen management should be yes/no if i have the ingredient i think, it'd be too much work to keep the data accurate in app and i can keep track of that in my brain". A receipt of the last week marks what it brought as there.
3. FOOD-3. A receipt goes in as text. Atlas finds the items, prices, sizes and weights, the day and the total, also when the names and prices come as separate columns. Nothing is stored before the owner has seen the rows and pressed Save. A line it cannot price is shown and not dropped silently, and it says when the rows do not add up to the receipt. A name the owner has matched once is matched by itself from then on. The same receipt is not counted twice by a second press, and one that looks like an earlier one is asked about.
4. FOOD-4. Recipes from what is there. First what can be cooked now, then what lacks one thing, then the rest. Within that, favorites come first, then little chopping, low cost and short time. Each shows its time, chopping, what is there, what is missing and what could stand in for it. Two switches narrow it to 15 minutes and to no chopping. The owner adds their own recipes as text, marks favorites and hides what they do not like.
5. FOOD-5. Cost and calories are honest. Cost for each serving comes from the owner's own prices. When one is unknown it says at least how much and how many are unknown, and never guesses. Where the size was assumed it says about. Calories are marked as rough. Calories for a dollar show only when every price is known.
6. FOOD-6. Missing things go on the list. One press on a recipe puts what it lacks on the shopping list.
7. FOOD-7. The shopping list makes itself: staples that are not there, and what the owner added or a recipe lacks. Got it marks a food as there without a receipt. Each line has the store where the last price was lowest, with the price and its day, and the page says how much one store for everything would cost more than two or more.
8. FOOD-8. A good price is learned. In a shop the owner types a price and a size and reads at once whether it is the lowest so far, good, usual or high, against their own prices of the last year. With fewer than three it says that it cannot tell yet. At a good price it says how many to buy, by how often the food was bought and how long such a food keeps.
9. FOOD-9. Undo. The last change can be undone with one press, and the button says what it would undo. An undo sent twice, or after a change made elsewhere, undoes nothing more.
10. FOOD-10. Private and safe. Only the owner's sign-in reads or writes it. The text of a receipt is not kept, only the saved rows. A failed save keeps what was typed, and sending again does not add it twice. A backup holds it, and it can be restored alone under the name `food`.
11. FOOD-11. Every screen. At 320, 390, 768 and 1440 pixels in both themes nothing scrolls sideways, every control has a name and is at least 44 pixels high, and the keyboard keeps its place when a list is drawn again.

**Rollback target.** Revert the implementation commits. The tables stay and are not read.
