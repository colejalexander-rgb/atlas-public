# Architecture and what to simplify next

*Last edited 1 January 2027.*

Atlas is a container on the owner's Windows desktop, under Docker Desktop. The desktop is sometimes off, so nothing essential at home may depend on Atlas. It must be able to move: one database file, settings in place of fixed paths, and pinned images ([what keeps that true](../human/HOME.md#moving-to-another-computer)). [STATUS.md](STATUS.md) says which parts are installed. What the installed copy holds is in the private notes.

## Before adding a service

Name the decision it improves, who owns the data already, and what still works when the desktop or an AI provider is off. Prefer a plain function in the owning package for calculations, routing and checks. A new service needs a reason to run separately, a way to recover and a clear cost. Look in the tables below before proposing another store or worker.

## Services in Atlas

A program's tests are in `test_` files beside it, such as test_backup.py. Most of home/ is checked for its settings only, and install/test_words_docker.py tries to break out of the word search. Every program that reports to Atlas has a sign-in that can only report, keeps its secrets on its own computer, and makes the page read unknown or old when it stops.

| Service | Starts from | Owns this data | May do, and needs | If it is lost |
|---|---|---|---|---|
| Atlas, page and API | atlas/app.py in atlas/compose.yaml, port 8876 on loopback | atlas.db, one SQLite file. The only writer while it runs | One bearer token per identity, with scopes. Tailscale Serve is the only way in from outside | Restore with install/desktop_backup.py, or linux/backup.py on Linux. Limited sign-ins are signed out and readings become unknown |
| Word search for LinkedIn and Indeed | atlas/compose.words.yaml, off without that file | Nothing | Runs outside code (JobSpy) as another user, without network, settings or data of Atlas | Those two sites are not read |
| Worker | atlas/worker.py or atlas/isolated.py, by hand | Nothing. Results go through the API | The worker scope: no overview, no accepting. isolated.py needs a disposable Git repository | Its lease ends and the attempt reads interrupted |
| Agent loop | atlas/loop.py, by hand | Nothing. It asks Atlas what is next each time | Three tokens: read, worker and review, never the owner's. Needs Docker. By hand it starts only pretend programs. The real Claude needs the next row | Jobs wait. A running lease ends |
| The loop's home, not installed | atlas/compose.agents.yaml, [HOST.md section 15](HOST.md#15-let-agents-work-with-claude) | Copies of Atlas's public project, three limited sign-ins to Atlas, and Claude's sign-in in a volume that nothing else mounts | It holds Docker's control, runs only Atlas's own code and starts the sandboxes and gateways. Needs Docker with 4 GB and a fresh allowance reading | It waits and says what is missing. Nothing real starts |
| Sender of accepted work, not installed | atlas/compose.deliver.yaml, [HOST.md section 16](HOST.md#16-let-accepted-work-become-a-pull-request) | Its two keys | The deliver scope alone. Opens pull requests. No AI | Accepted work waits |
| Sandbox and gateway of one job | atlas/box.py and atlas/gate.py | Nothing | The sandbox has no network. The gateway leads to one provider and holds its sign-in | The job fails |
| Desktop backup | install/desktop_backup.py, Windows tasks | Plain copies on a second disk, seven daily and four weekly | Runs as the owner. Not encrypted | Its `status` fails after 48 hours |
| Encrypted copy in Google Drive | install/offsite_backup.py, Windows tasks | restic copies and log.jsonl | Runs as the owner. Needs restic, rclone and the copies on the second disk. Google access covers its own files only | The copies on the second disk stay |
| Updater | install/updater.py, a Windows task every minute | Its log and what is under way | Runs as the owner and can replace Atlas. Takes only commits of main whose checks passed. Changes to data, settings and programs wait for a yes | Atlas stays on its version |
| Desktop reporter | install/desktop_reporter.py, every five minutes | Nothing | Reads Docker and the backup's log | Status reads unknown |
| Pull request reader | linux/changes_reader.py, every ten minutes, on Windows too | One small file: when it asked and what it read | No GitHub key, so public projects only | Old after 30 minutes |
| Allowance reader | install/allowance_reader.py, every 20 minutes | A short log | Reports for one named provider. Asks Claude Code and Codex, never opens a sign-in file | The fuel gauge holds agents back after an hour, where it is on |
| NextDNS reader | install/nextdns_reporter.py, every hour | A log beside its key | Its NextDNS key could change that account | Unknown after three hours |
| Check-in | install/desktop_checkin.py, every five minutes. linux/checkin.py on Linux | A short log | Its outside address is secret. Healthchecks.io | That service sends an email |
| Model on the desktop | install/model_host.py starting llama.cpp's server, a Windows task | Its log, a key and a sign-in that can only report | Listens on the Tailscale address with a key. A firewall rule lets only the server in | The chat says the desktop is not reachable |
| Linux reporters | linux/reporter.py (host), linux/dns_reporter.py (Pi-hole), linux/service_reporter.py (listed apps), on timers | Nothing | The Pi-hole password and the apps' addresses stay there | Unknown after a few minutes |
| Usage counter | linux/usage.py, copied into an app | Two totals in the app's memory | Read by the service reporter | Opens and errors read unknown |
| Encrypted backup, Linux | linux/backup.py on two timers | restic copies and status.json | Runs as root. Needs restic, Docker and a disk or share | The last good date is flagged after 48 hours |
| Outside watcher | home/monitoring/watch.py, on another machine | A small state file | Reads the public health address | Nobody is told that Atlas is silent |
| Pi-hole | home/network/compose.yaml, project atlas-dns | home/network/etc-pihole | The home network. Needs a computer that is always on | Set the router's DNS back ([PIHOLE.md](setup/PIHOLE.md)) |
| Home Assistant, Jellyfin | home/home-assistant/compose.yaml, off unless their profile is named | Their own volumes | Loopback by default, media read-only. Only their syntax is checked | Their own exports |

## Modules of the portal

`MODULES` in atlas/app.py names every module with tables or a router. Each file says what it does.

| Area | Modules in atlas/ |
|---|---|
| Base | app, core (identities, tasks, overview), storage (opens the database), settings, sections (what a sign-in sees), page_parts, recovery (what a restored copy resets), trial (tries a version on a copy), denials, screen and shapes (refuse secrets) |
| Jobs of agents | worker_api, worker, isolated, limits, results, reviews, checks, checker, opinions, workflow, work_list, briefs, projects_here, proof (did the tests run to their end), reading, agents_home (the loop's container), pool, modes, presence, schedules, controls (stop switch, approvals) |
| Agents and providers | crew, crewmap, versions, agents, loop, ways, providers, box, gate, gatekeeper, gate_relay, pauses, fuel, allowance, costs, usage, compare, asking, advisors, owners, packs, tickets |
| Status | monitor, metrics, alerts, push, services, upkeep, resolver, radio, power, voice, passkeys, follow (own version), live |
| Development | features, feature_steps, rules, changes, projects, handoff |
| Finance | ledger, ledger_shape, ledger_edit, ledger_settings, ledger_import, bank, bank_merge, bank_reads |
| Job Search | See below |
| Other apps | gig, gig_import, burble, burble_import, burble_weather, burble_directory, food, food_book, food_receipt, food_sums, income, resale, auctions, chat, chatgpt |
| Practice and tests | appviews, insights, walkthrough, sample_work, fake_provider, fake_upstream, pretend_openai, acceptance, api_case, browser_case, isolation, old_database |

The job modules use each other one way: job_store (tables and rows), job_list (status, rating and pay of each posting), job_decisions (the owner's changes), then job_search (what the page reads, and settings), job_copy (records of the older app) and job_day (today's work). Around them: job_records (their shape), job_limits, job_apply, job_drafts and claims (drafts for an application), job_me, job_record, resume_files (resumes), career (the weekly review), job_options, job_looks (what the rules left out), job_score (score sums), job_industry, job_talks, job_results, job_add, job_places, job_known and job_search_import (older records). job_fetch finds new postings through job_sources, job_sites, job_careers, job_service and word_search, judging them by the rules in jobs/. word_search_way opens each connection for the separate container, to that site alone, and word_search_child runs inside it. outside.py waits for one request.

**The owner's own records** are in atlas.db, and only the owner's sign-in reads them.

- **Finance.** A positive amount is money in, as in the finance package. The older app has it the other way round, and ledger_shape.py is the only place that turns the sign. apps/finance/figures.js works out the figures inside the page, from those records alone.
- **Job Search.** A decision the owner changes is kept in job_changes with the rows before and after it. An import leaves those rows alone and puts the older app's version beside them in job_theirs. `gone` in job_store.py is the one place that says whether a posting is open ([JOB-15](specs/JOB-15.md)).
- **Product Owner and advisors.** A Product Owner never reaches an AI from inside Atlas: a worker brings the text to the provider's program. packs.py holds the one list of fields that may be in it, and the owner's yes stands for exactly that list. The weekly career review is a second kind of its run, with its own list and its own yes.
- **Drafts of an application.** job_drafts.py writes the text for a worker, takes the owner's contact details out of it and stores the answer whole or not at all. claims.py marks what the lines it names do not say. The owner starts every draft, and nothing is sent to an employer. Drafts and the career review need at least half of the week's allowance.

**What Atlas itself asks outside.** Each is off until the owner switches it on. A file named here is beside the database and in no backup, because it holds a sign-in or key.

| Module | Asks | Kept in |
|---|---|---|
| bank.py | SimpleFIN Bridge, every 6 hours | bank.json |
| job_fetch.py, word_search.py | Job boards. job_known.py gets a list of employers from GitHub when pressed | |
| burble_weather.py, burble_directory.py | Two weather services while viewed, load boards when pressed | |
| auctions.py | The government's surplus auctions | auctions.json |
| push.py | Apple's push service | push.json |
| chatgpt.py, for chat.py and advisors.py | OpenAI, on the owner's plan | chatgpt.json |
| local_model.py, for chat.py | The model server on the owner's desktop, at a Tailscale address from the settings | a key in the settings |

## Packages without a service

jobs, gigcheck, burble, experiments, finance, bridge, sdr, media, parked, migration, template and install run by hand or are read by Atlas. Used alone, each owns the file named on its command line.

## The older programs on the desktop

GigCheck, Burble, Finance and Job Search were read on 30 December 2026. Nobody has read Host Metrics, Gig Gateway, Pilot Dashboard, Harness or the old controller, so their databases, ports and writers are unknown. install/Start-AtlasPlan.ps1 lists what it can see. No package of Atlas replaces an app until tools/migration/move.py proves that the data matches.

## Who retries

Each caller repeats its own request, and the server removes the repeats by request ID. Keep it that way: a second layer inside Atlas would hide failures.

| Where | Rule |
|---|---|
| The page | Keeps the same request after a lost answer |
| atlas/worker.py | Three tries, or until the lease ends |
| atlas/loop.py | Leaves a failed step alone for five minutes. Sends a lost verdict again after 30 seconds, without checking the work again |
| linux/reporter.py and the programs that use it | The same reading once more, after a second |
| atlas/push.py | After 1, 5, 15 and then every 60 minutes, for up to 6 hours. It remembers what was sent |
| Atlas itself | Never repeats a power action, a call to an AI provider or a write |
| tools/memory.py | Never. It reads the journal first |

## Where status lives

| Question | Decided by |
|---|---|
| What is main, and what is tested | GitHub |
| What was agreed | docs/ai/specs and SPEC.md |
| The state of a feature and what it waits for | The line under the date of its spec. docs/ai/STATUS.md is built from those |
| Product decisions | GOALS.md and ROADMAP-STATUS.md for the project, the private decisions for personal ones |
| Backup age | The backup tool's own status, on the computer that makes the copy |
| Task and attempt history | atlas.db |
| What blocks a feature | tools/rules.py, over the record or Atlas's history |

## Ranked findings

The numbers stay, because tests name them. 1, 2, 3, 4, 7 and 8 are done. What keeps them done:

- **1, 2.** What the image holds, and copied files: tools/test_copies.py and tools/copies.py.
- **3.** A forgotten module: atlas/test_modules.py. What the overview shows is still written by hand in atlas/core.py.
- **4.** One list of states: tools/status.py.
- **7.** Every table is either reset or kept in a restored copy: atlas/recovery.py and atlas/test_recovery_tables.py.
- **8.** The page is in parts: atlas/page_parts.py. The browser still gets one script, which lets the page forbid any other.

| Open | Impact | Decision |
|---|---|---|
| **5.** atlas/core.py imports most modules at its end, and they import it, so import order decides whether it starts | Low, hard to undo | Deferred. storage.py already stands apart, and every test covers the order |
| **6.** Starting a temporary Atlas is written out in several test files | Low | Browser checks share atlas/browser_case.py. Change the others when they are next edited |

## Separations to keep

- **The copied files.** bridge and atlas/adapters run without their neighbours, and atlas/rules.py lets Atlas judge a feature exactly as tools/check.py does.
- **Reporters outside Atlas.** Their credential can only report, and Atlas has no way to run a command on the host.
- **The backup outside Atlas.** It must work when Atlas does not. Both backup tools restore the same database file, which lets Atlas move.
- **Pi-hole in its own Compose project.** Restarting Atlas must not stop the home's DNS.
- **The watcher on another machine.** A computer cannot report its own silence.
- **install and linux/readiness.sh.** One judges a Windows desktop, the other a Linux computer.
- **Notes and code in Git, history in SQLite.** Each has one writer and its own revision number.
