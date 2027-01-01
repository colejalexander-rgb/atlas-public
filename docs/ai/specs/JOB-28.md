# Workday employers, asked for at a job search service

*Last edited 1 January 2027.*

*State: off. Waits for a yes to pay for the service, which the owner has not given.*

## JOB-28 v1

1 January 2027. Workday answers Atlas with a check for automated visitors, and Atlas leaves it alone (FETCH-15). The owner asked for a plan to get those employers' jobs in Atlas, and for it to be carried out. Follows [JOB-07](JOB-07.md), and stands beside [JOB-29](JOB-29.md).

**Dropped, 1 January 2027.** The service is not free beyond about 25 test calls, and the owner doubts it is worth paying. The code stays, off. Nothing below is to be switched on.

**Outcome.** With a key of the owner's own, Atlas asks Adzuna, a job search service, about the Workday employers on the list.

**Affected files.** New: atlas/job_service.py and atlas/test_job_service.py. Changed: job_fetch.py, job_sources.py, job_places.py, job_results.py, the employers page, the two Compose files and the guides.

**Exclusions.** No sign-up, key or request without the owner. No scraping of a job search site, and no site whose terms forbid this use. No new table.

1. SERVICE-1. Off. Without both `ATLAS_ADZUNA_ID` and `ATLAS_ADZUNA_KEY` nothing is asked and nothing changes.
2. SERVICE-2. Who is asked about. The Workday employers of the owner's list that are not paused, by name, and again by the words of the name when the first answer holds none of them. A posting counts only when Adzuna names the same employer, or, where the shorter name has two words or more, a unit or parent of it.
3. SERVICE-3. Limits. About once a day, at most 65 requests, slower than the service allows, newest first and no older than 30 days. The employers not asked for longest come first, so that a limit leaves none out for long. A refusal ends the asking, and what was read counts.
4. SERVICE-4. One job. A posting has the owner's name for the employer, so that the same job from Workday, the older app or this service is one job with one decision.
5. SERVICE-5. Honest. Adzuna gives only the start of a posting's text, and the posting says so, on either list. Its guess of the pay is no pay. The link is kept only when it leads to Adzuna, without the parts that count visits.
6. SERVICE-6. Said. The employers page says whether the service is asked, for how many employers it had postings, and for which none.
7. SERVICE-7. The key is in no log, answer or record, and goes only to the service. Nor is the key's ID kept. No other log holds an employer's name.

**Checks.** atlas/test_job_service.py for SERVICE-1 to 5 and 7, with a pretend service and made-up records. atlas/smoke_jobplaces.py for SERVICE-6.

**Rollback target.** Revert the implementation commits. The postings stay as other fetched postings do.
