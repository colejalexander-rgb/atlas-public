# The limits beside the jobs, and one list without an end

*Last edited 1 January 2027.*

*State: installed. Waits for a look with the owner's own records.*

## JOB-27 v1

31 December 2026. The owner asked that what Job Search is set to look for can be seen where the jobs are, that nothing in it is changed, and that the five jobs at a time make way for a list that goes on while it is scrolled. Follows [JOB-07](JOB-07.md), [JOB-12](JOB-12.md), [JOB-13](JOB-13.md), [JOB-23](JOB-23.md) and [JOB-26](JOB-26.md). Takes the place of DAY-1's five a day and one per employer, and of the pages of LIST-7. Refines G2 and CONTINUITY-01.

**Outcome.** On Today and All jobs the owner sees in plain words what Atlas looks for and how many jobs each rule left out, and one press leads to where that rule is changed. Every job worth a look stands in one list, best first, which loads more as the owner scrolls.

**Starting point.** Code: 809c630 with PR 165 (733120b). The limits show under Settings only. Atlas keeps the ID of a posting that the rules drop at a fetch, and not why. Today picks five, and All jobs has pages of 25.

**Affected files.** New: atlas/job_looks.py, atlas/test_job_looks.py, atlas/smoke_joblooks.py, one page script and one style. Changed: atlas/job_fetch.py (why a posting was dropped), atlas/job_day.py, atlas/job_search.py, atlas/job_options.py (towns of dropped postings), atlas/recovery.py, atlas/app.py, the pages of Today and All jobs, their tests, the guides.

**Exclusions.** No limit, word, town, weight or switch is changed, and none is proposed. No new source, outside request, AI, table or permission. What is dropped is the same as before, and it is judged again after seven days as before. The title, employer, place and address of a dropped posting are kept only where its title fits what the owner looks for, and they go when the posting is judged again.

1. LOOK-1. The limits are on the page. Above the jobs, on Today and on All jobs, stand the titles looked for, the lowest pay, the furthest drive or remote, the most years asked and how many employers and searches are read, each with its present value. A press on one opens the page that changes it. One more line says how many jobs were left out.
2. LOOK-2. Every rule in words. That line opens a list of the rules. Each says what it asks, how many jobs it leaves out now, and has a button to where it is changed. The rules are: the titles looked for, words that leave a title out, pay, drive, towns that are not on the list, places elsewhere, years, age of a posting, a license, an employer to watch for, hidden employers and the owner's earlier answers. A rule that is set to nothing says so, and a rule without a page of its own says that it is in the settings file.
3. LOOK-3. Honest numbers. A job counts under the first rule that it fails, once. The number holds what the last fetches dropped and the jobs worth a look that Atlas holds and does not pick. How many more it holds as weak matches or without a rating is said apart. A job that two sites list counts for each. What was dropped before this version has no reason kept, and it is counted only once it was judged again. Until a fetch does that the page says how many have no reason yet. Judging such a posting again from the site's list alone makes no request more than before.
4. LOOK-4. The jobs behind a number. Each rule but the titles looked for shows its jobs: title, employer, place and a link to the original, or the posting itself where Atlas holds it. That list loads more as it is scrolled.
5. LOOK-5. Towns. Towns of the home state that are not on the drive list are named with their number of jobs, those of dropped postings too. One press leads to the form with that town typed in, and the owner types the minutes. JOB-26's list of missing towns counts them too.
6. LOOK-6. One list on Today. Every undecided job that is worth a look and within the limits stands there: "apply" before the rest, then the better rating, then the newer, and local jobs after the others. An employer can have more than one. The heading gives the whole number. 25 are read at first and 25 more each time the end comes near, with none twice and none left out, also when jobs were decided about or came in meanwhile.
7. LOOK-7. One list in All jobs. The same there, for every filter and order. Previous and Next are gone. What stood below the list stands above it. Everything that is due stands under What to do next without a button for more.
8. LOOK-8. The place is kept. After a job was opened and closed again the list is where it was, with as much of it loaded as before. After a decision the next job in the list follows, not the first. On a wide page the open job stays in sight beside the list, and loading more does not move it, close its text or take the keyboard away.
9. LOOK-9. When more cannot be read. The list says so at its end, keeps what it has, and one press tries again. With the keyboard or a screen reader the end is reached and told the same way.
10. LOOK-10. Only the owner's sign-in reads any of this, and reading changes nothing. No address, log or browser storage holds a title, a town, an employer or a limit. What a posting says goes in as text, and only a plain web address becomes a link.
11. LOOK-11. Fast. Reading 25 more sends only those. At 320, 390, 768, 1440 and 1920 pixels in both themes nothing scrolls sideways, every control has a name and is at least 44 pixels high.

**Checks.** atlas/test_job_looks.py for LOOK-2 to 7, 10 and 11, with the tests of fetching. atlas/smoke_joblooks.py for LOOK-1, 2 and 4 to 11, with pictures at each width. atlas/smoke_jobday.py and atlas/smoke_jobsearch.py for what was there before. All with made-up records.

**Rollback target.** Older code cannot store what it drops while the two new columns are there. Put the backup from before the update back together with the older code, or take the columns why and about out of job_dropped first, as HOST.md says under New job postings. No decision or setting changes.

Saved on Today opens the canonical Saved and Ready to apply list under All jobs. The count and list use the same decisions, including a decision kept on an earlier copy. Inactive or uncertain postings stay visible and follow active ones. Going back to the regular All jobs view restores the previous search and position. Today shows the first complete next step, and a disclosure opens the rest, with the overdue and offer count available above it.
