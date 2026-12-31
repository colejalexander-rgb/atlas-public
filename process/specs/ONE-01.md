# Bringing back one app from a backup

*Last edited 31 December 2026.*

*State: installed. Waits for a rehearsal on Windows, on a copy of the installed database.*

## ONE-01 v1

30 December 2026. From an outside review the owner asked to include on 30 December 2026. Refines DESKTOP-01 and CONTINUITY-01. Owner acceptance is pending.

**Outcome.** The owner brings back Finance, Job Search, GigCheck or Burble alone from a backup, and keeps what was recorded since in everything else.

**Starting point.** Code: 31764ae1dfef. All apps share one database. A restore replaces it whole, signs out every device and loses what the other apps recorded since the copy.

**Affected files.** atlas/recovery.py, atlas/test_recovery_tables.py, install/restore_app.py, install/test_restore_app.py.

**Exclusions.** No button on the page, no change to the full restore or to the copies, no restore of a single record, and none of bank or chat sign-ins, which are in no copy.

1. ONE-1. One app. `restore_app.py FOLDER APP` puts back that app's records from the newest good copy, or from one that is named. Every other table holds the same rows as before.
2. ONE-2. Every table has a place. Each kept table of an app is listed under that app, and a test fails for a new one that is not.
3. ONE-3. Safe order. It refuses while Atlas runs, makes a fresh copy first, refuses a copy that changed since it was made, and puts all of it in place or nothing. The replaced database stays beside the new one.
4. ONE-4. Older copies. A copy from an earlier version is taken with defaults for what it lacks. One with a table or column that this version does not know is refused by name.
5. ONE-5. Told plainly. A trial run says how many rows would go and come and changes nothing. No output holds a record. The restore adds one line to the history.
6. ONE-6. Way back. Restoring the same app from the fresh copy gives exactly what was there before.

**Rollback target.** Restore the fresh copy, then revert the implementation commit.
