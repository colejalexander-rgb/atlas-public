# Atlas home, voice and media pilot

*Last edited 31 December 2026.*

**28 December 2026 • Offline prototype • Added spending $0**

This package covers tracks V, M and H of roadmap v9, without touching live systems. The simulated entities are helpers only; they never switch physical power or issue TV commands. The current build is a Home Assistant package demonstration and separate rollout runbook, not an integrated production Atlas release. Home Assistant and Jellyfin have Compose entries, off by default. **They have never been started.** Only their syntax was checked.

## Open the prototype
1. Offline, run `python build_sample.py` to regenerate `packages/atlas_sim.yaml`; `python validate.py` verifies nine tests using only Python standard library. The fixture contains desired lighting scenes, not live appliance telemetry.
2. At home, use an isolated disposable Home Assistant instance with no real devices paired, no existing config overwritten and no internet-facing port. Within its configuration, enable packages with the following native YAML (merge into existing homeassistant key if necessary; do not add a duplicate key):
   ```yaml
   homeassistant:
     packages: !include_dir_named packages
   ```
   Copy the sample package to that test instance's config/packages directory. Validate with HA's configuration checker before restarting the disposable instance. Open its developer tools; invoke script.atlas_sim_evening, inspect helper brightness values. Optional dashboard: use dashboard-sample.yaml as raw configuration of a new disposable dashboard. Do not replace existing dashboards.
3. Test morning preview (five to 35% in four seconds) and goodnight, leaving and movie. The vacation preview is a single scene, never a scheduled occupancy program. No scene is scheduled, no background job, no shell command, no plug or media controls exist. Script aliases and entities deliberately say SIM. Use absolute settings rather than toggles to resist duplicate taps.
4. Home Assistant runtime and actual dashboard UI were **not** available here; the static parser, fixtures and simulation are not proof of HA's runtime schema compatibility. Stop on checker error and revise locally.

## V1–V8: first real rollout

| Stage | Owner action / test | Pass evidence |
|---|---|---|
| V1 | Identify Fire TV model/standby options; inventory living room, bedroom, kitchen, hall and bath fixtures/switches; check screw socket, dimmer, enclosure, rating and manual overrides. Photograph or record model and actual names only. | Fixture list; compatible pilot candidate; no purchase necessary. |
| V2 | Try existing Apple Home/Siri hardware first. Back up current config. Use a separate instance and verify IP and IPv6/mDNS discovery on home LAN. Matter uses its own server; supported HA OS with Matter Server app is preferred for a first pilot if practical. Standalone Matter Server container is unsupported officially; don't claim a Docker setup is supported just because Compose runs. Consider an HA OS VM only if the host has room beside games; protect existing OS/data. | One verified actual light/plug; on/off, dimming, temperature, outage recovery, meter kWh compared to observed readings; real HW not yet purchased/selected. |
| V3 | Install HA Companion on iPhone; set up local Assist pipeline. Follow the official Apple device Assist directions to map iPhone Action Button to the Assist Control (or Assist shortcut, depending iOS version). Choose correct server/pipeline; first test harmless light or helper. | On home Wi-Fi and cellular: command acknowledged, state confirmed. |
| V4 | Fire TV tests below. | Per-command matrix with actual model, observed result and latency. |
| V5 | No new microphone purchase yet. Test first on iPhone. For a room satellite, run local speech-to-text Speech-to-Phrase (short commands) or Whisper as hardware permits, plus Piper speech; expose safe light scripts only. | 5 repetitions in each room with door open/closed, TV playing; wrong room, duplicate, latency logged. |
| V6 | Only map tested lighting entities into a separate live allowlist after simulation passes and owner approves mapping. Preserve manual switches. Scope off scenes to explicit lights; use a real slow sunrise only after checking dim capabilities. | Manual override holds until next chosen scene; restore previous scene; no other services affected. |
| V7 | Use status-only voice for backup age and PC heartbeat. Do not expose plug, emergency reset, shell, raw Docker socket, service restart, deployment or sensitive endpoints to Assist. Owner confirmation in authenticated portal for disruptive tasks. | Unknown state and duplicate request rejected; revocation verified; no forced action outside owner channel. |
| V8 | After shared-memory handoff works, add read-only approved project status and a structured proposal queue. Keep real task execution and paid fallback disabled until independently verified. | Notes are proposals, not executable instructions; status is explicitly stale/unknown if Atlas offline. |

