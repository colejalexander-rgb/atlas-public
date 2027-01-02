# Holding up after years, on a full disk and after a cut

*Last edited 2 January 2027.*

*State: planned. Waits for a restore drill on the server.*

## SPEED-03 v1

1 January 2027. The owner asked on 1 January 2027 for item 3 of a list: try Atlas with years of made-up data, find what gets slow or breaks, and fix it. Refines SPEED-01, SAFE-01 and UPDATE-01. Large by the rule, because it touches backup, restore and the updater. Written with the code, after the measuring. Owner acceptance is pending.

**Outcome.** After ten years of records Atlas stays quick where it can without a change of design, no backup or restore step needs the database in memory or runs out of time, and a full disk or a stop in the middle leaves nothing stuck.

**Starting point.** Code: 5d0a843e96bd. Measured with 5 and 10 made-up years (2.4 and 4.8 GB at heavy use): the list of chats took 10 and 46 seconds and a Product Owner preview 11 and 43, and no save got through meanwhile. Hashing and copying held the whole database in memory. Steps on a whole database had 5 minutes. A killed Linux backup left a lock that stopped every later one. On a full disk Atlas did not start.

**Reuse.** Indexes, reading a file in pieces (hashlib.file_digest) and restic's own unlock. No new package.

**Affected files.** atlas for the slow reads, the full disk and the file hash, install and linux for backup, restore and the updater, and their tests.

**Exclusions.** No stored data is removed or changed, no limit on how long it is kept, no change to which old copies stay, to permissions or to how the database is written.

1. YEARS-1. Quick lists. With ten made-up years the list of chats answers in under half a second, and a Product Owner preview in under a tenth of the time it took. Answers stay the same. An older database gets the indexes at its next start.
2. YEARS-2. Not in memory. Hashing, copying out of the container and restoring one app read the database in pieces.
3. YEARS-3. Time for large copies. A step that reads or writes the whole database has an hour.
4. YEARS-4. Full disk. Atlas starts and shows what it holds, a save answers that the disk is full and nothing was saved, and a copy that did not fit is removed. A database that has yet to get new indexes needs room for them.
5. YEARS-5. Cut off. After a killed or powerless backup the next one runs. Half copies are removed once no run can still be making them. A copy is marked finished only once it is on the disk.

**Rollback target.** Revert the merge commit. The indexes hold no data of their own and may stay.
