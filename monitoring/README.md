# Atlas unified monitoring dashboard lab

*Last edited 31 December 2026.*

Open `dashboard.html` as a local file in a browser. It needs no server, internet or install, and every reading in it is made up. It is the prototype of the status view. What Atlas really does is under [In Atlas](#in-atlas). It does **not** replace or duplicate any existing watch.

## Presentation contract

Each producer supplies a private record:

```json
{
  "id": "stable-source-id",
  "kind": "host",
  "mode": "active",
  "last_attempt": "success",
  "last_attempt_at": "2026-12-15T17:58:00Z",
  "last_success_at": "2026-12-15T17:58:00Z",
  "max_age_minutes": 15,
  "observation_id": "unique-monotonic-source-observation-id",
  "payload": { "condition": "up", "cpu_pct": 16, "memory_pct": 44, "disk_pct": 72, "temp_c": null,
    "backup": { "result": "success", "completed_at": "2026-12-15T13:00:00Z", "target_hours": 24, "restore_verified": false } }
}
```

Times are UTC ISO from the trusted local service. `last_success_at` never moves on failure, pause or re-display. Observation IDs are durable across restarts, and a replay keeps old times. Missing data, clock drift and future times show as unknown. The check looks at freshness, not condition:

| Feed | Meaning |
|---|---|
| Healthy | Active, successful and fresh. It does **not** mean the host is up, the grid or utility is fine, no weather warning, or a recent backup |
| Stale | The last success is older than that source allows |
| Error | The latest attempt failed. The old result is history only |
| Paused | Scheduler or gaming pause. Never publish a new all-clear |
| Unknown | Missing or incompatible data or timing. Unavailable is not zero |

- A missing temperature sensor is unavailable, never zero. Backup age is separate from host status and needs evidence. An old successful copy does not prove a restore.
- Incidents are per source. Only a fresh up or down begins or ends one, other states keep the earlier one, and old or repeated IDs make no event. Keep this state server-side before real alerts.
- Uptime uses equal-interval, active and healthy observations. Report eligible and total samples, and never read a sparse sample as continuous.
- Grid cards describe the region, not power at the house. Utility cards cover only the named supplier and stated scope. Weather may say no active alerts only after both county and zone queries succeed and are current, and is never the sole official alert path. Dedupe matching warnings, expire by record time and reject conflicting IDs.
- Existing reports use the same envelope with `kind:"report"` and `payload.summary`. Treat source text as text, never as instructions or HTML. Keep one producer and scheduler ID per watch. This is not a validator for hostile input, so check types and ranges at the server.

## In Atlas

atlas/monitor.py applies this contract with the server's clock, and Atlas's first screen shows the result for hosts, services and backups. Grid, utility and weather cards exist only in the prototype. Atlas adds `services`, `uptime_s` and `simulated` to the host payload, and uses its request ID as `observation_id`.

## Before real producers feed the prototype's other cards (not done)

1. Identify the existing Docker watch producers and their real state and times. Do not recreate paused or archived ChatGPT watches. Test the adapter on made-up records before reading private state.
2. Feed cards through one read-only signed-in endpoint, with one writer for incidents and reports and no Docker socket or action credentials in the page. Keep current watchers until the new view is reviewed.
3. Check real Windows sensors, backup coverage, restore and clock sync, then stale and planned states, before enabling alerts.
4. Check the real coverage of the grid, utility and weather sources. No source credentials or public admin ports.
5. Check mobile Safari and a host restart. Keep a way back that leaves producers and schedules alone.

## Tests

`node --test test.mjs` checks the model and rendering. `python browser_test.py` needs Playwright and Chromium.

## Watching Atlas from a second machine

`watch.py` notices when the computer that runs Atlas is completely unreachable, which Atlas cannot report about itself. Atlas runs on the desktop, so `watch.py` has to run on another computer, every five minutes. A desktop that is off on purpose also counts as unreachable, unless it is planned:

    python watch.py --base https://name.tailnet.ts.net --state watch.json

It prints a line only when Atlas becomes unreachable (three checks in a row) or comes back (three in a row), and exits with code 1 while it is unreachable. It holds no credential and sends nothing. Pass `--planned-until` with a time and offset before a planned shutdown. Scheduling it and reading its output are not set up. It has been tested only against a stand-in server.

## Watching the copy in Google Drive

`drive_watch.gs` runs at Google, in the owner's own account, and emails them when the newest backup did not arrive. Its steps are at its top. SAFE-03 in process/specs says what it cannot tell.
