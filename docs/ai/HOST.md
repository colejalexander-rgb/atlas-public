# Desktop and phone rehearsal

*Last edited 1 January 2027.*

The order of work is in [HOME.md](../human/HOME.md). Sections 1 to 7 have the detail for its steps. Sections 8 to 14 each switch on one more thing. The Linux commands keep a move to another computer possible.

In sections 1 to 5 use made-up data only, and never a key or password that is really in use. For each gate record the commit, date, result, evidence and way back. Never commit host reports, database copies, tokens or network details.

## 1. Inventory before changes

On Windows, start with the one command in [docs/ai/setup/install.md](setup/install.md), from a new checkout outside existing apps. It only reads, and names the first thing to fix. For what it cannot judge, follow [docs/ai/setup/host-readiness.md](setup/host-readiness.md) and run its collector with `-Role Desktop`. Then list repositories, local edits, running apps, ports, scheduled jobs, named volumes, bind mounts and free space, and name the service behind every database and everything that writes to it. Keep the output private.

**Stop if** an owner, an encryption key or the place of a backup is unclear.

On a Linux computer, where only the first command leaves out serial numbers, addresses and names:

    sudo bash linux/readiness.sh
    git status --short && git rev-parse HEAD
    sudo docker ps -a && sudo docker volume ls
    sudo ss -ltnp
    systemctl list-timers --all
    df -h

A new Linux computer starts with docs/ai/setup/SETUP.md.

## 2. Preserve live state

For each app, one at a time:

1. Save tracked and untracked work and settings, apart from passwords and keys.
2. Back up with the app's own method. Pause what writes only in an agreed window. Never copy only the main file of a live SQLite database: its newest changes can be in the WAL file beside it.
3. Keep an untouched, protected copy on separate storage, with checksums and row counts.
4. Restore into a new folder with outgoing jobs switched off. Compare integrity, totals and a few familiar tasks. The old app keeps running.

Atlas's own tool, `python atlas/recovery.py SOURCE NEW_COPY`, is for Atlas databases only and needs a disk that supports hard links. Its copy is made safe on purpose: limited sign-ins and leases end, running tasks are marked failed, AI providers are off and device readings are unknown. So keep the original too. Compare the SHA and counts it prints, start the copy with a fresh owner token, make sign-ins with new names, and see that old ones are refused. Settle unfinished work before trying it again. Never start an old copy that has not been through this tool.

## 3. Sandbox

Finish step 2 of [HOME.md](../human/HOME.md) first. `python verify.py` has only run on Linux. On Windows go by the container tests below.

Before the start:

- `docker compose version` works, and port 8876 and the project name are free.
- Make the owner token in your password manager, 40 or more random letters and digits.
- Copy the desktop's full Tailscale name, such as machine.tailnet.ts.net, from the [admin console](https://login.tailscale.com/admin/machines). Leave out https, port and path.
- Docker publishes Atlas on 127.0.0.1 only. Keep it so. Only the local HTTPS proxy may reach it, because Atlas trusts its headers.

On Windows, in PowerShell. Enter one line at a time, here and on Linux, because a question can take the next pasted line as its answer:

    $env:ATLAS_OWNER_TOKEN = Read-Host "Paste the owner token"
    $env:ATLAS_TS_HOST = Read-Host "Tailscale name, such as atlas.example.ts.net"
    docker compose -p atlas-review build atlas
    docker compose -p atlas-review run --rm --no-deps atlas python -m unittest -v
    docker compose -p atlas-review up -d --wait
    docker compose -p atlas-review ps
    curl.exe -f http://127.0.0.1:8876/v1/health

A closed window forgets both values, so enter the first two lines again before a later `up`.

On a desktop that already runs other apps, use the rehearsal file in place of `-p atlas-review`. It adds limits, a read-only container, no automatic restart and a project and volume of its own:

    docker compose -f atlas/compose.yaml -f atlas/compose.desktop.yaml config --quiet
    docker compose -f atlas/compose.yaml -f atlas/compose.desktop.yaml up --build -d --wait
    docker compose -f atlas/compose.yaml -f atlas/compose.desktop.yaml down

Use one way or the other, because both need port 8876. In later `ps` and `restart` lines name atlas-rehearsal in place of atlas-review, but start and stop it only with these lines.

The rehearsal needs no shared folder. In Docker Desktop never add a whole drive under Settings > Resources > File sharing: with `C:\` in the list the `docker-vmm` engine refuses to start. A change there restarts every container. If Docker offers "Use a different VMM", decline, because that opens a new, empty engine. Fix the list instead.

On Linux:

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

- The `ss` line must list nothing. The last line must print 404.
- The `.env` line refuses to replace an existing file, because that would lose its owner token. If the file from docs/ai/setup/SETUP.md exists, add ATLAS_TS_HOST to it instead.
- verify.py also needs Node. Without it rely on the container tests.
- If Atlas from docs/ai/setup/SETUP.md runs, stop it first with `sudo docker compose down`, without `-v`.

**A sign-in for the phone.** The first call prints its token once. Move it to the phone through a password manager. **Enter the last line only after the test in section 4,** because it ends the sign-in, which nothing else does. To repeat this, use a new name and new request IDs.

On Windows, in the window that holds the owner token:

    $auth = @{Authorization = "Bearer $env:ATLAS_OWNER_TOKEN"}
    (Invoke-RestMethod http://127.0.0.1:8876/v1/identities -Method Post -Headers $auth -ContentType application/json -Body '{"name":"phone-trial-1","request_id":"issue-1","scopes":["read","task"]}').token
    Invoke-RestMethod http://127.0.0.1:8876/v1/identities/phone-trial-1/revoke -Method Post -Headers $auth -ContentType application/json -Body '{"request_id":"revoke-1"}'

On Linux, so that the owner token stays out of the command history:

    . ./.env
    api() { curl -sS -H @<(printf 'Authorization: Bearer %s' "$ATLAS_OWNER_TOKEN") -H 'Content-Type: application/json' "$@"; }
    api -d '{"name":"phone-trial-1","request_id":"issue-1","scopes":["read","task"]}' http://127.0.0.1:8876/v1/identities
    api -d '{"request_id":"revoke-1"}' http://127.0.0.1:8876/v1/identities/phone-trial-1/revoke

### If you installed this while it was called Relay

The portal was renamed on 30 December 2026. Nothing saved is lost. An existing relay.db stays in use under that name, without Docker as relay/relay.db, so keep it there.

- **Settings.** RELAY_ names in .env still work, and a filled ATLAS_ name wins. To switch something off remove the RELAY_ line too. These guides read ATLAS_ names, so rename them once, on Linux with `sed -i 's/^RELAY_/ATLAS_/' .env`.
- **Containers.** The old one still holds port 8876. Start with the same project name and `docker compose up --build -d --wait --remove-orphans`. Never add `-v` to a `down`.
- **Tools.** On Linux copy the backup tool again (docs/ai/setup/SETUP.md, step 12), because the older one fails. Point tasks that run watch.py at home/monitoring, once relay-monitoring. Without Docker, make `.venv` again in the atlas folder.
- **Going back.** An older version does not know atlas.db. Restore a backup under the name it expects.

## 4. Tailscale Serve and client recovery

Look at `tailscale serve status` and `tailscale funnel status` first. **Stop if** something else already uses the address. Check that only your own devices are in the Tailscale network and that HTTPS is on, which can show the computer's name in public certificate records. Never turn on Funnel or open a router port. This trial ends with Ctrl+C. On Linux put `sudo` in front:

    tailscale serve --https=443 http://127.0.0.1:8876

Then, with the phone's sign-in from section 3:

1. On the phone, turn Wi-Fi off and Tailscale on. Open the https address Serve prints.
2. Paste the phone's token into **Sandbox credential** and press **Connect / refresh**. The page forgets it when closed or reloaded.
3. Open **Work** and press **Create sample task**. Note its code, such as demo-1a2b3c4d-5e6, and its revision.
4. On the desktop open the same address, or http://127.0.0.1:8876, and sign in with the **owner** token. The same task is under Work. Press **Record sample pass** on it.
5. On the phone press **Connect / refresh**. The task shows the result. Make another on the desktop and find it on the phone.
6. Restart Atlas with `docker compose -p atlas-review restart`, or `sudo docker compose restart` in the `atlas` folder of a Linux installation. Refresh both. Everything is still there.
7. Revoke the phone's sign-in (section 3) and press **Connect / refresh** on the phone. It says that the sign-in is no longer accepted.
8. Turn Tailscale off on the phone and open the address again. It must not load.

Also check that /state answers 404, that /v1/overview refuses a request without a sign-in, that a device outside your network is kept out, that a change to an older revision is refused, and that only the owner can accept a task. If Atlas refuses the address, look at the Host and HTTPS headers of the proxy. Do not loosen the list of allowed names.

The check of the assistants (SYNC-03) is line A of [HOME.md](../human/HOME.md#a-can-each-assistant-pick-up-the-thread).

### How to switch something on or off

Each part below is off until the owner says yes. They all work the same way:

1. In the installed copy of section 6, and on Linux, add the line `NAME=on` to .env in the atlas folder. On Windows then set the file's access list again, as in section 6 step 1. For a rehearsal enter `$env:NAME = "on"` in the PowerShell window that starts Atlas, after the lines for the owner token and the Tailscale name.
2. Start with the same `docker compose` line as before, ending in `up --build -d --wait`. This is "the `up` line" below. `restart` is not enough, because it keeps the old settings.

To switch it off, remove the line, or enter `$env:NAME = ""`, and use the `up` line again.

### Face ID and Windows Hello

The switch is `ATLAS_PASSKEYS`. It works only at the https address, never at 127.0.0.1. Try it with sample data first.

1. Switch it on. `http://127.0.0.1:8876/v1/passkeys/ready` then says true.
2. On the desktop open the https address and sign in with the owner token. Open **Settings**, name the desktop under **Devices that can sign in** and press **Add this device**.
3. Press **Make a code for another device**. On the phone open the same address, choose **Add this device**, and type the code and a name.
4. From now on press **Sign in with Face ID or Windows Hello**. Reloading the page asks again.

