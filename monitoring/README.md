# Atlas unified monitoring dashboard lab

*Last edited 30 December 2026.*

Open `dashboard.html` directly as a local file in a browser (no server, ports, scheduler, internet, or install needed). All readings and labels are synthetic. Select the example scenarios; light/dark theme is available. This is an isolated presentation prototype to merge into the actual unified portal after reviewing existing data contracts. It does **not** replace, configure, or duplicate any of the existing watches.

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

Use UTC ISO timestamps from the trusted local service. `last_attempt_at` describes the latest completed attempt (or the running attempt's start); `last_success_at` never advances on failure, pause or re-display. Producers must supply a legitimate observation ID per source, durable across restarts, and preserve old timestamps on replay. Clock drift, missing data and future timestamps must be made visible as unknown. `classify` checks record freshness (not the actual condition):
- **Healthy feed**: active, successful, fresh and consistent clock. Does **not** imply host up, grid normal, utility clear, weather warning absent, or backup recent.
- **Stale**: last successful observation exceeds its source-specific maximum age.
- **Error**: latest attempt failed. Prior result retained only as historical evidence.
- **Paused**: intentional scheduler or gaming pause; never publish a new all-clear.
- **Unknown**: missing/incompatible data or timing; unavailable is not zero.

Expected host payload metrics are percent CPU, memory and disk usage (0–100), Celsius sensor reading or null, and independently sourced backup metadata. No temperature sensor must appear as unavailable, not zero. Backup age is independent of host status, defaults to blocked if evidence missing, and restore verification is separate. Live deployment should attach backup scope, destination storage independence, restore test timestamp and method; an old last-success copy does not establish a successful restore.

Incident reducer is per **one source**: only fresh verified up/down observations begin/end an incident; planned/paused/unknown/error/stale observations preserve prior incident state. Old or duplicate observation IDs do not produce events. Persist the incident state, last-observed clock and dedupe keys server-side before using real alert delivery. This synthetic demo keeps events in memory only. For historical uptime, helper expects equal interval observations with explicit active + healthy freshness; planned and missing observations are excluded; always report eligible and total samples. Do not extrapolate a sparse sample as continuous uptime.

### Local cards are separate

- Regional grid payload `{complete:true,condition:"normal"|"advisory"|"emergency"}` describes regional conditions only, **not** electricity at the household.
- Utility payload `{complete:true,condition:"reported_outage"|"no_reported_outage"}` covers the named supplier and its stated scope only. Never substitute an assumed provider or claim address-level outage without verified service mapping. A utility feed can be healthy while outages are reported.
- County weather payload `{complete:true,alerts:[{id,title,effective_at,expires_at}]}`. In a later, explicitly approved existing producer integration, ensure your county plus relevant forecast zone queries both succeed and are current before saying no active alerts; dedupe stable matching warnings, expire by record time, reject conflicting duplicate IDs and malformed records. Do not mistake absence of a weather warning for safety or use this as the sole official alert path. No real provider requests implemented.

Existing reports use the same envelope with `kind:"report"` and `payload.summary`. Treat untrusted source strings as text; no executable instructions, HTML or raw private logs. Do not create new watches if an existing producer can supply an envelope. This is a UI contract, not a schema validator for hostile input; validate types/ranges and sanitize source access at the eventual server boundary. Keep one producer and durable scheduler ID per logical watch.

## In Atlas

atlas/monitor.py applies this contract on the server, using the server's clock, and Atlas's first screen shows the result. It covers hosts, services and backups. Grid, utility and weather cards stay in this prototype. Atlas adds `services`, `uptime_s` and `simulated` to the host payload, and uses its request ID as `observation_id`.

## Integration checklist (not done)

1. Identify the existing Docker watch producers and their actual state/timestamps. Do not recreate paused or archived ChatGPT watches. Normalize existing healthy/error/skipped/stale states to envelope; test adapter with synthetic fixtures before reading private live state.
2. Feed this card model into the unified mobile portal through one read-only authenticated endpoint. Keep approved single writer for incident ledger and reports, no raw Docker socket or action credentials in UI. Preserve current watchers/schedulers until the new presentation is reviewed.
3. Validate actual Windows sensors, backup coverage, restore and clock synchronization. Verify stale and planned status through independent controlled tests. Only then enable appropriate real alert routing and persist dedupe state.
4. Verify actual source coverage for the regional grid, utility and county weather; no source credentials or public admin ports. Use verified source links and explicit time of last success. Recheck alert revision/expiry and data age. The demo never treats a pause or failure as all-clear.
5. Check real mobile Safari accessibility and host restart after integration. Keep ability to revert UI without changing existing producers or scheduling.

## Test evidence

- Node v24: `node --test test.mjs` — 21/21 pass, including six scenarios and actual render path through a minimal mock DOM; whitespace and CSS rendering not verified.
- Offline Chromium smoke test prepared (`python browser_test.py`, optional local Playwright + usable Chromium), attempted but blocked: wrapper /usr/bin/chromium exists but underlying /usr/lib/chromium/chromium and bundled Playwright Chromium binary missing. No checks actually executed in browser; do not call this a visual pass. No downloads or network access attempted. Test dependency not required to open the standalone HTML.
- No real telemetry, external requests, live watches, account access, alert delivery, or ports. All synthetic observations use fixed example time. A fresh simulated reading does not establish live status.

Files: standalone HTML dashboard, dependency-free Node model/render test, optional offline browser test and this contract/runbook.

## Watching Atlas from a second machine

`watch.py` notices when the computer that runs Atlas is completely unreachable, which Atlas cannot report about itself. Atlas runs on the desktop, so `watch.py` has to run on another computer, every five minutes. A desktop that is off on purpose also counts as unreachable, unless it is planned:

    python watch.py --base https://name.tailnet.ts.net --state watch.json

It prints a line only when Atlas becomes unreachable (three checks in a row) or comes back (three in a row), and exits with code 1 while it is unreachable. It holds no credential and sends nothing. Pass `--planned-until` with a time and offset before a planned shutdown. Scheduling it and reading its output are not set up. It has been tested on Linux against a stand-in server only.

**Read this like a phone alert.** Which service needs attention, when was it last seen, and what can be checked safely? A missing reading is unknown. Compare the sample with a stale host before trusting a green summary. Keep the detailed numbers available for desktop diagnosis.
