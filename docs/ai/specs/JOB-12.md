# A few jobs a day, one at a time, and where each application stands

*Last edited 1 January 2027.*

*State: installed. Waits for the owner's own use.*

## JOB-12 v1

30 December 2026. The first of five parts of the plan for Job Search, which the owner accepted on 30 December 2026 for now, after calling the plain list lacking. Follows [JOB-05](JOB-05.md), [JOB-06](JOB-06.md) and [JOB-09](JOB-09.md). Refines G2 and CONTINUITY-01. Owner acceptance is pending.

**Outcome.** The owner opens Apps > Job Search and sees at most five jobs worth deciding about today and what to do next, decides about them one at a time, and sees where every application stands.

**Starting point.** Code: defeff2. Atlas holds the postings, ratings, decisions and their history. The page is one list of 25 at a time, with the weak matches in it.

**Affected files.** New: atlas/job_day.py, atlas/test_job_day.py, atlas/smoke_jobday.py. Changed: atlas/job_search.py (one more filter), atlas/app.py (one more module), the page and its styles, atlas/smoke_jobsearch.py, atlas/smoke_jobfetch.py, the guides. The page waits for the refactor of the page code.

**Exclusions.** No new source, outside request, AI, sending or automatic decision. No new table, permission or stored text. No resume choice, saved answers, editing of limits or written follow-up notes (part 2). No interview page, offer comparison, Finance figure or results (part 4). Nothing changes for other sign-ins.

1. DAY-1. At most five a day. A pick has no decision, repeats no other posting, is still listed, has a rating and is not rated "skip". "Apply" goes before the rest, then the better rating, then the newer. One employer has at most one pick at a time. What the owner decided today counts against the five, and taking it back frees the place. When the five are done the page says so, and the owner can ask for five more. Example: with two decided today, three are shown.
2. DAY-2. A "Not interested" reason teaches the picks, by fixed rules that the page names. For 90 days after the answer, unless it is taken back: Pay too low leaves out jobs whose highest known pay is no more than the highest pay refused that way. Too senior for me leaves out jobs marked senior. Location or commute leaves out the same place. Not the kind of work I want, given three times for one kind, leaves out that kind. Each rule says how many jobs it left out. They stay in the list. Pay that is not known is never a reason.
3. DAY-3. One job at a time. It shows the pay beside the owner's lowest, the years asked beside the owner's years, which known skills the posting names and which are missing, the commute, the rating's reasons for and against, and the whole posting on demand. What is not known says so. It says that fixed rules read the posting and can miss what it asks. Where the app is under 700 pixels wide, the open job first shows its title, employer, place, pay or that it is unknown, and one matching and one missing requirement. The rest of the comparison is behind Compare requirements, which is open on a wider page (1 January 2027). The way to the original and the remark on fixed rules stay in sight. Get ready to apply looks unlike I applied. Save, I applied, Not interested and Later each take one press, or two for Not interested with a reason, and the next job follows. The keys are S, A, X and L, and they do nothing while a field is being typed in. Every one but Later can be undone, by the rules of JOB-06. Later only moves the job to the end until the page is read again.
4. DAY-4. I applied sets a next step, Follow up, on the day a week later, and says so. The original opens apart from Atlas. Atlas sends nothing.
5. DAY-5. Where each application stands. Every posting from Applied on has a line with what is known: when it was sent and each later stage with its day. A stage from the older app has only the day it was last changed, and is marked so. Open ones come before ended ones. Seven days without an answer, a later change or a next step still to come is called quiet.
6. DAY-6. What to do next. Late steps first, then offers without a step, today's steps, quiet applications, then steps of the coming seven days. Each opens its posting.
7. DAY-7. The way through. Today shows how many postings Atlas holds, how many are worth a look and undecided, and how many were applied to, answered and offered. An answer is a recruiter screen, interview, offer or rejection, as in JOB-01. A drawing places the picks around the owner: the better the rating, the nearer. The same picks are a list for the keyboard and for a screen reader.
8. DAY-8. The list hides what is rated "skip" or was dropped, says how many, and shows them with one press. A search or another status than undecided looks through all. What a filter leaves out is never called missing.
9. DAY-9. Only the owner's sign-in reads any of this, and reading changes nothing. No address, log or browser storage holds a reason, a note, a name or a stage. What a posting says goes in as text.
10. DAY-10. No records, no settings, no picks, an old copy and a lost connection each say what is wrong and what helps. A press whose answer is lost counts once.
11. DAY-11. At 320, 390, 768 and 1440 pixels in both themes nothing scrolls sideways, every control has a label and is at least 44 pixels high, and the keyboard reaches all of it and is not lost after a decision.

**Different from the sketch, on purpose.** What needs a later part is left out and not shown as if it worked: the resume and answers to copy, the note for a follow-up, the interview page, the offer comparison, what to earn, and Results.

**Checks.** atlas/test_job_day.py for DAY-1, 2, 4, 5, 6, 7 and 9. atlas/smoke_jobday.py for DAY-3, 4, 7, 8, 10 and 11, and pictures at each width. All with made-up records.

**Rollback target.** Revert the implementation commit. No table or stored value changes, so decisions made on the new pages stay.
