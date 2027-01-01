# Atlas fetches new job postings

*Last edited 1 January 2027.*

*State: installed. Waits for a look at every source. Workday refuses automated visitors, so the older app still reads it.*

## JOB-07 v2

30 December 2026. Follows [JOB-03](JOB-03.md), which holds the rules, and [JOB-04](JOB-04.md) and [JOB-06](JOB-06.md), which keep the records and the decisions. Part of CONTINUITY-01, for roadmap G2. Requested by the owner on 30 December 2026. Owner acceptance is pending.

v2 follows a review of the first build on the same day. It says which boards count as read in full, that one unreadable posting is left out alone, that only https links are kept, and that a site which says how long to wait is left alone that long.

**Outcome.** Once the owner switches it on, Atlas asks public job boards for new postings by itself and with a Fetch now button, judges them by the rules of JOB-03 and lists the ones kept under Apps > Job Search. The older app and its daily copy are then no longer needed for these sources.

**Starting point.** Code: 01f2e5c. Atlas only shows what an import brought. How the older app fetches was read from its source. It asks company job boards, four remote boards, two community lists and, through a scraping library, two large job sites. It reads them in parallel, on the times its owner sets, rates what the rules keep with a free rating and an AI, checks links, and takes a posting as closed when a board read in full no longer lists it.

**Affected files.** atlas/job_sources.py, atlas/job_fetch.py, atlas/job_search.py, atlas/job_records.py, atlas/job_search_import.py, atlas/app.py, atlas/recovery.py, atlas/index.html, atlas/compose.yaml, their tests, atlas/smoke_jobfetch.py, verify.py, process/copies.py and the copy of jobs/gate.py in atlas/adapters/jobsearch, jobs/example_searches.json and the guides.

**Exclusions.** No AI call, no score, no sign-in or key, no scraping of a large job site, no opening of a posting's own page, no application, no message. The older app is not touched. The older app's second list of local jobs is not rebuilt.

**Sources in this version.** Company boards on Greenhouse, Lever, Ashby, SmartRecruiters, Workable and Workday, and the remote boards Himalayas, Jobicy, Remotive and We Work Remotely.

1. FETCH-1. Off until the owner switches it on with `ATLAS_JOB_FETCH=on`. Off, or without the owner's lists or rules, Atlas asks nothing outside. Only the owner's sign-in reads or starts anything here.
2. FETCH-2. The lists of employers and searches are private. They come from a file of the owner's through the importer and are kept only in the database. A wrong value is refused by name, and the example is refused as the owner's. An employer on a site Atlas cannot read is counted and named by site, not left out silently.
3. FETCH-3. Fixed hosts. Atlas talks https to the hosts of those sources only, follows no redirect, takes no address to ask from an answer, and limits the time, the size and the number of requests. It asks one thing at a time with a pause between, one source after another, in one run at a time, and never holds up the rest of Atlas.
4. FETCH-4. All or nothing for each source. A source that fails changes no record and is told on the page in plain words. The others go on. One posting that cannot be read or stored is left out and counted, and the rest of its source is kept. Only https links are kept.
5. FETCH-5. A posting is kept when the rules keep it, with their labels and no score. One ID rule holds for both apps, so a posting that the copy and the fetch both bring is one posting with one decision, in either order. The same job under a second ID, as the older app counts two postings as one job, is not listed a second time. The daily import goes on working, with and without --update, and no fetch or import changes what the owner decided in Atlas.
6. FETCH-6. A company board that was read in full and no longer lists a posting marks it as no longer listed. A board searched by words, or one that gives fewer postings than it counts, was not read in full. A board that answers with nothing marks nothing. A posting that Atlas fetched from a remote board is marked after 30 days unseen.
7. FETCH-7. Atlas fetches every 12 hours while on, and when the owner presses Fetch now, at most once in 15 minutes and 8 times in a day. A remote board is asked at most once in 6 hours, whether or not it answered.
8. FETCH-8. The page shows when it last fetched, how many postings are new, what failed and Fetch now. At 320, 390, 768 and 1440 pixels in both themes nothing scrolls sideways, and every control has a label and is at least 44 pixels high.

**Different from the older app, on purpose.** One request at a time instead of several, and no retry inside a run: a source that asks Atlas to slow down is tried at the next run, and one that says how long to wait is not asked before then, up to a day. A source with a failed request gives nothing that time.

