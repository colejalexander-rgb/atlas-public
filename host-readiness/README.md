# Atlas host-readiness bridge — Roadmap v5 B/C/D

*Last edited 30 December 2026.*

**Status: offline preparation only.** No live machine, Docker, drive, network, credentials, or home devices were accessed. The collector is Windows PowerShell 5.1-compatible by design; real Windows execution still needs verification. It does not install anything, start/stop services, write to applications, change BIOS, connect to a remote computer, or authorize a future action.

## 1. Collect the baseline on a trusted machine

Use the Atlas checkout from HOME.md, outside active repositories. Open **Windows PowerShell** (not required to be elevated). Start with the read-only metadata path:

```powershell
Set-Location -LiteralPath 'C:\Atlas-check\host-readiness'
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\Collect-AtlasHostReadiness.ps1 -Role Desktop
```

Use the existing local backup directory explicitly, not an assumed path:

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\Collect-AtlasHostReadiness.ps1 -Role Desktop -BackupRoot 'D:\VerifiedBackupFolder'
```

Substitute an actual directory. Name your actual project folders with `-ProjectRoot`. For example:

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\Collect-AtlasHostReadiness.ps1 -Role Desktop -ProjectRoot 'C:\Atlas'
```

For another Windows computer use `-Role Other`. On Linux use linux/readiness.sh instead.

Windows blocks scripts by default, so each command allows this one run only. If it is still blocked, inspect the file first. Follow your own existing policy; do not lower machine-wide policy. Do not run an elevated shell just to suppress partial results. An access-denied check is unknown, not a pass.

