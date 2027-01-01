# What a Product Owner knows about its app

*Last edited 1 January 2027.*

*State: development. Waits for its review.*

## NOTES-01 v1

31 December 2026. The first step of the plan for permanent agents, which the owner approved that day with "Yes, build it". The owner's words for the idea: "all the system does is more careful context management". Refines OWNER-01. Owner acceptance is pending.

**Outcome.** For each app Atlas keeps short statements: what it is for, which file does what, what must stay true, what the owner said and what is open. The owner reads and corrects every one. Whoever builds a change is given them first, and sees which of them the code has since left behind.

**Starting point.** Code: 53c6a8613e46. A Product Owner has one block of notes of its own, which nobody checks against the code. A builder is given none of it.

**Rules**

- One statement is one line, with its source: a file of Atlas, or the words of the one who wrote it.
- A statement about a file keeps a mark of that file. When the installed file differs, the statement reads as unchecked until someone looks again. No AI, Git or network is used for this.
- The statements in use for one app hold at most 8,000 characters. One can be set aside and brought back, and earlier words of a changed one stay.
- A Product Owner's notes hold nothing private. A statement that matches the owner's private words or looks like a secret is refused, and without a list of words nothing of the notes is handed to a builder. Only the owner reads the statements as they stand, and no log holds their words.
- Only the owner writes, in this version. A restored copy keeps the notes, as nothing acts on them.

**Affected files.** New: atlas/app_notes.py, its tests, and atlas/page/script/127-appnotes.js, its style and atlas/smoke_appnotes.py. Changed: atlas/first_notes.py (new), atlas/core.py, atlas/app.py, atlas/recovery.py, three lines of the page that load and forget it, and later atlas/agents.py.

**Exclusions.** A personal agent's notes, which may hold private facts and stay apart. The Documentation agent and any writing by an agent. A limit that stops a job, and a count of what reviewers and Product Owners read. No agent is switched on and nothing is sent anywhere.

1. NOTE-1. A statement about a file reads as checked while the installed file is the same, and as unchecked after it changed or went. A change of line ends alone changes nothing. Test: atlas/test_app_notes.py.
2. NOTE-2. A source outside the installed Atlas is refused. Test: atlas/test_app_notes.py.
3. NOTE-3. A private word or a secret is refused, without a list nothing is handed on, and a newer list holds back what it matches. Test: atlas/test_app_notes.py.
4. NOTE-4. The room for one app is kept, also when a statement is brought back. Test: atlas/test_app_notes.py.
5. NOTE-5. A change keeps the earlier words, a stale page writes nothing, deleting removes the history too, and only the owner writes and reads the statements, and no log holds a deleted one's words. Test: atlas/test_app_notes.py.
6. NOTE-6. On the Agents page the owner reads, adds, changes, checks, sets aside and deletes statements for each app. Text is shown as text, typing survives a refresh, and it fits a 320 pixel screen. Test: atlas/smoke_appnotes.py.
7. NOTE-7. Every job made from a Product Owner's ticket is told that app's statements, marked as notes that the code overrules. Without a list of private words it is told none. Test: atlas/test_tickets.py.
8. NOTE-8. While no statement was ever written, every app is given statements written from its code, marked as written by Atlas. Deleted ones do not come back. Test: atlas/test_app_notes.py.
9. NOTE-9. The record of a ticket's job that read more than 60,000 new tokens, or 40,000 for a design, says that the ticket may be too large. Reading by reviewers and Product Owners is not counted yet. Test: atlas/test_app_notes.py.

**Rollback target.** Revert the implementation commits. The two new tables stay unused.
