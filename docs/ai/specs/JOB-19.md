# What gets answers

*Last edited 31 December 2026.*

*State: installed. Waits for the owner's own use.*

## JOB-19 v1

31 December 2026. The second half of the fourth part of the plan for Job Search, which the owner accepted on 30 December 2026. Follows [JOB-06](JOB-06.md), [JOB-09](JOB-09.md), [JOB-12](JOB-12.md), [JOB-14](JOB-14.md) and [JOB-18](JOB-18.md). Refines G2 and CONTINUITY-01. Owner acceptance is pending.

**Outcome.** One page shows which of the owner's applications were answered, by where the job came from, the resume that was sent, how soon the owner applied and the kind of work. It names what the owner refuses most and what good jobs ask for that no resume says, so that the owner can change what they do.

**Starting point.** Code: 5cc76d9. Atlas holds each application with its stages and days, the resume that was noted, the site of the posting, the reasons for a no and the skills each posting asks for. Nothing adds them up.

**Affected files.** New: atlas/job_results.py, atlas/test_job_results.py, atlas/smoke_jobresults.py, one page script and one style. Changed: atlas/app.py, the page of JOB-12, the guides.

**Exclusions.** It only reads. No new table, no automatic change of a limit, a rating or a search. No AI, no outside request and no comparison with other people's numbers. No goal for a week.

1. RESULT-1. What counts. Every application counts once, whichever copies of the posting there are. Answered means a recruiter screen, an interview, an offer or a rejection, as in JOB-12. One without an answer that was sent less than 14 days ago is counted as sent and named as still early. One whose day is not known is counted, but neither as early nor in how soon. Choosing Applied again after another stage takes that stage back. When two copies of a posting each hold a decision, the one the Applied list shows counts, as in JOB-12.
2. RESULT-2. Four groupings: where the job came from (employers' own sites, LinkedIn, Indeed, each remote board, jobs the owner added, and other sites), the resume that was noted, how soon the owner applied after the job was first found (2 days, a week, later), and the kind of work. Where a job came from and when it was found is what its first copy says. Each line says how many of how many were answered, and how many reached an interview.
3. RESULT-3. No claim from little. With fewer than 15 applications the page says that these are hints. It names a grouping's line as answered most only when that line and the next best have 8 or more each and lie 20 points or more apart, and chance alone would put it so far ahead at most once in a hundred times. Applications sent less than 14 days ago do not count for this, so that a new resume is not judged before it can be answered. The page says that a no counts as an answer.
4. RESULT-4. How long an answer takes: the middle of the days from sending to the first answer, once three or more are known for sure. It goes by when the owner marked them, and leaves out an answer marked within an hour, which is the owner catching up.
5. RESULT-5. What the owner refuses. The reasons given in the last 90 days that stand, each with how many jobs, the most frequent first. Closed jobs and "Something else" are left out, because Atlas does not keep them as reasons each time, and the page says so. Pay, seniority, place and experience lead to the limits (JOB-13).
6. RESULT-6. What good jobs ask for. The skills missing from the resumes in postings rated "apply" or "maybe" that were first found in the last 90 days, when three or more ask for one, at most five. A repeat of a posting is not counted again.
7. RESULT-7. How many were sent in each of the last four weeks, by the owner's own calendar, a week being seven days up to today.
8. RESULT-8. Only the owner's sign-in reads this, and reading changes nothing. No address, log or browser storage holds a resume's name, a reason or a skill.
9. RESULT-9. Without an application the page says what will show and when. A lost connection says so and offers another try. At 320, 390, 768 and 1440 pixels in both themes nothing scrolls sideways, every control has a label and is at least 44 pixels high, and each bar is also said in words.

**Checks.** atlas/test_job_results.py for RESULT-1 to 8. atlas/smoke_jobresults.py for RESULT-2, 3, 5, 6 and 9 and pictures at each width. All with made-up records.

**Rollback target.** Revert the implementation commit. Nothing is stored.