**Rollback target.** Switch it off, then revert the implementation commit. The fetched postings stay. The new tables can stay unused.

## JOB-07 v3

30 December 2026. From the first real fetch: Workday told Atlas to slow down, and every other Workday employer was then skipped for the run. The older app waits and asks again, and read them all the same day. v3 lets Atlas wait and ask Workday again, within the site's own limits. Outcome, exclusions and sources are those of version 2. FETCH-1 to FETCH-8 are as they were, but for what FETCH-10 changes in FETCH-4, and FETCH-9 to FETCH-12 are new. The client name, cookies and connection handling stay as they are.

**Starting point.** Code: 8caed7d.

**Affected files.** atlas/job_sources.py, atlas/job_fetch.py, their tests, jobs/README.md.

1. FETCH-1. Off until the owner switches it on with `ATLAS_JOB_FETCH=on`. Off, or without the owner's lists or rules, Atlas asks nothing outside. Only the owner's sign-in reads or starts anything here.
2. FETCH-2. The lists of employers and searches are private. They come from a file of the owner's through the importer and are kept only in the database. A wrong value is refused by name, and the example is refused as the owner's. An employer on a site Atlas cannot read is counted and named by site, not left out silently.
3. FETCH-3. Fixed hosts. Atlas talks https to the hosts of those sources only, follows no redirect, takes no address to ask from an answer, and limits the time, the size and the number of requests. It asks one thing at a time with a pause between, one source after another, in one run at a time, and never holds up the rest of Atlas.
4. FETCH-4. All or nothing for each source. A source that fails changes no record and is told on the page in plain words. The others go on. One posting that cannot be read or stored is left out and counted, and the rest of its source is kept. Only https links are kept. Workday is different in one case, FETCH-10.
5. FETCH-5. A posting is kept when the rules keep it, with their labels and no score. One ID rule holds for both apps, so a posting that the copy and the fetch both bring is one posting with one decision, in either order. The same job under a second ID, as the older app counts two postings as one job, is not listed a second time. The daily import goes on working, with and without --update, and no fetch or import changes what the owner decided in Atlas.
6. FETCH-6. A company board that was read in full and no longer lists a posting marks it as no longer listed. A board searched by words, or one that gives fewer postings than it counts, was not read in full. A board that answers with nothing marks nothing. A posting that Atlas fetched from a remote board is marked after 30 days unseen.
7. FETCH-7. Atlas fetches every 12 hours while on, and when the owner presses Fetch now, at most once in 15 minutes and 8 times in a day. A remote board is asked at most once in 6 hours, whether or not it answered.
8. FETCH-8. The page shows when it last fetched, how many postings are new, what failed and Fetch now. At 320, 390, 768 and 1440 pixels in both themes nothing scrolls sideways, and every control has a label and is at least 44 pixels high.
9. FETCH-9. Workday slows down. All Workday employers share one limit. After a 429 from Workday, or a 503 that names a time, Atlas waits the time the site names, or 5, 10, 20 and then 30 seconds when it names none, and asks the same thing again, at most 4 times. A named time over 60 seconds is not waited out: it is kept, and no Workday employer is asked before it has passed, also in later runs, up to a day. When an employer is still refused, Atlas gives up that employer for the run and goes on to the next one after the same kind of wait. After 3 employers in a row are refused, it asks Workday nothing more in that run. Waits and repeats count against the run's limits, and Workday stops after 600 requests or 15 minutes, so the sources after it are still read. A refused source records how many requests it made and the wait the site named.
10. FETCH-10. What was read counts. When a Workday employer's list was read and only full postings are refused, or a limit is reached while they are read, the postings read are kept and the rest wait for the next run, like those beyond the 40. Nothing of that employer is marked as no longer listed in that run, and the comparison of JOB-08 does not take that run as having read its board. The page says how many employers were only partly read, and why. This changes FETCH-4 for Workday.
11. FETCH-11. Fair turns. A Workday employer that was not reached, or was refused, comes before the other Workday employers in the next run, those not reached first. It keeps that turn until it is read, also through a run that fails for another reason or stops half way.
12. FETCH-12. Slower after a warning. After the first refusal, at least 3 seconds pass between two Workday requests for the rest of the run.

