# Shops, one shopping list and prices paid

*Last edited 2 January 2027.*

*State: development. Waits for its merge and the owner's first shops.*

## SHOP-01 v1

2 January 2027. Issue 222, batch L1 of issue 242, the sprint the owner queued. Large: new tables. Starts at c1557e59.

**Outcome.** Apps > Shopping keeps the owner's shops, shows one list that holds Food's, and remembers what was paid where.

**Reuse.** Food's list, price sums and receipt reader. No package.

**Exclusions.** Atlas asks no shop, and buys, orders, signs in and fills no basket. No first shops and no map lookup: both wait for the owner. Groceries show here, as issue 222 suggests.

**Data.** New tables shop_places, shop_items, shop_prices, shop_food and shop_undo. A price of a food is kept with Food's prices. No other Food value changes shape. Finance is only read.

**Way back.** Revert the merge commit. The new tables stay unused.

1. SHOP-1. A shop is online or local, with what it is good for, a link, a search link and notes. Links are https. Removing one keeps its prices.
2. SHOP-2. A Food item appears once, and ticking it ticks it in Food. A typed food name goes on Food's list.
3. SHOP-3. Find opens the shop's own search in the browser and names the host. Neither server nor page asks a shop.
4. SHOP-4. Every price says where and when. Cheapest compares like sizes of the last year only.
5. SHOP-5. Pasted text gives rows, and nothing is kept until saved.
6. SHOP-6. Spent this month sums bank entries that name the shop, without transfers and hidden ones, and changes nothing. No entries this month reads as unknown.
7. SHOP-7. Owner only. A repeated request adds nothing, undo takes back the last change, and a backup and a restore of this app alone hold it. Nothing scrolls sideways on a phone.
