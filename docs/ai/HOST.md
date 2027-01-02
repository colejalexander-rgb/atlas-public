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

A practice copy with made-up data, never on the computer of the live Atlas, and never with a key in use. Port 8876 must be free. From a fresh clone:

    (umask 077; set -C; python3 -c 'import secrets; print("ATLAS_OWNER_TOKEN="+secrets.token_urlsafe(32))' > .env)
    sudo docker compose -p atlas-review build atlas
    sudo docker compose -p atlas-review run --rm --no-deps atlas python -m unittest -v
    sudo docker compose -p atlas-review up -d --wait
    curl -f http://127.0.0.1:8876/v1/health
    curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8876/state

The last line must print 404. The `.env` line refuses to replace a file, which would lose its token. In PowerShell enter `$env:ATLAS_OWNER_TOKEN = Read-Host "Paste the owner token"` in its place, leave out `sudo` and use `curl.exe`.

- Keep Atlas on 127.0.0.1: it trusts the headers of whatever reaches it.
- On a computer that runs other apps use `-f atlas/compose.yaml -f atlas/compose.desktop.yaml` in place of `-p atlas-review`. That adds limits and a project and volume of its own.
- Stop it with `down`, never with `-v`, which deletes the data.

## 4. Tailscale Serve and client recovery

Tailscale is the only way in from outside. Never turn on Funnel or open a router port. Look first, and **stop if** something else uses the address:

    tailscale serve status && tailscale funnel status
    sudo tailscale serve --bg --https=443 http://127.0.0.1:8876

It stays after a restart. `sudo tailscale serve --https=443 off` stops it. Atlas answers only at the name in `ATLAS_TS_HOST`. If refused, check the proxy's Host and HTTPS headers rather than loosen the allowed names. HTTPS can put the computer's name in public certificate records.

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

**Remove** a lost device under Settings, with another device or the owner token, which belongs in the password manager. If the token leaks, change it and remove unknown devices. Whoever can unlock a device can sign in, and Apple may copy the passkey to your other devices. Approve Windows Hello only after your own press. Treat an open code like a key. Switching passkeys off signs out every page that used one, for good.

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

Change employers, searches and local jobs in Job Search under **Settings**. Files are only for the first time or after a loss. Run these in atlas/ of a checkout, with the owner's sign-in in ATLAS_OWNER_TOKEN. Without `--url` they only check the file:

    python job_search_import.py --settings FILE.json --url ADDRESS
    python job_search_import.py --searches FILE... --url ADDRESS

- FILE for the searches is a private copy of apps/jobs/example_searches.json with every value changed. [jobs.md](apps/jobs.md) shows the shapes.
- Add `--replace-settings` or `--replace-searches` to replace what was saved before.
- `--settings FILE.json --local EXAMPLE.yaml PROFILE.yaml` writes the older app's list of local jobs into FILE. It only reads those two and needs PyYAML.
- **Get the list** downloads about 35 MB from codeload.github.com, only when pressed. The result is in no backup.

**LinkedIn and Indeed** are a switch only the owner turns on. Both forbid automated reading and may refuse this address for a while, also in the owner's browser. Atlas asks about once a day without a sign-in and stops for a day at a refusal. Add `:compose.words.yaml` to the end of the line `COMPOSE_FILE=` in .env, with `ATLAS_JOB_FETCH=on` in the same file, and use the `up` line. The reading program gets a container of its own, without network, data or sign-in. To switch it off take the file out again and use the `up` line with `--remove-orphans`.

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

Start only the timers that were on. It takes the newest copy or the one `--copy atlas-DATE.db` names. If it is interrupted, run it again: the old or the new database is in place at every moment. The replaced file stays in the volume as before-restore-DATE.db.

**To go back to an older version** also check out its commit with `sudo -u atlas-updater git -C /srv/atlas checkout COMMIT` and `sudo docker compose build`, before the restore. Use a copy from before the update. The updater's own are in /var/lib/atlas-updater/AtlasUpdater/backups, marked `.before-update`. Switch automatic updates off first, or the same version returns. Run `sudo -u atlas-updater git -C /srv/atlas switch main` before the next update.

**What a restore does, always.** It loses what was recorded since the copy, signs out every limited sign-in and device, and switches providers, agents and automatic updates off. Sign in with the owner token, add the devices again and give each program a new sign-in. Bank and ChatGPT connections and alert keys are in no copy. A copy that holds a trigger or a view is refused, because Atlas makes none.

### Bring back one app

One app can go back to a copy while the others keep everything. Stop the same timers and Atlas first, then in /srv/atlas:

    sudo python3 -B install/restore_app.py /srv/atlas-backup finance --dry-run
    sudo python3 -B install/restore_app.py /srv/atlas-backup finance

