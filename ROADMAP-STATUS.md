# Roadmap v11 priorities and status

*Last edited 30 December 2026.*

## Shared memory

SYNC-03 uses the [session reader and client trial](process/MEMORY.md). Record cross-client results privately. Local checks cannot establish phone access, automatic startup or write permission.

## Where Atlas runs

Owner decision, 29 and 30 December 2026. Atlas is hosted on the Windows desktop. No separate server is planned. It stays portable, so that a restore can bring it back on another computer. [HOME.md](HOME.md) has the order of work.

- DESKTOP-01. A copy is installed and stays on. Before it replaces an app: a restore from a copy away from the computer. After it: 48 hours of normal use, games included. Results on the real devices are kept in the private notes.
- CONTINUITY-01. Atlas succeeds every program the owner has built. Compare each app with its replacement on the same input and rehearse the way back before the older one retires. Finance, Job Search and GigCheck have their own records and screens in Atlas, brought over as a copy (FIN-05, JOB-05, JOB-06, GIG-03). None is replaced yet. Future experiments start in Atlas.

## Choosing between ready tasks

Keep prerequisites and the agreed order below. When two approved tasks are equally ready, favor the one that removes a recurring chore, protects income or prevents data loss. Describe the decision it improves and show one example. If waiting on hardware, finish a reproducible offline check or document the specific missing evidence. Avoid creating a second dashboard or another planning document to fill the wait.

For agent work, compare **accepted outcomes per allowance period** and interruptions to interactive use. A large diff, a busy queue and a provider switch each tell us little about what got finished.


