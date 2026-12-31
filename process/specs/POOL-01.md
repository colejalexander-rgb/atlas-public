# POOL-01 v1 · Concurrent workers on a shared desktop

*Last edited 31 December 2026.*

*State: practice. Waits for a real gaming sensor and measurements on the desktop.*

## POOL-01 v1

**Execution plan for Claude.** Baseline `057d2127948a25dbba08c76765afc9b55fdbc531484ae59c2480f526f60314ba`, brief revision 8. The owner wants multiple workers running at once, independently or connected. Bring AG6 parallel development forward. Preserve AGENT-01's single-worker fixtures for compatibility, the sequential income experiment, and demand and hardware checks before live scaling.

### Demonstration

Run A and B in parallel to prepare two sections of a report. Run D, an unrelated import preview, alongside them. C combines the approved sections. Fail A once. B's result survives, D finishes and only C waits for A's retry. Launch a game during the retry. Heavy work yields while the portal and light tasks continue. Show the reason for each wait and resume safely.

### Architecture

- Keep Atlas as the private portal, API and only writer to its SQLite database. Reuse tasks, attempts, leases, reviews and usage. A lease gives one worker temporary ownership of a task. Keep transactions short and execute programs outside them. No new broker or shared database file across hosts.
- Each worker is a separately authenticated process. It can operate alone or join a workflow. Coordinate through durable dependencies and scoped, versioned results in Atlas. No peer credentials or requirement that peers remain online. Separate worktrees, scratch space and output ownership per attempt. Serialize conflicting writes. Keep providers configurable and reviewers independent.
- Independent tasks require no peers. A disconnected worker can finish reversible local computation within its last valid lease. Checkpoint privately and stop on expiry. Reconcile before submitting on reconnect. No new shared claims offline, stale commits or blind repetition of uncertain external effects. A separate offline scheduler is outside v1.
- Keep portable services and separate persistent volumes in Compose. Preserve app-level data ownership, private HTTPS and an independent recovery path. Windows game detection and host controls stay outside Atlas. No Docker socket in the portal. A future host should use the same API. Household essentials must survive desktop downtime.

### Delivery order

**Start P1 now with disposable fixtures.** Use one focused PR per change. Split schema, API and page work when needed and keep intermediate versions compatible. Desktop preparation can proceed separately under the applicable approvals. P1–P4 simulations do not depend on hardware.

| Phase | Deliverable | Checks |
|---|---|---|
| P1 · Independent workers | Reproduce the second claim rejection. Launch two real worker processes against a temporary Atlas. Use a barrier to prove both are active before either finishes. | W1–W4 |
| P2 · Connected workers | Extend `task_needs` and `may_start` in `atlas/limits.py` with workflow identity and immutable result references. Demonstrate A, B, C and D above. | W5–W6 |
| P3 · Manual Gaming mode | Extend heavy pause to admission and safe draining. Show active workers, dependencies, held counts and reasons on the existing page following [DESIGN](../../DESIGN.md). | G1–G3 |
| P4 · Automatic protection | Replay synthetic start, exit, relaunch and sensor loss. Trial opt-in Windows detection only if manual testing shows value. Keep process names local. | G2–G4 |
| P5 · Desktop trial | Follow [HOME](../../HOME.md) and the gates below. Compare single and concurrent execution before choosing limits. | D1–D3 |
| P6 · Adoption | Migrate one approved app at a time after recovery and performance pass. Trial local AI last under AG5 and [activation](../../atlas/ACTIVATION.md). | D3 and app-specific parity, replay and rollback |

### P1 implementation notes

Start in [worker_api.py](../../atlas/worker_api.py). The partial unique index `only_one_worker`, claim rejection and single-row `active(c)` assume one global lease. Audit all callers including cancellation in `limits.py`, stop in `controls.py`, reclamation, status responses and consumers. Preserve the historical schema in `old_database.py`.

1. Migrate a disposable legacy database transactionally and idempotently. Validate rows first. Replace global uniqueness with one active lease per task and one per worker identity for v1. Preserve history and in-flight claims. Support capacity one for comparison and rollback.
2. Check readiness, revision, authorization, stop, capacity, conflicting targets and quotas in the claim transaction. Reserve shared allowances atomically. Release reservations once on every terminal path. Preserve retry limits and accounting.
3. Fence heartbeat and finish by lease ID, authenticated worker, revision and expiry. Sweep every expired or revoked lease individually. Cancel by task. Global stop interrupts all and cancels approvals. Return an authenticated list with a safe transition for existing clients. Never silently display an arbitrary first worker.

