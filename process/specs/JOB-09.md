# A rating by rules for postings Atlas finds itself

*Last edited 30 December 2026.*

## JOB-09 v1

30 December 2026. Follows [JOB-03](JOB-03.md) and [JOB-07](JOB-07.md), which left the rating for later. From the plan to finish Atlas, which the owner approved on 30 December 2026: the older Job Search app is the first to be replaced. Refines CONTINUITY-01. Owner acceptance is pending.

**Outcome.** A posting that only Atlas found shows a rating with reasons for and against, made by the same rules as the older app's rating without AI, and takes its place in the list.

**Starting point.** Code: 71539da905be. Atlas keeps or drops a posting by the older app's rules and gives no rating. Copied postings carry the older app's rating, so one that only Atlas found stands last when the best come first.

**Affected files.** jobs/rating.py, jobs/rating-cases.json, jobs/test_rating.py, jobs/posting.py, jobs/example_settings.json, jobs/README.md, their copies in atlas/adapters/jobsearch, process/copies.py, atlas/job_fetch.py, atlas/job_search.py, atlas/job_search_import.py.

**Exclusions.** No AI, no new source, no outside request, no change to what is kept or dropped, no rating of local jobs, no change to a decision. The older app is not touched. Its private words and lists are never in Git.

1. RATE-1. The same answers. For every made-up posting in jobs/rating-cases.json, recorded from the older app's own code with the example settings, Atlas gives the same score, verdict, reasons and order.
2. RATE-2. Only settings know the owner. Words, weights and preferences are one part of the settings. Without that part nothing is rated, the page says why, and settings saved before stay valid.
3. RATE-3. In the list. A newly fetched posting has its rating at once. Those fetched before get one once. "Best rating first" puts them among the others, and each says that it was rated by rules.
4. RATE-4. The copy wins. When the older app brings the same posting, its rating is shown. A later fetch does not change it.
5. RATE-5. Only from what is given. The rating depends on the posting, the settings and the given time. It opens no file or connection, and hostile or very long text cannot hold it up.

**Rollback target.** Revert the implementation commit. Ratings already stored stay and do no harm.
