# What runs beside Atlas on a Linux server

*Last edited 1 January 2027.*

For the server that takes over from the desktop ([SAFE-05](../specs/SAFE-05.md)). The copies and the Status reading are set up by [SETUP.md](SETUP.md), "Hourly copies in Google Drive". This page is the other four programs. **Switch none of them on while the desktop still runs its own,** or two computers check in, ask GitHub or update.

Run everything as the user who owns Atlas's folder, in that folder.

## The files

    sudo python3 install/server_timers.py /etc/systemd/system
    sudo systemctl daemon-reload

This writes `atlas-server-checkin`, `-updater`, `-changes` and `-allowance` and starts none. Each runs as that user. Only the updater is given Docker.

## Their sign-ins

    umask 077; mkdir -p ~/AtlasCheckin ~/AtlasUpdater/backups ~/AtlasReader
    ask() { curl -sSf -H @<(sed -n 's/^ATLAS_OWNER_TOKEN=/Authorization: Bearer /p' atlas/.env) -H 'Content-Type: application/json' -d "$1" http://127.0.0.1:8876/v1/identities | python3 -c 'import json,sys; print(json.load(sys.stdin)["token"])'; }
    ask '{"name":"updater-server-1","request_id":"updater-server-1","scopes":["report"]}' > ~/AtlasUpdater/token
    ask '{"name":"pull-request-reader-server-1","request_id":"pulls-server-1","scopes":["report"]}' > ~/AtlasReader/token

The check-in needs the address of a check at [Healthchecks.io](https://healthchecks.io), free: a second check beside the desktop's, **Period** 5 minutes and **Grace Time** 20 minutes. This server stays on, so any silence sends an email. The address is a secret and stays hidden:

    read -r -s -p "Paste the check's address: " A; printf 'server=%s\n' "$A" > ~/AtlasCheckin/address; unset A

The allowance reader gets its sign-in when agents are set up ([HOST.md section 15](../HOST.md#15-let-agents-work-with-claude)).

## Switching on

Try each once, then switch its timer on. `status=0/SUCCESS` must show.

    sudo systemctl start atlas-server-checkin && systemctl status atlas-server-checkin
    sudo systemctl enable --now atlas-server-checkin.timer

The same two lines with `changes`, then `updater`. Do `allowance` after the agents. The logs are `log.txt` in each folder above and `~/AtlasAllowance/log.txt`.

The updater installs nothing until you ask in Atlas. Before its first start, `python3 install/updater.py --backup ~/AtlasUpdater/backups --print` must show `trouble` as null, as [HOST.md section 13](../HOST.md#13-stay-on-the-newest-main) explains. Pause the desktop's check at Healthchecks.io.

To switch one off: `sudo systemctl disable --now atlas-server-NAME.timer`.

**Not covered.** The program under [/usr/local/lib/atlas-drive](SETUP.md) that sends the copies does not follow the updater. Run its copy line again when it changes.
