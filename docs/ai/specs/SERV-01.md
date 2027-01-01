# Services list and history

*Last edited 31 December 2026.*

*State: installed.*

## SERV-01 v1

Replaced by version 2 below before release.

28 December 2026. From Cole's first goal for Atlas: run the services Cole has built and keep their usage and history. Cole approved starting it on sample data in the project thread. The figures kept and the year of history are proposals. Owner acceptance is pending.

**Outcome.** Atlas has a list of Cole's services. For each one it says whether it is running now, how much it was used and what happened to it before.

**Starting point.** Code: 6a51d65. Atlas keeps only the latest state of a service, as one line in a host's reading, and has no list, address or history for it.

**How a service plugs in.** Each one is a separate entry with a name, an address and an optional host. Something outside Atlas sends its readings, one service at a time, with a credential that can only report. Atlas never calls, starts or stops a service, so a broken one cannot hold up Atlas or another service.

**Affected files.** New atlas/services.py and atlas/test_services.py. Changed: atlas/app.py, atlas/recovery.py, atlas/index.html, their tests and browser checks, and the guides.

**Exclusions.** No real service, program that checks one, restart button, alert or phone message. The host card, alerts and Apps section stay as they are. The look of the page is being chosen separately, so this one is plain.

1. SERV-1. The owner adds, changes and retires a service. An ID cannot be used twice, a change needs the current revision, and an address must be http or https without a sign-in in it. Retiring hides a service and refuses its readings but keeps its history, and it can be brought back. Other identities can read the list only with the read scope. Test: atlas/test_services.py.
2. SERV-2. A reading counts once. Repeating it changes nothing, an older one is refused, and only the reporter that started a service may continue it. Totals of times opened and errors are running totals: 100, 104, then 3 after a restart adds 4 and then 3. The first total adds nothing. A figure that was not sent stays unknown and never becomes zero. Test: atlas/test_services.py.
3. SERV-3. A reading older than five minutes shows the service as unknown. Time up is the share of checks that found it running. Hours without a check are counted apart and never as up, and one failed check in 5,000 does not read 100%. Days and changes of state are kept for a year within a fixed limit. Test: atlas/test_services.py.
4. SERV-4. One bad or silent service changes nothing for the others. A sample service and a real one never share a history, and real readings are refused until ATLAS_LIVE_STATUS=on. A restored copy keeps the history and forgets the current state. Tests: atlas/test_services.py and atlas/test_recovery_tables.py.
5. SERV-5. A Services section shows each service with its state, last seven days, address and history, on sample data that one button adds and another removes. If the list cannot be loaded, the section says so and the rest of the page works. It fits at four widths in both themes. Tests: atlas/test_page.py, atlas/smoke_services.py and atlas/smoke_layout.py.

**Rollback target.** Revert the implementation commits. The new tables stay unused in the database, and nothing else reads them.

## SERV-01 v2

28 December 2026. Version 1 with criterion 6 added, for the look Cole approved that evening: one list of everything that runs, each line with its last 24 hours. The code for version 1 was already written, and nothing was published. From Cole's first goal for Atlas: run the services Cole has built and keep their usage and history. Cole approved starting it on sample data in the project thread. The figures kept and the year of history are proposals. Owner acceptance is pending.

**Outcome.** Atlas has a list of Cole's services. For each one it says whether it is running now, how much it was used and what happened to it before.

**Starting point.** Code: 6a51d65. Atlas keeps only the latest state of a service, as one line in a host's reading, and has no list, address or history for it.

**How a service plugs in.** Each one is a separate entry with a name, an address and an optional host. Something outside Atlas sends its readings, one service at a time, with a credential that can only report. Atlas never calls, starts or stops a service, so a broken one cannot hold up Atlas or another service.

**Affected files.** New atlas/services.py and atlas/test_services.py. Changed: atlas/app.py, atlas/recovery.py, atlas/index.html, their tests and browser checks, and the guides.

**Exclusions.** No real service, program that checks one, restart button, alert or phone message. The host card, alerts and Apps section stay as they are. The look of the page is being chosen separately, so this one is plain.

1. SERV-1. The owner adds, changes and retires a service. An ID cannot be used twice, a change needs the current revision, and an address must be http or https without a sign-in in it. Retiring hides a service and refuses its readings but keeps its history, and it can be brought back. Other identities can read the list only with the read scope. Test: atlas/test_services.py.
2. SERV-2. A reading counts once. Repeating it changes nothing, an older one is refused, and only the reporter that started a service may continue it. Totals of times opened and errors are running totals: 100, 104, then 3 after a restart adds 4 and then 3. The first total adds nothing. A figure that was not sent stays unknown and never becomes zero. Test: atlas/test_services.py.
3. SERV-3. A reading older than five minutes shows the service as unknown. Time up is the share of checks that found it running. Hours without a check are counted apart and never as up, and one failed check in 5,000 does not read 100%. Days and changes of state are kept for a year within a fixed limit. Test: atlas/test_services.py.
4. SERV-4. One bad or silent service changes nothing for the others. A sample service and a real one never share a history, and real readings are refused until ATLAS_LIVE_STATUS=on. A restored copy keeps the history and forgets the current state. Tests: atlas/test_services.py and atlas/test_recovery_tables.py.
5. SERV-5. A Services section shows each service with its state, last seven days, address and history, on sample data that one button adds and another removes. If the list cannot be loaded, the section says so and the rest of the page works. It fits at four widths in both themes. Tests: atlas/test_page.py, atlas/smoke_services.py and atlas/smoke_layout.py.
6. SERV-6. Each service has a group, one of Apps, House, Agents and Experiments, the time its state began, and the reason a reporter gave if it is not running. The last 24 hours come as 48 half-hours that tell four things apart: no reading, down, up and used, up and not used. A half-hour with one failed check is down. When use was not measured it is unknown, not zero. Test: atlas/test_services.py.

**Rollback target.** Revert the implementation commits. The new tables stay unused in the database, and nothing else reads them.