After you have verified the local Docker Desktop context and trusted the local Git repositories, opt in:

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\Collect-AtlasHostReadiness.ps1 -Role Desktop -IncludeCli
```

This opt-in invokes only Git HEAD/branch/status with optional locks disabled, and Docker context show/inspect plus container ps/selected inspect metadata. It refuses Docker environment context overrides and non-local or unrecognized named pipes. It refuses linked Git worktree markers and environment overrides. Docker's exact local pipe name may differ; a refusal is a blocker, not a reason to force a different context. Do not run this in a hostile/untrusted project checkout or with a modified PATH. If a local CLI hangs, abort with Ctrl+C and retry **without** `-IncludeCli`.

The output is JSON, not a configuration or executable command plan. Optionally redirect it to a new file you control, outside the live roots. The collector itself writes no report to disk.

Review the JSON privately before sharing it with any assistant. It excludes raw Git status paths, repository remotes, environment variables, container arguments, mount sources, task action command lines, IP configuration, host names and serials. It still contains sensitive local architecture (paths, branch and image names, port mappings, storage and service status), so do not publish. It does **not** extract secrets from files. Prefer a redacted summary for shared memory.

## 2. Interpret the readings

- Known roots and app names are discovery leads, not complete inventory. The collector checks the listed roots and known direct child names, not the entire disk or arbitrary symlinks/junctions. Add other confirmed local roots explicitly.
- Compose file presence is not proof that its services are deployed. Running and stopped containers reported by the local daemon provide Compose project/service labels, published bindings, runtime health, restart policy and mount count only. An omitted health check is unknown. A published 0.0.0.0 binding is visible but does not prove Internet exposure; inspect firewall and Tailscale privately. Review actual Compose dependencies, volume destinations, one-writer ownership, repository and version mapping manually without exporting .env or data.
- Git count is an approximate count of dirty porcelain entries, not proof that a clean worktree contains no uncommitted submodule changes or ignored files. No code is copied, replaced, or committed.
- Volume health, disk read-only/offline, and bus are preliminary diagnostics. Win32/Storage reports are not proof of NVMe SMART health or a passed readback. An unknown, unhealthy or read-only disk blocks migration. No format, CHKDSK repair, self-test or write/readback is run automatically.
- Backup metadata is non-recursive and does not establish correctness, encryption, completeness, independent storage or restorability. An empty/unreadable path is unknown. Confirm application-consistent exports, restore proof and external copy separately.
- Battery readings are not evidence of health/remaining runtime; verify battery condition, correct AC adapter and safe cooling physically. Dedicated VRAM needs a trustworthy separate readout, not WMI's AdapterRAM field.
- Remote-control service presence is not proof of authentication, reachability or pre-login startup.

## 3. Owner-assisted readiness and acceptance matrix

Record an evidence file or screenshot **privately**, date, observed result and each unresolved blocker. Do not put recovery keys, access tokens, account emails or raw logs into the shared project notes.

| Gate | What counts as passing | If blocked or failed |
|---|---|---|
| **C1/C2 baseline** | Confirm actual app roots, live container labels/ports, repository HEAD and dirty state, intended active/prototype/parked status, data location, restart/health ownership. Review original controller only as inventory; do not reuse it. | Stop modifying that app. Preserve source and data; reconcile missing paths. |
| **C3 storage health** | For each disk in doubt, match partition to physical hardware; inspect NVMe SMART/reliability and existing scan results. Only after a separate owner-reviewed decision, use a disposable scratch file and compare read-back hash. | Read-only, unhealthy or uncertain disk: avoid new persistent data on it. No automatic repair, repartition or erase. |
| **C4 backups** | Separately capture source, configuration (private secrets protected), and consistent data exports. Verify an off-device copy and dated manifest. Record recovery-point age; target <24h. | Leave existing original and backup untouched; don't cut over. |
| **C5 isolated restore** | On another port/path with outbound integrations disabled and sample data first, verify counts, representative workflow, expected version, duration and rollback. Repeat per stateful app before migration. | No live migration; diagnose in disposable copy, then retest. |
| **D1 and D2/D3 another host, only if ever needed** | Supported OS, enough RAM, healthy SSD, wired network, private access and a second administrative path. Old files saved first. Rehearse a restore there before relying on it. | Do not touch the current working host. No purchase or OS install until owner decides. |
| **D4 phased cutover** | Stateless page → monitor/portal → one stateful app each. Stop old writer, save source/config/data, verify isolated restore, switch endpoint, verify records and turn on exactly one writer/scheduler. | Stop new writes, preserve their records, reconcile into prior source, switch endpoint back and restart only old writer. Never blindly restore over either copy. |
| **D5 48h observation** | Desktop in normal use, games included; portal survives a restart, workload, memory/disk/temperature and scheduled tasks; privately reachable on iPhone cellular while the desktop is on. | Mark reliability pending and leave rollback available. Restore earlier endpoint if needed. |
| **B1/B2 desktop** | Record board/firmware/adapter and original BIOS settings; recovery-key access privately confirmed. Chrome Remote Desktop and Tailscale reconnect after restart before Windows login. Owner has independent local recovery. | Do not disable Windows authentication or encryption. Treat preboot PIN as blocker; assess separate recovery path. |
| **B3/B4 independent power** | Owner verifies plug/PSU inrush compatibility and keeps modem and router independently powered. BIOS AC recovery changed only after original settings recorded and local rollback available. With Windows shut down and independently confirmed powered off, test off/wait/on twice. | No automatic power cuts. Restore original BIOS setting and bypass plug if test fails. A heartbeat or watts alone cannot prove shutdown. |
| **B5 graceful restart** | Owner initiates graceful OS restart, reconnects, records boot time. Test Wi-Fi loss against simulated controller; unknown state blocks power cycling; emergency action owner-only. | Never escalate automatically from lost Wi-Fi, sleep or stale readings. Keep separate access path. |

For backup restoration and migration, retain independent rollback source until the verified 48-hour observation finishes; record target paths and live writer before each app move. If new records were created at the target, reconcile before rollback. Do not automate a destructive restore.

## 4. Remaining inputs for Cole

1. Actual Windows drive roots and backup location.
2. Read-only JSON (review/redact first) or access to the live desktop. Confirm disk health and backup evidence independently.
3. For physical recovery, manual confirmation of preboot authentication and board AC recovery behavior. Never transmit a recovery key.
4. Actual scoped restore per app, one writer per service, and an independent off-PC copy.
5. 48-hour observation and iPhone cellular test after live stack migration, plus the independent desktop boot/restart test. No new hardware spending approved.

## Verification status in this archive

See [VALIDATION.md](VALIDATION.md). The script has been parsed and run with PowerShell 7 on Linux against a pretend desktop only. No Windows, Docker daemon, hardware, Git checkout or actual backup has been exercised here. A report of unknown checks must not be treated as successful live verification.

**Use the result to choose the next safe step.** Distinguish an absent tool from a check that could not run. Keep inventory output private. Share only the failed check, a sanitized reason and the next action. Follow [HOME](../HOME.md) for sequencing.
