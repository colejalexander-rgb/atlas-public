# Run Atlas on a Linux computer

*Last edited 2 January 2027.*

From an empty 64-bit computer to a running Atlas with Ubuntu Server 26.04 LTS, Docker Engine and Tailscale, in about half a day. The owner's server was set up on 1 January 2027. Use this page again for a new server or after a loss. What is still open there is in [HOME.md](../../human/HOME.md), and daily care is in [HOST.md](../HOST.md). Each step needs the owner's yes.

Steps 1 and 2 change nothing, and **step 4 erases the disk**. If the computer already runs Linux with Docker, start at step 10.

| Part | At least | Better |
|---|---|---|
| Processor | 64-bit Intel or AMD, 2 cores | 4 cores |
| Memory | 4 GB for Atlas, its reporters and backups | 8 GB, which also allows Home Assistant and Jellyfin |
| Disk | A healthy 120 GB SSD | 240 GB, under 50% worn |
| Network | A cable, or a USB adapter that Linux detects | Built-in Ethernet |
| Condition | Stays on for 15 minutes under load. **A swollen battery: stop and do not charge it** | A firmware that starts by itself after a power cut |

`sudo bash readiness.sh` in the linux folder checks most of this and changes nothing. A result that says unknown is not a pass.

Type steps 5 and 6 at the server's own keyboard, and the rest from another computer, where you can paste. Words in capitals, such as `USER` and `SERVER_IP`, are yours to replace. Never put passwords, tokens, recovery keys or addresses in Git or shared notes.

## 1. Save the old files

1. Look through every account on the computer and any extra drives.
2. Copy each account's folder to an external drive. On Windows, where the log must end with 0 under FAILED:

       mkdir "F:\Old files"
       robocopy "C:\Users\NAME" "F:\Old files\NAME" /E /XJ /R:1 /W:1 /LOG:"F:\Old files\copy-log NAME.txt"

3. Export browser passwords and bookmarks that are not synced. Note software licences. If the disk uses BitLocker, save its recovery key elsewhere.
4. Plug the drive into **another computer** and open at least ten files of different types, including the oldest and the largest.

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

To test the hardware first, start an **Ubuntu Desktop** stick, choose Try Ubuntu, and run `sudo apt install -y smartmontools` and `sudo bash readiness.sh` from a copy of the linux folder. Nothing is installed on the disk.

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
10. The end downloads updates and can look stuck for minutes. Wait for **Reboot Now**, and remove the stick when asked.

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

On the computer you will sign in from, here in PowerShell. Give the key a passphrase. If it says the key already exists, answer **n** and use the key you have, because replacing it locks you out of whatever uses it:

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

    sudo install -d -o "$USER" /srv/atlas
    git clone https://github.com/colejalexander-rgb/atlas-public.git /srv/atlas
    cd /srv/atlas/atlas
    (umask 077; set -C; python3 -c 'import secrets; print("COMPOSE_FILE=compose.yaml:compose.desktop.yaml:compose.installed.yaml\nATLAS_LIVE_STATUS=on\nATLAS_OWNER_TOKEN="+secrets.token_urlsafe(32))' > .env)
    sudo docker compose up --build -d --wait
    curl -f http://127.0.0.1:8876/v1/health

Copy the token from `.env` into your password manager. The line that makes `.env` refuses to replace an existing one, because that would lose its token. The project is called atlas, and its data is in the volume atlas_state.

