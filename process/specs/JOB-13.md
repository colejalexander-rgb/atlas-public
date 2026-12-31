# The limits of the job search can be changed on the page

*Last edited 31 December 2026.*

*State: installed. Waits for the owner's own use.*

## JOB-13 v1

31 December 2026. The first half of the second part of the plan for Job Search, which the owner accepted on 30 December 2026. The other half, applying, gets a spec of its own. Follows [JOB-04](JOB-04.md), [JOB-09](JOB-09.md) and [JOB-12](JOB-12.md). Refines G2 and CONTINUITY-01. Owner acceptance is pending.

**Outcome.** The owner changes the lowest pay, the drive, the years asked and the titles on one page, sees before saving how many jobs that leaves, and the picks follow at once. Until now this took a file and a command on the PC.

**Starting point.** Code: 606dc2a. The settings are saved whole, as one text, with a revision. They judge new postings at a fetch and work out the ratings of fetched ones. The picks do not look at them.

**Affected files.** New: atlas/job_limits.py, atlas/test_job_limits.py, atlas/smoke_joblimits.py, one page script and one style. Changed: atlas/job_day.py, atlas/app.py (one more module), the page of JOB-12, verify.py, the guides.

**Exclusions.** No new table, permission, source, outside request or AI. Not on the page: the minutes of each town, the weights and points of the rating, the words of a resume, employers, and the search words for LinkedIn and Indeed. They stay in the settings and lists as they are. A kind of work can be given other titles there, but none can be added or removed.

1. LIM-1. The page shows the lowest pay and the pay hoped for, the three drives (near, fine, furthest), the years asked from which a job is a stretch and the most, the owner's own years, the words that leave a title out, and the titles looked for under each kind of work.
2. LIM-2. Saving changes only these. Everything else in the settings stays as it was, to the letter and in its order. A title rule that is a pattern and not a word is kept, counted and named as not changeable here. A word that is taken away is taken from the exceptions too.
3. LIM-3. The picks follow at once, for every posting whichever app rated it. A job is left out when its highest known pay is below the lowest, it asks for more than the most years, it is not remote and further than the furthest drive, or its title is left out by the rules of the fetch. What is not known is never a reason. Each limit says how many jobs it left out, and they stay in the list. Example: with a lowest pay of 55,000, a job up to 54,000 is left out, and one up to 55,000 or without pay is not.
4. LIM-4. New postings are judged by the changed limits from the next fetch, and the ratings of fetched ones are worked out again then. The page says so.
5. LIM-5. Before saving, the page says how many of the jobs worth a look (DAY-1) would stay, and how many each limit and the earlier answers would leave out. Trying changes nothing.
6. LIM-6. Limits that contradict each other, a word that would match any title and a kind of work without a title are refused in plain words, and nothing is saved. When the settings changed elsewhere in the meantime nothing is overwritten, and what was typed stays.
7. LIM-7. The last save can be taken back while the page is open. A press whose answer is lost counts once, and the page says whether it was kept.
8. LIM-8. Only the owner's sign-in reads or changes this. No address, log, request record or browser storage holds a limit or a word.
9. LIM-9. At 320, 390, 768 and 1440 pixels in both themes nothing scrolls sideways, every control has a label and is at least 44 pixels high, and what is being typed is not lost when the page reads again.

**Checks.** atlas/test_job_limits.py for LIM-1 to 4, 6 and 8. atlas/smoke_joblimits.py for LIM-5 to 9 and pictures at each width. All with made-up records.

**Rollback target.** Revert the implementation commit. The settings keep the shape they have, so changed limits stay and still fit.
