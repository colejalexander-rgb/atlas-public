# What's new in Atlas

*Last edited 1 January 2027.*

*State: practice. Waits for the update on the desktop.*

## NEWS-01 v1

1 January 2027. Requested by the owner on 1 January 2027: see update notes over time, and at launch when a new update arrives. One tap closes it, and it does not come back for the same update. An Updater agent that decides when to update and writes notes is planned separately.

**Outcome.** After an update Atlas says once, in plain words, what changed. Every earlier note stays readable.

**The note.** One file per change, atlas/whats-new/YYYY-MM-DD-short-name.json, with `title` (up to 60 characters) and `text` (up to 300). Plain words about what the owner can now do or will see differently. No personal details, because the repository is public. The author of the change adds it in the same pull request, and the Updater agent can later write the same files. A change the owner cannot see needs none.

**Why in the code.** The installed Atlas then shows exactly what it holds, also after going back to an older version, with no network and no AI.

**Affected files.** atlas/whats-new/, atlas/whatsnew.py, atlas/app.py, the page (a script and a style file), atlas/Dockerfile, .dockerignore, AGENTS.md, the pull request template, the owner's guide, tests.

**Exclusions.** No Updater agent. No change to when or how updates install. No push message or email. No notes for changes made before this one, except those of the updates installed in the night to 1 January 2027. No new dependency. Notes of a version not yet installed stay on the update screen as today.

**Data.** One new table holds one entry per update: when the owner first opened it, its notes and whether the owner closed it, so one tap counts on the phone and the computer alike. The Updater agent can later put its own wording on an entry. A new table counts as a change to stored data, so the updater as it works today holds that one update for a press (UPDATE-01). The owner said on 1 January 2027 to push updates without asking for one: the press is made for them after the checks, a practice run and a backup.

1. NEWS-1. At launch. Given notes that were not closed, when the owner opens Atlas signed in, one panel at the top of Today, where Atlas opens, lists them, newest first, with one button, **Got it**. It covers nothing, and the page can be used while it is there.
2. NEWS-2. Once. Given **Got it** on one device, when Atlas is opened or reloaded on any device, those notes do not open again. Pressing twice or repeating the request changes nothing more. A note that arrives later opens alone.
3. NEWS-3. Nothing new. Given no unclosed note, no panel opens and nothing else on the screen changes.
4. NEWS-4. History. Settings has **What's new** with every note of the installed version, newest first, grouped by update, each with the day it was first opened.
5. NEWS-5. Only the owner. Without the owner's sign-in the notes cannot be closed, and nothing opens over the sign-in screen.
6. NEWS-6. A bad note. Given a file that is not valid, the checks fail and name it. The running Atlas leaves such a file out and shows the rest.
7. NEWS-7. Going back. Given the older version after a failed update, only its own notes are listed, and closed ones stay closed.

**Rollback target.** Revert the merge. The table of closed notes can stay unused.
