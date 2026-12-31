# Towns, local jobs and hidden employers under Settings

*Last edited 31 December 2026.*

*State: installed. Waits for a look with the owner's own settings.*

## JOB-26 v1

31 December 2026. The owner asked that Job Search has settings where everything can be changed, saw the first ones (JOB-23) and said yes to these three. Follows [JOB-06](JOB-06.md), [JOB-13](JOB-13.md), [JOB-22](JOB-22.md) and [JOB-23](JOB-23.md). Refines G2 and CONTINUITY-01.

**Outcome.** The owner changes the drive to each town, what counts as a local job, and which employers stay hidden, on three pages under Settings. Until now the first two took a file and a command on the PC, and a hidden employer could be shown again only from one of its postings.

**Starting point.** Code: 782372e, the pull request of JOB-23, on which this one stands. The drives and the local part are in the Job Search settings, which are saved whole with a revision. A hidden employer is a "not interested" answer with the reason "company".

**Affected files.** New: atlas/job_options.py, atlas/test_job_options.py, atlas/smoke_joboptions.py, one page script and one style. Changed: atlas/app.py (one more module), atlas/job_fetch.py (what a changed drive means for jobs found before, and a local list with every kind off), the settings page, the guides.

**Exclusions.** No new table, permission, source, outside request or AI. No map service works out a drive: the owner types the minutes. Not on the page: the weights of the two ratings, rules that are patterns, the states to move to, staffing agencies and the other names of an employer. They stay in the settings as they are.

1. OPT-1. Towns. The page lists every town with its minutes, one way, by name. A town can be added, changed and taken away, and whether a town that is not on the list counts as too far can be switched. At least one town stays, each once whatever its capitals, with whole minutes.
2. OPT-2. Towns that are missing. The page names up to twelve towns of the home state that open postings name and the list lacks, with the number of jobs, the most first. One press puts a town into the form, and the owner types its minutes.
3. OPT-3. Local jobs. The page shows the lowest and the good pay an hour, the furthest drive, whether part-time counts, the kinds of work with their titles, each of which can be switched off, words that leave a title out and employers to leave out. A kind can be added and taken away. When the settings have no local part yet, the page starts one: with the pay, the drive and one kind Atlas has what it needs, and the weights are those of the older app. With every kind off no local job is looked for. One kind has to stay.
4. OPT-4. Only what is shown changes. Everything else in the settings stays as it was, to the letter. A rule that is a pattern is kept, counted and named as not changeable here.
5. OPT-5. From when it counts. The page says it: new postings are judged by it from the next fetch, and what Atlas found before gets its new drive then, also when it is too far now or nothing rates it. A posting that the older app brought keeps the drive that app gave it. A job of the main list in a town that was taken away is left out of the picks while towns that are not on the list count as too far. A local job there stays, with its drive unknown.
6. OPT-6. Hidden employers. The page lists each once, by name, with the day it was hidden and how many jobs of the list that hides now. One press shows it again, and one more press, Undo, hides it again. An employer can be hidden by typing its name, also when Atlas holds no job of it. The other reasons of an answer stay when its employer is shown again. A later copy of the older app does not bring back what was changed here.
7. OPT-7. Nothing is lost or doubled. A press whose answer is lost counts once, and the page says that it may be saved or not. When the settings were changed elsewhere nothing is overwritten, and what was typed stays. A save on one of these pages, or of the limits, that was answered does not make the others say that they were changed elsewhere. The last save of towns or local jobs can be taken back while the page is open, but for the one that starts the local part, whose kinds can be switched off. An employer that was hidden from a posting can still be undone from there.
8. OPT-8. What does not fit is refused in plain words, and nothing is saved: a lowest pay above the good one, a kind without a title, a word that would match any title. An odd entry that the settings held before does not keep the owner from changing another.
9. OPT-9. Only the owner's sign-in reads or changes this. No address, log, request record or browser storage holds a town, a word, an employer or a number of it. Words go in as text.
10. OPT-10. At 320, 390, 768, 1440 and 1920 pixels in both themes nothing scrolls sideways, every control has a name and is at least 44 pixels high, the keyboard keeps its place, and what is typed stays while another part is open.

**Checks.** atlas/test_job_options.py for OPT-1 to 9. atlas/smoke_joboptions.py for OPT-1 to 3, 5 to 8 and 10, with pictures at each width. All with made-up records.

**Rollback target.** Revert the implementation commits. The settings keep the shape they have, so what was changed stays and still fits.