The first only says how many rows would change. The other names are job-search, gigcheck, burble, food, resale and income. It refuses while Atlas runs and keeps a fresh copy of everything in before-one-app first. Going back is the same line with `--copy` and the name it gave. A copy with a table or column this version does not know is refused. Every new table of an app must be listed under that app in atlas/recovery.py, and no output may show a record. Not yet tried on the real database.

## 7. A copy in Google Drive

Every hour atlas-drive-copy copies the database to /srv/atlas-backup and sends it to Google Drive. Every day atlas-drive-drill downloads the newest and restores it as a test. [SETUP.md](setup/SETUP.md#hourly-copies-in-google-drive) sets both up and renews the Google sign-in.

**These copies are not encrypted,** by the owner's choice. Anyone who gets into that Google account can read everything Atlas holds, so keep its two-step sign-in on.

What holds for every change to them:

- A copy counts only when Google lists both files with the right size and checksum. A changed copy is never sent.
- Seven days and four weeks stay, with the copies from before the last five updates and any that hold many more records of an app. Only files with Atlas's names are ever removed.
- A copy under three quarters of the largest one removes nothing and counts as a failure, until the owner runs it once with `--accept-smaller`.
- The sign-in reaches only files that this client made. Never make another client for the same copies: Google shows them only to the first. The client and the sign-in are in a file only root reads, and are never printed.
- The timers run as root, so they run only programs that root alone can change, and refuse copies that others can read.
- Status gets dates and results only. It shows a copy over 3 hours old or a test failed or over 3 days old, and warns a day before the sign-in ends.

**A second look from outside.** [drive_watch.gs](../../home/monitoring/drive_watch.gs) runs in the owner's Google account once a day, without AI, and emails when the newest whole copy is over 48 hours old, missing or much smaller. With no trouble it writes once a month, so a missing monthly email means that it stopped. It reads names, sizes and times only. It cannot tell whether a copy can be restored: the daily test does.

**When the server is lost,** the Google sign-in is enough. Download the newest `atlas-DATE.db` and its `.json` from the folder AtlasCopies into a new folder. Install Atlas on another computer by [SETUP.md](setup/SETUP.md), stop it, run `desktop_backup.py restore` with that folder, and start it. Or take [the way back](setup/WAY-BACK.md). Then delete the folder, because it holds your records unencrypted.

### An encrypted copy in Google Drive

Built, set aside and only with the owner's yes, install/offsite_backup.py encrypts each finished copy with [restic](https://restic.net) and sends it with [rclone](https://rclone.org). It has not run with the real Google. `linux/backup.py` does the same to a disk or share ([SETUP.md](setup/SETUP.md#12-encrypted-backup-and-a-restore-test)).

**The password is the only key**, and nobody can reset it: without it the copies are worthless. Use 20 or more plain characters, and keep it in the password manager and on paper, never in Google Drive, a chat or this repository. The server holds it too, so it does not protect from whoever controls the server.

**Your own Google client,** which the plain copies need too:

1. In the [Google Cloud console](https://console.cloud.google.com/), signed in to the account that holds the Drive, make a project and enable the **Google Drive API**. It costs nothing and needs no card.
2. Set up the consent screen with audience **External**. Left in testing, the sign-in ends after 7 days. **Publish app** ends that, and may want a home page and a privacy page.
3. Create an OAuth client of type **Desktop app** and keep its ID and secret in the password manager. [rclone's guide](https://rclone.org/drive/#making-your-own-client-id) has each screen. Leave out its step that adds scopes.

Then, as root on the server: `restic version` must say 0.17.1 or later. Make the connection `atlas-drive` with `rclone config create`, scope `drive.file`, in /root/AtlasOffsite/rclone.conf. Run `python3 -B install/offsite_backup.py init`, `run /srv/atlas-backup` and `drill --ask`, which brings the copy back with the password you type and must say `"matches": true`. Prove it once more from a download alone with `fetch NEW-FOLDER --repository DOWNLOADED-FOLDER --ask`. Only then make it a timer, and end the unencrypted copies only after a week without a problem and another yes.

If the password or connection may have leaked, change the Google password, remove the app there, rename the folder AtlasEncrypted and start again with a new password.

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

Then `again down`, `docker volume rm atlas-rebuild_state`, delete COPY-FOLDER, `exit`. **Type that name exactly:** `atlas_state`, without `rebuild`, is the data of the running Atlas.

## 8. Show your real pull requests

**This holds for sections 8, 9 and 11 to 14 too.** Each is a small program outside Atlas with a sign-in that can only send readings. [SERVER.md](setup/SERVER.md) makes the sign-ins and timers.

- A program refuses a key file that others on the computer can read. Put it back with `chmod 600`.
- A restore signs every one of them out. Make each a new sign-in with the next number in its name.
- To take a program's access away, open **List identities** under **Settings** and revoke its name.
- To stop one: `sudo systemctl disable --now NAME.timer`.

linux/changes_reader.py (timer atlas-server-changes) asks GitHub every ten minutes for the open pull requests of the listed public projects, without a key, so private ones are not covered. It also downloads the main branch of atlas-public into ~/AtlasReader/atlas.git to count **Lines of code**. If the log keeps saying `lines not counted`, delete it.

Name the projects on the page under **Choose the projects**. `ATLAS_LIVE_STATUS=on` must be set, or Atlas refuses real readings. To send nothing: `python3 linux/changes_reader.py --live --print`, with `--token-file` and `--state` as the service names them. The log is ~/AtlasReader/log.txt.

## 9. Show this computer on Status

Three programs, from [SETUP.md step 13](setup/SETUP.md#13-show-the-servers-status-in-atlas) and [SERVER.md](setup/SERVER.md#network-activity). [monitoring.md](setup/monitoring.md) explains the figures.

| Program | Sends | As |
|---|---|---|
| linux/reporter.py, each minute | Processor, memory, disk, temperature, uptime, each service's use, Docker, Tailscale and the dates of the copies | A user without rights |
| linux/drive_reader.py, every five minutes | The drive's own health figures, through a file the reporter reads | The administrator, reads only |
| linux/network_reader.py, each second | What the network cards received and sent | A user without rights |

Atlas calls it linux-host. No file name, serial number or error text is sent. Without `--live` a reading is marked as sample data.

## 10. Alerts on your iPhone

Atlas can ring on the iPhone when something breaks, for real readings only. It needs iOS 18.4 or later, Tailscale and the https address of section 4.

1. In Safari open Atlas's https address. Press Share, then **Add to Home Screen**. If it shows **Open as Web App**, leave that on.
2. Open Atlas from the new icon and sign in there. If Face ID is refused, add the phone again there with a code from another device.
3. In **Settings**, under **Alerts on this phone**, press **Turn on alerts** and allow it. **Send a test alert** should arrive within seconds.

A new problem rings within about a minute, and its end arrives silently. Atlas tries Apple for six hours.

**What leaves the house.** Apple sees the home's address, and when, to which phone and how long a message was. The words are encrypted and hold no amount, employer or posting. Turn off Show Previews to hide them on the lock screen.

**To undo it** press **Turn off**, for a lost phone from any device. The keys are in push.json, in no backup, so turn alerts on again after a restore. A second Atlas on a copy of that folder would ring too.

## 11. An email when this computer is off

[Healthchecks.io](https://healthchecks.io/pricing), free for 20 checks, emails when the timer atlas-server-checkin stops checking in every five minutes.

- Any silence is a fault. The check has **Period** 5 minutes and **Grace Time** 20 minutes.
- Keep the check's address private, as it allows faked check-ins. It stays in ~/AtlasCheckin/address.
- The service sees the account's email, the home's address and when the server is on.
- The email means that the server is off or stuck, or the home's internet is down. It says nothing about Atlas itself.

Test it once: disable the timer, wait 25 minutes for the email, and enable it again. Before a planned shutdown press **Pause** on the check. The next check-in ends the pause.

## 12. Show what NextDNS blocked

install/nextdns_reporter.py asks NextDNS only for counts of lookups and blocks, for the **Network** page, and changes nothing there. **It has no timer on the server yet:** `server_timers.py` does not write one.

**The key is powerful:** NextDNS has no read-only key, so treat it as able to change the account. It stays in ~/AtlasNextDNS/key, readable by you alone, and Atlas never gets it. Never paste it into a chat or a command line.

1. Make a key under **API** on [NextDNS's account page](https://my.nextdns.io/account) and put it into that file: `umask 077; mkdir -p ~/AtlasNextDNS; nano ~/AtlasNextDNS/key`.
2. `python3 install/nextdns_reporter.py --print` shows what it would send. With several profiles add `--profile` and the ID.
3. Give it a sign-in called nextdns-reader-server-1 in ~/AtlasNextDNS/token, with the lines of [SERVER.md](setup/SERVER.md#their-sign-ins), and run it with `--live`, each hour once it has a timer.

Counts over three hours old read unknown, then a notice follows. A day's count covers 24 hours, so days cannot be added up. To undo it delete the key at NextDNS and the folder, revoke the sign-in and press **Forget nextdns**.

## 13. Stay on the newest main

install/updater.py (timer atlas-server-updater) runs every minute and keeps Atlas on the newest main. So a merge is a deployment. The switch is under **Development**: **Switch automatic updates on**, or **Pull from main** for one update.

**What it may install.** Only the newest commit of main on which GitHub's jobs portable, docker and browser all passed, and only when the installed version is an earlier commit without local changes. Skipped, missing or unreadable counts as not passed.

**When.** At most hourly, while nothing runs in Atlas and no tap, key or scroll was seen for five minutes. A press works while pages are in use, lapses after an hour and never skips checks or backup.

**What waits for your yes,** for that one version, which the page names:

- one that removes a table, a column or rows
- one whose Compose settings reach further than before. Only the keys in `HARMLESS` of the service atlas may change by themselves
- one that changes programs outside the container, a Dockerfile, .dockerignore or GitHub's workflows, or adds a file Python would load in their place
- one that would replace `.env`

Settings that bring in anything from outside the checkout are never installed, also after a yes. A change that adds or alters stored data installs by itself, and the page names the tables afterwards.

**How.** A backup, the new image, a trial start on a copy without network, then the switch and a check that it answers, still asks for a sign-in and has lost no records. If one fails, the old version returns with its database and sign-ins, and the new one is not retried by itself. The databases from before the last five updates stay in the volume as before-update-DATE.db, and what a failed version wrote as failed-update-DATE.db.

**When you change Atlas:** a setting that decides what a start clears must be added to `NEEDED` in install/updater.py in the same pull request, or the trial gives a false answer. The trial lasts two seconds. It does not see values written over in place, or rows removed later. The updater has no GitHub key and no way in from GitHub. Atlas can only say "you may" or "please".

**Not renewed:** the programs' copies in /usr/local/lib ([SERVER.md](setup/SERVER.md#after-an-update)).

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

**When it says that a person is needed,** an update was cut short and could not go back, or over 30 minutes passed. It changes nothing more.

1. Read the end of /var/lib/atlas-updater/AtlasUpdater/log.txt with `sudo tail`, and `sudo docker compose ps`.
2. If Atlas works, delete under-way.json in that folder, and updates go on.
3. If not, `updater --go-back`. It puts back the version and the database from before the update, sign-ins included. What was recorded since is set aside in a failed-update file.

**Going back later,** for a fault you find: switch updates off, then [section 6](#6-installed-on-the-server).

## 14. Read the AI allowance by itself

install/allowance_reader.py (timer atlas-server-allowance, every 20 minutes) asks Claude Code, signed in by you on the server, what is left of the week and of the five hours. It asks no model, opens no sign-in file and refuses a paid key.

1. `claude auth login` as your own user on the server.
2. `python3 install/allowance_reader.py --provider claude --print` sends nothing. Compare it with the account's usage page. "Not found" means that the command-line program is not installed for this user.
3. Make its sign-in and name it as the reader, by [SERVER.md](setup/SERVER.md#their-sign-ins). Until it is named, Atlas refuses its readings.

Without a reading for an hour, the fuel gauge, if on, holds agents back and Services calls the reader silent. Typing still works. For Codex leave out `--provider claude` and name the reader for it too.

## 15. Let agents work with Claude

**Not set up or tried on the server.** install/connect_agents.py was made for Windows, and on the server Claude Code, the settings and Docker belong to different accounts, which needs a change first. The rules for agents are in [ACTIVATION.md](ACTIVATION.md).

What it does, and what stays the same on any computer:

1. It builds the sandbox and the loop's container, which needs 4 GB for Docker, and makes the network `atlas-gate-out`.
2. The owner, and nobody else, signs Claude in twice: once only to ask it, kept in a volume of its own, and once to read what is left of the week.
3. The owner checks that extra paid usage is off, and types `yes`. Nothing real starts before that.

`--look` says how things stand, `--sign-in` makes a new sign-in, and `--off` takes everything back. **Stop all work** in Atlas ends what runs at once. After a restore run it again. To end the sign-in at Claude, remove it in the account's settings on claude.ai.

Each result waits for the owner in Atlas. The Software Architect and the Test Engineer are added by hand on the Agents page, with the texts in install/agents as their first version. An agent works without its instructions until **Use** was pressed at a version.

## 16. Let accepted work become a pull request

After your yes, a result that you accept in Atlas becomes a pull request at GitHub within about two minutes. A program without AI or Atlas data opens it and never merges.

    cd /srv/atlas && sudo python3 -B install/connect_github.py

1. It asks for your private words, one a line in a file. Nothing is sent without it, or with one of them.
2. It shows what to choose at GitHub: **atlas-public** alone, **Contents** and **Pull requests** on read and write, nothing else. Paste the new key into the window, and show it to nobody.
3. Type `yes`. What you accepted before is not sent, unless you press **Send it to GitHub** at that job under **Development**.

`--look` says how things stand, `--key` takes a new key when the old one ended, `--words FILE` a newer list, and `--off` takes everything back except the list. After a restore run it again. Where the page says Connect-GitHub.cmd, use this line.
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

