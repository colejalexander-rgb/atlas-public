# Job Search's two main reads keep what they worked out

*Last edited 2 January 2027.*

*State: planned. Waits for the timing on the server.*

## SPEED-05 v1

2 January 2027. Issue 236, batch J1b of issue 242, the sprint the owner queued: the picks should be on screen within 300 ms. Refines SPEED-01. Large by the rule's doubt: a kept result that misses a write would show an old status.

**Outcome.** The reads `job-search/day` and `job-search/looks` give the same answers as before, sooner.

**Starting point.** Code: fdaedb50. On the server each takes about half a second. With made-up postings about nine tenths of it is reading every posting, its facts and the words of every title, done again on every request.

**Reuse.** The note of which tables were written (LIVE-01) and SQLite's data_version, which says that another connection has committed. No new package.

**Affected files.** atlas/storage.py, atlas/job_day.py, atlas/job_looks.py and their tests.

**Exclusions.** No stored data, table or way of writing changes. No page script, setting or processor limit. Nothing is kept on disk.

1. KEEP-1. Never old. After a change to a job table by the owner, a fetch, an import or another program, and after a changed setting, the next read shows it. Writes to other tables do not throw the kept list away. Where it cannot be told what was written, the list is read anew.
2. KEEP-2. Same answers. Each read gives what it gave without the kept list: the same jobs, order and scores, also after one of them has been answered many times.
3. KEEP-3. A title once. The words of a title are searched once while the title settings stay, and again when they change.
4. KEEP-4. Memory. What is kept for 8,000 made-up postings is measured and stays under 40 MB.

**Rollback target.** Revert the merge commit.
