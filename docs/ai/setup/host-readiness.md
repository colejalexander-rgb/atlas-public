# Read what is on a Windows computer

*Last edited 2 January 2027.*

**Only for the way back or a second computer.** Atlas runs on [the home server](../HOST.md), and the desktop is [the way back](WAY-BACK.md).

`Collect-AtlasHostReadiness.ps1` lists what a Windows computer has and runs. It prints JSON and changes nothing: it installs, starts and stops nothing, writes no file and connects to no other computer. For a plan that says what to fix first, use [docs/ai/setup/install.md](install.md), which runs this collector itself.

## Run it

Use a new clone outside active repositories, here in C:\Atlas-check, in an ordinary Windows PowerShell window:

```powershell
Set-Location -LiteralPath 'C:\Atlas-check\install\host-readiness'
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\Collect-AtlasHostReadiness.ps1 -Role Desktop
```

| Add | To |
|---|---|
| `-BackupRoot 'D:\VerifiedBackupFolder'` | Look at your real backup folder |
| `-ProjectRoot 'C:\Atlas'` | Look at your project folders. It checks that folder and known names in it, not the whole disk |
| `-IncludeCli` | Also ask Git (commit, branch, number of changes) and Docker (containers) |
| `-Role Other` | Read another Windows computer. On Linux use linux/readiness.sh |

- The execution policy applies to this one run. If the script is still blocked, read it first, and do not lower the policy of the whole machine.
- Do not use an administrator window to get rid of partial results. A refused reading is unknown, not a pass.
- Use `-IncludeCli` only with repositories and a PATH you trust. It refuses a Docker that is not local, and a changed Git or Docker environment. A refusal is a blocker, no reason to force another context. If it hangs, press Ctrl+C and run it without this option.

**Keep the output private.** It leaves out host names, serial numbers, IP settings, environment values, container arguments and secrets. It still has paths, branch and image names, ports and the state of storage and services. Share only the failed check, a cleaned reason and the next action.

## What a reading does not prove

- **Projects.** A Compose file does not mean that its services run. A clean Git count does not cover ignored files or submodules.
- **Containers.** A missing health check is unknown. A port on 0.0.0.0 does not prove that the internet can reach it: look at the firewall and Tailscale. Check volumes, dependencies and who writes where by hand.
- **Disks.** The health reading is not a SMART test or a read-back. An unknown, unhealthy or read-only disk blocks a migration.
- **Backups.** Dates and counts of files say nothing about whether a copy is complete, encrypted or can be restored.
- **Hardware.** Battery readings do not show battery health. Dedicated graphics memory needs another tool.
- **Remote control.** A service that is present may not be signed in, reachable or started before sign-in to Windows.

## Before anything is moved or cut

Record the date, the result and each open blocker privately. Never write down recovery keys, tokens, account emails or raw logs.

| Gate | What counts as passing | If it fails |
|---|---|---|
| **C1/C2** inventory | App folders, containers, ports, commit and unsaved work, data location, and who restarts each app are confirmed. The old controller is only read, never reused | Stop changing that app. Keep source and data |
| **C3** storage | Each disk in doubt is matched to its hardware, and its SMART data is read. A write and read-back test only with a scratch file and the owner's yes | Put no new data on it. No automatic repair, repartition or erase |
| **C4** backups | Source, settings and consistent data exports are saved separately, with a dated list and a copy off the device. Target age: under 24 hours | Leave the original and its backup alone. No cutover |
| **C5** restore | On another port and path, with outside connections off: counts, a familiar task, version, duration and the way back, per app | No live migration. Find the fault in the copy |
| **D1, D2/D3** another host, only if ever needed | Supported system, enough memory, healthy SSD, wired network, private access, a second way in, and a rehearsed restore | Do not touch the working host. No purchase without the owner |
| **D4** cutover | A stateless page first, then the portal, then one app at a time: stop the old writer, save, restore apart, switch the address, verify, exactly one writer | Stop new writes, keep them, reconcile them into the old source, switch back and start only the old writer. Never restore blindly over either copy |
| **D5** 48-hour observation | Normal use and games, a restart, memory, disk, temperature and scheduled tasks, and the iPhone on cellular | Keep the rollback source until this has passed |
| **B1/B2** remote access | Original BIOS settings recorded, recovery key at hand, and Chrome Remote Desktop and Tailscale back after a restart before Windows sign-in | Never turn off Windows sign-in or encryption. A PIN before start is a blocker: find another way in |
| **B3/B4** smart plug | The plug fits the power supply's inrush, modem and router have power of their own, and off, wait, on works twice with Windows confirmed off | No automatic power cuts. Restore the BIOS setting and bypass the plug. A missing heartbeat or low watts do not prove shutdown |
| **B5** restart | The owner restarts Windows, reconnects and notes the time. Lost Wi-Fi is tried against the simulated controller | Never escalate by itself from lost Wi-Fi, sleep or old readings |

`python static_validate.py` in install/host-readiness checks the collector's text for forbidden commands. It does not run it.
