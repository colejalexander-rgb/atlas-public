# The home server

*Last edited 2 January 2027.*

Atlas runs on a Linux server at home since 1 January 2027, and only there. This page is how it is kept, switched, updated and brought back. [SETUP.md](setup/SETUP.md) takes an empty computer to this point, [SERVER.md](setup/SERVER.md) sets up the programs beside Atlas, and [HOME.md](../human/HOME.md) says what is still open. The Windows desktop is switched off and kept only as [the way back](setup/WAY-BACK.md). Never run both at once.

Programs and the page name these sections by number, so a number keeps its subject. Changing anything here needs the owner's yes for that step. Never commit host reports, copies of the database, tokens or network details.

| On the server | Where |
|---|---|
| The checkout | /srv/atlas, owned by the account `atlas-updater` |
| Settings, with the owner's key | /srv/atlas/atlas/.env, readable by its owner alone |
| The data | The Docker volume atlas_state |
| Hourly copies | /srv/atlas-backup, sent to the Google Drive folder AtlasCopies |
| Timers | `systemctl list-timers 'atlas-*'` |

Run every `docker compose` line in /srv/atlas/atlas. In the folder above it the same words start another, empty Atlas. Enter one line at a time, because a question can take the next pasted line as its answer.

## 1. Inventory before changes

Look before you touch. These only read:

    sudo docker ps -a && sudo docker volume ls
    sudo ss -ltnp
    systemctl list-timers --all
    systemctl --failed
    df -h
    sudo -u atlas-updater git -C /srv/atlas status --short
    sudo -u atlas-updater git -C /srv/atlas rev-parse HEAD

`sudo bash linux/readiness.sh` checks the hardware. Of these only that one leaves out names and serial numbers, so keep the output private. **Stop if** you cannot say who owns a service, an encryption key or the place of a backup. For another Windows computer use [install.md](setup/install.md).

## 2. Preserve live state

Before a risky change, and for any app before it moves:

1. Save uncommitted work and settings, apart from passwords and keys.
2. Back up with the app's own method. Never copy only the main file of a live SQLite database: its newest changes can be in the WAL file beside it.
3. Keep an untouched copy on separate storage, with checksums and row counts.
4. Restore into a new folder with outgoing jobs switched off, and compare counts and a few familiar tasks.

