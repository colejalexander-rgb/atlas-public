# Home checklist

*Last edited 2 January 2027.*

Atlas runs on your home server since 1 January 2027. This page says what is done, what is still yours to check, and the one order to follow if it ever has to be set up again. A step is done only when its **See** line was seen on the real devices. Results stay in the private notes.

## Principles

- **The server is the host,** and the only one. The Windows desktop is switched off as a host and kept as [the way back](../ai/setup/WAY-BACK.md). Never run both.
- **The server can fail.** That must break nothing at home: lights keep their switches, the TV its remote, and the internet never depends on Atlas.
- **The older apps are off.** Their data stays until you say yes to deleting it, one app at a time.
- **An assistant may** read results, explain them and prepare fixes on a branch. Everything on a device, every password and every decision is yours. Each deployment by hand, permission change, paid call, move of data or deletion needs your yes for that one thing.

## What is open now

1. Step 6, a restart and a power cut on the server.
2. Step 7, whichever of its three checks the private notes do not show for the server yet.
3. Step 9, 48 quiet hours on the server.
4. Line A, and the table of devices.

Repeat steps 1 to 5 only for a new server.

## The steps

**Hard gates** are 2, 4 and 7. Never pass one that is not finished.

### 1. Look before anything changes

- **Who:** you, about 30 minutes
- **Before:** the computer is on.
- **Do:** run `sudo bash linux/readiness.sh` on the new server. On a Windows computer use [the plan](../ai/setup/install.md). Both only read.
- **See:** nothing rules the computer out.
- **Record:** the date and the result, privately.
- **Stop if:** a disk is unhealthy, or a battery is swollen.
- **Go back:** nothing to undo.
- **Resume:** run it again.

### 2. Save what exists and prove it comes back · hard gate

