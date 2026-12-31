# A weekly look at the direction of the job hunt

*Last edited 31 December 2026.*

*State: off. Waits for the loop's step for drafts, the first real job and the owner's yes.*

## JOB-25 v1

31 December 2026. The second part of the plan named in [JOB-24](JOB-24.md). Follows [JOB-19](JOB-19.md) and [JOB-20](JOB-20.md). Refines [OWNER-01](OWNER-01.md): beside its one run a day, the Job Search Product Owner may have one career review a week. Owner acceptance is pending.

**Outcome.** Once a week the owner reads a short note on which kinds of jobs, search words or skills to try or drop, with the numbers behind each suggestion.

**Starting point.** Code: ea01a5ff9fa0. JOB-19 counts what gets answers. The Product Owner reads what changed each day and is off.

**Rules**

- A suggestion changes nothing. Only the owner changes a search or a limit.
- The review has its own yes for its own list of what is sent. The yes to the daily look does not cover it, nor the other way round.
- No resume text, saved answer, note, wish about pay or reason for a refusal is sent. The name of a resume is sent without the owner's name and contact details, and not at all until the owner has saved that name for drafts.

**Affected files.** Changed: atlas/owners.py, atlas/packs.py, atlas/job_results.py, atlas/fake_provider.py, atlas/recovery.py, their tests, later the Job Search page.

**Exclusions.** No second agent, no new connection, no change to a search by itself. The pretend AI only, until the owner's own yes.

1. CAREER-1. Its own yes. Without it no review runs, whatever else is on. When its list changes, it stops until a new yes. Test: atlas/test_career.py.
2. CAREER-2. When. At most one good review in seven days of the owner's calendar, not before the chosen hour, and none when nothing changed since the last. It does not take the place of a daily look and leaves its notes as they are. The two never run at once, and what it uses counts in the agent's share. Test: atlas/test_career.py.
3. CAREER-3. What is sent. Only the listed fields, tested with a record that fills every field. The page shows the exact text. Test: atlas/test_career.py.
4. CAREER-4. Few applications. Below 15 applications old enough to judge, only suggestions that name a skill on the list are kept, and the review says how many others were left out. The note is kept as it is written, so it can still say more than the numbers allow. Test: atlas/test_career.py.
5. CAREER-5. Numbers. A number, also one in words, that was not in what Atlas sent is marked. At most three suggestions. An answer in another form changes nothing. Test: atlas/test_career.py.
6. CAREER-6. Allowance. As DRAFT-5. Test: atlas/test_career.py.
7. CAREER-7. Copies. In a restored copy its yes is gone. Test: atlas/test_recovery_tables.py.
8. CAREER-8. On the page. It stands above "What gets answers", and each suggestion leads to the setting it would change. Test: atlas/smoke_career.py, with the page part.

**Rollback target.** Take back its yes, then revert the implementation commits. Reviews stay stored and are ignored.
