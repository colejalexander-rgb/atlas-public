# Atlas home, voice and media pilot

*Last edited 31 December 2026.*

An offline lighting simulation and a rollout plan for tracks V, M and H of roadmap v9. Nothing here touches live systems, and it is not part of the installed Atlas. The simulated entities never switch power or send TV commands. Home Assistant and Jellyfin have Compose entries, off by default. **They have never been started.** Only their syntax was checked.

## Open the prototype

1. In home/home-assistant, `python build_sample.py` writes `packages/atlas_sim.yaml` again, and `python validate.py` runs nine tests.
2. At home, use a throwaway Home Assistant instance with no real devices, no existing config and no internet-facing port. Enable packages (merge into an existing `homeassistant` key, never add a second one):
   ```yaml
   homeassistant:
     packages: !include_dir_named packages
   ```
3. Copy the sample package into its config/packages folder, run Home Assistant's configuration check, then restart. In developer tools run script.atlas_sim_evening and look at the helper brightness values. dashboard-sample.yaml is raw configuration for a new dashboard. Do not replace existing ones.
4. Try morning (5 to 35% in four seconds), goodnight, leaving and movie. Vacation is a single scene, never a schedule. Nothing is scheduled, and there is no shell command, plug or media control.

The tests do not prove that Home Assistant accepts these files. Stop on a checker error and fix it locally.

## V1–V8: first real rollout

| Stage | Do | Pass when |
|---|---|---|
| V1 | Note the Fire TV model and standby options. List fixtures and switches per room with socket, dimmer, enclosure, rating and manual override | The list names one compatible pilot candidate. No purchase needed |
| V2 | Try existing Apple Home and Siri hardware first. Back up the config. Use a separate instance and check discovery on the home network (IPv4, IPv6, mDNS). Matter needs its own server: prefer Home Assistant OS with the Matter Server app, since the standalone server container is not officially supported. Use a virtual machine only if the desktop has room beside games, and protect the existing system and data | One real light or plug does on, off, dimming, temperature and power-cut recovery, and meter kWh matches observed readings |
| V3 | Install the Companion app on iPhone, set up a local Assist pipeline and map the Action Button to Assist, following Apple device Assist directions. Test a harmless light or helper first | Acknowledged and confirmed on home Wi-Fi and on cellular |
| V4 | The Fire TV worksheet below | A result and time for each command |
| V5 | No microphone purchase yet, test on iPhone first. For a room satellite use local speech-to-text (Speech-to-Phrase or Whisper) and Piper, exposing safe light scripts only | Five tries per room, door open and closed, TV playing. Log wrong room, duplicates and delay |
| V6 | After the simulation passes and you approve the mapping, map tested lights into a separate live allowlist. Off scenes name explicit lights. A slow sunrise needs checked dimming | A manual change holds until the next chosen scene, the previous scene can be restored, nothing else is affected |
| V7 | Voice gives status only (backup age, PC heartbeat). Never expose plug, emergency reset, shell, Docker socket, restarts, deployment or sensitive endpoints to Assist. Disruptive tasks need confirmation in the signed-in portal | Unknown state and duplicate requests are refused, and revocation works |
| V8 | After shared memory works, add read-only project status and a proposal queue. Real task execution and paid fallback stay off until verified | Notes are proposals, never instructions, and status says stale or unknown when Atlas is offline |

### Private remote access

After local setup works, join the desktop and iPhone to the existing Tailscale network. No router forwarding, public admin port, exit node or shared account. Keep Home Assistant sign-in on, and do not loosen network rules to fix discovery or cloud assistant access. Matter setup stays on the home network. Test on the home network and on cellular with Wi-Fi off. Revoke a temporary test identity and confirm it cannot reconnect. With the desktop off, wall switches and the TV remote must still work. After local control works, unplug the internet and check that local scenes and voice still do.

### Fire TV capability worksheet

Record model, OS, built-in or HDMI stick, Wi-Fi, CEC settings, date, result and seconds. The physical remote is always the fallback. Test on the home network with safe content. The official ADB integration supports Android and Fire TV. If you enable debugging, accept only Home Assistant's host key, turn it off when not needed and never expose the port. Do not assume Alexa or ADB can wake a powered-off TV.

| Command | Test | Record or fall back |
|---|---|---|
| Read state | Awake and standby, against the screen | Unavailable is not the same as off |
| Play and pause | Local media you may play | Confirm picture and sound, else remote |
| Launch app | Open Jellyfin | Direct source if supported, else remote |
| Volume | One small step, check the receiver | HDMI CEC or remote |
| Notification | Generic non-private text, only if supported | Optional. Check any receiver app and price first |
| Power off | Remote or Home Assistant standby, never cut the plug | Screen off and still reachable |
| Wake at once | One supported action | Record a failure, use the remote |
| Wake overnight | Next morning, from the phone over the private network | State and delay. Check "Voice Commands When TV Screen Is Off" if the model has it |
| Without the PC | Native remote or CEC with the PC off | IR only after confirming line of sight and fit. Buy nothing on guesses, and do not retry wake repeatedly |

### Desktop power contract

No script here controls desktop power. Only a separately scoped Atlas controller may, after your own tests.

| Observed state | Safe behavior |
|---|---|
| Windows healthy, fresh heartbeat | Graceful restart or shutdown after signed-in approval. Wait for confirmation |
| Plug independently known off | Approved on only, then check the heartbeat |
| Plug on, shutdown independently confirmed | Approved off, wait, on, if independent recovery exists |
| Unknown, stale, no heartbeat, sleep or Wi-Fi loss | Change nothing. Power draw alone cannot show a shutdown |
| Confirmed freeze | Owner-only emergency warning, not by voice, no automatic retry. Never during updates or firmware |

