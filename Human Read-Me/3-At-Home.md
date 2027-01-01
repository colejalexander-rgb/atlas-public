# At home

*Last edited 31 December 2026.*

This page says what Atlas does on your desktop without you, and what to do when something is lost. For setting something up, follow [HOME.md](../HOME.md) and [HOST.md](../HOST.md), one step at a time and best with an assistant.

## How it runs

Atlas runs in Docker, in a sealed box beside your older apps. It starts after you sign in to Windows. It has a small limit on memory and processor, so games come first.

## A night off

Turning the desktop off does no harm. Your phone cannot reach Atlas meanwhile. After you sign in to Windows again:

1. Atlas starts by itself.
2. Missed bank and job updates run about a minute later.
3. A missed backup is made within about an hour. **Status** shows its age.

If the desktop goes silent between 8:00 and 20:00, an outside service, Healthchecks.io, emails you after about 20 minutes. If it goes silent later, the service waits until the next day.

If Atlas does not come back, open Docker Desktop from the Start menu and wait two minutes.

## Updates

New versions come from GitHub after every test there has passed. The switch is on the Development page.

- **By itself:** with automatic updates on, Atlas updates while nobody uses it, at most once an hour.
- **By your press:** **Pull from main** updates now.
- **Always waiting for your press:** a version that changes stored data, Atlas's settings or a program on the computer. The page names which. Your one press covers all of it, and the page says afterwards what changed in your data.

Before each update a backup is made and the new version is tried on a copy of your data. Atlas is then away for about half a minute. If the new version does not work, the old one comes back. Going back later means restoring that backup, so what you recorded since is lost and your devices sign in again.

## Backups

| Copy | Where | State |
|---|---|---|
| Every night | The second disk of the desktop | On, checked by a restore test every week |
| Away from the computer | Google Drive | On, and not encrypted: whoever gets into that account can read it |
| Encrypted | Google Drive | Built and set aside for now |

Until step 7 of [HOME.md](../HOME.md#7-three-backup-checks-before-atlas-replaces-an-app--hard-gate) has passed, keep your older apps and their data too.

## Bring back one app

If one app's records are damaged, that app alone can go back to a backup. The others keep everything. It had not been tried on Windows on 30 December 2026, so do it with an assistant.

1. In `C:\Atlas\atlas`: `docker compose down`, never with `-v`, which deletes the data.
2. In `C:\Atlas`: `python install/restore_app.py D:\AtlasBackup finance --dry-run`. It changes nothing and says how many rows would go and come. The other names are `job-search`, `gigcheck`, `burble`, `resale` and `income`.
3. The same without `--dry-run` does it. It takes the newest copy. For an older one add `--copy` and the name of the file.
4. In `C:\Atlas\atlas`: `docker compose up -d --wait`. In `C:\Atlas` the same words would start another, empty Atlas. Then reload open pages.

It first keeps a copy of everything in `D:\AtlasBackup\before-one-app` and says how to go back. What you changed in that app since the backup is gone. Finance asks the bank again for at most 89 days. Job Search gets back what the older app has.

## What cannot be undone

- **A lost backup password.** Nobody can open an encrypted copy without it.
- **`docker compose down -v`.** It deletes Atlas's data. Only a backup brings it back.
- **A deleted older app.** No step does that without your separate yes.

## Moving to another computer

Atlas is not tied to this desktop. A backup brings it back on another Windows or Linux computer: [how that is kept possible](../HOME.md#moving-to-another-computer). No move is planned.
