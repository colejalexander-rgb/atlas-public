# Food

*Last edited 2 January 2027.*

## What it is for

Say what can be cooked from what is in the kitchen, and what to buy and where it was cheapest.

**What good looks like**

- Keeping it current takes next to no work. In your words, amounts would be "too much work to keep the data accurate".

## What works today

- Shows what you can cook from what you have, and what to buy where.
- Takes prices from a receipt you scan as text, after you have seen the rows.
- Shopping keeps your shops and one list, and what you paid where. Nothing asks a shop.

**Not proven yet:** a real receipt, and your own kitchen.

## What is next, in order

1. You try it with your kitchen and a receipt. Then wrong matches get fixed.
2. You type your first shops into Shopping.

## What you decided

| Date | Decision |
|---|---|
| 31 Dec 2026 | The kitchen is yes or no for each food. No amounts, dates or levels |
| 31 Dec 2026 | Recipes from what is on hand, and food stocks at the cheapest price |

## What bothers you

Nothing is on record about the page itself.

## Open questions

- What is wrong or missing after you have used it?
- May Atlas look up nearby shops once in OpenStreetMap?

## For whoever builds it

**Which file does what**

- `atlas/food.py` holds the routes and tables for the kitchen, recipes, receipts, prices and the shopping list.
- `atlas/food_book.py` holds the common foods and first recipes.
- `atlas/food_sums.py` does the sums: sizes, cost and which recipe comes first. It reads no database or clock.
- `atlas/shops.py` and `236-shopping.js` are Shopping ([SHOP-01](../../ai/specs/SHOP-01.md)).
- `atlas/food_receipt.py` reads receipt text into proposed rows. It stores nothing.
- `atlas/page/script/235-food.js` draws Cook, Kitchen, Shopping and Settings.
- `atlas/test_food.py` and `atlas/smoke_food.py` check it.

**What must stay true**

- Only the owner's sign-in reads or writes anything of Food.
- Atlas asks no shop, recipe site or AI for anything, and buys nothing.
- A receipt's rows are proposals. Nothing is stored until the owner has seen and saved them.
- An unknown price is never guessed. Calories and shelf days are rough.
- Every change keeps its rows as they were, so the last one can be undone.

For the technical side, see [the rules and why some services were left out](../../ai/apps/FOOD.md).
