# Is the backup in Google Drive, without AI

*Last edited 1 January 2027.*

*State: off. Waits for the owner to set it up at Google.*

## SAFE-03 v2

1 January 2027. A Linux server has taken over Atlas and sends its hourly copies to the Drive folder AtlasCopies (SAFE-04), so the script looks there and names the server's reasons. Everything else is as in v1, whose text about the desktop computer is history.

31 December 2026. Requested by the owner on 31 December 2026: stop using AI for the daily look at the backup in Google Drive, and program it. The owner chose a Google script over building it into Atlas. Refines C8 and SAFE-01. Owner acceptance is pending.

**Outcome.** An email says when the copy of Atlas's backup in Google Drive is too old, missing or much smaller, also while the computer is off or Atlas is down. Otherwise one email a month says that it still watches.

**Starting point.** Code: 3d63cd4c5960. Google Drive for desktop uploads the backup folder. Status shows that the app runs, not that the newest copy arrived.

**Why a Google script.** Only Google can say what it holds. Asking from Atlas needs the owner's own Google Cloud client and a program on the computer, which is silent while the computer is off.

**Affected files.** New: monitoring/drive_watch.gs, its access list monitoring/drive_watch.json and monitoring/test_drive_watch.py. Changed: HOST.md section 7 and monitoring/README.md. Not in install/, because nothing there runs on the computer.

**Exclusions.** No AI, no change to Atlas, its page or the computer, no new dependency, nothing on Status or the iPhone alerts. The copies are not changed or removed.

1. WATCH-1. Once a day in the evening it takes the latest uploaded `atlas-DATE.db` that has its `.json` beside it in the folder AtlasCopies. Half a copy, a deleted one, and any folder or file that another account owns or shared do not count.
2. WATCH-2. It emails the owner when that copy is over 48 hours old, when there is none, or when it is under three quarters of the size of the last good one. A smaller copy never becomes the measure.
3. WATCH-3. One email for one problem, and another after 7 days while it lasts. A new problem is told at once.
4. WATCH-4. When Drive cannot be searched on two days in a row, it says so.
5. WATCH-5. It reads names, sizes and times only, never what a file holds, and sends nothing but these emails to the owner. Its access to Drive is read only.
6. WATCH-6. Trying it. Setting up sends one email naming the copy found. `trial` sends one marked test and changes nothing.

7. WATCH-7. After 30 days with no email, one says that it still watches.

**What it cannot tell.** Whether the copy can be restored: the restore test on the computer checks the local copy, and HOST.md section 7 says how to check one from Google by hand. Nor that the bytes in Google equal those on the computer. Silence can also mean that Google switched the schedule off or ended the permission: a missing monthly email is the sign. The access Google grants could read the files, although the script does not.

**Rollback target.** Delete the project at script.google.com, which ends its access and its schedule.
