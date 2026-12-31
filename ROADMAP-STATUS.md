# Roadmap v11 priorities and status

*Last edited 31 December 2026.*

## Milestones

The [goals](GOALS.md) say what Atlas is for and when it is finished. These seven milestones lead there. The owner approved them on 30 December 2026. A milestone is done only when the owner can see the result. 4, 5 and 6 do not depend on each other. No dates are set, because days of real use set the pace.

| Milestone | Done when |
|---|---|
| 1. Safe to rely on | Atlas has been rebuilt in a clean place from the copy away from the computer alone, and counts and Finance totals match. A late or failed backup shows a warning. After a night with the computer off, every missed job has caught up within an hour. Sleep and wake have been tried |
| 2. Useful every day | Job Search and Finance have replaced the older apps for one normal week, and the owner has accepted them. Balances are right. Atlas finds postings itself and misses nothing wanted that the older app found. Practice screens are hidden, Apps is on the phone's bottom bar and the guides are correct |
| 3. Tells you when something breaks | Status and Services show the computer, the backup, the bank sync and job fetching, with history. Stopping one on purpose brings a phone alert within 15 minutes. A check from outside covers the computer going off, and stays quiet about a normal night |
| 4. Older apps retired | Every older app is marked moved, replaced or dropped. Job Search goes through the whole change first, with a rehearsed way back. Burble's load boards and job scores are in Atlas, or the owner does not need them. Nothing in use runs from a disk that has not passed its health check |
| 5. Agents do real work | One job by a real AI ends in a change the owner would accept. Then a week of daily jobs stays inside the share that was set, and the stop button is tested. Then the share grows until little of the week goes unused |
| 6. Home and network | One lamp works from Atlas, and from its wall switch when the computer is off. Ad blocking runs on one device, then the rest, and the internet never depends on the desktop |
| 7. Income experiment | The first income experiment, retail arbitrage on paper, ends in keep going or stop. Others come after it, on paper first. The budget stays at zero until the owner changes it |

## What is next

**A week of normal use.** It decides milestone 2. Milestone 1 still needs the night off. Both sprints, the [Orbit redesign](process/specs/ORBIT-01.md) and what was merged in the night to 31 December 2026 are installed, up to commit 7b4ade9cb370. New versions now reach the desktop by the updater ([UPDATE-01](process/specs/UPDATE-01.md)): by itself while nobody uses Atlas, or at the owner's press. One that changes stored data, the container's settings or a program on the desktop always waits for that press.

| Installed on 31 December 2026 | Specs | Waits for |
|---|---|---|
| Job Search from the daily picks to an offer, with the owner's limits, where Atlas looks, employers from a public list, a job added by hand and what gets answers | [JOB-12](process/specs/JOB-12.md) to [JOB-21](process/specs/JOB-21.md) | A week with the owner's own records |
| More employer sites | [JOB-11](process/specs/JOB-11.md) | A first look at the two systems that could not be read from the cloud |
| Finance: left per day, months, subscriptions, loans, the weeks a bank missed, and a failed bank sync that says why | [FIN-08](process/specs/FIN-08.md) to [FIN-15](process/specs/FIN-15.md), [SUBS-02](process/specs/SUBS-02.md) | A week with the owner's own records |
| Income experiments on one page | [INCOME-03](process/specs/INCOME-03.md) to [INCOME-06](process/specs/INCOME-06.md) | A first real item |
| The agent team on named projects, two advisors, and proof of what an agent changed | [TEAM-01](process/specs/TEAM-01.md), [TEAM-02](process/specs/TEAM-02.md), [ADVISE-01](process/specs/ADVISE-01.md), [BOX-02](process/specs/BOX-02.md) | The version with TEAM-03, then the owner's setup, sign-in and yes at the computer |
| The code in smaller parts, speed with years of data, and every page checked in Safari's engine | [REF-01](process/specs/REF-01.md), [SPEED-01](process/specs/SPEED-01.md), [SAFARI-01](process/specs/SAFARI-01.md) | A real iPhone |

