# Finance figures

*Last edited 2 January 2027.*

figures.js works out what is owed, owned and spent from the records Atlas keeps. The arithmetic is the older finance app's own, so the answers are equal to the cent. A copy in Python would have to repeat how JavaScript rounds halves and orders equal rows. It works in Node and in a page. Run `node test_figures.js` for the checks. Where the records come from and how they change is in [RECORDS.md](RECORDS.md).

`figures(records, owner, { now })` takes the answer of `GET /v1/ledger/records`, the private settings and the time. `parts.hold` reads them once for all. It gives `accounts`, `loans`, `netWorth`, `spending` (the last days, as set in the records), `month` (this calendar month), `lastMonth`, `attention`, `travel` (whether the rule for work travel is on, and what it leaves out) and `transactions`, the rows with their kind and category. The page, atlas/page/script/210-finance.js, draws them under Apps > Finance. The attention list names what it does not check yet.

Each figure has `value`, `unknown`, `doubts` and `complete`. **Never show a value without its doubts.** If something it needs is missing, `value` is null and `unknown` says what. `complete` is true only when there is no doubt. A missing setting is said, never filled in. The day comes from the time zone it runs in, so run it where the owner is.

## Rules for every finance calculation

They hold for figures.js, plan.js, pace.js, loans.js, subscriptions.js and endday.js.

- No fact about the owner is built into the code. Names of employers, banks, lenders, merchants and cards come from the private settings, which Atlas keeps and shows to nobody but the owner. Never commit them.
- Text is matched as plain text, never as a pattern somebody wrote. Long or hostile text and 20,000 rows must not hang it.
- Whole cents. The same file loads in Node and in a page, reaches no network, file or clock, and changes nothing it is given.

## Private settings

Copy owner.sample.json to apps/finance/owner.json, which Git ignores, and put in the real words. Then store them in Atlas, which keeps them for the owner's sign-in only. From the atlas folder, with the owner's sign-in in ATLAS_OWNER_TOKEN:

    python ledger_settings.py ../apps/finance/owner.json --url http://127.0.0.1:8876

The records come in the same way, from a finished copy of the older app's data folder:

    python ledger_import.py FOLDER --url http://127.0.0.1:8876

The part `plan` is for [PLAN.md](PLAN.md). A setting left out makes the figures that need it Not known. An empty list means there are none.

| Setting | Holds |
|---|---|
| profile.employerMatch | Text in the pay deposits. Empty means none |
| profile.reimbursementBelow | A deposit from the employer below this many dollars is a repayment, not pay |
| profile.autoWorkTravel | Whether every hotel and airline counts as work travel. The page can change it, and that wins over this file |
| words.payments | Text that alone means a card payment |
| words.paymentCodes | The same, and such a row can also be half of a card payment the owner confirmed as a pair. Other rows need a word such as payment or autopay for that |
| words.banks | Names that mean a debt payment when payment, autopay or epay follows within 24 characters |
| words.lenders | Names that alone mean a debt payment |
| words.loanNames | Names a statement uses for a loan. With payment or autopay right after, the row can be matched to a loan by its lender |
| words.transfers, ownAccounts | Text of transfers between the owner's accounts, and names of accounts shown with a masked number |
| words.needs | Payees that are a necessity |
| words.workTravel | Hotel chains and airlines |
| words.cardNames | Card names and statement abbreviations that are never a loan payment |
| words.monthlyCards | Cards that report once a month. Each is a list of pieces found in this order in the bank's name |
| words.cardIssuers | One name per issuer with the words that show it. The first that fits counts |
| words.categories | Merchants by category, tried in the order of CATEGORY_STEPS in figures.js |

A word matches whole words. A star at its start or end lets it run on there. Profile settings in the records come before this file.

A word needs at least 3 letters or digits, and 4 with a star. One that fits an everyday bank word, such as payment or transfer, is refused, and so is a setting with a name Atlas does not know. A misspelled name is therefore never ignored.

## When spending is in doubt

Besides pending rows, old balances and the like, spending is not complete when one of these holds.

- No posted transaction is in the period.
- The newest transaction of all accounts is more than 7 days old.
- One open account has been silent for longer than usual. Usual is its longest gap in the half year before its newest row, and at least 7 days. An account with rows on fewer than 4 days in that half year has no usual gap yet, and is only doubted after 95 days.

A new account with few rows that stops can go unnoticed for up to 95 days while another account goes on. A gap caused by lost rows counts as usual.

A retirement balance is in doubt after 100 days. A loan without a balance that can be read makes the loans and the net worth Not known.

## Open notes on the older rules

These are kept as they were, for the owner to decide.

| Rule | What it does |
|---|---|
| Interest on a loan | Is rounded to the cent at each payment in floating point. An exact half cent can go the wrong way: 16,425.00 at 6.5 percent for 27 days is 78.975, and 78.97 is used. The only such place found that moves a shown figure |
| A loan's balance | Is the balance after the last payment. Interest since then is not in it |
| A card paid too much | Counts as debt, because the sign of a card's balance is dropped. A doubt names the card |
| A card without a balance | Its available amount counts as debt. A doubt says so |
| Automatic work travel | Leaves every hotel and flight out of spending, private ones as well |
| Retirement | Is a balance the owner typed in plus a fixed amount per paycheck. Markets are not in it |
| Another currency | Is added as if it were dollars. A doubt says so |
| Accounts fed by statements | Count as old after three days, like any other. A closed one gives no doubt here, but stays on the attention list |
| Rules and choices | Only the first 250 rules and 10,000 choices are read. A doubt says so |

One answer is different on purpose. In the older app a merchant called constructor, or another word JavaScript uses itself, became a category of nonsense. Here it is an ordinary merchant.