**Remove** a lost device under Settings from another one, or with the owner token, so keep that in the password manager. If the owner token leaks, change it and also remove every device you do not know, because added devices stay.

Everyone who can unlock the device as you can sign in, and Apple may copy the passkey to your other Apple devices. Approve Windows Hello only when you just pressed a button for it, because any program can make it ask. Treat an open code like a key.

Switching it off signs out every page that used a passkey, also after you switch it on again. Limited sign-ins and agents' keys are not affected.

### Chat with ChatGPT

The switch is `ATLAS_CHAT`. What it protects is in [CHAT-01](specs/CHAT-01.md). The first use is a trial with one made-up message. Send no private text before that has gone well.

1. In ChatGPT open Settings, then Usage. Check that credits for apps are off, and note what it shows.
2. Switch it on.
3. In a browser on the computer that runs Atlas, open **Chat**, press **Continue with ChatGPT**, then the link that appears. OpenAI asks for your account and what Atlas may do. It then sends you to a page of Atlas at 127.0.0.1 port 8876, which says that ChatGPT is connected.
4. Send one made-up message. Compare ChatGPT's usage page with your note.
5. Open Chat on the phone and go on with the same conversation.

To stop, press **Sign out of ChatGPT** under **ChatGPT account**. The conversations stay in Atlas and its backups.

### Weather for Burble

The switch is `ATLAS_BURBLE_WEATHER`. While someone looks, Atlas asks Open-Meteo and aviationweather.gov. Both see the home's internet address. Open-Meteo also sees the list of drop zones, to about a kilometre, and is free for non-commercial use only. **Get the directory** asks www.fourway.org when pressed. See [BURBLE-02](specs/BURBLE-02.md).

### New job postings

The switch is `ATLAS_JOB_FETCH`. Atlas then asks job boards every 12 hours, and an employer on Workday about once a day. They see the home's internet address, the employers asked about and the search words. Which boards is in [JOB-07](specs/JOB-07.md) and [JOB-11](specs/JOB-11.md). Switched off, what was fetched stays.

Run the commands here in atlas/, with the owner's sign-in in ATLAS_OWNER_TOKEN. Without `--url` they only check the file.

1. Save the rules: `python job_search_import.py --settings FILE.json --url ADDRESS`. Add `--replace-settings` to replace rules saved before.
2. Save the lists: `python job_search_import.py --searches FILE... --url ADDRESS`. FILE is a private copy of apps/jobs/example_searches.json with every value changed, or the older app's own list and profile files, which needs `python -m pip install pyyaml`. Only the employers, the remote boards and the searches for LinkedIn and Indeed are taken from it. Add `--replace-searches` to replace lists saved before.
3. Switch it on.

Once Atlas runs, you can change the employers and the search words on the page, under **Settings** in Job Search (JOB-20), without a file. **Get the list** downloads about 35 MB from codeload.github.com, and only when it is pressed (JOB-21). Atlas keeps the result as employers-known.txt beside the database. In no backup.

**Workday employers:** see [JOB-29](specs/JOB-29.md). [JOB-28](specs/JOB-28.md), a paid service, stays off.

In a list, an employer on NEOGOV or Taleo can have a `state`, such as "OH", for a site that names only the town. A list saved before JOB-11 lost it, so save it again. An employer with its own PeopleSoft search needs `system` set to `peoplesoft` and the short link of its search as `url`.

**The list of local jobs** (JOB-22) needs a `local` part in the rules. You can make one in Job Search under **Settings**, **Local jobs** (JOB-26). To take the older app's own, `python job_search_import.py --settings FILE.json --local EXAMPLE.yaml PROFILE.yaml` writes it into FILE from the older app's config/profile.example.yaml and then the owner's profile.yaml. It only reads those two and needs PyYAML. Then save FILE as in step 1, with `--replace-settings`.

**LinkedIn and Indeed** are a switch of their own, only for the owner to turn on. Both sites forbid automated reading in their terms, and may refuse this address for a while, also in the owner's own browser. They see the home's internet address and the search words, never a sign-in. Atlas asks about once a day and stops for a day at the first refusal ([JOB-10](specs/JOB-10.md)).

1. Add the searches on the page, in Job Search under **Settings**, **Searches**. Or save lists that have a `jobspy` part, as in step 2 above. docs/ai/apps/jobs.md shows its shape. The older app's profile file has one already. Take any site but `linkedin` and `indeed` out of the copy. Lists saved before stay as they are until you give `--replace-searches` too.
2. Name one more Compose file. In .env, add `;compose.words.yaml` to the end of the line `COMPOSE_FILE=` (on Linux `:compose.words.yaml`), with `ATLAS_JOB_FETCH=on` in the same file, and use the same `up` line. That starts the reading program in a container of its own called words, without network, data or sign-in of Atlas's. `docker compose ps` then shows two containers. The new one uses up to 384 MB while it reads.

