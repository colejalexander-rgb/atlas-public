# A job that is listed again

*Last edited 31 December 2026.*

*State: installed. Waits for the owner's own use.*

## JOB-17 v1

31 December 2026. The rest of the third part of the plan for Job Search, which the owner accepted on 30 December 2026. Follows [JOB-07](JOB-07.md), [JOB-12](JOB-12.md) and [JOB-15](JOB-15.md). Refines G2 and CONTINUITY-01. Owner acceptance is pending.

**Outcome.** A job that closed and is listed again under a new ID is offered again, and the page says that it was listed before and since when. Until now it was never offered.

**Starting point.** Code: 642bd1a with 2a2d0c3 (JOB-15). When a fetch finds a job whose earlier posting has closed, it stores the new posting as a repeat of the closed one. The picks leave out both: the first is closed and the second is a repeat. Where the older app found a link closed, the new posting is not even stored.

**Affected files.** atlas/job_list.py, atlas/job_fetch.py, atlas/job_day.py, atlas/job_add.py, atlas/job_store.py, atlas/job_talks.py, atlas/job_results.py, atlas/job_search.py, page scripts 200 and 201, atlas/test_job_again.py and atlas/smoke_jobagain.py, both new, and the guides.

**Exclusions.** No new table, source, request or AI. No decision is written or taken back. No judgement of an employer that lists a job often. A posting that opens again under its old ID is offered as before and gets no label, because Atlas does not keep when it was closed. What a posting repeats is not rewritten.

1. AGAIN-1. One stands for the job. Postings with the same employer, title and place, by the rules of JOB-07, are one job, also when an import brings one that repeats no other. A posting without an employer's name is joined with none. When no posting shown for a job is open, one of them has closed and a repeat is open, that repeat stands for the job: the picks offer it by its own rating, place and pay. With several open ones it is a rated one that was found first. A job is never offered twice.
2. AGAIN-2. What the owner decided holds, whichever posting of the job it is on and whatever the next copy of the older app brings. A job that was refused, saved, applied to or hidden keeps that when it is listed again, and is not offered again.
3. AGAIN-3. The label. The pick, the list and the opened posting say "Listed again" with the day the job was first found, when the open posting was found after the closed one was last seen. A repeat that was open all along says nothing of the kind. The opened posting that closed leads to the one that has not, and says so.
4. AGAIN-4. A fetch stores a job listed again once. When the job is open under any ID it is not stored once more, and its full text is not asked for again. A link that the older app found closed or broken no longer hides the new posting. The fetch counts such a job among the new postings.
5. AGAIN-5. Closed stays closed. Finding a job under a new ID does not open its earlier posting, in Atlas or by the next copy of the older app (GONE-10).
6. AGAIN-6. When the owner decides about the open repeat, the Applied list, the next steps and the page of the application lead to that posting, with its own text and link, also after it closes. So does an application to a job that was saved before its first posting closed. When the first posting opens again, the list leads to that one, as in JOB-12. The due steps on Today do the same. Each application keeps its own line and its count, whatever is decided later about another posting of the job. Of two decisions on copies that were listed at the same time, the one on the posting shown for them counts, as in JOB-12. A posting without a decision of its own takes one that was sent, or else the last.
7. AGAIN-7. Adding a job by its link (JOB-16) meets the same rule: a job that is open under another ID opens that one, and one whose earlier posting closed is added as listed again.
8. AGAIN-8. How soon the owner applied (JOB-19) counts from this listing, not from an earlier one that had closed. Records held today work without another import or fetch, and only the owner's sign-in reads them.

**Known limits.** Two real openings with the same employer, title and place count as one job, so one can be called listed again although it was there all along, and a no to one holds for both. On a board that is searched by words, a job seen under a new ID keeps its earlier posting open, as JOB-15 has it, so the new one is not stored and only the old link shows.

**Checks.** atlas/test_job_again.py for AGAIN-1 to 8, atlas/smoke_jobagain.py for the label and the way to the open posting. All with made-up records. An independent reader before the merge.

**Rollback target.** Revert the implementation commit. Postings stored meanwhile stay as repeats.
