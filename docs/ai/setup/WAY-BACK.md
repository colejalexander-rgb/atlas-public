# The way back to the Windows desktop

*Last edited 2 January 2027.*

Atlas runs on the [home server](../HOST.md). The desktop's Atlas is switched off and kept for the day the server fails for long. Going back needs the owner's yes. **Never both at once:** they would ring the phone twice, and their records would drift apart.

The full Windows guide, with every task, is [HOST.md as it was on 1 January 2027](https://github.com/colejalexander-rgb/atlas-public/blob/c5b3956/docs/ai/HOST.md).

1. **Stop the server.** If it still works, take a last copy, which also goes to Google:

        sudo systemctl start atlas-drive-copy
        sudo systemctl disable --now atlas-server-updater.timer atlas-drive-copy.timer atlas-drive-drill.timer
        sudo tailscale serve --https=443 off
        cd /srv/atlas/atlas && sudo docker compose down

   If it does not work, pull its plug, so that it cannot come back by itself.
2. **Fetch the copy.** On the Google Drive website download the newest `atlas-DATE.db` and its `.json` from AtlasCopies into a new folder `AtlasReturn` in your user folder.
3. **Bring the desktop to main,** because older code cannot open newer data. Start Docker Desktop from the Start menu. In PowerShell:

        cd C:\Atlas
        git switch main
        git pull --ff-only
        cd atlas
        docker compose down
        docker compose build
        cd ..
        python install/desktop_backup.py restore $HOME\AtlasReturn
        cd atlas
        docker compose up -d --wait
        tailscale serve --bg --https=443 http://127.0.0.1:8876

4. **Sign in** with the owner token in `C:\Atlas\atlas\.env`, at the desktop's own Tailscale address. Look through your records, then add your devices again. Connect the bank and ChatGPT again and turn alerts on.
5. **Backups first.** `Enable-ScheduledTask "Atlas backup"` and `"Atlas restore test"`. They copy to the second disk.
6. **The other tasks,** "Atlas status", "Atlas pull requests", "Atlas check-in", "Atlas allowance" and "Atlas updater", need a new sign-in each, except the check-in. The full guide has the lines. Resume the desktop's check at Healthchecks.io, and pause the server's.
7. Delete `AtlasReturn`. It holds your records unencrypted.

The desktop is reachable only while it is on and you are signed in to Windows. To return to the server, do the same the other way round: a fresh copy, the desktop's Atlas and its tasks off, then [a restore](../HOST.md#6-installed-on-the-server).

Never run `docker compose down -v` on either computer. It deletes the data.
