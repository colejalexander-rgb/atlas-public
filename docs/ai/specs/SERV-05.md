# Atlas's own timed jobs on Services

*Last edited 31 December 2026.*

*State: installed. Waits for the four jobs seen over a night off.*

## SERV-05 v1

30 December 2026. From the plan to finish Atlas, which the owner approved on 30 December 2026: Status and Services show what really runs, with history. Follows [SERV-01](SERV-01.md) and [SERV-02](SERV-02.md). Owner acceptance is pending.

**Outcome.** Services lists the bank sync, the job fetching, the daily copy from the older Job Search app and the reader of pull requests, each with its state and history, and a job that stops raises a notice.

**Starting point.** Code: 71539da905be. The list, its history and its notices work, and only samples have used them. A timed job that stops working is seen only on its own page.

**Affected files.** atlas/upkeep.py, atlas/services.py, atlas/app.py, atlas/test_upkeep.py, atlas/test_services.py.

**Exclusions.** No new table, address, sign-in or screen. No restart from Atlas, no count of how often an app is opened, and no other program on the computer. The jobs themselves do not change.

1. KEEP-1. Real entries. A job is added to the list the first time it is set up, and sends a reading every minute while Atlas runs. One that is not set up is not listed. One that the owner retired stays retired.
2. KEEP-2. Not well. The bank sync after 13 hours without a good one, job fetching after 25 hours without a finished run or when every source of the last one failed, the daily copy after 48 hours, the reader after one hour. One failed try is not enough.
3. KEEP-3. After a night off. For 30 minutes after Atlas starts, a job that is only late counts as running. The history shows the night as a gap, and no notice is written.
4. KEEP-4. Fixed words. The reason is one of a few fixed sentences. No error text, name, address, employer or amount is in it.
5. KEEP-5. As before for others. Readings from outside are taken, refused and counted exactly as before. With live readings off, Atlas sends none of its own.
6. KEEP-6. Holds nothing up. A job whose state cannot be read is unknown, and the others are still sent.

**Rollback target.** Retire the entries on the page, which keeps their history, or revert the implementation commit.
