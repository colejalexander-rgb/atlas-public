# Portable integration acceptance

*Last edited 31 December 2026.*

Scope follows development roadmap v9. Record the commit, environment and evidence for each release. Use live pass, simulated pass, failed or blocked per check.

| Outcome | Acceptance evidence |
|---|---|
| One task survives restart | atlas/smoke_worker.py must recover an expired lease, retain failed and interrupted attempts, and accept one retry. |
| Retry cannot duplicate work | The authenticated samples route must report one application and one follow-up from Job Search. Four imported shifts must yield zero additions on replay, zero bank entries and 9271 spendable cents. |
| Access stays scoped | Reject unauthenticated sample reads, revoked identities, stale revisions and non-owner acceptance. A late response after disconnect must leave the workspace empty. |
| Results can be traced | Every attempt stores who recorded it, taken from the credential. A pass needs the commit or command that was tested, or it is refused. An older pass without either cannot be accepted, but the task can be tested again. |
| Usage stays honest | Count simulated attempts separately by provider. A missing reading makes the corresponding total unknown. A reported zero stays zero. No real spend inferred. |
| Recovery is reversible | Copy SQLite twice to fresh destinations, reopen the restored database and replay the original request. Expect one task. Refuse an existing destination. |
| Backups are proven | On Linux, linux/backup.py must keep seven daily and four weekly encrypted copies, never fall back to the server's own disk, and record the backup age and last restore result. A restore counts only when hashes and row counts match. A failed run keeps the last good date. |
| The desktop copy comes back | install/desktop_backup.py must copy the running Atlas to another disk, keep seven daily and four weekly copies, and leave earlier copies alone when a run fails. A drill compares a restore. A restore into a stopped Atlas keeps the replaced file, signs out every limited sign-in and device, and leaves a complete database at every moment. The copies are not encrypted. |
| The owner can stop everything | One switch ends running work, refuses new work, refuses every scoped identity and cancels approvals. Status readings still arrive. It survives a restart and works from an old page. Resuming needs the current page. |
| Approvals are narrow | An approval covers one identity, one action and one device state, once, for at most an hour. An expired, used, denied or mismatched approval is refused. Replaying the request returns the first result without acting again. |
| Work is isolated and reviewable | atlas/isolated.py runs a scripted worker in its own Git worktree of a disposable repository without remotes. Atlas shows the diff, the test's exit code and the log. A pass needs a change, a passing test and untouched protected files. A failure followed by a passing retry counts as one accepted feature. Cancelling kills the work. |
| Providers stay off | The owner's chat (CHAT-01) is the one exception: switched on, it sends the owner's own messages to ChatGPT. An advisor (ADVISE-01) may use its sign-in for a few counted questions a week, once the owner has agreed to that. For agents, Codex and Claude Code share one adapter interface, tested with fake_provider.py only. No setting can start a real program. Each provider is off until the owner switches it on. Used-up allowance, an API key, extra paid usage, or output that does not prove the subscription covered the work pauses it. Only the owner resumes, even after the reset time. A pause does not use up an attempt. |
| Bad input is refused, not fatal | Malformed text, numbers too large to store and dates outside 2000 to 2100 get a 422 that does not repeat the input. Nothing is stored and the overview keeps working. |
| Alerts are few and honest | A problem is told once, however often it repeats. Recovery is told after ten clear minutes. A service that vanishes from the readings stays open and unknown: it ends when seen running for ten minutes, after 24 hours missing (told as no longer checked, never as recovered) or when the owner removes the host. Problems found together share one notice. A planned shutdown holds only the host's silence, and status still reads unknown. Notices are stored and shown, never sent. |
| Home and media services stay off | Home Assistant and Jellyfin start only when their Compose profile is named. They answer on their own computer only by default, have memory limits, and media is read-only. Syntax checked; never started. |
| The providers compare fairly | atlas/compare.py shows one month side by side: subscription cost from dated readings, an API estimate kept apart, retries, rework and accepted features. A shared feature counts once. Every paid period counts for its days in the month, and each day is priced once, by the newest reading that covers it. If any day so far has no reading, the cost is unknown. A missing figure makes its total unknown. |
| Shared notes can be traced back | A project index points at source, last verified result, blocker and next action. An earlier shared note returns as a new revision. Text shaped like a password, token or key is refused. |
| The end-to-end run is rehearsed | atlas/acceptance.py marks each step as simulated pass, blocked or failed and fails the gates if any step fails. |
| Voice goes through the same checks | atlas/voice.py runs a fixed set of typed stand-ins for spoken phrases under the microphone's own identity. A repeat acts once, a restart waits for portal approval, an expired approval is refused, and plug, forced power and shell requests are refused. Source, intent and result are kept, not the words. No speech recognition or microphone is connected. |
| Media arrives whole or not at all | media/media.py copies into quarantine and publishes only a complete file of the right kind that passes the scanner, never replacing one. Playback needs the exact title and checks wake apart from play, on a stand-in player. Savings count cancelled subscriptions only, less added cost. |
| Public alerts are decoded, receive only | sdr/sdr.py decodes labeled sample audio of weather alert headers through noise and a damaged copy. An odd copy beside two that agree is outvoted, never reported as its own alert. Two broadcasts close together stay separate. Copies that disagree with no majority are shown as heard but unclear, not guessed. Atlas lists each alert once, marks a silent receiver stale and keeps no audio. No receiver is attached. |
| Host history keeps gaps | atlas/metrics.py keeps one bounded row per host per hour and shows days and weeks. A missing hour or figure reads unavailable, not zero, and hours in a planned shutdown are left out. |
| Home DNS is watched, not steered | linux/dns_reporter.py sends whether DNS answers and four counts; Atlas never holds the Pi-hole password, a looked-up name or a device name. Old or unreadable figures are unknown. No answer, failed blocking and blocking left off raise one alert each. Blocking that cannot be told is unknown, never fine, except for two minutes after a pause runs out. Pause and list changes are simulated records: a non-owner needs an approval for exactly that pause, the stop switch refuses changes, and nothing is sent to a Pi-hole. For five weeks it keeps the last counts of each day and the share of checks that answered; days are never added up, and a day without a reading is unknown. Only the owner sees the counts and the days. network/PIHOLE.md holds install and rollback. Read once from a real Pi-hole in a throwaway container, never at home. |
| Work page offers what will be accepted | Tasks are listed oldest first, so a task that waits for the last one waits for the newest one not cancelled. On a page loaded or refreshed while all work is stopped, task buttons the server would refuse are not shown; an older open page still gets a refusal. The owner can add a limited sign-in; its credential is shown once, kept nowhere and cleared on leaving. Checked in Chromium on Linux with sample data. |
| Heavy work can be held | The owner can pause new heavy jobs and resume them from a current page. Light sample jobs and the portal keep working. |
| [POOL-01 v1](process/specs/POOL-01.md) · independent and connected workers, Gaming mode, schedules and the automatic hold built on sample data, the desktop trial and adoption planned | Independent workers run concurrently, each with its own lease, once the owner allows more than one. Connected workers exchange reviewed outputs through Atlas. Gaming holds expensive work while light tasks continue. |
| A silent host is noticed | monitoring/watch.py, run on another machine, reports after three failed checks and again on recovery, once each. Not scheduled or tested on real machines. linux/checkin.py goes the other way, on a Linux host: it checks in with an outside service, which sends the email when check-ins stop. install/desktop_checkin.py does so for the Windows desktop and allows for a night off (ALERT-02). |
| Backups can carry app folders | Folders named in the backup settings are copied with the database and checked file by file on restore. A missing folder fails the run. Links are not followed. |
| App workflows run on samples | Job Search shows profile fit and response rates by week applied, and an applied job cannot move back to before applying. GigCheck checks a typed offer on the device with its own code, counting all miles and minutes, and can compare accepted offers with the logged shift. The page compares a typed forecast with the finished shift the same way. Finance marks scheduled bills paid, different, missing or upcoming, and shows cash runway and gig profit against a monthly target. In the runway a payment of at least the amount settles a bill; a smaller one leaves the rest owed on the due date, or at once if that has passed. |
| App pages show sample data | Job Search, GigCheck and Finance pages show what each app's real module computes from sample data in memory. For a limited sign-in nothing is stored, no page can write, and no live app is connected. The owner's sign-in shows the owner's records instead. |
| Search moves, never acts | On the signed-in page, Ctrl K or / finds a section, service, app or feature and goes there. No result changes, starts or stops anything, the stop switch included. 1 to 9 open the sections. Single keys do nothing while typing and can be switched off. A list that cannot be loaded is named as missing. Checked by atlas/smoke_search.py. |
| Costs are dated and honest | Allowance, reset time and cost come from readings the owner types in, each with its date. An allowance expires at its reset. Cost per accepted feature needs a cost, its period and at least one accepted feature in that period. Otherwise it is unknown. |
| Review is separate and retries are bounded | atlas/agents.py rehearses work, failed test, review, correction and owner decision with fake programs. An identity that reviews cannot work. Retries wait, stop after three failures in a row and survive crashes without a second result. |
| The page is honest in every state | Loading, offline, stale and refused each say so. When a sign-in is no longer accepted, everything it showed is removed at the next check. atlas/smoke_states.py checks this with missing sensors and old or failed backups. |
| A feature shows its evidence | atlas/features.py keeps a history that is only added to, and works out stage, blockers and next action with the same rules as process/check.py. Outdated or missing results never count. Unknown cost stays unknown. atlas/feature_steps.py refuses a step that is not earned: missing, failed, skipped or outdated results, changed criteria, open deviations, self-review or no owner decision block completion through the API too. No live evidence or release can be recorded in the simulation. |
| Work has limits | A task cannot start until everything it needs is accepted. It has five attempts of ten minutes unless set otherwise, up to 20 attempts and an hour. Heartbeats cannot extend a run past its limit. Cancelling ends a running attempt, refuses its late result and is final. |
| Power follows the readings | atlas/power.py holds roadmap B's table. Windows, network and smart plug are read separately and each shows when it is stale. Only a current reading allows an action, a network read as down allows none, one action runs at a time, and it times out without retrying or escalating. The emergency action needs a freeze the owner read, the plug read as on and a confirmation. All simulated: nothing reaches a plug or computer. |
| Usage is logged by task | Entries the owner types in and simulated ledger attempts are totalled separately by task, assistant and model. A missing figure makes its total unknown. Entries hold metadata only and a removed entry stays on record. |
| Backup age is flagged | A copy older than 48 hours is flagged whatever target the reporter sends, and a failed run still says how old the newest good copy is. |
| Status comes first | Host state, last contact, services, backup age and alerts lead the page on phone and desktop. A missing, failed, paused, future or old reading shows unknown. The header says sample data only while no real reading is held. The page never says all is healthy while a desktop reading is unknown, and names it. A desktop read as frozen or a network read as down needs attention. If Atlas cannot be reached, refuses, or does not answer a check within ten seconds, the page drops its last all-clear and says which. Real readings are refused until ATLAS_LIVE_STATUS=on. linux/reporter.py only reads the host, sends missing values as missing, and holds a credential that can do nothing else. |
| Older data survives | A database written by PR 1 (atlas/old_database.py) must open with every row kept and replay its old requests. Every schema change runs against it. |
| The older name still opens what it saved | The portal was called Relay until 30 December 2026. atlas/test_settings.py must find a relay.db with its history, read RELAY_ settings unless an ATLAS_ one is set, and stage an older note. linux/test_backup.py must restore an older copy and keep both names as one series. |
| Moves lose nothing | No app moves until migration/move.py check says its record is complete, with a restore check newer than the backup. Snapshots of the old and new data must match on every table, row, type and file before switching over. The real apps are recorded as not ready. |
| Atlas can keep the shift log | Atlas works out offers, shifts and the weekly goal as the older GigCheck app does, compared with answers recorded from that app's own code. Shifts and settings last in atlas.db, only the owner's sign-in reads them, and a removed shift can be put back. gig_import.py brings the older app's records over from a copy, all or none, and reads every one back. Apps > GigCheck shows and changes them. |
| Shifts are never counted twice | GigCheck gives each shift an ID when it is recorded. Reordered exports, larger later exports and equal shifts on one day import without duplicates or loss. A changed shift, a missing or repeated ID, or dates shared with an export without IDs is refused whole. |
| Atlas can keep the finance records | atlas/ledger_import.py brings the older finance app's records over from a finished copy, all or none, and reads every one back. Amounts are exact cents, transaction IDs and the owner's changes stay as they were, and sign-ins and keys are left out. On made-up records that app's own calculations give the same answers before and after, in a check run by hand with a private file. Only the owner's sign-in reads them. Apps > Finance shows them read only, with their age and their gaps. |
| SYNC-03 v1 · Resume and close | From one pinned Atlas commit return the reviewed handoff, pending IDs, matching proposals and stale history separately. At close classify a technical draft as review, duplicate, conflict or stale. Reject malformed or credential-shaped input. No automatic publishing. Verify provider access separately using [the recovery drill](process/MEMORY.md#recovery-drill). |
| SYNC-03 v2 · Personal continuity | [Post-redesign sprint and M1–M8](process/SHARED-MEMORY.md). Apply a preference learned in the other assistant, then carry a correction back. Preserve v1. Verify ordinary chat separately from assisted recall. |
| Shared memory stays reviewable | Keep personal context in the private memory repository, and the technical brief and handoffs in Atlas Git history. Stage Project, Base, ID, Evidence and Next through atlas/handoff.py. Ignore exact duplicates. Hold conflicting IDs and stale bases apart, and keep merged notes merged. Reread both Git revisions before manual merge. |
| Real clients agree | Verify both directions with physical iPhone and desktop, then test standalone room voice. With Windows off it needs a computer that is always on, so that part waits. Screen simulation alone cannot pass this gate. |

Pending beyond this slice are real provider readings, automatic routing, cross-client recovery, live monitoring, media playback, hardware, SDR and migration. No external actions are part of the test runner.

## Private sandbox review

- Serve HTTPS through Tailscale with an exact configured host and a loopback backend. Disable practice routes in private mode. Test proxy headers separately from real devices.
- Recover a lease using the visible revision. Reject guessed future revisions. A sanitized recovery copy cannot revive identities or leases. Empty and damaged databases must leave no output.
- Show a device reading with its time. A missing, future or older reading than the maximum age (120 seconds) is unknown and blocks every power action. Recovery resets every reading to unknown and ends any action in progress.
- Recheck staged notes against the current brief and ignore line-ending variations. GitHub main remains authoritative. SQLite snapshots have independent revisions.
- Preserve payloads across ambiguous retries within a browser session and worker retries. After disconnect, reload or process loss inspect existing work before submitting again.
- Reads should progress under a reserved writer lock. Reads for a page wait at most 0.25 seconds for the lock, and writes and work in the background 5 seconds. A request then returns 503. A worker repeats an identical finish request until its lease expires. Record denied authentication, scope and conflict responses without input data, under the client's name when its token is known. Repeats of the same denial within a minute become one counted row. Restrict audit details to the owner, who can separate events from denials. Under contention the server log is the fallback.
- The page asks only for what the connected identity may read.
- Follow HOST.md for physical gates. Simulations never authorize live providers, device actions or migration.

## JOB-01 v1

Retrospective pilot, 28 December 2026. Source: “App workflows run on samples” above and PR #5. Original request: Development-Roadmap-v9 in Drive, section G, Job Search row, “Summarize weekly response rates”. This records existing sample behavior for review. Owner acceptance is pending.

Determine what share of applications sent in each week received an answer by a chosen date. Use the in-memory tracker in jobs/jobsearch.py and weekly in jobs/report.py. Exclude live records, applications, outreach and changes to the portal.

An answer is a recruiter screen, interview, offer or rejection dated on or after the application and no later than the chosen date. Withdrawing is not an answer.

1. JOB-01a. Apply twice in the week of December 7 and once in the week of December 14, 2026. Record one rejection on December 20 for the first week. At December 31 expect 1/2 (50%) and 0/1 (0%), grouped by Monday of application week.
2. JOB-01b. In a separate run, record a December 20 interview and a December 10 withdrawal. At December 19 both weeks must show zero answers.
3. JOB-01c. In a separate run for each of recruiter screen, interview, offer and rejection, record that one event on December 20 for the first week. At December 20 expect 1/2 (50%) for that week and 0/1 (0%) for the next.

Reproduce in order with the fixture in jobs/test_report.py. From jobs run
`python -B -m unittest -v test_report.Report.test_rate_by_week_applied test_report.Report.test_later_events_are_not_counted_early_and_withdrawing_is_no_answer test_report.Report.test_each_kind_of_answer_counts`.
The assertions demonstrate all three outcomes. The answer definition and JOB-01c were added in review on 28 December 2026, before acceptance. Runtime behavior is unchanged. Close the in-memory tracker to discard the data. No runtime release is included. Revert the documentation and test commits to roll back this record.

## P0 v1 • 28 December 2026

Cole requested finalization of priorities 1–3 in the 28 December development session. Baseline e022ec1b4703, roadmap v11 stabilization items 1–3. Preserve the existing manual release decision. No dashboard, provider credentials, deployment, personal exports or claims of automatic startup in vendor clients.

1. FLOW-1. Validate a feature record against the proposed commit. Missing checks, stale reviews, self-review and unresolved deviations must block acceptance. An accepted simulation must not count as deployed.
2. TRACE-1. Index the approved roadmap requirements and workflows with stable IDs, scope, source, code evidence, gaps and next checks. Fail on missing IDs and broken local evidence paths.
3. MEM-1. Limit development retrieval to relevant files at pinned Git revisions. Stage a dated proposal against a saved revision. Only a reviewed writer can apply it. Replay, conflicting IDs, concurrent edits, correction and restore must preserve history. Test with disposable data. Record actual client recovery separately.

Run python verify.py. For an independent audit compare the branch with main, including the pre-existing JOB-01 pilot. Roll back by reverting the workflow changes together. For Docs use a new reviewed correction based on current revision. Never reset the shared folder.

## Specs in their own files

From JOB-02 on, each spec is one file in process/specs, committed alone before its code. process/check.py names that commit as the baseline and compares the text.

| Spec | Outcome | Issue |
|---|---|---|
| [JOB-02](process/specs/JOB-02.md) | Overdue and due-today follow-ups in Job Search | #17 |
| [JOB-03](process/specs/JOB-03.md) | Atlas judges a posting by the older Job Search app's rules | None, Cole's request of 30 December |
| [JOB-04](process/specs/JOB-04.md) | Atlas keeps the owner's Job Search records | None, Cole's request of 30 December |
| [JOB-05](process/specs/JOB-05.md) | The Job Search screen on those records | JOB-04 |
| [JOB-06](process/specs/JOB-06.md) | Changing a Job Search decision in Atlas, with history and undo | JOB-05 |
| [MEM-02](process/specs/MEM-02.md) | Session recovery and safe corrections of shared memory | #15 |
| [INSTALL-01](process/specs/INSTALL-01.md) | Read-only Windows plan and a rehearsed installation | #13 |
| [ARCH-01](process/specs/ARCH-01.md) | Architecture map, ranked backlog and one duplication removed | #14 |
| [AGENT-01](process/specs/AGENT-01.md) | Simulated implementation, independent review and bounded retries | #19 |
| [DASH-01](process/specs/DASH-01.md) | Atlas Development dashboard with enforced completion | #18 |
| [UI-01](process/specs/UI-01.md) | Screen checks in every state and high-impact fixes | #16 |
| [HOME-01](process/specs/HOME-01.md) | One ordered home checklist | #20 |
| [GIG-01](process/specs/GIG-01.md) | Forecast against the finished shift in GigCheck | None, roadmap G3 |
| [BURBLE-01](process/specs/BURBLE-01.md) | Drop zone weather scores as the older Burble app gives them, and Not known for missing or old weather | None, Cole's request of 30 December |
| [BURBLE-02](process/specs/BURBLE-02.md) | Burble's private settings and drop zone list in Atlas, and weather fetched from two fixed services, switched off | None, Cole's request of 30 December |
| [BURBLE-03](process/specs/BURBLE-03.md) | The Burble screen: drop zones with word, score and reasons, and the settings | BURBLE-02 |
| [BURBLE-04](process/specs/BURBLE-04.md) | Burble's live load boards, one press away as the provider's own page | BURBLE-03 |
| [GIG-03](process/specs/GIG-03.md) | The GigCheck screen on those records | GIG-02 |
| [GIG-02](process/specs/GIG-02.md) | Atlas keeps the shift log and takes over the older app's records | None, Cole's request of 30 December |
| [INCOME-01](process/specs/INCOME-01.md) | A place for income experiments, with stop rules | None, roadmap AG6 |
| [SERV-01](process/specs/SERV-01.md) | A list of Cole's services with a year of history | None, Cole's first goal for Atlas |
| [SERV-02](process/specs/SERV-02.md) | A notice when a listed service stops or goes silent | None, Cole's first goal for Atlas |
| [SERV-03](process/specs/SERV-03.md) | A program at home that asks each listed app whether it answers | None, Cole's first goal for Atlas |
| [SERV-04](process/specs/SERV-04.md) | A small counter for how often each app is opened and fails | None, Cole's first goal for Atlas |
| [NET-01](process/specs/NET-01.md) | Home network blocking and monitoring, ready to install | None, Cole's request |
| [NET-02](process/specs/NET-02.md) | Lookups and blocked counts from NextDNS on the Network page, for the owner only and without alarms | NET-01, the owner's choice of 30 December |
| [FUEL-01](process/specs/FUEL-01.md) | Measure a weekly allowance, forecast it to the reset and hold agents back in time | None, Cole's request for agents that use the whole week |
| [CREW-01](process/specs/CREW-01.md) | Agents with their own switch and a changeable provider. Experiments use spare capacity only | None, Cole's requests of 28 December |
| [LOOP-01](process/specs/LOOP-01.md) | One program keeps the agents working day and night and stops when it should | None, Cole's requests of 28 December |
| [MAP-01](process/specs/MAP-01.md) | See who among the agents said what to whom | None, Cole's request of 28 December |
| [MAP-02](process/specs/MAP-02.md) | Click an agent or a line on Atlas's page to see what it does and says | None, Cole's request of 28 December |
| [MAP-03](process/specs/MAP-03.md) | Find an agent in the search and open it | None, Cole's request of 30 December |
| [CREW-02](process/specs/CREW-02.md) | Add an agent or move it to another AI provider on Atlas's page | None, Cole's principle of 28 December |
| [CHECK-01](process/specs/CHECK-01.md) | An agent's check is held back and counted like any other job | None, Cole's request of 28 December |
| [FUEL-02](process/specs/FUEL-02.md) | See on Atlas's page whether the week lasts, and set what is kept | None, Cole's request of 28 December |
| [FUEL-03](process/specs/FUEL-03.md) | The gauge gets fresh readings from the providers' own programs, sent by one sign-in the owner names. Off until then | FUEL-01, FUEL-02. Cole's yes of 30 December to building and merging it. Setting it up waits for Cole |
| [GIVE-01](process/specs/GIVE-01.md) | Give an agent a job on Atlas's page and see its open jobs | None, Cole's wish of 28 December for agents that run all day |
| [READ-01](process/specs/READ-01.md) | Agents read the text of their jobs, from any sign-in allowed to create them | Cole's choice of 29 December |
| [OWN-01](process/specs/OWN-01.md) | Write a custom agent, try it, put it in use and go back | None, Cole's request of 29 December |
| [OWN-02](process/specs/OWN-02.md) | Write, try and use a custom agent on Atlas's page | None, Cole's request of 29 December |
| [OWN-03](process/specs/OWN-03.md) | A checker that follows the owner's words, tried by a second opinion | None, Cole agreed on 29 December |
| [OWN-04](process/specs/OWN-04.md) | Ask for and read a second opinion on Atlas's page | None, Cole agreed on 29 December |
| [BOX-01](process/specs/BOX-01.md) | Every agent's program, test and check runs in a throwaway container that shares nothing with the computer | Cole's decision of 30 December |
| [BOX-02](process/specs/BOX-02.md) | A job is tested on its recorded commit alone, and its change shows every added and removed line whatever the job says about its files | Cole's approval of 31 December |
| [GATE-01](process/specs/GATE-01.md) | A provider's program in the sandbox reaches that one provider through a gateway and nothing else, and never holds the sign-in. Only a stand-in provider is reachable until Cole says otherwise | Cole's request of 30 December |
| [GATE-02](process/specs/GATE-02.md) | The real Claude Code program, at one pinned version, is rehearsed in the sandbox and through the gateway against a stand-in that plays Anthropic. No account or model, and nothing is switched on | Cole's choice of 30 December |
| [GATE-03](process/specs/GATE-03.md) | Claude's own program may do one job for real: in the sandbox, through the gateway, started by hand, and only where the owner has put a subscription's sign-in and made one network. An ordinary paid key is refused. Codex and the loop stay off | Cole's choice of 30 December. Merged only with his written yes |
| [FIN-01](process/specs/FIN-01.md) | Atlas keeps the finance records and takes over the older app's files | None, Cole's request of 30 December |
| [FIN-02](process/specs/FIN-02.md) | What is owed, owned and spent by category, with the older finance app's answers and a doubt for whatever is missing or old | None, Cole's request of 30 December |
| [FIN-04](process/specs/FIN-04.md) | Bills, budget, missed payments and runway on the Finance page | FIN-02, FIN-03 |
| [FIN-03](process/specs/FIN-03.md) | Bills, budget, missed payments and how long the cash lasts, with the older finance app's answers and a doubt for whatever is missing or old | None, Cole's request of 30 December |
| [FIN-06](process/specs/FIN-06.md) | Live bank data through SimpleFIN Bridge, connected by the owner | FIN-01, FIN-05 |
| [FIN-07](process/specs/FIN-07.md) | The owner changes transactions, limits, commitments, bills and accounts, with undo | FIN-04, FIN-05, FIN-06 |
| [FIN-12](process/specs/FIN-12.md) | The weeks a bank missed come in when it answers again, and the page says which days cannot | FIN-06 |
| [FIN-08](process/specs/FIN-08.md) | What a month costs and brings in and where that is heading, what each day cost and how much is left per day. The arithmetic | FIN-02, FIN-03, FIN-07 |
| [FIN-09](process/specs/FIN-09.md) | What is left per day, the run rate and daily spending on the Finance page | FIN-04, FIN-08 |
| [FIN-10](process/specs/FIN-10.md) | What came in, went out and was kept in each month, with the savings rate | FIN-08, FIN-09 |
| [FIN-11](process/specs/FIN-11.md) | When each loan is paid off, what a larger payment changes, and the cash over 24 months with every loan in it until it is paid | FIN-02, FIN-03 |
| [FIN-13](process/specs/FIN-13.md) | Adding, changing and removing a loan on the Finance page, with undo | FIN-07, FIN-11 |
| [FIN-14](process/specs/FIN-14.md) | Hotels and flights as spending or as work travel, chosen on the Finance page, with undo | FIN-02, FIN-07 |
| [FIN-15](process/specs/FIN-15.md) | A bank sync that asks SimpleFIN again when its data is not ready, and never sends the sign-in elsewhere | FIN-06 |
| [SUBS-01](process/specs/SUBS-01.md) | Which charges come again and again, which cost more than a year ago and which are easy to have forgotten, with the reason. The arithmetic | FIN-02, FIN-03, FIN-08 |
| [SUBS-02](process/specs/SUBS-02.md) | Subscriptions, price rises and charges worth a look on the Finance page | FIN-09, SUBS-01 |
| [JOB-07](process/specs/JOB-07.md) | Atlas fetches new job postings by itself from public job boards, off until the owner switches it on | JOB-03, JOB-06 |
| [JOB-11](process/specs/JOB-11.md) | Employers on eight more hiring systems are read as the others are | JOB-07. Cole's request of 30 December |
| [FIN-05](process/specs/FIN-05.md) | The owner's finance records on Atlas's page, read only, with their age and what is not known | None, Cole's request of 30 December |
| [SIGN-01](process/specs/SIGN-01.md) | Sign in with Face ID or Windows Hello at the private address, off until the owner switches it on | Cole's choice of 29 December. Rehearsal on the real devices before use |
| [CHAT-01](process/specs/CHAT-01.md) | One private conversation in Atlas, answered by ChatGPT, off until the owner switches it on | Cole's approval of 30 December. Cole's own sign-in before use |
| [CHAT-02](process/specs/CHAT-02.md) | The chat's page, on the desktop and the phone | Cole's approval of 30 December. Cole's own sign-in before use |
| [ALERT-01](process/specs/ALERT-01.md) | A message on the owner's iPhone when something breaks, sent through Apple's push service and readable there alone | SERV-02. Cole's choice of 30 December. Turning it on is the owner's own step |
| [ALERT-02](process/specs/ALERT-02.md) | An email when the desktop itself is off, through an outside service, that stays quiet over a planned night off | ALERT-01, NET-01. Cole's request of 30 December. The owner's own account, and a yes before its task runs on the desktop |
| [SERV-05](process/specs/SERV-05.md) | The bank sync, job fetching, the daily copy and the pull request reader on Services, with history and a notice when one stops | SERV-01, SERV-02 |
| [JOB-10](process/specs/JOB-10.md) | LinkedIn and Indeed searched by words, off until the owner switches it on. The outside code has a container of its own, without network or data (version 2) | JOB-07. Cole's request of 30 December. The owner's yes before it is switched on |
| [JOB-09](process/specs/JOB-09.md) | A rating with reasons, by the older app's rules, for postings that only Atlas found | JOB-03, JOB-07 |
| [INCOME-02](process/specs/INCOME-02.md) | The resale test on a page: one item in a few fields, the answer at once, and the verdict after 20 | INCOME-01. Cole's choice of 30 December |
| [INCOME-03](process/specs/INCOME-03.md) | What every income experiment shares: limits, rules that lock, records and one verdict | INCOME-01. The owner's request of 30 December |
| [INCOME-04](process/specs/INCOME-04.md) | Atlas keeps the owner's income experiments: written, started when complete, recorded and ended with an outcome | INCOME-03. The owner's yes to the plan, 30 December |
| [INCOME-05](process/specs/INCOME-05.md) | Atlas collects open government surplus auctions in the states the owner names, and shortlists them by plain rules | INCOME-04. Off until the owner types a free key |
| [INCOME-06](process/specs/INCOME-06.md) | The page Income experiments: every experiment with its verdict, records and auctions in one place, for the owner only | INCOME-04 and INCOME-05. On paper only: nothing buys, bids or posts |
| [ORBIT-01](process/specs/ORBIT-01.md) | The Orbit redesign: what needs the owner, the agents and development progress on one first page, and the apps inside the same frame | Cole's request of 30 December. The owner's yes before it is installed |
| [REF-01](process/specs/REF-01.md) | The larger refactor after the review of 30 December: the same Atlas in parts that several can change at once | ARCH-01. Cole's request of 30 December |
| [PAGE-01](process/specs/PAGE-01.md) | On an installed Atlas the owner sees only real things, and reaches the apps with one tap on a phone | Cole's request of 30 December |
| [SAFE-01](process/specs/SAFE-01.md) | Status shows the desktop and the age of its backup, a missed night is caught up, and a rebuild can be tried beside the running Atlas | Cole's request of 30 December. The owner's yes before its tasks run on the desktop |
| [SAFE-02](process/specs/SAFE-02.md) | An encrypted copy in Google Drive that comes back with the saved password alone | SAFE-01. The owner's yes before anything is installed, connected or replaced |
| [JOB-12](process/specs/JOB-12.md) | At most five jobs a day to decide about, one at a time, what to do next, and where each application stands | JOB-06, JOB-09. The owner's plan of 30 December |
| [JOB-15](process/specs/JOB-15.md) | A posting the older app no longer brings leaves the open list and the picks, and boards read only in part have a limit too. What a fetch closed stays closed | JOB-04, JOB-07, JOB-12. A fault found in the review of 31 December |
| [JOB-17](process/specs/JOB-17.md) | A job that closed and is listed again under a new ID is offered again, with the day it was first found | JOB-07, JOB-12, JOB-15. The owner's plan of 30 December |
| [JOB-13](process/specs/JOB-13.md) | The limits of the job search, changed on the page and tried before they are saved: pay, drive, years and titles | JOB-09, JOB-12. The owner's plan of 30 December |
| [JOB-14](process/specs/JOB-14.md) | One page to apply from: which resume and why, answers to copy, the posting as it read, and a follow-up note. Atlas sends nothing | JOB-06, JOB-09, JOB-12. The owner's plan of 30 December |
| [JOB-16](process/specs/JOB-16.md) | A job the owner found, added by its link or by typing it, rated at once and ready to apply for | JOB-07, JOB-09, JOB-12, JOB-14. The owner's plan of 30 December |
| [JOB-18](process/specs/JOB-18.md) | Interviews with what to get ready for them, and an offer beside what goes out each month and the other offers | JOB-06, JOB-12, JOB-14, FIN-04. The owner's plan of 30 December |
| [JOB-19](process/specs/JOB-19.md) | Which applications were answered, by where the job came from, the resume, how soon and the kind of work, and what the reasons and the good jobs say | JOB-06, JOB-09, JOB-12, JOB-14, JOB-18. The owner's plan of 30 December |
| [JOB-20](process/specs/JOB-20.md) | Where Atlas looks for jobs, changed on the page: employers by their link, and the words for LinkedIn, Indeed and Himalayas | JOB-07, JOB-10, JOB-11, JOB-13, JOB-16. The owner's plan of 30 December |
| [JOB-21](process/specs/JOB-21.md) | Employers picked by name from a public list, which Atlas gets when the owner asks for it | JOB-20. The owner's plan of 30 December |
| [JOB-22](process/specs/JOB-22.md) | A second list, of jobs near home, made by Atlas with an hourly floor and a drive of its own | JOB-07, JOB-09, JOB-12. The owner's plan of 30 December |
| [JOB-23](process/specs/JOB-23.md) | Job Search with the open pick beside the list, and a Settings tab with everything about it that can be changed on a page | JOB-12 to JOB-22, OWNER-01. The owner's request of 31 December |
| [JOB-26](process/specs/JOB-26.md) | The drive to each town, what counts as a local job and the hidden employers, changed on pages under Settings | JOB-06, JOB-13, JOB-22, JOB-23. The owner's yes of 31 December |
| [JOB-24](process/specs/JOB-24.md) | Drafts for an application the owner picks, made from the owner's own facts, with every unsupported claim marked. Off, and the owner sends every application | JOB-09, JOB-14, OWNER-01. The owner's plan of 31 December |
| [JOB-25](process/specs/JOB-25.md) | A weekly look at the direction of the job hunt, beside the Product Owner's daily one, with a yes of its own. Off | JOB-19, JOB-20, OWNER-01. The owner's plan of 31 December |
| [JOB-08](process/specs/JOB-08.md) | What the older Job Search app found and Atlas did not, with the reason, and new postings first | JOB-07 |
| [UPDATE-01](process/specs/UPDATE-01.md) | The installed Atlas follows main by itself while nobody uses it, or at the press of a button, and takes back a version that does not work | DESKTOP-01. Cole's request of 30 December. The owner's yes before it is installed, and again before it is switched on |
| [ONE-01](process/specs/ONE-01.md) | Bring back one app from a backup and keep what the others recorded since | DESKTOP-01 |
| [DEV-01](process/specs/DEV-01.md) | Goals for Atlas as a software development platform: GitHub checks public projects, Atlas checks private ones, and the persistent agents build | Cole's request of 30 December. Each phase has its own approval |
| [DEV-02](process/specs/DEV-02.md) | See the open pull requests of public projects, their checks and their agents in Atlas | DEV-01. The owner's yes before its reader runs on the desktop |
| [DEV-03](process/specs/DEV-03.md) | One command starts a new project with a running page, its rules, the design directive and its checks, public or private | DEV-01. The owner's yes for each new repository |
| [DEPS-01](process/specs/DEPS-01.md) | GitHub proposes newer versions of the outside code Atlas pins, a few a month, and merges none | Cole's yes of 30 December. The owner's yes for each merge |
| [TEAM-01](process/specs/TEAM-01.md) | A job names its project, test and details, an agent its model, and the Code Reviewer sees the files around a change | Cole's yes of 30 December. GATE-03. The owner's yes for each first real use |
| [TEAM-02](process/specs/TEAM-02.md) | A real AI's run, check and use read as real, and are counted apart from the pretend one's | TEAM-01. Before any agent runs unattended |
| [ADVISE-01](process/specs/ADVISE-01.md) | Agents and the owner ask two costly AIs a few saved questions a week, inside limits the owner sets | Cole's yes of 30 December. TEAM-01, CHAT-01. The owner's sign-in and yes before the first real question |
| [OWNER-01](process/specs/OWNER-01.md) | A Product Owner for Job Search keeps notes, says each day what to look at first, and proposes improvements that the owner approves | Cole's yes of 30 December. TEAM-01, ADVISE-01, JOB-12. The owner's yes to what it sends before the first real run |
| [PROOF-01](process/specs/PROOF-01.md) | A job passes only when its tests show that they ran to their end | TEAM-01, GATE-03. Before the loop starts a real AI |
| [TEAM-03](process/specs/TEAM-03.md) | On a computer its owner has set up, the loop gives small jobs on Atlas to the real Claude, inside the plan's limits. Everywhere else nothing real starts | Cole's words of 31 December, "full steam ahead". PROOF-01, FUEL-03. The owner's own sign-in and last yes at the computer |
| [LINE-01](process/specs/LINE-01.md) | When a job is sent back by its test or by the Code Reviewer, the next try is told why and sees what was made before | Cole's request of 30 December for connected agents. TEAM-01, AGENT-01 |
| [LINE-02](process/specs/LINE-02.md) | A large ticket gets a design first, and the owner can send a result back with a sentence that the next try is told | Cole's request of 30 December for connected agents. LINE-01, OWNER-01 |
| [SAFARI-01](process/specs/SAFARI-01.md) | Every section and app holds in Safari's engine at iPhone size, dark and light, and a check on each pull request keeps it so. It is not a real iPhone | The owner's look on the iPhone |
| [FRAME-01](process/specs/FRAME-01.md) | An open app has nearly the whole window, with Atlas one press away, and Atlas and each app have their own settings that lead to each other | ORBIT-01. Cole's request of 31 December. The owner's look at it in use |
| [SPEED-01](process/specs/SPEED-01.md) | Atlas opens and saves as quickly after years of use as in its first month: the page gets every open job and only the newest closed ones, and the rest at a press | The owner's agreement of 30 December |

## LOC-01 v1

29 Dec 2026. The owner's Usage view shows estimated contributions by model, falling back to provider or Unknown, kept separate from tokens and cost. Show additions, deletions performed, surviving lines, share and retention plus main growth. Count physical Python, JS, HTML, shell and PowerShell lines including tests, excluding Human Read-Me. First-parent changes use the merged branch tip credit. PRs 1 and 2 are imports. Rewrites and renames count as new work. No productivity ranking.

GitHub Actions produces a read-only summary on main. From a full checkout run `git fetch origin && python process/loc.py origin/main` before building Atlas to refresh its offline copy. Without a refresh the packaged baseline is #76. Check the displayed revision. Atlas never needs Git credentials or history.

## LOC-01 v2

30 December 2026. Refines v1. The owner sees total lines over real dates under Development, with the revision, its date and when it was counted, day totals by UTC date, taken from every merge, and the model table. The image build counts the checkout it is built from, so every update recounts it. Only the counts reach Atlas, which needs no Git history or credentials. History before the public copy is kept in process/loc-seed.json and joined at the import commit. The counting rules of v1 hold, except that imports are named from the kept history and that CSS files count since the page's style left its HTML file (REF-01). v1's sentence about running loc.py before building, and the packaged #76 baseline, no longer hold.

The first build stage installs Git into the same pinned Python image Atlas runs on, and is thrown away after counting. That asks one new address, Debian's package mirror, while building and only then. On the first build the desktop downloads about 35 MB, and Docker's build cache holds about 120 MB. `docker builder prune` gets that space back. It removes unused build cache only, that of other projects too, so the next build downloads again. Running it is the owner's step.

The chart never stops a build. When Git cannot be fetched from the mirror in time, or the copy has no full history, the build goes on. Under Development it then shows the recorded figures, with their revision and date, and says that this copy could not count its own history. The next build of a changed copy tries again. After a failed first try, each such build downloads Git again until the build cache is cleared. A mirror that never answers holds a build for four minutes at most. The build is handed only the files .dockerignore names, never a whole folder apart from Git's history, so atlas/.env and other private files stay out of it.

Check with process/test_loc.py, process/test_copies.py, atlas/test_ui.cjs, atlas/smoke_fuel.py and the image job at GitHub, which checks that the image holds a count of the commit it built.

## LOC-01 v3

31 December 2026. Refines v2. Requested by the owner on 31 December 2026: the chart follows commits at GitHub and does not wait for an update of Atlas.

**Outcome.** Within about ten minutes of a merge to main, Development shows the new count, when GitHub was last checked and which revision the running copy was built from.

- The pull request reader of DEV-02 does the work in its ten-minute run. It fetches main of colejalexander-rgb/atlas-public over https, without a key, into a bare copy beside its state file, and counts it with the installed process/loc.py. What it fetches is only read by Git. Nothing in it is run or checked out.
- It does this only while that project is on the owner's list in Atlas. Taking it off the list, or disabling the task, stops it.
- It sends numbers alone to POST /v1/usage/code with its sign-in that can only report. Atlas refuses them unless live readings are on, and checks their shape and size. Atlas still calls no outside service and holds no history.
- Atlas keeps the last count in memory only. Of that and the built count, the one whose revision is newer is shown. After a restart the built count shows until the next run.
- A fetch or count that fails leaves the pull request list as it is, adds its reason to the reader's log and leaves the last count with its time. After an hour without one the page says since when GitHub has not been checked.
- The first fetch is about 15 MB, later ones only what is new. It counts again only when main moved, which takes a few seconds of processor time.

Not included: a webhook, a token, a change to a workflow or to GitHub's settings, or a new scheduled task. To undo, revert the change. No data moves.

Check with linux/test_changes_reader.py, atlas/test_usage.py and atlas/test_ui.cjs.


## LOC-01 v4

31 December 2026. Adds to v3. Requested by the owner on 31 December 2026: see where the lines go, such as documentation, Atlas itself, each app and databases, and how that changed over time.

**Outcome.** Under the chart, Development lists each area with its share, its lines now and a small line of how it grew.

- The areas are Tests, Atlas core, Documentation, Job Search, Finance, Income experiments, Burble, GigCheck, and Tools and setup. A file is placed by its path alone, by the rule in process/loc.py. A test is Tests whatever it tests. A file the rule cannot place is shown as Not sorted yet, and process/test_loc.py fails while the repository holds one.
- The total above the chart still counts code only, as v2 says, and every area except Documentation adds up to it. Documentation is the lines of Markdown, leaving out the joined guide, which repeats its chapters. Shares are of code and documentation together, and the page says so.
- Settings and data files are not counted. The owner's records are not in the repository, so databases have no row of their own: the code that stores them counts with its area.
- The split is shown over the same time as the chart. For the time before the public copy, process/loc-seed.json keeps the areas of each step, counted once from the files of the private archive, with folders that have since been renamed counted where they are now. Only numbers are kept.
- A count without areas, such as the recorded figures or one from an older reader, shows the chart as before.

Check with process/test_loc.py, atlas/test_usage.py, atlas/test_ui.cjs and linux/test_changes_reader.py, and a look at the page at phone and desktop widths.

## AG5a local reports v1

29 Dec 2026. The owner can inspect a local ccusage session export or Harness ledger in Usage without uploading it. One preview replaces the last. Show token categories separately by assistant, preserve unknowns, handle legacy Codex cached input once and refuse invalid reports. Clearing removes the preview. Session names, paths, prompts and cost estimates stay out of the display. No ledger writes, credit to a task, change to a provider limit or automatic failover from file contents.

Check with atlas/test_ui.cjs and atlas/smoke_fuel.py. CREW-01 must also refuse an expired fallback reading and recover on a fresh primary reading. See [reuse decisions](process/reuse.md).

## CONTINUITY-01 v1

Owner direction, 29 December 2026, baseline 057d2127948a. Add to every existing goal. Atlas succeeds all owner-developed software and is the default home for new development and experiments. Preserve useful behavior, history and data. Modules may keep separate containers, releases and data owners. A launcher or status adapter alone leaves migration open.

1. **Census.** Given an active app, old copy, parked tool and third-party dependency, reconcile each owner project to a private entry with source, writers, workflows, dependencies, destination, evidence and next action. Identify aliases, prototypes and unpublished branches. Preserve licenses. Exclude third-party packages from ownership claims. Flag unknowns.
2. **Absorption.** Run identical synthetic inputs against original and replacement in isolation. Compare visible results, errors, access denial, retry behavior and saved state. Show deviations to the owner. Verify matching counts and one workflow after restore. Allow only one live writer.
3. **Retirement.** Demonstrate rollback including reconciliation of writes since cutover. Missing parity, review, owner approval, backup, restore or rollback blocks retirement. Verify the replacement before deprecating and archiving the old release with its history and recovery instructions. Deletion needs separate authorization.
4. **New work.** Start a trial in the experiments package with an owner, hypothesis, fixtures, zero default spend and a stop criterion. Prove a failed trial leaves production unchanged. Record results and reusable work. Promotion needs an owning module, tests, recovery plan and ordinary release gates.

## DESKTOP-01 v2

Owner direction, 29 and 30 December 2026. Atlas is hosted on the owner's Windows desktop with Docker Desktop, on the engine already in use there. No separate server is planned. Portability stays a principle: a restore must bring Atlas back on another Windows or Linux computer. Essential routines at home must still survive while the desktop is off, so they may not depend on Atlas. This replaces version 1, which kept a dedicated computer as an option.

1. **Discovery.** Given missing permissions, report unknown and preserve the current engine. Verify actual backend, storage, service owners, ports, resources and startup before changes.
2. **Coexistence.** Compare a baseline to isolated Atlas with synthetic data. Verify separate storage, loopback access, denial of unauthenticated actions, old service health and unchanged data. Rehearse rollback of Atlas alone.
3. **Recovery.** Restore from a separate copy without the source. Match counts and one workflow. Simulate a missing destination and verify a clear failure. Distinguish lock, sleep, reboot before sign-in and signed-in behavior. Demonstrate independent recovery and private phone access. With the desktop off, lights, TV and internet still work by hand.
4. **Gaming and portability.** Compare repeated matched gameplay with and without the new workload. Record frame times, memory pressure and baseline variation. Defer heavy jobs and resume once. Rehearse restoration on a clean alternate host without hard-coded desktop paths. Record missing checks as pending.
