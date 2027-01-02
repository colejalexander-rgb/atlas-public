# Run Atlas on a Linux computer

*Last edited 1 January 2027.*

**Not part of the current plan.** Atlas runs on the Windows desktop, and [HOME.md](../../human/HOME.md) is the order to follow there. This guide keeps a move to another computer possible. Never run its installer on the desktop.

It takes a 64-bit computer from empty to a running Atlas with Ubuntu Server 26.04 LTS, Docker Engine, Tailscale and encrypted backups, in about half a day. Steps 1 and 2 change nothing, and **step 4 erases the disk**. If the computer already runs Linux with Docker, start at step 10.

It was followed on a simulated computer on 29 December 2026. Real hardware, the lid, power loss, the router, disk encryption, Tailscale, Wi-Fi and the Windows steps in step 12 are untried.

| Part | At least | Better |
|---|---|---|
| Processor | 64-bit Intel or AMD, 2 cores | 4 cores |
| Memory | 4 GB for Atlas, its reporters and backups | 8 GB, which also allows Home Assistant and Jellyfin |
| Disk | A healthy 120 GB SSD | 240 GB, under 50% worn |
| Network | A cable, or a USB adapter that Linux detects | Built-in Ethernet |
| Condition | Stays on for 15 minutes under load. **A swollen battery: stop and do not charge it** | A firmware that starts by itself after a power cut |

`sudo bash readiness.sh` in the linux folder checks most of this and changes nothing. A result that says unknown is not a pass.

Type steps 5 and 6 at the server's own keyboard, and the rest from the desktop, where you can paste. Nothing shows while you type a password. Words in capitals, such as `USER` and `SERVER_IP`, are yours to replace. Never put passwords, tokens, recovery keys or addresses in Git or shared notes.

## 1. Save the old files

1. Look through every account on the computer and any extra drives.
2. Connect an external drive with enough space. In PowerShell copy each account's folder, with your own paths. The first line makes the folder, because robocopy stops if it cannot write its log there:

       mkdir "F:\Old files"
       robocopy "C:\Users\NAME" "F:\Old files\NAME" /E /XJ /R:1 /W:1 /LOG:"F:\Old files\copy-log NAME.txt"

3. Read the end of the log. The FAILED column must be 0, or you must know what each failure was.
4. Export browser passwords and bookmarks that are not synced. Note software licences.
5. If the disk uses BitLocker, save its recovery key somewhere other than this computer.
6. Plug the drive into **another computer**. Open at least ten files of different types, including the oldest and the largest.

**Stop here** unless the files open there. Keep that drive unplugged until setup is finished.

## 2. Decide on disk encryption before the wipe

| | Off | On (LUKS) |
|---|---|---|
| After a power cut or update | The server starts by itself | Someone must type the passphrase at its keyboard |
| If it is stolen | Anyone can read its disk, including Atlas's database and saved keys | The disk is unreadable without the passphrase |

Changing this later means reinstalling. Backups are encrypted either way.

## 3. Make the installer

