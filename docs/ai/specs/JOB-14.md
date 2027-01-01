# Apply with the closest resume, answers to copy and a follow-up note

*Last edited 31 December 2026.*

*State: installed. Waits for the owner's own use.*

## JOB-14 v1

31 December 2026. The second half of the second part of the plan for Job Search, which the owner accepted on 30 December 2026. Follows [JOB-06](JOB-06.md), [JOB-09](JOB-09.md), [JOB-12](JOB-12.md) and [JOB-13](JOB-13.md). Refines G2 and CONTINUITY-01. Owner acceptance is pending.

**Outcome.** From a job the owner opens one page that says which resume to send and why, holds the answers that forms usually ask for, ready to copy, and leads to the original. After the owner sent it, the same page keeps the posting as it read that day and has a follow-up note ready.

**Starting point.** Code: a3d26f0. Atlas knows only word counts of each resume, never its text. A decision already holds the name of the resume sent and the next step. The text of a posting can change with a later copy.

**Affected files.** New: atlas/job_apply.py, atlas/test_job_apply.py, atlas/smoke_jobapply.py, one page script and one style. Changed: the one place where a decision becomes Applied, atlas/app.py, atlas/recovery.py, the pages of JOB-12, verify.py, the guides.

**Exclusions.** Atlas sends nothing, fills in no form and signs in nowhere. No AI, no outside request, no resume text and no change to a resume. No reading of email. No interview page or offer comparison (part 4).

1. APPLY-1. Which resume. The closest of the owner's resumes by the word counts and weights of the rating (JOB-09) is chosen, and the owner can take another or type a name. The page names skills that the posting asks for and this resume has, and those that only another of the resumes has. It says when two are about as close, and when nothing can be compared.
2. APPLY-2. Answers. The owner keeps questions and answers of their own, up to 40, and copies each with one press. Four usual questions stand there to begin with, without answers. An answer that is empty cannot be copied.
3. APPLY-3. I sent it marks the job as applied, with the resume that was chosen and a follow-up a week later, as one change that Undo takes back.
4. APPLY-4. The posting is kept as it read when it was first marked as applied, wherever that was pressed: title, employer, place, pay, address and text. A later copy or fetch does not change it. After Undo it is no longer shown, and marking the job again keeps a new one. An application from before this has none, and the page says so.
5. APPLY-5. The follow-up note is made from the owner's own wording, with the title, the employer and the day filled in. It can be changed before it is copied. I sent the note adds a dated line to the notes and sets the next follow-up a week later. The next steps and the quiet applications on Today lead here.
6. APPLY-6. Answers and wording are saved whole with a revision. What another tab saved is never overwritten, and what was typed stays. A press whose answer is lost counts once. Something that looks like a password, token or key is refused.
7. APPLY-7. Only the owner's sign-in reads or changes this. No address, log, request record or browser storage holds an answer, a note or a kept posting. Backups and the recovery of Job Search alone hold them.
8. APPLY-8. What a posting says goes in as text, also in a note. When copying fails, the text is selected and the page says so.
9. APPLY-9. At 320, 390, 768 and 1440 pixels in both themes nothing scrolls sideways, every control has a label and is at least 44 pixels high, and typing is not lost when the page reads again.

**Checks.** atlas/test_job_apply.py for APPLY-1 to 7. atlas/smoke_jobapply.py for APPLY-1 to 3, 5, 6, 8 and 9 and pictures at each width. All with made-up records.

**Rollback target.** Revert the implementation commit. The two new tables stay unread. Decisions made here are ordinary ones and stay.
