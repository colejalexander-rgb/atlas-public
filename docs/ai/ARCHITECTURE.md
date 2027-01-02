# Architecture and what to simplify next

*Last edited 2 January 2027.*

Atlas is a container on a Linux server at home, and the only running Atlas ([HOST.md](HOST.md)). The server can fail, so nothing essential at home may depend on it. Atlas must stay able to move: one database file, settings in place of fixed paths, and pinned images ([what keeps that true](../human/HOME.md#moving-to-another-computer)).

## Before adding a service

Name the decision it improves, who owns the data already, and what still works when the server or an AI provider is off. Prefer a plain function in the owning package for calculations, routing and checks. A new service needs a reason to run separately, a way to recover and a clear cost.

## Services in Atlas

A program's tests are in `test_` files beside it. Every program that reports to Atlas has a sign-in that can only report, keeps its secrets on the server, and makes the page read unknown or old when it stops. Timers and accounts are in [SERVER.md](setup/SERVER.md).

| Service | Starts from | Owns this data | May do, and needs | If it is lost |
|---|---|---|---|---|
| Atlas, page and API | atlas/app.py in atlas/compose.yaml, port 8876 on loopback | atlas.db, one SQLite file. The only writer while it runs | One bearer token per identity, with scopes. Tailscale Serve is the only way in from outside | Restore with install/desktop_backup.py, which works on Linux too |
| Word search for LinkedIn and Indeed | atlas/compose.words.yaml, off without that file | Nothing | Runs outside code (JobSpy) as another user, without network, settings or data of Atlas | Those two sites are not read |
| Hourly copy | install/desktop_backup.py and install/drive_copy.py, hourly, with a daily test | Plain copies in /srv/atlas-backup and in Google Drive | Runs as root, from a copy only root can change. Google access covers its own files only | Status says so after 3 hours. drive_watch.gs emails after 48 |
| Updater | install/updater.py, every minute | Its log and what is under way | An account of its own with Docker. Takes only commits of main whose checks passed | Atlas stays on its version |
| Server reporter, drive and network readers | linux/reporter.py, linux/drive_reader.py, linux/network_reader.py | Nothing | Read only. The drive reader alone is root | Status reads unknown |
| Pull request reader | linux/changes_reader.py, every ten minutes | When it asked and what it read | No GitHub key, so public projects only | Old after 30 minutes |
| Allowance reader | install/allowance_reader.py, every 20 minutes | A short log | Reports for one named provider. Asks Claude Code and Codex, never opens a sign-in file | The fuel gauge holds agents back after an hour, where it is on |
| Check-in | install/desktop_checkin.py, every five minutes. linux/checkin.py also watches Pi-hole | A short log | Its outside address is secret | Healthchecks.io sends an email |
| NextDNS reader, no timer yet | install/nextdns_reporter.py | A log beside its key | Its NextDNS key could change that account | Unknown after three hours |
| Model on the desktop, not installed | install/model_host.py starting llama.cpp's server, [HOST.md section 17](HOST.md#17-a-model-on-the-desktop) | Its log, a key and a sign-in that can only report | Listens on the Tailscale address with a key. A firewall rule lets only the server in | The chat says the desktop is not reachable |
| Worker | atlas/worker.py or atlas/isolated.py, by hand | Nothing. Results go through the API | The worker scope: no overview, no accepting. isolated.py needs a disposable Git repository | Its lease ends and the attempt reads interrupted |
| Agent loop | atlas/loop.py, by hand or in the next row | Nothing. It asks Atlas what is next each time | Three tokens: read, worker and review, never the owner's. By hand it starts only pretend programs | Jobs wait. A running lease ends |
| The loop's home, not installed | atlas/compose.agents.yaml, [HOST.md section 15](HOST.md#15-let-agents-work-with-claude) | Copies of Atlas's public project, its sign-ins, and Claude's in a volume that nothing else mounts | It holds Docker's control, so it runs only Atlas's own code | It waits and says what is missing |
| Sender of accepted work, off without its file | atlas/compose.deliver.yaml, [HOST.md section 16](HOST.md#16-let-accepted-work-become-a-pull-request) | Its two keys | The deliver scope alone. No AI | Accepted work waits |
| Sandbox and gateway of one job | atlas/box.py and atlas/gate.py | Nothing | The sandbox has no network. The gateway leads to one provider and holds its sign-in | The job fails |
| Encrypted backup, set aside | linux/backup.py, or install/offsite_backup.py for Google | restic copies | Needs restic and a password kept elsewhere | |
| Pi-hole, not installed | home/network/compose.yaml, project atlas-dns | home/network/etc-pihole | The home network | Set the router's DNS back ([PIHOLE.md](setup/PIHOLE.md)) |
| Home Assistant, Jellyfin, never started | home/home-assistant/compose.yaml, off unless their profile is named | Their own volumes | Loopback by default, media read-only | Their own exports |

## Modules of the portal

`MODULES` in atlas/app.py names every module with tables or a router.

| Area | Modules in atlas/ |
|---|---|
| Base | app, core (identities, tasks, overview), storage (opens the database), settings, sections (what a sign-in sees), page_parts, recovery (what a restored copy resets), trial (tries a version on a copy), denials, screen and shapes (refuse secrets) |
| Jobs of agents | worker_api, worker, isolated, limits, results, reviews, checks, checker, opinions, workflow, work_list, briefs, projects_here, proof (did the tests run to their end), reading, agents_home (the loop's container), pool, modes, presence, schedules, controls (stop switch, approvals) |
| Agents and providers | crew, crewmap, versions, agents, loop, ways, providers, box, gate, gatekeeper, gate_relay, pauses, fuel, allowance, costs, usage, compare, asking, advisors, owners, packs, tickets |
| Status | monitor, metrics, alerts, push, services, upkeep, resolver, radio, power, voice, passkeys, follow (own version), live |
| Development | features, feature_steps, rules, changes, repo_tickets, needs_me, projects, handoff |
| Finance | ledger, ledger_shape, ledger_edit, ledger_settings, ledger_import, bank, bank_merge, bank_reads |
| Job Search | See below |
| Other apps | gig, gig_import, burble, burble_import, burble_weather, burble_directory, burble_loads, food, food_book, food_receipt, food_sums, shops, income, resale, auctions, chat, chatgpt |
| Practice and tests | appviews, insights, walkthrough, sample_work, fake_provider, fake_upstream, pretend_openai, acceptance, api_case, browser_case, isolation, old_database |

The job modules use each other one way: job_store (tables and rows), job_list (status, rating and pay of each posting), job_decisions (the owner's changes), then job_search (what the page reads, and settings), job_copy (records of the older app) and job_day (today's work). Around them: job_records (their shape), job_limits, job_apply, job_drafts and claims (drafts for an application), job_me, job_record, resume_files (resumes), career (the weekly review), job_options, job_looks (what the rules left out), job_score (score sums), job_industry, job_talks, job_results, job_add, job_places, job_known and job_search_import (older records). job_fetch finds new postings through job_sources, job_sites, job_careers, job_service and word_search, judging them by the rules in jobs/. word_search_way opens each connection for the separate container, to that site alone, and word_search_child runs inside it. outside.py waits for one request.

**The owner's own records** are in atlas.db, and only the owner's sign-in reads them.

- **Finance.** A positive amount is money in, as in the finance package. The older app has it the other way round, and ledger_shape.py is the only place that turns the sign. apps/finance/figures.js works out the figures inside the page, from those records alone.
- **Job Search.** A decision the owner changes is kept in job_changes with the rows before and after it. An import leaves those rows alone and puts the older app's version beside them in job_theirs. `gone` in job_store.py is the one place that says whether a posting is open.
- **Product Owner and advisors.** A Product Owner never reaches an AI from inside Atlas: a worker brings the text to the provider's program. packs.py holds the one list of fields that may be in it, and the owner's yes stands for exactly that list. The weekly career review has its own list and its own yes.
- **Drafts of an application.** job_drafts.py writes the text for a worker, takes the owner's contact details out of it and stores the answer whole or not at all. The owner starts every draft, and nothing is sent to an employer.

**What Atlas itself asks outside.** Each is off until switched on. A file here is beside the database, in no backup: it holds a sign-in or key.

| Module | Asks | Kept in |
|---|---|---|
| bank.py | SimpleFIN Bridge, every 6 hours | bank.json |
| job_fetch.py, word_search.py | Job boards. job_known.py gets a list of employers from GitHub when pressed | |
| burble_weather.py, burble_directory.py | Two weather services while viewed, load boards when pressed | |
| burble_loads.py | Burble's load boards, while a page shows one | |
| auctions.py | The government's surplus auctions | auctions.json |
| strategy_lab.py | The exchange's two public daily files | |
| push.py | Apple's push service | push.json |
| repo_tickets.py | GitHub's issues | |
| chatgpt.py, for chat.py and advisors.py | OpenAI, on the owner's plan | chatgpt.json |
| local_model.py, for chat.py | The model server on the owner's desktop, at a Tailscale address from the settings | a key in the settings |

## Packages without a service

The packages in apps, and migration, template and install, run by hand or are read by Atlas.

The older apps are off. No package takes over one's records until tools/migration/move.py proves they match.

## Rules the code must keep

### Only what is real

With `ATLAS_PRACTICE=off`, as installed, no section, button, search result or headline may show or count made-up data, and the practice addresses answer 404. An area appears once it holds something real. Another sign-in never sees more than before. **Stop all work**, the sign-ins and signing out stay reachable in every state, and signing out leaves nothing of the owner's on the page.

### A note for each visible change

One file in atlas/whats-new, named `YYYY-MM-DD-short-name.json`, in the same pull request, with `title` (up to 60 characters) and `text` (up to 300): what the owner can now do or will see differently, in plain words, without personal details. A broken file fails the checks. **Got it** on one device closes a note on all.

### Fast with years of data

- The overview, which every open page reads, may not grow with closed jobs: under half a second and 500 KB with five years of records. Totals still count everything, and a list that leaves older ones out says so and leads to them.
- No save may hold the database long, because every other save waits. Finance writes only the rows that differ, and the tables must end as after a complete rewrite. If they do not read back the same, the whole save is refused.
- Only the judgement on a short text, whether it holds a secret, is remembered, and only in memory.

### What comes from outside can do little

- Python packages in the images install only when they match their recorded hashes.
- Text from job sites loses invisible and direction-changing characters. An answer that unpacks beyond its limit is refused, from the bank and Apple too.
- An employer's address that stands for a private one is refused, and the connection goes to the address that was checked.
- An agent's change that adds instructions or start-up settings for an assistant is neither accepted nor sent. The words given to an agent never show in the list of running programs.
- No draft for an application is made while the owner's name is not filled in, because then it could not be taken out.
- Requests without a sign-in count as no open page, and cannot make the record grow without end.
- A page that opened Atlas holds no handle on it, and a link to evidence shows its host.

More: [monitoring.md](setup/monitoring.md) and [HOST.md](HOST.md#13-stay-on-the-newest-main).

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

## Where status lives

| Question | Decided by |
|---|---|
| What is main, and what is tested | GitHub |
| What was agreed, and the state of a feature | docs/ai/specs and SPEC.md, listed by `python tools/status.py` |
| Product decisions | GOALS.md and ROADMAP-STATUS.md, the private decisions for personal ones |
| Backup age | The backup tool's own status, on the server |
| Task and attempt history | atlas.db |
| What blocks a feature | tools/rules.py, over the record or Atlas's history |

## Ranked findings

Tests name the numbers. What keeps the finished ones done: **1, 2** tools/test_copies.py, **3** atlas/test_modules.py (the overview is still written by hand in atlas/core.py), **4** tools/status.py, **7** atlas/recovery.py and atlas/test_recovery_tables.py, which reset or keep every table in a restored copy, **8** atlas/page_parts.py. The browser still gets one script, which lets the page forbid any other.

Both open, minor:

- **5.** atlas/core.py imports most modules at its end, and they import it, so import order decides whether it starts. Deferred: hard to undo, and every test covers the order.
- **6.** Starting a temporary Atlas is written out in several test files. Change them when they are next edited.

## Separations to keep

- **The copied files.** bridge and atlas/adapters run without their neighbours, and atlas/rules.py lets Atlas judge a feature exactly as tools/check.py does.
- **Reporters outside Atlas.** Their credential can only report, and Atlas has no way to run a command on the host.
- **The backup outside Atlas.** It must work when Atlas does not. Every backup tool restores the same database file, which lets Atlas move.
- **Pi-hole and the outside watcher.** Restarting Atlas must not stop the home's DNS, and a computer cannot report its own silence.
- **Notes and code in Git, history in SQLite.** Each has one writer and its own revision number.