To bring the records of an earlier Atlas, put a copy back now, by [HOST.md section 6](../HOST.md#6-installed-on-the-server), and only once the other Atlas is off for good. Do it before you make any sign-in, because a restore ends them all.

To see Atlas before Tailscale is set up, run `ssh -L 8877:127.0.0.1:8876 USER@SERVER_IP` on another computer and visit http://127.0.0.1:8877 there.

## 11. Tailscale

Download the [Linux installer](https://tailscale.com/docs/install/linux), look at it, then run it:

    curl -fsSL https://tailscale.com/install.sh -o tailscale-install.sh
    less tailscale-install.sh
    sudo sh tailscale-install.sh
    sudo tailscale up

1. Open the printed link and sign in. A free personal plan is enough.
2. In the admin console open this machine and [disable key expiry](https://tailscale.com/kb/1028/key-expiry), or it drops off the network in some months. Remove it there if the computer is ever lost.
3. Add the line `ATLAS_TS_HOST=` with the server's full Tailscale name, as the admin console shows it, to .env, and run `sudo docker compose up -d --wait`.
4. Follow [HOST.md section 4](../HOST.md#4-tailscale-serve-and-client-recovery). Never turn on Funnel.

Then do step 13, the hourly copies below and [SERVER.md](SERVER.md). Until a copy arrived in Google and was tested, losing the disk loses everything.

## 12. Encrypted backup and a restore test

**Optional, and set aside by the owner.** The running server sends [hourly copies to Google Drive](#hourly-copies-in-google-drive), which are not encrypted. This is the encrypted way, with linux/backup.py and restic, to a place at `/mnt/backup`: best a drive that is unplugged between backups, or a shared folder of a computer that is on at that time.

Install restic and store the backup password. Use the one you saved for the plan, or make a long random one in your password manager first:

    sudo apt install -y restic cifs-utils
    sudo install -d -m 700 /root/atlas-backup
    read -r -s -p 'Backup password: ' BACKUP_PASS; echo
    printf '%s\n' "$BACKUP_PASS" | sudo sh -c 'umask 077; cat > /root/atlas-backup/password'
    unset BACKUP_PASS

**Without that password nobody can open the backup.**

**A folder on a Windows computer.** In PowerShell as administrator, with the home network set to Private:

    $folder = "D:\AtlasBackup"
    New-LocalUser atlas-backup -Password (Read-Host "Password for atlas-backup" -AsSecureString) -PasswordNeverExpires
    New-Item -ItemType Directory -Force $folder
    icacls $folder /inheritance:r /grant:r "SYSTEM:(OI)(CI)F" "Administrators:(OI)(CI)F" "atlas-backup:(OI)(CI)M"
    New-SmbShare -Name AtlasBackup -Path $folder -ChangeAccess atlas-backup
    New-NetFirewallRule -DisplayName "Atlas backup" -Direction Inbound -Protocol TCP -LocalPort 445 -RemoteAddress SERVER_ADDRESS -Profile Private -Action Allow

`Get-SmbShareAccess AtlasBackup` must list only `atlas-backup`. Restrict any other share that allows Everyone. Never forward port 445. On the server write `username=atlas-backup` and `password=...` into /root/atlas-backup/desktop, readable by root alone, and connect the folder when it is used:

    sudo mkdir -p /mnt/backup
    echo '//DESKTOP_ADDRESS/AtlasBackup /mnt/backup cifs credentials=/root/atlas-backup/desktop,vers=3.1.1,uid=0,gid=0,file_mode=0600,dir_mode=0700,noauto,nofail,_netdev,x-systemd.automount,x-systemd.idle-timeout=10min,x-systemd.mount-timeout=30 0 0' | sudo tee -a /etc/fstab
    sudo systemctl daemon-reload && sudo systemctl restart remote-fs.target
    sudo ls /mnt/backup && findmnt -t cifs

**Stop if** `findmnt` does not show the folder.

### The first backup

Create the settings file:

    sudo tee /etc/atlas-backup.json <<'EOF'
    {"repository": "/mnt/backup/atlas",
     "password_file": "/root/atlas-backup/password",
     "compose": "/srv/atlas/atlas",
     "state": "/var/lib/atlas-restic"}
    EOF

To save the folder of another app too, add for example `"include": {"homeassistant": "/srv/ha-config"}`. Stop that app for the backup or point at its own export. Leave media out.

Then create the repository, take the first backup and prove that it can be restored. Atlas keeps running:

    sudo python3 -B linux/backup.py init
    sudo python3 -B linux/backup.py run
    sudo python3 -B linux/backup.py drill
    sudo python3 -B linux/backup.py status

`drill` reads every stored byte, restores the newest copy and compares it.

Then two more checks. **Without the server:** on another computer restore with restic and the password from your password manager, and compare the hash of atlas.db with `sha256` in facts.json. Delete that restored folder afterwards, because it is not encrypted. **Fail clearly:** make the destination unavailable and see that `run` fails and `status` shows it, then that both succeed once it is back.

### The schedule

Only after all of that passes. It backs up each night at 3:30 and tests a restore each week. Change the times in the files if the destination is off then:

    sudo install -d -m 755 /usr/local/lib/atlas-backup
    sudo cp -r linux atlas /usr/local/lib/atlas-backup/
    sudo rm -f /usr/local/lib/atlas-backup/atlas/.env
    sudo python3 /usr/local/lib/atlas-backup/linux/backup.py units /etc/systemd/system
    sudo systemctl daemon-reload
    sudo systemctl enable --now atlas-backup.timer atlas-backup-drill.timer

It runs as root, so it uses a copy that only root can change. Repeat the two copy lines after each reviewed update. Status shows the hourly copies, not these: `sudo python3 -B linux/backup.py status` says how old they are. Keep `state` a folder of its own, or the two would overwrite each other's status.

- It keeps seven daily and four weekly copies, and covers only Atlas's own data and the folders under `include`.
- `sudo python3 -B linux/backup.py restore NEW_FILE` writes a file with every sign-in signed out. Included folders land in `NEW_FILE-folders`. Copy them back with the app stopped, with `cp -a`.
- restic [advises against](https://restic.readthedocs.io/en/stable/030_preparing_a_new_repo.html) Windows shares. If `drill` ever reports damage, stop and use an external drive.

### Hourly copies in Google Drive

**These copies are not encrypted.** The rules for them are in [HOST.md section 7](../HOST.md#7-a-copy-in-google-drive). Make your own Google client as it says under [An encrypted copy](../HOST.md#an-encrypted-copy-in-google-drive).

1. On the server. Until the account of [SERVER.md](SERVER.md) exists leave out `sudo -u atlas-updater`:

        sudo apt install -y rclone
        sudo rm -rf /usr/local/lib/atlas-drive && sudo install -d -m 755 /usr/local/lib/atlas-drive
        sudo -u atlas-updater git -C /srv/atlas -c tar.umask=022 archive HEAD install linux atlas | sudo tar -x -C /usr/local/lib/atlas-drive
        sudo install -d -m 700 /srv/atlas-backup

2. **Sign in**, from a computer with a browser. Put the server's name for SERVER:

        ssh -t -L 53682:127.0.0.1:53682 SERVER "sudo python3 /usr/local/lib/atlas-drive/install/drive_copy.py connect"

   Type the client ID and secret, then open the address it prints and allow it. It must end with `"ok": true`, and says when the sign-in ends.
3. **One copy by hand.** The last line must say `"matches": true`.

        cd /usr/local/lib/atlas-drive/install
        sudo python3 desktop_backup.py run /srv/atlas-backup
        sudo python3 drive_copy.py run /srv/atlas-backup
        sudo python3 drive_copy.py drill

4. **Every hour,** once this server holds the live Atlas:

        sudo python3 /usr/local/lib/atlas-drive/install/drive_copy.py units /etc/systemd/system --copies /srv/atlas-backup
        sudo systemctl daemon-reload
        sudo systemctl enable --now atlas-drive-copy.timer atlas-drive-drill.timer

5. **From outside:** set up [drive_watch.gs](../../../home/monitoring/drive_watch.gs) by the steps at its top.

**When the sign-in ends.** A Google app in testing ends it after 7 days. Status reminds you a day before. Step 2 again asks only for the browser.

`sudo python3 drive_copy.py status`, in that folder, lists the copies, and /var/lib/atlas-backup/drive/log.jsonl has every run. If records really were removed and the copy counts as too small, add `--accept-smaller` to `run` once. To bring a copy back, `drive_copy.py fetch NEW-FOLDER`, then `desktop_backup.py restore NEW-FOLDER` with Atlas stopped.

## 13. Show the server's status in Atlas

The reporter only sends readings, each minute. In /srv/atlas, `python3 linux/reporter.py --print` shows one without sending it. Its own sign-in, stored without showing it:

    sudo install -d -m 700 /etc/atlas-reporter
    curl -sSf -H @<(sudo sed -n 's/^ATLAS_OWNER_TOKEN=/Authorization: Bearer /p' atlas/.env) -H 'Content-Type: application/json' -d '{"name":"host-reporter-1","request_id":"issue-host-reporter-1","scopes":["report"]}' http://127.0.0.1:8876/v1/identities | python3 -c 'import json,sys; print(json.load(sys.stdin)["token"])' | sudo sh -c 'umask 077; cat > /etc/atlas-reporter/token'

After a restore use the next number in both names. Install it:

    sudo install -D -m 644 linux/reporter.py /usr/local/lib/atlas/reporter.py
    sudo python3 /usr/local/lib/atlas/reporter.py --units /etc/systemd/system --live --compare "$PWD/linux/reporter.py"
    sudo systemctl daemon-reload
    sudo systemctl enable --now atlas-reporter.timer
    systemctl status atlas-reporter.service

The last line must say `status=0/SUCCESS`; **inactive (dead)** is normal. If docker is unknown, do step 5's updates and restart. Before there are any copies add `--no-backup` to the second line, and repeat it without that later.

**Drive health**, read as administrator:

    sudo apt install -y smartmontools
    sudo install -D -m 644 linux/drive_reader.py /usr/local/lib/atlas/drive_reader.py
    sudo python3 /usr/local/lib/atlas/drive_reader.py --units /etc/systemd/system
    sudo systemctl daemon-reload
    sudo systemctl enable --now atlas-drive-reader.timer

Then add [network activity](SERVER.md#network-activity).

## If something goes wrong

- **No network after a change:** use the server's own screen and keyboard.
- **A bad configuration file:** delete the one file that step created, then restart that service or the server.
- **Atlas will not start:** in /srv/atlas/atlas `sudo docker compose ps` and `sudo docker compose logs --tail 50 atlas`. Read them privately.
- **Start again:** reinstalling is safe only if step 1 was finished. It also erases everything in Atlas unless you have a tested copy elsewhere.