1. W1. Two processes finish distinct overlapping tasks in reverse order with correct results. Race two claims for one task and observe one winner. With three slots full the fourth waits without spending an attempt. At capacity one verify serialization.
2. W2. While A and B run, deny cross-worker heartbeat and finish. Revoke A and reclaim it while B continues. Repeat with cancellation, timeout and killed process. Sweep multiple expired leases. Reject late completion after reassignment.
3. W3. Race the last shared allowance and a conflicting output target. Only one wins each race. Replay a lost finish response with the same request ID and count one result and one charge. Stop all from a stale page, restart and deny claims until authorized resume.
4. W4. Upgrade twice with an active legacy lease. Restart mid-run and restore a snapshot separately. Verify counts, history, isolation, restored identity rules and stale claim rejection. Disconnect across expiry and reconnect without duplicate effects.
5. W5. B finishes first. C remains blocked until A and B both reach `accepted`. Race two schedulers and allow one C claim. Rebuild dependencies after restart. Reject cycles, missing inputs and unauthorized result reads.
6. W6. Fail A, retain B's accepted output and finish D. Retry only A. Invalidate downstream inputs when upstream revisions change. Reject old results. Show the blocker and recover without repeating B or D.

### Resource policy

Start the synthetic pool with three slots, one reserved for light work and up to two heavy tasks together. These are fixture values. Budget CPU, memory, GPU memory and disk activity per host. Classify on the server. Hold unknown workloads until classified. Keep the portal outside worker capacity.

- **Normal** admits concurrent work within measured budgets. Skip blocked jobs fairly.
- **Gaming** admits light tasks only. Drain heavy tasks at safe boundaries. Defer builds, indexing, transcodes and large backups. Unload Atlas models.
- **Idle** increases throughput gradually within limits and checks backup deadlines.
- **Maintenance** holds ordinary jobs and admits explicitly authorized maintenance subject to gaming limits. Owner stop overrides every mode.

7. G1. Start two heavy fixtures and enable Gaming. A light task starts while new heavy claims wait. Show draining until durable checkpoints and confirmed resource release. Report uninterruptible jobs honestly. Never kill unrelated processes.
8. G2. Simulate model unload. Missing telemetry shows unknown. Failed release blocks new GPU work. Manual hold survives restart and game exit. Automation cannot undo stop, maintenance, quota holds or revocation.
9. G3. Test stale pages, denied controls, duplicate toggles and a crash between checkpoint and acknowledgment. Verify one committed effect on resume. Deduplicate missed schedules by deadline and occurrence. Flag overdue backups.
10. G4. Simulate exit and relaunch at minute four. Reset the timer. After five uninterrupted minutes of confirmed quiet resume one eligible job at a time until capacity is reached. Stale sensors prevent automatic expansion. Show manual fallback.

### Desktop gates and rollback

At baseline [#99](https://github.com/colejalexander-rgb/Atlas/pull/99) and [#100](https://github.com/colejalexander-rgb/Atlas/pull/100) were proposals. Recheck their dispositions and resolve conflicting guidance with the reviewed brief before live work.

11. D1. **Recovery.** Inventory existing writers, services, ports, volumes, Docker backend and backups read-only. Keep host evidence private. Before live changes obtain approval and prove an isolated application-consistent restore from an independent encrypted backup with separately recovered credentials. Compare hashes, counts and a workflow. Simulate destination failure and preserve the last success. Never reset Docker or run the laptop installer on Windows.

12. D2. **Rehearsal.** Use a unique Compose project, fresh volume, loopback port, synthetic data and no live mounts or providers. Verify effective limits starting with 0.5 CPU and 384 MiB for Atlas alone. Measure total host overhead separately. When authorized test private phone access, denial, revocation, lock, sleep, wake, restart and pre-login availability individually. Stop only the rehearsal on failure.

13. D3. **Gaming trial.** Keep existing services, scene, settings, warm-up and capture duration constant. Rotate conditions across at least three matched runs each. Compare A baseline without new Atlas services, B core idle, C Gaming with a heavy queue and light traffic, D representative work with one worker and E the same work concurrently. Only test deliberately competing loads in an approved window.

Record average FPS, 1% low FPS, p99 frame time, stutters, portal p95 latency, CPU, RAM, GPU, VRAM, disk activity, queue delay, throughput and retries per run. Compare paired percentage changes against A, report medians and baseline variation. Repeat noisy results. For B and C target under 2% average FPS loss, under 5% loss in 1% lows, under 5% p99 frame-time increase, no new repeatable stutter and zero lost or duplicate effects. Compare D and E for throughput and contention.

Provisional Gaming targets are under 2% average host CPU attributable to Atlas, under 1 GiB core memory, under 3 GiB total incremental memory, zero AI compute or model VRAM for Atlas and portal p95 below 500 ms. Normal idle targets are under 5% CPU, 2 GiB core, 5 GiB total and 300 ms. Record sampling windows and separate phone network delay. These are trial targets. Observe 48 hours of normal use, backups and resume behavior before expanding.

On regression hold new heavy work, drain safely, return to proven capacity and disable new automation. Before reverting a schema reconcile post-snapshot writes and preserve recovery copies. Never restart an old writer against incompatible data. Keep migration blocked until discrepancies are resolved.

### Delivery evidence

Follow [DEVELOPMENT](../../DEVELOPMENT.md) and [MEMORY](../MEMORY.md) per milestone. Record reuse, tested SHA, criterion IDs, expected and actual results, environment, skips, independent review and next action. Run `python verify.py` and browser checks for portal changes and before merge. Run the decision check before acceptance or release. Separate simulation from live results. This plan grants no permission for live changes, publication, security changes, spending or provider activation.