**Different from the older app, on purpose.** It still asks one thing at a time. Sites other than Workday are not asked again within a run, as before.

**Rollback target.** Revert the implementation commit. The stored order of employers can stay unused.

## JOB-07 v4

31 December 2026. From the first automatic fetches on the owner's computer: Workday answered a handful of requests and then refused every one for minutes, so no Workday employer was ever read in full. The older app reads them from the same home address at a quicker pace, with the same questions. What differs is that Atlas opened a new connection for every request, and that each run began again with the same employers. A single look at 7:44 the same morning then showed the reason: Workday's site runs a check for automated visitors, and Atlas is stopped by it. Fewer requests do not clear that. v4 does not try to get past the check. It stops there and leaves Workday alone, and those postings go on coming with the daily copy from the older app. For the time when the check is gone, v4 also keeps one connection, spreads the employers over the day and rests longer after a refusal. It does not go around the site's limit, and Atlas does not say that it is a browser or the older app. FETCH-9 and FETCH-11 are changed, FETCH-13 to FETCH-15 are new, and the rest is as in version 3. Outcome, exclusions and sources are those of version 2.

**Starting point.** Code: 0e71f46.

**Affected files.** atlas/job_sources.py, atlas/job_fetch.py, two page scripts, their tests, jobs/README.md.

1. FETCH-1. Off until the owner switches it on with `ATLAS_JOB_FETCH=on`. Off, or without the owner's lists or rules, Atlas asks nothing outside. Only the owner's sign-in reads or starts anything here.
2. FETCH-2. The lists of employers and searches are private. They come from a file of the owner's through the importer and are kept only in the database. A wrong value is refused by name, and the example is refused as the owner's. An employer on a site Atlas cannot read is counted and named by site, not left out silently.
3. FETCH-3. Fixed hosts. Atlas talks https to the hosts of those sources only, follows no redirect, takes no address to ask from an answer, and limits the time, the size and the number of requests. It asks one thing at a time with a pause between, one source after another, in one run at a time, and never holds up the rest of Atlas.
4. FETCH-4. All or nothing for each source. A source that fails changes no record and is told on the page in plain words. The others go on. One posting that cannot be read or stored is left out and counted, and the rest of its source is kept. Only https links are kept. Workday is different in one case, FETCH-10.
5. FETCH-5. A posting is kept when the rules keep it, with their labels and no score. One ID rule holds for both apps, so a posting that the copy and the fetch both bring is one posting with one decision, in either order. The same job under a second ID, as the older app counts two postings as one job, is not listed a second time. The daily import goes on working, with and without --update, and no fetch or import changes what the owner decided in Atlas.
6. FETCH-6. A company board that was read in full and no longer lists a posting marks it as no longer listed. A board searched by words, or one that gives fewer postings than it counts, was not read in full. A board that answers with nothing marks nothing. A posting that Atlas fetched from a remote board is marked after 30 days unseen.
7. FETCH-7. Atlas fetches every 12 hours while on, and when the owner presses Fetch now, at most once in 15 minutes and 8 times in a day. A remote board is asked at most once in 6 hours, whether or not it answered.
8. FETCH-8. The page shows when it last fetched, how many postings are new, what failed and Fetch now. At 320, 390, 768 and 1440 pixels in both themes nothing scrolls sideways, and every control has a label and is at least 44 pixels high.
9. FETCH-9. Workday slows down. All Workday employers share one limit. After a 429 from Workday, or a 503 that names a time, Atlas waits the time the site names, or 5, 10, 20 and then 30 seconds when it names none, and asks the same thing again, at most 4 times. A named time over 60 seconds is not waited out. When the employer is still refused, or the named time is over 60 seconds, Atlas asks Workday nothing more in that run, and no Workday employer is asked for 6 hours, or for the time the site named when that is longer, up to a day. Waits and repeats count against the run's limits, and Workday stops after 600 requests or 15 minutes, so the sources after it are still read. A refused source records how many requests it made and the wait the site named.
10. FETCH-10. What was read counts. When a Workday employer's list was read and only full postings are refused, or a limit is reached while they are read, the postings read are kept and the rest wait for the next run, like those beyond the 40. Nothing of that employer is marked as no longer listed in that run, and the comparison of JOB-08 does not take that run as having read its board. The page says how many employers were only partly read, and why. This changes FETCH-4 for Workday.
11. FETCH-11. Spread out. A Workday employer is asked about once a day: not again within 20 hours of when it was last asked with the same words, whether or not it answered. Pausing it does not change that, and new words count from the next fetch. One run asks at most 13 of them, the one asked longest ago first, and one never asked before all others. An employer that a run did not come to keeps its place in this order, also when a run stops half way. The other sources keep their places.
12. FETCH-12. Slower after a warning. After the first refusal, at least 3 seconds pass between two Workday requests for the rest of the run.
13. FETCH-13. One connection. All Workday requests of a run go through one kept connection for each address, as any ordinary reader does, instead of a new one each time. No cookie is kept between two requests. When the kept connection turns out to be closed, the request is made once more over a new one, and counts twice. Atlas goes on saying what it is by the same honest name.
14. FETCH-14. Not asked is not failed. A Workday employer that a run did not ask, because its turn comes later or because Workday had asked Atlas to slow down, is not counted as failed for that. The page says how many were not asked and why, once for all of them. What its last real reading gave stays on the page with the time, so a failure does not disappear and a good reading is not forgotten.
15. FETCH-15. A check is a no. When Workday answers with a check for automated visitors, which its front door marks with the header `cf-mitigated: challenge`, Atlas does not ask the same thing again, asks Workday nothing more in that run, and asks no Workday employer for 30 days, also not when the owner adds one by its link. Then one request shows whether the check is still there, and if so another 30 days begin. Atlas changes neither its name nor its connection nor its cookies to get past the check. The page says why those employers are not read. A refusal without that mark is handled as in FETCH-9.

