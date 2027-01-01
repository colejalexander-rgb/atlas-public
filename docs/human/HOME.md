# Home checklist

*Last edited 31 December 2026.*

The one order to follow on the owner's Windows desktop, from the first look to real data. A step is done only when its **See** line was seen on the real devices. Results on the owner's own computers are in the private memory repository.

## Principles

- **The desktop is the host.** No separate server is planned. Atlas can still [move to another computer](#moving-to-another-computer).
- **The desktop is sometimes off.** That must break nothing at home: lights keep their switches, the TV its remote, and the internet never depends on Atlas.
- **Gaming comes first.** The Gaming switch is in the Work section, which the installed page hides. Nothing heavy runs in Atlas until agents are switched on.
- **The older apps keep running** until each replacement is proven, one at a time.

## Desktop route for Claude

1. Follow [the start steps](../ai/MEMORY.md#start). Read the private notes for what is done, and keep identifying evidence there. Never open outside branches in a session that holds private data.
2. Discovery only reads. Never switch or reset the Docker engine to find out what is there. Report refused readings as unknown. Print no environment values and no raw inspection output.
3. Before changing the host, account for every container, image, volume, port, scheduled task and private address, map each writer to its data, and give every owner project a destination.
4. This plan authorizes nothing. A deployment, a permission or security change, a paid call, a migration or a deletion needs the owner's yes for that operation.
5. Compare an app with its replacement on the same input before Atlas takes over. Retire it only as [CONTINUITY-01](../ai/SPEC.md#continuity-01-v1) says, and archive its history and recovery instructions.
6. Without access to the host, go on with independent checks and name the missing reading.

## First command

You need your password manager, and relay/home-evidence.md in the private memory repository to write down what you see. Buy nothing. This only reads. In an ordinary PowerShell window on the desktop:

    git clone -b main https://github.com/colejalexander-rgb/atlas-public.git C:\Atlas-check
    cd C:\Atlas-check
    powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\install\Start-AtlasPlan.ps1

If `git` is not found, install Git for Windows first. The result names the first thing to fix. You can paste it into a chat, because it holds no names, paths or addresses.

An assistant may read results, explain them and prepare fixes on a branch. Everything on a device, every password and every decision is yours.

## The steps

**Hard gates** are 2, 4 and 7. Never pass one that is not finished. Lines A and B fit in at any time.

### 1. Clean checkout and plan

- **Who:** you, about 30 minutes
- **Before:** the desktop is on.
- **Do:** the first command. Fix the one thing it names and run it again. Options are in [docs/ai/setup/install.md](../ai/setup/install.md).
- **See:** `"ready": true` and exit code 0.
- **Record:** the commit it prints and the final result.
- **Stop if:** a disk is unhealthy, or an app's owner or database is unclear. Do not repair a disk.
- **Go back:** nothing to undo. You may delete C:\Atlas-check.
- **Resume:** run the command again.

### 2. Save what exists and prove it comes back · hard gate

- **Who:** you, with an assistant reading along. One to several hours
- **Before:** step 1 lists the project folders, volumes and databases.
- **Do:** [HOST.md section 2](../ai/HOST.md#2-preserve-live-state), one app at a time. Save uncommitted work in its own repository. Back up each app its own way. Restore into a new, separate folder.
- **See:** the restored copy opens and has as many records as the original.
- **Record:** each app, the counts, and where the copy is.
- **Stop if:** counts differ, a password is missing, or the only free place is a disk you do not trust. The old app keeps running.
- **Go back:** delete the restored test copy. The original was never changed.
- **Resume:** at the first app without a matching restore.

### 3. Docker rehearsal with sample data

- **Who:** you, about 45 minutes
- **Before:** step 1 is ready, and step 2 is done if real apps run on this computer. [Tailscale](https://tailscale.com/download) is on the desktop and the iPhone, signed in to the same free account, because this step asks for the desktop's Tailscale name.
- **Do:** [HOST.md section 3](../ai/HOST.md#3-sandbox), on this computer only.
- **See:** the container is healthy, its tests pass, and http://127.0.0.1:8876 opens.
- **Record:** the commit, `docker compose -p atlas-review ps`, and the test count.
- **Stop if:** port 8876 is taken, the build fails, or any other container changes.
- **Go back:** `docker compose -p atlas-review down`, never with `-v`, which deletes the data.
- **Resume:** at the build. Repeating it makes no second copy.

### 4. Private access and recovery · hard gate

- **Who:** you, with the iPhone. About 45 minutes
- **Before:** step 3 runs. Tailscale is connected on both devices.
- **Do:** [HOST.md section 4](../ai/HOST.md#4-tailscale-serve-and-client-recovery), with Wi-Fi off on the phone.
- **See:** the same task on phone and desktop, a change on each reaching the other, a revoked sign-in refused, and everything still there after a restart.
- **Record:** pass or fail for each of those four.
- **Stop if:** a device outside your Tailscale network can open the page.
- **Go back:** press Ctrl+C in the Serve window. [HOST.md section 5](../ai/HOST.md#5-stop-and-rollback) stops the rest.
- **Resume:** at the first of the four that has not passed.

### 5. Install Atlas to stay

- **Who:** you or an assistant with your yes, about 45 minutes
- **Before:** step 4 has passed, and the rehearsal is stopped.
- **Do:** [HOST.md section 6](../ai/HOST.md#6-installed-on-the-desktop). Atlas gets its own project, volume and private address, and about one copy a day. It starts empty.
- **See:** `docker compose ps` says healthy, the private address opens on the phone, and the restore drill passes.
- **Record:** the commit, the backup folder and the drill's result.
- **Stop if:** another app's container, port or private address changes.
- **Go back:** `docker compose down`, without `-v`, and `tailscale serve --https=443 off`. The older apps were never touched.
- **Resume:** at the first of the three not yet seen.

### 6. Try sleep, restart and sign-in

- **Who:** you, about 30 minutes
- **Before:** step 5. Save your work in other programs.
- **Do:** lock the desktop, sleep and wake it, then restart Windows. After each, open Atlas on the phone. After the restart, look once before you sign in to Windows and once after.
- **See:** after you sign in, Atlas comes back by itself with everything in it, and so do the older apps. Before that the phone cannot reach it, which is expected.
- **Record:** what happened after each of the four, and how long it took.
- **Stop if:** Docker does not start, or an older app stays down.
- **Go back:** start Docker from the Windows Start menu, not from an assistant's window, because it would end with that program.
- **Resume:** at the first of the four you have not tried.

### 7. Three backup checks before Atlas replaces an app · hard gate

- **Who:** you, with an assistant, about 90 minutes
- **Before:** step 5 has run well for a few days. Choose a place outside this computer for a copy. [HOST.md section 7](../ai/HOST.md#7-a-copy-in-google-drive) has an encrypted way, which is better, and a simpler one that is not encrypted. Save the encrypted copy's password in your password manager: without it the copy is worthless.
- **Do:** 1) restore a copy into a clean place and compare it. 2) Do it again with only the outside copy and its saved password or account, as if this computer were gone. 3) Make the destination unavailable and run a backup.
- **See:** 1) matching hashes, counts and one familiar task, 2) the same from the outside copy alone, 3) a clear failure, with the earlier copies still there when the destination is back. Then turn on the outside copy's schedule, as section 7 says.
- **Record:** the counts, the date of the last good copy, whether the outside copy is encrypted, and that its password came from your password manager.
- **Stop if:** any of the three fails, or there is too little space. Every older app then stays in use with its own data.
- **Go back:** switch the new schedule off. The copies and the daily one from step 5 stay.
- **Resume:** at the first of the three that has not passed.

Until this step has passed, Atlas may hold only sample data or a copy of records that an older app still has. Keep the older app up to date too, shifts included. What you change or fetch only in Atlas can be lost with it.

A second disk protects against a broken disk, not against theft, fire or losing the computer. Keep seven daily and four weekly copies, test a restore at least monthly and look into any copy older than 48 hours. Every app that moves into Atlas joins the backup with its settings. Leave out media that can be replaced.

### 8. Move one app · optional

- **Who:** you, with an assistant. Never two apps at once
- **Before:** step 7. The app's record in [migration/](../ai/setup/migration.md) says ready to move, a fresh copy was taken, and you agreed to this app and this day.
- **Do:** [docs/ai/setup/migration.md](../ai/setup/migration.md). If the app keeps a folder of its own, set up a copy of that folder first: the desktop backup saves only Atlas's database.
- **See:** "Everything matches", the app works from the phone, and a restored copy holds its records. On Linux, `install/plan.py coverage` also names any app missing from the backup.
- **Record:** the result of both snapshots and the time of the switch.
- **Stop if:** anything differs. Never let the old and the new app write at the same time.
- **Go back:** freeze the new writer, reconcile all new entries into a verified recovery copy and confirm counts before restoring the original service.
- **Resume:** with the next app, after a day of normal use.

### 9. Observe for 48 hours, then the physical checks

- **Who:** you, a few minutes at a time
- **Before:** step 5. Repeat it after each app from step 8.
- **Do:** use the desktop, the phone and your games as usual. [Judge a gaming trial](../ai/setup/install.md#judge-a-gaming-trial) compares games with and without Atlas. Then work through the table of devices, one at a time.
- **See:** Atlas stays healthy, the daily copy arrives, games run as before, and a reading that stops shows its real age, never an old all-clear.
- **Record:** any restart, stutter, missed copy, or time it was unreachable while the desktop was on.
- **Stop if:** games get repeatably worse, memory runs short, or an older app fails. Look into a repeatable loss of over 5% in median paired 1% low FPS, or a rise of over 5% in p99 frame time.
- **Go back:** stop Atlas as in step 5. The older apps go on.
- **Resume:** start the 48 hours again after a failure.

## Any time

### A. Can each assistant pick up the thread?

- **Who:** you, 10 minutes for each of the four: ChatGPT and Claude, on iPhone and desktop
- **Before:** a new chat with GitHub connected.
- **Do:** the recovery drill in [docs/ai/MEMORY.md](../ai/MEMORY.md).
- **See:** four right answers with sources and dates, also after closing the app.
- **Record:** one row per client. A client you do not have stays pending.
- **Stop if:** an assistant offers to change GOALS.md or the roadmap without being asked.
- **Go back:** ignore or archive the test note. Notes are added, never replaced.
- **Resume:** with the next client.

### B. See the Job Search demo

- **Who:** you, 5 minutes. You decide whether it is accepted
- **Before:** the practice copy from step 3, or Atlas started without Docker as in [README.md](../../README.md#try-atlas).
- **Do:** sign in as the owner, open Development and add the JOB-02 sample. Under Settings add a limited sign-in with only `read`. Sign in with that one, because the owner's own does not show the demo, and open Apps, then Job Search.
- **See:** one overdue and one due today. Development lists what still blocks JOB-02.
- **Record:** accepted or rejected, with the commit.
- **Stop if:** the counts differ.
- **Go back:** nothing to undo. It is sample data.
- **Resume:** open it again.

### C. AI providers · optional, off

- **Who:** you, after everything above
- **Before:** steps 4 and 7, and your written yes for one provider.
- **Do:** [docs/ai/ACTIVATION.md](../ai/ACTIVATION.md) from the top. A job is started by hand there. Anything more also needs a reviewed code change.
- **See:** one supervised run on a disposable repository, at no extra cost.
- **Record:** the provider's own usage page before and after.
- **Stop if:** a key, credits or extra usage is asked for. Press Stop all work, then follow the emergency stop there.
- **Go back:** switch it off and revoke the worker. Doing the work by hand always remains.
- **Resume:** from the first empty box.

## Devices, one line each

Missing equipment holds up only its own line.

| Check | Needs | First look | Guide |
|---|---|---|---|
| Remote access after a Windows restart | Step 6 | Chrome Remote Desktop and Tailscale reconnect before you sign in. Atlas comes back after | [host-readiness](../ai/setup/host-readiness.md) |
| Desktop smart plug | A suitable plug, not bought | Reads on and off. Never cut power on a guess | [docs/ai/setup/PLUG-CHOICE.md](../ai/setup/PLUG-CHOICE.md) |
| Home DNS | A computer that is always on, which the desktop is not | One device first, not the whole house | [docs/ai/setup/PIHOLE.md](../ai/setup/PIHOLE.md) |
| Real iPhone and desktop screens | Step 4 | Safari, large text, keyboard | [docs/ai/atlas.md](../ai/atlas.md#look) |
| Lights and voice | Step 9 and the devices | One lamp, then back. The wall switch still works with the desktop off | [docs/ai/setup/home.md](../ai/setup/home.md) |
| Films on Fire TV | Step 9 and a film you own | Plays while the desktop is on, also during a game | [docs/ai/setup/home.md](../ai/setup/home.md) |
| Radio scanner | The receiver and your choice of public signals | Receive only, no recording | No guide yet |

## Decisions

If you do not choose, the default applies.

| Decision | Default | Why it matters | Needed for |
|---|---|---|---|
| Accept that the P0 spec landed with its code | Yes | Closes an old gap in the records. Later specs came first | Any time |
| Checks before moving an app | Hosted CI, and `python verify.py --browser` here on the exact commit | Hosted CI leaves out the restore rehearsal | Step 8 |
| A disk you have doubts about | Put nothing new on it until its health is checked | Copies go to another disk | Steps 1, 5 and 7 |
| Where the outside copy goes, and whether it is encrypted | Nowhere, and then no older app is replaced | An unencrypted copy can be read by anyone who gets into its account | Step 7 |
| Which app moves first | Job Search, after your yes for the day | The desktop keeps serving | Step 8 |
| Codex without you present | No | OpenAI recommends a paid key for that | Line C |
| Home ad blocking without an always-on computer | NextDNS, an outside service (30 December 2026). Pi-hole waits | It sees which names are looked up, but the internet never depends on the desktop. [Counts in Atlas](../ai/HOST.md#12-show-what-nextdns-blocked) | Home DNS |
| Buying anything | No | Lines without equipment wait | Any time |

## Moving to another computer

No move is planned. Keeping it possible is a rule for every change:

- Atlas ships as a container with pinned versions and keeps its history in one SQLite file. A restore brings it back on any computer that runs Docker. The connections kept beside that file, such as the bank, are in no backup and are set up again.
- Paths, names and addresses are settings. No code may need this desktop's folders, drive letters or engine.
- A part that works on one system only says so. The programs in linux/ stand in for the Windows ones.
- The test suite runs on Linux for every pull request.
- Before a move, rehearse the restore on the new computer, compare counts and one familiar task, and only then switch the address over. Never let both copies write.

On Linux, [docs/ai/setup/SETUP.md](../ai/setup/SETUP.md) goes from an empty computer to a running Atlas with encrypted backups. It was tried only on a simulated computer.

## Handoff

- **Done:** Atlas is installed on the desktop. Every command that runs without a device was tried on Linux with made-up data, and GitHub repeats the checks on each pull request.
- **Open:** steps 6, 7 and 9, the table of devices, and your decision on the Job Search demo.
- **First action:** read the private notes for the first step without a result, and start there.
