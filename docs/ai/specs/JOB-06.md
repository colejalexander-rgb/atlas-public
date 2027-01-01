# Changing a Job Search decision

*Last edited 1 January 2027.*

*State: installed. Waits for the owner's own use.*

## JOB-06 v1

30 December 2026. Follows [JOB-04](JOB-04.md), which keeps the records, and [JOB-05](JOB-05.md), which shows them. Part of CONTINUITY-01, for roadmap G2. Requested by the owner on 30 December 2026. Owner acceptance is pending.

**Outcome.** Under Apps > Job Search the owner changes what they decided about a posting, from its row or from its opened view, with the stages and rules of the older app. Every change is kept with its history and can be undone. An import never replaces it silently.

**Starting point.** Code: 90a8862. The page only shows decisions. An import with --update puts the copy's value over any other.

**Affected files.** atlas/job_search.py, atlas/job_records.py, atlas/job_search_import.py, atlas/recovery.py, atlas/index.html, their tests, atlas/smoke_jobsearch.py, jobs/README.md, the guides in Human Read-Me.

**Exclusions.** No fetching, no rating, no AI or network call, no drafted application, no sending, no reminder, no new sign-in or permission. Nothing goes back to the older app, which keeps running. The contact field of the older app stays out, as JOB-04 agreed. The older app's list of sites to watch and its job titles are settings and not decisions.

**What the older app does.** A decision has one of ten stages, and any may follow any. The time of applying is set the first time a posting becomes Applied and stays. A note is added below the earlier ones with its day and never changes them. Applied can carry the resume that was sent and a day to follow up. Not interested can carry reasons, which experience is missing, and a note. It keeps them as an answer, unless the only reason is that the posting is closed. The reason Not this company hides every posting of that employer. An answer can be taken back, and then the posting stays Not interested. An employer can be hidden and shown without a posting being dismissed.

1. DECIDE-1. The owner can save a posting, mark it applied, give it any of the ten stages, set or empty the next step, its day and the resume sent, and add a dated note, by the rules above. From a row, Save and Applied take one press, and Not interested opens the posting at its reasons. Example: Applied on 10 December, then Interview, then Applied again. The time of applying is still 10 December.
2. DECIDE-2. Not interested takes the older app's nine reasons, with which experience and a note, or nothing at all. Hiding an employer, showing it again and taking an answer back work as above. Showing an employer again keeps the other reasons of an answer that has some. Example: an answer with the reasons Pay too low and Not this company keeps Pay too low.
3. DECIDE-3. The opened posting lists each change made in Atlas with its time. Undo takes back the last one and puts back exactly what was there, also when that was no decision. It can be repeated down to the first. A change that a later one from another posting builds on is not undone before that one. An undone change stays in the list, marked as undone.
4. DECIDE-4. A decision or answer the owner changed in Atlas wins over every import, with and without --update. Everything else is imported as before. The importer names each one that was kept. When the older app changed the same one too, the page says what the older app holds and that Atlas kept the owner's, and a filter finds those postings. Undoing the owner's changes then takes the older app's. A change that was undone no longer holds an import back.
5. DECIDE-5. A repeated press, or a second try after a lost answer, counts once. A change from a view that is out of date is not saved and says so: what was typed stays, the rest shows what Atlas holds now, and saving again puts only the typed parts in. The page reports a save only when Atlas confirms the request.
6. DECIDE-6. A posting that repeats another one has one decision. When it is kept on another copy, the change goes there and the page says so.
7. DECIDE-7. Only the owner's sign-in can change or read any of this. No request log, audit text, address or browser storage holds a note, a reason, a name or a stage. Text that looks like a password or key is refused without repeating it. A recovery copy holds the decisions, their history and what an import kept.
8. DECIDE-8. At 320, 390, 768 and 1440 pixels in both themes nothing scrolls sideways, every control has a label and is at least 44 pixels high, and touch and the keyboard reach all of it. After a change the keyboard stays where it was, or goes to Undo when the row is gone. What is typed about one posting is still there after opening another.

9. DECIDE-9. A decision or undo returns its resulting revision with the count. A replay returns that same receipt. The audit keeps the count alone. Following a lost reply, the owner can retry with the original request ID and version. A matching stage or a changed version alone cannot confirm a write. A quick Undo belongs only to a confirmed change still current at refresh, and Atlas refuses it if the revision has since moved.

**Different from the older app, on purpose.** Atlas can undo, and it has a history. A next step, its day and the resume can be emptied. The resume is typed, with the names already used as suggestions, because its list of names is private. The day of a note is the day on the owner's device, and Atlas refuses one that is more than a day off.

**Rollback target.** Revert the implementation commit. The decisions stay in Atlas as they were last changed. The two new tables stay unread.

## JOB-06 v2

30 December 2026. A task on the owner's desktop runs the import with --update every morning. It has to go on working after a decision was changed in Atlas, without a new flag. Outcome, starting point, files, exclusions, rollback and the differences from the older app are those of version 1.

1. DECIDE-1. As version 1.
2. DECIDE-2. As version 1.
3. DECIDE-3. As version 1.
4. DECIDE-4. As version 1, and:
   - The older app's decisions and answers are taken only for postings the owner has not touched in Atlas. For a touched one, or another copy of it, a new or changed decision or answer waits beside the owner's. When the last of the owner's changes there is undone, what waits is taken.
   - `job_search_import.py COPY.db --url ADDRESS --update` ends well as long as nothing else is wrong. New and changed postings and ratings come in. It prints how many decisions and answers were kept. Example: the owner sets one posting to Interview, and the older app then sets it to Rejected, sets another to Closed and finds a third. Atlas holds Interview, Closed and the third, and one was kept. The next morning's update does the same again.
5. DECIDE-5. As version 1.
6. DECIDE-6. As version 1.
7. DECIDE-7. As version 1.
8. DECIDE-8. As version 1.