**Built and off.** Each needs its own yes from the owner.

| What | Spec | What it still needs |
|---|---|---|
| An email when the desktop is off | [ALERT-02](process/specs/ALERT-02.md) | The owner's account and one task |
| An encrypted copy in Google Drive | [SAFE-02](process/specs/SAFE-02.md) | The owner's password and Google connection |
| Allowance readings | [FUEL-03](process/specs/FUEL-03.md) | One reading compared with the real accounts |
| NextDNS counts | [NET-02](process/specs/NET-02.md) | A key and one task |
| LinkedIn and Indeed | [JOB-10](process/specs/JOB-10.md) | The trial on the desktop. The program has a container of its own |
| Drafts for an application and a weekly career review | [JOB-24](process/specs/JOB-24.md), [JOB-25](process/specs/JOB-25.md) | Their pages, the loop's step for drafts, a real Claude in the loop, and an allowance reading |
| Surplus auctions | [INCOME-05](process/specs/INCOME-05.md) | The owner's key |

Open beside this:

- The open checks in steps 6, 7 and 9 of [HOME.md](HOME.md). Step 7 comes before Atlas replaces an app.
- The owner's decision on the Job Search demo, [HOME.md](HOME.md#b-see-the-job-search-demo) line B.
- The memory trial in four clients, [HOME.md](HOME.md#a-can-each-assistant-pick-up-the-thread) line A.
- `python verify.py --browser` on Windows. It passes on Linux.
- A review by ChatGPT of the fixes to pull requests 23, 26 and 27.

GitHub issues 12 (the queue) and 17 (the process trial) are in the private archive. Doing the home steps is tracked in [HOME.md](HOME.md).

## Where things stand · 31 December 2026

What Atlas can do. What the owner's own copy holds, and results on the owner's devices, are in the private notes.

- **Records.** Finance, Job Search, GigCheck, Burble and Income experiments have their own screens. The first four can take over a copy of the older records.
- **Live data.** Each is off until the owner switches it on. Finance can update itself from the bank through SimpleFIN Bridge (FIN-06), gets the weeks a bank missed (FIN-12), and the owner can change what it shows (FIN-07). Job Search can take a fresh copy from the older app every day (JOB-06) and fetch new postings itself (JOB-07, JOB-11). Burble can fetch weather (BURBLE-02). The Development page can list pull requests (DEV-02) and count lines of code from GitHub (LOC-01). The chat with ChatGPT is built (CHAT-01).
- **An installed copy.** It shows only real things (PAGE-01), shows the computer's state and backup age on Status (SAFE-01), compares its job search with the older app (JOB-08) and can bring back one app from a backup (ONE-01). Bringing back one app had not been tried on Windows on 30 December 2026.
- **Not connected.** No home device, and no real AI does agent work by itself. Claude's own program did one job on the desktop on 30 December, started by hand ([note](process/handoffs/first-job-20261231.md)).
- **Not accepted.** No acceptance of a feature is recorded.
- **Review.** A large or risky change gets a second reader, so far another Claude session. **That is not an independent review:** the same model wrote and checked the work. ChatGPT's review of the fixes to pull requests 21 to 29 is still open ([history](docs/history/ROADMAP-2026-12-30.md)).
- **Checks.** GitHub runs every portable, Docker and browser check on each pull request, divided over several computers. One check opens every page in WebKit, the engine of Safari, at iPhone size. GitHub's run does not include the encrypted restore rehearsal, so `python verify.py` is still run locally with restic and rclone after a change to backups. The browser checks have not run on Windows or a phone.
- **History.** Work since 30 December 2026 is in this public repository. Pull request numbers in older notes refer to the private archive.

## Where Atlas runs

Owner decision, 29 and 30 December 2026. Atlas is hosted on the Windows desktop. No separate server is planned. It stays portable, so that a restore can bring it back on another computer. [HOME.md](HOME.md) has the order of work.

- DESKTOP-01. A copy is installed and stays on. Before it replaces an app: a restore from a copy away from the computer. After it: 48 hours of normal use, games included. Results on the real devices are kept in the private notes.
- CONTINUITY-01. Atlas succeeds every program the owner has built. Compare each app with its replacement on the same input and rehearse the way back before the older one retires. Finance, Job Search and GigCheck have their own records and screens in Atlas, brought over as a copy (FIN-05, JOB-05, JOB-06, GIG-03). None is replaced yet. Future experiments start in Atlas.

## Choosing between ready tasks

Keep prerequisites and the agreed order above. When two approved tasks are equally ready, favor the one that removes a recurring chore, protects income or prevents data loss. Describe the decision it improves and show one example. If waiting on hardware, finish a reproducible offline check or document the specific missing evidence. Avoid creating a second dashboard or another planning document to fill the wait.

For agent work, compare **accepted outcomes per allowance period** and interruptions to interactive use. A large diff, a busy queue and a provider switch each tell us little about what got finished.


For later agent changes see the [usage and worker references](DEVELOPMENT.md#where-to-look-first).

## Shared memory

[Shared personal memory](process/SHARED-MEMORY.md) works as plain files in the owner's private repository, which both assistants read and add to. The first trial in the ordinary apps, on 30 December 2026, is in its table. The phone apps are not tried, and the owner reports it if something goes wrong.

SYNC-03 uses the [session reader and client trial](process/MEMORY.md). Record cross-client results privately. Local checks cannot establish phone access, automatic startup or write permission.

## Software development platform

Added 30 December at Cole's request. [DEV-01](process/specs/DEV-01.md) has the goals, the rules and the checks. In short: GitHub keeps the code and checks public projects for free. Atlas checks private projects on the desktop, in its sandbox. Pull requests of a public repository are never checked there. It is one system with the persistent agents under [AG](#ag-agents-and-costs): the same jobs, agents, allowance, sandbox and checker, with real projects to work on.

| Phase | Mark | Waits for |
|---|---|---|
| P1 public checks at GitHub | done, pull request 5: about 2 minutes instead of about 6 | Nothing. One difference from the plan: Atlas's own tests still run three times on purpose, side by side, in three different settings |
| P2 real pull requests and checks on the Development screen | running on the desktop since 30 Dec 2026 for one public project, [specified](process/specs/DEV-02.md): the Development page, atlas/changes.py for the list and linux/changes_reader.py, every ten minutes by [HOST.md section 8](HOST.md#8-show-your-real-pull-requests). Its first list matched GitHub | The page at iPhone width on real data |
| P3 Atlas's own checks for private projects | not done | P2, a limited GitHub key, and Cole's yes for the helper |
| P4 Atlas's agents build real projects | not done. The agents are rehearsed with fake programs under AG | AG3 with its supervised first run through the gateway ([GATE-01](process/specs/GATE-01.md)), and a key that can push branches |
| P5 a template for new projects | built, [specified](process/specs/DEV-03.md): one command, in [template](template/README.md). It did not need P3, so it came first | The first real project, and a yes for its repository |
| P6 releases with a way back | not done | P4 |

## Design gaps · from 29 December 2026

Claude compared Atlas with [DESIGN.md](DESIGN.md). The first six findings are fixed ([history](docs/history/ROADMAP-2026-12-30.md)). B4 is built. The rest are still open. They are taken in this order, and each needs its own outcome first:

| # | Gap | Section | Why not now |
|---|---|---|---|
| B1 | A reload goes back to Status, and a section has no address to return to | 6 | Goes with the choice of how the phone stays signed in |
| B2 | Host history, DNS and usage are lists of figures without a trend line | 7 | More useful with real readings from home |
| B3 | Dates are written in several styles, and "last contact" is a time instead of an age | 7 and 10 | Touches every section, so after A1 to A5 |
| B4 | Agents cannot be found in the search | 6, MAP-02 | Built as [MAP-03](process/specs/MAP-03.md) |
| B5 | A cancelled task or a revoked sign-in cannot be undone | 6 | Needs a rule for what may come back |
| B6 | No page title, compact view or saved filters | 5 and 6 | Useful once there are more than a few real items |

The limits SPEC.md states for locks, approvals, device readings, attempts, notices and missing services match the code. The agent loop was missing from the architecture and 18 register rows had no pull request. Both are corrected.

## Waiting on a decision

Nothing here changes until Cole says. Each keeps its current behaviour.

| Question | Today |
|---|---|
| May a second reviewer's approval replace another's "changes requested" on the same commit? | It does. Both stay in the history |
| Should new check results on an already approved commit reopen the approval? | They do not |
| Should an old demo or handoff still count after a new commit? | It does |
| Should a feature's history have a size limit? | It has none |
| Should an owner's stop count towards three failures in a row? | It does |
| How long may a removed service stay listed as missing before its alert is dropped? | 24 hours |

## Status per roadmap item

"Simulated" means the software behaves on made-up data on a Linux cloud machine. No plug, TV, radio, real app or provider was involved. **Sample data on the desktop** means it was also seen on the real desktop or phone, still with made-up data.

Marks: **simulated** (simulated pass), **blocked** (on what), **not done** (not built, and why). No item is marked failed: every gate in `verify.py` passes. Items follow the lettered sections of the roadmap document.

## End-to-end run

`python atlas/acceptance.py` prints this: 13 simulated passes, 6 blocked, 0 failed.

## A and F: shared memory

29 Dec 2026 · [GitHub recovery](process/MEMORY.md) replaces the Docs workflow. Historical MEM-02 fixtures remain for compatibility. Run the four-client drill before claiming live recovery.

| Item | Mark | Note |
|---|---|---|
| A1 to A4 client tests | blocked: ChatGPT and Claude desktop apps and fresh iPhone sessions | Prior Docs evidence does not verify GitHub |
| F1 separate, secret-free notes | simulated | Text shaped like a credential is refused. Raw records still need a person to keep out |
| F2 short project index | simulated | atlas/projects.py |
| F3 reviewed handoffs | simulated | atlas/handoff.py |
| F4 desktop to iPhone handoff | blocked: desktop | |
| F5 automatic retrieval at session start | blocked: fresh sessions on desktop and iPhone | |
| F6 corrections, replay, conflicts, rollback | simulated | Inside Atlas. Not across real providers |

## B: desktop power

| Item | Mark | Note |
|---|---|---|
| B's action table | simulated | atlas/power.py |
| B1, B2, B4, B5 | blocked: desktop | |
| B3 choose a plug | research only | home/PLUG-CHOICE.md. Compatibility needs the desktop's power supply |
| Recovery drill | simulated | Lost network and stale readings change nothing |

## C and D: baseline, backups, host

| Item | Mark | Note |
|---|---|---|
| C1, C2 inventory | done, results private | Collector and runbook in host-readiness and install |
| C3 disk health | done, results private | |
| C4, C7 nightly copies and backup age | simulated | 48-hour flag; app folders can be included |
| C5 restore one real app | blocked: real apps | |
| C6 nightly copy on another disk | built | install/desktop_backup.py. Not encrypted |
| C8 copy away from the desktop | step 7 of [HOME.md](HOME.md) | Needed before Atlas replaces an app. [HOST.md](HOST.md) section 7 describes one that is not encrypted, and one that is (SAFE-02, install/offsite_backup.py). The encrypted one is tested with made-up data on Linux only, and not set up. Results are kept in the private notes |
| D1 energy comparison | simulated | linux/energy.py. Watts must be measured. Not needed while the desktop is the host |
| D2 to D4 another host | not planned | Kept possible: [linux/SETUP.md](linux/SETUP.md), followed once on a simulated computer |
| D5 48 hours of observation | open | Step 9 of HOME.md, in normal use |

## E: portal and controller

| Item | Mark | Note |
|---|---|---|
| E1 first screen | simulated | Host, Windows, network and plug shown apart, stale marked. Layout checked in Chromium at four widths |
| E2 power actions | simulated | One at a time, time limits, no retries |
| E3 identities and stop switch | simulated | A request over 2 MB, or 20 MB for the three imports, is refused before it is read, and so is a change sent from another website |
| E4 private access over Tailscale | seen on the desktop and phone | Results are kept in the private notes |
| E5 alerts and outside monitor | simulated | Notices are shown, and can be sent to an iPhone once turned on (ALERT-01), not yet proven on one. monitoring/watch.py is not scheduled anywhere. linux/checkin.py lets an outside service send the email; needs an account, and is made for Linux. install/desktop_checkin.py does it for the desktop and allows for a night off (ALERT-02); it waits for the owner's account and yes |
| E6 pause heavy jobs | simulated | Gaming benchmark blocked: desktop |
| E7 voice and agent permissions | simulated | Typed stand-ins for speech |
| Desktop side-by-side layout | simulated | On wide screens, the ten sections are a menu at the left that can be hidden, status and the stop switch stay above the open section, and a change sits beside its test log. Phones have the menu along the bottom. Search and keyboard shortcuts reach every section. Checked in Chromium from 320 to 1440 pixels, not on a real desktop or phone |

## Services

Added 28 December to run the services Cole has built and keep their history. It is not in the roadmap document.

| Item | Mark | Note |
|---|---|---|
| List of services, with a year of daily history each | simulated | Services page; atlas/services.py. Made-up services only |
| Readings from the real apps | simulated; real apps blocked: desktop | linux/service_reporter.py asks each address and reports. Run against pretend apps only. Its schedule is for Linux, so the desktop needs a way to run it. See [linux/SERVICES.md](linux/SERVICES.md) |
| How often each app is opened and fails | simulated; real apps blocked: desktop | linux/usage.py, a small counter for a Python web app that runs as one process. Tried on pretend apps only, made with FastAPI, Flask and Django |
| Alert when a listed service stops | simulated | Shown in the status box and the notices, and sent to an iPhone once alerts are on (ALERT-01). Services that go silent together share one line, and a host that is off covers its services |
| Restart from Atlas | not done | Cole's decision |

## Network and DNS

Added 28 December at Cole's request. It is not in the roadmap document.

| Item | Mark | Note |
|---|---|---|
| Pi-hole status, query and block counts | simulated | Network page; linux/dns_reporter.py. Its figures were read from a real Pi-hole 2026.12.0 in a throwaway container on 28 December, not at home |
| Blocked counts by day | simulated | Five weeks kept per resolver. The last 24-hour counts of each UTC day, never a sum |
| Lookups and blocked counts from NextDNS | simulated | install/nextdns_reporter.py ([NET-02](process/specs/NET-02.md)). Tested against a pretend NextDNS. It waits for the owner's yes, a key and one task |
| Stale, offline and blocking-off states | simulated | Old figures show as unknown, never zero |
| Alert when DNS stops answering | simulated | Shown, and sent to an iPhone once alerts are on (ALERT-01). linux/checkin.py covers this and the host itself going down on Linux, once an outside account exists |
| Pause blocking and list changes | simulated | Recorded in Atlas with owner approval and the stop switch. Nothing is sent to Pi-hole |
| Run Pi-hole and point the router at it | waits: a computer that is always on, and the router | The desktop is sometimes off, so the house must not depend on it for DNS. network/PIHOLE.md has install, fallback test and rollback. Its settings started once in the cloud, never at home |

## AG: agents and costs

| Item | Mark | Note |
|---|---|---|
| AG1, AG2 handoff and service | simulated | |
| AG3 real Codex and Claude Code | Claude: one job by hand on the desktop on 30 December 2026. More is blocked: the owner's written yes and a reviewed change. Codex: blocked, stays manual | By itself the loop can start only a fake program |
| AG4 isolated worktree, cancel, revoke | simulated | A separate reviewer and bounded retries are rehearsed with fake programs in atlas/agents.py |
| AG5 local model benchmark | blocked: desktop graphics card | |
| AG5a usage log | simulated | |
| AG5b comparison | simulated | Two-week real comparison has not started |
| AG5c failed run, retry, handoff | simulated | |
| Weekly fuel gauge | simulated | atlas/fuel.py. Off by default. Readings are typed in, or sent by install/allowance_reader.py once the owner sets it up ([FUEL-03](process/specs/FUEL-03.md)), which no real account has tried. The Usage section shows it |
| Custom agents with versions | simulated | atlas/versions.py. The owner writes, tries and puts a version in use. The Agents section of the page has it all. The checker follows its version too (atlas/checker.py), and a new one gives a second opinion first (atlas/opinions.py) |
| Agents with switches, two groups and a changeable provider | simulated | atlas/crew.py. Off by default. The page shows them and has their switches |
| Loop that keeps the agents working | simulated | atlas/loop.py. Fake programs only. Not installed anywhere |
| Sandbox for every agent | tested on Linux with real containers | atlas/box.py. Hostile test jobs only, no real AI. Not tried on the desktop's Docker engine |
| Gateway from the sandbox to one provider | tested on Linux with real containers and a stand-in provider. The real Claude Code program was rehearsed against the stand-in ([GATE-02](process/specs/GATE-02.md)), and the gateway's tests passed on the desktop's Docker on 30 December | atlas/gate.py, [GATE-01](process/specs/GATE-01.md). The program inside holds a placeholder and never the sign-in. Claude's own program may be started by hand behind it on a computer the owner has set up ([GATE-03](process/specs/GATE-03.md)). One real job ran by hand on the desktop on 30 December. The loop hands a gateway to every step, in a rehearsal only |
| The agent team: Software Developer and Code Reviewer first | started, simulated | [TEAM-01](process/specs/TEAM-01.md). A job names its project, test and details, and an agent its model. The loop does it that way, the Code Reviewer sees the project before and after, and the page has the fields. A real run would read as real ([TEAM-02](process/specs/TEAM-02.md)). A pass needs the proof that the tests ran ([PROOF-01](process/specs/PROOF-01.md)). The loop starts the pretend AI only, until the owner sets up the real one on a computer ([TEAM-03](process/specs/TEAM-03.md)). That is built and rehearsed, and not installed |
| Two advisors asked a few questions a week | started, simulated | [ADVISE-01](process/specs/ADVISE-01.md). atlas/advisors.py. Off by default. Atlas keeps, counts and checks the questions, and can ask ChatGPT on the chat's sign-in. The Agents page switches both, asks and shows every question (atlas/smoke_advisors.py). The loop brings Fable's questions to the pretend Claude, asks after a third failure or a marked line, and gives the answer to the next attempt as advice |
| A Product Owner for Job Search | started, simulated | [OWNER-01](process/specs/OWNER-01.md). atlas/owners.py, packs.py and tickets.py. It arrives switched off and sends nothing before the owner's yes to a fixed list of fields. The loop lets the pretend Claude read what changed, at most once a day. The Job Search page shows its note, its tickets and exactly what was sent (atlas/smoke_owner.py) |
| Work that comes back | simulated | atlas/schedules.py. A schedule adds one job for the latest time it missed, and a late backup is shown. Nothing starts it by itself yet |
| Messages between agents | simulated | atlas/crewmap.py. Read from Atlas's records. The Agents section of the page draws the map and shows them |
| AG6 more workers | independent and connected workers, Gaming mode, schedules and the automatic hold simulated | One slot until the owner sets more. [POOL-01](process/specs/POOL-01.md) brings concurrent independent and connected workers forward for offline development. Measure demand and gaming impact before live scaling. |
| AG6 income experiments | paper only | [experiments](experiments/README.md) holds the ideas, a zero budget and the stop rules. No item has been looked up and nothing has been sold |

## G: apps

| App | Mark | Note |
|---|---|---|
| Job Search | simulated | The owner's postings, ratings and decisions from the older app, searched and read on the page (JOB-04, JOB-05). The owner changes a decision there, with a history and undo, and an import keeps it (JOB-06). It picks up to five jobs a day, shows them one at a time and shows where each application stands (JOB-12). The owner changes pay, drive, years and titles on the page, and the picks follow (JOB-13). One page per job says which resume fits, holds answers to copy, keeps the posting as it read and has a follow-up note ready (JOB-14). The owner adds a job by its link or by typing it (JOB-16). Each application holds its interviews, what to get ready for them and an offer, which stands beside what goes out each month (JOB-18). One page adds up which applications were answered, and by what (JOB-19). One page lists the employers and searches that Atlas reads, and changes them (JOB-20). An employer can be picked by name from a public list (JOB-21). Local jobs get a list of their own by the older app's rules (JOB-22). The open pick stands beside the list, and everything that can be changed on a page is under one Settings tab (JOB-23), with the drive to each town, local jobs and hidden employers (JOB-26). Atlas can fetch new postings itself, judges them by the older app's rules (JOB-03, JOB-07) and rates them without AI (JOB-09). The made-up demo with follow-ups shows for every other sign-in |
| GigCheck | simulated | Set aside for now. Offer check, a forecast compared with the finished shift, and the older app's shift log, week and settings with their own screens (GIG-02, GIG-03). The code stays |
| Finance | simulated | The older app's records on the page: net worth, accounts, spending, what needs attention, transactions, bills, budget and runway (FIN-01 to FIN-05). What is left per day, the run rate and daily spending come first, then the record by month with the savings rate (FIN-08 to FIN-10). Subscriptions, price rises and charges that are easy to have forgotten have a card (SUBS-01, SUBS-02). After the budget come when each loan is paid off and the cash with the loans (FIN-11). The owner changes the records with undo (FIN-07), and the bank can update them through SimpleFIN Bridge (FIN-06). The made-up demo shows for every other sign-in |
| Host Metrics | simulated | Days and weeks, gaps shown. Windows readings blocked: desktop |
| Atlas Media | simulated queue; playback blocked: Fire TV | |
| Gig Gateway | blocked: its source | Callers must be traced before any change |
| Pilot Dashboard | blocked: its README and screens | Purpose not known, so nothing was guessed |
| Burble | simulated | The owner's drop zones with word, score and reasons, and the settings, on a page (BURBLE-01, BURBLE-02, BURBLE-03), and links to their live load boards (BURBLE-04). Weather fetching is off until the owner switches it on, and without it every drop zone reads Not known. The boards open as the provider's own page and are not shown inside Atlas |
| Harness | not carried over | Cole's decision, 29 December. Its quota rules and routing tests may still be worth reusing |

## M: media

| Item | Mark | Note |
|---|---|---|
| M1 Jellyfin on Fire TV | blocked: Fire TV | Plays only while the desktop is on |
| M2 requests and exact title | simulated | Stand-in player |
| M3 quarantined imports | simulated | No scanner installed here; an import without one is refused |
| M4 savings | simulated | media/media.py |

## R: radio

| Item | Mark | Note |
|---|---|---|
| R1 inventory and channels | blocked: the receiver, and your choice of signals | |
| R2 decoder on a known sample | simulated | Weather alert headers, synthetic audio |
| R3 scanner page | simulated | No live audio |
| R4 alerts, no recording | simulated | |
| R5 live signal and 48 hours | blocked: receiver | |

## V: home and voice

| Item | Mark | Note |
|---|---|---|
| V1 to V5 fixtures, bulbs, phone, TV, satellites | blocked: home hardware | |
| V6 scenes | simulated | home/ package, built earlier. Never run in Home Assistant |
| V7 spoken status, PC control | simulated | Docker app restarts not built: Atlas has no Docker control by design |
| V8 backlog and diagnostics | simulated | Queueing development work to a real agent is blocked with AG3 |

## H: optional

H1 file share is not started. H2 purchases are not started. H3 restore rehearsal: simulated, with Compose and restic on one cloud machine, not on another host.

## Rehearsed once by hand, not part of verify.py

With containers and restic 0.16.4 on made-up data: backup of a running Atlas, restore test, restore into a second container with matching tasks, restart with data kept, and a backup that failed clearly while Atlas was stopped. The container build needed the cloud machine's proxy certificate added to a scratch copy.
