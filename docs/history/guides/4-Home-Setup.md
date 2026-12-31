# Home setup, explained

*Last edited 31 December 2026.*

> **History.** Replaced on 31 December 2026 by the [five current pages](../../../Human%20Read-Me/README.md).

This page explains how Atlas runs at home, why the steps come in that order, and where to be careful.

**Do not install from this page.** [HOME.md](../../../HOME.md) is the only instruction list to follow. This page explains and HOME.md instructs. If the two ever differ, HOME.md is right.

Atlas runs on your Windows desktop. The times below are estimates. What has been done on your own computer, step by step, is in your private notes.

## The idea in one minute

Atlas lives on the Windows desktop, next to your older apps, in a sealed box of its own. Your phone reaches it through Tailscale, a private network for your own devices. A copy of its history is saved every night. Your older apps stay where they are until Atlas has a proven replacement and you choose to switch.

The desktop is also your gaming computer, and it is sometimes off. Three things follow:

- **Games come first.** Atlas has a small limit on memory and processor, and heavy work waits when you switch Atlas to Gaming before you play.
- **When the desktop is off, Atlas is off.** Your phone then cannot reach it. That is expected and does no harm.
- **Nothing essential depends on it.** Light switches, the TV remote and the home's internet work without it.

Atlas is not tied to this computer. If you ever want it somewhere else, a backup brings it back on another Windows or Linux computer. [Moving to another computer](../../../HOME.md#moving-to-another-computer) says how that is kept possible. Nothing like it is planned.

## When the desktop is off

A night off does no harm, and most things catch up after you sign in to Windows again:

- **Atlas** starts with Docker.
- **Bank and job updates**, if you switched them on, run about a minute after the start when one was missed.
- **The backup** that was missed is made within about an hour of the computer and Docker being ready, once the desktop has the hourly task from [HOST.md section 6](../../../HOST.md#6-installed-on-the-desktop). Open **Status** to see how old the newest copy is.
- **Your phone** cannot reach Atlas while the desktop is off.

**An email when it is off by accident.** Atlas cannot tell you that its own computer is off. A free outside service, Healthchecks.io, can. It is set up, with one Windows task that checks in ([HOST.md section 11](../../../HOST.md#11-an-email-when-this-computer-is-off)). A real night off has not tested it yet. If the desktop goes silent between 8:00 and 20:00, the email comes about 20 minutes later. If it goes silent later than that, the service waits until the next day, so that a night off sends nothing.

## Getting a newer version

A small program on your desktop brings what is merged on GitHub, once all of GitHub's tests have passed. While automatic updates are switched on, it does so by itself when nobody uses Atlas. You can also press **Pull from main** on the Development page, which is where the switch is.

1. A backup is made just before, and the new version is tried on a copy of your data.
2. Atlas is away for about half a minute. Your records stay as they are.
3. If the new version does not work, the version before comes back.

A version that changes your data, Atlas's settings or a program on the computer never comes by itself. The page names which of the three it is and waits for your press.

Going back means the older version together with that backup, so anything recorded since is lost. It also signs out your devices and the limited sign-ins.

The steps by hand and the switch are in [HOST.md section 13](../../../HOST.md#13-stay-on-the-newest-main).

## Bring back one app

If the records of one app are damaged, that app alone can go back to a backup. The other apps keep everything, and you stay signed in. It had not been tried on Windows on 30 December 2026.

1. In `C:\Atlas\atlas`: `docker compose down`, never with `-v`.
2. In `C:\Atlas`: `python install/restore_app.py D:\AtlasBackup finance --dry-run` says how many rows would go and come. It changes nothing. The other names are `job-search`, `gigcheck`, `burble`, `resale` and `income`.
3. In `C:\Atlas`: the same without `--dry-run` does it. It takes the newest copy. For an older one add `--copy` and the name of the file.
4. Back in `C:\Atlas\atlas`: `docker compose up -d --wait`. In `C:\Atlas` the same words would start another, empty Atlas. Then reload pages that were open.

Before it changes anything it keeps a copy of everything in `D:\AtlasBackup\before-one-app`, and it says how to go back with it. These copies, and the replaced database inside Docker, are never removed by themselves. If the backup folder goes to Google Drive, they go there too.

**Finance afterwards.** The bank sync asks again from the newest bank row in the copy, with a week to spare, but at most 89 days back. From a copy older than about 11 weeks some transactions can be missing. What you changed yourself since the copy, such as categories and bills, is gone.

**Job Search afterwards.** What you decided in Atlas since the copy is gone. The next copy from the older app adds the postings and decisions that are missing. Where it differs from what came back, all of it is refused unless it runs with `--update`.

## The nine steps

A hard gate is a step you must finish before going past it. There are three: steps 2, 4 and 7.

| Step | What it achieves | Time | Hard gate? |
|---|---|---|---|
| [1. Clean checkout and plan](../../../HOME.md#1-clean-checkout-and-plan) | A command that only reads tells you what to fix first on the desktop | 30 minutes | No |
| [2. Save what exists](../../../HOME.md#2-save-what-exists-and-prove-it-comes-back--hard-gate) | Every existing app has a copy that has been opened and counted | One to several hours | **Yes** |
| [3. Docker rehearsal](../../../HOME.md#3-docker-rehearsal-with-sample-data) | Atlas runs on the desktop with sample data | 45 minutes | No |
| [4. Private access and recovery](../../../HOME.md#4-private-access-and-recovery--hard-gate) | Your phone reaches Atlas and strangers cannot | 45 minutes | **Yes** |
| [5. Install Atlas to stay](../../../HOME.md#5-install-atlas-to-stay) | Atlas starts by itself and is copied every night | 45 minutes | No |
| [6. Try sleep, restart and sign-in](../../../HOME.md#6-try-sleep-restart-and-sign-in) | You know what happens when the desktop sleeps or restarts | 30 minutes | No |
| [7. Three backup checks](../../../HOME.md#7-three-backup-checks-before-atlas-replaces-an-app--hard-gate) | You have proved you can get your data back, even without this computer | 90 minutes, after a few good days | **Yes** |
| [8. Move one app](../../../HOME.md#8-move-one-app--optional) | One real app runs inside Atlas. Optional | Depends on the app | No |
| [9. Observe for 48 hours](../../../HOME.md#9-observe-for-48-hours-then-the-physical-checks) | Atlas and your games get along | 2 days, a few minutes at a time | No |

## What each step means

**Step 1. Look before touching.** You download a fresh copy of Atlas and run the [first command](../../../HOME.md#first-command). It changes nothing. It names one thing to fix, and you run it again until it says ready. *What can go wrong:* Git, the program that downloads the copy, may be missing. GitHub may ask you to sign in. If the plan reports an unhealthy disk, stop and ask. Do not try to repair it.

**Step 2. Save what you have.** A backup you have never opened is only a hope. Here each app is backed up, restored to a separate folder and compared with the original. *What can go wrong:* the counts differ, or a password is missing. The old app keeps running, so you lose nothing by stopping.

**Step 3. Rehearse.** Docker is a program that runs software in its own sealed box. You start Atlas in one, with made-up data. Install Tailscale on the desktop and phone first, because this step asks for the desktop's Tailscale name. *What can go wrong:* the build fails, or another program already uses the same door into the computer, called a port. Shut the rehearsal down and try later.

**Step 4. Open the private door.** You check four things with the phone on mobile data. The same task shows on both devices, changes travel both ways, a cancelled sign-in is refused, and everything survives a restart of Atlas. *What can go wrong:* a device outside your private network can open the page. Then switch access off at once.

**Step 5. Let it stay.** The rehearsal is replaced by a lasting copy with its own storage, a private address that stays after a restart, and a nightly copy on a second disk. It starts with made-up data. *What can go wrong:* another app stops working. Then stop Atlas and look first.

**Step 6. Sleep and restart.** You lock the desktop, let it sleep, wake it and restart Windows, and see each time whether Atlas comes back. It starts after you sign in to Windows, not before. *What can go wrong:* Docker does not start. Open it from the Start menu.

**Step 7. Prove the backups.** You restore a copy and compare it. You restore again using only the copy kept outside the computer, as if the desktop were gone. That copy is best encrypted. One in Google Drive without encryption can be read by anyone who gets into that account. A program that sends an encrypted one is ready but not set up, because it needs a password that only you keep: [HOST.md section 7](../../../HOST.md#an-encrypted-copy-in-google-drive). Then you confirm that a backup fails loudly when its destination is missing. *What can go wrong:* any of the three fails. Then your older apps stay in use. Until this step passes, Atlas may hold a copy of their records, but never the only one. Until then keep the older app up to date too. What you change or fetch only in Atlas, such as changes in Finance, decisions in Job Search and postings Atlas found, can be lost with it.

**Step 8. Move one app, if you want.** One app, one day, with an assistant helping. The old one is stopped and kept untouched. *What can go wrong:* the copy does not match, or both apps write at once. If you go back later, you have to copy new entries to the old app by hand.

**Step 9. Live with it.** For 48 hours you use the desktop, the phone and your games as usual. *What can go wrong:* games stutter more than before, or memory runs short. Afterwards you try lights, TV and the other devices one at a time.

## What cannot be undone

- **Losing a backup password.** Nobody can open an encrypted backup without it. Save it in your password manager when it is made, before relying on any backup.
- **Upgrading Atlas without a backup.** An older version cannot read data that a newer one has opened. Going back means restoring the backup, and later entries are lost.
- **Deleting an old app.** No step here does that. It needs your separate yes, after its replacement is proven.

Everything else has a "Go back" line in HOME.md.

## Three rules that keep you safe

1. When a step says stop, stop. Waiting costs nothing.
2. Never let the old and new copy of an app run at the same time.
3. Type passwords and access tokens only into the device or your password manager. Never paste them into a chat or GitHub.

## Extra lines, whenever you like

HOME.md also has three lines outside the steps. [Line A](../../../HOME.md#a-can-each-assistant-pick-up-the-thread) checks whether ChatGPT and Claude can pick up where you left off. [Line B](../../../HOME.md#b-see-the-job-search-demo) asks you to accept or reject the Job Search demonstration. [Line C](../../../HOME.md#c-ai-providers--optional-off) is about letting AI programs work through Atlas. It is optional, switched off, and comes last.

Ready to go on? Open your private notes, find the first step without a result, and do that one in [HOME.md](../../../HOME.md).