For later agent changes see the [usage and worker references](DEVELOPMENT.md#where-to-look-first). Check live PR state before using the dated snapshot below as a merge list.

## Where things stand · 30 December 2026

- **Merged.** Pull requests up to 138 are in main, except the open drafts and those closed unused. The newest bring the owner's Finance, Job Search and GigCheck records into Atlas with their screens, Burble's weather scores, work that comes back, a sandbox for every agent, and a refusal of requests that are too large or come from another website.
- **Installed.** One copy on the desktop, reached privately over Tailscale. Which records it holds is in the private notes. Signing in with Face ID and Windows Hello worked on the real devices. No provider or home device is connected, and nothing updates the copied records.
- **Not accepted.** The pull requests were merged from Cole's GitHub account. No acceptance of a feature is recorded.
- **Review.** Large changes get a second reader before they merge, so far another Claude session. **That is not an independent review:** the same model wrote and checked the work. ChatGPT reviewed pull requests 21 to 29 before the merge and raised three findings, which Claude fixed. A review of those fixes by ChatGPT is still open:

| Finding | Pull request | Fix | Claude recheck |
|---|---|---|---|
| A folder on E: could pass the backup drive check | 23 | c4a103b1e521 | No way past it found. Not run on real Windows |
| A private Google link could pass when its host was written differently | 26 | 5b4d9a9c3ebb | Other Google hosts still passed. Now every Google address is refused as evidence |
| Going back to an earlier commit brought back its old approval | 27 | ec1903eafaf0 | No way past it found |

- **Tests.** On 30 December `python verify.py --browser` passed 50 of 50 gates on Linux with made-up data. The tests that need restic and PowerShell were run there separately and passed. The sandbox's escape tests run in the hosted Docker job. Nothing has been run by the browser checks on Windows or a phone.
- **Hosted CI** is on since 28 December, by Cole's decision. On each pull request it runs every portable, Docker and browser check, divided over several computers. It does not include the encrypted restore rehearsal, so `python verify.py` is still run locally with restic after a change to backups.

## What is next

1. Finish the desktop route: the open checks in steps 6, 7 and 9 of [HOME.md](HOME.md). Step 7 comes before Atlas replaces an app.
2. Finish the older apps in Atlas: a screen for bills, budget and runway, whose arithmetic is there (FIN-03), changing a Job Search decision, GigCheck's offer reading on the phone (GIG-04), and Burble's load boards. Then a way for newer records to come over.
3. One chat in Atlas that works with both assistants, issue 120. Cole approved building it on 30 December.
4. Atlas as a software development platform, [the section below](#software-development-platform). Next, real pull requests on the Development screen.
5. Cole's decision on the Job Search demo, [HOME.md](HOME.md#b-see-the-job-search-demo) line B.
6. The memory trial in four clients, [HOME.md](HOME.md#a-can-each-assistant-pick-up-the-thread) line A.
7. `python verify.py --browser` on Windows. It passes on Linux.
8. A review of the 28 December fixes by ChatGPT.

GitHub issues 12 (the queue) and 17 (the process trial) are open. Issue 20 covered writing the home checklist. Doing its steps is tracked in [HOME.md](HOME.md).

## Software development platform

Added 30 December at Cole's request. [DEV-01](process/specs/DEV-01.md) has the goals, the rules and the checks. In short: GitHub keeps the code and checks public projects for free. Atlas checks private projects on the desktop, in its sandbox. Pull requests of a public repository are never checked there. It is one system with the persistent agents under [AG](#ag-agents-and-costs): the same jobs, agents, allowance, sandbox and checker, with real projects to work on.

| Phase | Mark | Waits for |
|---|---|---|
| P1 public checks at GitHub | done, pull request 5: about 2 minutes instead of about 6 | Nothing. One difference from the plan: Atlas's own tests still run three times on purpose, side by side, in three different settings |
| P2 real pull requests and checks on the Development screen | running on the desktop since 30 Dec 2026 for one public project, [specified](process/specs/DEV-02.md): the Development page, atlas/changes.py for the list and linux/changes_reader.py, every ten minutes by [HOST.md section 8](HOST.md#8-show-your-real-pull-requests). Its first list matched GitHub | The page at iPhone width on real data |
| P3 Atlas's own checks for private projects | not done | P2, a limited GitHub key, and Cole's yes for the helper |
| P4 Atlas's agents build real projects | not done. The agents are rehearsed with fake programs under AG | AG3, a gateway from the sandbox to one provider, and a key that can push branches |
| P5 a template for new projects | not done | P3 |
| P6 releases with a way back | not done | P4 |

## Design audit · 29 December 2026

Claude compared main at 3c2af7a with [DESIGN.md](DESIGN.md), [SPEC.md](SPEC.md), [ARCHITECTURE.md](ARCHITECTURE.md) and the register. Every section of the page was opened in Chromium at 1440 and 430 pixels with sample data, and once with a made-up reading marked as real. All 39 gates passed first, so these are gaps the gates do not look for. Numbers are sections of DESIGN.md. Not seen on a real phone.

**To fix now**, one small pull request each:

| # | What the build does | What the document asks | State |
|---|---|---|---|
| A1 | The header says "Sample data" even when a real reading has arrived | 7: tell real and simulated apart | fixed |
| A2 | On an iPhone the theme button takes a second row and pushes the status down | 5 and 11: use the space, arrange for the phone | fixed |
| A3 | Home shows internal names such as observe-frozen, offers actions Atlas will refuse, and gives the reasons in another list | 4 and 9: the action and its reason together, in plain words | fixed |
| A4 | Finance lists bank entries first. A missing bill and the cash runway come last | 4: exceptions first | fixed |
| A5 | Records shows raw JSON, `[]` when there is nothing, and an empty box | 4, 9 and 14: a readable list, details on demand, an empty state | fixed |
| A6 | The GigCheck, Finance and monitoring demo pages have their own colors, large rounded corners and, in two, no light theme | 3, 10 and 13: one set of tokens, both themes | fixed |

**Later**, in this order. Each needs its own outcome first:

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

## The remote sprint, issue 12

All eight items are merged, tested on sample data only, and not accepted.

| Item | Issue | Result | Pull request | Still open |
|---|---|---|---|---|
| Process trial on Job Search | 17 | Overdue and due-today follow-ups | 21 | Demo decision, fresh-session recovery |
| Shared memory | 15 | Session recovery, warnings, safe corrections | 22 | The four clients, GitHub recovery on devices |
| Windows plan and installation | 13 | One read-only command, rehearsal with failure and repeat | 23 | Recheck of the fix, Windows, Docker Desktop, the real image, a real restore |
| Architecture | 14 | Map, ranked list, one duplication removed | 24 | The next finding |
| Agents | 19 | Simulated work, separate review, bounded retries | 25 | Real providers stay off |
| Dashboard | 18 | Features section, then enforced completion | 26, 27 | Recheck of two fixes, use by both assistants |
| Screens | 16 | Every state checked, four fixes | 28 | A real iPhone and desktop |
| Home checklist | 20 | HOME.md | 29, 30 | Every step |

## The stabilization plan

Cole approved this order: finish it before adding major features. The [full text](docs/history/ROADMAP-2026-12-28.md#stabilization-before-feature-expansion--28-december-2026) is kept in the history file.

| Part | Built | Still open |
|---|---|---|
| P0 process and shared memory | [Development process](DEVELOPMENT.md), [requirement register](process/REQUIREMENTS.md), [memory protocol](process/MEMORY.md), one trial feature | Owner acceptance, the four-client trial |
| Atlas Development dashboard | Features section, completion refused without evidence | The acceptance trial on a real device with both assistants |
| P1 remote verification | Browser checks, architecture review, Windows plan, installation rehearsal | Recheck of the latest fixes. Power recovery, home DNS and scanner limits need live checks |
| P2 handoff | [HOME.md](HOME.md) | Cole's decisions listed there |
| At home | A copy installed on the desktop | What is still open in HOME.md |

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
| C8 copy away from the desktop | step 7 of [HOME.md](HOME.md) | Needed before Atlas replaces an app. [HOST.md](HOST.md) section 7 describes one that is not encrypted. An encrypted one is not built for Windows in this version. Results are kept in the private notes |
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
| E5 alerts and outside monitor | simulated | Notices are shown, never sent. monitoring/watch.py is not scheduled anywhere. linux/checkin.py lets an outside service send the email; needs an account, and is made for Linux |
| E6 pause heavy jobs | simulated | Gaming benchmark blocked: desktop |
| E7 voice and agent permissions | simulated | Typed stand-ins for speech |
| Desktop side-by-side layout | simulated | On wide screens, the ten sections are a menu at the left that can be hidden, status and the stop switch stay above the open section, and a change sits beside its test log. Phones have the menu along the bottom. Search and keyboard shortcuts reach every section. Checked in Chromium from 320 to 1440 pixels, not on a real desktop or phone |

## Services

Added 28 December for the first goal of Atlas, running the services Cole has built and keeping their history. It is not in the roadmap document.

| Item | Mark | Note |
|---|---|---|
| List of services, with a year of daily history each | simulated | Services page; atlas/services.py. Made-up services only |
| Readings from the real apps | simulated; real apps blocked: desktop | linux/service_reporter.py asks each address and reports. Run against pretend apps only. Its schedule is for Linux, so the desktop needs a way to run it. See [linux/SERVICES.md](linux/SERVICES.md) |
| How often each app is opened and fails | simulated; real apps blocked: desktop | linux/usage.py, a small counter for a Python web app that runs as one process. Tried on pretend apps only, made with FastAPI, Flask and Django |
| Alert when a listed service stops | simulated | Shown in the status box and the notices, never sent. Services that go silent together share one line, and a host that is off covers its services |
| Restart from Atlas | not done | Cole's decision |

## Network and DNS

Added 28 December at Cole's request. It is not in the roadmap document.

| Item | Mark | Note |
|---|---|---|
| Pi-hole status, query and block counts | simulated | Network page; linux/dns_reporter.py. Its figures were read from a real Pi-hole 2026.12.0 in a throwaway container on 28 December, not at home |
| Blocked counts by day | simulated | Five weeks kept per resolver. The last 24-hour counts of each UTC day, never a sum |
| Stale, offline and blocking-off states | simulated | Old figures show as unknown, never zero |
| Alert when DNS stops answering | simulated | Shown, never sent. linux/checkin.py covers this and the host itself going down on Linux, once an outside account exists |
| Pause blocking and list changes | simulated | Recorded in Atlas with owner approval and the stop switch. Nothing is sent to Pi-hole |
| Run Pi-hole and point the router at it | waits: a computer that is always on, and the router | The desktop is sometimes off, so the house must not depend on it for DNS. network/PIHOLE.md has install, fallback test and rollback. Its settings started once in the cloud, never at home |

## AG: agents and costs

| Item | Mark | Note |
|---|---|---|
| AG1, AG2 handoff and service | simulated | |
| AG3 real Codex and Claude Code | blocked: your go-ahead to run live providers, and the desktop | Only a fake program can run |
| AG4 isolated worktree, cancel, revoke | simulated | A separate reviewer and bounded retries are rehearsed with fake programs in atlas/agents.py |
| AG5 local model benchmark | blocked: desktop graphics card | |
| AG5a usage log | simulated | |
| AG5b comparison | simulated | Two-week real comparison has not started |
| AG5c failed run, retry, handoff | simulated | |
| Weekly fuel gauge | simulated | atlas/fuel.py. Off by default. Readings are typed in. The Usage section shows it |
| Custom agents with versions | simulated | atlas/versions.py. The owner writes, tries and puts a version in use. The Agents section of the page has it all. The checker follows its version too (atlas/checker.py), and a new one gives a second opinion first (atlas/opinions.py) |
| Agents with switches, two groups and a changeable provider | simulated | atlas/crew.py. Off by default. The page shows them and has their switches |
| Loop that keeps the agents working | simulated | atlas/loop.py. Fake programs only. Not installed anywhere |
| Sandbox for every agent | tested on Linux with real containers | atlas/box.py. Hostile test jobs only, no real AI. Not tried on the desktop's Docker engine |
| Work that comes back | simulated | atlas/schedules.py. A schedule adds one job for the latest time it missed, and a late backup is shown. Nothing starts it by itself yet |
| Messages between agents | simulated | atlas/crewmap.py. Read from Atlas's records. The Agents section of the page draws the map and shows them |
| AG6 more workers | independent and connected workers, Gaming mode, schedules and the automatic hold simulated | One slot until the owner sets more. [POOL-01](process/specs/POOL-01.md) brings concurrent independent and connected workers forward for offline development. Measure demand and gaming impact before live scaling. |
| AG6 income experiments | paper only | [experiments](experiments/README.md) holds the ideas, a zero budget and the stop rules. No item has been looked up and nothing has been sold |

## G: apps

| App | Mark | Note |
|---|---|---|
| Job Search | simulated | The owner's postings, ratings and decisions from the older app, searched and read on the page (JOB-04, JOB-05). The owner changes a decision there, with a history and undo, and an import keeps it (JOB-06). The older app's rules for raw postings are in jobs/ (JOB-03), and nothing uses them yet. The made-up demo with follow-ups shows for every other sign-in |
| GigCheck | simulated | Offer check, a forecast compared with the finished shift, and the older app's shift log, week and settings with their own screens (GIG-02, GIG-03). The phone's offer reading is next |
| Finance | simulated | The older app's records, read only: net worth, accounts, two months of spending, what needs attention and transactions (FIN-01, FIN-02, FIN-05). Bills, budget and runway are worked out (FIN-03) and not shown yet. The made-up demo with bills and runway shows for every other sign-in |
| Host Metrics | simulated | Days and weeks, gaps shown. Windows readings blocked: desktop |
| Atlas Media | simulated queue; playback blocked: Fire TV | |
| Gig Gateway | blocked: its source | Callers must be traced before any change |
| Pilot Dashboard | blocked: its README and screens | Purpose not known, so nothing was guessed |
| Burble | simulated | The owner's drop zones with word, score and reasons, and the settings, on a page (BURBLE-01, BURBLE-02, BURBLE-03). Weather fetching is off until the owner switches it on, and without it every drop zone reads Not known. The load boards are next |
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
