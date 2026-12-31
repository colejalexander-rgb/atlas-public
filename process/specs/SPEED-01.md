# Fast with years of data

*Last edited 31 December 2026.*

*State: installed.*

## SPEED-01 v1

31 December 2026. The owner agreed on 30 December 2026 to a list of overnight work that this belongs to: how Atlas behaves with years of data, tested with made-up data, and fixing what turns out to be slow. Refines POOL-01, FUEL-03 and UI-01. Owner acceptance is pending.

**Outcome.** Atlas opens and saves as quickly after years of use as in its first month, on the computer and on a phone away from home.

**Starting point.** Code: a24de57f. Measured with five years of made-up records: 7,300 agent jobs, 350,000 allowance readings, 45,600 job postings, 9,100 bank transactions and 1,800 chats. `/v1/overview`, which every open page reads each 30 seconds, sent 12.8 MB and took 7 seconds, because it holds every job ever closed. The page gives up after 10. While it is read no other save gets through, and a save gives up after 5 seconds. Signing in took 28 seconds in a phone-sized Chromium on a processor slowed to a quarter. The Job Search list and the picks of the day took about a second each. Everything else answered in under half a second.

**Reuse.** The packing of answers is part of Starlette, which Atlas already uses. Paging is a query of its own. No new package.

**Affected files.** The new atlas/work_list.py, atlas/core.py, atlas/app.py, atlas/insights.py, atlas/features.py, atlas/results.py, atlas/reviews.py, atlas/worker_api.py, atlas/costs.py, atlas/job_list.py, four parts of atlas/page/script and the tests.

**Exclusions.** Nothing is deleted, archived or changed in what is stored. No change to who may read what. No change to the arithmetic of Finance or to a rating. No other way of writing the database.

1. SPEED-1. Bounded. The overview's size and the questions it asks the database do not grow with the number of closed jobs. With five years of made-up records it answers in under half a second and under 500 KB.
2. SPEED-2. What is sent. Every open job however old, what an open job waits for, the 50 newest closed jobs, the 50 accepted last, the 50 cancelled last as far as the newest 5,000 lines of the log tell, and the jobs of the 5 newest runs and 5 newest checks of each agent. Attempts and reviews come for the same jobs. The coordinator of agents finds every job it could act on.
3. SPEED-3. The rest in reach. `GET /v1/tasks` gives every closed job, 50 at a time and the newest first, each exactly once however the overview changes meanwhile, to the same sign-ins that may read the overview. Work says how many are not listed and shows the next 50 at a press, with the same details and buttons and none twice. An open change that names a job which is not listed leads to that button. A feature brings its own jobs and what they waited for, so its chain stays complete.
4. SPEED-4. Totals. The counts of accepted jobs and attempts and the usage by provider hold every job, and no recorded number is so large that adding it up stops the page. Where a list leaves older ones out, the page says so.
5. SPEED-5. Allowance and leases. The newest reading of each kind and a job's lease are found through an index. An older database gets the indexes at the next start and keeps every row.
6. SPEED-6. Packed. The page and its long answers go out compressed to a browser that asks for it, and are the same once unpacked. Short answers stay as they are.
7. SPEED-7. Job Search. The list, the picks and one posting give the same answers as before with less work for each posting that is not shown.

**Rollback target.** Revert the implementation commit. The indexes hold no data of their own and may stay.