### Private remote access
Connect the host and iPhone to the existing Tailscale private network after verifying local setup. No router forwarding, public admin port, exit node or shared account required. Configure a private address in HA Companion and Atlas; separately test LAN access and phone cellular access with Wi-Fi disabled. Do not loosen network ACLs to solve discovery or cloud assistant access. Matter commissioning/local mDNS stays on LAN, not on the remote phone tunnel. With the desktop off, confirm that wall switches and the TV remote still do the job; remove/revoke a temporary test identity and confirm a denied reconnect. Keep HA authentication enabled. If home internet fails, local scenes and local voice should still work without Tailscale or a provider while the desktop is on. Test by disconnecting WAN only after local control verified.

### Fire TV capability worksheet
Record model, OS, built-in Fire TV vs HDMI stick, current Wi-Fi, TV CEC settings, date, result and elapsed seconds separately. Physical remote remains primary fallback. Start on same LAN with safe content. Official ADB integration supports Android and Fire TV; if enabling debugging, accept only HA host key, disable when not needed, never expose ADB port. Device-specific integration may be unavailable. Do not assume Alexa or ADB can wake a powered-off television.

| Command | Test | Record / fallback |
|---|---|---|
| Read state | Awake then standby; compare UI with physical screen | Known vs unavailable, not assumed off |
| Play/pause | Start local permitted media, pause/resume | Confirm screen/audio; remote |
| Launch app | Launch Jellyfin; confirm app appears | Direct source if supported; remote |
| Volume | One small step and check actual receiver | HDMI/CEC or physical remote |
| Notification | Generic non-private text on screen, pilot receiver app only if supported | Optional; check receiver compatibility and price before installation |
| Power off | Use normal remote/HA standby; do not cut plug | Confirm screen off and reachability |
| Wake immediately | After standby, try one supported action | Record failure, use physical remote |
| Wake overnight | Try next morning from private phone path | Record state, latency; check Fire TV's Voice Commands When TV Screen Is Off setting if model supports it |
| Independent fallback | Check native remote or CEC while PC off; IR only after confirming line of sight and compatibility | Do not buy IR based on assumptions; no repeated wake attempts |

### Desktop power contract
No Home Assistant script in this package controls desktop power. Route through separately scoped Atlas controller only after real owner tests.

| Observed state | Safe behavior |
|---|---|
| Windows healthy fresh heartbeat | Graceful OS restart/shutdown after explicit authenticated approval. Wait for state confirmation. |
| Plug independently known off | Verified owner-authorized on only, then check heartbeat. |
| Plug on, desktop shutdown independently confirmed | Owner-approved deliberate off/wait/on sequence, if independent recovery exists. |
| Unknown/stale/no heartbeat/sleep/Wi-Fi loss | No plug changes; status unknown. Power draw alone cannot establish shutdown. |
| Confirmed freeze | Owner-only emergency warning outside voice, no automatic retry. Never during updates or firmware. |
Never wire modem, desktop or network power into Goodnight, Leaving or Vacation.

## Run Home Assistant and Jellyfin
Both would run on the Windows desktop, so they stop when it is off. Every light needs a switch that works without them, and the TV keeps its own remote. Prefer devices that can also be used directly. If something must run around the clock, that is a reason to look at another host, not to keep the desktop awake.

Do this at home, after Atlas, its backups and the 48-hour observation pass. Start one service, watch it for a day, then add the other. Run the commands in the `home` folder of the repository. In the folder above it, the same words would also start a second, empty Atlas that wants the address of the installed one.

| Command | Result |
|---|---|
| `docker compose --profile home up -d` | Home Assistant at `http://127.0.0.1:8123` on the desktop |
| `docker compose --profile media up -d` | Jellyfin at `http://127.0.0.1:8096` on the desktop |
| `docker compose --profile home stop home-assistant` | Stops it and keeps its data |

Settings, in a file named `.env` in the `home` folder, which Git ignores:

- `ATLAS_TZ`: your time zone, such as `Europe/Paris`.
- `ATLAS_MEDIA_DIR`: the folder of films, `/srv/media` if unset, which is a Linux path. On Windows give the full path of the folder, and add it to Docker Desktop's shared folders if Docker asks. It is mounted read-only. If it does not exist, Jellyfin does not start.
- `ATLAS_JELLYFIN_BIND`: which address Jellyfin answers on. It is this computer only by default. A Fire TV needs the computer's own home network address here. Everyone on the home network can then reach Jellyfin's sign-in page, so create its account first. Never use `0.0.0.0`, and never forward the port on the router.

### Memory
| Part | Limit | Note |
|---|---|---|
| Atlas on the desktop | 384 MiB | Set in `atlas/compose.desktop.yaml` |
| Home Assistant | 1 GB | Set in `home/compose.yaml` |
| Jellyfin | 2 GB | Set in `home/compose.yaml`. Enough to play files the TV supports directly |

On Windows these come out of the memory Docker Desktop may use, which all its containers share. Compare that limit in Docker Desktop's settings with what already runs before adding either service. On a Linux computer with 8 GB both fit beside Atlas; with 4 GB run neither or only one.

