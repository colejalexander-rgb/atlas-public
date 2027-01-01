# Atlas's own job search compared with the older app

*Last edited 31 December 2026.*

*State: installed. Waits for a week of both apps side by side on the owner's lists.*

## JOB-08 v1

30 December 2026. Follows [JOB-07](JOB-07.md). Requested by the owner on 30 December 2026, in the plan to finish Atlas: Atlas finds postings itself and misses nothing wanted that the older app found. Refines CONTINUITY-01. Owner acceptance is pending.

**Outcome.** Under Apps > Job Search the owner sees how many postings both apps found, which ones only the older app found and why, and sees new postings first.

**Starting point.** Code: 31764ae1dfef. The older app's copy and Atlas's own fetch are kept together as one list. Nothing says which of the two brought what. The list begins with the best rating, and a fetched posting has none, so it stands last.

**Affected files.** atlas/job_fetch.py, atlas/job_search.py, atlas/index.html, their tests, atlas/smoke_jobfetch.py, atlas/smoke_jobsearch.py, jobs/README.md.

**Exclusions.** No rating, no AI, no new site and no new outside request. No new table. The older app is not touched, and no decision of the owner changes.

1. MATCH-1. Counted fairly. Only postings first seen between Atlas's first finished fetch and the last copy count. One job under two IDs counts once and as found by both, also after an import has joined them.
2. MATCH-2. Why. Each posting that only the older app found has one reason: Atlas does not read that site, the employer is not on the owner's list, it comes from the older app's list of local jobs, or the employer is on the list and Atlas did not bring it.
3. MATCH-3. On the page. The card gives the three counts, the days they cover, the reasons, and the missed postings, which open like any other. Under three days it says that it is too early to tell. When the older app's copy is over 48 hours old it says since when nothing came.
4. MATCH-4. New first. While fetching is on, the list starts with the newest found. The owner's own choice of order stays until signing out. A posting without a rating says so.
5. MATCH-5. Safe. Only the owner's sign-in reads the comparison. Reading it changes nothing. Imports with and without --update, decisions, undo and the fetch work as before, and a missing or unfitting list is told in words.
6. MATCH-6. Sizes. At 320, 390, 768 and 1440 pixels in both themes nothing scrolls sideways, and every control has a label and is at least 44 pixels high.

**Rollback target.** Revert the implementation commit. No record changes.
