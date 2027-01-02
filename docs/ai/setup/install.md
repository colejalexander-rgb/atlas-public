# Plan and rehearse the installation

*Last edited 2 January 2027.*

**Only for the way back or a second computer.** Atlas runs on [the home server](../HOST.md), and the desktop is [the way back](WAY-BACK.md).

The plan reads a Windows computer and says what is ready. The rehearsal installs made-up data. The trial reader compares recordings of a game. None of the three changes a real computer. What must stay so:

- The plan only reads, and is made to be shared: it holds no name, path, address or serial number. A private report is refused inside a Git checkout.
- Unknown is never ready. A check that could not run says so.
- The rehearsal works only in a new temporary folder, takes no path to real data and stops only what it started. No command that removes a volume may appear in install/.

The other programs in install/ are in [HOST.md](../HOST.md). desktop_reporter.py runs only on Windows.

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

[sample-plan.json](../../../install/sample-plan.json) is the plan of a made-up desktop without Docker. Part of it:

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

It reads a private folder of [PresentMon](https://github.com/GameTechDev/PresentMon) recordings. Its answer names no game or folder. Keep the recordings out of Git.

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
