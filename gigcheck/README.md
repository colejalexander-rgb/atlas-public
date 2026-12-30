# GigCheck and AI-income portable lab

*Last edited 30 December 2026.*

December 27, 2026 — offline prototype, not a live integration.

Open GigCheck-Lab.html directly in a modern browser or serve it privately as a static page. No network calls, authentication, scraping, purchases, orders or external communications. Input data is only in memory; export CSV before closing or reloading. Do not use when driving. The separate sample PNG is a fictional example, not an offer, and was rendered from the same deterministic card grid. The phone generator makes its own PNG locally.

## What shipped
- Manual offer input: all miles, minutes, quoted payout, tolls, editable $0.35/mile and $25/hr before-tax targets. Minimum pay rounded UP to the cent; threshold grade uses the unrounded amount. No speculative bonus. 
- Actual shift log: settled payout, included incentive, full elapsed minutes and odometer miles, separate pre-tax rate with/without bonus, illustrative reserve on gross, spendable amount against $2,500/month (~$576.93/week). A $100 four-hour 60-mile shift at $0.35/mile yields $19.75/hr after vehicle cost and $59 after illustrative 20% gross reserve. This excludes fixed costs.
- Personalized $9 pilot card generator: zero/50%/100% unpaid return cases, user-controlled distance, waiting time and average speed. Confirm assumptions and show this while parked. Private sample only. No sales or validation occurred.
- Packing payout reconciler: mixed rates and partial payments, synthetic inputs, CSV export; only pay records, not safety.
- Experiment-Log.csv is the empty form for the four-week demand test. Fill in a copy named my-Experiment-Log.csv, which Git ignores. Ask opt-in buyers for their own assumptions only after Cole approves outreach. Track qualified exposures, paid sales and all minutes; at $9 less hypothetical $1 costs, 32 minutes/sale at $15/hr is the break-even human labor budget. No payment setup or posting.
- The blank arbitrage sheet moved to [experiments](../experiments/README.md), which works out the margin and says when to stop.
- Core JS can later be imported by a shared Gig Gateway or relocated under Atlas. Original app sources and HTML artifacts not changed; current local source/access unverified. Earlier gig tools used other per-mile costs. Those are distinct scenarios, not silently changed. Only current offer guide defaults are used here.

## Two calculators
core.js is the lab's own, with tolls and a tax reserve, for typed estimates. atlas/gig.py follows the older GigCheck app, which keeps the shift log. engine-cases.json holds made-up input and that app's answers, so a test shows that both agree. One known difference: a Spark bonus change that falls on half a cent can come out one cent apart, because the older app multiplies rounded fractions and Atlas works exactly. That figure is only shown, never kept. Neither replaces the other silently.

## Shift IDs
Each recorded shift gets a random ID, exported as `shift_id`. The importer uses it to accept a reordered export, a larger later export, and two equal shifts on one day without duplicates. A shift whose numbers changed is refused rather than guessed at. Exports without IDs still import, but only for dates nothing else covers. Shifts live in the page's memory, so a reload starts a new session: export first. The older GigCheck app keeps an ID for each shift too, and atlas/gig_import.py relies on it.

## Verification
Run `node test.js` (18 passing assertions: sample/zero/full return, tolls, rounding, validation, card grid, shift/incentive/spendable math, weekly target, partial and overpaid packing). Both scripts in generated HTML passed Node syntax validation. `node browser-test.js` attempts local Chromium smoke test, but executable path /usr/lib/chromium/chromium is missing and Playwright Chromium is not installed; browser or iPhone rendering/download behavior is NOT verified. Test requires Playwright and working Chromium. Browser test is provided for later; use only local files. Python-rendered example card is separately generated and visually checked.
 
## Next steps (owner approval required for outreach only)
1. Open HTML on iPhone, confirm mobile legibility and 6-row card save; test CSV export and compare one hand-calculated result. No real app access.
2. Inspect existing GigCheck and Gig Gateway caller/API contract, restore-test backup, then integrate the deterministic core rather than replacing applications. Add durable opt-in storage after confirming schema and backup. Connect finance by explicit export/import; prevent overlapping or duplicate shifts.
3. Run one four-hour validation week with 10 qualified exposures via permitted communities; do not treat views as buyers. Three paid buyers out of 20 merits repeat test; zero means pause. Keep no new costs and no paid API. Keep pricing, outreach, publication, refunds and payments owner-controlled.
4. Test packer payout interest before selling a $15 spreadsheet. No outreach or purchase occurred.

**Decision to check while parked.** Include pickup, delivery and the likely unpaid return. Count waiting and repositioning in total minutes. Compare two offers on the same assumptions. For $24 over 20 total miles at a sample $0.30 per mile, $18 remains before tax. Over 45 minutes that is $24 per hour. Compare the estimate with the finished shift before changing a cost assumption. Keep entry manual.
