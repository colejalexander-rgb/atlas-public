# Reading the government's surplus auctions

*Last edited 31 December 2026.*

*State: off. Waits for the owner's free key, then a first real answer.*

## INCOME-05 v1

30 December 2026. Follows [INCOME-04](INCOME-04.md). The owner read that evening a plan that asked whether Atlas may read the government's public surplus auction list, and said to build it. Owner acceptance of the result is pending.

**Outcome.** Atlas collects open government surplus auctions in the states the owner names and makes a shortlist by plain rules, so that the owner looks up resale prices for a few items and not for hundreds.

**Starting point.** Code: defeff22920c with INCOME-04. An experiment on surplus auctions can be written down, and nothing collects auctions for it.

**The source.** The [GSA Auctions API](https://gsa.github.io/auctions_api/basics), which the government offers to programs: one address, a free key from api.data.gov, 5,000 requests a day. Its [fields](https://gsa.github.io/auctions_api/fields) hold the highest bid, the number of bidders, the end date and the place. It gives no final price.

**Affected files.** New atlas/auctions.py and atlas/test_auctions.py. Small changes to atlas/app.py, atlas/recovery.py, atlas/test_recovery_tables.py, .gitignore, ARCHITECTURE.md and experiments/README.md.

**Exclusions.** No page yet, no bidding, no account, no AI, no resale prices and no record made in an experiment by itself. The real service is not asked while this is built, so its first real answer is unproven.

1. AUCTION-1. Off until the owner's key. Without a key nothing is asked. The owner types the key in Atlas. It is kept in a file of its own beside the database, never shown again, and is in no backup, log or answer. Forgetting it stops the reading and keeps the records.
2. AUCTION-2. One address. Only the fixed address is asked, no redirect is followed and the key goes nowhere else. What is sent does not say which states the owner chose.
3. AUCTION-3. Polite. One request every 6 hours, by hand at most every 15 minutes and 8 in a day, one at a time. When the service says to slow down, Atlas waits at least an hour, or as long as it was told.
4. AUCTION-4. Only what is needed. Of a lot in a named state Atlas keeps its name, place, dates, bids and link. Names, addresses, telephone numbers and email addresses of officials are never kept. For the other states it keeps only how many lots are open.
5. AUCTION-5. All or nothing. An answer that cannot be read, is empty or too large changes no record, and the owner sees why in words. A single lot that cannot be read is left out and counted.
6. AUCTION-6. A plain shortlist. It holds open lots in the named states, at or below the owner's highest bid, without the owner's skipped words and not set aside, the soonest end first. When a lot has ended, its last bid seen stays and is called that, never a final price.
7. AUCTION-7. Private and safe. Only the owner's sign-in reads or writes any of it. Text in a listing is shown as text and nothing in it is followed. The lots and rules are in a backup and come back with the app income.

**Rollback target.** Revert the implementation commit. The tables stay and are not read. Forget the key first, or delete auctions.json beside the database.
