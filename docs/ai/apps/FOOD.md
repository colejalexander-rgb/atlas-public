# Food

*Last edited 2 January 2027.*

Apps > Food says what can be cooked from what is there, and what to buy and where it was cheapest. atlas/food.py holds records and routes, food_book.py the first foods and recipes, food_receipt.py reads receipts and food_sums.py does the sums. It waits for the owner's own kitchen.

## Rules

- **The kitchen is yes or no.** No amounts, dates or levels, and cooking asks for no press. The owner: "it'd be too much work to keep the data accurate". A receipt of the last week marks what it brought as there.
- **Nothing outside.** No shop, recipe site or AI is asked, there is no key or timer, and nothing is bought or ordered. Prices come from the owner's receipts and shelves they look at. Kroger's price service was rejected on 1 January 2027 because its [rules](https://developer.kroger.com/documentation/public/getting-started/acceptable-use) forbid comparing retailers and storing searches.
- **Receipts are text**, which the phone reads off the picture. The text is not kept, only the rows the owner saves after seeing them. A line without a price is shown, never dropped silently, and rows that do not add up are said. A second press does not count a receipt twice, and one like an earlier one is asked about.
- **Cost and calories are honest.** An unknown price gives "at least", with how many are unknown. An assumed size says "about". Calories are rough. Calories for a dollar show only with every price known. A good price is judged against the owner's own prices of a year, and with fewer than three Atlas says it cannot tell.
- The last change can be undone. A second undo, or one after a change made elsewhere, does nothing more. Nor is a food's unit undone once Shopping kept a price for it. A failed save keeps what was typed and sending again adds nothing twice.
- Only the owner's sign-in reads or writes. A backup holds it, and it can be restored alone as `food`.
- No expiry dates, diet or health advice, or allergy check.

## Reuse

[Grocy](https://github.com/grocy/grocy), [Mealie](https://github.com/mealie-recipes/mealie) and [Tandoor](https://github.com/TandoorRecipes/recipes) were rejected: each is a second service with its own sign-in and backup, and none works from a yes-or-no kitchen and receipts. The recipes are written for Atlas.
