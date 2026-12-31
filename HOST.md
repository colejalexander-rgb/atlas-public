# Desktop and phone rehearsal

*Last edited 31 December 2026.*

The order of work is in [HOME.md](HOME.md). Sections 1 to 7 have the detail for its steps. Sections 8 to 14 each switch on one more thing. The Linux commands are here so that Atlas can also run on another computer.

Use disposable data only. Record the commit, host, date, result, evidence and rollback for each gate. Do not commit host reports, database copies, tokens or identifying network details.

## 1. Inventory before changes

On Windows, start with the one read-only command in install/README.md. It names the first thing to fix and changes nothing. The rest of this section is for the details it cannot judge.

On Windows, use a fresh checkout outside existing apps. Confirm the branch and reviewed SHA with git status and git rev-parse HEAD. Follow host-readiness/README.md and run the PowerShell collector with -Role Desktop. Keep outputs private. List repositories, local edits, running apps, ports, scheduled jobs, named volumes, bind mounts and storage free space. Map every writer and database to its service. Stop if ownership, encryption keys or the backup location are unclear.

On a Linux computer, use linux/readiness.sh in place of the PowerShell collector, then record what already runs:

    sudo bash linux/readiness.sh
    git status --short && git rev-parse HEAD
    sudo docker ps -a && sudo docker volume ls
    sudo ss -ltnp
    systemctl list-timers --all
    df -h

The first command leaves out serial numbers, addresses and names. The others can show them, so keep their output private. Setting up a new Linux computer is in linux/SETUP.md.

## 2. Preserve live state

Capture tracked and untracked work and configuration separately from credentials. Use each application's supported consistent backup procedure. Quiesce writers only in an approved maintenance window if necessary. Never copy only a live SQLite main file while WAL is active. Keep an untouched protected backup on separate storage. Record checksums and row counts, restore into a new isolated directory with outbound jobs disabled, and verify integrity, totals and sample workflows. Keep the old instance serving. Do not feed legacy stores to Atlas's recovery tool.

For this version of Atlas only, run python atlas/recovery.py SOURCE NEW_COPY on a local filesystem supporting hard links. The output is deliberately sanitized for recovery. It revokes scoped identities, expires leases, interrupts running attempts, marks their tasks failed, switches AI providers off and resets the device reading to unknown. Preserve a protected original separately. Verify the reported SHA and counts. Start the isolated restored instance with a fresh owner secret, issue new identity names and verify old credentials fail. Reconcile in-flight work before retrying. Never start an unsanitized old snapshot as the active database.

## 3. Sandbox