1. On Windows download `ubuntu-26.04.1-live-server-amd64.iso`, or a newer 26.04 one, from [releases.ubuntu.com/26.04](https://releases.ubuntu.com/26.04/).
2. Check it. The result must match the line for that file in [SHA256SUMS](https://releases.ubuntu.com/26.04/SHA256SUMS):

       Get-FileHash .\ubuntu-26.04.1-live-server-amd64.iso -Algorithm SHA256

3. Write it to an empty USB stick of 4 GB or more with balenaEtcher or Rufus, which erases the stick. See [Ubuntu's instructions](https://ubuntu.com/tutorials/create-a-usb-stick-on-windows).

To test the hardware first, start an **Ubuntu Desktop** stick of 8 GB, choose Try Ubuntu, copy the linux folder over and open a terminal in it and run these lines. Nothing is installed on the computer's disk:

    sudo apt update && sudo apt install -y smartmontools
    sudo bash readiness.sh

## 4. Confirm the right disk, then install

1. Unplug every external drive except the installer. Connect Ethernet and the charger. [Ubuntu's guide](https://ubuntu.com/server/docs/tutorial/basic-installation/) shows the screens.
2. Start from the USB stick. The boot menu key is usually F12, F9, F10 or Esc.
3. There is no mouse. Move with Tab and the arrow keys, tick with Space, and press Enter on **Done**. If it offers a newer installer, continue without updating. Keep Ubuntu Server, not the minimized one, the network and an empty proxy as they are. At the mirror wait for "This mirror location passed tests".
4. At storage choose **Use an entire disk**. **Read the disk's model and size on screen** and compare them with the readiness report. The installer stick is the small one.
5. LUKS on this screen is the encryption of step 2. If you turn it on, store the passphrase in your password manager first.
6. The storage summary is the last safe point. **Confirming "destructive action" erases the disk.** If the model or size is not what you expect, go back or switch the computer off.
7. Fill in the profile. **Save the username and password in your password manager.** The username is `USER` in this guide. Give the server a plain name such as `atlas`, because it becomes part of the Tailscale address, which can appear in public certificate records.
8. At Ubuntu Pro keep **Skip for now**.
9. Tick **Install OpenSSH server**, which step 7 needs. Skip any list of extra snaps, including Docker. This guide uses Docker's own packages.
10. The end downloads updates and can look stuck for minutes. Wait for **Reboot Now**, choose it, and remove the stick when asked.

## 5. Update and use the whole disk

    sudo apt update && sudo apt full-upgrade -y
    df -h /
    sudo vgs

If `VFree` is large, the installer left space unused. For the default layout, add it with:

    sudo lvextend --resizefs -l +100%FREE /dev/ubuntu-vg/ubuntu-lv

Set the time zone, then check that it is right and synchronized:

    timedatectl list-timezones | grep America
    sudo timedatectl set-timezone America/YOUR_CITY
    timedatectl

[Security updates](https://ubuntu.com/server/docs/how-to/software/automatic-updates/) install by themselves each day, but the server does not restart by itself. Look for `/var/run/reboot-required` weekly. Update Docker and Tailscale by hand with `apt`.

## 6. Give it a fixed address

In your router reserve the server's current address for its **Ethernet** connection, a DHCP reservation or static lease. The hardware address is on the `link/ether` line of `ip link`. Restart the server and see with `ip -brief address` that the address is the same. Never open or forward a router port.

## 7. Sign in with a key

On your Windows desktop, in PowerShell. Give the key a passphrase. If it says the key already exists, answer **n** and use the key you have, because replacing it locks you out of whatever uses it:

    ssh-keygen -t ed25519
    type $env:USERPROFILE\.ssh\id_ed25519.pub | ssh USER@SERVER_IP "mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
    ssh USER@SERVER_IP

Keep that session **open**. Only if the key worked, turn password sign-in off:

    printf 'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin no\n' | sudo tee /etc/ssh/sshd_config.d/10-atlas.conf
    sudo sshd -t && sudo systemctl restart ssh
    sudo sshd -T | grep -E '^(passwordauthentication|permitrootlogin)'

Both must say `no`. Sign in again in a **second** window before closing the first. If that fails, delete the file in the first window and restart ssh. The server's own keyboard always works.

Then allow only SSH through the firewall. It warns that connections may be disrupted. Answer **y**:

    sudo ufw allow OpenSSH
    sudo ufw enable

`sudo ufw status` must say active and list OpenSSH. Published Docker ports [bypass ufw](https://docs.docker.com/engine/network/packet-filtering-firewalls/#docker-and-ufw), so keep Atlas on `127.0.0.1` only.

## 8. Lid, sleep and power loss

Turn sleep off. The lid lines do no harm on a computer without one:

    sudo mkdir -p /etc/systemd/logind.conf.d
    printf '[Login]\nHandleLidSwitch=ignore\nHandleLidSwitchExternalPower=ignore\nHandleLidSwitchDocked=ignore\n' | sudo tee /etc/systemd/logind.conf.d/60-atlas.conf
    sudo systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target
    sudo reboot

Leave it alone for an hour, with the lid closed if there is one, and check that SSH still answers.

For a power cut:

1. In the firmware settings turn on Power On with AC, Wake on AC or AC Recovery. Not every computer has one.
2. If there is a battery charge limit, set it near 80%, because a battery held at 100% for years is more likely to swell. Check its shape monthly.
3. Test it. Shut down cleanly, unplug the charger, wait a minute and plug it in again. If it does not start, someone has to press the power button after a long cut.

## 9. Docker Engine

From [Docker's Ubuntu page](https://docs.docker.com/engine/install/ubuntu/). Paste without the leading spaces: the closing `EOF` must start its line. The first command may say nothing is installed.

    sudo apt remove $(dpkg --get-selections docker.io docker-compose docker-compose-v2 docker-doc docker-buildx podman-docker containerd runc | cut -f1)
    sudo apt install -y ca-certificates curl
    sudo install -m 0755 -d /etc/apt/keyrings
    sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
    sudo chmod a+r /etc/apt/keyrings/docker.asc
    sudo tee /etc/apt/sources.list.d/docker.sources <<EOF
    Types: deb
    URIs: https://download.docker.com/linux/ubuntu
    Suites: $(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}")
    Components: stable
    Architectures: $(dpkg --print-architecture)
    Signed-By: /etc/apt/keyrings/docker.asc
    EOF
    sudo apt update
    sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
    sudo docker run --rm hello-world

Keep logs from filling the disk:

    echo '{"log-driver": "local"}' | sudo tee /etc/docker/daemon.json
    sudo systemctl restart docker

The `docker` group is [the same as root](https://docs.docker.com/engine/install/linux-postinstall/), so this guide keeps typing `sudo` instead.

## 10. Atlas

On the desktop, in PowerShell, update the checkout from HOME.md step 1 and pack it into one file, so that the server needs no GitHub login. If that folder is gone, download it again with the first command in HOME.md:

    cd C:\Atlas-check
    git pull --ff-only
    git rev-parse main
    git bundle create atlas.bundle main
    scp atlas.bundle USER@SERVER_IP:

On the server:

    git clone -b main atlas.bundle atlas
    cd atlas
    git rev-parse HEAD
    (umask 077; set -C; python3 -c 'import secrets; print("ATLAS_OWNER_TOKEN="+secrets.token_urlsafe(32))' > .env)
    sudo docker compose up --build -d --wait
    curl -f http://127.0.0.1:8876/v1/health

The long code from `git rev-parse` must be the same on both computers. Copy the token from `.env` into your password manager. The line that makes `.env` refuses to replace an existing one, because that would lose its token. Use made-up data only for now.

To see Atlas before Tailscale is set up, run this on the desktop, leave the window open and visit http://127.0.0.1:8877 there:

    ssh -L 8877:127.0.0.1:8876 USER@SERVER_IP

## 11. Tailscale

Download the [Linux installer](https://tailscale.com/docs/install/linux), look at it, then run it:

    curl -fsSL https://tailscale.com/install.sh -o tailscale-install.sh
    less tailscale-install.sh
    sudo sh tailscale-install.sh
    sudo tailscale up
    tailscale status

1. Open the printed link and sign in. A free personal plan is enough. Do not start a trial or paid plan.
2. In the admin console open this machine and [disable key expiry](https://tailscale.com/kb/1028/key-expiry), or it drops off the network in some months. Remove it there if the computer is ever lost.
3. Tell Atlas the server's full Tailscale name, as the admin console shows it, or it refuses the phone. In the `atlas` folder:

       echo 'ATLAS_TS_HOST=atlas.example.ts.net' >> .env
       sudo docker compose up -d --wait

4. Follow [HOST.md section 4](../HOST.md#4-tailscale-serve-and-client-recovery). Of its section 3 use only the phone sign-in's Linux commands. Never turn on Funnel.
5. Once that trial has passed, `sudo tailscale serve --bg --https=443 http://127.0.0.1:8876` keeps it on, also after a restart. `sudo tailscale serve --https=443 off` stops it.

## 12. Encrypted backup and a restore test

**Not on the first day.** Do step 13 first and come back once the server has run well for a few days. Until then, losing its disk loses everything in Atlas, so keep only made-up or replaceable data there.

The first destination is a Windows computer on the same network, called the desktop here. That covers losing the server, not theft, fire or malware that reaches both. An external drive that is unplugged between backups is better. Mounted at `/mnt/backup`, it follows the same steps from "The first backup" on.

### On the desktop

Choose a drive whose health you have checked. In the router reserve the desktop's address as in step 6. In Windows set the home network to **Private**.

Open PowerShell **as administrator**. Change `D:\AtlasBackup` if you chose another drive, and replace `SERVER_ADDRESS`. Make a long random password for the new account in your password manager. Enter one line at a time, because the second asks for it:

    $folder = "D:\AtlasBackup"
    New-LocalUser atlas-backup -Password (Read-Host "Password for atlas-backup" -AsSecureString) -PasswordNeverExpires
    New-Item -ItemType Directory -Force $folder
    icacls $folder /inheritance:r /grant:r "SYSTEM:(OI)(CI)F" "Administrators:(OI)(CI)F" "atlas-backup:(OI)(CI)M"
    New-SmbShare -Name AtlasBackup -Path $folder -ChangeAccess atlas-backup
    New-NetFirewallRule -DisplayName "Atlas backup" -Direction Inbound -Protocol TCP -LocalPort 445 -RemoteAddress SERVER_ADDRESS -Profile Private -Action Allow
    Get-SmbShare
    Get-SmbShareAccess AtlasBackup

The last command must list only `atlas-backup`. Do not add that account to any group. `Get-SmbShare` lists every shared folder. Remove or restrict any other that allows Everyone, because this account can open it too. Never forward port 445 in the router. From now on only an administrator window can open the folder, also for the plan in docs/ai/setup/install.md.

### On the server

Install [restic](https://restic.readthedocs.io/en/stable/) and the support for Windows shares, then store the backup password. Use the one you saved for the plan, or make a long random one in your password manager first. It is not the Windows account's password. Enter one line at a time, or a question takes the next line as its answer:

    sudo apt install -y restic cifs-utils
    sudo install -d -m 700 /root/atlas-backup
    read -r -s -p 'Backup password: ' BACKUP_PASS; echo
    printf '%s\n' "$BACKUP_PASS" | sudo sh -c 'umask 077; cat > /root/atlas-backup/password'
    unset BACKUP_PASS

**Without that password nobody can open the backup.**

Save the Windows account's sign-in, again one line at a time:

    read -r -s -p 'Password for atlas-backup: ' WINPASS; echo
    printf 'username=atlas-backup\npassword=%s\n' "$WINPASS" | sudo sh -c 'umask 077; cat > /root/atlas-backup/desktop'
    unset WINPASS

Connect the folder. Replace `DESKTOP_ADDRESS`. It connects when it is used, so the server still starts when the desktop is off:

    sudo mkdir -p /mnt/backup
    echo '//DESKTOP_ADDRESS/AtlasBackup /mnt/backup cifs credentials=/root/atlas-backup/desktop,vers=3.1.1,uid=0,gid=0,file_mode=0600,dir_mode=0700,noauto,nofail,_netdev,x-systemd.automount,x-systemd.idle-timeout=10min,x-systemd.mount-timeout=30 0 0' | sudo tee -a /etc/fstab
    sudo systemctl daemon-reload
    sudo systemctl restart remote-fs.target
    sudo ls /mnt/backup
    findmnt -t cifs

**Stop if** `findmnt` does not show the desktop's folder, and fix that first. To undo it, delete that one line from `/etc/fstab` and run `sudo systemctl daemon-reload`.

### The first backup

Create the settings file. `FOLDER` is the full path of your `atlas` folder:

    sudo tee /etc/atlas-backup.json <<'EOF'
    {"repository": "/mnt/backup/atlas",
     "password_file": "/root/atlas-backup/password",
     "compose": "FOLDER",
     "state": "/var/lib/atlas-backup"}
    EOF

As each app moves here, add its settings folder to the same file, for example `"include": {"homeassistant": "/srv/ha-config"}`. Stop that app for the backup or point at its own export, because files copied while they are written may not restore cleanly. Leave media out.

Then create the repository, take the first backup and prove that it can be restored. Atlas keeps running:

    sudo python3 linux/backup.py init
    sudo python3 linux/backup.py run
    sudo python3 linux/backup.py drill
    sudo python3 linux/backup.py status

`drill` reads every stored byte, restores the newest copy and compares it. restic [advises against](https://restic.readthedocs.io/en/stable/030_preparing_a_new_repo.html) Windows shares because of older Linux kernels, so if `drill` ever reports damage, stop and use an external drive.

### Two more checks

**Restore without the server.** On the desktop, in PowerShell as administrator:

    winget install --exact --id restic.restic

Open a new administrator window, and type the password from your password manager:

    restic -r D:\AtlasBackup\atlas restore latest --target C:\atlas-restore-test
    Get-ChildItem C:\atlas-restore-test -Recurse -Filter atlas.db | Get-FileHash
    Get-ChildItem C:\atlas-restore-test -Recurse -Filter facts.json | Get-Content

The hash must match the `sha256` value in facts.json. Capitals do not matter. Then delete `C:\atlas-restore-test`, because it holds an unencrypted copy.

**Fail clearly.** Shut the desktop down, wait ten minutes, then on the server:

    sudo python3 linux/backup.py run
    sudo python3 linux/backup.py status

The first must fail and the second must show the failed attempt. Start the desktop and run both again. Both must succeed.

### The schedule

Turn it on only after all of that passes. It backs up at **20:00** each night and tests a restore on Sundays at 21:00. Change both times in the `sed` lines if the desktop is usually asleep then:

    sudo install -d -m 755 /usr/local/lib/atlas-backup
    sudo cp -r linux atlas /usr/local/lib/atlas-backup/
    sudo python3 /usr/local/lib/atlas-backup/linux/backup.py units /etc/systemd/system
    sudo sed -i 's/03:30:00/20:00:00/' /etc/systemd/system/atlas-backup.timer
    sudo sed -i 's/04:30:00/21:00:00/' /etc/systemd/system/atlas-backup-drill.timer
    sudo systemctl daemon-reload
    sudo systemctl enable --now atlas-backup.timer atlas-backup-drill.timer
    systemctl list-timers 'atlas-*'

The schedule runs as root, so it uses a copy that belongs to root: whoever can edit your own `atlas` folder could otherwise become root. Repeat the first two commands after each reviewed update.

Then let Atlas show the backup age: repeat the reporter's `--units` command from step 13 without `--no-backup`, then `sudo systemctl daemon-reload`.

- It keeps seven daily and four weekly copies. Atlas flags a backup older than 48 hours.
- If the desktop is off at that time, the run fails, and the next try is the following night. Run `sudo python3 linux/backup.py run` by hand when it is back. A run missed because the server was off starts at its next boot.
- It covers **only Atlas's own data** and the folders under `include`. Every other app needs its own backup and restore test before it moves here.
- It cannot tell a second partition on the server's own disk from a separate drive. Check with `lsblk`.
- To use the data: `sudo python3 linux/backup.py restore NEW_FILE`. Every sign-in in that file is signed out on purpose, so issue new ones. Included folders are written to `NEW_FILE-folders`. Copy them back with the app stopped, with `cp -a` so that the owners stay, for example `sudo cp -a NEW_FILE-folders/homeassistant/. /srv/ha-config/`. Restore to a Linux disk.
- Once a month do "Restore without the server" again, with the password from your password manager. It proves that you could recover.

### Hourly copies in Google Drive

**These copies are not encrypted** ([SAFE-04](../specs/SAFE-04.md)).

Make your own Google client as in [HOST.md section 7](../HOST.md#an-encrypted-copy-in-google-drive), step 3.

1. On the server, in Atlas's folder. Run the second line again after an update to these programs.

        sudo apt install -y rclone
        sudo rm -rf /usr/local/lib/atlas-drive && sudo install -d -m 755 /usr/local/lib/atlas-drive && git -c tar.umask=022 archive HEAD install linux atlas | sudo tar -x -C /usr/local/lib/atlas-drive
        sudo install -d -m 700 /srv/atlas-backup

2. **Sign in**, from the computer with the browser. Put the server's name for SERVER:

        ssh -t -L 53682:127.0.0.1:53682 SERVER "sudo python3 /usr/local/lib/atlas-drive/install/drive_copy.py connect"

   Type the client ID and secret, then open the address it prints and allow it. It must end with `"ok": true`, and says when the sign-in ends.
3. **One copy by hand,** on the server. The last line must say `"matches": true`.

        cd /usr/local/lib/atlas-drive/install
        sudo python3 desktop_backup.py run /srv/atlas-backup
        sudo python3 drive_copy.py run /srv/atlas-backup
        sudo python3 drive_copy.py drill

4. **Every hour,** once this server holds the live Atlas.

        sudo python3 /usr/local/lib/atlas-drive/install/drive_copy.py units /etc/systemd/system --copies /srv/atlas-backup
        sudo systemctl daemon-reload
        sudo systemctl enable --now atlas-drive-copy.timer atlas-drive-drill.timer

5. **On Status.** Do step 13's sign-in if it is not done. Then, in Atlas's folder, with `--live` only if the reporter had it:

        sudo install -D -m 644 linux/reporter.py /usr/local/lib/atlas/reporter.py
        sudo python3 /usr/local/lib/atlas/reporter.py --units /etc/systemd/system --live --compare "$PWD/linux/reporter.py"
        sudo systemctl daemon-reload
        sudo systemctl enable --now atlas-reporter.timer

**Updates skip these copies.** When they change, repeat step 1's second line and step 5. Status flags an old reporter, if all can read Atlas's folder. For an earlier sign-in: `drive_copy.py signed-in --at "2027-01-01 12:24"`.

`drive_copy.py status`, in that folder, lists the copies, and `/var/lib/atlas-backup/drive/log.jsonl` every run. A Google app in testing ends sign-ins after 7 days: step 2 again needs only the browser. With step 5, Status reminds you a day before. If records really were removed and the copy counts as too small, add `--accept-smaller` to `run` once. To bring a copy back, `drive_copy.py fetch NEW-FOLDER`, then `desktop_backup.py restore NEW-FOLDER` with Atlas stopped.

To hear when no copy arrives, set up [drive_watch.gs](../../../home/monitoring/drive_watch.gs) by the steps at its top.

The other programs: [SERVER.md](SERVER.md).

## 13. Show the server's status in Atlas

The reporter only sends readings, each minute. First look:

    python3 linux/reporter.py --print

Its own sign-in, stored without showing it, from `atlas`:

    set -a; . ./.env; set +a
    sudo install -d -m 700 /etc/atlas-reporter
    curl -sSf -H @<(printf 'Authorization: Bearer %s' "$ATLAS_OWNER_TOKEN") -H 'Content-Type: application/json' -d '{"name":"host-reporter-1","request_id":"issue-host-reporter-1","scopes":["report"]}' http://127.0.0.1:8876/v1/identities | python3 -c 'import json,sys; print(json.load(sys.stdin)["token"])' | sudo sh -c 'umask 077; cat > /etc/atlas-reporter/token'
    unset ATLAS_OWNER_TOKEN

Install it:

    sudo install -D -m 644 linux/reporter.py /usr/local/lib/atlas/reporter.py
    sudo python3 /usr/local/lib/atlas/reporter.py --units /etc/systemd/system --no-backup
    sudo systemctl daemon-reload
    sudo systemctl enable --now atlas-reporter.timer
    systemctl status atlas-reporter.service

The last line must say `status=0/SUCCESS`; **inactive (dead)** is normal. If docker is unknown, do step 5's updates and restart.

`--no-backup` shows backups as "not set up". After step 12 run the `--units` command and the next without it, keeping `--live` if you had it.

It shows as sample data. To mark it real, in `atlas`:

    echo 'ATLAS_LIVE_STATUS=on' >> .env
    sudo docker compose up -d --wait
    sudo python3 /usr/local/lib/atlas/reporter.py --units /etc/systemd/system --no-backup --live
    sudo systemctl daemon-reload

**Drive health**, read as administrator:

    sudo apt install -y smartmontools
    sudo install -D -m 644 linux/drive_reader.py /usr/local/lib/atlas/drive_reader.py
    sudo python3 /usr/local/lib/atlas/drive_reader.py --units /etc/systemd/system
    sudo systemctl daemon-reload
    sudo systemctl enable --now atlas-drive-reader.timer

After a change, repeat its `install` line. Then add [network activity](SERVER.md#network-activity).

## If something goes wrong

- **No network after a change:** use the server's own screen and keyboard.
- **A bad configuration file:** delete the one file that step created, then restart that service or the server.
- **Atlas will not start:** `sudo docker compose ps` and `sudo docker compose logs --tail 50 atlas`. Read them privately.
- **Start again:** reinstalling is safe only if step 1 was finished. It also erases everything in Atlas unless you have a tested backup (step 12).
