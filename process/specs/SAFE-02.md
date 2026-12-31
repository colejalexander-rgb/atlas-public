# An encrypted copy in Google Drive

*Last edited 31 December 2026.*

*State: aside. Waits for the owner's word, a password and a Google connection.*

## SAFE-02 v1

31 December 2026. Requested by the owner on 30 and 31 December 2026: an encrypted copy of Atlas's backup in Google Drive, with restic and rclone. Refines C6, C8 and SAFE-01. Owner acceptance is pending.

**Outcome.** Someone who gets into the Google account finds nothing readable, and the owner can bring Atlas back on a new computer with that copy and the saved password alone.

**Starting point.** Code: defeff22920c. install/desktop_backup.py keeps plain copies on a second disk, and Google Drive for desktop mirrors that folder without encryption.

**Affected files.** install/offsite_backup.py and its test, one option in install/desktop_reporter.py and its test, HOST.md section 7, and the pages that say no encrypted copy exists.

**Exclusions.** Nothing is installed, connected, switched on or deleted by this change. The copies on the second disk, their schedule and the present folder in Google Drive stay as they are. No new Python package. No protection against somebody who controls the owner's Windows account: the password and the connection are saved there, so that the copy can run unattended.

1. OFF-1. Sending. `run FOLDER` sends the newest finished copy, once. It checks the copy first and never sends a damaged one. One that arrived only in part counts as missing, and one dated in the future is passed over. It writes nothing in FOLDER. A run that failed or was cut off is made up for by the next.
2. OFF-2. Encryption. No record, table name, file name or password can be read in what is sent.
3. OFF-3. Keeping. Seven daily and four weekly copies stay, by the date of the copy. Older ones are removed only after a new one has arrived whole and the place has been checked.
4. OFF-4. Password. `init` takes at least 20 characters, typed twice, plain ones only, and never shows them. The saved password and the Google connection are refused if others on the computer can read them. A failed set-up leaves no password behind. A place that already holds copies is connected to, never replaced.
5. OFF-5. Restore. `fetch` brings any kept copy back into a new folder and checks it against its own record, and `desktop_backup.py restore` takes it from there. It also works on a plain folder downloaded from the Google Drive website, without rclone or a saved file, with the password typed in.
6. OFF-6. Restore test. `drill` reads back every encrypted file, restores the newest copy and compares it. A damaged encrypted file fails it.
7. OFF-7. Least access. rclone is connected with Google's `drive.file` access, which reaches only the files it made itself.
8. OFF-8. On Status. With `--offsite`, the desktop's reading names `encrypted-copy` as a problem while the newest copy known to have arrived is over 48 hours old, while the last restore test failed, or while none has passed for 14 days. A log that cannot be read is a problem too. Without the option nothing changes. No name, folder or error text is sent.

**Rollback target.** Remove the tasks and the reporter's option. The copies on the second disk do not depend on it. Then revert the implementation commit.