For Atlas that is `sudo systemctl start atlas-drive-copy`, then `sudo systemctl start atlas-drive-drill`, as in [section 7](#7-a-copy-in-google-drive). `python atlas/recovery.py SOURCE NEW_COPY` makes a safe file from a copy. Never start an old copy that has not been through it or through a restore: removed sign-ins would work again.

## 3. Sandbox

A practice copy with made-up data, on any computer with Docker that does not run the live Atlas. Port 8876 must be free. Never use a key or password that is really in use. From the root of a fresh clone, on Linux:

    (umask 077; set -C; python3 -c 'import secrets; print("ATLAS_OWNER_TOKEN="+secrets.token_urlsafe(32))' > .env)
    sudo docker compose -p atlas-review build atlas
    sudo docker compose -p atlas-review run --rm --no-deps atlas python -m unittest -v
    sudo docker compose -p atlas-review up -d --wait
    curl -f http://127.0.0.1:8876/v1/health
    curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8876/state

The last line must print 404. The `.env` line refuses to replace an existing file, because that would lose its owner token. In PowerShell enter `$env:ATLAS_OWNER_TOKEN = Read-Host "Paste the owner token"` in its place, leave out `sudo` and use `curl.exe`.

- Docker publishes Atlas on 127.0.0.1 only. Keep it so: Atlas trusts the headers of whatever reaches it, so only the local HTTPS proxy may.
- On a computer that runs other apps use `-f atlas/compose.yaml -f atlas/compose.desktop.yaml` in place of `-p atlas-review`. That adds limits and a project and volume of its own.
- Stop it with `down`, never with `-v`, which deletes the data.

## 4. Tailscale Serve and client recovery

Tailscale is the only way in from outside. Never turn on Funnel or open a router port. Look first, and **stop if** something else uses the address:

    tailscale serve status && tailscale funnel status
    sudo tailscale serve --bg --https=443 http://127.0.0.1:8876

It stays after a restart. `sudo tailscale serve --https=443 off` stops it. Atlas answers only at the name in `ATLAS_TS_HOST`. If it refuses the address, look at the Host and HTTPS headers of the proxy, and do not loosen the list of allowed names. Turning HTTPS on can show the computer's name in public certificate records.

After a change to the network or the sign-in, check with Wi-Fi off on the phone:

1. The https address opens, and a change made on one device reaches the other.
2. After `sudo docker compose restart` everything is still there.
3. A limited sign-in that was revoked under **Settings** is refused.
4. With Tailscale off on the phone the address does not load, and neither does it from a device outside your network.

### How to switch something on or off

Each part below is off until the owner says yes.

1. `sudo nano /srv/atlas/atlas/.env` and add the line `NAME=on`. Nano keeps the file's owner. Then `sudo stat -c '%U %a' /srv/atlas/atlas/.env` must say `atlas-updater 600`.
2. `sudo docker compose up -d --wait`. This is "the `up` line" below. `restart` is not enough, because it keeps the old settings.

To switch it off, remove the line and use the `up` line again. [SWITCHES.md](SWITCHES.md) lists every name.

### Face ID and Windows Hello

The switch is `ATLAS_PASSKEYS`. It works only at the https address, never at 127.0.0.1.

1. Sign in with the owner token. Under **Settings**, **Devices that can sign in**, name the device and press **Add this device**.
2. Press **Make a code for another device**. On the other device open the same address, choose **Add this device**, and type the code.

**Remove** a lost device under Settings from another one, or with the owner token, so keep that in the password manager. If the owner token leaks, change it and also remove every device you do not know, because added devices stay. Everyone who can unlock the device can sign in, and Apple may copy the passkey to your other Apple devices. Approve Windows Hello only when you just pressed a button for it. Treat an open code like a key. Switching passkeys off signs out every page that used one, for good.

### Chat with ChatGPT

The switch is `ATLAS_CHAT`. Check first in ChatGPT's Settings, Usage that credits for apps are off. OpenAI sends the browser back to 127.0.0.1, so make the connection through the server:

1. On a computer with a browser: `ssh -L 8876:127.0.0.1:8876 USER@SERVER`. Leave the window open and open http://127.0.0.1:8876 there.
2. In **Chat** press **Continue with ChatGPT**, then the link that appears, and allow it.
3. Send one made-up message and compare ChatGPT's usage page before you send anything private.

**Sign out of ChatGPT** under **ChatGPT account** stops it. The conversations stay in Atlas and its backups.

### Weather for Burble

The switch is `ATLAS_BURBLE_WEATHER`. While someone looks, Atlas asks Open-Meteo and aviationweather.gov. Both see the home's internet address. Open-Meteo also sees the list of drop zones, to about a kilometre, and is free for non-commercial use only. **Get the directory** asks www.fourway.org when pressed. The rules are in [burble.md](apps/burble.md).

Load boards inside Atlas have a switch on the page ([rules](apps/burble.md#load-boards)).

### New job postings

The switch is `ATLAS_JOB_FETCH`. Atlas then asks job boards every 12 hours, and an employer on Workday about once a day. They see the home's internet address, the employers asked about and the search words. Switched off, what was fetched stays. The paid service for Workday (JOB-28) stays off: leave `ATLAS_ADZUNA_ID` and `ATLAS_ADZUNA_KEY` empty.

Once Atlas runs, change employers, searches and local jobs on the page, in Job Search under **Settings**. Files are needed only the first time or after a loss. Run these in atlas/ of a checkout, with the owner's sign-in in ATLAS_OWNER_TOKEN. Without `--url` they only check the file:

    python job_search_import.py --settings FILE.json --url ADDRESS
    python job_search_import.py --searches FILE... --url ADDRESS

- FILE for the searches is a private copy of apps/jobs/example_searches.json with every value changed. [jobs.md](apps/jobs.md) shows the shapes.
- Add `--replace-settings` or `--replace-searches` to replace what was saved before.
- `--settings FILE.json --local EXAMPLE.yaml PROFILE.yaml` writes the older app's list of local jobs into FILE. It only reads those two and needs PyYAML.
- **Get the list** downloads about 35 MB from codeload.github.com, only when pressed. The result is in no backup.

**LinkedIn and Indeed** are a switch of their own, only for the owner to turn on. Both sites forbid automated reading in their terms and may refuse this address for a while, also in the owner's own browser. Atlas asks about once a day, sends no sign-in and stops for a day at the first refusal. Add `:compose.words.yaml` to the end of the line `COMPOSE_FILE=` in .env, with `ATLAS_JOB_FETCH=on` in the same file, and use the `up` line. The reading program gets a container of its own, without network, data or sign-in. To switch it off take the file out again and use the `up` line with `--remove-orphans`.

**Going back to an older Atlas** needs nothing more with the backup from before the update. An older version refuses newer records: take `local` out of the rules and `jobspy` out of the lists first, and before JOB-27 the columns `why` and `about` out of job_dropped.

## 5. Stop and rollback

**To stop Atlas:** `sudo docker compose down`, never with `-v`, and `sudo tailscale serve --https=443 off`. Switch the updater's timer off too, or it will find Atlas missing.

**Older code cannot open a newer database.** It answers 500. So back up before every upgrade, and go back with that backup together with the older code. What was recorded after it is lost.

**Before an app moves into Atlas** all of this is needed: GitHub's checks passed on the exact commit, `python verify.py --browser` passed on it where restic is installed, an independent review, proven backups, and a plan to compare and go back. Move one app at a time, with one writer, and freeze changes during the switch. If something differs, stop the new writer, keep its data, bring its new records over and put the original back. Each move and each retirement needs its own yes.

## 6. Installed on the server

[SETUP.md](setup/SETUP.md#10-atlas) installs it. The line `COMPOSE_FILE=compose.yaml:compose.desktop.yaml:compose.installed.yaml` in .env gives it the project name atlas, its limits and the page without practice screens. On Linux the files are divided by `:`.

**To update by hand** ([section 13](#13-stay-on-the-newest-main) does it by itself): make a copy, note the commit, `sudo -u atlas-updater git -C /srv/atlas pull --ff-only`, then `sudo docker compose up --build -d --wait`.

**To put a copy back:**

    sudo systemctl stop atlas-server-updater.timer atlas-drive-copy.timer
    sudo docker compose down
    cd /srv/atlas && sudo python3 -B install/desktop_backup.py restore /srv/atlas-backup
    cd atlas && sudo docker compose up -d --wait
    sudo systemctl start atlas-server-updater.timer atlas-drive-copy.timer

Start only the timers that were on. It takes the newest copy. `--copy atlas-DATE.db` names an older one. If it is interrupted, run it again: the old or the new database is in place at every moment. The replaced file stays in the volume as before-restore-DATE.db.

**To go back to an older version** also check out its commit with `sudo -u atlas-updater git -C /srv/atlas checkout COMMIT` and `sudo docker compose build`, before the restore. Use a copy from before the update. The updater's own are in /var/lib/atlas-updater/AtlasUpdater/backups, marked `.before-update`. Switch automatic updates off first, or the same version returns. Run `sudo -u atlas-updater git -C /srv/atlas switch main` before the next update.

**What a restore does, always.** What was recorded since the copy is lost. Every limited sign-in and every device is signed out, and providers, agents and automatic updates are off, so nothing you removed since can come back. Sign in with the owner token, add the devices again and give each program a new sign-in. The connections to the bank and ChatGPT and the keys for alerts are in no copy. A copy that holds a trigger or a view is refused, because Atlas makes none.

### Bring back one app

One app can go back to a copy while the others keep everything. Stop the same timers and Atlas first, then in /srv/atlas:

    sudo python3 -B install/restore_app.py /srv/atlas-backup finance --dry-run
    sudo python3 -B install/restore_app.py /srv/atlas-backup finance

The first changes nothing and says how many rows would go and come. The other names are job-search, gigcheck, burble, food, resale and income. It refuses while Atlas runs and keeps a fresh copy of everything in before-one-app first. Going back is the same line with `--copy` and the name it gave. A copy with a table or column this version does not know is refused. Every new table of an app must be listed under that app in atlas/recovery.py, and no output may show a record. Not yet tried on the real database.

## 7. A copy in Google Drive

Every hour atlas-drive-copy copies the database to /srv/atlas-backup and sends it to Google Drive. Every day atlas-drive-drill downloads the newest and restores it as a test. [SETUP.md](setup/SETUP.md#hourly-copies-in-google-drive) sets both up and renews the Google sign-in.

**These copies are not encrypted,** by the owner's choice. Anyone who gets into that Google account can read everything Atlas holds, so keep its two-step sign-in on.

What holds for every change to them:

- A copy counts only when Google lists both its files with the right size and checksum. A copy that changed since it was made is never sent.
- Seven days and four weeks stay, with the copies from before the last five updates and any that hold many more records of an app. Only files with Atlas's names are ever removed.
- A copy under three quarters of the largest one removes nothing and counts as a failure, until the owner runs it once with `--accept-smaller`.
- The sign-in reaches only files that this client made. Never make another client for the same copies: Google shows them only to the first. The client and the sign-in are in a file only root reads, and are never printed.
- The timers run as root, so they run only programs that root alone can change, and refuse copies that others can read.
- Status gets dates and results only. It shows a copy over 3 hours old, a failed test or one over 3 days old, and reminds you a day before the sign-in ends.

**A second look from outside.** [drive_watch.gs](../../home/monitoring/drive_watch.gs) runs in the owner's Google account once a day, without AI, and emails when the newest whole copy is over 48 hours old, missing or much smaller. With no trouble it writes once a month, so a missing monthly email means that it stopped. It reads names, sizes and times only. It cannot tell whether a copy can be restored: the daily test does.

**When the server is lost,** the Google sign-in is enough. Download the newest `atlas-DATE.db` and its `.json` from the folder AtlasCopies into a new folder. Install Atlas on another computer by [SETUP.md](setup/SETUP.md), stop it, run `desktop_backup.py restore` with that folder, and start it. Or take [the way back](setup/WAY-BACK.md). Then delete the folder, because it holds your records unencrypted.

### An encrypted copy in Google Drive

Built and set aside, and only with the owner's yes. install/offsite_backup.py encrypts each finished copy with [restic](https://restic.net) and sends it with [rclone](https://rclone.org). It has not run with the real Google. `linux/backup.py` does the same to a disk or share ([SETUP.md](setup/SETUP.md#12-encrypted-backup-and-a-restore-test)).

**The password is the only key.** Nobody can reset it, and without it the copies are worthless. Use 20 or more plain characters, and keep it in the password manager and on paper, never in Google Drive, a chat or this repository. It does not protect from somebody who controls the server, because the password is saved there.

**Your own Google client,** which the plain copies need too:

1. In the [Google Cloud console](https://console.cloud.google.com/), signed in to the account that holds the Drive, make a project and enable the **Google Drive API**. It costs nothing and needs no card.
2. Set up the consent screen with audience **External**. Left in testing, the sign-in ends after 7 days. **Publish app** ends that, and may want a home page and a privacy page.
3. Create an OAuth client of type **Desktop app** and keep its ID and secret in the password manager. [rclone's guide](https://rclone.org/drive/#making-your-own-client-id) has each screen. Leave out its step that adds scopes.

Then, as root on the server: `restic version` must say 0.17.1 or later. Make the connection `atlas-drive` with `rclone config create`, scope `drive.file`, in /root/AtlasOffsite/rclone.conf. Run `python3 -B install/offsite_backup.py init`, `run /srv/atlas-backup` and `drill --ask`, which brings the copy back with the password you type and must say `"matches": true`. Prove it once more from a download alone with `fetch NEW-FOLDER --repository DOWNLOADED-FOLDER --ask`. Only then make it a timer, and end the unencrypted copies only after a week without a problem and another yes.

If somebody may have had the password or the connection, change the Google password, remove the app there, rename the folder AtlasEncrypted and start again with a new password.

### Try the rebuild beside the running Atlas

This restores a copy into a second Atlas on port 8877, with every outside connection off, and compares the two. The running one is not touched. In /srv/atlas:

    sudo -s
    read -rs ATLAS_OTHER_TOKEN && export ATLAS_OTHER_TOKEN
    again() { docker compose -p atlas-rebuild -f atlas/compose.yaml -f atlas/compose.rebuild.yaml "$@"; }
    again up --build -d --wait && again stop
    python3 -B install/desktop_backup.py restore COPY-FOLDER --project atlas-rebuild
    again up -d --wait
    export ATLAS_OWNER_TOKEN=$(sed -n 's/^ATLAS_OWNER_TOKEN=//p' atlas/.env)
    python3 -B install/rebuild_check.py http://127.0.0.1:8876 http://127.0.0.1:8877

The second line waits for a new token of 40 or more letters and digits. COPY-FOLDER holds a copy and its `.json` downloaded from Google. The last line prints `same` or `different` for six kinds of records. A difference can also mean that the running Atlas changed after the copy.

Then `again down`, `docker volume rm atlas-rebuild_state`, delete COPY-FOLDER and leave the root shell with `exit`. **Type that name exactly:** `atlas_state`, without `rebuild`, is the data of the running Atlas.

## 8. Show your real pull requests

**This holds for sections 8, 9 and 11 to 14 too.** Each is a small program outside Atlas with a sign-in that can only send readings. [SERVER.md](setup/SERVER.md) makes the sign-ins and timers.

- A program refuses a key file that others on the computer can read. Put it back with `chmod 600`.
- A restore signs every one of them out. Make each a new sign-in with the next number in its name.
- To take a program's access away, open **List identities** under **Settings** and revoke its name.
- To stop one: `sudo systemctl disable --now NAME.timer`.

linux/changes_reader.py (timer atlas-server-changes) asks GitHub every ten minutes for the open pull requests of the listed public projects. It has no GitHub key, so it reads only what everybody can read. Private projects are not covered. It also downloads the main branch of atlas-public into ~/AtlasReader/atlas.git to count **Lines of code**. If the log keeps saying `lines not counted`, delete that folder.

Name the projects on the page under **Choose the projects**. `ATLAS_LIVE_STATUS=on` must be set, or Atlas refuses real readings. To look without sending anything: `python3 linux/changes_reader.py --live --print`, with `--token-file` and `--state` as the service names them. The log is ~/AtlasReader/log.txt.

## 9. Show this computer on Status

Three programs, set up by [SETUP.md step 13](setup/SETUP.md#13-show-the-servers-status-in-atlas) and [SERVER.md](setup/SERVER.md#network-activity). What each figure means is in [monitoring.md](setup/monitoring.md).

| Program | Sends | As |
|---|---|---|
| linux/reporter.py, each minute | Processor, memory, disk, temperature, uptime, each service's use, Docker, Tailscale and the dates of the copies | A user without rights |
| linux/drive_reader.py, every five minutes | The drive's own health figures, through a file the reporter reads | The administrator, reads only |
| linux/network_reader.py, each second | What the network cards received and sent | A user without rights |

The server is called linux-host there. No file name, serial number or error text is sent. Without `--live` a reading is marked as sample data.

## 10. Alerts on your iPhone

Atlas can ring on the iPhone when something breaks. It needs iOS 18.4 or later, Tailscale on the phone and the https address of section 4. It rings for real readings only.

1. In Safari open Atlas's https address. Press Share, then **Add to Home Screen**. If it shows **Open as Web App**, leave that on.
2. Open Atlas from the new icon and sign in there. If Face ID is refused, add the phone again there with a code from another device.
3. In **Settings**, under **Alerts on this phone**, press **Turn on alerts** and allow it. **Send a test alert** should arrive within seconds.

A new problem rings within about a minute. The news that one is over arrives without a sound. If Apple cannot be reached, Atlas tries for six hours and then drops the notice.

**What leaves the house.** Apple sees the home's internet address, and when, to which phone and how long a message was. The words are encrypted for that phone. They name machines and services and what is wrong, never an amount, an employer or a posting. To hide them on the lock screen, turn off Show Previews for Atlas.

**To undo it** press **Turn off** on the card, for a lost phone from any other device. The keys are in push.json beside the database, in no backup. After a restore on a new computer turn alerts on again. Never start a second Atlas on a copy of that folder: it would ring too.

## 11. An email when this computer is off

Atlas cannot tell you that its own computer is off. [Healthchecks.io](https://healthchecks.io/pricing), free for up to 20 checks, can. The timer atlas-server-checkin checks in every five minutes, and the service emails when the check-ins stop.

- The server stays on, so any silence is a fault, by day and by night. The check has **Period** 5 minutes and **Grace Time** 20 minutes.
- Whoever has the check's address can fake a check-in, so keep it private. It stays in ~/AtlasCheckin/address and is never printed or logged.
- The service sees the account's email address, the home's internet address and when the server is on. Nothing else is sent.
- The email means that the server is off or stuck, or the home's internet is down. It says nothing about Atlas itself.

Test it once: disable the timer, wait 25 minutes for the email, and enable it again. Before a planned shutdown press **Pause** on the check. The next check-in ends the pause.

## 12. Show what NextDNS blocked

install/nextdns_reporter.py asks NextDNS how many names it looked up and blocked, for the **Network** page. It never asks which names, and changes nothing there.

**The key is powerful.** NextDNS describes no key that can only read, so treat this one as able to change the account. It stays in ~/AtlasNextDNS/key, readable by you alone, and Atlas never gets it. Never paste it into a chat or a command line.

1. In /srv/atlas throughout. Make a key under **API** on [NextDNS's account page](https://my.nextdns.io/account) and put it into that file: `umask 077; mkdir -p ~/AtlasNextDNS; nano ~/AtlasNextDNS/key`.
2. `python3 install/nextdns_reporter.py --print` shows what it would send. With several profiles put the ID into ~/AtlasNextDNS/profile.
3. Paste the first four lines of [SERVER.md](setup/SERVER.md#their-sign-ins), then `save nextdns-reader-server-1 ~/AtlasNextDNS/token; umask 022`. A used name needs the next number.
4. `sudo python3 -B install/server_timers.py /etc/systemd/system nextdns && sudo systemctl daemon-reload && sudo systemctl enable --now atlas-server-nextdns.timer && sudo systemctl start atlas-server-nextdns`.

The counts read unknown when the last reading is over three hours old, and a notice follows if they stay so. A day's count covers the 24 hours before its last reading, so days cannot be added up. To undo it `sudo systemctl disable --now atlas-server-nextdns.timer`, delete the key at NextDNS and the folder, revoke the sign-in and press **Forget nextdns**.

## 13. Stay on the newest main

install/updater.py (timer atlas-server-updater) runs every minute and keeps Atlas on the newest main. A merge to main is therefore a deployment. The switch is under **Development**: **Switch automatic updates on**, or **Pull from main** for one update.

**What it may install.** Only the newest commit of main on which GitHub's jobs portable, docker and browser all passed, and only when the installed version is an earlier commit without local changes. Skipped, missing or unreadable counts as not passed.

**When.** While nobody uses a page and nothing runs in Atlas, at most once an hour. A tap, key press or scroll holds it back for about five minutes. A page that is only open does not. A press works while pages are open and lapses after an hour. It never skips the checks or the backup.

**What waits for your yes,** for that one version, which the page names:

- one that removes a table, a column or rows
- one whose Compose settings reach further than before. Only the keys in `HARMLESS` of the service atlas may change by themselves
- one that changes programs outside the container, a Dockerfile, .dockerignore or GitHub's workflows, or adds a file Python would load in their place
- one that would replace `.env`

Settings that bring in anything from outside the checkout are never installed, also after a yes. A change that adds or alters stored data installs by itself, and the page names the tables afterwards.

**How.** A backup, the new image, a trial start on a copy without network, then the switch and a check that it answers, still asks for a sign-in and has lost no records. If one fails, the version before comes back with its exact database and sign-ins, and that version is not tried again by itself. The databases from before the last five updates stay in the volume as before-update-DATE.db, and what a failed version wrote as failed-update-DATE.db.

**When you change Atlas:** a setting that decides what a start clears must be added to `NEEDED` in install/updater.py in the same pull request, or the trial gives a false answer. The trial lasts two seconds. It does not see values written over in place, or rows removed later. The updater has no GitHub key and no way in from GitHub. Atlas can only say "you may" or "please".

**What it does not renew:** the copies of programs in /usr/local/lib ([SERVER.md](setup/SERVER.md#after-an-update)).

**How things stand.** This changes nothing. `trouble` must be null:

    cd /srv/atlas
    updater() { sudo -u atlas-updater -g docker env HOME=/var/lib/atlas-updater python3 -B install/updater.py --backup /var/lib/atlas-updater/AtlasUpdater/backups "$@"; }
    updater --print

| Word | Meaning |
|---|---|
| `changed` | Files in the checkout were changed |
| `line` | The installed version is not an earlier version of main |
| `github` | Main could not be looked at |
| `image` | The code was updated but not built |

**When it says that a person is needed,** an update was cut short, and over 30 minutes passed or going back failed. Nothing is changed any more.

1. Read the end of /var/lib/atlas-updater/AtlasUpdater/log.txt with `sudo tail`, and `sudo docker compose ps`.
2. If Atlas works, delete under-way.json in that folder, and updates go on.
3. If not, `updater --go-back`. It puts back the version and the database from before the update, sign-ins included. What was recorded since is set aside in a failed-update file.

**Going back later,** because of a fault you find yourself: switch the updates off first, then [section 6](#6-installed-on-the-server).

## 14. Read the AI allowance by itself

install/allowance_reader.py (timer atlas-server-allowance, every 20 minutes) asks Claude Code, signed in by you on the server, what is left of the week and of the five hours. No model is asked, so it uses none of the allowance, and it never opens a sign-in file. It refuses to answer for a paid key.

1. `claude auth login` as your own user on the server.
2. `python3 install/allowance_reader.py --provider claude --print` sends nothing. Compare it with the account's usage page. "Not found" means that the command-line program is not installed for this user.
3. Make its sign-in and name it as the reader, by [SERVER.md](setup/SERVER.md#their-sign-ins). Until it is named, Atlas refuses its readings.

After an hour without a reading the fuel gauge, if on, holds agents back, and Services says that the reader is silent. Typing one in still works. For Codex leave out `--provider claude` and name the reader for it too.

## 15. Let agents work with Claude

**Not set up on the server, and no way has been tried there.** install/connect_agents.py was made for Windows. It also needs Claude Code for the same user who runs it, and on the server the settings and Docker belong to other accounts. Prepare that as a change of its own first. The rules for agents are in [ACTIVATION.md](ACTIVATION.md).

What it does, and what stays the same on any computer:

1. It builds the sandbox and the loop's container, which needs 4 GB for Docker, and makes the network `atlas-gate-out`.
2. The owner signs Claude in twice. The first sign-in can only ask Claude and stays in a volume that nothing else mounts. The second lets Atlas see how much of the week is left. Nobody else types the codes.
3. The owner checks that extra paid usage is off, and types `yes`. Nothing real starts before that.

`--look` says how things stand, `--sign-in` makes a new sign-in, and `--off` takes everything back. **Stop all work** in Atlas ends what runs at once. After a restore run it again. To end the sign-in at Claude, remove it in the account's settings on claude.ai.

Each result waits for the owner in Atlas. The Software Architect and the Test Engineer are added by hand on the Agents page, with the texts in install/agents as their first version. An agent works without its instructions until **Use** was pressed at a version.

## 16. Let accepted work become a pull request

After your yes, a result that you accept in Atlas becomes a pull request at GitHub within about two minutes. A small program without AI opens it, in a container with no data of Atlas. It never merges.

    cd /srv/atlas && sudo python3 -B install/connect_github.py

1. It asks for the file of your private words, one a line. Atlas searches everything for them before it leaves, and sends nothing without the list.
2. It shows a page of GitHub and what to choose there: **atlas-public** alone, **Contents** and **Pull requests** on read and write, nothing else. Make the key and paste it into the window. It stays hidden, and nobody else should see it.
3. Type `yes`. What you accepted before is not sent, unless you press **Send it to GitHub** at that job under **Development**.

`--look` says how things stand, `--key` takes a new key when the old one ended, `--words FILE` a newer list, and `--off` takes everything back except the list. After a restore run it again. Where the page says Connect-GitHub.cmd, use this line.