From the repository root, in a Python environment with atlas/requirements.txt installed, run python verify.py, and python verify.py --browser with CHROMIUM_PATH set where Playwright is installed. Both have only ever run on Linux: on Windows record any failure, and go by the container tests below. Check docker compose version and docker compose -p atlas-review config --quiet. Confirm port 8876 and the project name are unused. Use a fresh random ATLAS_OWNER_TOKEN in the process environment. Set ATLAS_TS_HOST to the exact machine.tailnet.ts.net DNS name shown by Tailscale: in its [admin console](https://login.tailscale.com/admin/machines), open this computer and copy the full domain. Do not include scheme, port or path. This disables the practice API globally. Keep Docker's published address on 127.0.0.1 and the worker on loopback. Never expose the container network to untrusted peers. Only the local HTTPS proxy may supply forwarded transport headers.

    $env:ATLAS_OWNER_TOKEN = Read-Host "Paste the owner token"
    $env:ATLAS_TS_HOST = Read-Host "Tailscale name, such as atlas.example.ts.net"
    docker compose -p atlas-review build atlas
    docker compose -p atlas-review run --rm --no-deps atlas python -m unittest -v
    docker compose -p atlas-review up -d --wait
    docker compose -p atlas-review ps
    curl.exe -f http://127.0.0.1:8876/v1/health

On a desktop that already runs other apps, use the rehearsal file in place of `-p atlas-review`. It adds a processor and memory limit, a read-only container, no automatic restart and a project and volume of its own, and it refuses to start without an owner token:

    docker compose -f atlas/compose.yaml -f atlas/compose.desktop.yaml config --quiet
    docker compose -f atlas/compose.yaml -f atlas/compose.desktop.yaml up --build -d --wait
    docker compose -f atlas/compose.yaml -f atlas/compose.desktop.yaml down

Use one way or the other, because both use port 8876. For the desktop file, `docker compose -p atlas-rehearsal ps` and `restart` do the same as the atlas-review commands below. Finish step 2 of [HOME.md](HOME.md) first.

On Docker Desktop's `docker-vmm` engine, a folder must be in Settings > Resources > File sharing before a container can mount it. The rehearsal file mounts none. For other tests, share one folder made for throwaway copies. Do not share a whole drive: with `C:\` in the list the engine refuses to start. Applying a change there restarts every container. If Docker then offers "Use a different VMM", decline, because it opens a new, empty engine. Fix the folder list instead.

Those commands are for Windows PowerShell. Make the owner token in your password manager first: 40 or more letters and digits. The window forgets both values when it closes, so type the first two lines again before any later `up`. Here and on Linux, enter one line at a time: a line that asks a question can take the next pasted line as its answer. On Linux:

    sudo apt install -y python3-venv
    python3 -m venv ~/atlas-venv && . ~/atlas-venv/bin/activate
    python -m pip install -r atlas/requirements.txt && python verify.py
    docker compose version
    sudo ss -ltn 'sport = :8876'
    read -r -p 'Tailscale name, such as atlas.example.ts.net: ' TS_NAME
    (umask 077; set -C; python3 -c 'import secrets,sys; print("ATLAS_OWNER_TOKEN="+secrets.token_urlsafe(32)+"\nATLAS_TS_HOST="+sys.argv[1])' "$TS_NAME" > .env)
    sudo docker compose -p atlas-review config --quiet
    sudo docker compose -p atlas-review build atlas
    sudo docker compose -p atlas-review run --rm --no-deps atlas python -m unittest -v
    sudo docker compose -p atlas-review up -d --wait
    sudo docker compose -p atlas-review ps
    curl -f http://127.0.0.1:8876/v1/health
    curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8876/state

The ss command must list nothing before the start. The last command must print 404. Compose reads .env by itself, and Git ignores it. The .env line refuses to replace an existing file, because that would lose its owner token. verify.py also needs Node. If the computer has none, rely on the container tests here. Leave out the .env line if the file from linux/SETUP.md exists, and add ATLAS_TS_HOST to that file instead.

If Atlas from linux/SETUP.md is already running, stop it first with sudo docker compose down, without -v. Both use port 8876. The rehearsal keeps its data in its own volume.

To issue and later revoke the test identity on Linux without putting the owner token in the command history:

    . ./.env
    api() { curl -sS -H @<(printf 'Authorization: Bearer %s' "$ATLAS_OWNER_TOKEN") -H 'Content-Type: application/json' "$@"; }
    api -d '{"name":"phone-trial-1","request_id":"issue-1","scopes":["read","task"]}' http://127.0.0.1:8876/v1/identities
    api -d '{"request_id":"revoke-1"}' http://127.0.0.1:8876/v1/identities/phone-trial-1/revoke

On Windows, in the PowerShell window that holds the owner token:

    $auth = @{Authorization = "Bearer $env:ATLAS_OWNER_TOKEN"}
    (Invoke-RestMethod http://127.0.0.1:8876/v1/identities -Method Post -Headers $auth -ContentType application/json -Body '{"name":"phone-trial-1","request_id":"issue-1","scopes":["read","task"]}').token
    Invoke-RestMethod http://127.0.0.1:8876/v1/identities/phone-trial-1/revoke -Method Post -Headers $auth -ContentType application/json -Body '{"request_id":"revoke-1"}'

The first call prints the phone's token once. Move it to the phone through a password manager.

The container restarts after a crash or a Docker restart, and stays stopped after docker compose stop or down. Reboot persistence on the actual host is unverified until tested there.

Confirm simulation mode and owner configuration. Confirm /state returns 404. Issue a temporary test identity manually using POST /v1/identities on loopback with owner authorization and a unique name and request_id. Use read and task scopes only. Revoke it after testing via POST /v1/identities/{name}/revoke with a fresh request_id. Tokens have no automatic expiry.

### If you installed this while it was called Relay

The portal was renamed on 30 December 2026. Nothing saved is lost or renamed for you:

- **Database.** An existing relay.db in the state volume stays in use under that name. Without Docker the same goes for relay/relay.db, so keep that file in the old folder. Only a new installation starts atlas.db.
- **Settings.** RELAY_ names in .env still work. An ATLAS_ name wins if both are set, but an empty one does not count: to switch something off, remove the RELAY_ line as well. The commands in these guides read the ATLAS_ names, so rename them once, on Linux with `sed -i 's/^RELAY_/ATLAS_/' .env`.
- **Containers.** The service is now called atlas, and the old container still holds port 8876. With the same project name as before, start with `docker compose up --build -d --wait --remove-orphans`. The volume keeps its name. Never add `-v` to a `down`.
- **Backups.** Older copies still restore, and count in the same seven daily and four weekly. Copy the tool again as in step 12 of linux/SETUP.md, because the older one looks for the old container and fails.
- **Other folders.** relay-monitoring is now monitoring, and relay-host-readiness is host-readiness. Point any scheduled task that runs watch.py at the new folder. Without Docker, make the `.venv` again in the atlas folder.
- **Check-in file.** A line that starts with `relay=` still works.
- **This browser.** The chosen theme, menu and shortcut settings carry over.

An older version does not know atlas.db. Going back works for a database that is still called relay.db. For a new one, restore a backup under the name the older version expects.

## 4. Tailscale Serve and client recovery

Check tailscale serve status and tailscale funnel status first. Stop on conflicts. Verify tailnet policy restricts access to intended devices, HTTPS is enabled and machine naming is suitable for certificate transparency. Use Serve only. Do not enable Funnel or open router ports. For the first trial keep Serve in the foreground.

    tailscale serve --https=443 http://127.0.0.1:8876

On Linux put sudo in front of each tailscale command. Ctrl+C stops the foreground trial.

What to press, once Serve runs and the phone's identity exists (section 3):

1. On the phone, turn Wi-Fi off and Tailscale on. Open the https address Serve prints.
2. Paste the phone's token into **Sandbox credential** and press **Connect / refresh**. The page forgets the token when it is closed or reloaded, so fetch it from the password manager each time.
3. Open **Work** and press **Create sample task**. Note the code under it, such as demo-1a2b3c4d-5e6, and its revision.
4. On the desktop, open the same https address, or http://127.0.0.1:8876 if Atlas runs on that desktop. Sign in the same way with the **owner** token. The same task is under Work. Press **Record sample pass** on it.
5. On the phone, press **Connect / refresh**. The task shows the result. Make another task on the desktop and look for it on the phone.
6. Restart Atlas with `docker compose -p atlas-review restart`, or `sudo docker compose restart` in the `atlas` folder of a Linux installation. Refresh both. The tasks are still there.
7. Revoke the phone's identity (section 3), then press **Connect / refresh** on the phone. It says that the sign-in is no longer accepted.
8. Turn Tailscale off on the phone and open the address again. It must not load.

### Face ID and Windows Hello

Off by default. It works only at the https address, never at 127.0.0.1. Try it with sample data first, and switch it on for real use only with the owner's yes.

1. In the PowerShell window that starts Atlas, enter `$env:ATLAS_PASSKEYS = "on"` after the lines for the owner token and the Tailscale name. On Linux, and in the installed copy of section 6, add the line `ATLAS_PASSKEYS=on` to .env in the atlas folder instead, so that it is still set after an update. Then start with the same `docker compose` line as before, ending in `up --build -d --wait`. `restart` is not enough: it keeps the old settings. `http://127.0.0.1:8876/v1/passkeys/ready` then says true.
2. On the desktop, open the https address and sign in with the owner token. Open **Settings**, name the desktop under **Devices that can sign in** and press **Add this device**. Windows Hello asks for you.
3. Press **Make a code for another device**. On the phone, open the same address, choose **Add this device**, and type the code and a name. Face ID asks for you.
4. From now on press **Sign in with Face ID or Windows Hello**. Reloading the page asks again.

A lost device: **Remove** it under Records from another one. If none is left, sign in with the owner token, so keep that in the password manager. Everyone who can unlock the device as you can sign in. Apple may copy the passkey to your other Apple devices.

Approve Windows Hello only when you just pressed a button for it, because any program can make it ask. Treat an open code like a key. If the owner token ever leaks, change it and also remove every device you do not know, because added devices stay.

To go back, enter `$env:ATLAS_PASSKEYS = ""`, or remove the line from .env, and use the same `up` line again, not `restart`. The ready address then says false. Every page signed in with a passkey is out, and stays out if you switch it on again. Limited sign-ins and agents' keys are not affected.

### Chat with ChatGPT

Off by default. How it works and what it protects is in [CHAT-01](process/specs/CHAT-01.md). The first use is a trial with one made-up message. No private text before that has gone well.

1. In ChatGPT, open Settings, then Usage. Check that credits for apps are off, and note what it shows.
2. In the PowerShell window that starts Atlas, enter `$env:ATLAS_CHAT = "on"` after the lines for the owner token and the Tailscale name. On Linux add the line `ATLAS_CHAT=on` to .env. Then start with the same `docker compose` line as before, ending in `up --build -d --wait`.
3. In a browser on the computer that runs Atlas, open Atlas, sign in and choose **Chat**. Press **Continue with ChatGPT**, then the link that appears. OpenAI asks for your account and what Atlas may do. It then sends you to a page of Atlas at 127.0.0.1 port 8876, which says that ChatGPT is connected.
4. Send one made-up message. Compare ChatGPT's own usage page with your note.
5. Open Chat on the phone and go on with the same conversation.

To stop using it, press **Sign out of ChatGPT** under **ChatGPT account**. You can also remove Atlas in ChatGPT's own settings. To switch the chat off, enter `$env:ATLAS_CHAT = ""`, or remove the line from .env, and use the same `up` line. The conversations stay in Atlas and its backups.

### Weather for Burble

Off by default. Switch it on only with the owner's yes, because it lets Atlas ask two services outside the home. Open-Meteo and aviationweather.gov see the home's internet address. Open-Meteo also sees the list of drop zones, to about a kilometre, and is free for non-commercial use only. What else shows is in [BURBLE-02](process/specs/BURBLE-02.md).

1. In the installed copy of section 6, and on Linux, add the line `ATLAS_BURBLE_WEATHER=on` to .env in the atlas folder. For a rehearsal, enter `$env:ATLAS_BURBLE_WEATHER = "on"` in the PowerShell window that starts Atlas.
2. Start with the same `docker compose` line as before, ending in `up --build -d --wait`. `restart` is not enough: it keeps the old settings.

Atlas asks only while someone looks at the weather. To switch it off, remove the line and use the same `up` line.

### New job postings

Off by default. Switch it on only with the owner's yes, because it lets Atlas ask job boards outside the home. They see the home's internet address, the employers asked about and the search words. Which boards, and how often, is in [JOB-07](process/specs/JOB-07.md) and [JOB-11](process/specs/JOB-11.md). An address that no board can have is refused when the lists are saved. In a list saved before that, the employer is counted as not read. An employer on NEOGOV or Taleo can have a `state`, such as "OH", for a site that names only the town. A list saved before JOB-11 has lost it, so save the lists again. An employer with its own PeopleSoft job search needs `system` set to `peoplesoft` and the short link of its search as `url`.

1. Atlas needs the rules (`job_search_import.py --settings`) and the lists. In atlas/, with the owner's sign-in in ATLAS_OWNER_TOKEN, run `python job_search_import.py --searches FILE... --url ADDRESS`. FILE is a private copy of jobs/example_searches.json with every value changed, or the older app's own list and profile files, which needs `python -m pip install pyyaml`. Without `--url` it only checks them. Only the employers, the remote boards and the searches for LinkedIn and Indeed are taken from a file.
2. Add the line `ATLAS_JOB_FETCH=on` to .env in the atlas folder, or for a rehearsal enter `$env:ATLAS_JOB_FETCH = "on"`, and start with the same `up` line.

Once Atlas runs, the owner can also change the employers and the search words on the page, under **Settings** in Job Search (JOB-20), without a file. **Get the list** there downloads about 35 MB from codeload.github.com, and only when it is pressed (JOB-21). Atlas keeps the result as employers-known.txt beside the database. It is in no backup, and deleting it does no harm.

For the list of local jobs (JOB-22) the settings need a `local` part. The owner can start and change one on the page, in Job Search under **Settings**, **Local jobs** (JOB-26). To take the older app's own instead, in atlas/, run `python job_search_import.py --settings FILE.json --local EXAMPLE.yaml PROFILE.yaml`, with the older app's config/profile.example.yaml and then the owner's profile.yaml. It needs PyYAML (`python -m pip install pyyaml`), only reads those two and writes the part into FILE. Then save FILE with `--settings FILE.json --url ADDRESS --replace-settings`. Before going back to a version older than JOB-22, save the settings without that part: such a version refuses settings that have it, and then fetches nothing. The local jobs Atlas found stay. If the older app's next copy is then refused because of them, run it once with `--update`.

Atlas then fetches every 12 hours. An employer on Workday is asked about once a day. To switch it off, remove the line and use the same `up` line. What was fetched stays.

**LinkedIn and Indeed** are a switch of their own, also off by default and only for the owner to turn on. Both sites forbid automated reading in their terms. They see the home's internet address and the search words, never a sign-in. If they object, the likely result is that they refuse this address for a while, also in the owner's own browser. Atlas asks slowly, about once a day, and stops for a day at the first refusal ([JOB-10](process/specs/JOB-10.md)). The program that reads them is outside code, so it runs apart from Atlas ([ARCHITECTURE.md](ARCHITECTURE.md#packages-without-a-service)).

1. Add the searches on the page, in Job Search under **Settings**, **Searches**. Or save lists that have a `jobspy` part, as in step 1 above. jobs/README.md shows its shape. The older app's profile file has one already. If it names another site than `linkedin` and `indeed`, take that out of the copy. Lists saved before stay as they are until you give `--replace-searches` too.
2. Name one more Compose file. In .env, add `;compose.words.yaml` to the end of the line `COMPOSE_FILE=` (on Linux `:compose.words.yaml`), with `ATLAS_JOB_FETCH=on` in the same file, and use the same `up` line. That file starts the program that does the reading, in a container of its own called words, and tells Atlas to use it. `docker compose ps` then shows two containers. The new one has no network, no data and no sign-in of Atlas's. It uses up to 384 MB of memory while it reads.

To switch it off, take the file out of that line again and use the `up` line with `--remove-orphans` at the end. What was found stays.

Before going back to a version that has no compose.words.yaml, switch it off as above: Docker would not find the file and start nothing. A version from before JOB-10 also refuses lists with a `jobspy` part and then fetches nothing, so save the lists without it first.

Before going back to a version from before PR 29 (commit 93135364), save the Job Search settings without their `rating` part. Such a version refuses settings that have it, and then fetches nothing. A copy of Atlas made before the part was saved needs no change. A version older than JOB-09 v4 (PR 59) refuses `left_out` in the `rating` part, and one older than JOB-09 v3 (PR 53) also refuses `rarity` there and a fraction in its `tiers`. It then fetches, but rates nothing. After going back, save the settings again without what that version refuses, and with whole numbers in `tiers` for one older than v3. Do it after the restore, because the copy that is put back may hold them.

Beyond those steps, confirm the proxy preserves Host and indicates HTTPS. If rejected, inspect the proxy configuration and keep the allowlist strict. Check /state is disabled and /v1/overview rejects anonymous calls. An unrelated device must be denied. Open the authenticated workspace on iPhone over cellular with Tailscale active. Create one sample, record its ID and revision, refresh on desktop, record a sample pass there and refresh on phone. Repeat in reverse. Verify stale changes fail and only the desktop owner accepts. Restart the sandbox and reconnect both clients. Confirm task counts, acceptance and audit history persist. Revoke the scoped identity and verify denial. Disconnect Tailscale on cellular and verify loss of access. Never use a production credential for this rehearsal.

Separately complete SYNC-03 in fresh desktop assistant sessions, as in line A of [HOME.md](HOME.md#a-can-each-assistant-pick-up-the-thread). Recover the brief revision, latest handoff ID and next action from GitHub. Use a separate test note, verify it from the other client and leave the canonical brief to its designated writer.

## 5. Stop and rollback

Require a pass of the hosted checks and a local run on the exact commit, because hosted CI skips the encrypted restore rehearsal.

Stop the foreground Serve process, recheck Serve status, and run docker compose -p atlas-review down without -v (with sudo on Linux). Confirm existing services and data are unchanged. Rolling back the code does not roll back the database: once a newer version has opened it, an older version answers 500. Back up before every upgrade, and restore that backup together with the older code. Anything recorded after the upgrade is lost. Retain private evidence. Before migration, require independent review, `python verify.py --browser` passing on the exact commit, Docker and both client checks, verified backups, and a per-app parity and rollback plan. Migrate one app at a time with a single writer, freeze writes during cutover and reconcile any new writes before reverting. On mismatch stop the new writer, preserve its data, restore the verified original mapping and retest. No cutover is authorized by this rehearsal.

## 6. Installed on the desktop

After the owner says yes, Atlas can stay on the desktop beside the other apps. It starts empty, with the practice screens hidden. It gets a project and volume of its own. Put the copies on a second, healthy disk.

1. Clone main to C:\Atlas and note the commit. Make `C:\Atlas\atlas\.env`, readable by you alone. Git ignores the file. Keep the owner token in the password manager too. **After every change to this file by hand, set its access list again,** because many editors write a new file that others on this computer can read:

        icacls C:\Atlas\atlas\.env /inheritance:r /grant:r "$($env:USERNAME):F" "*S-1-5-18:F" "*S-1-5-32-544:F"

   The last two are SYSTEM and Administrators. `icacls C:\Atlas\atlas\.env` must then list only those three. The file holds:

        COMPOSE_FILE=compose.yaml;compose.desktop.yaml;compose.installed.yaml
        ATLAS_OWNER_TOKEN=(40 or more letters and digits)
        ATLAS_TS_HOST=(the desktop's Tailscale name)

2. In `C:\Atlas\atlas`, where every `docker compose` line below belongs too: `docker compose up --build -d --wait`, then `docker compose ps`. The project is called atlas, and its data is in the volume atlas_state.
3. Give it its private address, which stays after a restart: `tailscale serve --bg --https=443 http://127.0.0.1:8876`. Check `tailscale serve status` before and after. The other routes must not change, and nothing may say Funnel.
4. Go to `C:\Atlas`, where every `python install` line below belongs. Make a copy on another disk and restore it: `python install/desktop_backup.py run D:\AtlasBackup`, then the same with `drill`. Then let Windows do both. The first task asks every hour and makes a copy only when the newest one is 20 hours old, so it makes about one a day. The second tests a restore once a week.

        $can = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
        $do = New-ScheduledTaskAction -Execute pythonw.exe -Argument '"C:\Atlas\install\desktop_backup.py" run "D:\AtlasBackup" --unless-newer 20'
        $hourly = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Hours 1)
        Register-ScheduledTask "Atlas backup" -Action $do -Trigger $hourly -Settings $can -Force
        $do = New-ScheduledTaskAction -Execute pythonw.exe -Argument '"C:\Atlas\install\desktop_backup.py" drill "D:\AtlasBackup"'
        Register-ScheduledTask "Atlas restore test" -Action $do -Trigger (New-ScheduledTaskTrigger -Weekly -DaysOfWeek Sunday -At 12pm) -Settings $can -Force

   `-Force` replaces a task of the same name, such as the nightly one from before. After a night off, the copy that was missed is made within an hour of the computer and Docker being ready. A run that finds Docker still starting writes one failed line to `D:\AtlasBackup\log.jsonl`, and the next hour tries again. `python install/desktop_backup.py status D:\AtlasBackup` says how old the newest copy is and fails after 48 hours. With section 9, Status shows a copy over 48 hours old, a failed backup and a restore test over 30 days old. To hear of these on the iPhone, see section 10. To undo: `Unregister-ScheduledTask "Atlas backup"` and `Unregister-ScheduledTask "Atlas restore test"`. The copies stay.
5. Docker must be started by Windows or the Start menu. Started from an assistant's terminal it ends with that program. Atlas runs only while you are signed in to Windows.

To update by hand (section 13 does this by itself): `run` a backup, note the commit, `git pull --ff-only`, then step 2 again. To go back: `docker compose down`, check out the old commit, `docker compose build`, `python install/desktop_backup.py restore D:\AtlasBackup`, then `docker compose up -d --wait`. It puts the newest copy back, so make no new backup in between. `--copy atlas-DATE.db` puts back an older one. Going back past some versions needs the Job Search settings saved again: see the end of [New job postings](#new-job-postings).

A restore signs out every limited sign-in and every device with a passkey, and switches providers and agents off, so nothing you removed since can come back. Sign in with the owner token, then add the devices and sign-ins again. What was recorded since the copy is lost. The replaced file stays in the volume as before-restore-DATE.db. If a restore is interrupted, run it again: the old or the new database is in place at every moment. To stop: `docker compose down`, never with `-v`, and `tailscale serve --https=443 off`.

These copies are on the same computer and not encrypted. That is enough for sample data, or for a copy of records an older app still has. Before Atlas replaces an app, do section 7 and finish step 7 of [HOME.md](HOME.md).

## 7. A copy in Google Drive

One simple way to keep a copy away from the computer. **This copy is not encrypted.** [An encrypted one](#an-encrypted-copy-in-google-drive) takes more setting up. The files hold everything Atlas holds, including any finance, job and shift records brought over. Anyone who gets into that Google account can read them, so keep its two-step sign-in on.

1. Open the backup folder's properties and leave only yourself, Administrators and SYSTEM under Security. Then `run` one backup and check that it still works, because the backup also writes its log there.
2. Install [Google Drive for desktop](https://www.google.com/drive/download/) and sign in. Under **Settings**, **Preferences**, **Folders from your computer**, add `D:\AtlasBackup` with **Sync with Google Drive**.
3. On the Google Drive website, open **Computers**, then this PC. The newest `atlas-DATE.db` and its `.json` must both be there. Download the pair into a new folder and run `python install/desktop_backup.py drill` on that folder. "matches": true means the copy in Google works.
4. Copies of other apps can go in a folder of their own beside them. Leave out passwords and connection files, and never add the live data of a running app.

The folder is mirrored, and it can work both ways. Never delete or change anything under **Computers** on the Google Drive website, because that can remove the copy on this computer too. A copy that is removed here also goes to the trash in Google Drive, and a damaged file replaces the good one there. The older copies protect you from a damaged one, but not from somebody who gets into the account. A copy that the account cannot reach, such as one on a disk you unplug, does. The Drive app shows a stopped or full sync only in its own window. With section 9, Status shows whether the Drive app runs, not whether the newest copy arrived.

**When this computer is lost,** the Google sign-in is enough: download the newest pair, then restore it into a new Atlas as section 6 says. The connection to the bank, the sign-in to ChatGPT, limited sign-ins and passkeys are not in the copy or do not survive a restore, so set them up again.

### An encrypted copy in Google Drive

install/offsite_backup.py sends each finished copy from `D:\AtlasBackup` to Google Drive with [restic](https://restic.net), which encrypts it on this computer, and [rclone](https://rclone.org), which carries it. Google sees only scrambled files, their sizes and when they arrive. It was tried on Linux with restic 0.20.0 and rclone 1.76.1, with a local folder in place of Google Drive. Google itself and Windows are checked by the steps below. Set it up only with the owner's yes. The copies in section 6, and the unencrypted folder above, go on unchanged meanwhile.

**The password is the only key.** Nobody can reset it, not Google and not an assistant. Without it the copies are worthless. Keep it in two places that do not depend on this computer: your password manager, and on paper somewhere safe. Never put it in Google Drive, a chat or this repository. This computer also has it in a file only you can read, so that the copy runs by itself.

1. **Password.** In your password manager make an entry "Atlas encrypted backup" with a new password of 6 or more random words, or 30 characters. Use plain letters, digits and signs, no accents. Write it on paper too.
2. **Programs.** `winget install --id restic.restic -e`, then `winget install --id Rclone.Rclone -e`. Open a new PowerShell window. `restic version` must say 0.17.1 or later.
3. **Your own Google connection.** rclone's shared one stops working in 2026. In the [Google Cloud console](https://console.cloud.google.com/), signed in to the account that holds the Drive, make a project "Atlas backup" and enable the **Google Drive API**. It costs nothing and needs no card. Set up the consent screen with audience **External**. Under **Audience** press **Publish app**: left in testing, the connection ends every week. Google may want a home page and a privacy page first. Then create an OAuth client of type **Desktop app**, and keep its ID and secret in the password manager. Never make another one for the same copies: Google shows them only to the client that made them. [rclone's guide](https://rclone.org/drive/#making-your-own-client-id) has each screen, but leave out its step that adds scopes, because Atlas needs only the narrow one below.
4. **Connect.** The last line opens the browser. The page may warn that the app is not verified: it is your own. It must ask only for files that the app itself makes.

        New-Item -ItemType Directory -Force $HOME\AtlasOffsite | Out-Null
        $id = Read-Host "Client ID"
        $word = Read-Host "Client secret"
        rclone config create atlas-drive drive scope=drive.file "client_id=$id" "client_secret=$word" --config $HOME\AtlasOffsite\rclone.conf | Out-Null

5. **First copy.** In `C:\Atlas`. `init` asks for the password twice: copy it from the password manager both times. The first `run` can take a while. `drill` with `--ask` brings the copy back from Google with the password you paste, and must say `"matches": true`.

        python install/offsite_backup.py init
        python install/offsite_backup.py run D:\AtlasBackup
        python install/offsite_backup.py drill --ask

6. **As if the computer were gone.** On the Google Drive website, download the folder `AtlasEncrypted`. If it arrives as several zips, unpack them all into one folder. Windows may put a folder of the same name inside another. In the line below name the inner one, which itself holds `config`, `data`, `keys` and `snapshots`. With the password from the paper this time:

        python install/offsite_backup.py fetch $HOME\AtlasRebuild --repository $HOME\Downloads\AtlasEncrypted --ask

   Then go on at step 3 of [the rebuild](#try-the-rebuild-beside-the-running-atlas) below. Its last step also says to delete `AtlasRebuild`, which holds your records unencrypted.
7. **By itself.** The first task looks every hour whether a new copy is waiting. The second tests a restore about once a week, and again the next day if it failed.

        $can = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 4)
        $do = New-ScheduledTaskAction -Execute pythonw.exe -Argument '"C:\Atlas\install\offsite_backup.py" run "D:\AtlasBackup"'
        Register-ScheduledTask "Atlas encrypted copy" -Action $do -Trigger (New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Hours 1)) -Settings $can -Force
        $do = New-ScheduledTaskAction -Execute pythonw.exe -Argument '"C:\Atlas\install\offsite_backup.py" drill --every 6.5'
        Register-ScheduledTask "Atlas encrypted copy test" -Action $do -Trigger (New-ScheduledTaskTrigger -Daily -At 1pm) -Settings $can -Force

8. **On Status.** Add `--offsite` to the end of the arguments of the task in section 9 step 4. Status then lists `encrypted-copy`, and it becomes a problem when nothing new has arrived for 48 hours, a restore test failed, or none has passed for two weeks.
9. **Only after a week without a problem, and with the owner's yes,** end the unencrypted folder in Google Drive. In the Drive app's settings stop syncing `D:\AtlasBackup` first. Check that the copies are still on D:. Then delete the folder under **Computers** on the website, and empty the trash there.

`python install/offsite_backup.py status` lists the copies in Google. `$HOME\AtlasOffsite\log.jsonl` says how each run ended. What is removed after four weeks stays in Google Drive's trash for 30 days and counts towards its space until then. If the log says that Google no longer accepts the connection, run `rclone config reconnect atlas-drive: --config $HOME\AtlasOffsite\rclone.conf`.

**When this computer is lost.** You need the Google sign-in and the password, nothing else from the old computer.

1. On the new one install Git, Python 3.12 or later, Docker Desktop and restic. Install Atlas as in section 6, steps 1 to 3, with a new owner token.
2. Download and unpack `AtlasEncrypted` and run the `fetch` line in `C:\Atlas`, as in step 6 above. It must say `"matches": true`.
3. In `C:\Atlas\atlas` enter `docker compose down`. In `C:\Atlas` enter `python install/desktop_backup.py restore $HOME\AtlasRebuild`. Then `docker compose up -d --wait` in `C:\Atlas\atlas`.
4. Open Atlas, sign in with the new owner token and look through your records. Only then delete `AtlasRebuild` and the zip.
5. To send copies from the new computer: steps 2 and 4 above with the **same** client ID and secret from the password manager, then `init`. It must say `connected to the copies already there`. If it says that a new place will be made, stop with Ctrl and C. Then do steps 7 and 8 above again, or nothing is sent and Status does not watch it.

If the computer was stolen, the password and the connection on its disk may be in other hands. Then do the next paragraph in place of step 5.

**If somebody may have had your Windows account,** they may have the password too. Change the Google password and remove the app under your Google account's connections. On the Google Drive website rename `AtlasEncrypted` to `AtlasEncrypted-old`. Rename the file `password` in `$HOME\AtlasOffsite` to `password-old`, and `log.jsonl` to `log-old.jsonl`. Make a new password, and connect again with step 4 of the set-up. Then run the three lines of step 5 of the set-up: `init`, which this time rightly says that a new place will be made, `run` and `drill --ask`. Keep the old password until you delete the old folder.

To stop: `Unregister-ScheduledTask "Atlas encrypted copy"`, the same with `"Atlas encrypted copy test"`, and take the option from step 8 out again. The copies in Google stay.

### Try the rebuild beside the running Atlas

This starts a second Atlas on port 8877, with a project and volume of its own and every outside connection off, restores the copy from Google Drive into it and compares the two. The running Atlas is not stopped or changed.

1. In `C:\Atlas`, make a fresh copy with `python install/desktop_backup.py run D:\AtlasBackup`, and wait until the Drive app has uploaded it.
2. On the Google Drive website, under **Computers**, download the newest `atlas-DATE.db` and its `.json` into a new folder, `AtlasRebuild` in your own user folder. If they arrive as a zip, take both files out into that folder.
3. In a PowerShell window, make a new owner token for the second Atlas in your password manager, 40 or more letters and digits. Then enter these one at a time. Unlike section 6, they run in `C:\Atlas`, and each names the second project in full, so that none of them can act on the running one:

        cd C:\Atlas
        $env:ATLAS_OWNER_TOKEN = (Get-Content atlas\.env) -match '^ATLAS_OWNER_TOKEN=' -replace '^ATLAS_OWNER_TOKEN=' | Select-Object -First 1
        $env:ATLAS_OTHER_TOKEN = Read-Host "Paste the new token for the rebuild"
        docker compose -p atlas-rebuild -f atlas/compose.yaml -f atlas/compose.rebuild.yaml up --build -d --wait
        docker compose -p atlas-rebuild -f atlas/compose.yaml -f atlas/compose.rebuild.yaml stop
        python install/desktop_backup.py restore $HOME\AtlasRebuild --project atlas-rebuild
        docker compose -p atlas-rebuild -f atlas/compose.yaml -f atlas/compose.rebuild.yaml up -d --wait
        python install/rebuild_check.py http://127.0.0.1:8876 http://127.0.0.1:8877

4. The last line prints `same` or `different` for finance records, finance settings, job postings with decisions, job settings, shifts and Burble settings, and nothing else. All six should say `same`. A difference can also mean that the running Atlas changed after the copy was made, such as by a bank sync or a job fetch: start again at step 1. To look for yourself, open http://127.0.0.1:8877 and sign in with the new token.
5. Remove the second Atlas in the same window. The first line stops it. The next two delete its data and its image. Type the names exactly: `atlas_state`, without `rebuild`, is the data of the running Atlas.

        docker compose -p atlas-rebuild -f atlas/compose.yaml -f atlas/compose.rebuild.yaml down
        docker volume rm atlas-rebuild_state
        docker image rm atlas-rebuild-atlas

   If the window was closed, first enter `cd C:\Atlas` and `$env:ATLAS_OTHER_TOKEN = 'any'`, or the first line refuses. Then delete the `AtlasRebuild` folder, and any zip or file from step 2 that is still in Downloads, with Shift and Delete: they hold your records unencrypted. Close the window.

## 8. Show your real pull requests

After the owner says yes, the installed Atlas can list the open pull requests of your public projects. A small program, linux/changes_reader.py, asks GitHub every ten minutes. It has no GitHub key, so it can only read what everybody can read. Its limits are in [DEV-02](process/specs/DEV-02.md). While Atlas's own project, colejalexander-rgb/atlas-public, is on the list, the same run also downloads its main branch from github.com into `$HOME\AtlasReader\atlas.git` and sends Atlas its line count, so that **Lines of code** in Development follows GitHub ([LOC-01](SPEC.md#loc-01-v3)). It needs Git for Windows. If the log keeps saying `lines not counted`, delete that `atlas.git` folder and the next run downloads it again. Run these lines in PowerShell as the Windows user who runs Atlas, after the update in section 6. They never show a token.

1. Add `ATLAS_LIVE_STATUS=on` to `C:\Atlas\atlas\.env`, then run `docker compose up -d --wait` in that folder. Atlas now takes real readings from every sign-in with the report scope.
2. Make the reader's own sign-in, which can only send readings, and name the project. The token goes into a folder of your own, outside the repository and the backups:

        $owner = (Get-Content C:\Atlas\atlas\.env) -match '^ATLAS_OWNER_TOKEN=' -replace '^ATLAS_OWNER_TOKEN=' | Select-Object -First 1
        function Ask($path,$body) { $body.request_id = [guid]::NewGuid().ToString('N'); Invoke-RestMethod "http://127.0.0.1:8876/v1/$path" -Method Post -ContentType application/json -Headers @{Authorization="Bearer $owner"} -Body (ConvertTo-Json $body) }
        New-Item -ItemType Directory -Force $HOME\AtlasReader | Out-Null
        (Ask identities @{name='pull-request-reader-1'; scopes=@('report')}).token | Set-Content $HOME\AtlasReader\token -NoNewline -Encoding ascii
        icacls "$HOME\AtlasReader\token" /inheritance:d /q
        Ask changes/projects @{repo='ACCOUNT/PROJECT'}

   The `icacls` line lets the token file keep its own access list, so that a later change to the folder does not reach it. The page does the rest under **Add a limited sign-in** and **Choose the projects**.
3. Try it. The first line only names the projects. The second asks GitHub and shows the answer without sending it to Atlas. The program refuses a token file that other people on the computer can read. If it does, enter the `icacls` line of step 2 again. Then `icacls "$HOME\AtlasReader\token"` lists who has access. Only your own account, Administrators and SYSTEM belong there. Take any other off with `icacls "$HOME\AtlasReader\token" /remove:g "NAME"`. Codex, for example, can give its group `COMPUTER\CodexSandboxUsers` access to folders in your home.

        python C:\Atlas\linux\changes_reader.py
        python C:\Atlas\linux\changes_reader.py --live --print

4. Every ten minutes, once:

        $do = New-ScheduledTaskAction -Execute pythonw.exe -Argument '"C:\Atlas\linux\changes_reader.py" --live'
        $when = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 10)
        Register-ScheduledTask "Atlas pull requests" -Action $do -Trigger $when -Settings (New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 9))
        Start-ScheduledTask "Atlas pull requests"

   `$HOME\AtlasReader\log.txt` has one line for each run. Compare the page with GitHub once.

To switch it off: `Disable-ScheduledTask "Atlas pull requests"`. The page then says how old its list is. To take its access away too, open **List identities** in Atlas and revoke pull-request-reader-1. After a restore the reader needs a new sign-in with a new name, because a restore signs every one of them out.

## 9. Show this computer on Status

After the owner says yes, the installed Atlas can show the real state of the desktop. A small program, install/desktop_reporter.py, reads every five minutes how busy the processor is, how full the memory and the fullest named drive are, how long Windows has been up, whether Docker, Tailscale and Google Drive for desktop run, and the dates and results of the backup. It sends no file name, folder or error text, and changes nothing on the computer. What it cannot read is left out. Run these lines in PowerShell as the Windows user who runs Atlas, after the update in section 6. They never show a token.

1. As in section 8 step 1: `ATLAS_LIVE_STATUS=on` in `C:\Atlas\atlas\.env`, then `docker compose up -d --wait` in that folder.
2. Make the reporter's own sign-in, which can only send readings. The token goes into a folder of your own, outside the repository and the backups:

        $owner = (Get-Content C:\Atlas\atlas\.env) -match '^ATLAS_OWNER_TOKEN=' -replace '^ATLAS_OWNER_TOKEN=' | Select-Object -First 1
        function Ask($path,$body) { $body.request_id = [guid]::NewGuid().ToString('N'); Invoke-RestMethod "http://127.0.0.1:8876/v1/$path" -Method Post -ContentType application/json -Headers @{Authorization="Bearer $owner"} -Body (ConvertTo-Json $body) }
        New-Item -ItemType Directory -Force $HOME\AtlasStatus | Out-Null
        (Ask identities @{name='status-reporter-1'; scopes=@('report')}).token | Set-Content $HOME\AtlasStatus\token -NoNewline -Encoding ascii
        icacls "$HOME\AtlasStatus\token" /inheritance:d /q

   The last line is explained in section 8.

3. Try it. Name the drives to watch with `--drive`. The first line only shows the reading. The second sends it once and marks it as real. The program refuses a token file that other people on the computer can read. Section 8 step 3 says how to take them off, with AtlasStatus in place of AtlasReader.

        python C:\Atlas\install\desktop_reporter.py --backup D:\AtlasBackup --drive C:\ --drive D:\ --print
        python C:\Atlas\install\desktop_reporter.py --backup D:\AtlasBackup --drive C:\ --drive D:\ --live

4. At each sign-in and every five minutes, once:

        $do = New-ScheduledTaskAction -Execute pythonw.exe -Argument '"C:\Atlas\install\desktop_reporter.py" --live --backup "D:\AtlasBackup" --drive C:\ --drive D:\'
        $when = (New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"), (New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 5))
        Register-ScheduledTask "Atlas status" -Action $do -Trigger $when -Settings (New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 4)) -Force
        Start-ScheduledTask "Atlas status"

   `$HOME\AtlasStatus\log.txt` has one line for each run. Open **Status** in Atlas: the computer is called desktop, and its figures are no longer marked as sample data. Remove any made-up computer there.

For 15 minutes after a start, a service that does not run yet is left out instead of being called stopped. Atlas also waits a quarter of an hour after its own start, or after the computer wakes, before it tells of a reading that stopped while it was off or asleep. After a shutdown with Fast Startup, Windows says it has been up since before the night, and the program then takes a pause of over 15 minutes between its runs as the start.

To switch it off: `Disable-ScheduledTask "Atlas status"`, or `Unregister-ScheduledTask "Atlas status"` to remove it. To take its access away too, revoke status-reporter-1 under **List identities** in **Settings**, and remove desktop on **Status**, or it stays there with no current reading. After a restore the reporter needs a new sign-in with a new name, because a restore signs every one of them out: repeat step 2 with `status-reporter-2`. Its log says so.

## 10. Alerts on your iPhone

Atlas can ring on the iPhone when something breaks. It needs iOS 18.4 or later, Tailscale on the phone, and the private https address of section 4. There is no app to install, no account and no switch in .env: nothing is sent until a phone turns it on. It rings for real readings only, so do [section 9](#9-show-this-computer-on-status) first. Without it only the test alert arrives.

1. In Safari on the iPhone open Atlas's https address. Press Share, which may be behind the three dots, then **Add to Home Screen**. If it shows **Open as Web App**, leave that on.
2. Open Atlas from the new icon and sign in there. That sign-in is separate from Safari's. If Face ID is refused, add the phone again there with a code from another device, as under [Face ID and Windows Hello](#face-id-and-windows-hello).
3. In **Settings**, under **Alerts on this phone**, press **Turn on alerts** and allow it.
4. Press **Send a test alert**. It should arrive within seconds, also with the phone locked.

A new problem rings within about a minute of being noticed. What is over, or no longer checked, arrives without a sound. Several at once are one message. If Apple cannot be reached, Atlas tries for six hours. An older notice is not sent, so after a night off there is no pile of old ones. What was told about sample data never rings.

**What leaves the house.** Atlas asks one more outside address, Apple's push service. Apple sees the home's internet address, that a message was sent, when, how long it is and to which phone. It cannot read the words or Atlas's address, because they are encrypted for that phone. A lock screen shows them to whoever looks at it: names of machines and services and what is wrong with them, never an amount, an employer or a posting. To hide them there, choose Settings, Notifications, Atlas, Show Previews on the phone.

**If it stops.** The card says why and what to press. If it says that the clock is wrong, set the clock of the computer. A lost phone is turned off from any other device on the same card.

**To undo it.** Press **Turn off** on the card, which deletes the phone from Atlas. If Atlas is taken off the Home Screen instead, it forgets the phone when Apple refuses the next alert.

The keys and the phones are in push.json beside the database, in no backup. Restoring a backup on the same computer leaves them, and the phone goes on ringing. On a new computer turn alerts on again. Never copy that whole folder for a second Atlas, and never start a second one in the same folder: it would ring too.

## 11. An email when this computer is off

Atlas cannot tell you that its own computer is off, and its iPhone alerts stop with it. [Healthchecks.io](https://healthchecks.io/pricing), free for up to 20 checks, can: a small program, install/desktop_checkin.py, checks in there every five minutes, and the service sends an email when the check-ins stop. One free account and the owner's yes come first.

**A night off stays quiet.** What silence means depends on the hour of the last check-in, by this computer's clock:

| Last check-in | When the email comes |
|---|---|
| From 8:00 to 20:00 | About 20 minutes later |
| From 20:00 to 8:00 | 16 hours and 20 minutes later. Off at 23:00 and on again by 15:00 the next day sends nothing |

So a power cut in the evening or at night is told only the next day. Switching off on purpose during the day sends one email, and another when the computer is back. So does a computer that goes to sleep by itself during the day. To change the hours, add for example `--day 9 18` to both the test and the task.

1. Make a free account at healthchecks.io with the email address you read on the phone. Add one check, or use the one that is already there. Name it Desktop, choose the **Simple** schedule, and set **Period** to 16 hours and **Grace Time** to 20 minutes. Both matter: with other values a night off sends an email, or a daytime failure waits.
2. Copy the check's address, which begins with https://hc-ping.com/. Treat it like a password, because whoever has it can fake a check-in. Keep it out of chats and Git. In PowerShell, as the Windows user who runs Atlas, enter these one at a time. Paste the address only after the second line has asked for it, because PowerShell keeps a history of what is typed as a command:

        New-Item -ItemType Directory -Force $HOME\AtlasCheckin | Out-Null
        "server=" + (Read-Host "Paste the check's address").Trim() | Set-Content $HOME\AtlasCheckin\address -Encoding ascii
        icacls "$HOME\AtlasCheckin\address" /inheritance:d /q

   The last line is explained in section 8.
3. Try it. The first line sends nothing. The second checks in once, and the check on the website turns green. The program refuses an address file that other people on the computer can read. Section 8 step 3 says how to take them off, with `AtlasCheckin\address` in place of `AtlasReader\token`.

        python C:\Atlas\install\desktop_checkin.py --print
        python C:\Atlas\install\desktop_checkin.py

4. At each sign-in and every five minutes, once:

        $do = New-ScheduledTaskAction -Execute pythonw.exe -Argument '"C:\Atlas\install\desktop_checkin.py"'
        $when = (New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"), (New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 5))
        Register-ScheduledTask "Atlas check-in" -Action $do -Trigger $when -Settings (New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 4)) -Force
        Start-ScheduledTask "Atlas check-in"

   `$HOME\AtlasCheckin\log.txt` has one line for each run.
5. Test it between 8:00 and 19:30. Enter `Disable-ScheduledTask "Atlas check-in"` and wait 25 minutes for the email. Then enter `Enable-ScheduledTask "Atlas check-in"`, and the one that says it is back follows within about five minutes.

**What the email means.** The computer is off, asleep, stuck or signed out of Windows, or the home's internet is down. The service cannot tell which. It says nothing about Atlas itself: section 10 does, while the computer runs.

**What leaves the house.** Healthchecks.io sees the email address of the account, the home's internet address and when the computer is on. Nothing else is sent.

**To undo it.** `Unregister-ScheduledTask "Atlas check-in"`, delete the check on the website and delete the folder `$HOME\AtlasCheckin`. For a longer absence with the computer off, press **Pause** on the check. The next check-in ends the pause.

## 12. Show what NextDNS blocked

After the owner says yes, the **Network** page can show how many lookups NextDNS answered and blocked. A small program, install/nextdns_reporter.py, asks NextDNS for those counts once an hour. It never asks which names were looked up and changes nothing there. Only the owner sees the counts. Nothing rings when they stop, because the internet does not depend on this program. Run these lines in PowerShell as the Windows user who runs Atlas, after the update in section 6.

**The key is powerful.** NextDNS describes no key that can only read, so treat this one as able to change the NextDNS account. It stays in one file on this computer. Atlas never gets it. Never paste it into a chat or a command line.

1. As in section 8 step 1: `ATLAS_LIVE_STATUS=on` in `C:\Atlas\atlas\.env`, then `docker compose up -d --wait` in that folder. Skip this if section 8 or 9 is already done.
2. Make an empty key file and open it. Copy or create a key under **API** on [NextDNS's account page](https://my.nextdns.io/account), paste it into the window, save and close:

        New-Item -ItemType Directory -Force $HOME\AtlasNextDNS | Out-Null
        New-Item -ItemType File $HOME\AtlasNextDNS\key | Out-Null
        icacls "$HOME\AtlasNextDNS\key" /inheritance:d /q
        notepad $HOME\AtlasNextDNS\key

3. Look at what it would send. This sends nothing. If the account has several profiles, add `--profile` and the ID from NextDNS's Setup page, here and in the lines below. The program refuses a key file that other people on the computer can read. Section 8 step 3 says how to take them off, with `AtlasNextDNS\key` in place of `AtlasReader\token`.

        python C:\Atlas\install\nextdns_reporter.py --print

4. Make its own Atlas sign-in, which can only send readings, and send one real reading:

        $owner = (Get-Content C:\Atlas\atlas\.env) -match '^ATLAS_OWNER_TOKEN=' -replace '^ATLAS_OWNER_TOKEN=' | Select-Object -First 1
        function Ask($path,$body) { $body.request_id = [guid]::NewGuid().ToString('N'); Invoke-RestMethod "http://127.0.0.1:8876/v1/$path" -Method Post -ContentType application/json -Headers @{Authorization="Bearer $owner"} -Body (ConvertTo-Json $body) }
        (Ask identities @{name='nextdns-reader-1'; scopes=@('report')}).token | Set-Content $HOME\AtlasNextDNS\token -NoNewline -Encoding ascii
        icacls "$HOME\AtlasNextDNS\token" /inheritance:d /q
        python C:\Atlas\install\nextdns_reporter.py --live

5. At each sign-in and every hour:

        $do = New-ScheduledTaskAction -Execute pythonw.exe -Argument '"C:\Atlas\install\nextdns_reporter.py" --live'
        $when = (New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"), (New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Hours 1))
        Register-ScheduledTask "Atlas NextDNS" -Action $do -Trigger $when -Settings (New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 4)) -Force
        Start-ScheduledTask "Atlas NextDNS"

`$HOME\AtlasNextDNS\log.txt` has one line for each run. The counts read unknown when the last reading is over three hours old. The day counts are those of the 24 hours before each day's last reading, so they cannot be added up. The month begins on the first, in UTC.

To switch it off: `Unregister-ScheduledTask "Atlas NextDNS"`, delete the key at NextDNS and the folder `$HOME\AtlasNextDNS`, revoke nextdns-reader-1 under **List identities** and press **Forget nextdns** on the Network page, which also removes its days. After a restore it needs a new sign-in with a new name: repeat step 4 with `nextdns-reader-2`.

## 13. Stay on the newest main

After the owner says yes, the installed Atlas can update itself. A small program, install/updater.py, runs every minute. It installs only a version of main that GitHub's checks passed, makes a backup and tries the new version on a copy first, and puts the old version and its data back if the new one does not work. Atlas is away for about half a minute. GitHub gets no way into the computer, and the program has no GitHub key. The rules are in [UPDATE-01](process/specs/UPDATE-01.md).

It installs nothing until you ask in Atlas, for one update or for all of them. Run these lines in PowerShell as the Windows user who runs Atlas, once section 6 has installed a version that has install/updater.py. They never show a token.

1. Make the updater's own sign-in, which can only send readings. Its name must start with `updater-`. The token goes into a folder of your own, outside the repository and the backups:

        $owner = (Get-Content C:\Atlas\atlas\.env) -match '^ATLAS_OWNER_TOKEN=' -replace '^ATLAS_OWNER_TOKEN=' | Select-Object -First 1
        function Ask($path,$body) { $body.request_id = [guid]::NewGuid().ToString('N'); Invoke-RestMethod "http://127.0.0.1:8876/v1/$path" -Method Post -ContentType application/json -Headers @{Authorization="Bearer $owner"} -Body (ConvertTo-Json $body) }
        New-Item -ItemType Directory -Force $HOME\AtlasUpdater | Out-Null
        (Ask identities @{name='updater-1'; scopes=@('report')}).token | Set-Content $HOME\AtlasUpdater\token -NoNewline -Encoding ascii
        icacls "$HOME\AtlasUpdater\token" /inheritance:d /q

   The last line is explained in section 8, and so is what to do when the program says that others can read the token.
2. See how things stand. This changes nothing and tells Atlas nothing. `installed` must be the version you run, and `trouble` must be null. `changed` means that files in C:\Atlas were changed, `line` that it is not an earlier version of main, `github` that main could not be looked at, and `image` that the code was updated but not built:

        cd C:\Atlas
        git fetch origin main
        python install/updater.py --backup D:\AtlasBackup --print

3. Every minute, once:

        $do = New-ScheduledTaskAction -Execute pythonw.exe -Argument '"C:\Atlas\install\updater.py" --backup "D:\AtlasBackup"'
        $when = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 1)
        Register-ScheduledTask "Atlas updater" -Action $do -Trigger $when -Settings (New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 2)) -Force

   `$HOME\AtlasUpdater\log.txt` has a line for each step of an update, not for each run.
4. Ask for one update and watch it: **Pull from main** under **Development** in Atlas. Without the page, `Ask updates/pull @{}` in the same window asks for the same, and the answer to `Invoke-RestMethod http://127.0.0.1:8876/v1/updates -Headers @{Authorization="Bearer $owner"}` says how it went, under `report` and `last`.
5. Only when that went well, and with the owner's yes, let it update by itself: **Switch automatic updates on** in the same place. It then waits until no page of Atlas has been in view for five minutes and nothing runs in it, and updates at most once an hour. The same button switches it off.

**What it leaves to you.** It never installs these by itself: a version that changes how data is stored, one that changes the container settings, and one that changes programs that run outside the container or adds a file that Python would load in their place. The page names them and asks for your yes, which counts for that one version. Whether the data changes shows only in the trial. When you had pressed, the page then says that nothing was installed yet and that it needs one more yes, and the phone rings if alerts are on.

**When a version does not work** the one before comes back by itself, with its data and sign-ins, and the phone rings if alerts are on. That version is not tried again by itself. The database it left stays in the volume as failed-update-DATE.db. The databases from before the last five updates stay there as before-update-DATE.db.

**When it says that a person is needed,** an update was cut short, and too much time passed or going back failed. Nothing is changed any more. Look at the last lines of log.txt and at `docker compose ps`. If Atlas works, delete `$HOME\AtlasUpdater\under-way.json`, and updates go on. If it does not, `python install/updater.py --backup D:\AtlasBackup --go-back` in `C:\Atlas` puts back the version and the exact database from before the update, sign-ins included. What was recorded since then is set aside in failed-update-DATE.db and no longer shows. Those files are never removed by themselves. While Atlas itself is down neither the page nor the phone can tell you, so look at log.txt when Atlas does not open.

**Going back later** because of a fault you find yourself: switch the updates off first, or the same version returns. Then go back as section 6 says.

To remove it: `Unregister-ScheduledTask "Atlas updater"`, and revoke updater-1 under **List identities**. After a restore the updates are off, and the updater needs a new sign-in with a new name, such as `updater-2`.

## 14. Read the AI allowance by itself

Atlas's fuel gauge believes a reading of the Claude or Codex allowance for one hour. A small program, install/allowance_reader.py, can send one every 20 minutes. It asks Claude Code and Codex, signed in by you on this computer, for the figures they show you. No model is asked, so it uses none of the allowance. It never opens their sign-in files and sends Atlas four figures: what is left of the week and of the five hours, and when each starts again. It has not been tried with a real account yet. Run these lines in PowerShell as the Windows user who runs Atlas, after the update in section 6.

1. See what it can read. This sends nothing. Compare the figures with the account's own usage page. `--provider claude` or `--provider codex` asks only one.

        python C:\Atlas\install\allowance_reader.py --print

   "Not found" means that the program itself is not installed for this user. The desktop apps alone may not be enough.

2. Make the reader's own sign-in and name it for each provider. Until it is named, Atlas refuses its readings. Leave out the line of a provider you do not want read:

        $owner = (Get-Content C:\Atlas\atlas\.env) -match '^ATLAS_OWNER_TOKEN=' -replace '^ATLAS_OWNER_TOKEN=' | Select-Object -First 1
        function Ask($path,$body) { $body.request_id = [guid]::NewGuid().ToString('N'); Invoke-RestMethod "http://127.0.0.1:8876/v1/$path" -Method Post -ContentType application/json -Headers @{Authorization="Bearer $owner"} -Body (ConvertTo-Json $body) }
        function Reader($who) { foreach ($r in (Invoke-RestMethod http://127.0.0.1:8876/v1/allowance -Headers @{Authorization="Bearer $owner"}).readers) { if ($r.provider -in $args) { Ask "allowance/$($r.provider)" @{revision=$r.revision; reader=$who} } } }
        New-Item -ItemType Directory -Force $HOME\AtlasAllowance | Out-Null
        (Ask identities @{name='allowance-reader-1'; scopes=@('report')}).token | Set-Content $HOME\AtlasAllowance\token -NoNewline -Encoding ascii
        icacls "$HOME\AtlasAllowance\token" /inheritance:d /q
        Reader 'allowance-reader-1' claude
        Reader 'allowance-reader-1' codex

   The icacls line is explained in section 8. If the program says that other users can read the token, section 8 step 3 says how to take them off, with AtlasAllowance in place of AtlasReader.

3. Send one, then look at **Usage** in Atlas:

        python C:\Atlas\install\allowance_reader.py

4. Every 20 minutes, once. To read only one, write `--provider claude` after the inner closing quote:

        $do = New-ScheduledTaskAction -Execute pythonw.exe -Argument '"C:\Atlas\install\allowance_reader.py"'
        $when = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 20)
        Register-ScheduledTask "Atlas allowance" -Action $do -Trigger $when -Settings (New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 5)) -Force

   `$HOME\AtlasAllowance\log.txt` has one line for each run, with the reason when something could not be read. After an hour without a reading the gauge, when it is on, holds agents back and says that its reading is old. You can still type one in.

To switch it off: `Unregister-ScheduledTask "Atlas allowance"`, then in step 2's window `Reader $null claude codex`, and revoke allowance-reader-1 under **List identities**. After a restore repeat step 2 with a new name, such as `allowance-reader-2`.

## 15. Let agents work with Claude

After the owner says yes, a Software Developer and a Code Reviewer can do small jobs on Atlas's own code with the real Claude, inside your plan. One program does the whole setup in one sitting of about half an hour, most of it waiting. It says each step first and asks before anything is switched on. The rules are in [TEAM-03](process/specs/TEAM-03.md).

1. In Docker Desktop open Settings, Resources, set **Memory limit** to **4 GB** and press **Apply & restart**. Wait until Atlas opens again.
2. Open `C:\Atlas\install` and double-click **Connect-Agents.cmd**. The first time it builds the sandbox, which can take a quarter of an hour.
3. When it shows an address, open it, sign in with the Claude subscription, allow it, and paste the code back into the window. Nobody else types that code.
4. If Claude Code is not on Windows yet it asks to install it, and then opens the browser for a second sign-in. The first sign-in can only ask Claude. The second lets Atlas see how much of your week is left, and without that figure nothing real starts. Compare the figure it shows with your usage page.
5. Check that extra paid usage is off in the account's settings, then type `yes`. The first job starts by itself. Watch it under **Agents**.

If it stops, it says what is missing. Put that right and double-click it again: what is done stays done. After a restore do the same, because a restore signs the loop out. It asks for your `yes` again. When Atlas says that Claude did not take the sign-in, `python install/connect_agents.py --sign-in` makes a new one.

`python install/connect_agents.py --look` says how things stand, also when an update of Atlas needs step 2 once more. **Stop all work** in Atlas ends what runs at once. `python install/connect_agents.py --off` takes everything back. To end the sign-in at Claude as well, remove it in the account's settings on claude.ai.

Each result waits for you in Atlas, and nothing goes to GitHub or onto this computer by itself. The first job tries version 1 of the Software Developer. Once you approved it, press **Use** at that version, or later jobs run without its instructions. The Code Reviewer works by its fixed words until you ask for an opinion with its version 1 on a finished job and put that in use.

A large ticket can get a design before anything is built ([LINE-02](process/specs/LINE-02.md)). The setup does not add the agent for that. Add one on the Agents page yourself, called Software Architect, and give it the text of `install/agents/software-architect.txt` as its first version. When you approve a ticket, choose **Have a design written first**, that agent and `design` as the test of the design. You read the design in Atlas, and the Software Developer starts only after you accepted it.

Reference https://tailscale.com/docs/reference/tailscale-cli/serve
