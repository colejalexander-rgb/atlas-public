# GigCheck and AI-income portable lab

*Last edited 2 January 2027.*

An offline prototype for judging gig offers and testing whether people would pay for help with it. It is not a live integration. Open GigCheck-Lab.html of apps/gigcheck in a modern browser. It makes no network calls and sends nothing. Entries live only in the page's memory, so **export the CSV before closing or reloading**. Do not use it while driving. GigCheck-Lab.html is template.html with core.js put in, and `node test.js` fails if it is stale.

## What it does

- **Offer check.** All miles, minutes, payout and tolls, with editable $0.35 per mile and $25 an hour before tax. The minimum pay is rounded up to the cent, and the grade uses the unrounded figure.
- **Shift log.** Settled pay, included bonus, elapsed minutes and odometer miles give the pre-tax rate with and without bonus and an illustrative tax reserve on gross. A $100 shift of four hours and 60 miles is $19.75 an hour after vehicle cost and $59 after a 20% gross reserve, before fixed costs.
- **$9 pilot card.** A personal PNG made on the phone, for 0, 50 and 100 percent unpaid return.
- **Packing payout check.** Mixed rates and partial payments. Pay records only, not safety.

Judge an offer while parked: count pickup, delivery, the likely unpaid return, waiting and repositioning, and compare two offers on the same assumptions. For example, $24 over 20 miles at $0.30 a mile leaves $18, which over 45 minutes is $24 an hour. Compare with the finished shift before changing a cost.

## GigCheck in Atlas

Apps > GigCheck keeps the owner's offers, shifts, weekly goal and settings (atlas/gig.py). It is set aside: with practice parts off it shows only once a shift is held. Reading offers from the phone is not built.

- Only the owner's sign-in reads or writes. The audit names the action and shift ID, never an amount. Never call real records sample data, or the reverse.
- A saved shift keeps the cost rate of its day. The same request again saves one shift, the same ID with other figures is refused, and a removed shift can be put back and counts in no total.
- A setting changed elsewhere meanwhile is not overwritten. With no shifts no zero rate is shown.
- atlas/gig_import.py takes a copy of the older app's file, never the live one. One bad or conflicting row stops the whole import. Settings already changed in Atlas stay unless told to replace them.

The forecast-against-finished-shift form is [GIG-01](../specs/GIG-01.md).

## Two calculators

core.js is the lab's own, with tolls and a tax reserve. atlas/gig.py follows the older GigCheck app, which keeps the shift log, and engine-cases.json shows they agree. One known difference: a Spark bonus change on half a cent can differ by one cent. It is only shown, never kept.

## Shift IDs

Each recorded shift gets a random ID, exported as `shift_id`. The importer accepts a reordered or larger later export and two equal shifts on one day without duplicates, and refuses a shift whose numbers changed. Exports without IDs import only for dates nothing else covers. A reload starts a new session, so export first. The older app keeps an ID per shift too.

## Testing

In apps/gigcheck run `node test.js`. `node browser-test.js` needs Playwright and Chromium. Browser and iPhone display and downloads are not verified.

## Demand test (owner approval needed for any outreach)

1. On the iPhone, check the page reads well, the card saves and the CSV exports, and compare one result by hand.
2. Show the $9 guide to 20 people who fit, through permitted communities. Views are not buyers. At least 3 paid sales means repeat the test. No sale after 20 people or 4 weeks means stop ([register](../../../apps/experiments/register.json)). Ask opt-in buyers only for their own assumptions.
3. Record in a copy of Experiment-Log.csv named my-Experiment-Log.csv, which Git ignores: fitting views, paid sales and all minutes. With $1 of assumed costs, 32 minutes a sale at $15 an hour breaks even.
4. No new costs or paid API. Price, outreach, publication, refunds and payments stay with the owner. Test packer interest before selling a $15 spreadsheet.

The arbitrage sheet is in [experiments](experiments.md).
