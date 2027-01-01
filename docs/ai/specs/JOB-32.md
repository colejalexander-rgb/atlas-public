# Where each fact comes from, and a Today that starts with a job on a phone

*Last edited 1 January 2027.*

*State: development. Waits for the independent review and the update.*

## JOB-31 v1

1 January 2027. Follows [JOB-13](JOB-13.md), [JOB-14](JOB-14.md), [JOB-27](JOB-27.md) and [JOB-30](JOB-30.md). Refines G2.

**Outcome.** The owner sees where pay, drive and years come from, opens the jobs behind each count, reaches the first job on a phone without scrolling, and copies a due follow-up in one press.

**Starting point.** Code: 39d6931. The counts at the top of Today are only numbers. "Left out" already opens its reasons. The page of an application already writes the follow-up note and copies it.

**Affected files.** atlas/job_day.py, atlas/job_search.py, atlas/job_list.py, the pages of Today, All jobs and an application, their tests and browser checks, the guides.

**Exclusions.** No score, filter, limit, setting or decision changes. No Saved list. Nothing is sent. No new table, column, route, outside request or AI.

1. SHOW-1. The open job says whether its pay is the job site's own pay field, was read from the posting's text, was read there by the older app's AI, or was entered with a job the owner added. It names the town on the owner's list that the drive was taken from, and quotes the words of the posting that the years asked for were read from. What is not known for sure is not said.
2. SHOW-2. Each count at the top of Today opens the jobs behind it: held opens All jobs with weak matches shown and no filter, worth a look the list of Today with what the limits and earlier answers left out under it, applied, answered and offers the applications that count, with one press to see them all again.
3. SHOW-3. On a narrow screen the counts, the limits and what to do next are one button of one or two lines that opens and closes them. At 390 by 844 pixels the first job of the list is on the screen without scrolling. Something due is said on the button, in the warning color when it is late. A wide screen looks as before.
4. SHOW-4. A follow-up that is due in "What to do next" has a button "Copy the note", which copies the wording of the application's page with the same fill-ins, and what the owner typed there. Nothing is sent and nothing is changed.

**Checks.** atlas/test_job_day.py and test_job_search.py, atlas/smoke_jobshow.py with pictures. All with made-up records.

**Rollback target.** The version before the update. No stored data changes.