**Checks.** atlas/test_job_fetch.py for FETCH-1 to FETCH-15 with pretend sites and a pretend clock, and for FETCH-13 also a small server on this computer that counts its connections. atlas/smoke_jobfetch.py and atlas/smoke_jobplaces.py for what the page says.

**Not known.** What sets off the check, and whether it will go away. Until there is another way to these postings, such as an employer's own feed, job alerts by email or permission, the older app cannot retire.

**Rollback target.** Revert the implementation commit. A note of when each employer was asked stays unused.

## JOB-07 v5

1 January 2027. A review found that one slow site could use up a whole run. One source may ask 150 times and wait up to 45 seconds for each answer, which is more than the 30 minutes of a run. The sources after it were then not read, and at the next run the same one came first again. The owner agreed on 31 December 2026 to fixing the small known faults that this belongs to. Outcome, exclusions, data and rollback target are those of version 4.

**Starting point.** Code: 5821492c4ca3.

**Affected files.** atlas/job_sources.py, atlas/job_fetch.py and their tests.

1. FETCH-1. As version 4.
2. FETCH-2. As version 4.
3. FETCH-3. As version 4.
4. FETCH-4. As version 4, and FETCH-16 is a second case in which a part counts.
5. FETCH-5. As version 4.
6. FETCH-6. As version 4.
7. FETCH-7. As version 4.
8. FETCH-8. As version 4.
9. FETCH-9. As version 4.
10. FETCH-10. As version 4.
11. FETCH-11. As version 4, but a source that answered too slowly comes after all the others in the next run, for that run. So when several are slow, those that were not reached get their turn.
12. FETCH-12. As version 4.
13. FETCH-13. As version 4.
14. FETCH-14. As version 4.
15. FETCH-15. As version 4.
16. FETCH-16. A slow site holds up only itself. After 7.5 minutes, a quarter of a run, Atlas asks a source nothing more and goes on to the next. If its list was read and only full postings were left, what was read is kept and the rest wait for the next run, as in FETCH-10. If not even the list was read, nothing of it changes. The page says that it answers too slowly. Workday keeps its own 15 minutes, and a search by words its own 12.

**Checks.** atlas/test_job_fetch.py with pretend sites and a pretend clock: a slow board before a good one, a slow board whose list is read, and the next run.

**Known limits.** The request under way when the time is over is waited for, up to 45 seconds. Three or more slow sites can still fill one run. Then the rest is read in the next one, with up to six slow sites. A site whose list alone takes more than 7.5 minutes is never read, and its postings stay listed. Until now it was read, if nothing else needed the time. Postings that cannot be read in full are tried again at each run, so on a slow site with many of them the good ones behind them wait.
