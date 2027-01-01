> **Historical.** This records the Relay 03 and 04 snapshots, before the work was joined into Atlas. Test counts, limits and next steps below describe those snapshots. Current instructions are in [README.md](../../atlas/README.md), [SPEC.md](../../SPEC.md) and [HOST.md](../../HOST.md).

# Relay 03 portable handoff — December 27, 2026

*Last edited 31 December 2026.*

Source: Relay-02.zip (unchanged), working plan v5. Successor sandbox, not a live deployment.
 
## Verified
- Existing four tests still pass. Five additional end-to-end FastAPI/SQLite tests pass: authenticated task creation and failed/pass retry + owner acceptance, per-identity replay and conflicting request rejection, scoped revocation and hashed token storage, stale memory edit rejection, simulated home-state safety, and isolated restore comparison.
- Browser entry point remains / with existing dark/light sample UI; a new expandable authenticated workspace exercises the new task/attempt/home endpoints. API tests use FastAPI TestClient.
- python -m unittest -v (9/9 passed). Existing archive baseline separately 4/4.
- Python 3.12, FastAPI 0.141.1, Uvicorn 0.52.1 in this workspace; Docker not installed.
- SQLite backup utility uses database backup API, integrity check, counts and SHA-256; refuses existing destination. Restore test reads a copy via app, not a live replacement.

## Start / test
1. Create isolated virtual environment; install requirements.
2. Run python -m unittest -v.
3. Optionally set RELAY_OWNER_TOKEN to a unique random 32+ character value locally (do not place in shared notes or Git). Linux example: export RELAY_OWNER_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"; preserve privately if needed for login.
4. python -m uvicorn app:app --host 127.0.0.1 --port 8876, open http://127.0.0.1:8876. Expand Authenticated sandbox workspace and enter that token. Token is retained only in memory until disconnect or reload. Legacy UI continues original unauthenticated synthetic sample. Do not expose the service, credentials or database to any network.
5. For Compose, pass local env value only, docker compose up --build -d; not verified here.
6. Use python recovery.py relay.db recovery/test-copy.db for a new test copy (stop before substituting any live file).
 
## Boundaries / remaining
- A: GitHub cross-client verification separate; existing handoff.py stages manual notes; authenticated project revisions preserve prior accepted snapshots, no auto-merge.
- AG/E/F: task ledger simulated, no real worker, leases, external Git worktree, provider calls, billing integration, or external action. Usage records simulated metadata and $0 paid demo spend, not actual subscriptions. Owner acceptance and scopes are enforced, token issuance one-time and revocation immediate. No TLS or production security review; owner env and legacy demo loopback-only.
- B/V: simulated state and safe gates only. Cycle always rejected, unknown never treated as off, restart requires owner and running observation. No device reachability, Wi-Fi failover, auth/phone/voice testing, verified plug metering or actual restart.
- C/D/G: current hardware, existing repos, app data, Docker and local migrations need live baseline. No modification or deletion of source archive, live devices, services or user accounts. Local restore is not off-device disaster recovery. Verify actual app-specific restore before cutover.
- Next: test mobile layout and Docker on available hardware; integrate one isolated Job Search workflow and record actual test evidence; implement durable worker lease/expiry with scoped sandbox worker; validate independent backup and restore; connect real providers/devices only after owner authorization and verified safety.

## Browser smoke test
JavaScript syntax checked with Node. Included optional smoke_browser.py (requires Playwright and a real local Chromium executable). Attempted a 390px mobile viewport run; the installed Chromium wrapper pointed to missing /usr/lib/chromium/chromium, so browser interaction is BLOCKED, not passed. No installation or settings change attempted. On a host with browser prerequisites, run python smoke_browser.py.
Real Uvicorn loopback HTTP smoke passed: served /, authenticated health/task creation, scripted pass, acceptance, and overview via HTTP.

# Relay 04 — durable scripted worker and synthetic project adapter
Supersedes Relay 03 only for the portable sandbox. Previous ZIPs and live apps/data untouched.

- Added atomic SQLite singleton active-worker leases, replaced by one per job and worker in POOL-01 (separate worker identity, task revision and lease ID fencing, expiry, heartbeat and owner-only sweep). Every lease reserves an attempt row. Expired/revoked leases recover as interrupted; old holders cannot finish or extend them. Successful scripted attempts require separate owner acceptance. Scope denies worker access to home controls and broad overview unless separately granted. Authenticated worker status is private; other workers see occupancy, not another worker's lease details.
- Fixed project adapter API supports job-followup and job-search; the latter embeds the standalone overnight JobSearch-Portable-01 tracker and its synthetic fixtures, tests duplicate application recording and one due follow-up. Source is copied unchanged; actual Job Search database and code are untouched. First attempt intentionally exercises a rejected duplicate/new request ID; retry uses exact request replay. No real applications, scraping, external accounts or model calls.
- 15/15 tests pass (previous 9 preserved, plus 6 new). Real Uvicorn HTTP/CLI smoke passed with successful worker failure, persisted lease across process restart, expiry sweep, fenced recovery, scripted pass and owner acceptance (3 attempts, 1 accepted). JavaScript syntax checked; updated authenticated portal displays lease status and recovery button. Physical iPhone and browser run unverified; original Chromium blocker persists. Docker remains unverified.
- No additional spend, purchases, paid fallback, credentials bundled, or live provider/device calls.
- Start using previous instructions, then run python -m unittest -v and python smoke_worker.py. Both tests use disposable SQLite files. Smoke requires available loopback networking and starts/stops only its own Uvicorn process.
- Manual isolated trial, on loopback only. There is no /docs page, so send the requests with curl as shown in HOST.md section 3. Owner creates a synthetic task via POST /v1/tasks (new request ID and task ID; revision 1), then issues a distinct worker identity with only worker scope via POST /v1/identities. Store returned token privately in RELAY_WORKER_TOKEN; then run python worker.py TASK_ID 1 --adapter job-search. First failed attempt moves revision to 3; retry with revision 3 moves to review at revision 5. Owner accepts with POST /v1/tasks/TASK_ID/accept using revision 5. Do not publish or expose the service. For a crashed worker, owner can sweep expired/revoked leases and use current revision from authenticated overview. A replay reports original result, not current lease state. No automatic background polling or provider worker exists; operations are performed only by explicit command. Clock-change behavior and real side effect fencing need further engineering before live use.
- Next: production auth/TLS, periodic expired-lease recovery, policy independent of the model, end-to-end real app-specific restore, safe cancellation and durable request IDs in client retries, actual Git/provider workers only after permissions/billing validation. Verify at home with Docker and iPhone; leave all live data untouched until baseline.
