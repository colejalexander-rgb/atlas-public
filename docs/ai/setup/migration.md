# App migration kit

*Last edited 2 January 2027.*

**Only for the way back or a second computer.** Atlas runs on [the home server](../HOST.md), and the desktop is [the way back](WAY-BACK.md).

Moves one app at a time from its old place to another and proves nothing was lost. Every older app is switched off. This is for taking over records that one of them still holds. The script reads data and never changes it. It has only been run on a made-up app. Run the commands in tools/migration.

## Before the move

1. Fill in the app's file in tools/migration/apps. [example.json](../../../tools/migration/example.json) shows a complete one. Keep private paths and names out of Git: copy the file somewhere private and fill it in there.
2. Take a backup and restore it to a new folder. Record both times.
3. Run `python move.py check RECORD...` with every app's record. It must say **ready to move**. It also catches two apps on one port.

## The move

1. **Stop the old app.** A copy taken while it is writing will not match.
2. `python move.py snapshot OLD_DATA_FOLDER before.json`
3. Copy the data and `before.json` to the new place. Keep the original.
4. There, before starting the new app: `python move.py snapshot NEW_DATA_FOLDER after.json`. On Linux type `python3`.
5. There too: `python move.py compare before.json after.json`. Only **Everything matches** lets you continue.
6. Start the new app. Check it from the phone. Keep the old app stopped and its data untouched.

If anything differs, follow the record's rollback steps. Entries made in the new app after switching have to be carried back by hand, so decide quickly.

## What it compares

- SQLite: row counts and contents of every table, including value types, blanks and repeated rows, plus the table and index definitions. Row order is ignored.
- Other files: contents, and row counts for CSV.

A snapshot holds counts and checksums only. It does not check that the app itself works, and it cannot read databases other than SQLite.

**What would count as a successful move?** Pick one familiar task and record its result before the move. Rehearse the same task on the restored copy, including a retry. Compare record totals and the user-visible result. Leave the original available for rollback. Each move needs the owner's yes ([HOST.md section 5](../HOST.md#5-stop-and-rollback)).