To switch it off, take the file out of that line again and use the `up` line with `--remove-orphans` at the end. What was found stays.

**Before going back to an older version of Atlas,** save the rules or lists without what it refuses. After a restore check again, because the copy that is put back may hold them.

| Older than | Take out | Otherwise |
|---|---|---|
| JOB-27 | With Atlas stopped: `ALTER TABLE job_dropped DROP COLUMN why`, and the same for `about` | A site whose postings it drops fails |
| JOB-22 | `local` in the rules | It fetches nothing |
| JOB-10 | `jobspy` in the lists. First switch LinkedIn and Indeed off as above | It fetches nothing. Docker misses compose.words.yaml and starts nothing |
| JOB-09 v4 (PR 59) | `left_out` in the rules' `rating` part | It fetches, but rates nothing |
| JOB-09 v3 (PR 53) | Also `rarity`, and fractions in `tiers` | It fetches, but rates nothing |
| PR 29 (commit 93135364) | The whole `rating` part | It fetches nothing |

Local jobs that Atlas found stay. If the older app's next copy is then refused because of them, import it once with `--update`.

## 5. Stop and rollback

**To stop the rehearsal,** press Ctrl+C in the Serve window, look at `tailscale serve status`, and run `docker compose -p atlas-review down`, never with `-v` (with `sudo` on Linux). Check that the other apps and their data are unchanged.

**Older code cannot open a newer database.** It answers 500. So back up before every upgrade, and to go back restore that backup together with the older code. What was recorded after the upgrade is lost.

**Before an app moves to Atlas** all of this is needed: the hosted checks passed on the exact commit, `python verify.py --browser` passed on it where restic is installed, because the hosted checks skip the encrypted restore, an independent review, the Docker and phone checks above, proven backups, and a plan for that app to compare and go back. Move one app at a time, with one writer, and freeze changes during the switch. If something differs, stop the new writer, keep its data, bring its new records over and put the original back. Each move needs its own yes.

## 6. Installed on the desktop

After the owner says yes, Atlas can stay on the desktop beside the other apps. It starts empty, with a project and volume of its own and the practice screens hidden. Put the copies on a second, healthy disk.

1. Clone main to C:\Atlas and note the commit. Make `C:\Atlas\atlas\.env`, which Git ignores, with these lines. Keep the owner token in the password manager too:

        COMPOSE_FILE=compose.yaml;compose.desktop.yaml;compose.installed.yaml
        ATLAS_OWNER_TOKEN=(40 or more letters and digits)
        ATLAS_TS_HOST=(the desktop's Tailscale name)

   **After every change to this file by hand, set its access list again,** because many editors write a new file that others on this computer can read:

        icacls C:\Atlas\atlas\.env /inheritance:r /grant:r "$($env:USERNAME):F" "*S-1-5-18:F" "*S-1-5-32-544:F"

   The last two are SYSTEM and Administrators. `icacls C:\Atlas\atlas\.env` must then list only those three.
2. In `C:\Atlas\atlas`, where every `docker compose` line below belongs too: `docker compose up --build -d --wait`, then `docker compose ps`. The project is called atlas, and its data is in the volume atlas_state.
3. Give it its private address, which stays after a restart: `tailscale serve --bg --https=443 http://127.0.0.1:8876`. Check `tailscale serve status` before and after. The other routes must not change, and nothing may say Funnel.
4. Go to `C:\Atlas`, where every `python install` line below belongs. Make a copy on another disk and test a restore: `python install/desktop_backup.py run D:\AtlasBackup`, then the same with `drill`. Then let Windows do both. The first looks every hour and makes a copy only when the newest is 20 hours old. The second tests a restore once a week.

        $can = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
        $do = New-ScheduledTaskAction -Execute pythonw.exe -Argument '"C:\Atlas\install\desktop_backup.py" run "D:\AtlasBackup" --unless-newer 20'
        $hourly = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Hours 1)
        Register-ScheduledTask "Atlas backup" -Action $do -Trigger $hourly -Settings $can -Force
        $do = New-ScheduledTaskAction -Execute pythonw.exe -Argument '"C:\Atlas\install\desktop_backup.py" drill "D:\AtlasBackup"'
        Register-ScheduledTask "Atlas restore test" -Action $do -Trigger (New-ScheduledTaskTrigger -Weekly -DaysOfWeek Sunday -At 12pm) -Settings $can -Force

   After a night off, a missed copy is made within an hour of Docker being ready. A run that finds Docker still starting writes one failed line to `D:\AtlasBackup\log.jsonl`, and the next hour tries again. `python install/desktop_backup.py status D:\AtlasBackup` says how old the newest copy is and fails after 48 hours. To undo: `Unregister-ScheduledTask "Atlas backup"` and `Unregister-ScheduledTask "Atlas restore test"`. The copies stay.
5. Start Docker from Windows or the Start menu. Started from an assistant's terminal, it ends with that program. Atlas runs only while you are signed in to Windows.

**To update by hand** (section 13 does it by itself): `run` a backup, note the commit, `git pull --ff-only`, then step 2 again.

**To go back:**

