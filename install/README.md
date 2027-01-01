# Plan and rehearse the installation

*Last edited 31 December 2026.*

The plan reads the Windows desktop and says what is ready. The rehearsal installs made-up data. The trial reader compares recordings of a game. None of the three changes a real computer. The other nine programs look after an installed Atlas:

| Program | What it does | Steps |
|---|---|---|
| desktop_backup.py | Copies the database to another disk, tests a restore and puts a copy back | [HOST.md section 6](../HOST.md#6-installed-on-the-desktop) |
| offsite_backup.py | Sends each finished copy to Google Drive, encrypted, and brings one back with the password alone | [HOST.md section 7](../HOST.md#an-encrypted-copy-in-google-drive) |
| drive_watch.gs | Runs at Google and emails you when the newest copy did not arrive in Google Drive | [The steps at its top](drive_watch.gs) |
| rebuild_check.py | Compares a second Atlas, rebuilt from a copy, with the running one | [HOST.md section 7](../HOST.md#try-the-rebuild-beside-the-running-atlas) |
| restore_app.py | Puts one app's records back from a copy and keeps the rest | [Bring back one app](../Human%20Read-Me/3-At-Home.md#bring-back-one-app) |
| desktop_reporter.py | Sends the desktop's state and backup age to Status | [HOST.md section 9](../HOST.md#9-show-this-computer-on-status) |
| desktop_checkin.py | Checks in with an outside service, which sends an email when the desktop is off | [HOST.md section 11](../HOST.md#11-an-email-when-this-computer-is-off) |
| nextdns_reporter.py | Sends NextDNS's lookup and blocked counts to the Network page | [HOST.md section 12](../HOST.md#12-show-what-nextdns-blocked) |
| updater.py | Installs a newer main after a backup and a trial, and goes back if it does not work. The only one that installs anything | [HOST.md section 13](../HOST.md#13-stay-on-the-newest-main) |
| connect_agents.py, Connect-Agents.cmd | Connects the loop to the real Claude in one sitting, asks before anything is switched on, and takes it back | [HOST.md section 15](../HOST.md#15-let-agents-work-with-claude) |
| connect_github.py, Connect-GitHub.cmd | Lets accepted work become a pull request, takes the owner's key hidden, and takes it back | [HOST.md section 16](../HOST.md#16-let-accepted-work-become-a-pull-request) |
| allowance_reader.py | Sends what is left of the Claude and Codex allowance to the fuel gauge | [HOST.md section 14](../HOST.md#14-read-the-ai-allowance-by-itself) |

## Plan, on Windows

From a new, clean checkout outside every existing app, in an ordinary PowerShell window:

    powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\install\Start-AtlasPlan.ps1

It only reads, and shows a refused reading as unknown. The plan it prints is safe to share: no paths, names, accounts, addresses or serial numbers. Work on the check named in `first`, then run it again. These options add what it cannot find out by itself:

| Option | When |
|---|---|
| `-ProjectRoot 'D:\Apps'` | Your projects are not in the usual folders. For several, use the command below the table |
| `-BackupFolder 'D:\AtlasBackup'` | The backup folder exists, even empty. Give the full path on an internal drive |
| `-BackupPasswordSaved` | The backup password is in your password manager. Never type the password here |
| `-EDrive NotUsed` or `Checked` | Only if there is an E: drive, which the plan does not trust. Either nothing new goes on it, or you have read its health data |
| `-PrivateReport 'C:\Private\atlas.json'` | You want the full details in a new file, outside any Git checkout. Do not share it |

    powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -Command "& .\install\Start-AtlasPlan.ps1 -ProjectRoot 'D:\Apps','C:\Other apps'; exit `$LASTEXITCODE"

[sample-plan.json](sample-plan.json) is the plan of a made-up desktop without Docker. Part of it:

    "ready": false,
    "first": "docker",
    "stops": ["docker", "compose", "e_drive", "volumes", "backup_folder", "backup_password"],

| Exit code | Meaning |
|---|---|
| 0 | Nothing blocks an isolated Docker rehearsal. Continue with HOST.md section 3 |
| 10 | Something blocks it, or could not be read. Unknown is never treated as ready |
| 1 | The script could not run or the report file was refused. Nothing was changed |

**Read the plan before touching a host.** Find what would change, what would stay running and how to return to the start.

On a Linux host, `python3 install/plan.py coverage /etc/atlas-backup.json homeassistant jellyfin` names any app missing from the encrypted backup, and linux/readiness.sh checks the hardware.

## Rehearse, on Linux

    python install/rehearse.py

It needs atlas/requirements.txt, and restic for all but the first step. It works in a temporary folder and removes it. `--image NAME` runs the same steps in containers from a local image. Exit code 0 means every step that ran passed. `pending` lists what did not run.

## Judge a gaming trial

    python install/game_trial.py C:\Private\trial

It reads a private folder of [PresentMon](https://github.com/GameTechDev/PresentMon) recordings, for check D3 of [the plan](../process/specs/POOL-01.md). Its answer names no game or folder. Keep the recordings out of Git.

1. Record at least three rounds, named by condition and round: `A-1.csv`, `B-1.csv`, `C-1.csv`, then `A-2.csv`. Change the order in every round, and keep the scene, settings and length the same. Start when the game is in its final window, because a new window counts as mixed.
2. **A** is without new Atlas services, **B** with the core idle, **C** with Gaming on and heavy jobs waiting. **D** and **E** are optional: the same work with one worker and with several.
3. Put what else you measured in `measures.csv`, one line per run. `run` is the first column, and the others are listed at the top of the script. For AI, put 0 only if you saw 0.

Each round is compared with its own A. "Too noisy, repeat" means that the rounds vary by more than the limit. Three rounds can miss a small real rise. Exit code 0 means B and C met every target, 10 that something was missed, noisy or not measured, and 1 that the files cannot be used. Whether a stutter was felt and the 48 hours of normal use still need a person.

## If something stops half way

- **The plan:** run it again. There is nothing to undo.
- **A rehearsal:** run it again. With `--image`, `docker ps` may show containers named atlas-rehearsal-. Stop those with `docker compose -p THAT_NAME down`, without `-v`.
- **A real installation:** use HOST.md section 5. Keep the earlier release and its data. Never start the old release on data the new one has opened.

## Still to check for real

On any new computer:

- the plan under Windows PowerShell 5.1, with real disks, services, ports, shares and refused readings
- Docker Desktop: the build, health, a restart and the named volume
- a restore from a copy that is not on the computer, then one real app with its counts
- on another host, linux/readiness.sh and the encrypted backup over the network, with a clear failure when its destination is off
