# Home checklist

*Last edited 31 December 2026.*

Atlas runs on the owner's Windows desktop, beside the older apps. This page is the one order to follow, from the first look to real data. A step counts as done only when its **See** line has been seen on the real devices. Results on the owner's own computers are recorded in the private memory repository. This page has only a short summary at the end.

## Principles

- **The desktop is the host.** No separate server is planned.
- **Atlas stays portable.** It must be possible to move it to another Windows or Linux computer with one restore. [Moving to another computer](#moving-to-another-computer) says how that is kept true.
- **Gaming comes first.** The owner switches Atlas to Gaming before playing, and heavy work then waits.
- **The desktop is sometimes off.** Atlas is then unreachable, and that must break nothing at home. Lights keep their switches, the TV keeps its remote, and the house never depends on Atlas for its internet.
- **The older apps keep running** until their replacement is proven, one at a time.

## Desktop route for Claude

For the assistant doing the work. The numbered steps below have the detail.

1. Pin main, then follow [the start steps](process/MEMORY.md#start). Check open pull requests. Read the private technology and project notes for what is already done, and keep identifying evidence there. Never open outside branches in a session that holds private data.
2. Discovery only reads. Compare the Docker context, the engine actually in use and where its data is stored. Keep that engine: never switch or reset it to find out what is there. Report refused readings as unknown. Do not print environment values or raw inspection output.
3. Account for every running and stopped container, image, volume, port, scheduled task and private address, and map each writer to its data. Give every owner project a destination, parked ones included. Report gaps before changing the host.
4. Work in small reviewed pull requests, with fixtures wherever live evidence is missing. This plan authorizes nothing by itself. A deployment, a permission or security change, a paid call, a migration or a deletion needs the owner's yes for that specific operation.
5. Before Atlas takes over an app, compare both on the same input. Start with read-only health and launch links. Keep privileged work outside the portal. Each new experiment starts isolated, on made-up data, with a budget and an exit test.
6. Retire an older app only after the same results, an independent review, the owner's acceptance, a rehearsed way back and a period of normal use. Archive its history and recovery instructions. [CONTINUITY-01](SPEC.md#continuity-01-v1) has the acceptance checks.

For every pull request record base, head, test environment, expected and actual results, review, skips and next action. If access to the host is missing, go on with independent checks and name the exact missing reading.

## Get ready

Needed for the first hour:

- The Windows desktop, signed in as you
- Your password manager
- relay/home-evidence.md in the private memory repository, to write down what you see

Step 4 also needs your phone. Buy nothing.

## First command

It only reads. In an ordinary PowerShell window on the desktop:

    git clone -b main https://github.com/colejalexander-rgb/atlas-public.git C:\Atlas-check
    cd C:\Atlas-check
    powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\install\Start-AtlasPlan.ps1

If `git` is not found, install Git for Windows first. The result names the first thing to fix. You can paste it into a chat, because it holds no names, paths or addresses.

## Who does what

| Who | What |
|---|---|
| Claude or ChatGPT | Read the plan's result, explain it, prepare fixes on a branch, check a result you paste |
| You | Everything on a device, every password and every decision |
| Optional | Steps marked optional. Leaving them out blocks nothing else |

## The steps

**Hard gates** are 2, 4 and 7. Do not pass one that is not finished. Lines A and B can be done at any time, also while you wait for something else.

### 1. Clean checkout and plan

- **Who:** you, about 30 minutes
- **Before:** the desktop is on. Nothing else.
- **Do:** the first command above. Fix the one thing it names, and run it again. Its options are in [install/README.md](install/README.md).
- **See:** `"ready": true` and exit code 0. Until then `first` names what to do.
- **Record:** the commit it prints and the final result.
- **Stop if:** it says a disk is unhealthy, or an app's owner or database is unclear. Do not repair a disk.
- **Go back:** nothing to undo. Delete C:\Atlas-check if you like.
- **Resume:** run the command again.

### 2. Save what exists and prove it comes back · hard gate

- **Who:** you, with an assistant reading along. One to several hours, by number of apps
- **Before:** step 1 lists the project folders, volumes and databases.
- **Do:** [HOST.md section 2](HOST.md#2-preserve-live-state), one app at a time. Save uncommitted work in its own repository. Back up each app its own way. Restore into a new, separate folder.
- **See:** the restored copy opens and has the same number of records as the original.
- **Record:** each app, the counts, and where the copy is.
- **Stop if:** counts differ, a password is missing, or the only free place is a disk you do not trust. The old app keeps running.
- **Go back:** delete the restored test copy. The original was never changed.
- **Resume:** at the first app without a matching restore.

### 3. Docker rehearsal with sample data

- **Who:** you, about 45 minutes
- **Before:** step 1 is ready. For real apps on the same computer, step 2 is done. [Tailscale](https://tailscale.com/download) is installed on the desktop and the iPhone and signed in to the same free account, because this step asks for the desktop's Tailscale name.
- **Do:** [HOST.md section 3](HOST.md#3-sandbox), with its own project name, on this computer only.
- **See:** the container is healthy, its tests pass, and http://127.0.0.1:8876 opens.
- **Record:** the commit, `docker compose -p atlas-review ps`, and the test count.
- **Stop if:** port 8876 is taken, the build fails, or any other container changes.
- **Go back:** `docker compose -p atlas-review down`, never with `-v`.
- **Resume:** start at the build again. Repeating it makes no second copy.

### 4. Private access and recovery · hard gate

- **Who:** you, with the iPhone. About 45 minutes
- **Before:** step 3 runs. Tailscale is connected on both devices.
- **Do:** [HOST.md section 4](HOST.md#4-tailscale-serve-and-client-recovery). Turn off Wi-Fi on the phone for the test.
- **See:** the same task on phone and desktop, a change on each reaching the other, a revoked sign-in refused, and everything still there after a restart.
- **Record:** pass or fail for each of those four.
- **Stop if:** any device outside your Tailscale network can open the page.
- **Go back:** press Ctrl+C in the Serve window. [HOST.md section 5](HOST.md#5-stop-and-rollback) stops the rest.
- **Resume:** at the first of the four that has not passed.

### 5. Install Atlas to stay

- **Who:** you or an assistant with your yes, about 45 minutes
- **Before:** step 4 has passed, and the rehearsal is stopped.
- **Do:** [HOST.md section 6](HOST.md#6-installed-on-the-desktop). It gives Atlas its own project, volume, private address and about one copy a day. It starts empty.
- **See:** `docker compose ps` says healthy, the private address opens on the phone, and the restore drill passes.
- **Record:** the commit, the backup folder and the drill's result.
- **Stop if:** another app's container, port or private address changes.
- **Go back:** `docker compose down`, without `-v`, and `tailscale serve --https=443 off`. The older apps were never touched.
- **Resume:** at the first of the three that has not been seen.

### 6. Try sleep, restart and sign-in

- **Who:** you, about 30 minutes
- **Before:** step 5. Save your work in other programs.
- **Do:** lock the desktop, put it to sleep and wake it, then restart Windows. After each, open Atlas on the phone. After the restart, look once before you sign in to Windows and once after.
- **See:** Atlas comes back by itself after you sign in, with everything still there. The older apps are back too. While the desktop is off or nobody is signed in, the phone cannot reach Atlas. That is expected.
- **Record:** what happened after each of the four, and how long it took.
- **Stop if:** Docker does not start, or an older app stays down.
- **Go back:** start Docker from the Windows Start menu, not from an assistant's window. Nothing was changed.
- **Resume:** at the first of the four you have not tried.

### 7. Three backup checks before Atlas replaces an app · hard gate

- **Who:** you, with an assistant, about 90 minutes
- **Before:** step 5 has run well for a few days. Choose a place for a copy that is not in this computer. Encrypted is better: then save its password in your password manager. [HOST.md section 7](HOST.md#7-a-copy-in-google-drive) describes an encrypted copy in Google Drive, and a simpler one that is not encrypted.
- **Do:** restore a copy into a clean place and compare it. Do it again with only the copy from outside and its saved password or account, as if this computer were gone. Then make the destination unavailable and run a backup.
- **See:** 1) matching hashes, counts and one familiar task, 2) the same from the outside copy alone, 3) a clear failure, with the earlier copies still there when the destination is back. Atlas can show how old the encrypted copy is ([section 9](HOST.md#9-show-this-computer-on-status), with `--offsite`). For the simpler one, look in the window of Google Drive. Then turn on its schedule, as section 7 says.
- **Record:** the counts, the date of the last good copy, whether the outside copy is encrypted, and that its password came from your password manager.
- **Stop if:** any of the three fails, or there is too little space. Then every older app stays in use and keeps its own data.
- **Go back:** switch the new schedule off. The copies and the daily one from step 5 stay.
- **Resume:** at the first of the three that has not passed.

Until this step has passed, Atlas may hold only sample data or a copy of records that an older app still has. Until then keep the older app up to date too. What you change or fetch only in Atlas can be lost with it, such as changes made in Finance, decisions made in Job Search and postings Atlas found. [GigCheck is set aside](GOALS.md#left-out-on-purpose-until-then) for now. If you log shifts again, log them in the older app too until this step has passed.

A second disk in the same computer protects against a broken disk, not against theft, fire or losing the whole computer. Keep seven daily and four weekly copies, catch up a missed night once, repeat the restore every month and flag anything older than 48 hours. Every app that moves into Atlas joins the backup with its settings. Leave out media that can be replaced. [install/desktop_backup.py](install/README.md) makes plain copies on another disk. install/offsite_backup.py makes encrypted ones in Google Drive, and linux/backup.py does so on Linux.

### 8. Move one app · optional

- **Who:** you, with an assistant. One app at a time, never two
- **Before:** step 7. That app's record in [migration/](migration/README.md) says ready to move, a fresh copy was taken, and you have agreed to this app and this day.
- **Do:** [migration/README.md](migration/README.md). An app whose records are inside Atlas is in its backup already. For an app that keeps a folder of its own, set up a copy of that folder first: the desktop backup saves the database of Atlas only.
- **See:** "Everything matches", the app works from the phone, and a restored copy holds its records. On Linux, `install/plan.py coverage` also names any app missing from the backup.
- **Record:** both snapshots' result and the time of the switch.
- **Stop if:** anything differs. Never let the old and the new app write at the same time.
- **Go back:** freeze the new writer, reconcile all new entries into a verified recovery copy and confirm counts before restoring the original service.
- **Resume:** with the next app, after a day of normal use.

### 9. Observe for 48 hours, then the physical checks

- **Who:** you, a few minutes at a time
- **Before:** step 5. Repeat it after each app from step 8.
- **Do:** use the desktop, the phone and your games as usual. [Judge a gaming trial](install/README.md#judge-a-gaming-trial) compares games with and without Atlas. Afterwards work through the table below, one device at a time.
- **See:** Atlas stays healthy, the daily copy arrives, games run as before, and a reading that stops shows its real age, never an old all-clear.
- **Record:** any restart, stutter, missed copy, or time it was unreachable while the desktop was on.
- **Stop if:** games get repeatably worse, memory runs short, or an older app fails.
- **Go back:** stop Atlas as in step 5. The older apps go on.
- **Resume:** start the 48 hours again after a failure.

The starting budget for Atlas alone is half a processor and 384 MiB of memory. Look into a repeatable loss of over 5% in median paired 1% low FPS, or a rise of over 5% in p99 frame time, against the normal variation. Choose Gaming in Atlas under Work before you play. Builds, indexing, local AI and video conversion then wait until you change it back.

## Any time

### A. Can each assistant pick up the thread?

- **Who:** you, 10 minutes for each of the four: ChatGPT and Claude, on iPhone and desktop
- **Before:** a new chat with GitHub connected.
- **Do:** run the GitHub recovery drill. [process/MEMORY.md](process/MEMORY.md) explains the rules.
- **See:** four right answers with sources and dates, also after closing the app.
- **Record:** one row per client. A client you do not have stays pending.
- **Stop if:** an assistant offers to change the project brief.
- **Go back:** notes are added and never replaced. Ignore or archive the test note.
- **Resume:** with the next client.

### B. See the Job Search demo

- **Who:** you, 5 minutes. You decide whether it is accepted
- **Before:** step 3, or `python -m uvicorn app:app --host 127.0.0.1 --port 8876` in the atlas folder as in [README.md](README.md).
- **Do:** in the practice copy from step 3, sign in as the owner, open Development and add the JOB-02 sample. Then under Settings add a limited sign-in with only `read`, sign in with that one and open Apps, then Job Search. The owner's own sign-in no longer shows the demo there.
- **See:** one overdue and one due today. Development lists what still blocks JOB-02.
- **Record:** accepted or rejected, with the commit.
- **Stop if:** the counts differ.
- **Go back:** nothing to undo. It is sample data.
- **Resume:** open it again.

### C. AI providers · optional, off

- **Who:** you, after everything above
- **Before:** steps 4 and 7, and your written yes for one provider.
- **Do:** [atlas/ACTIVATION.md](atlas/ACTIVATION.md) from the top. Claude's first job is started by hand there, with a written yes. Anything more needs a reviewed code change as well.
- **See:** one supervised run on a disposable repository, at no extra cost.
- **Record:** the provider's own usage page before and after.
- **Stop if:** a key, credits or extra usage is asked for. Press Stop all work, then follow the emergency stop there.
- **Go back:** switch it off and revoke the worker. Doing the work by hand always remains.
- **Resume:** from the first empty box.

## Devices, one line each

Missing equipment holds up only its own line.

| Check | Needs | First look | Guide |
|---|---|---|---|
| Remote access after a Windows restart | Step 6 | Chrome Remote Desktop and Tailscale reconnect before you sign in. Atlas itself comes back after | [host-readiness/README.md](host-readiness/README.md) |
| Desktop smart plug | A suitable plug, not bought | Reads on and off. Never cut power on a guess | [home/PLUG-CHOICE.md](home/PLUG-CHOICE.md) |
| Home DNS | A computer that is always on, which the desktop is not. Waits | One device first, not the whole house | [network/PIHOLE.md](network/PIHOLE.md) |
| Real iPhone and desktop screens | Step 4 | Safari, large text, keyboard | [atlas/README.md](atlas/README.md) |
| Lights and voice | Step 9 and the devices | One lamp, then back. The wall switch still works with the desktop off | [home/README.md](home/README.md) |
| Films on Fire TV | Step 9 and a film you own | Plays while the desktop is on, also during a game | [home/README.md](home/README.md) |
| Radio scanner | The receiver and your choice of public signals | Receive only, no recording | [ROADMAP-STATUS.md](ROADMAP-STATUS.md) |

## Decisions

Nothing here is urgent before the step named. If you do not choose, the default applies.

| Decision | Default | What follows | Needed for |
|---|---|---|---|
| Merge a later pull request | Large or risky: after a second review. Small: once every check passes ([which is which](DEVELOPMENT.md#small-changes-and-large-ones)). Choose **Create a merge commit**, not squash or rebase, because the checker looks up each spec by its commit | [ROADMAP-STATUS.md](ROADMAP-STATUS.md) lists what is merged | Each new pull request |
| Accept that the P0 spec landed with its code | Yes. Later specs came first and are compared | Closes an old gap in the records | Any time |
| Hosted CI before moving an app | On since 28 December. Also run `python verify.py --browser` on the exact commit | Hosted CI runs the browser checks since 29 December, but not the restore rehearsal | Step 8 |
| A disk you have doubts about | Put nothing new on it until its health is checked | Copies go to another disk | Steps 1, 5 and 7 |
| Where the copy outside this computer goes, and whether it is encrypted | Nowhere. No older app is then replaced | Step 7 cannot pass without a copy. One that is not encrypted can be read by anyone who gets into the account that holds it | Step 7 |
| Which app moves first | Job Search, after step 7 and your yes for the day | The desktop keeps serving | Step 8 |
| Codex without you present | No. OpenAI recommends a paid key for that | Codex stays manual | Line C |
| Home ad blocking without an always-on computer | NextDNS, an outside service, chosen on 30 December 2026. Pi-hole waits | It sees which names are looked up. The internet never depends on the desktop. Atlas can show the counts ([HOST.md section 12](HOST.md#12-show-what-nextdns-blocked)) | Home DNS |
| Buying anything | No | Lines without equipment wait | Any time |

## Moving to another computer

Nothing like this is planned. Keeping it possible is a rule for every change:

- Atlas ships as a container with pinned versions and keeps its history in one SQLite file. A restore brings it back on any computer that runs Docker.
- Paths, names and addresses are settings. No code may need this desktop's folders, drive letters or engine.
- Each part that only works on one system says so. The Windows backup is install/desktop_backup.py. The programs in linux/ read a Linux computer, back it up encrypted and check on it.
- The whole test suite runs on Linux for every pull request.
- Before relying on a move, rehearse the restore on a clean second computer, compare counts and one familiar task, and only then switch the address over. Never let both copies write.

On Linux, [linux/SETUP.md](linux/SETUP.md) goes from an empty computer to a running Atlas with encrypted backups. It was followed from start to finish on a simulated computer on 29 December 2026.

## Handoff · 30 December 2026

- **Built since the last handoff:** screens for the owner's own Finance, Job Search and GigCheck records, commands that bring a copy over from each older app, a sandbox for agents, and work that comes back. All tested on made-up records.
- **Tested remotely:** the commands of every step that can run without a device, on Linux with made-up data. GitHub repeats the checks on each pull request and starts the desktop's own settings file in Docker.
- **On the desktop:** a copy runs there to stay, and signing in with Face ID and Windows Hello worked on the real devices. Each step's result is in the private notes.
- **Needs a device or you:** what is still open in steps 6, 7 and 9, every line of the device table, and your decision on the Job Search demo.
- **First action at home:** read the private notes for the first step without a result, and start there.
