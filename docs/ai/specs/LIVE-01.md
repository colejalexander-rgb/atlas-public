# Atlas live

*Last edited 1 January 2027.*

*State: installed. Waits for step 2's second reader and update.*

## LIVE-01 v1

1 January 2027. Requested by the owner: everything in Atlas as close to live as possible, two checks or updates a second or more, and a large change now rather than later. Follows [MON-01](MON-01.md). The owner has not yet seen this design. Owner acceptance is pending.

**Outcome.** An open page shows what the computer does within half a second, and anything that changed in Atlas within about a second, without a press and without waiting for a timer.

**Starting point.** Code: 221d1a673960. The open page reads the whole overview every 30 seconds and some parts on timers of 2 to 60 seconds. The host reading comes once a minute. Nothing is sent to the page.

**Design.**

1. One stream for each open page, `GET /v1/live`, over the same address, sign-in and transport as every other request. The page reads it with `fetch`, so the credential never goes into an address. It is one direction only: presses stay ordinary requests.
2. Readings of the computer itself, four a second: processor, memory, temperature and, since [MON-01 v3](MON-01.md#mon-01-v3), disk reads and writes. Atlas reads them inside its own container, which sees the computer's figures, so no program is installed and no right is added. That holds on a Linux host. Under Docker Desktop they would be those of its virtual machine. They are not stored. The last hour is held in memory for the short graphs ([MON-01 v3](MON-01.md#mon-01-v3)). The stored history stays the reporter's, once a minute.
3. Word of writes. The one place that opens the database notes which tables a kept write touched, and the stream says so. A new area needs nothing for this. Only the owner's page is told, since the names show what the owner does. The page then reads the overview and the open section again, at most once a second, never for more than a quarter of the time, and not while it is being touched or holds selected words. Reading only the part that changed is step 3.
4. The stream is open only while the page is seen and signed in. It is opened again after a phone slept or Atlas restarted, and what changed meanwhile is read once.

**Order of the work.**

| Step | What the owner gets |
|---|---|
| 1 | Status moves four times a second. Status, Today, Development and Agents follow a change within seconds |
| 2 | Job Search, Finance, Burble, Food, Income experiments and Chat each reload on their own tables, and their own timers go |
| 3 | The overview is split into parts, so a change reads one part and not all |
| 4 | Network, drive activity and each program's load, from a program on the computer that keeps running, if the owner wants them. Network is [MON-01 v4](MON-01.md#mon-01-v4) |
| 5 | The database in WAL mode, so that a long write never makes a page wait. Its own change, with the backups checked |

**What stays as slow as its source.** The bank, job sites, weather services, Burble's boards and the drive's health. Atlas asks none of them more often for this. Live means the page shows their news the moment Atlas has it.

**Reuse.** Server-sent events as the format, FastAPI's streaming answer and SQLite's authorizer. No package is added. A message broker, WebSockets and a monitoring program were set aside: one process, one database and one direction need none of them.

**Affected files.** New: atlas/live.py, atlas/page/script/265-live.js and their tests. Changed: atlas/storage.py, atlas/app.py, atlas/follow.py, the page's style and list of what is forgotten at sign-out.

**Exclusions.** No change to what is stored, to sign-in or scopes, to how often an outside source is asked, or to the reporter. No controls.

1. LIVE-1. A signed-in page with the read scope is sent readings at least twice a second. Without a sign-in it is refused, and the stream ends within a few seconds of the sign-in ending. Another sign-in than the owner's is told of no table. Test: atlas/test_live.py.
2. LIVE-2. A figure that cannot be read is unknown and never zero. Nothing of a reading is stored. Test: atlas/test_live.py.
3. LIVE-3. A kept write is told by its tables. A write that rolled back or changed no row, and a read, are told as nothing. Test: atlas/test_live.py.
4. LIVE-4. Status shows the live figures with the last minute as a line. A change made elsewhere shows on the open page within five seconds. An idle page does not read the overview again and again. The stream closes when the page is hidden or signed out. Test: atlas/smoke_live.py.
5. LIVE-5. No more than 12 streams are open at once, at most 4 of them for other sign-ins than the owner's, also when asked together, and a closed one frees its place. A stop of Atlas ends the streams and still waits for other work under way. Test: atlas/test_live.py.

**Rollback target.** Revert the implementation commits. No data or table is added.

**What is not proven.** Nothing has run on the server. Its temperature sensors have not been read from inside the container, and no phone has tried it.

**Updates.** A page that is only watching no longer holds an automatic update back, or a Status screen left open would hold it for ever. A tap, key press or scroll does, for about five minutes ([UPDATE-01 v7](UPDATE-01.md#update-01-v7)). After the update the page reconnects by itself and offers to load the new page.

## LIVE-01 v2

1 January 2027. Step 2. Follows v1, whose requirements stay. Step 1 is installed on the server, where one open page cost about 2.4% of one core, and where the alerts were told as written every 30 seconds although nothing had changed.

**Outcome.** Job Search, Finance, Burble, Food, Income experiments, GigCheck and Chat show a change made elsewhere without a press, and a page left alone with nothing changing reads nothing again.

**Design.**

1. Each app names its own tables. When one of them is written, the app on the screen is read again with what opening it uses. Another app is read when it is opened. After a lost stream, the app on the screen is read once.
2. The limits of v1 hold: at most once a second, never more than a quarter of the time, and not under a finger or selected words.
3. The regular check of alerts writes only what it changes.
4. A reading draws parts of the page anew, so the keyboard, the caret, what was folded open and the line being read are put back where they were. While Job Search fetches, its list is read when the run ends and not at each posting. After the page was not seen, the app on the screen is read once.
5. Step 2 of v1 also said the apps' own timers would go. Those that are left ask only while something runs, and show progress that is not all written down. They stay.

**Not told, as before.** What Atlas keeps outside its database announces nothing: a failed bank sync or a changed connection, the ChatGPT sign-in, the list of Burble's boards and the switches of the auctions and the strategy lab. An open posting and the parts of Job Search settings are not read again. The updater's report, once a minute, is still told.

**Outside sources.** A Burble setting changed elsewhere is a saved change like any other, so the page asks Atlas for the weather, which keeps an answer for 20 minutes.

**Affected files.** atlas/page/script/265-live.js and 200-jobsearch.js, atlas/alerts.py and their tests.

**Exclusions.** No change to what is stored, to what an app shows or to how often an outside source is asked.

1. LIVE-6. A change made elsewhere shows in the open app within a few seconds, and what is typed there, the place of the keyboard and what is folded open stay. This holds also for a change made while the page was not seen. Test: atlas/smoke_live.py.
2. LIVE-7. With nothing changing, no open app and no regular check makes the page read again and again. Test: atlas/smoke_live.py and atlas/test_alerts.py.

**Rollback target.** Revert the implementation commits. No data or table is added.
