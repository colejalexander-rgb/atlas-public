# Subscriptions and price rises

*Last edited 31 December 2026.*

*State: installed.*

## SUBS-01 v1

Replaced by version 2 below, after an independent review on 31 December 2026.

30 December 2026. Requested by the owner on 30 December 2026: find subscriptions, the ones that went up and the ones that may have been forgotten. Follows [FIN-02](FIN-02.md), [FIN-03](FIN-03.md) and [FIN-08](FIN-08.md). Owner acceptance is pending.

**Outcome.** From the finance records Atlas works out which charges come again and again, what they cost a month and a year, which of them cost more than a year ago, and which are easy to have forgotten and why. Beside the figure it says what was missing or old. This version is the arithmetic. The card on the Finance page follows as SUBS-02, once the page file is split.

**Starting point.** The bills of finance/plan.js look back 62 days and take two similar charges at least 20 days apart. That finds what is due soon, but no quarterly or yearly charge and no price from before. It stays as it is.

**Affected files.** finance/subscriptions.js, finance/test_subscriptions.js, finance/SUBSCRIPTIONS.md, verify.py.

**Exclusions.** No page, route, table, alert or change to a record. Nothing is cancelled and no company is contacted. No figure of figures.js, plan.js or pace.js changes. Loans and card payments are not listed. Nothing here knows whether a service is used, so "may have forgotten" is only ever a reason to look.

1. SUBS-1. What comes again. Posted purchases of one merchant that come every week, two weeks, four weeks, month, two months, quarter, half year or year, near the same day, are one recurring charge. The last five years are read. Three charges are needed, or four when they come weekly or every two weeks. Two are enough when the merchant charged nothing else and, unless they are a year apart, the amount is the same. The charge is then marked as seen only twice. Example: 12.00 on 5 October, 5 November and 5 December is monthly, next on 5 January, 144.00 a year.
2. SUBS-2. What does not. Everyday shopping is not listed: groceries, restaurants, drinks and transport with changing amounts or every week, one price paid many times, and different purchases in one shop. In a shop where other things are bought, what comes every two months or less often counts only under the category for subscriptions. Two subscriptions at one merchant are two, also at the same price. A purchase that was refunded in full does not count. A charge the owner marked as not a bill is left out.
3. SUBS-3. Price rises. A charge that costs more than it did a year ago, or at its first charge if that is later, is a price rise, with the old and new price, the day of the last rise, the percentage and what it adds in a year. A charge whose amount changes most times, such as electricity, has its lowest, highest and average amount and is never called a price rise. Example: 10.00 a month until October and 12.50 since November is up 25 percent, 30.00 more a year.
4. SUBS-4. Easy to have forgotten, always with the reason: charged after the day it was marked cancelled, twice at one merchant for the same price, the only thing bought with a card in 90 days, or, when the owner entered it nowhere, coming every quarter or less often, or small and running for half a year or longer. An entry the owner marked as kept is given the first two reasons only.
5. SUBS-5. Stopped. A charge that did not come within some days of when it was expected is listed as stopped, and is in no total. The days are counted to the newest record, not to today, so old records do not make everything look stopped.
6. SUBS-6. Missing or old never looks complete. The figure has a value, what is unknown, its doubts and whether it is complete, as in FIN-02. Without the private settings it is Not known. It says when the records are too short to see a yearly charge, and when a card can leave purchases out.
7. SUBS-7. Whole cents. Text and volume cannot hang it: 20,000 rows, of one merchant or of many, finish inside ten seconds. It loads in Node and, after figures.js and plan.js, in a page. It reaches no network, file or clock, and does not change what it is given.

**Rollback target.** Revert the implementation commit. Nothing reads the new file yet.

## SUBS-01 v2

30 December 2026. Requested by the owner on 30 December 2026: find subscriptions, the ones that went up and the ones that may have been forgotten. Follows [FIN-02](FIN-02.md), [FIN-03](FIN-03.md) and [FIN-08](FIN-08.md). An independent review of the first implementation found charges that were joined, lost or named wrongly without a doubt. SUBS-1 to SUBS-4 are said more exactly. Owner acceptance is pending.

**Outcome.** From the finance records Atlas works out which charges come again and again, what they cost a month and a year, which of them cost more than a year ago, and which are easy to have forgotten and why. Beside the figure it says what was missing or old. This version is the arithmetic. The card on the Finance page follows as SUBS-02, once the page file is split.

**Starting point.** The bills of finance/plan.js look back 62 days and take two similar charges at least 20 days apart. That finds what is due soon, but no quarterly or yearly charge and no price from before. It stays as it is.

**Affected files.** finance/subscriptions.js, finance/test_subscriptions.js, finance/SUBSCRIPTIONS.md, verify.py.

**Exclusions.** No page, route, table, alert or change to a record. Nothing is cancelled and no company is contacted. No figure of figures.js, plan.js or pace.js changes. Loans and card payments are not listed. Nothing here knows whether a service is used, so "may have forgotten" is only ever a reason to look.

1. SUBS-1. What comes again. Posted purchases of one merchant that come every week, two weeks, four weeks, month, two months, quarter, half year or year, near the same day, are one recurring charge. The last five years are read. Three charges are needed, or four when they come weekly or every two weeks, and more when the amount changes most times. A charge that pauses for up to a year and comes back at the same price is one. Two are enough when the merchant charged nothing else and, unless they are a year apart, the amount is the same. The charge is then marked as seen only twice. Example: 12.00 on 5 October, 5 November and 5 December is monthly, next on 5 January, 144.00 a year.
2. SUBS-2. What does not. Everyday shopping is not listed: groceries, restaurants, drinks and transport with changing amounts or every week, one price paid many times, and different purchases in one shop. In a shop where other things are bought, what comes every two months or less often counts only under the category for subscriptions. Two subscriptions at one merchant are two, also at the same price and also when they take turns, such as one on the 5th and one on the 20th. A purchase that was refunded in full does not count. A charge the owner marked as not a bill is left out.
3. SUBS-3. Price rises. A charge that costs more than it did a year ago, or at its first charge if that is later, is a price rise, with the old and new price, the day of the last rise, the percentage and what it adds in a year. A price that rises every time is a rise. A charge whose amount goes up and down most times, such as electricity, has its lowest, highest and average amount and is never called a price rise. Example: 10.00 a month until October and 12.50 since November is up 25 percent, 30.00 more a year.
4. SUBS-4. Easy to have forgotten, always with the reason: charged after the day it was marked cancelled, twice at one merchant for the same price, the only thing bought with a card in 90 days, or, when the owner entered it nowhere, coming every quarter or less often, or small and running for half a year or longer. Of several entries that fit a charge, the one with the longest text and then the nearest amount is meant. A charge that an entered loan explains is not listed. An entry the owner marked as kept is given the first two reasons only.
5. SUBS-5. Stopped. A charge that did not come within some days of when it was expected is listed as stopped, and is in no total. The days are counted to the newest record, not to today, so old records do not make everything look stopped.
6. SUBS-6. Missing or old never looks complete. The figure has a value, what is unknown, its doubts and whether it is complete, as in FIN-02. Without the private settings it is Not known. It says when the records are too short to see a yearly charge, and when a card can leave purchases out.
7. SUBS-7. Whole cents. Text and volume cannot hang it: 20,000 rows, of one merchant or of many, finish inside ten seconds. It loads in Node and, after figures.js and plan.js, in a page. It reaches no network, file or clock, and does not change what it is given.

**Rollback target.** Revert the implementation commit. Nothing reads the new file yet.