- **Who:** you, with an assistant reading along
- **Before:** step 1 is done.
- **Do:** [HOST.md section 2](../ai/HOST.md#2-preserve-live-state), one app at a time. Setting up a server wipes its disk, so save its old files first.
- **See:** the restored copy opens and has as many records as the original.
- **Record:** each app, the counts, and where the copy is.
- **Stop if:** counts differ, a password is missing, or the only free place is a disk you do not trust.
- **Go back:** delete the restored test copy. The original was never changed.
- **Resume:** at the first app without a matching restore.

### 3. Linux and Docker

- **Who:** you, about half a day
- **Before:** step 2.
- **Do:** [SETUP.md](../ai/setup/SETUP.md), steps 1 to 9.
- **See:** the server answers over SSH after a restart, and Docker's own test runs.
- **Record:** the versions, and that the sign-in is in your password manager.
- **Stop if:** the disk on the installer's screen is not the one you expect.
- **Go back:** the old files are on the drive from step 2.
- **Resume:** at the first step without its result.

### 4. Private access and recovery · hard gate

- **Who:** you, with the iPhone. About 30 minutes
- **Before:** Tailscale is on the server and the phone, signed in to the same account.
- **Do:** the checks of [HOST.md section 4](../ai/HOST.md#4-tailscale-serve-and-client-recovery), with Wi-Fi off on the phone. Practice data is enough.
- **See:** a change on each device reaches the other, everything is there after a restart, and a revoked sign-in is refused.
- **Record:** pass or fail for each.
- **Stop if:** a device outside your Tailscale network can open the page.
- **Go back:** `sudo tailscale serve --https=443 off`.
- **Resume:** at the first that has not passed.

### 5. Install Atlas to stay

- **Who:** an assistant with your yes, about an hour
- **Before:** step 4. Any other Atlas is switched off for good.
- **Do:** [SETUP.md](../ai/setup/SETUP.md#10-atlas) steps 10 to 13, with your records put back, then [SERVER.md](../ai/setup/SERVER.md).
- **See:** the private address opens on the phone with your records, and **Status** shows the server.
- **Record:** the commit, and which timers are on.
- **Stop if:** counts differ from the copy.
- **Go back:** stop it, and start the earlier Atlas. Never both.
- **Resume:** at the first of these not yet seen.

### 6. No sleep, restart and power cut

- **Who:** you, about 20 minutes. **Open**
- **Before:** step 5, and a copy from today on **Status**.
- **Do:** leave the server alone for an hour, with its lid closed if it has one. Then restart it. Then shut it down cleanly, unplug it for a minute and plug it in. Nobody signs in to it.
- **See:** each time Atlas opens on the phone within a few minutes, with everything in it, and **Status** has current figures. If the server was off for over 20 minutes, one email came and one when it was back.
- **Record:** how long each took, and whether it started by itself after the power cut.
- **Stop if:** it does not come back.
- **Go back:** press its power button, and look with [HOST.md section 1](../ai/HOST.md#1-inventory-before-changes).
- **Resume:** at the one you have not tried.

### 7. Three backup checks before Atlas replaces an app · hard gate

- **Who:** you, with an assistant, about an hour
- **Before:** the hourly copies to Google Drive are on ([HOST.md section 7](../ai/HOST.md#7-a-copy-in-google-drive)).
- **Do:** 1) look at the daily restore test on **Status**. 2) With only your Google account, download a copy and restore it into [a second Atlas](../ai/HOST.md#try-the-rebuild-beside-the-running-atlas). 3) The next time the Google sign-in ends, look at **Status** before you sign in again.
- **See:** 1) it passed within three days, 2) all six kinds say `same`, 3) a reminder a day before, a clear failure after it, and new copies once you signed in.
- **Record:** the counts and the date of the last good copy.
- **Stop if:** any of the three fails. Then delete nothing of an older app.
- **Go back:** sign in at Google again. The copies on the server stay.
- **Resume:** at the first of the three that has not passed.

### 8. Move one app · optional

- **Who:** you, with an assistant. Never two apps at once
- **Before:** step 7, a fresh copy, and your yes for this app and this day. An older app's records are brought over only if Atlas lacks them.
- **Do:** the import that the app's page describes, or [the migration kit](../ai/setup/migration.md) for anything else.
- **See:** the counts match, and a familiar task gives the same result.
- **Record:** the result and the time.
- **Stop if:** anything differs. Never let the old and the new app write at the same time.
- **Go back:** stop the new writer, keep what it wrote, and bring it into the old one before starting that.
- **Resume:** with the next app, after a day of normal use.

### 9. Observe for 48 hours, then the physical checks

- **Who:** you, a few minutes at a time. **Open**
- **Before:** step 5. Repeat it after each app from step 8.
- **Do:** use the phone and the desktop as usual. Then work through the table of devices, one at a time.
- **See:** Atlas stays reachable, the hourly copies arrive, and a reading that stops shows its real age, never an old all-clear.
- **Record:** any restart, missed copy, or time it was unreachable.
- **Stop if:** memory or disk runs short, or the server gets hot.
- **Go back:** switch off what was added last.
- **Resume:** start the 48 hours again after a failure.

## Any time

### A. Can each assistant pick up the thread?

- **Who:** you, 10 minutes for each of the four: ChatGPT and Claude, on iPhone and desktop
- **Before:** a new chat with GitHub connected.
- **Do:** the recovery drill in [docs/ai/MEMORY.md](../ai/MEMORY.md).
- **See:** four right answers with sources and dates, also after closing the app.
- **Record:** one row per client. A client you do not have stays pending.
- **Stop if:** an assistant offers to change GOALS.md or the roadmap without being asked.
- **Go back:** ignore or archive the test note.
- **Resume:** with the next client.

### B. Look at practice data

- **Who:** you, optional
- **Before:** a practice copy on another computer, as in [README.md](../../README.md#try-atlas).
- **Do:** sign in.
- **See:** every section, on made-up data.
- **Record:** nothing.
- **Stop if:** you are about to type a real record or password.
- **Go back:** stop that copy.
- **Resume:** open it again.

### C. Real AI for agents · optional, off

- **Who:** you, after step 7
- **Before:** your written yes for one provider, and a tried way to set agents up on the server, which does not exist yet.
- **Do:** [docs/ai/ACTIVATION.md](../ai/ACTIVATION.md) from the top.
- **See:** one supervised run on a disposable repository, at no extra cost.
- **Record:** the provider's own usage page before and after.
- **Stop if:** a key, credits or extra usage is asked for. Press **Stop all work**, then follow the emergency stop there.
- **Go back:** switch it off and revoke the worker.
- **Resume:** from the first empty box.

## Devices, one line each

Missing equipment holds up only its own line.

| Check | Needs | First look | Guide |
|---|---|---|---|
| Real iPhone and desktop screens | Step 4 | Safari, large text, keyboard | [atlas.md](../ai/atlas.md#look) |
| Home DNS | Your choice: Pi-hole on the server, or stay with NextDNS | One device first, not the whole house | [PIHOLE.md](../ai/setup/PIHOLE.md) |
| Lights and voice | Step 9 and the devices | One lamp, then back. The wall switch still works with the server off | [home.md](../ai/setup/home.md) |
| Films on Fire TV | Step 9 and a film you own | Plays while the server is on | [home.md](../ai/setup/home.md) |
| Smart plug for the gaming desktop | A suitable plug, not bought | Reads on and off. Never cut power on a guess | [PLUG-CHOICE.md](../ai/setup/PLUG-CHOICE.md) |
| Radio scanner | The receiver and your choice of public signals | Receive only, no recording | No guide yet |

## Decisions

If you do not choose, the default applies.

| Decision | Default | Why it matters |
|---|---|---|
| Encrypt the copies in Google Drive | No | Anyone who gets into that account can read them. An encrypted copy needs a password that nobody can reset |
| Delete an older app's data | Keep it | It is the last way back for that app |
| Codex without you present | No | OpenAI recommends a paid key for that |
| Home ad blocking | NextDNS, an outside service | It sees which names are looked up, but the internet never depends on the server |
| Buying anything | No | Lines without equipment wait |

## Moving to another computer

Keeping a move possible is a rule for every change:

- Atlas ships as a container with pinned versions and keeps its history in one SQLite file. A restore brings it back on any computer that runs Docker. The connections kept beside that file, such as the bank, are in no backup and are set up again.
- Paths, names and addresses are settings. No code may need this server's folders or devices, and a part that works on one system only says so.
- Before a move, rehearse the restore on the new computer, compare counts and one familiar task, and only then switch over. Never let both copies write.
