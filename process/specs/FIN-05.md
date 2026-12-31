# The Finance screen

*Last edited 31 December 2026.*

*State: installed. Waits for the owner's word on closing an old account.*

## FIN-05 v1

30 December 2026. Part of CONTINUITY-01, for the finance package of the roadmap. The owner asked on 30 December 2026 to see their own records in Atlas, even if they are old. Owner acceptance is pending. FIN-03, bills, budget and runway, is paused for this.

**Outcome.** Under Apps > Finance the owner sees what they own and owe, this month's and last month's spending, what needs attention and their transactions, from the records brought over from the older app. The page always says how old they are.

**Starting point.** Code: c78fa27a4e64. FIN-01 keeps the records, FIN-02 works out the figures. The page shows made-up entries only.

**Affected files.** atlas/index.html, atlas/app.py, atlas/ledger.py, atlas/ledger_settings.py, atlas/recovery.py, atlas/Dockerfile, .dockerignore, finance/figures.js, finance/FIGURES.md, verify.py, and the tests beside them.

**Exclusions.** Read only. No editing, no connection to a bank, no automatic update, no bills, budget, runway or work trips. No new sign-in or scope. The older app is not touched.

1. FINVIEW-1. The page shows net worth, every account and card with its balance and the date of it, spending by category for this month and last month, the attention list, and the transactions, newest first, with a search and a month filter. The figures are those of finance/figures.js. Last month is worked out by the same rules as this month.
2. FINVIEW-2. The first line says this is a copy that does not update by itself, when it was brought into Atlas, when the older app last heard from the bank and the date of the newest transaction. A month after the last record is Not known, not $0.00. Example: with records up to 20 December, January shows Not known on 5 January.
3. FINVIEW-3. A figure that cannot be known says Not known and what is missing. A figure with doubts says so beside it and lists them. The page never calls a figure up to date.
4. FINVIEW-4. The private settings figures.js needs are kept in atlas.db, set by atlas/ledger_settings.py from a private file, and read by the owner's sign-in only. They are never in Git, and only their number is printed or logged. Without them the accounts and the transactions still show. Settings that figures.js refuses are not used, and the page says why.
5. FINVIEW-5. Only the owner's sign-in reads the records. Another sign-in sees the made-up page, marked as such. Signing out removes everything from the page. No amount or name reaches the address bar, the browser's storage, a log or the audit list.
6. FINVIEW-6. figures.js runs inside the page's one script, named by its hash. The page's security policy is unchanged.
7. FINVIEW-7. With 5,000 transactions the page is ready within three seconds on a phone four times slower than the test computer. At 320, 390, 768 and 1440 pixels in both themes nothing scrolls sideways, and every control has a label and is at least 44 pixels high.

**Rollback target.** Revert the implementation commit. The records stay in Atlas.
