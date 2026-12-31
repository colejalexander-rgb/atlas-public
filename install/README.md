# Plan and rehearse the installation

*Last edited 31 December 2026.*

Twelve tools. One reads the Windows desktop and says what is ready. One rehearses an installation on made-up data. One reads the recordings of a gaming trial. Nine look after an installed Atlas:

| Program | What it does | Exact lines |
|---|---|---|
| desktop_backup.py | Copies the database to another disk, tests a restore and puts a copy back. With `--unless-newer 20` an hourly task makes about one copy a day | [HOST.md section 6](../HOST.md#6-installed-on-the-desktop) |
| offsite_backup.py | Sends each finished copy to Google Drive, encrypted with restic, tests a restore from there and brings a copy back with the password alone | [HOST.md section 7](../HOST.md#an-encrypted-copy-in-google-drive) |
| rebuild_check.py | Compares a second Atlas, rebuilt from a copy, with the running one. Says same or different and nothing else | [HOST.md section 7](../HOST.md#try-the-rebuild-beside-the-running-atlas) |
| restore_app.py | Puts one app's records back from a copy and keeps the rest | [Bring back one app](../Human%20Read-Me/4-Home-Setup.md#bring-back-one-app) |
| desktop_reporter.py | Sends the desktop's state and backup age to Status, with a sign-in that can only send readings | [HOST.md section 9](../HOST.md#9-show-this-computer-on-status) |
| desktop_checkin.py | Checks in with an outside service, which sends an email when the desktop is off. A night off stays quiet | [HOST.md section 11](../HOST.md#11-an-email-when-this-computer-is-off) |
| nextdns_reporter.py | Sends NextDNS's lookup and blocked counts to the Network page, with a sign-in that can only send readings | [HOST.md section 12](../HOST.md#12-show-what-nextdns-blocked) |
| allowance_reader.py | Reads what is left of the Claude and Codex allowance from their own programs and sends it to the fuel gauge | [HOST.md section 14](../HOST.md#14-read-the-ai-allowance-by-itself) |
| connect_agents.py, Connect-Agents.cmd | Connects the loop to the real Claude in one sitting, asks before anything is switched on, and takes it back | [HOST.md section 15](../HOST.md#15-let-agents-work-with-claude) |
| updater.py | Installs a newer version of main after a backup and a trial on a copy, and goes back if it does not work. At a press, or by itself once the owner allows it | [HOST.md section 13](../HOST.md#13-stay-on-the-newest-main) |

Only updater.py installs anything, and only a newer version of Atlas. The plan, the rehearsal and the trial reader change nothing on a real computer.

## Plan, on Windows

From a new, clean checkout outside every existing app, in an ordinary PowerShell window:

    powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\install\Start-AtlasPlan.ps1

The execution policy applies to this one run. The command only reads. It needs no administrator window, and refused readings are shown as unknown.

It prints a plan that is safe to share. It has no paths, names, accounts, addresses or serial numbers. Work on the check named in `first`, then run the command again. These options add what it cannot find out by itself:

| Option | When |
|---|---|
| `-ProjectRoot 'D:\Apps'` | Your projects are not in the usual folders. For several folders, use the command below the table |
| `-BackupFolder 'D:\AtlasBackup'` | The backup folder exists. An empty one is enough for now. Give the full path on an internal drive. If its drive cannot be told, the plan says so and is not ready |
| `-BackupPasswordSaved` | The backup password is in your password manager. Never type the password here |
| `-EDrive NotUsed` or `Checked` | Only if the computer has an E: drive, which the plan does not trust until you say. Either nothing new goes on it, or you have read its health data |
| `-PrivateReport 'C:\Private\atlas.json'` | You want the full details, saved to a new file. It is refused inside a Git checkout. Do not share that file |

`-File` takes only one project folder. For several:

    powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -Command "& .\install\Start-AtlasPlan.ps1 -ProjectRoot 'D:\Apps','C:\Other apps'; exit `$LASTEXITCODE"

[sample-plan.json](sample-plan.json) is a plan for a made-up desktop without Docker. Part of it:

    "ready": false,
    "first": "docker",
    "stops": ["docker", "compose", "e_drive", "volumes", "backup_folder", "backup_password"],

| Exit code | Meaning |
|---|---|
| 0 | Nothing blocks an isolated Docker rehearsal. Continue with HOST.md section 3 |
| 10 | Something blocks it, or could not be read. Unknown is never treated as ready |
| 1 | The script could not run or the report file was refused. Nothing was changed |

On a Linux host, `python3 install/plan.py coverage /etc/atlas-backup.json homeassistant jellyfin` names any app missing from the encrypted backup, and linux/readiness.sh is the hardware check. The plan's lines about the backup password and share are for that kind of backup too.

## Rehearse, on Linux

    python install/rehearse.py

It needs atlas/requirements.txt, and restic for all but the first step. With Compose present it also checks the Compose file. It takes no path to real data, works in a new temporary folder and removes it. `--image NAME` runs the same steps in containers from a local image that can run Atlas.

It installs a release, backs up with linux/backup.py, restores from the copy and password alone, refuses to install over data newer than the backup, fails on purpose after the new release has started, goes back to the earlier release with the same rows, installs again and repeats twice. Exit code 0 means every step that ran passed. `pending` lists what did not run.

## Judge a gaming trial

    python install/game_trial.py C:\Private\trial

It reads a private folder of [PresentMon](https://github.com/GameTechDev/PresentMon) recordings, for check D3 of [the plan](../process/specs/POOL-01.md). It starts nothing, and its answer names no game or folder. Keep the recordings out of Git.

1. Record at least three rounds. Name each file by condition and round: `A-1.csv`, `B-1.csv`, `C-1.csv`, then `A-2.csv`. Change the order in every round, and keep the scene, settings and length the same.
2. **A** is without new Atlas services, **B** with the core idle, **C** with Gaming on and heavy jobs waiting. **D** and **E** are optional: the same work with one worker and with several.
3. Put what else you measured in `measures.csv`, one line per run. `run` is the first column. The others are listed at the top of the script. For AI, put 0 only if you saw 0.

Each round is compared with its own A. If A alone, or the difference between the rounds, varies by more than a limit, the answer is "too noisy, repeat", unless every round is worse than the limit. A few more stutters than without Atlas can be chance and are only shown. Three rounds can miss a small real rise. More rounds find more. Start recording when the game is in its final window mode, because a new window counts as mixed. Something not measured is never counted as met. Exit code 0 means B and C met every target, 10 that something was missed, noisy or not measured, and 1 that the files cannot be used.

Whether a stutter was felt and the 48 hours of normal use still need a person.

## Follow main by itself

`updater.py` keeps the installed Atlas on the newest main, once the owner allows it. How to set it up, what it leaves to you and how to remove it is in [HOST.md section 13](../HOST.md#13-stay-on-the-newest-main). test_updater_docker.py does real updates of a made-up Atlas, with `ATLAS_NEEDS_UPDATES=1` and Docker.

## If something stops half way

- **The plan stopped or was interrupted.** Run it again. There is nothing to undo.
- **A rehearsal was interrupted.** Run it again. If you used `--image`, `docker ps` may show containers named atlas-rehearsal-. Stop those with `docker compose -p THAT_NAME down`, without `-v`.
- **A real installation fails later.** Use HOST.md section 5. Keep the earlier release and its data folder. Never start the old release on data the new one has opened.

## Still to check for real

What was seen on the owner's own computer is in the private notes. This is the list to work through on any computer.

| Where | What |
|---|---|
| Windows desktop | The command under Windows PowerShell 5.1, real disks, services, ports, shares and refused readings |
| Docker Desktop | Building from the pinned image, health, restart and the named volume |
| Real restore | From a copy that is not on the computer and the saved password alone, then one real app with its counts |
| Another host, only if one is ever used | linux/readiness.sh, Docker Engine, the encrypted backup over the network and a clear failure when its destination is off |

`pretend-windows.ps1` is for the tests. It answers like a Windows desktop with marked secrets in every field, and shows that none reaches the plan. It is not evidence about Windows.

**Read the plan before touching a host.** Find what would change, what would stay running and how to return to the starting state. If a path or service is unfamiliar, record the question privately. Resume from [HOME](../HOME.md) at the first unverified step.
