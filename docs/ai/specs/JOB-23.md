# Job Search with room for the jobs, and its settings in one place

*Last edited 1 January 2027.*

*State: installed. Waits for a week with the owner's own records.*

## JOB-23 v1

31 December 2026. The owner looked at Job Search on a desktop and found no settings tab, and a screen that needs a redesign. Follows [JOB-12](JOB-12.md) to [JOB-22](JOB-22.md) and [OWNER-01](OWNER-01.md). Refines G2 and [DESIGN.md](../DESIGN.md). Owner acceptance is pending.

**Outcome.** On a desktop the owner sees the picks and the job that is open side by side, with its buttons on the first screen. Everything about Job Search that can be changed on a page is under one tab, Settings. Until now the limits and the places were buttons on some views, the answers were inside the page for applying, and one job at a time had a view of its own.

**Starting point.** Code: b505118c4562.

**Affected files.** New: one page script, one style and atlas/smoke_jobset.py. Changed: the page scripts and styles of Job Search, the line in 160-apps.js that lists its parts, and their browser checks.

**Exclusions.** No table, permission, request, source or AI is new, and no address of Atlas changes. The frame around the apps is another change. What has no page yet stays that way: the local jobs, the drive to each town and the list of hidden employers. They follow in a spec of their own.

1. VIEW-1. The tabs are Today, Applied, All jobs and Settings, in this order. JOB-31 adds Resumes before Settings. Decide, of JOB-12, is a part of Today. Where a page belongs to a tab, such as adding a job, that tab stays marked.
2. VIEW-2. Where the app is at least 900 pixels wide Today shows the picks and what to do next at the left, and the open pick beside them. Pressing another pick opens it there. On a narrower page the picks show first, a press opens one in their place, and All picks leads back. The width that counts is the app's own, as the agents can stand beside it.
3. VIEW-3. On a desktop of 1440 by 900 pixels the open pick shows its title, rating, buttons, and what it asks beside what the owner has, without scrolling. The keys S, A, X and L work wherever a pick shows. The rules of DAY-3 and DAY-4 for presses, Undo and the first moment of a new job stay.
4. VIEW-4. The rating is a ring with its number. The drawing of DAY-7 goes, as the list says the same in less room. A line on Today and Applied has the counts, when Atlas last looked, how much was new and how many sources failed. It leads to Fetching in the settings.
5. VIEW-5. Applied has the applications, and beside or below them what gets answers (JOB-19), which had a page of its own.
6. VIEW-6. All jobs starts with the search and the jobs. What it says about where the list comes from is in a fold at the end. A failed reading, an incomplete copy and decisions that differ from the older app stay in sight above the list.
7. VIEW-7. Settings is the last tab and has the parts Your limits, Employers, Searches, Fetching, Answers for applying and Product Owner. On a wide page they stand at the left with the open one beside them. On a narrow page the list comes first and All settings leads back. Every link elsewhere to one of them opens that part.
8. VIEW-8. Each part keeps the rules of its own spec, such as trying the limits before they are saved. What was typed and not saved stays when another part or tab is opened. The answers for applying are the same form in Settings and on the page for applying, with the same text in it.
9. VIEW-9. Settings can be opened before Atlas holds any posting, so that the first fetch can be set up there.
10. VIEW-10. The number of tickets of the Product Owner that wait for the owner stands on the Settings tab.
11. VIEW-11. At 320, 390, 768, 1440 and 1920 pixels in both themes nothing scrolls sideways, every control has a label and is at least 44 pixels high, and the keyboard is not lost when a pick, a part or a tab is opened.

**Checks.** atlas/smoke_jobset.py for VIEW-1 to 3 and 6 to 11. The earlier browser checks of Job Search go on for the rules that stay. All with made-up records.

**Rollback target.** Revert the implementation commit. Nothing stored changes.