1. Switch automatic updates off, and look at the end of [New job postings](#new-job-postings) for what an older version refuses.
2. `docker compose down`, check out the old commit, then `docker compose build`.
3. `python install/desktop_backup.py restore D:\AtlasBackup`. It puts the newest copy back. If one was made since the update, name the last one dated before it (marked `.before-update`) with `--copy atlas-DATE.db`, because older code cannot open newer data.
4. `docker compose up -d --wait`. Before the next update by hand, enter `git switch main`.

**What a restore does.** What was recorded since the copy is lost. Every limited sign-in and every device with a passkey is signed out, and providers, agents and automatic updates are off, so nothing you removed since can come back. Sign in with the owner token and add them again. The replaced file stays in the volume as before-restore-DATE.db. If a restore is interrupted, run it again: the old or the new database is in place at every moment.

**To stop:** `docker compose down`, never with `-v`, which deletes the data, and `tailscale serve --https=443 off`.

These copies are not encrypted and are lost with the computer. Before Atlas replaces an app, do section 7 and finish step 7 of [HOME.md](../human/HOME.md).

## 7. A copy in Google Drive

A simple way to keep a copy away from the computer. **It is not encrypted.** Anyone who gets into that Google account can read everything Atlas holds, so keep its two-step sign-in on. [An encrypted copy](#an-encrypted-copy-in-google-drive) takes more setting up.

1. Open the backup folder's properties and leave only yourself, Administrators and SYSTEM under Security. Then `run` one backup to see that it still works.
2. Install [Google Drive for desktop](https://www.google.com/drive/download/) and sign in. Under **Settings**, **Preferences**, **Folders from your computer**, add `D:\AtlasBackup` with **Sync with Google Drive**.
3. On the Google Drive website open **Computers**, then this PC. The newest `atlas-DATE.db` and its `.json` must both be there. Download the pair into a new folder and run `python install/desktop_backup.py drill` with that folder. `"matches": true` means that the copy in Google works.
4. Copies of other apps can go beside them, but never passwords, connection files or the live data of a running app.

**The folder is mirrored both ways.** Never delete or change anything under **Computers** on the website, because that can remove the copy on this computer too. Only a copy the account cannot reach, such as one on a disk you unplug, protects you from somebody who gets into it.

**When this computer is lost,** the Google sign-in is enough. Download the newest pair and restore it into a new Atlas as in section 6. The connection to the bank and the sign-in to ChatGPT are not in the copy, and limited sign-ins and passkeys do not survive a restore, so set them up again.

**To hear when a copy does not arrive,** set up [home/monitoring/drive_watch.gs](../../home/monitoring/drive_watch.gs) by the steps at its top, with its FOLDER set to AtlasBackup. Status only shows that the Drive app runs.

### An encrypted copy in Google Drive

Only with the owner's yes. install/offsite_backup.py encrypts each finished copy with [restic](https://restic.net) and sends it with [rclone](https://rclone.org). It has not run with Google or on Windows yet, so the steps below are its first test there. The other copies go on.

**The password is the only key.** Nobody can reset it, and without it the copies are worthless. Keep it in your password manager and on paper somewhere safe. Never put it in Google Drive, a chat or this repository. This computer also has it in a file only you can read, so that the copy runs by itself.

1. **Password.** In your password manager make an entry "Atlas encrypted backup" with a new password of 6 or more random words, or 30 characters. Use plain letters, digits and signs, no accents.
2. **Programs.** `winget install --id restic.restic -e`, then `winget install --id Rclone.Rclone -e`. Open a new PowerShell window. `restic version` must say 0.17.1 or later.
3. **Your own Google connection.** rclone's shared one stops working in 2026.
   - In the [Google Cloud console](https://console.cloud.google.com/), signed in to the account that holds the Drive, make a project "Atlas backup" and enable the **Google Drive API**. It costs nothing and needs no card.
   - Set up the consent screen with audience **External**. Under **Audience** press **Publish app**: left in testing, the connection ends every week. It may want a home page and a privacy page first.
   - Create an OAuth client of type **Desktop app**, and keep its ID and secret in the password manager. Google shows the copies only to the client that made them, so never make another for the same copies.
   - [rclone's guide](https://rclone.org/drive/#making-your-own-client-id) has each screen. Leave out its step that adds scopes.
4. **Connect.** The last line opens the browser. A warning that the app is not verified is fine, because it is your own. It must ask only for files that the app itself makes.

        New-Item -ItemType Directory -Force $HOME\AtlasOffsite | Out-Null
        $id = Read-Host "Client ID"
        $word = Read-Host "Client secret"
        rclone config create atlas-drive drive scope=drive.file "client_id=$id" "client_secret=$word" --config $HOME\AtlasOffsite\rclone.conf | Out-Null

5. **First copy.** In `C:\Atlas`. `init` asks for the password twice: copy it from the password manager both times. `drill --ask` brings the copy back from Google with the password you paste, and must say `"matches": true`.

        python install/offsite_backup.py init
        python install/offsite_backup.py run D:\AtlasBackup
        python install/offsite_backup.py drill --ask

6. **As if the computer were gone.** On the Google Drive website download the folder `AtlasEncrypted`. Unpack all its zips into one folder. Below name the folder that itself holds `config`, `data`, `keys` and `snapshots`. Use the password from the paper this time:

        python install/offsite_backup.py fetch $HOME\AtlasRebuild --repository $HOME\Downloads\AtlasEncrypted --ask

   Then go on at step 3 of [the rebuild](#try-the-rebuild-beside-the-running-atlas). Its last step also says to delete `AtlasRebuild`, which holds your records unencrypted.
7. **By itself.** The first task looks every hour whether a new copy is waiting. The second tests a restore about once a week, and again the next day if it failed.

        $can = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 4)
        $do = New-ScheduledTaskAction -Execute pythonw.exe -Argument '"C:\Atlas\install\offsite_backup.py" run "D:\AtlasBackup"'
        Register-ScheduledTask "Atlas encrypted copy" -Action $do -Trigger (New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Hours 1)) -Settings $can -Force
        $do = New-ScheduledTaskAction -Execute pythonw.exe -Argument '"C:\Atlas\install\offsite_backup.py" drill --every 6.5'
        Register-ScheduledTask "Atlas encrypted copy test" -Action $do -Trigger (New-ScheduledTaskTrigger -Daily -At 1pm) -Settings $can -Force

8. **On Status.** Add `--offsite` to the end of the arguments of the task in section 9 step 4. Status then lists `encrypted-copy`, as a problem when nothing new has arrived for 48 hours, a restore test failed, or none has passed for two weeks.
9. **Only after a week without a problem, and with the owner's yes,** end the unencrypted folder in Google Drive. First stop syncing `D:\AtlasBackup` in the Drive app's settings. Check that the copies are still on D:. Then delete the folder under **Computers** on the website, and empty the trash there.

`python install/offsite_backup.py status` lists the copies in Google. `$HOME\AtlasOffsite\log.jsonl` says how each run ended. If the log says that Google no longer accepts the connection, run `rclone config reconnect atlas-drive: --config $HOME\AtlasOffsite\rclone.conf`.

To stop: `Unregister-ScheduledTask "Atlas encrypted copy"`, the same with `"Atlas encrypted copy test"`, and take the option from step 8 out again. The copies in Google stay.

**When this computer is lost** you need the Google sign-in and the password, nothing else from the old computer.

1. On the new one install Git, Python 3.12 or later, Docker Desktop and restic. Install Atlas as in section 6, steps 1 to 3, with a new owner token.
2. Download and unpack `AtlasEncrypted` and run the `fetch` line in `C:\Atlas`, as in step 6 above. It must say `"matches": true`.
3. In `C:\Atlas\atlas` enter `docker compose down`. In `C:\Atlas` enter `python install/desktop_backup.py restore $HOME\AtlasRebuild`. Then `docker compose up -d --wait` in `C:\Atlas\atlas`.
4. Sign in with the new owner token and look through your records. Only then delete `AtlasRebuild` and the zip.
5. To send copies from the new computer, do steps 2 and 4 of the set-up with the **same** client ID and secret from the password manager, then `init`. It must say `connected to the copies already there`. If it says that a new place will be made, stop with Ctrl and C. Then do steps 7 and 8 again, or nothing is sent and Status does not watch it.

**If the computer was stolen or somebody may have had your Windows account,** they may have the password and the connection too. Do this in place of step 5:

1. Change the Google password and remove the app under your Google account's connections.
2. On the Google Drive website rename `AtlasEncrypted` to `AtlasEncrypted-old`. In `$HOME\AtlasOffsite` rename `password` to `password-old` and `log.jsonl` to `log-old.jsonl`.
3. Make a new password and connect again with step 4 of the set-up. Then run the three lines of its step 5. This time `init` rightly says that a new place will be made.
4. Keep the old password until you delete the old folder.

### Try the rebuild beside the running Atlas

This restores a copy into a second Atlas on port 8877, with every outside connection off, and compares the two. The running Atlas is not stopped or changed.

1. In `C:\Atlas` make a fresh copy with `python install/desktop_backup.py run D:\AtlasBackup`, and wait until the Drive app has uploaded it.
2. On the Google Drive website, under **Computers**, download the newest `atlas-DATE.db` and its `.json` into a new folder `AtlasRebuild` in your own user folder. Take them out of the zip if they arrive as one.
3. Make a new owner token for the second Atlas in your password manager, 40 or more letters and digits. Enter these one at a time in PowerShell. They run in `C:\Atlas`, not in its atlas folder, and each names the second project in full, so that none can act on the running one:

        cd C:\Atlas
        $env:ATLAS_OWNER_TOKEN = (Get-Content atlas\.env) -match '^ATLAS_OWNER_TOKEN=' -replace '^ATLAS_OWNER_TOKEN=' | Select-Object -First 1
        $env:ATLAS_OTHER_TOKEN = Read-Host "Paste the new token for the rebuild"
        docker compose -p atlas-rebuild -f atlas/compose.yaml -f atlas/compose.rebuild.yaml up --build -d --wait
        docker compose -p atlas-rebuild -f atlas/compose.yaml -f atlas/compose.rebuild.yaml stop
        python install/desktop_backup.py restore $HOME\AtlasRebuild --project atlas-rebuild
        docker compose -p atlas-rebuild -f atlas/compose.yaml -f atlas/compose.rebuild.yaml up -d --wait
        python install/rebuild_check.py http://127.0.0.1:8876 http://127.0.0.1:8877

4. The last line prints `same` or `different` for six kinds of records and settings. All six should say `same`. A difference can also mean that the running Atlas changed after the copy, such as by a bank sync: start again at step 1. To look for yourself, open http://127.0.0.1:8877 and sign in with the new token.
5. Remove the second Atlas in the same window. **Type the names exactly:** `atlas_state`, without `rebuild`, is the data of the running Atlas.

        docker compose -p atlas-rebuild -f atlas/compose.yaml -f atlas/compose.rebuild.yaml down
        docker volume rm atlas-rebuild_state
        docker image rm atlas-rebuild-atlas

   If the window was closed, first enter `cd C:\Atlas` and `$env:ATLAS_OTHER_TOKEN = 'any'`, or the first line refuses. Then delete the `AtlasRebuild` folder, and any zip or file from step 2 still in Downloads, with Shift and Delete: they hold your records unencrypted. Close the window.

## 8. Show your real pull requests

**This holds for sections 8, 9 and 11 to 14 too.** Each sets up one small program, after the owner says yes and the update in section 6.

- Run the lines in PowerShell as the Windows user who runs Atlas. They never show a token.
- Each program has a folder in your user folder with its key and a log of how each run ended, and a sign-in that can only send readings.
- The `icacls` line keeps a later change to the folder away from the key file. A program refuses a key file that others on the computer can read. If it does, enter that line again. `icacls "$HOME\AtlasReader\token"`, with that program's own folder and file, then lists who has access. Only your account, Administrators and SYSTEM belong there. Take any other off with `icacls "$HOME\AtlasReader\token" /remove:g "NAME"`. Codex, for example, can add `COMPUTER\CodexSandboxUsers`.
- A restore signs every one of them out. Make each a new sign-in with a new name, such as one ending in 2.
- To take a program's access away, open **List identities** under **Settings** and revoke its name.

**This one,** linux/changes_reader.py, asks GitHub every ten minutes for the open pull requests of your public projects. It has no GitHub key, so it reads only what everybody can read ([DEV-02](specs/DEV-02.md)). While colejalexander-rgb/atlas-public is on the list, it also downloads that project's main into `$HOME\AtlasReader\atlas.git` and sends its line count for **Lines of code** ([LOC-01](SPEC.md#loc-01-v3)). That needs Git for Windows. If the log keeps saying `lines not counted`, delete that `atlas.git` folder, and the next run downloads it again.

1. Add `ATLAS_LIVE_STATUS=on` to `C:\Atlas\atlas\.env`, set its access list again (section 6 step 1), then run `docker compose up -d --wait` in that folder. Atlas now takes real readings from every sign-in with the report scope.
2. Make the reader's sign-in and name the project. The page can also do this, under **Add a limited sign-in** and **Choose the projects**:

        $owner = (Get-Content C:\Atlas\atlas\.env) -match '^ATLAS_OWNER_TOKEN=' -replace '^ATLAS_OWNER_TOKEN=' | Select-Object -First 1
        function Ask($path,$body) { $body.request_id = [guid]::NewGuid().ToString('N'); Invoke-RestMethod "http://127.0.0.1:8876/v1/$path" -Method Post -ContentType application/json -Headers @{Authorization="Bearer $owner"} -Body (ConvertTo-Json $body) }
        New-Item -ItemType Directory -Force $HOME\AtlasReader | Out-Null
        (Ask identities @{name='pull-request-reader-1'; scopes=@('report')}).token | Set-Content $HOME\AtlasReader\token -NoNewline -Encoding ascii
        icacls "$HOME\AtlasReader\token" /inheritance:d /q
        Ask changes/projects @{repo='ACCOUNT/PROJECT'}

3. Try it. The first line only names the projects. The second asks GitHub and shows the answer without sending it to Atlas.

        python C:\Atlas\linux\changes_reader.py
        python C:\Atlas\linux\changes_reader.py --live --print

4. Every ten minutes, once:

        $do = New-ScheduledTaskAction -Execute pythonw.exe -Argument '"C:\Atlas\linux\changes_reader.py" --live'
        $when = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 10)
        Register-ScheduledTask "Atlas pull requests" -Action $do -Trigger $when -Settings (New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 9))
        Start-ScheduledTask "Atlas pull requests"

   Look at `$HOME\AtlasReader\log.txt`, and compare the page with GitHub once.

To switch it off: `Disable-ScheduledTask "Atlas pull requests"`. Its sign-in is pull-request-reader-1.

## 9. Show this computer on Status

install/desktop_reporter.py sends every five minutes the processor, memory and disk use, the time since Windows started, whether Docker, Tailscale and Google Drive run, and the dates and results of the backup. It sends no file name, folder or error text. Status then shows a copy over 48 hours old, failing backups once the newest copy is over 30 hours old, and a restore test over 30 days old.

1. Do section 8 step 1, if you have not.
2. Make its sign-in:

        $owner = (Get-Content C:\Atlas\atlas\.env) -match '^ATLAS_OWNER_TOKEN=' -replace '^ATLAS_OWNER_TOKEN=' | Select-Object -First 1
        function Ask($path,$body) { $body.request_id = [guid]::NewGuid().ToString('N'); Invoke-RestMethod "http://127.0.0.1:8876/v1/$path" -Method Post -ContentType application/json -Headers @{Authorization="Bearer $owner"} -Body (ConvertTo-Json $body) }
        New-Item -ItemType Directory -Force $HOME\AtlasStatus | Out-Null
        (Ask identities @{name='status-reporter-1'; scopes=@('report')}).token | Set-Content $HOME\AtlasStatus\token -NoNewline -Encoding ascii
        icacls "$HOME\AtlasStatus\token" /inheritance:d /q

3. Try it. Name the drives to watch with `--drive`. The first line only shows the reading. The second sends it once and marks it as real.

        python C:\Atlas\install\desktop_reporter.py --backup D:\AtlasBackup --drive C:\ --drive D:\ --print
        python C:\Atlas\install\desktop_reporter.py --backup D:\AtlasBackup --drive C:\ --drive D:\ --live

4. At each sign-in and every five minutes, once:

        $do = New-ScheduledTaskAction -Execute pythonw.exe -Argument '"C:\Atlas\install\desktop_reporter.py" --live --backup "D:\AtlasBackup" --drive C:\ --drive D:\'
        $when = (New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"), (New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 5))
        Register-ScheduledTask "Atlas status" -Action $do -Trigger $when -Settings (New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 4)) -Force
        Start-ScheduledTask "Atlas status"

   Its log is `$HOME\AtlasStatus\log.txt`. **Status** now shows a computer called desktop. Remove any made-up computer there.

For 15 minutes after a start, what does not run yet is left out. With Fast Startup, Windows counts its time on through a shutdown.

To switch it off: `Disable-ScheduledTask "Atlas status"`, or `Unregister-ScheduledTask "Atlas status"` to remove it. Its sign-in is status-reporter-1. Also remove desktop on **Status**, or it stays there with no current reading.

## 10. Alerts on your iPhone

Atlas can ring on the iPhone when something breaks. It needs iOS 18.4 or later, Tailscale on the phone and the private https address of section 4. It rings for real readings only, so do [section 9](#9-show-this-computer-on-status) first.

1. In Safari on the iPhone open Atlas's https address. Press Share, which may be behind the three dots, then **Add to Home Screen**. If it shows **Open as Web App**, leave that on.
2. Open Atlas from the new icon and sign in there. If Face ID is refused, add the phone again there with a code from another device, as under [Face ID and Windows Hello](#face-id-and-windows-hello).
3. In **Settings**, under **Alerts on this phone**, press **Turn on alerts** and allow it.
4. Press **Send a test alert**. It should arrive within seconds, also with the phone locked.

A new problem rings within about a minute. The news that one is over arrives without a sound. If Apple cannot be reached, Atlas tries for six hours and then drops the notice.

**What leaves the house.** Apple's push service sees the home's internet address, and when, to which phone and how long a message was. The words are encrypted for that phone. A lock screen shows them to whoever looks: names of machines and services and what is wrong, never an amount, an employer or a posting. To hide them, choose Settings, Notifications, Atlas, Show Previews on the phone.

**If it stops,** the card says why and what to press. Turn a lost phone off from any other device on the same card.

**To undo it** press **Turn off** on the card. If you only take Atlas off the Home Screen, it forgets the phone when Apple refuses the next alert.

The keys are in push.json beside the database, in no backup. On a new computer turn alerts on again. Never copy that whole folder for a second Atlas or start a second one in it: it would ring too.

## 11. An email when this computer is off

Atlas cannot tell you that its own computer is off. [Healthchecks.io](https://healthchecks.io/pricing), free for up to 20 checks, can. install/desktop_checkin.py checks in there every five minutes, and the service sends an email when the check-ins stop.

**A night off stays quiet.** What silence means depends on the hour of the last check-in, by this computer's clock:

| Last check-in | When the email comes |
|---|---|
| From 8:00 to 20:00 | About 20 minutes later |
| From 20:00 to 8:00 | 16 hours and 20 minutes later. Off at 23:00 and on again by 15:00 the next day sends nothing |

So a power cut at night is told only the next day. Switching off or going to sleep during the day sends one email, and another when the computer is back. To change the hours, add for example `--day 9 18` to both the test and the task.

1. Make a free account at healthchecks.io with the email address you read on the phone. Add one check, or use the one already there. Name it Desktop, choose the **Simple** schedule, and set **Period** to 16 hours and **Grace Time** to 20 minutes. With other values a night off sends an email, or a daytime failure waits.
2. Copy the check's address, which begins with https://hc-ping.com/. Treat it like a password, because whoever has it can fake a check-in. Enter these one at a time, and paste the address only when the second line asks for it, because PowerShell keeps a history of what is typed as a command:

        New-Item -ItemType Directory -Force $HOME\AtlasCheckin | Out-Null
        "server=" + (Read-Host "Paste the check's address").Trim() | Set-Content $HOME\AtlasCheckin\address -Encoding ascii
        icacls "$HOME\AtlasCheckin\address" /inheritance:d /q

3. Try it. The first line sends nothing. The second checks in once, and the check on the website turns green.

        python C:\Atlas\install\desktop_checkin.py --print
        python C:\Atlas\install\desktop_checkin.py

4. At each sign-in and every five minutes, once:

        $do = New-ScheduledTaskAction -Execute pythonw.exe -Argument '"C:\Atlas\install\desktop_checkin.py"'
        $when = (New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"), (New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 5))
        Register-ScheduledTask "Atlas check-in" -Action $do -Trigger $when -Settings (New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 4)) -Force
        Start-ScheduledTask "Atlas check-in"

   Its log is `$HOME\AtlasCheckin\log.txt`.
5. Test it between 8:00 and 19:30. Enter `Disable-ScheduledTask "Atlas check-in"` and wait 25 minutes for the email. Then enter `Enable-ScheduledTask "Atlas check-in"`, and the one that says it is back follows within about five minutes.

**What the email means.** The computer is off, asleep, stuck or signed out of Windows, or the home's internet is down. It says nothing about Atlas itself.

**What leaves the house.** Healthchecks.io sees the email address of the account, the home's internet address and when the computer is on.

**To undo it:** `Unregister-ScheduledTask "Atlas check-in"`, delete the check on the website and the folder `$HOME\AtlasCheckin`. It has no sign-in in Atlas. For a longer absence press **Pause** on the check. The next check-in ends the pause.

## 12. Show what NextDNS blocked

install/nextdns_reporter.py asks NextDNS once an hour how many names it looked up and blocked, for the **Network** page. It never asks which names, and changes nothing there. Nothing rings when the counts stop.

**The key is powerful.** NextDNS describes no key that can only read, so treat this one as able to change the NextDNS account. It stays in one file on this computer, and Atlas never gets it. Never paste it into a chat or a command line.

1. Do section 8 step 1, if you have not.
2. Make an empty key file and open it. Copy or create a key under **API** on [NextDNS's account page](https://my.nextdns.io/account), paste it into the window, save and close:

        New-Item -ItemType Directory -Force $HOME\AtlasNextDNS | Out-Null
        New-Item -ItemType File $HOME\AtlasNextDNS\key | Out-Null
        icacls "$HOME\AtlasNextDNS\key" /inheritance:d /q
        notepad $HOME\AtlasNextDNS\key

3. Look at what it would send. This sends nothing. If the account has several profiles, add `--profile` and the ID from NextDNS's Setup page, here and in the lines below.

        python C:\Atlas\install\nextdns_reporter.py --print

4. Make its Atlas sign-in and send one real reading:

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

Its log is `$HOME\AtlasNextDNS\log.txt`. The counts read unknown when the last reading is over three hours old. A day's count covers the 24 hours before its last reading, so days cannot be added up. The month begins on the first, in UTC.

To switch it off: `Unregister-ScheduledTask "Atlas NextDNS"`, delete the key at NextDNS and the folder `$HOME\AtlasNextDNS`, revoke nextdns-reader-1 and press **Forget nextdns** on the Network page, which also removes its days.

## 13. Stay on the newest main

install/updater.py runs every minute and can keep the installed Atlas on the newest main. It installs only a version that GitHub's checks passed, after a backup and a trial on a copy ([UPDATE-01](specs/UPDATE-01.md)). It installs nothing until you ask in Atlas, for one update or for all.

1. Make its sign-in. The name must start with `updater-`:

        $owner = (Get-Content C:\Atlas\atlas\.env) -match '^ATLAS_OWNER_TOKEN=' -replace '^ATLAS_OWNER_TOKEN=' | Select-Object -First 1
        function Ask($path,$body) { $body.request_id = [guid]::NewGuid().ToString('N'); Invoke-RestMethod "http://127.0.0.1:8876/v1/$path" -Method Post -ContentType application/json -Headers @{Authorization="Bearer $owner"} -Body (ConvertTo-Json $body) }
        New-Item -ItemType Directory -Force $HOME\AtlasUpdater | Out-Null
        (Ask identities @{name='updater-1'; scopes=@('report')}).token | Set-Content $HOME\AtlasUpdater\token -NoNewline -Encoding ascii
        icacls "$HOME\AtlasUpdater\token" /inheritance:d /q

2. See how things stand. This changes nothing and tells Atlas nothing:

        cd C:\Atlas
        git fetch origin main
        python install/updater.py --backup D:\AtlasBackup --print

   `installed` must be the version you run, and `trouble` must be null. Otherwise `trouble` says:

   | Word | Meaning |
   |---|---|
   | `changed` | Files in C:\Atlas were changed |
   | `line` | The installed version is not an earlier version of main |
   | `github` | Main could not be looked at |
   | `image` | The code was updated but not built |

3. Every minute, once:

        $do = New-ScheduledTaskAction -Execute pythonw.exe -Argument '"C:\Atlas\install\updater.py" --backup "D:\AtlasBackup"'
        $when = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 1)
        Register-ScheduledTask "Atlas updater" -Action $do -Trigger $when -Settings (New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 2)) -Force

   `$HOME\AtlasUpdater\log.txt` has a line for each step of an update, not for each run.
4. Ask for one update and watch it: **Pull from main** under **Development** in Atlas. Without the page, `Ask updates/pull @{}` in the window of step 1 asks for the same. `Invoke-RestMethod http://127.0.0.1:8876/v1/updates -Headers @{Authorization="Bearer $owner"}` says how it went, under `report` and `last`.
5. Only when that went well, and with the owner's yes, press **Switch automatic updates on** in the same place. It then waits until Atlas is unused for five minutes, no game is on and nothing runs in it, and updates at most once an hour. The same button switches it off.

**What waits for your yes.** A version that removes stored data, one whose Compose files give more access to the computer, one that would replace your `.env`, and one that changes programs outside the container, how images are built or GitHub's checks, or adds a file Python would load in their place. The page names it and asks, for that one version. Everything else installs by itself. The updater never installs Compose settings that bring in anything from outside the checkout.

**When a version does not work** the one before comes back by itself, with its data and sign-ins. That version is not tried again by itself. The database it left stays in the volume as failed-update-DATE-1.db. The databases from before the last five updates stay as before-update-DATE.db.

**When it says that a person is needed,** an update was cut short, and too much time passed or going back failed. Nothing is changed any more. While Atlas is down neither the page nor the phone can tell you, so look at log.txt.

1. Read the last lines of log.txt and `docker compose ps`.
2. If Atlas works, delete `$HOME\AtlasUpdater\under-way.json`, and updates go on.
3. If it does not, enter `python install/updater.py --backup D:\AtlasBackup --go-back` in `C:\Atlas`. It puts back the version and the exact database from before the update, sign-ins included. What was recorded since then is set aside in a failed-update file and no longer shows. Those files are never removed by themselves.

**Going back later,** because of a fault you find yourself: switch the updates off first, or the same version returns. Then go back as section 6 says.

To remove it: `Unregister-ScheduledTask "Atlas updater"`, and revoke updater-1. After a restore the updates are off, and it needs a new sign-in such as `updater-2`.

## 14. Read the AI allowance by itself

install/allowance_reader.py asks Claude Code and Codex, signed in by you on this computer, what is left of the week and of the five hours, and when each starts again. No model is asked, so it uses none of the allowance, and it never opens their sign-in files. It has not been tried with a real account yet.

1. See what it can read. This sends nothing. Compare the figures with the account's own usage page. `--provider claude` or `--provider codex` asks only one.

        python C:\Atlas\install\allowance_reader.py --print

   "Not found" means that the command-line program is not installed for this user. The desktop app may not be enough.
2. Make its sign-in and name it for each provider. Until it is named, Atlas refuses its readings. Leave out the last line of a provider you do not want read:

        $owner = (Get-Content C:\Atlas\atlas\.env) -match '^ATLAS_OWNER_TOKEN=' -replace '^ATLAS_OWNER_TOKEN=' | Select-Object -First 1
        function Ask($path,$body) { $body.request_id = [guid]::NewGuid().ToString('N'); Invoke-RestMethod "http://127.0.0.1:8876/v1/$path" -Method Post -ContentType application/json -Headers @{Authorization="Bearer $owner"} -Body (ConvertTo-Json $body) }
        function Reader($who) { foreach ($r in (Invoke-RestMethod http://127.0.0.1:8876/v1/allowance -Headers @{Authorization="Bearer $owner"}).readers) { if ($r.provider -in $args) { Ask "allowance/$($r.provider)" @{revision=$r.revision; reader=$who} } } }
        New-Item -ItemType Directory -Force $HOME\AtlasAllowance | Out-Null
        (Ask identities @{name='allowance-reader-1'; scopes=@('report')}).token | Set-Content $HOME\AtlasAllowance\token -NoNewline -Encoding ascii
        icacls "$HOME\AtlasAllowance\token" /inheritance:d /q
        Reader 'allowance-reader-1' claude
        Reader 'allowance-reader-1' codex

3. Send one, then look at **Usage** in Atlas:

        python C:\Atlas\install\allowance_reader.py

4. Every 20 minutes, once. To read only one, write `--provider claude` after the inner closing quote:

        $do = New-ScheduledTaskAction -Execute pythonw.exe -Argument '"C:\Atlas\install\allowance_reader.py"'
        $when = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 20)
        Register-ScheduledTask "Atlas allowance" -Action $do -Trigger $when -Settings (New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 5)) -Force

   Its log is `$HOME\AtlasAllowance\log.txt`. After an hour without a reading the fuel gauge, when it is on, holds agents back. You can still type a reading in.

To switch it off: `Unregister-ScheduledTask "Atlas allowance"`, then in step 2's window `Reader $null claude codex`, and revoke allowance-reader-1.

## 15. Let agents work with Claude

After the owner says yes, a Software Developer and a Code Reviewer can do small jobs on Atlas's own code with the real Claude, inside your plan. One program does the whole setup in one sitting of about half an hour, most of it waiting. It says each step first and asks before anything is switched on. The rules are in [TEAM-03](specs/TEAM-03.md).

1. In Docker Desktop open Settings, Resources, set **Memory limit** to **4 GB** and press **Apply & restart**. Wait until Atlas opens again.
2. Open `C:\Atlas\install` and double-click **Connect-Agents.cmd**. The first time it builds the sandbox, which can take a quarter of an hour.
3. When it shows an address, open it, sign in with the Claude subscription, allow it, and paste the code back into the window. Nobody else types that code.
4. If Claude Code is not on Windows yet it asks to install it, and then opens the browser for a second sign-in. The first sign-in can only ask Claude. The second lets Atlas see how much of your week is left, and without that figure nothing real starts. Compare the figure it shows with your usage page.
5. Check that extra paid usage is off in the account's settings, then type `yes`. The first job starts by itself. Watch it under **Agents**.

If it stops, it says what is missing. Put that right and double-click it again: what is done stays done. After a restore do the same, because a restore signs the loop out. It asks for your `yes` again. When Atlas says that Claude did not take the sign-in, `python install/connect_agents.py --sign-in` makes a new one.

`python install/connect_agents.py --look` says how things stand, also when an update of Atlas needs step 2 once more. **Stop all work** in Atlas ends what runs at once. `python install/connect_agents.py --off` takes everything back. To end the sign-in at Claude as well, remove it in the account's settings on claude.ai.

Each result waits for you in Atlas. Nothing goes to GitHub by itself before section 16. The first job tries version 1 of the Software Developer. Once you approved it, press **Use** at that version, or later jobs run without its instructions. The Code Reviewer works by its fixed words until you ask for an opinion with its version 1 on a finished job and put that in use.

A large ticket can get a design before anything is built ([LINE-02](specs/LINE-02.md)). Add the agent for it on the Agents page yourself, called Software Architect, with the text of `install/agents/software-architect.txt` as its first version. If you had it, save the text again. When you approve a ticket, choose **Have a design written first**, that agent and `design` as the test of the design. You read the design in Atlas, and the Software Developer starts only after you accepted it.

A Test Engineer can write the tests before the work, so that the agent that does it is not the one that judges it ([LINE-03](specs/LINE-03.md)). Add that agent the same way, with the text of `install/agents/test-engineer.txt`. When you approve a ticket, choose **Have another agent write the tests first**, that agent and `ticket`. Those tests go on to the Software Developer once their review approves them, without asking you. The finished work still waits for you.

## 16. Let accepted work become a pull request

After your yes, a result that you accept in Atlas becomes a pull request at GitHub within about two minutes. A small program without AI opens it. It never merges. The rules are in [LINE-04](specs/LINE-04.md).

1. Atlas searches everything for your private words before it leaves. They must be in a text file here, one a line.
2. Open `C:\Atlas\install` and double-click **Connect-GitHub.cmd**. It offers the list it finds in your user folder, or asks for the file.
3. It shows a page of GitHub and what to choose there: **atlas-public** alone, **Contents** and **Pull requests** on read and write, nothing else. Make the key, copy it and paste it into the window. It stays hidden, and nobody else should see it.
4. Type `yes`. What you accepted before is not sent, unless you press **Send it to GitHub** at that job under **Development**.

`python install/connect_github.py --look` says how things stand. `--key` takes a new key when the old one ended, `--words FILE` a newer list, and `--off` takes everything back except the list. After a restore double-click it again. On Linux, installed as in section 6 with `:` between the files, run `sudo python3 install/connect_github.py` instead.

Reference https://tailscale.com/docs/reference/tailscale-cli/serve

## 17. A model on the desktop

[LOCAL-01](specs/LOCAL-01.md). Atlas runs on the server and the model on the Windows desktop. Do this after the server has the update, with the owner's yes. About 35 GB on `C:` and half an hour, most of it downloading. Nothing costs money.

Run the desktop's lines in PowerShell as the user who plays. Both computers need Tailscale. `tailscale ip -4` on each gives the two addresses below, `DESKTOP` and `SERVER`.

1. The code and the server program (31 MB, llama.cpp b13806, MIT):

        New-Item -ItemType Directory -Force $HOME\AtlasModel | Out-Null
        cd $HOME\AtlasModel
        git clone https://github.com/colejalexander-rgb/atlas-public code
        curl.exe -L -o llama.zip https://github.com/ggml-org/llama.cpp/releases/download/b13806/llama-b13806-bin-win-vulkan-x64.zip
        (Get-FileHash llama.zip).Hash -eq 'cad0fecb890914a5e32cf04291d42978d59bf6d82bf71a3013f842336313378e'
        Expand-Archive llama.zip llama

2. The model (Qwen4-35B-A3B, Apache 2.0) in two files, 13.4 GB and 21.8 GB. The second is read from the disk, so it belongs on the fast one. Each check must say `True`.

        $from = 'https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF/resolve/main'
        curl.exe -L -C - -o model-00001-of-00002.gguf "$from/Qwen4-35B-A3B-GSQ-RCO-IQ2_S-00001-of-00002.gguf"
        curl.exe -L -C - -o model-00002-of-00002.gguf "$from/ngram/Qwen4-35B-A3B-ngram-Q8_0.gguf"
        (Get-FileHash model-00001-of-00002.gguf).Hash -eq 'd7d93422aa6c6dc9b98aec2e641f4d623c01345e51a7252056694c794e09af11'
        (Get-FileHash model-00002-of-00002.gguf).Hash -eq '537fac733dd303202d4d13e517fd27eb0726b4e6452a45ae6540fa5db067ba0e'

3. A key for the model server, and the settings. Put the desktop's and the server's names in place of the capitals:

        -join ((1..32) | % { '{0:x2}' -f [Security.Cryptography.RandomNumberGenerator]::GetInt32(256) }) | Set-Content key -NoNewline -Encoding ascii
        @{atlas='https://SERVER-NAME.TAILNET.ts.net'; host='DESKTOP'; name='qwen4-35b'; server="$HOME\AtlasModel\llama\llama-server.exe"; model="$HOME\AtlasModel\model-00001-of-00002.gguf"} | ConvertTo-Json | Set-Content config.json

4. In Atlas, under **Settings**, add a limited sign-in named `model-host` with **report** only. Save it in `$HOME\AtlasModel\token`, then set who may read both secrets:

        icacls key /inheritance:d /q
        icacls token /inheritance:d /q

5. The firewall, in PowerShell **as administrator**, before the model first starts, so that Windows does not ask. The second command prints one more rule. Run that too.

        New-NetFirewallRule -DisplayName "Atlas model: the server" -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8878 -RemoteAddress SERVER -Program "$HOME\AtlasModel\llama\llama-server.exe"
        python $HOME\AtlasModel\code\install\model_host.py --firewall SERVER

6. Look, then have it start at sign-in:

        python $HOME\AtlasModel\code\install\model_host.py --check
        $do = New-ScheduledTaskAction -Execute pythonw.exe -Argument "`"$HOME\AtlasModel\code\install\model_host.py`""
        $how = New-ScheduledTaskSettingsSet -ExecutionTimeLimit 0 -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -AllowStartIfOnBatteries
        Register-ScheduledTask -TaskName "Atlas model" -Action $do -Settings $how -Trigger (New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME)
        Start-ScheduledTask -TaskName "Atlas model"

7. On the server, add `ATLAS_MODEL_URL=http://DESKTOP:8878` and `ATLAS_MODEL_KEY=` with the text of the desktop's `key` file to Atlas's `.env`, keep the file readable by its owner only, and run `docker compose up -d --wait` in the folder Atlas runs from. Do not paste the key into a chat.
8. In Atlas, open **Settings**, press **Switch on** under **My PC's model**, and write to **My PC** in the chat. The first answer takes a minute while the model loads. Then start a game: within half a minute the state reads **Waiting for a game to end** and Task Manager shows the card's memory free.
9. The trial on made-up records, with no game running. Add `--show` to read the answers. The second line compares a model already in Ollama.

        python $HOME\AtlasModel\code\install\model_trial.py
        python $HOME\AtlasModel\code\install\model_trial.py --url http://127.0.0.1:11434 --model gpt-oss:20b

**Update** the helper with `git -C $HOME\AtlasModel\code pull`, then stop and start the task. It does not update itself.

**The way back.** Switch it off in Atlas. Then on the desktop: `Unregister-ScheduledTask "Atlas model"`, end `pythonw.exe` and `llama-server.exe` in Task Manager, and as administrator `Remove-NetFirewallRule -DisplayName "Atlas model*"`. Delete `$HOME\AtlasModel`. On the server remove the two `.env` lines and revoke `model-host` under **List identities**.

