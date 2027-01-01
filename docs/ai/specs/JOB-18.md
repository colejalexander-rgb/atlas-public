# Get ready for an interview and judge an offer

*Last edited 31 December 2026.*

*State: installed. Waits for the owner's own use.*

## JOB-18 v1

31 December 2026. The first half of the fourth part of the plan for Job Search, which the owner accepted on 30 December 2026. Follows [JOB-06](JOB-06.md), [JOB-12](JOB-12.md), [JOB-14](JOB-14.md), [FIN-04](FIN-04.md) and [JOB-16](JOB-16.md). Refines G2 and CONTINUITY-01. Owner acceptance is pending.

**Outcome.** When an employer answers, the page of that application holds each interview with its day, time and place, what to get ready for it, and a thank-you note afterwards. An offer stands beside the owner's lowest pay, what goes out of the owner's accounts each month and the other offers.

**Starting point.** Code: 9e20599. An application has a stage and one next step, and nothing else about an interview or an offer. Finance works out on the page what goes out each month.

**Affected files.** New: atlas/job_talks.py, atlas/test_job_talks.py, atlas/smoke_jobtalks.py, one page script and one style. Changed: atlas/job_day.py, atlas/app.py, atlas/recovery.py, the pages of JOB-12 and JOB-14, verify.py, the guides.

**Exclusions.** Atlas sends nothing, reads no email and writes in no calendar. No AI, no outside request and no practice interview. No tax calculation: what is left after tax is the owner's own share, 75% until it is changed, and the page calls the result rough. The server of Job Search never reads Finance. No change to Finance.

**Data.** Two new tables. `job_talks` holds for a decision its interviews, its offer and the next steps that this page set, with a revision. `job_ready` holds once what the owner tells and asks at every interview and the wording of two notes, with a revision. The stage and the next step stay in the decision (JOB-06).

1. TALK-1. Interviews. An application holds up to 12, each with a day, and if known a time, how it is held, how long, with whom, where, and the owner's notes. The times are the owner's own and are shown as they were typed.
2. TALK-2. The stage follows. Saving a phone screen moves an application from Applied to Recruiter screen, any other interview to Interview, and an offer to Offer. It never moves back and never reopens one that has ended. It is an ordinary change that the history shows and Undo takes back.
3. TALK-3. The next step follows. It becomes the offer's answer day, or else the next interview that is still to come. When the last one is over it becomes a follow-up a week later, unless one is set for a day to come. A next step that the owner typed is left alone, and the page says so. Today shows an interview whose day has passed as one to say how it went, not as late.
4. TALK-4. Get ready. The page lists the skills that the kept posting names, whether the resume that was sent has each, and which of the owner's own stories mention it. A skill without a story says so. The questions to ask, the posted pay and the owner's lowest stand there too. When Atlas knows no skills, it says so.
5. TALK-5. Stories, questions and wording are the owner's own, up to 30 stories and 30 questions, and are changed on the page.
6. TALK-6. The offer. Pay by the year or the hour, a yearly extra, what the owner pays each month for insurance, the share left after tax, the first day and the day to answer by. The page shows the pay in a year, how far it is above or below the lowest, about how much reaches the account each month, what goes out each month as Finance has it, and what is left. When Finance cannot say, the page says why and shows no difference.
7. TALK-7. Side by side. An offer stands beside the owner's other open offers. Other applications at an interview are named, with a note that asks for more time, ready to copy.
8. TALK-8. Notes to copy. A thank-you once an interview is over, for a week, and a request for more time are made from the owner's own wording, with the title, the employer and the day filled in. They can be changed before they are copied. I sent it adds a dated line to the notes and clears that draft only.
9. TALK-9. An answer to the offer. I accepted marks the offer, makes the first day the next step and asks nothing more about the answer. The mark can be taken back. I said no moves it to Withdrawn, and Undo takes that back.
10. TALK-10. A form changes only its own interview or the offer, also after another tab saved something else here. What was typed stays, also when its place on the page is gone or another application is opened. A press whose answer is lost counts once. Something that looks like a password, token or key is refused.
11. TALK-11. Only the owner's sign-in reads or changes this. No address, log, request record or browser storage holds any of it. Backups and the recovery of Job Search alone hold it. The Finance figures are read on the page and are neither sent nor stored.
12. TALK-12. What a posting or the owner's text says goes in as text. At 320, 390, 768 and 1440 pixels in both themes nothing scrolls sideways, every control has a label and is at least 44 pixels high, and typing is not lost when the page reads again.

**Checks.** atlas/test_job_talks.py for TALK-1 to 7, 10 and 11. atlas/smoke_jobtalks.py for TALK-1 to 10 and 12, with a pretend set of finance records, and pictures at each width. All with made-up records. A second reader before the merge, because it changes stored data.

**Rollback target.** Revert the implementation commit. The two new tables stay unread. Stages and next steps set here are ordinary ones and stay.
