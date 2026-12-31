# Overdue and due-today follow-ups

*Last edited 31 December 2026.*

*State: practice. Waits for the owner's decision on the demo.*

## JOB-02 v1

28 December 2026. Issue #17, roadmap G2 and PILOT. Proposed by ChatGPT in #17 and written by Claude. This is the proposed scope. Owner acceptance is pending and is recorded separately.

**Outcome.** In the Job Search view Cole sees which follow-ups are already late and which are due today, for a stated date, without opening each job.

**Starting point.** Code: 83f6c2ff3060. `Tracker.summary(asof)` returns one combined list, `followups_due`, with everything due on or before the date. The portal shows that list and its count. Nothing separates late from today.

**Affected packages.** jobs/report.py, jobs/jobsearch.py (date check only), their copies in atlas/adapters/jobsearch, atlas/appviews.py, atlas/index.html, and their tests. No new dependency. No stored data changes.

**Date meaning**

- The as-of date is supplied by the caller. The device clock and time zone are never read.
- Overdue means a follow-up dated before the as-of date. Due today means dated on it. Later dates appear in neither group.
- Dates are calendar days written YYYY-MM-DD. Python also reads forms such as 20261228, which sort wrongly as text and would hide a due follow-up. Those forms are refused when an event is recorded and when a date is asked for.

**Which event counts**

- The last recorded follow-up date for a job counts, in order of recording, not by the event's own date. This is the existing rule.
- A stage change without a new date leaves the follow-up as it was. `done` clears it.
- A job whose last stage is offer, rejected, withdrawn or closed has no follow-up.
- Every item in the combined list is in exactly one group, in the same order.

**Exclusions.** No real applications, messages, reminders, calendar entries or personal exports. No date picker in the portal. No change to stages, scoring, the combined list or weekly response rates. Follow-up dates already stored in another form are not converted, since only sample data exists.

**Sample change.** The portal sample has one follow-up. Two are added on jobs not applied for: one dated the day before the sample date and one the day after. The combined count goes from 1 to 2. This changes the sample, not the rule.

1. JOB-1. This spec is committed alone, before any code. The checker names that commit as the baseline and refuses a record when the text differs from it. The register has a JOB-02 row, and the example record can be checked against this spec.
2. JOB-2. With as-of 2026-12-28 and three open jobs dated 27, 28 and 29 December, expect one overdue, one due today, the third in neither, and no job twice. Moving the late one to 30 December, or marking it `done`, gives zero overdue. Closing the job due today gives zero due today. 20261228, 2026-W53-1, 2026-02-30 and an empty as-of date are refused. Repeating a request changes nothing. Closing and reopening a file database gives the same answer. Tests: jobs/test_followups.py. Existing Job Search tests pass unchanged, and jobs/ matches atlas/adapters/jobsearch byte for byte.
3. JOB-3. The portal at as-of 2027-01-04 shows Overdue 1 and Due today 1, names each job once and omits the later one. At as-of 2027-01-02 it shows 0 and 0 and says nothing is due. A malformed as-of date gets 422 and is not repeated back. Checked in Chromium at 360, 390, 768 and 1440 pixels wide in both themes, with no sideways scrolling. Tests: atlas/test_appviews.py and atlas/smoke_followups.py. Rollback is shown on a disposable copy: with the change reverted, the earlier Job Search tests pass.
4. JOB-4. Claude implements. ChatGPT compares the whole diff with this text and records findings by criterion ID. Cole decides on the demo. A record that passes for one commit is blocked for checks, review and owner decision when the commit changes.
5. JOB-5. A dated handoff gives the outcome, evidence and next step without chat history. It lists what was enforced, what stayed manual and what is missing before dashboard work.

**Rollback target.** The parent of the first implementation commit, by reverting the implementation commits. There is no data to restore.
