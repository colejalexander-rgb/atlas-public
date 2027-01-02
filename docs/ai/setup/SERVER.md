# What runs beside Atlas on the server

*Last edited 2 January 2027.*

Small programs outside Atlas's container. Each can only report, apart from the updater and light sleep. [SETUP.md](SETUP.md) sets up the copies and the Status reading first. What each one does is in [HOST.md](../HOST.md), from section 8 on.

| Timer or service | Runs as | Set up |
|---|---|---|
| atlas-drive-copy, atlas-drive-drill | root | [SETUP.md](SETUP.md#hourly-copies-in-google-drive) |
| atlas-reporter, atlas-drive-reader | no rights, and root | [SETUP.md](SETUP.md#13-show-the-servers-status-in-atlas) |
| atlas-network-reader | no rights | [Below](#network-activity) |
| atlas-light-sleep | root, held to one file | [Below](#light-sleep) |
| atlas-server-updater | atlas-updater, with Docker | Here |
| atlas-server-checkin, -changes and -allowance | you, without Docker | Here |

Run the lines as your own user in /srv/atlas. Make sign-ins only after any restore, because a restore ends them. **Never run one of these while another computer runs its twin.**

**What stays so.** Each runs as the table says, and only the updater gets Docker. The timer files start nothing by themselves and are refused while other accounts can open atlas/.env or change the updater's folder.

## The updater's account

Docker amounts to full rights over the server. So the updater has an account that nobody signs in to, which owns Atlas's folder. Your own user can only read it.

    sudo useradd --system --create-home --home-dir /var/lib/atlas-updater --shell /usr/sbin/nologin atlas-updater
    sudo chown -R atlas-updater:atlas-updater /srv/atlas && sudo chmod -R go-w /srv/atlas && sudo chmod 755 /srv/atlas
    sudo -u atlas-updater install -d -m 700 /var/lib/atlas-updater/AtlasUpdater /var/lib/atlas-updater/AtlasUpdater/backups
    sudo chmod 600 /srv/atlas/atlas/.env

Git in that folder now runs as the account: `sudo -u atlas-updater git -C /srv/atlas status`. Run Python there as root only with `-B`, so that it leaves no files of root's behind.

**To undo it** move any copies made before updates that you want, and switch the updater's timer off. Then `sudo chown -R "$USER":root /srv/atlas && sudo chmod 750 /srv/atlas && sudo userdel --remove atlas-updater`.

## The files

    sudo python3 -B install/server_timers.py /etc/systemd/system
    sudo systemctl daemon-reload

## Their sign-ins

    sudo -v; umask 077; mkdir -p ~/AtlasCheckin ~/AtlasReader ~/AtlasAllowance
    owner() { curl -sSf -H @<(sudo sed -n 's/^ATLAS_OWNER_TOKEN=/Authorization: Bearer /p' atlas/.env) -H 'Content-Type: application/json' "$@"; }
    new() { owner -d "{\"name\":\"$1\",\"request_id\":\"$1\",\"scopes\":[\"report\"]}" http://127.0.0.1:8876/v1/identities | python3 -c 'import json,sys; print(json.load(sys.stdin)["token"])'; }
    save() { new "$1" > "$2.new" && mv "$2.new" "$2"; }
    save pull-request-reader-server-1 ~/AtlasReader/token
    new updater-server-1 | sudo -u atlas-updater sh -c 'umask 077; f=/var/lib/atlas-updater/AtlasUpdater/token; cat > $f.new && [ -s $f.new ] && mv $f.new $f'

A name works once. After a loss or restore use the next number and revoke the old name in Atlas. The updater's name must start with `updater-`.

The check-in needs the address of a check at [Healthchecks.io](https://healthchecks.io), free, with **Period** 5 minutes and **Grace Time** 20 minutes. It is a secret and stays hidden:

    read -r -s -p "Paste the check's address: " A; printf 'server=%s\n' "$A" > ~/AtlasCheckin/address; unset A

The allowance reader needs Claude Code signed in for your user (`claude auth login`). Then give it a sign-in and name it as the reader for Claude:

    save allowance-reader-server-1 ~/AtlasAllowance/token
    R=$(owner http://127.0.0.1:8876/v1/allowance | python3 -c 'import json,sys; print(next(r["revision"] for r in json.load(sys.stdin)["readers"] if r["provider"]=="claude"))')
    owner -d "{\"revision\":$R,\"reader\":\"allowance-reader-server-1\",\"request_id\":\"allowance-server-1\"}" http://127.0.0.1:8876/v1/allowance/claude
    umask 022

## Switching on

Before the updater, both of these must work: `sudo -u atlas-updater git -C /srv/atlas remote get-url origin` shows the https address at github.com, and `sudo docker compose config -q` in atlas/ says nothing.

Try each once, then switch its timer on. `status=0/SUCCESS` must show.

    sudo systemctl start atlas-server-checkin; systemctl status atlas-server-checkin
    sudo systemctl enable --now atlas-server-checkin.timer

The same two lines with `changes`, `updater` and `allowance`. The logs are `log.txt` in each folder above and in the updater's. The updater installs nothing until you ask in Atlas.

To switch one off: `sudo systemctl disable --now atlas-server-NAME.timer`.

## After an update

The updater renews /srv/atlas. These copies, which run without its rights or as root, it does not:

| Changed | Do |
|---|---|
| Anything the Drive copies use | Step 1's `rm` and `git archive` lines in [SETUP.md](SETUP.md#hourly-copies-in-google-drive) |
| linux/reporter.py | Its `install` line. Status says when the copy is old |
| linux/drive_reader.py, linux/network_reader.py, linux/atlas-light-sleep.service | Its `install` line, then restart the service |

Renew them after Atlas itself. When you go back to an older Atlas, put them back first.

## Network activity

Atlas's container cannot see the computer's network, so this runs beside it. It uses the reporter's sign-in and file, so do [the reporter](SETUP.md#13-show-the-servers-status-in-atlas) first. `python3 linux/network_reader.py --print` sends nothing and must name your network cards. Install it:

    sudo install -D -m 644 linux/reporter.py /usr/local/lib/atlas/reporter.py
    sudo install -D -m 644 linux/network_reader.py /usr/local/lib/atlas/network_reader.py
    sudo python3 /usr/local/lib/atlas/network_reader.py --units /etc/systemd/system
    sudo systemctl daemon-reload
    sudo systemctl enable --now atlas-network-reader.service
    systemctl status atlas-network-reader.service

The last line must say **active (running)**, and **Status** shows download and upload within a few seconds. If not, `journalctl -u atlas-network-reader` says why. If it cannot reach Atlas while Atlas runs, check that Docker's `userland-proxy` has not been turned off. To turn it off: `sudo systemctl disable --now atlas-network-reader.service`.

## Light sleep

Only for a server whose idle processor sleeps so deeply that its network card loses data. Measured on 2 January 2027: 2 to 4% was lost, and 12 MB from far away took 38 seconds or more. Light sleep lost nothing, took about a second and used about 2 watts more. A rising `rx_missed` in `sudo ethtool -S CARD` shows the fault.

    sudo install -m 644 linux/atlas-light-sleep.service /etc/systemd/system/
    sudo systemctl daemon-reload
    sudo systemctl enable --now atlas-light-sleep.service

To undo it: `sudo systemctl disable --now atlas-light-sleep.service`.
