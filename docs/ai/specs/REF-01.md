# The code made easier to change

*Last edited 31 December 2026.*

*State: development.*

## REF-01 v1

30 December 2026. Requested by the owner that day: a review first, then a larger refactor based on it. Refines ARCH-01 and takes up its findings 3, 5 and 8.

**Outcome.** Several people and agents can work on Atlas at once without colliding, and the coming Job Search, Finance and agent pages each have a place of their own. For the owner nothing changes: the same screens, answers and records.

**Starting point.** Code: 10014e85fb3b. The review measured it. atlas/index.html holds 4,131 lines, and 26 of the last 65 changes to main edited it. 17 of 135 merges conflicted, nearly all in hand-kept lists, in the joined guide's mark or in the page. 48 modules cannot be loaded unless app.py is loaded first. atlas/job_search.py keeps the tables, the import, the list, the decisions and the routes.

**Affected files.** atlas/, verify.py, process/, Human Read-Me/combine.py, the image's file lists and the documents that name a moved place.

**Exclusions.** No new feature, screen, route, permission or stored field. No folders for the modules and tests of atlas/: 186 files load each other by name and about 800 places in the documents point to them. No shared client for outside requests, because each keeps limits of its own on purpose. Faults the review found are corrected in pull requests of their own, never inside a move. Nothing is installed on the owner's computer.

1. REF-1. The page is kept in parts by area, and Atlas serves the same page as before to the byte, with one style block, one script and the same script hash. The checks in Node read the same joined page. The image holds every part, and a part with a wrong name fails a check.
2. REF-2. Opening the database has a module of its own that needs no other part of Atlas except the settings. The lock and the setup state exist once. The tables, their order, the routes and the description of the API are the same as before, on a new database and on an older one.
3. REF-3. Job Search is split by responsibility: records, list, decisions and import, loaded in one direction. Moved functions are unchanged. The same made-up import, decisions, undo and fetch give the same answers and rows as before.
4. REF-4. A browser check is found by its name, not by a list. The modules stand one group to a line and the background loops in a list. The joined guide carries a mark per page, so that changes to two pages merge. The checks that run are the same ones as before, and an outdated guide still fails.
5. REF-5. Code repeated across the parts of the page is shared, code nobody uses is removed, and each area forgets its own private records on leaving. The page draws the same and leaves nothing private behind.

**Rollback target.** Revert the pull request of the step. No data is involved.
