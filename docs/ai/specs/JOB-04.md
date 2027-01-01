# Atlas keeps the owner's Job Search records

*Last edited 31 December 2026.*

*State: installed.*

## JOB-04 v2

30 December 2026. Part of CONTINUITY-01, for roadmap G2. Requested by the owner on 30 December 2026: import the existing apps. Owner acceptance is pending. Version 2, of the same day and before any code was committed, takes only the postings that matter. Version 1 took all of them.

**Outcome.** Atlas can hold what matters from the separate Job Search app: the postings it kept that are still active, every posting the owner decided about, what the owner decided about each, the "not interested" answers, and the saved ratings with their reasons. It also holds the private settings that the rules of JOB-03 need. An importer brings the records over from a finished copy.

**Starting point.** Code: 13f89c6. The older app is a Python program with one SQLite file. Its tables and every place that writes to them were read from its source. It never deletes a posting, so its file is large, and most of it is postings it screened out. Atlas's database is copied whole to a small cloud drive many times, so it has to stay small. The postings it kept, with their full text, still do not fit in one request.

**Affected files.** atlas/job_search.py, atlas/job_records.py, atlas/job_search_import.py, atlas/app.py, atlas/recovery.py, their tests, process/copies.py and the copies of jobs/posting.py and jobs/example_settings.json in atlas/adapters/jobsearch.

**Exclusions.** No screen, fetching, AI, schedule, new sign-in or scope. No route changes a decision yet. No real record is read, moved or kept in Git. The older app is not stopped, changed or replaced. Never taken: a resume, contact details, API keys, cookies and tokens. Also left out, by name and with a count: postings that were screened out, that are no longer active or that repeat another one, unless the owner decided about them; which resume the older app suggested, company boards it suggested, the state of its sources, and its run history.

1. STORE-1. Only the owner. Every other sign-in is refused, for reading as well. The audit list and the kept requests hold counts, never a posting, a note or a setting.
2. STORE-2. Whole and unchanged. The import takes each posting that the older app's rules kept, or that its second list of local jobs accepted, if it is active and does not repeat another. It takes every posting with a decision or a "not interested" answer, active or not, and the posting shown in the place of such a one. It takes all decisions and answers, and the ratings of the postings taken. Atlas then holds these with the same values. Each is read back and compared. Example: a note that ends in a space still does. Two values are renamed. They become "home" and "conflict", as in JOB-03.
3. STORE-3. The copy is only read. The running app's own file is refused, and so is a file with a second file beside it, a file that may lack its newest changes, a damaged one, and one that changes while it is read. No file is made beside it. A table, column or status the importer does not know is refused by name.
4. STORE-4. All or nothing, whatever the size. The records travel in parts that wait apart, where nothing reads them. One last step takes all of them or none. Stopped at any earlier point, Atlas shows what it showed before. Every row to be taken is checked before the first part is sent, and one bad row stops the import and is named.
5. STORE-5. Safe to run twice. The same copy adds nothing. A later copy that differs from what Atlas holds is refused with counts, and is taken only with a separate word for it. A copy that is older than what Atlas holds never replaces it. Nothing Atlas holds is removed because a copy lacks it.
6. STORE-6. What is left out is said with a count and the reason, and the size of what is stored is said in bytes. A note that looks like it holds a password or key is replaced by a line saying so, and the posting is named. When an answer is lost at the last step, the importer says that it is unknown whether the records were stored.
7. STORE-7. The settings come from a private file and are kept only in the database. A missing part or a wrong value is refused by name. The example settings are refused as the owner's. Without settings Atlas says they are missing and never uses the example. Settings already in Atlas are not replaced unless asked.
8. STORE-8. A recovery copy of Atlas keeps all of it.

**Rollback target.** Revert the implementation commit. The older app and its file are untouched, so nothing has to be restored. The new tables can stay unused.

## JOB-04 v3

31 December 2026. Requested by the owner on 30 December 2026: a tested way to bring the older app's past decisions and applications into Atlas, so that app can retire. Version 2 already brings them over, and [JOB-06](JOB-06.md) keeps what the owner changed since. What was missing is a proof, for the last copy, that nothing the owner decided stays behind. Outcome, exclusions and rollback are those of version 2.

**Affected files.** atlas/job_search_import.py and its test, atlas/job_search.py (the list of records also gives the owner what the older app last said of each row they changed), jobs/README.md.

- STORE-1 to STORE-8. As version 2.
- STORE-9. `job_search_import.py COPY.db --check --url ADDRESS` compares the copy with Atlas and changes nothing in either. It ends well only when Atlas holds every decision and "not interested" answer of the copy, with its posting where the copy has it. One that the owner changed in Atlas counts as held, and is named, when Atlas also knows what the copy says about it. A later word of the older app that Atlas has not taken is missing. Anything else is named and ends the command with an error. Ratings or postings that differ are counted and do not decide. It says how many decisions have contact details, which are never taken, which notes were replaced as in STORE-6, and that files beside the records were not looked at. A copy older than the last one Atlas took is refused. Example: an answer given in the older app after the last import is named as missing, and is there after one more import.

This does not switch the older app off or allow it. That stays the owner's own step.
