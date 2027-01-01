# Where each fact comes from, and a job and a due follow-up on a phone

*Last edited 1 January 2027.*

*State: development. Waits for the independent review and the update.*

## JOB-32 v3

1 January 2027. Follows [JOB-13](JOB-13.md), [JOB-14](JOB-14.md), [JOB-23](JOB-23.md), [JOB-27](JOB-27.md) and [JOB-30](JOB-30.md). Refines G2. v2 takes the layout of Today from the phone changes made alongside (pull request 199): its folded next steps, its **Search rules and results** and its **Saved** button stay as they are, and replace the two-line bar of v1. v3 takes the findings of the second reader.

**Outcome.** The owner sees where pay, drive and years come from, opens the jobs behind each count, sees the first job and a due follow-up on a phone without scrolling, and copies a due follow-up in one press.

**Starting point.** Code: main at 1baa499 with pull request 199 at 3a171b3. The counts at the top of Today are only numbers. "Left out" already opens its reasons. The page of an application already writes the follow-up note and copies it.

**Affected files.** atlas/job_day.py, atlas/job_search.py, atlas/job_list.py, the pages of Today, All jobs and an application, their tests and browser checks, the guides.

**Exclusions.** No score, filter, limit, setting or decision changes. No change to how a job is saved, decided or compared. Nothing is sent. No new table, column, route, outside request or AI.

1. SHOW-1. The open job says whether its pay is the job site's own pay field, was read from the posting's text, was read there by the older app's AI, or was entered with a job the owner added. It names the town on the owner's list that the drive was taken from, and quotes the words of the posting that the years asked for were read from. For a local job the site's own pay field is said only when the pay was read from that field and the title does not state it, and the posting's text only when the words are in its title or text; "posted" is no source. The quoted words are cut around the number, and where it is not found in them no line is shown. What is not known for sure is not said.
2. SHOW-2. Each count under **Search rules and results** on Today, and at the top of Applied, opens the jobs behind it: held opens All jobs with weak matches shown and no filter, also after **Saved**, and does not count the postings that left the older app's copy, which that list does not show, worth a look the list of Today with what the limits and earlier answers left out, the best rated first, opened above the picks, applied, answered and offers the applications that count, with one press to see them all again.
3. SHOW-3. At 390 by 844 pixels, with settings saved, the first job of the list and the most urgent due follow-up with its button are on the screen above the bottom bar, without a press. For that the tabs take one row, the names of the three lists are read out and not drawn, one next step stays in sight (the due follow-up, or else the first) with the others folded under it, and the button stands beside its step. On a wider screen up to three dated steps stay in sight, the due follow-up among them. A wide screen changes only by what SHOW-1, 2 and 4 add, and what was just done still lies over the empty part of the row of Today without moving the page.
4. SHOW-4. A follow-up that is due in "What to do next", at any open stage where the page of the application offers the note (so not with an offer written down or an interview still to come), has a button "Copy the note", which copies the wording of the application's page with the same fill-ins, and what the owner typed there. Nothing is sent and nothing is changed.

**Checks.** atlas/test_job_day.py and test_job_search.py, atlas/smoke_jobshow.py with pictures. All with made-up records.

**Rollback target.** The version before the update. No stored data changes.
