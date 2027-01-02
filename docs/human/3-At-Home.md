# At home

*Last edited 2 January 2027.*

What Atlas does on your server without you, and what to do when something is lost. To set something up, follow [HOME.md](HOME.md) and [HOST.md](../ai/HOST.md), best with an assistant.

## How it runs

Atlas runs in Docker, in a sealed box on your Linux server. After a power cut it starts again by itself, unless the server's disk is locked with a passphrase that someone must type at its keyboard.

The Atlas on your Windows desktop is switched off and kept only as the way back. Never run both at once. What you record on the server is not on the desktop.

## When the server is off or unreachable

Your phone cannot reach Atlas, and nothing at home depends on it. An outside service, Healthchecks.io, emails you when the server has been silent for about 20 minutes, at any hour. Check its power and network, then restart it. Missed bank and job updates run shortly after Atlas starts.

## Updates

New versions come from GitHub after every test there has passed, and install themselves on the server while nobody uses Atlas.

- **By your press:** **Pull from main** updates now.
- **Waiting for your yes:** a version that removes stored data, gets more access to the computer, would replace your settings file, or changes a program outside Atlas's box or how it is built and checked. The Development page says which.

Before each update a backup is made and the new version is tried on a copy of your data. Atlas is then away for about half a minute. If the new version does not work, the old one comes back. Going back later means restoring that backup, so what you recorded since is lost and your devices sign in again.

## Backups

A copy goes from the server to Google Drive every hour, and once a day the newest is restored as a test. Seven daily and four weekly copies stay. They are not encrypted, so whoever gets into that account can read them. **Status** shows how old the last one is and whether the test passed.

Google's sign-in for this can end after 7 days. Atlas reminds you a day before. Signing in again is step 2 of "Hourly copies in Google Drive" in [the server setup](../ai/setup/SETUP.md).

The bank and other connections are in no backup. After a restore you set them up again.

## Bring back one app

If one app's records are damaged, that app alone can go back to a backup, and the others keep everything. This has not been tried on the server, so do it with an assistant. In Atlas's folder:

1. In the folder atlas: `sudo docker compose down`, never with `-v`, which deletes the data.
2. Back in Atlas's folder: `sudo python3 -B install/restore_app.py /srv/atlas-backup finance --dry-run`. It changes nothing and says how many rows would go and come. The other names are `job-search`, `gigcheck`, `burble`, `food`, `resale` and `income`.
3. The same without `--dry-run` does it, with the newest copy. For an older one add `--copy` and the file's name.
4. In the folder atlas: `sudo docker compose up -d --wait`. The same words in the folder above would start another, empty Atlas.

It first keeps a copy of everything and says how to go back. What you changed in that app since the backup is gone. Finance asks the bank again for at most 89 days.

## What cannot be undone

- **`docker compose down -v`.** It deletes Atlas's data. Only a backup brings it back.
- **A deleted older app.** No step does that without your separate yes.
- **A lost backup password,** if you ever use an encrypted copy.

## Moving to another computer

A backup brings Atlas back on another Linux or Windows computer: [how that is kept possible](HOME.md).