These are planning figures until the 48-hour observation measures the real use. A service that passes its limit is stopped and restarted by Docker. Video conversion, Whisper speech recognition and local AI models wait while a game runs.

### Known limits
- The Home Assistant container has no add-ons, so the supported Matter Server app needs Home Assistant OS instead. V2 above covers that choice.
- It runs on Docker's private network, so it may not discover devices by itself. Add the first device by its address. Host networking would open it to the whole home network, so decide that at home.
- `install/desktop_backup.py` saves Atlas's database only. On Linux, `linux/backup.py` also saves folders named under `include` in its settings ([SETUP.md](../linux/SETUP.md#the-first-backup)). Back up the `home-assistant` and `jellyfin-config` volumes before relying on either service.

## M and H: Jellyfin, files, recovery
1. **No migration yet.** Validate storage health as part of roadmap C; don't trust suspect storage for unique files. Preserve originals and choose a small authorized sample file. A backup on an internal drive doesn't protect against total PC loss.
2. Run them on the desktop beside Atlas, each in its own container, and hold heavy work while a game runs. Keep separate persistent volumes and secrets outside Git; use the appropriate supported installation for each. Jellyfin is the first choice for playback. Try free Plex only if Jellyfin fails on the Fire TV. Mount only an explicit sample media path read-only, keep the media server's metadata/database in a separate writable config volume, and block WAN publishing/remote access until private networking/security checks. Keep credentials out of shared project notes.
3. Private read-only file share pilot: create a separate test directory with a small personally owned sample, restricted local user/group and read permission only; no guest/public share. Read/copy from phone on private network and compare hashes. Verify nobody can write/delete from the share.
4. Start with one personally owned video compatible with Fire TV or iPhone (candidate MP4/H.264/AAC; client capabilities decide). Test no subtitles, then subtitles; note Direct Play, Direct Stream, or Transcode from the Jellyfin dashboard, CPU load, playback quality, dropped frames and network throughput. Do not infer hardware acceleration from this trial. Test original quality on LAN first, then over the private network on cellular. If you fall back to Plex, recheck its current terms before remote use and stop at any paywall.
5. Test a restart of the desktop, playback during a game and WAN temporarily unavailable; check file reads, local lighting and local playback. With the desktop off, check what still works by hand. Log what survives and mark internet-only dependencies. If transcoding burdens the desktop, prefer compatible owned file/client formats or defer transcoding; no hardware purchases.
6. Back up application-consistent config/database separately from media. Stop the media server cleanly if needed for a consistent copy. Never put the backup archive inside its source directory. Include validated independent storage, encryption, retention (7 daily/4 weekly if capacity) and restore copy to isolated location; compare known file hash and record count. Never write to live volume from restore test, pause writers for eventual migration.
7. Record a 48-hour observation in normal use, storage growth, RAM/CPU, thermals, uptime, missed jobs, backups and iPhone connectivity. Only evaluate UPS/KVM/cloud hosting after measuring need.

### Acceptance status
Simulated pass: nine lighting profiles, compressed morning ramp, no physical commands, duplicate-convergent final state, manual override, absence of hidden schedule, JSON/YAML parse and regeneration match. Blocked until at home: Home Assistant runtime and dashboard, real Matter/LAN, cellular/Tailscale, Fire TV, voice satellites, actual fixture inventory, Jellyfin and Compose services, device streaming, independent file backup and restore, 48-hour observation. No live pass asserted. No accounts, actual device IDs, network changes, secrets, expenses or purchases.

### Official references (checked Dec 27, 2026)
- Assist on Apple: https://www.home-assistant.io/voice_control/apple/
- Fully local Assist: https://www.home-assistant.io/voice_control/voice_remote_local_assistant/
- Matter setup / supported vs standalone: https://www.home-assistant.io/integrations/matter/
- ADB/Fire TV: https://www.home-assistant.io/integrations/androidtv/
- Action YAML: https://www.home-assistant.io/docs/automation/action/
- Home Assistant container: https://www.home-assistant.io/installation/linux
- Jellyfin container: https://jellyfin.org/docs/general/installation/container
- Plex streaming modes (fallback only): https://support.plex.tv/articles/200430303-streaming-overview/
- Plex backup: https://support.plex.tv/articles/201539237-backing-up-plex-media-server-data/
- Tailscale documentation: https://tailscale.com/kb/

**Start with one daily routine.** Rehearse it from the phone and desktop. Repeat with the AI provider unavailable, then the desktop asleep. Identify the local control that still works. Add voice only after the underlying action and its failure state are clear. Keep the rehearsal simulated and use [HOME](../HOME.md) before real setup.
