# Notices when a listed service stops

*Last edited 31 December 2026.*

*State: installed. Waits for readings from the older apps, if any stay in use.*

## SERV-02 v1

29 December 2026. From Cole's first goal for Atlas, running the services Cole has built, and the item "Alert when a listed service stops" in [ROADMAP-STATUS.md](../../human/ROADMAP-STATUS.md). Cole asked for development to continue overnight. Owner acceptance is pending.

**Outcome.** A listed service that stops, is unhealthy or goes silent shows in the status box and the notices, the same way a host's problems do. One cause gives one line.

**Starting point.** Code: e7066fd. The Services section shows each state, but the status box can say that all is well while a listed service is stopped.

**Affected files.** atlas/services.py, atlas/monitor.py, atlas/alerts.py and a new atlas/test_service_alerts.py. The guides and status pages. No new table, setting or address.

**Exclusions.** Notices are still shown and never sent. No restart. No program that checks a real service. A host's own service lines stay as they are.

1. SALERT-1. A service reported as stopped or unhealthy is a problem in the status box at once and in one notice, with the reason if one was given. Repeating it tells nothing new. It is over once it has been seen running and ten minutes pass without another failure, told once, the rule hosts already have. One that was reported as unknown is unknown, not a problem, and is told after two minutes. Test: atlas/test_service_alerts.py.
2. SALERT-2. A service whose reading is older than five minutes is silent, which is unknown and is told after two minutes. Services silent at the same time share one line that names up to three and counts the rest. One that goes silent later is told too. Silence does not end an open problem and is not told as a recovery. A service that was never heard from raises nothing. Test: atlas/test_service_alerts.py.
3. SALERT-3. A service on a host that is silent, down or planned to be off raises nothing new, because the host's own line or plan covers it. That needs the service's "Runs on" to be the host's exact name, and a host that is only paused covers nothing. A problem already told stays, in the status box too, until the service is seen running. When the host is back, a service gets its two minutes to report. Test: atlas/test_service_alerts.py.
4. SALERT-4. Retiring a service or removing the samples ends its lines without calling it a recovery. A service and a host with the same name never share an alert, and one service's problem changes nothing for another. Test: atlas/test_service_alerts.py.

**Rollback target.** Revert the implementation commit. Open lines about services then disappear at the next check, because nothing reports them any more.
