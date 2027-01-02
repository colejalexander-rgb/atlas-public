# What runs beside Atlas on a Linux server

*Last edited 1 January 2027.*

For the server that takes over from the desktop ([SAFE-05](../specs/SAFE-05.md)). The copies and the Status reading are set up by [SETUP.md](SETUP.md), "Hourly copies in Google Drive". This page is four other programs, and [network activity](#network-activity). **Switch none of them on while the desktop still runs its own,** and only after the desktop's data is restored here, because a restore signs these sign-ins out.

Run the lines as the person's own user, in Atlas's folder, which is /srv/atlas below.

## The updater's account

The updater needs Docker, which amounts to full rights over the server. So it gets an account of its own that nobody signs in to, and that account takes Atlas's folder. Your own user can then read the folder but not change it, and gains no rights.

    sudo useradd --system --create-home --home-dir /var/lib/atlas-updater --shell /usr/sbin/nologin atlas-updater
    sudo chown -R atlas-updater:atlas-updater /srv/atlas && sudo chmod -R go-w /srv/atlas && sudo chmod 755 /srv/atlas
    sudo -u atlas-updater install -d -m 700 /var/lib/atlas-updater/AtlasUpdater /var/lib/atlas-updater/AtlasUpdater/backups

The settings file atlas/.env holds the owner key. Keep it readable by its owner alone:

    sudo chmod 600 /srv/atlas/atlas/.env

`server_timers.py` writes its files only then. Where [SETUP.md](SETUP.md) reads or adds to it, use `sudo`, or do that step first. From now on Git in that folder runs as the account, such as `sudo -u atlas-updater git -C /srv/atlas pull --ff-only`, and [the copy line for the Drive program](SETUP.md) starts with `sudo -u atlas-updater git -C /srv/atlas`. Atlas itself keeps running.

**The way back** removes the copies made before updates with the account, so move any you want first. Switch the updater's timer off, then `sudo chown -R "$USER":root /srv/atlas && sudo chmod 750 /srv/atlas && sudo userdel --remove atlas-updater`.

## The files

    sudo python3 install/server_timers.py /etc/systemd/system
    sudo systemctl daemon-reload

This writes `atlas-server-checkin`, `-updater`, `-changes` and `-allowance` and starts none. The updater's runs as atlas-updater with Docker, the others as you, without it.

## Their sign-ins

    sudo -v; umask 077; mkdir -p ~/AtlasCheckin ~/AtlasReader ~/AtlasAllowance
    owner() { curl -sSf -H @<(sudo sed -n 's/^ATLAS_OWNER_TOKEN=/Authorization: Bearer /p' atlas/.env) -H 'Content-Type: application/json' "$@"; }
    new() { owner -d "{\"name\":\"$1\",\"request_id\":\"$1\",\"scopes\":[\"report\"]}" http://127.0.0.1:8876/v1/identities | python3 -c 'import json,sys; print(json.load(sys.stdin)["token"])'; }
    save() { new "$1" > "$2.new" && mv "$2.new" "$2"; }
    save pull-request-reader-server-1 ~/AtlasReader/token
    new updater-server-1 | sudo -u atlas-updater sh -c 'umask 077; f=/var/lib/atlas-updater/AtlasUpdater/token; cat > $f.new && [ -s $f.new ] && mv $f.new $f'

A name works once. For a lost token or after a restore use the next number, and revoke the old name in Atlas.

The check-in needs the address of a check at [Healthchecks.io](https://healthchecks.io), free: a second check beside the desktop's, **Period** 5 minutes and **Grace Time** 20 minutes. This server stays on, so any silence sends an email. The address is a secret and stays hidden:

    read -r -s -p "Paste the check's address: " A; printf 'server=%s\n' "$A" > ~/AtlasCheckin/address; unset A

The allowance reader needs Claude Code signed in for your user (`claude auth login`). Then give it a sign-in and name it as the reader for Claude:

    save allowance-reader-server-1 ~/AtlasAllowance/token
    R=$(owner http://127.0.0.1:8876/v1/allowance | python3 -c 'import json,sys; print(next(r["revision"] for r in json.load(sys.stdin)["readers"] if r["provider"]=="claude"))')
    owner -d "{\"revision\":$R,\"reader\":\"allowance-reader-server-1\",\"request_id\":\"allowance-server-1\"}" http://127.0.0.1:8876/v1/allowance/claude
    umask 022

## Switching on

Before the updater, both of these must work: `sudo -u atlas-updater git -C /srv/atlas remote get-url origin` shows the https address at github.com, and `sudo docker compose config -q` in atlas/ says nothing. A `COMPOSE_FILE` line copied from Windows needs `:` where it has `;`.

Try each once, then switch its timer on. `status=0/SUCCESS` must show.

    sudo systemctl start atlas-server-checkin && systemctl status atlas-server-checkin
    sudo systemctl enable --now atlas-server-checkin.timer

The same two lines with `changes`, `updater` and `allowance`. The logs are `log.txt` in each folder above and in the updater's. The updater installs nothing until you ask in Atlas. Then switch off the desktop's **Atlas check-in** task, and after that pause its check at Healthchecks.io.

To switch one off: `sudo systemctl disable --now atlas-server-NAME.timer`.

**Not covered.** Setting up agents (HOST.md section 15) writes Atlas's settings and needs Docker, and has no tried way on this server yet. The program under [/usr/local/lib/atlas-drive](SETUP.md) that sends the copies does not follow the updater. Run its copy line again when it changes.

## Network activity

For **Status** ([MON-01 v4](../specs/MON-01.md#mon-01-v4)). Atlas's container cannot see the computer's network, so a small program keeps running beside it. It has no administrator rights and uses the reporter's sign-in, which can only report. This one needs no account of the person's and may run at any time after [the reporter](SETUP.md#13-show-the-servers-status-in-atlas), whose file and sign-in it uses. First look, which sends nothing:

    python3 linux/network_reader.py --print

It must name your network cards. Install it:

    sudo install -D -m 644 linux/reporter.py /usr/local/lib/atlas/reporter.py
    sudo install -D -m 644 linux/network_reader.py /usr/local/lib/atlas/network_reader.py
    sudo python3 /usr/local/lib/atlas/network_reader.py --units /etc/systemd/system
    sudo systemctl daemon-reload
    sudo systemctl enable --now atlas-network-reader.service
    systemctl status atlas-network-reader.service

The last line must say **active (running)**, and **Status** shows download and upload within a few seconds. If not, `journalctl -u atlas-network-reader` says why. If it cannot reach Atlas while Atlas runs, check that Docker's `userland-proxy` has not been turned off. After either program changes, run both `install` lines again, then `sudo systemctl restart atlas-network-reader.service`. To turn it off: `sudo systemctl disable --now atlas-network-reader.service`.
