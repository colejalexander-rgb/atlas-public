# Architecture and what to simplify next

*Last edited 31 December 2026.*

This describes code tested on made-up data. What is installed on the desktop, and which records it holds, is in the private notes.

**Where it runs.** Atlas is a container on the owner's Windows desktop, under Docker Desktop. The desktop is sometimes off or restarting, so nothing essential at home may depend on Atlas. Portability is a rule: one database file, settings instead of fixed paths, and pinned images, so that a restore brings Atlas back on any computer with Docker. [HOME.md](HOME.md#moving-to-another-computer) lists what keeps that true. The rows marked Linux below are for such a move and do not run on the desktop.

## Before adding a service

Identify the decision the service improves, the existing owner of the data and what still works when the desktop or an AI provider is offline. Prefer a deterministic function in the owning package for calculations, routing and checks. A new service needs a reason to run separately, a recovery path and a clear cost. Keep essential home routines usable without an AI session. Check the service table below before proposing another store or worker.

## Services in Atlas

| Service | Starts from | Owns this data | Trust boundary | Needs | If it is lost | Tests |
|---|---|---|---|---|---|---|
| Atlas portal and API | atlas/app.py in atlas/compose.yaml, port 8876 on loopback | One SQLite file, atlas.db. It is the only writer | A bearer token per identity with scopes. Tailscale Serve is the only way in from outside | Read-only code from bridge, finance, gigcheck, burble, sdr, media and experiments | Restore with install/desktop_backup.py, or linux/backup.py on Linux. Identities are signed out, readings become unknown | atlas/test_*.py, atlas/smoke_*.py |
| Scripted worker | atlas/worker.py or atlas/isolated.py, by hand | Nothing. Results go through the API | The worker scope only. It cannot read the overview or accept work | A disposable Git repository for isolated.py | Its lease expires and its attempt reads interrupted. Other workers go on | atlas/test_worker.py, atlas/test_isolated.py, atlas/test_pool.py, atlas/test_workflow.py, atlas/smoke_pool.py, atlas/smoke_workflow.py |
| Agent loop | atlas/loop.py, by hand. Not installed anywhere | Nothing. It reads what to do next from Atlas each time | Three tokens: read, worker and review. Never the owner's. Atlas checks every claim and review again | Atlas, the projects listed on its computer (atlas/projects_here.py), Docker, and fake programs only. Programs run in a sandbox (atlas/box.py) and reach none of these. The loop can hand each step a gateway to one provider (atlas/gate.py), for a rehearsal with a stand-in. Claude's own program runs only behind such a gateway, for a single worker started by hand on a computer the owner set up. atlas/ways.py holds which the loop may start: none | Jobs wait. A running lease expires, and the attempt reads interrupted | atlas/test_loop.py |
| Host reporter, Linux | linux/reporter.py on a systemd timer | Nothing | The report scope only | Atlas | The page reads unknown after a few minutes | linux/test_reporter.py |
| DNS reporter, Linux | linux/dns_reporter.py on a timer | Nothing | The report scope. The Pi-hole password stays on the server | Pi-hole, Atlas | The page reads stale | linux/test_dns_reporter.py |
| NextDNS reader, not scheduled yet | install/nextdns_reporter.py, a Windows task every hour once the owner says yes, [HOST.md section 12](HOST.md#12-show-what-nextdns-blocked) | One log file beside its key | The report scope. The NextDNS key stays on that computer and could change that account | NextDNS, Atlas | The counts read unknown after three hours. Nothing rings | install/test_nextdns_reporter.py |
| Pull request reader, on the desktop since 30 Dec 2026 | linux/changes_reader.py, for a ten-minute timer on Linux or a Windows task, [HOST.md section 8](HOST.md#8-show-your-real-pull-requests) | When it asked GitHub and what it read, in one small file | The report scope. No GitHub key, public projects only, reading only | GitHub, Atlas | The Development list reads old after 30 minutes and its checks unknown | linux/test_changes_reader.py |
| Service reporter, scheduled on Linux only | linux/service_reporter.py on a timer | Nothing | The report scope. The apps' addresses stay on that computer | The listed apps, Atlas | The Services list reads unknown after five minutes | linux/test_service_reporter.py |
| Usage counter | linux/usage.py, copied into an app | Two totals in the app's memory | Told only to the service reporter | The app it sits in | Opens and errors read unknown | linux/test_usage.py |
| Backup on the desktop | install/desktop_backup.py, a Windows scheduled task that asks every hour and copies about once a day | Plain copies on a second disk, seven daily and four weekly | Runs as the owner. The copies are not encrypted | Docker, the second disk | `status` fails after 48 hours. With the desktop reporter Status shows it, and the iPhone rings once alerts are on | install/test_desktop_backup.py |
| Desktop reporter | install/desktop_reporter.py, a Windows task every five minutes, [HOST.md section 9](HOST.md#9-show-this-computer-on-status) | Nothing | The report scope only | Docker, the backup's log, Atlas | Status reads unknown for the desktop | install/test_desktop_reporter.py |
| Allowance reader, not scheduled yet | install/allowance_reader.py, a Windows task every 20 minutes once the owner says yes, [HOST.md section 14](HOST.md#14-read-the-ai-allowance-by-itself) | A short log | The report scope, and only for the provider it is named for. It never opens a sign-in file | Claude Code and Codex on that computer, Atlas | The fuel gauge holds agents back after an hour | install/test_allowance_reader.py |
| The loop's home, not installed | atlas/compose.agents.yaml, a container beside Atlas once the owner has run install/connect_agents.py, [HOST.md section 15](HOST.md#15-let-agents-work-with-claude) | Copies of Atlas's public project, three limited sign-ins to Atlas, and Claude's sign-in in a volume that nothing else mounts | It holds Docker's control, runs only Atlas's own code and starts the sandboxes and gateways | Docker with 4 GB, Atlas, the allowance reading | It waits and says what is missing. Nothing real starts | atlas/test_agents_home.py, install/test_agents_docker.py |
| Updater, not installed | install/updater.py, a Windows task every minute once the owner says yes, [HOST.md section 13](HOST.md#13-stay-on-the-newest-main) | Its log and what is under way | Runs as the owner and can replace Atlas. It installs only commits of main whose checks passed, and holds changes to data, settings and programs for a yes | GitHub, Docker, the backup | Atlas stays on its version | install/test_updater.py, install/test_updater_docker.py |
| Encrypted copy away from the desktop | install/offsite_backup.py, two Windows scheduled tasks. Built, not set up | The restic copies in Google Drive, and log.jsonl | Runs as the owner. The password and the Google connection are files only the owner can read. Google access is limited to its own files | restic, rclone, Google Drive, the copies on the second disk | The copies on the second disk stay. Status can show one over 48 hours old | install/test_offsite_backup.py |
| Encrypted backup, Linux | linux/backup.py on two timers | The restic copies and status.json | Runs as root. The password file is private | restic, Docker, a disk or share | The last good date stays and is flagged after 48 hours | linux/test_backup.py, install/rehearse.py |
| Outside watcher | monitoring/watch.py, on another machine | A small state file | Reads the public health address only | Atlas | Nobody is told that Atlas's computer is silent | monitoring/test_watch.py |
| Check-in, Linux | linux/checkin.py on a timer | Nothing | Its outside addresses are secret and stay on that computer. Sends nothing else out | Atlas, Pi-hole, an outside service | The outside service sends an email | linux/test_checkin.py |
| Check-in, desktop, not scheduled yet | install/desktop_checkin.py, for a five-minute Windows task, [HOST.md section 11](HOST.md#11-an-email-when-this-computer-is-off) | A short log | Its outside address is secret and stays on that computer. Sends nothing else out | Healthchecks.io | The service sends an email, by day after about 20 minutes and after a night off the next day | install/test_desktop_checkin.py |
| Pi-hole, waiting for a computer that is always on | network/compose.yaml, separate project atlas-dns | network/etc-pihole | The home network, for DNS | That computer's address | Set the router's DNS back. See network/PIHOLE.md | network/test_network.py, settings only |
| Home Assistant, Jellyfin | home/compose.yaml, off unless their profile is named | Their own named volumes | Loopback by default, media read-only | Docker | Their own exports, added to the backup's include list | home/test_compose.py, syntax only |

## Packages without a service

jobs, gigcheck, burble, experiments, finance, bridge, sdr, media, parked, migration, template and install run by hand or are read by Atlas on sample data. In the sandbox finance and jobs keep their data in memory. When used alone, each owns the file named on its command line.

GigCheck's shift log is the first of several exceptions. atlas/gig.py keeps the owner's own records in atlas.db, and nothing but the owner's sign-in reads them.

The owner's finance records are the second. atlas/ledger.py keeps them in atlas.db, and nothing but the owner's sign-in reads them. A positive transaction amount is money in, as in the finance package. The older finance app has it the other way round, and atlas/ledger_shape.py is the only place that turns the sign. finance/figures.js works out the figures from those records in the older form, inside the page, and has no other source. The private words it sorts by are in the same database, set by atlas/ledger_settings.py. The records start as a copy of the older app's. Once the owner connects SimpleFIN Bridge on the page, atlas/bank.py asks that one outside service every 6 hours and atlas/bank_merge.py adds what is new ([FIN-06](process/specs/FIN-06.md)). The access address is kept in bank.json beside the database, which no backup reads.

The owner's Job Search records are kept the same way, by five modules that use each other in one direction. atlas/job_store.py has the tables and reads and writes their rows. atlas/job_list.py works out each posting's status, shown rating and pay. atlas/job_decisions.py changes a decision and undoes it. atlas/job_copy.py takes the older app's records. atlas/job_search.py answers what the page reads and keeps the settings. atlas/job_day.py reads them to choose the day's postings and next steps, and stores nothing. A decision the owner changes is kept in job_changes with the rows before and after it. The import reads that to know which rows are the owner's own. It leaves those alone and puts what the older app says beside them in job_theirs. What an earlier copy gave and a newer one lacks is marked in job_signs and no longer offered ([JOB-15](process/specs/JOB-15.md)). `gone` in job_store.py is the one place that says whether a posting is open. jobs/gate.py and jobs/posting.py hold the older app's rules for a raw posting, and the job fetch below judges with them.

The owner's ChatGPT sign-in is the one way Atlas itself can reach an AI service, and it is off until `ATLAS_CHAT=on`. atlas/chat.py keeps the conversations in atlas.db. atlas/chatgpt.py talks to OpenAI and keeps the sign-in in chatgpt.json beside the database, which no backup reads. atlas/advisors.py uses the same connection for a few counted questions a week, behind a switch and an agreement of its own ([ADVISE-01](process/specs/ADVISE-01.md)).

A Product Owner (atlas/owners.py) never reaches an AI service from inside Atlas. Atlas writes and keeps the text of a run, a worker outside brings it to the provider's program, and the answer is one JSON object that is stored or refused as a whole. atlas/packs.py holds the one list of fields that may be in that text, and the owner's yes stands for exactly that list. Its tickets (atlas/tickets.py) are proposals until the owner approves one ([OWNER-01](process/specs/OWNER-01.md)).

Drafts of an application (atlas/job_drafts.py) go the same way: Atlas writes and keeps the text, takes the owner's contact details out of it, and stores the answer whole or not at all. atlas/claims.py then compares each part with the lines it names and marks what they do not say. The owner starts every draft, and nothing is sent to an employer. The weekly career review is a second kind of run of the Product Owner, with its own list of fields and its own yes. Both need at least half of the week's allowance.

The owner's Burble settings and drop zone list are the fourth, kept by atlas/burble.py. atlas/burble_weather.py can also ask outside the home. It asks two public weather services and is off unless `ATLAS_BURBLE_WEATHER=on`. atlas/compose.yaml passes that on, empty unless the owner sets it. burble/weather.js scores that weather inside the page, and the page asks for it only when it is opened, when a setting is saved or when the owner presses the button.

atlas/job_sources.py asks public job boards for new postings, and atlas/job_fetch.py judges and keeps them ([JOB-07](process/specs/JOB-07.md)). atlas/job_sites.py adds nine more hiring systems to the first ([JOB-11](process/specs/JOB-11.md)). It is off unless `ATLAS_JOB_FETCH=on`. With atlas/compose.words.yaml among the Compose files as well, atlas/word_search.py also searches LinkedIn and Indeed ([JOB-10](process/specs/JOB-10.md)). JobSpy, the outside code that reads them, runs in a second container as another user, by atlas/word_search_child.py. That container has none of Atlas's settings, sign-ins or data and no network. The two meet at a socket in a small shared folder, which Atlas can only read. A small process of Atlas's, atlas/word_search_way.py, opens each connection for the program, to that site alone, and carries the sealed bytes. Atlas stops that process when the time is up, whatever the program does. What the program answers is treated like a page from a stranger. install/test_words_docker.py tries to break out of it.

atlas/auctions.py asks the government's service for public surplus auctions ([INCOME-05](process/specs/INCOME-05.md)). It is off until the owner types a key, which it keeps in auctions.json beside the database, outside every backup.

atlas/income.py and atlas/resale.py keep the owner's income experiments in atlas.db, for the owner's sign-in only.

atlas/push.py sends new notices to the iPhones the owner added, through Apple's push service and nothing else ([ALERT-01](process/specs/ALERT-01.md)). The keys and phones are in push.json beside the database, outside every backup.

## The older programs on the desktop

The source of four was read on 30 December 2026: GigCheck (rules in atlas/gig.py), Burble (burble/weather.js), Finance (atlas/ledger_shape.py says what its files hold) and Job Search (jobs/README.md says what differs). Nobody has read Host Metrics, Gig Gateway, Pilot Dashboard, Harness or the old controller. Their entry points, databases, ports and writers are unknown. install/Start-AtlasPlan.ps1 lists what it can see. No Atlas package may be treated as a replacement until migration/move.py proves the data matches.

## Who retries

| Where | Rule | Why it cannot act twice |
|---|---|---|
| The page | Keeps the same request after a lost answer | Atlas's request_log returns the first result |
| atlas/worker.py post | Three tries, or until the lease ends | Same request ID, and a lease ID that only one worker holds |
| atlas/loop.py | Leaves a step that failed alone for five minutes. Sends a verdict that did not arrive again after 30 seconds, without checking the work again | Atlas allows one lease per job and per worker, and refuses a changed revision |
| linux/reporter.py, also used by the DNS and service reporters and the pull request reader | Repeats the same reading for a few seconds | Same request ID |
| Atlas itself | Never repeats a power action, a provider call or a write | |
| atlas/push.py | Tries a notice again after 1, 5, 15 and then every 60 minutes, for up to 6 hours | It remembers which notices were sent |
| process/memory.py | Never repeats. It reads the journal first | One entry per ID |

Each caller retries its own request and the server removes the repeats. Keep it that way: a second retry layer inside Atlas would hide failures.

## Where status lives

| Question | Decided by | Others only point to it |
|---|---|---|
| What is main, and what is tested | GitHub | Private project index, the brief, handoffs |
| What was agreed | process/specs and SPEC.md | Issues, PR text |
| What is still open per requirement | process/REQUIREMENTS.md | ROADMAP-STATUS.md |
| Product decisions | process/BRIEF.md for project choices, private decisions for personal ones | ROADMAP-STATUS.md |
| Backup age | The backup tool's own status, on the computer that makes the copy | The portal |
| Task and attempt history | atlas.db | Usage and comparison pages |
| What blocks a feature | process/rules.py, over the record or Atlas's history | The Development page |

ROADMAP-STATUS.md and the register both carry a status per item. That is the overlap most likely to disagree.

## Ranked findings

Impact is what goes wrong at home. Effort and going back are for the fix.

| # | Finding | Impact | How likely | Effort | Going back | Decision |
|---|---|---|---|---|---|---|
| 1 | Three lists decided what the image holds: atlas/Dockerfile, .dockerignore and what atlas/insights.py and atlas/appviews.py read. Nothing compared them | High. Atlas fails only after it is built at home | Medium, with each new sample page | Small | Easy | **Done.** process/test_copies.py runs Atlas in the image's layout |
| 2 | Six files were copied by hand, five checked and one not | Medium. Two versions of the same rule or guide | High. Two were edited in this queue alone | Small | Easy | **Done.** process/copies.py declares, checks and refreshes them, and finds new ones |
| 3 | A new Atlas module is named in four places: two imports, the table setup and the router list in atlas/app.py, and often the overview in atlas/core.py | Medium. A forgotten table fails on an old database | Medium | Medium | Medium | **Done.** A module is named once, in MODULES in atlas/app.py, one line to an area, and atlas/test_modules.py fails if one with tables or a router is missing. What the overview shows is still written in atlas/core.py |
| 4 | ROADMAP-STATUS.md and process/REQUIREMENTS.md both hold a status per item | Medium. A person acts on the older one | High | Medium | Easy | Deferred. The dashboard is merged, but it shows only the features recorded in it, not every roadmap item |
| 5 | atlas/core.py imports most modules at its end, and they import it. atlas/app.py and atlas/core.py also imported each other | Low today. Import order decides whether it starts | Low | High | Hard | **Partly done.** atlas/storage.py opens the database and needs neither. app.py tells it how to make the tables, and opening a database before that is refused. core.py no longer needs app.py. Deferred for core.py and the modules. It works and is covered by every test |
| 6 | Starting a temporary Atlas is written out in eight test files | Low. A slow start is fixed in one and not the others | Medium | Small | Easy | New browser checks share atlas/browser_case.py. Move the two older ones when they next change |
| 7 | atlas/recovery.py lists by hand which tables to reset | High. A restored copy could keep a live permission | Low. Table names rarely change | Small | Easy | **Done.** atlas/recovery.py says for every table whether a restored copy resets or keeps it, and why. atlas/test_recovery_tables.py fails for a table in neither list. The check found that a provider stayed switched on in a restored copy. It is now off |
| 8 | atlas/index.html held the whole page in one script | Low. Two people editing it collided | High | High | Medium | **Done.** atlas/page/ holds the page in parts by area, and atlas/page_parts.py joins them in the order of their names. The browser still gets one script, which is what lets the page forbid any other ([REF-01](process/specs/REF-01.md)) |

## Separations to keep

- **The copied files.** bridge and atlas/adapters run without their neighbours, and atlas/rules.py lets Atlas judge a feature exactly as process/check.py does. Sharing one file would tie the Atlas image and the standalone packages together.
- **Reporters outside Atlas.** They hold a credential that can only report, and Atlas has no way to run a command on the host.
- **The backup outside Atlas.** It must work when Atlas does not.
- **Pi-hole in its own Compose project.** Restarting Atlas must not stop the home's DNS.
- **The watcher on another machine.** The host cannot report its own silence.
- **install and linux/readiness.sh.** One judges a Windows desktop, the other a Linux computer.
- **The two backup tools.** One is for Docker Desktop on Windows, the other for Linux with systemd. Both restore the same database file, which is what lets Atlas move.
- **Shared notes and code in separate Git paths, history in SQLite.** Each has one writer and its own revision number.
