# A posting the older app no longer brings leaves the open list

*Last edited 31 December 2026.*

*State: installed. Waits for a look at the first daily import.*

## JOB-15 v1

31 December 2026. Follows [JOB-04](JOB-04.md), [JOB-07](JOB-07.md) and [JOB-12](JOB-12.md). Refines G2 and CONTINUITY-01. A fault found in the review of Job Search. Owner acceptance is pending.

**Outcome.** The list and the daily picks no longer offer postings that the older app has closed or screened out. Nothing is deleted, and what the owner decided stays where it shows today.

**Starting point.** Code: 66b9a4a. A copy holds the active postings the older app kept and those the owner decided about. One that it closes or screens out later is simply absent, and Atlas goes on calling its row active. A company board that is searched by words, or not read whole, never closes anything and has no limit, so a posting from it stayed active after 400 days.

**Affected files.** atlas/job_store.py, atlas/job_copy.py, atlas/job_list.py, atlas/job_search.py, atlas/job_day.py, atlas/job_fetch.py, atlas/job_search_import.py, atlas/recovery.py, their tests, words in atlas/page/script/200-jobsearch.js and the guides.

**Exclusions.** No new source, outside request, AI or sign-in. No change to what a copy takes or to the older app. No decision, history, posting or rating is written or deleted by a mark. A posting that is known to be closed stays in the list and says so, as JOB-05 has it. The limit of the remote boards and of LinkedIn and Indeed stays as agreed.

**Data.** One new table, `job_signs`: for a posting, when a fetch last found its job, and the date of the first copy that no longer held it. The rows of the older app keep their shape, so a copy is still read back and compared field by field.

1. GONE-1. One answer. One function says whether a posting is open, and if not whether it is closed or has left the copy. The list, the search, the picks and the due steps all use it.
2. GONE-2. Left the copy. When an import is complete, every posting that a copy once gave and that is absent from this one is marked with the date of this copy. That is not the same as closed, because the older app may have screened it out. A copy older than the newest one Atlas took marks nothing and takes no mark away. An import that is refused changes no mark.
3. GONE-3. What Atlas saw itself counts. A posting whose job a fetch found in the two days before the copy was written, or since, is not marked. Two days, because Atlas fetches about twice a day and one failed run should not hide a posting that is there. A posting that only Atlas ever found is never marked.
4. GONE-4. Where they are. A marked posting without a decision leaves the list, its counts and the picks. The filter "Left the older app's copy" shows them with their number, a search by words finds them, and the opened posting says since when. A posting with a decision, an application or an answer of the owner's, on any of its copies, shows wherever it shows today and says the same.
5. GONE-5. They return by themselves when a later copy holds them or a fetch finds the job again, also under another ID. Their decision, history and rating are as before.
6. GONE-6. A half-empty copy hides nothing. When at least five postings would be marked and they are more than a third of those marked and brought together, or the copy brings no posting at all, none is marked. The command and the page say how many are missing. If the copy is right, the same command with `--accept-missing` marks them.
7. GONE-7. Boards that are not read whole. The reader of each board says whether a posting missing from it has closed. Where it has not proved that, a posting that a fetch once found there is marked as no longer listed after 30 different days on which the board was read and did not show it. A day without a successful read does not count. An answer with nothing in it is no read. A posting listed again is open again. Where two employers in the lists cannot be told apart, nothing is marked, as in JOB-11.
8. GONE-8. One failed write does not end a run. If the notes of one source cannot be stored, the other sources are still read, and the notes are stored with the next source or at the end. A time that lies more than a minute ahead of the clock, left by a clock that was wrong, no longer holds back a fetch.
9. GONE-9. The records there are now go on working. An Atlas from before this opens with every posting shown as it was, and nothing has to be imported again for that. It cannot know which postings the last copy lacked, so those are marked by the next daily import, or by the same copy once more. A backup, a restore of Job Search alone and one from a backup made before this keep or start without the marks. `--check` and `--compare-ratings` answer as before and change nothing.

**Known limits.** A posting that the older app still calls active although it has not seen it for a long time comes in as active with each copy. A posting of an employer that is taken off the owner's list is read no more, so nothing closes it. A posting that only the older app reads and closes is marked with the next copy, not at once.

**Checks.** Tests with made-up records for each criterion, written to fail on the starting point. A second reader before the merge, because it changes stored data.

**Rollback target.** Revert the implementation commit. Every posting then shows as before, and the new table can stay unused.

## JOB-15 v2

31 December 2026. After an independent reader compared version 1 with the code and tried it. Outcome, affected files, data, checks and rollback target are those of version 1, and so are the exclusions but for one: a posting known to be closed stays in the list and says so only until the older app's copy lacks it too. Then neither app has it, so without a decision it leaves the list like the others. Owner acceptance is pending.

1. GONE-1. As version 1.
2. GONE-2. As version 1.
3. GONE-3. As version 1.
4. GONE-4. As version 1. It holds for closed postings too, and the opened posting says both.
5. GONE-5. As version 1.
6. GONE-6. A half-empty copy hides nothing. Only open postings without a decision are counted, because only they can be hidden by mistake. When at least five of them would be marked and they are more than a third of those marked and brought together, or the copy brings none of them, nothing is marked. A copy without any posting never marks anything. The command and the page say how many are missing. If the copy is right, the same command with `--accept-missing` marks them. Example: 40 decided postings and 20 open ones, and a copy that lacks all 20. They stay.
7. GONE-7. As version 1, and the last time either app saw the job counts, whichever is later. The date that a copy brings never makes a posting look longer unseen than Atlas's own fetch knows. The 30 days of the remote boards, LinkedIn and Indeed are counted from the same time. Example: a fetch saw a job yesterday, and the copy says that the older app saw it last five days ago. One reading without it closes nothing.
8. GONE-8. As version 1.
9. GONE-9. As version 1. The comparison after an import and `--check` count a posting that Atlas keeps closed by GONE-10 as the same.
10. GONE-10. Closed stays closed. When a fetch has closed a posting and a copy still calls it active, Atlas keeps it closed, with and without `--update`, unless the older app saw it later than the readings that closed it: after the one that proved it closed, or within the 30 days that were counted. Everything else of the row is taken as before. A fetch that finds it again opens it.

**Known limits.** Those of version 1, but the first no longer holds for a posting that a fetch has closed. A posting that Atlas closed before this version is opened once more by the next copy and closed by the next fetch. A sighting noted while the clock was wrong and ahead counts until that time has passed or the job is found again.
