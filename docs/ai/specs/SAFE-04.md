# Hourly copies from a Linux server to Google Drive

*Last edited 1 January 2027.*

*State: off. Waits for the owner to sign in at Google on the server.*

## SAFE-04 v2

1 January 2027. Requested by the owner: the server that takes over Atlas sends its backup straight to Google Drive, because the desktop is often off. Encryption stays aside by the owner's choice. Refines C8 and SAFE-01. Version 2, the same day: the owner keeps the Google app in testing, where a sign-in ends after 7 days, and is to be told before it does. Owner acceptance is pending.

**Outcome.** Every hour a copy of Atlas reaches Google Drive and is compared with what Google says it holds. Every day the newest is downloaded and restored as a test. Status shows both.

**Starting point.** Code: 91fa9e6f9d48. desktop_backup.py makes copies on Windows and Linux. Only Windows has a way to Google.

**Reuse.** rclone for the sending, desktop_backup.py for the copies, their keeping rules and the restore test, linux/reporter.py for Status. The sign-in is a small loopback OAuth flow of its own, because rclone hides whether a sign-in ends by itself.

**Affected files.** New: install/drive_copy.py and its test. Changed: linux/reporter.py, SETUP.md.

**Exclusions.** No change to Atlas or its page beyond DRIVE-8 and DRIVE-9, no encryption, no new Python dependency, nothing set up by an update.

1. DRIVE-1. A copy counts only when Google lists both its files with the size and MD5 sum of the files here. A copy changed since it was made is not sent.
2. DRIVE-2. Seven days and four weeks stay, and by the records here also fuller copies and those from before updates. Only files with Atlas's names are ever removed, for good. A copy under three quarters of the largest there removes nothing and counts as a failure, until the owner accepts it once.
3. DRIVE-3. The daily test downloads the newest copy and restores it to a temporary place.
4. DRIVE-4. Status gets dates and results only. A copy over 3 hours old or a test that failed or is over 3 days old shows as a problem.
5. DRIVE-5. The sign-in asks only for files that the client made. Client and token are in a file only root reads, and are never printed. The timers run programs that only root can change, and copies others can read are not sent. Signing in again uses the same client.
6. DRIVE-6. The sign-in says plainly when the Drive API is off, and when the sign-in ends.
7. DRIVE-7. The date of the sign-in and how many days it lasts are kept beside it. The days are Google's answer unless the owner chose a number. Signing in again uses the saved ID and secret and asks for nothing but the browser.
8. DRIVE-8. Status shows when the sign-in ends. A day before, one reminder goes where other alerts go, the phone too if those are on.
9. DRIVE-9. Once copies stop because the sign-in ended, Status and the alert say that, not only that a backup failed, until a copy arrives again.

**Not covered.** The drive_watch.gs email watches one folder. Its FOLDER is changed to AtlasCopies when the server takes over.

**What is not proven.** DRIVE-8 reaches Atlas only from a server whose reporter is switched on. No ended sign-in has been seen from the real Google. The keeping of copies, the comparison and the restore are tested with rclone 1.60.1 on a folder, the sign-in against a pretend Google.

**Rollback target.** `systemctl disable --now` both timers. The copies in Google stay. The two copied programs are renewed only after Atlas, and go back before it does.
