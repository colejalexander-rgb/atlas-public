# One page for each area, inside Atlas too

*Last edited 2 January 2027.*

*State: planned. Waits for its merge and a look on the server.*

## NOTES-02 v1

2 January 2027, issue 231. Replaces NOTES-01 and adds to what OWNER-01 sends.

**Outcome.** Atlas shows each area's page in docs/human/areas, and hands its agents the same text a coding tool reads.

**Rules**

- Atlas holds no starting statements of its own and takes no new or changed ones. Pages are corrected in GitHub.
- The update removes and rewrites nothing. What the owner wrote is shown and still goes to builders. Moving it to the private memory repository waits for the owner's yes to a key.
- Statements that Atlas wrote stay stored and are neither shown nor handed on.
- The owner's statements keep their private and secret checks.
- The Product Owner's list of what is sent gains the page, so an earlier yes no longer counts.

**Affected files.** app_notes.py, first_notes.py (deleted), owners.py, packs.py, 127-appnotes.js, the image's file list.

**Exclusions.** No key, repository write or agent switched on.

1. AREA-1. Every app of Atlas has a page, the image holds it, and Atlas answers with its exact text. Test: atlas/test_app_notes.py and tools/test_copies.py.
2. AREA-2. A builder of a ticket's job is given the page, then the owner's statements. Without a private list the statements are left out and the page is not. Test: atlas/test_app_notes.py and test_tickets.py.
3. AREA-3. A database with starting, rewritten, added and set-aside statements keeps every row through the update. Only the owner's are shown or handed on. Test: atlas/test_app_notes.py.
4. AREA-4. A Product Owner's text holds its area's page, and its yes must be given again. Test: atlas/test_owners.py and test_packs.py.
5. AREA-5. The page is drawn as text, never as markup, at 390 and 1440 pixels. Test: atlas/smoke_appnotes.py.

**Way back.** Revert. No table changes.