Never put modem, desktop or network power into Goodnight, Leaving or Vacation.

## Run Home Assistant and Jellyfin

Both would run on the Windows desktop and stop when it is off, so every light needs a switch that works without them and the TV keeps its remote. Prefer devices that also work directly. If something must run around the clock, look at another computer rather than keeping the desktop awake.

Do this at home, after Atlas, its backups and the 48-hour observation pass. Start one service, watch it for a day, then add the other. Run these in `home/home-assistant`. In the top folder, they would also start a second, empty Atlas wanting the installed one's address.

| Command | Result |
|---|---|
| `docker compose --profile home up -d` | Home Assistant at `http://127.0.0.1:8123` on the desktop |
| `docker compose --profile media up -d` | Jellyfin at `http://127.0.0.1:8096` on the desktop |
| `docker compose --profile home stop home-assistant` | Stops it and keeps its data |

Settings go in `home/home-assistant/.env`, which Git ignores:

- `ATLAS_TZ`: your time zone, such as `Europe/Paris`.
- `ATLAS_MEDIA_DIR`: the folder of films, mounted read-only. The default `/srv/media` is a Linux path, so on Windows give the full path and share it in Docker Desktop if asked. Jellyfin does not start if it is missing.
- `ATLAS_JELLYFIN_BIND`: the address Jellyfin answers on, this computer only by default. A Fire TV needs the desktop's home network address. Then everyone at home reaches the sign-in page, so create the account first. Never use `0.0.0.0` or forward the port on the router.

### Memory

Planning figures until the 48-hour observation measures real use. Docker stops and restarts a service that passes its limit.

| Part | Limit | Set in |
|---|---|---|
| Atlas on the desktop | 384 MiB | `atlas/compose.desktop.yaml` |
| Home Assistant | 1 GB | `home/home-assistant/compose.yaml` |
| Jellyfin, enough for direct playback | 2 GB | `home/home-assistant/compose.yaml` |

On Windows these share Docker Desktop's memory limit, so compare it with what already runs first. An 8 GB Linux computer fits both beside Atlas, a 4 GB one neither or one. Video conversion, Whisper and local AI wait while a game runs.

### Known limits

- The Home Assistant container has no add-ons, so the Matter Server app needs Home Assistant OS (V2).
- It runs on Docker's private network and may not discover devices, so add the first by its address. Host networking would open it to the whole home network. Decide that at home.
- `install/desktop_backup.py` saves Atlas's database only. On Linux, `linux/backup.py` also saves folders named under `include` ([SETUP.md](SETUP.md#the-first-backup)). Back up the `home-assistant` and `jellyfin-config` volumes before relying on either service.

## M and H: Jellyfin, files, recovery

1. **No migration yet.** Check storage health first (roadmap C), and trust no suspect disk with unique files. Keep originals and use a small sample you may use. A backup on an internal drive does not survive loss of the PC.
2. Jellyfin is the first choice. Try free Plex only if Jellyfin fails on the Fire TV, check its current terms before remote use and stop at any paywall. Mount only a sample folder read-only, keep server data in its own volume, keep credentials out of shared notes and allow no public access.
3. File share pilot: a separate test folder, a restricted local user with read only, no guest share. Copy to the phone over the private network, compare hashes, and check that nobody can write or delete.
4. Try one video of your own that fits the client (such as MP4 with H.264 and AAC), without and with subtitles. Note Direct Play, Direct Stream or Transcode, CPU load, quality, dropped frames and throughput, first at home and then over cellular. This proves nothing about hardware acceleration. Prefer compatible files to transcoding, and buy no hardware.
5. Test a desktop restart, playback during a game and no internet. With the desktop off, check what works by hand. Log what needs the internet.
6. Back up the config and database apart from media, stopping the server if needed. Never put a backup inside its source. Use encrypted independent storage, keep 7 daily and 4 weekly if space allows, and restore into an isolated place to compare a file hash and record count. Never restore onto the live volume.
7. Watch normal use for 48 hours: storage growth, memory, CPU, temperature, uptime, missed jobs, backups and iPhone connection. Consider a UPS, KVM or cloud host only after that.

## What has passed

Only the simulation: nine lighting profiles, the short morning ramp, no physical commands, the same state after a repeated request, manual override and no hidden schedule. Everything that needs home is untested: Home Assistant itself, Matter, Tailscale on cellular, Fire TV, voice, the real fixture list, Jellyfin, backups and restore, and the 48 hours.

Rehearse one daily routine from phone and desktop, then with no AI provider, then with the desktop asleep, and find the local control that still works. Add voice last. Read [HOME](../../human/HOME.md) before real setup.

## Official references

Checked 27 December 2026: [Assist on Apple](https://www.home-assistant.io/voice_control/apple/), [local Assist](https://www.home-assistant.io/voice_control/voice_remote_local_assistant/), [Matter](https://www.home-assistant.io/integrations/matter/), [ADB and Fire TV](https://www.home-assistant.io/integrations/androidtv/), [action YAML](https://www.home-assistant.io/docs/automation/action/), [Home Assistant container](https://www.home-assistant.io/installation/linux), [Jellyfin container](https://jellyfin.org/docs/general/installation/container), [Plex streaming](https://support.plex.tv/articles/200430303-streaming-overview/), [Plex backup](https://support.plex.tv/articles/201539237-backing-up-plex-media-server-data/), [Tailscale](https://tailscale.com/kb/).
