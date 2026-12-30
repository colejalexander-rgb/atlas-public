# Run Atlas on a Linux computer

*Last edited 30 December 2026.*

**Not part of the current plan.** Atlas runs on the Windows desktop, and [HOME.md](../HOME.md) is the order to follow there. This guide keeps a move to another computer possible. Do not run its installer on the desktop.

It takes a 64-bit computer from empty to a running Atlas with Ubuntu Server 26.04 LTS, Docker Engine, Tailscale and encrypted backups. Allow about half a day, plus the time to save old files. Steps 1 and 2 change nothing, and step 4 erases the disk. If the computer already runs Linux with Docker, start at step 10.

What it needs:

| Part | At least | Better |
|---|---|---|
| Processor | 64-bit Intel or AMD, 2 cores | 4 cores |
| Memory | 4 GB for Atlas, its reporters and backups | 8 GB, which also allows Home Assistant and Jellyfin |
| Disk | A healthy 120 GB SSD | 240 GB, under 50% worn |
| Network | A cable, or a USB adapter that Linux detects | Built-in Ethernet |
| Condition | Stays on for 15 minutes under load. No swollen battery: if there is one, stop and do not charge it | A firmware that starts by itself after a power cut |

`sudo bash readiness.sh` in this folder checks most of this and changes nothing.

Type steps 5 and 6 at the server's own keyboard. From step 7 on, work from the desktop, where you can copy and paste. The first `sudo` in a window asks for the server's password, and nothing shows while you type it.

Words in capitals, such as `USER` and `SERVER_IP`, are yours to replace. Never put passwords, tokens, recovery keys or addresses in Git or shared notes.

**What was checked.** On 28 December 2026 the Docker package steps, SSH settings and update defaults were run in an Ubuntu 26.04 container, and the backup and restore commands were run against an Atlas container. The schedule files for the backup and the status reporter passed systemd's own check. On 29 December 2026 steps 4, 5, 7 to 10, 12 and 13 were followed on a simulated computer in the cloud, from the real 26.04.1 installer. Atlas came back after a restart with nobody signed in, and a backup to a pretend desktop passed its restore test, failed clearly with that desktop off and ran as the nightly job does. The status reporter ran on its timer. The full update in step 5 was cut short to a few system packages, and the list of extra snaps did not appear. Real hardware, the lid, power loss, the router, disk encryption, Tailscale and Wi-Fi are still untried. The Windows desktop steps in step 12 have not been run on real computers.

## 1. Save the old files

1. If the computer has been used before, turn it on normally. Sign in to every account on it and look in Desktop, Documents, Downloads, Pictures and any extra drives.
2. Connect an external drive with enough free space. In PowerShell, copy each account's folder. Change the paths. The first line makes the folder, because robocopy stops if it cannot write its log there:

       mkdir "F:\Old files"
       robocopy "C:\Users\NAME" "F:\Old files\NAME" /E /XJ /R:1 /W:1 /LOG:"F:\Old files\copy-log NAME.txt"

3. Read the end of the log. The FAILED column must be 0, or you must know what each failure was.
4. Export browser passwords and bookmarks if they are not synced. Note software licences. Sign out of services that limit devices.
5. If the disk uses BitLocker, save its recovery key somewhere other than this computer.
6. Plug the external drive into **another computer**. Open at least ten files of different types, including the oldest and the largest.

**Stop here** unless the files open on another computer. Keep that drive unplugged until setup is finished.

## 2. Decide on disk encryption before the wipe

| | Off | On (LUKS) |
|---|---|---|
| After a power cut or update | The server starts by itself | Someone must type the passphrase at its keyboard |
| If it is stolen | Anyone can read its disk, including Atlas's database and any saved keys | The disk is unreadable without the passphrase |
| Suits | A server nobody is home to unlock | A computer holding private records |

Changing this later means reinstalling. Backups are encrypted either way.

## 3. Make the installer

1. On Windows, download `ubuntu-26.04.1-live-server-amd64.iso`, or the newer 26.04 point release if there is one, from [releases.ubuntu.com/26.04](https://releases.ubuntu.com/26.04/).
2. Check it. The result must match the line for that file in [SHA256SUMS](https://releases.ubuntu.com/26.04/SHA256SUMS):

       Get-FileHash .\ubuntu-26.04.1-live-server-amd64.iso -Algorithm SHA256

3. Write it to an empty USB stick of 4 GB or more with balenaEtcher or Rufus. This erases the stick. See [Ubuntu's instructions](https://ubuntu.com/tutorials/create-a-usb-stick-on-windows).

To test the hardware first, start an **Ubuntu Desktop** stick, choose Try Ubuntu, copy this folder over, and run the lines below. The Desktop image is larger than 4 GB, so that stick needs 8 GB. You can use the same stick for the Server installer afterwards.

    sudo apt update && sudo apt install -y smartmontools
    sudo bash readiness.sh

Nothing is installed on the computer's disk by doing this. Results that say unknown are not passes.

## 4. Confirm the right disk, then install

1. Unplug every external drive except the installer. Connect Ethernet and the charger.
2. Start from the USB stick. The boot menu key is usually F12, F9, F10 or Esc.
3. There is no mouse. Move with Tab and the arrow keys, tick a box with Space, and press Enter on **Done**. Choose your language and keyboard. If it offers a newer installer, continue without updating. Then keep what these screens already show:

   | Screen | Keep |
   |---|---|
   | Type of installation | Ubuntu Server, not the minimized one |
   | Network | Ethernet shows an address by itself |
   | Proxy | Empty |
   | Mirror | As it is. Wait for "This mirror location passed tests" |

4. At storage, choose **Use an entire disk**. **Read the disk's model and size on screen** and compare them with the readiness report. The installer stick is the small one.
5. Encryption is the LUKS option on this screen. Choose what you decided in step 2. If you turn it on, store the passphrase in your password manager before continuing.
6. The storage summary is the last safe point. **Confirming "destructive action" erases the disk.** If the model or size is not what you expect, go back or switch the computer off.
7. Fill in the profile screen. **Save the username and password in your password manager.** The username is `USER` in this guide, in small letters. The server asks for the password at its own keyboard and after `sudo`. For your server's name choose something plain such as `atlas`. It becomes part of the Tailscale address, which can appear in public certificate records.
8. At Ubuntu Pro, keep **Skip for now**.
9. Tick **Install OpenSSH server**. It is not ticked by itself, and step 7 needs it. If a list of extra snaps appears, skip all of it, including Docker. This guide uses Docker's own packages.
10. The end of the installation downloads updates, which can look stuck for several minutes. Wait until the button says **Reboot Now**, choose it, remove the USB stick when asked and press Enter.

Guide: [Ubuntu Server basic installation](https://ubuntu.com/server/docs/tutorial/basic-installation/).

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

[Security updates](https://ubuntu.com/server/docs/how-to/software/automatic-updates/) install by themselves each day, but the server does not restart by itself. Check for `/var/run/reboot-required` weekly. Docker and Tailscale are not covered. Update those by hand with `apt`.

## 6. Give it a fixed address

In your router, reserve the server's current address for its **Ethernet** connection. Routers call this a DHCP reservation or static lease. The hardware address is on the `link/ether` line of `ip link`. Keep it private. Restart it and confirm with `ip -brief address` that the address is the same. Do not open or forward any router port.

## 7. Sign in with a key

On your Windows desktop, in PowerShell. Give the key a passphrase. If it says the key already exists, answer **n** and use the key you have, because replacing it locks you out of whatever uses it:

    ssh-keygen -t ed25519
    type $env:USERPROFILE\.ssh\id_ed25519.pub | ssh USER@SERVER_IP "mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
    ssh USER@SERVER_IP

Keep that session **open**. Only if the key worked, turn password sign-in off:

    printf 'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin no\n' | sudo tee /etc/ssh/sshd_config.d/10-atlas.conf
    sudo sshd -t && sudo systemctl restart ssh
    sudo sshd -T | grep -E '^(passwordauthentication|permitrootlogin)'

Both must say `no`. Open a **second** window and sign in again before closing the first. If that fails, delete the file in the first window and restart ssh. The server's own keyboard always works as a way back in.

Then allow only SSH through the firewall:

    sudo ufw allow OpenSSH
    sudo ufw enable

It warns that existing connections may be disrupted. Answer **y**. Check with `sudo ufw status`: it must say active and list OpenSSH.

Published Docker ports [bypass ufw](https://docs.docker.com/engine/network/packet-filtering-firewalls/#docker-and-ufw). That is why Atlas is published on `127.0.0.1` only. Keep it that way.

## 8. Lid, sleep and power loss

The lid lines matter only for a portable computer, and do no harm on another. Turn sleep off:

    sudo mkdir -p /etc/systemd/logind.conf.d
    printf '[Login]\nHandleLidSwitch=ignore\nHandleLidSwitchExternalPower=ignore\nHandleLidSwitchDocked=ignore\n' | sudo tee /etc/systemd/logind.conf.d/60-atlas.conf
    sudo systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target
    sudo reboot

After the restart leave it alone for an hour, with the lid closed if there is one, and check that SSH still answers. Settings: [logind.conf](https://manpages.ubuntu.com/manpages/resolute/man5/logind.conf.5.html). Leave space around the vents, and do not stack anything on it.

For a power cut:

1. In the firmware settings, look for a name like Power On with AC, Wake on AC or AC Recovery and turn it on. Not every computer has one.
2. If there is a battery charge limit, set it near 80%. A battery held at 100% for years is more likely to swell. Check its shape monthly.
3. Test it. Shut down cleanly, unplug the charger, wait a minute and plug it in again. Record whether it starts.
4. If it does not start by itself, someone has to press the power button after a cut that outlasts the battery. Write that down as a known limit.

## 9. Docker Engine

From [Docker's Ubuntu page](https://docs.docker.com/engine/install/ubuntu/), which lists 26.04 as supported. On a new install the first command may say nothing is installed.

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

Paste these without the leading spaces. The closing `EOF` must start its line.

Keep logs from filling the disk:

    echo '{"log-driver": "local"}' | sudo tee /etc/docker/daemon.json
    sudo systemctl restart docker

The `docker` group is [the same as root](https://docs.docker.com/engine/install/linux-postinstall/). This guide keeps typing `sudo` instead.

## 10. Atlas

On the desktop, in PowerShell, bring the Atlas checkout from HOME.md step 1 up to date and pack it into one file. The server then needs no GitHub login. If that folder is gone, download it again with the first command in HOME.md:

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

The long code from `git rev-parse` must be the same on both computers. Copy the token from `.env` into your password manager. Git ignores that file. If it already exists, the line that makes it refuses to replace it. Use synthetic data only at this stage.

To see Atlas before Tailscale is set up, run this on the desktop, leave the window open and visit http://127.0.0.1:8877 there. Port 8877 is used in case the rehearsal still runs on the desktop's 8876:

    ssh -L 8877:127.0.0.1:8876 USER@SERVER_IP

Continue with step 11.

## 11. Tailscale

The [Linux installer](https://tailscale.com/docs/install/linux) sets up Tailscale's own package source. Download it, look at it, then run it:

    curl -fsSL https://tailscale.com/install.sh -o tailscale-install.sh
    less tailscale-install.sh
    sudo sh tailscale-install.sh
    sudo tailscale up
    tailscale status

1. Open the printed link and sign in. A free personal plan is enough. Do not start a trial or paid plan.
2. In the admin console, open this machine and [disable key expiry](https://tailscale.com/kb/1028/key-expiry), or it will drop off the network in some months. Remove it there if the computer is ever lost.
3. Tell Atlas the server's full Tailscale name, as the admin console shows it, or it refuses the phone. In the `atlas` folder:

       echo 'ATLAS_TS_HOST=atlas.example.ts.net' >> .env
       sudo docker compose up -d --wait

4. Set up HTTPS and Serve by following [HOST.md section 4](../HOST.md#4-tailscale-serve-and-client-recovery). Atlas already runs here, so skip section 3 except its Linux commands to issue and revoke the phone's identity. Never turn on Funnel.
5. That trial ends when its window closes. Once it has passed, `sudo tailscale serve --bg --https=443 http://127.0.0.1:8876` keeps it on, also after a restart. `sudo tailscale serve --https=443 off` stops it.

## 12. Encrypted backup and a restore test

**Not on the first day.** Go on to step 13 and come back here once the server has run well for a few days. Until this step is done, losing the server's disk loses everything in Atlas, so keep only synthetic or replaceable data there.

**This guide uses a Windows computer on the same network, called the desktop here, as the first destination.** That covers losing the server or its disk. It does not cover theft, fire or malware that reaches both computers, and it is not a second copy of the desktop's own files. Move to an external drive that is unplugged between backups, or another separate device, when you have one. The steps from "Create the settings file" on are the same for a drive mounted at `/mnt/backup`.

### On the desktop

Choose a healthy internal drive with free space. Use only a disk whose health you have checked. In the router, reserve the desktop's address as you did for the server in step 6. In Windows, set the home network to **Private**.

Open PowerShell **as administrator**. Change `D:\AtlasBackup` if you chose another drive, and replace `SERVER_ADDRESS`. Make a long random password in your password manager for the new account. Enter one line at a time, because the second asks for that password:

    $folder = "D:\AtlasBackup"
    New-LocalUser atlas-backup -Password (Read-Host "Password for atlas-backup" -AsSecureString) -PasswordNeverExpires
    New-Item -ItemType Directory -Force $folder
    icacls $folder /inheritance:r /grant:r "SYSTEM:(OI)(CI)F" "Administrators:(OI)(CI)F" "atlas-backup:(OI)(CI)M"
    New-SmbShare -Name AtlasBackup -Path $folder -ChangeAccess atlas-backup
    New-NetFirewallRule -DisplayName "Atlas backup" -Direction Inbound -Protocol TCP -LocalPort 445 -RemoteAddress SERVER_ADDRESS -Profile Private -Action Allow
    Get-SmbShare
    Get-SmbShareAccess AtlasBackup

The last command must list only `atlas-backup`. Do not add that account to any group. `Get-SmbShare` lists every shared folder: any other one that allows Everyone is open to this account too, so remove or restrict it. Never forward port 445 in the router. From now on only an administrator window can open the folder, also for the plan in install/README.md.

### On the server

Install [restic](https://restic.readthedocs.io/en/stable/) and the Windows share support, then store the backup password. It is the one you saved in your password manager for the plan. If you have none yet, make a long random one there first. It is not the Windows account's password, and nothing shows while you paste it. Enter one line at a time, or the question can take the next line as its answer:

    sudo apt install -y restic cifs-utils
    sudo install -d -m 700 /root/atlas-backup
    read -r -s -p 'Backup password: ' BACKUP_PASS; echo
    printf '%s\n' "$BACKUP_PASS" | sudo sh -c 'umask 077; cat > /root/atlas-backup/password'
    unset BACKUP_PASS

**Without that password the backup cannot be opened by anyone.** The restore on the desktop below proves that the saved one is right.

Save the Windows account's sign-in. It asks for the password without showing it. Again one line at a time:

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

`findmnt` must show the desktop's folder. If not, stop here and fix that first. To undo it, delete that one line from `/etc/fstab` and run `sudo systemctl daemon-reload`.

### The first backup

Create the settings file. `FOLDER` is the full path of your `atlas` folder:

    sudo tee /etc/atlas-backup.json <<'EOF'
    {"repository": "/mnt/backup/atlas",
     "password_file": "/root/atlas-backup/password",
     "compose": "FOLDER",
     "state": "/var/lib/atlas-backup"}
    EOF

As each app moves here, add its settings folder to the same file, for example `"include": {"homeassistant": "/srv/ha-config"}`. Stop that app for the backup or point at its own export, because copying files that are being written may not restore cleanly. Leave media out.

Then create the repository, take the first backup and prove it can be restored. Atlas keeps running throughout:

    sudo python3 linux/backup.py init
    sudo python3 linux/backup.py run
    sudo python3 linux/backup.py drill
    sudo python3 linux/backup.py status

The restore test reads every stored byte, restores the newest copy to a temporary folder, compares it with what was backed up and opens it. Both dates are kept in `/var/lib/atlas-backup/status.json`.

restic [advises against](https://restic.readthedocs.io/en/stable/030_preparing_a_new_repo.html) Windows shares because of a fault in older Linux kernels. Ubuntu 26.04 is recent, and `drill` reads everything back, so rely on that result. If it ever reports damage, stop and use an external drive.

### Two more checks

**Restore without the server.** On the desktop, in PowerShell as administrator. Type the password from your password manager:

    winget install --exact --id restic.restic

Open a new administrator window, then:

    restic -r D:\AtlasBackup\atlas restore latest --target C:\atlas-restore-test
    Get-ChildItem C:\atlas-restore-test -Recurse -Filter atlas.db | Get-FileHash
    Get-ChildItem C:\atlas-restore-test -Recurse -Filter facts.json | Get-Content

The hash must match the `sha256` value in facts.json (capitals do not matter). Then delete `C:\atlas-restore-test`, because it holds an unencrypted copy.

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

Then let Atlas show the backup age: repeat the reporter's `--units` command from step 13 without `--no-backup`, then `sudo systemctl daemon-reload`.

The schedule runs as root, so it must not run code from your own `atlas` folder: anything that can edit that folder could then become root. The copy belongs to root. Repeat the first two commands after each reviewed update.

Good to know:

- It keeps the last copy of each of the seven newest days and the four newest weeks, and touches only its own copies.
- If the desktop is off or asleep at that time, the run fails and says so, and the next try is the following night. It never writes to the server's own disk instead. Run `sudo python3 linux/backup.py run` by hand when the desktop is back. Atlas flags a backup older than 48 hours. A run missed because the server was off starts at its next boot.
- It covers **only Atlas's own data**, plus any folder you name under `include`. Home Assistant, Jellyfin settings and each other app need their own backup and restore test before they move here. Leave out media that can be replaced.
- It cannot tell a second partition on the server's own disk from a separate drive. Check with `lsblk`.
- To use the data: `sudo python3 linux/backup.py restore NEW_FILE`. Every identity in that file is signed out on purpose, so issue new ones. Included folders, if you named any, are written to `NEW_FILE-folders` with the owner and group numbers they had. Copy them back by hand with the app stopped, using `cp -a` so the owners stay, for example `sudo cp -a NEW_FILE-folders/homeassistant/. /srv/ha-config/`. Restore to a Linux disk, because a Windows share cannot hold those owners. If a restore fails part-way it removes what it wrote, so the same command can be run again.
- Once a month, repeat `drill` with the password from your password manager, not the file. That proves you could recover without this server.

## 13. Show the server's status in Atlas

The reporter reads CPU, memory, disk, temperature, uptime and the backup dates once a minute. It cannot change anything, and its credential can only send readings. First look at what it would send:

    python3 linux/reporter.py --print

Give it its own identity. From the `atlas` folder, this stores the credential without showing it:

    set -a; . ./.env; set +a
    sudo install -d -m 700 /etc/atlas-reporter
    curl -sSf -H @<(printf 'Authorization: Bearer %s' "$ATLAS_OWNER_TOKEN") -H 'Content-Type: application/json' -d '{"name":"host-reporter-1","request_id":"issue-host-reporter-1","scopes":["report"]}' http://127.0.0.1:8876/v1/identities | python3 -c 'import json,sys; print(json.load(sys.stdin)["token"])' | sudo sh -c 'umask 077; cat > /etc/atlas-reporter/token'
    unset ATLAS_OWNER_TOKEN

Install and schedule it. It runs as a temporary user with no access to home folders:

    sudo install -D -m 644 linux/reporter.py /usr/local/lib/atlas/reporter.py
    sudo python3 /usr/local/lib/atlas/reporter.py --units /etc/systemd/system --no-backup
    sudo systemctl daemon-reload
    sudo systemctl enable --now atlas-reporter.timer
    systemctl status atlas-reporter.service

The last line must say `status=0/SUCCESS`. **inactive (dead)** beside it is normal, because the reporter runs for a few seconds each minute and stops. If Atlas shows docker as unknown, do step 5's updates and restart the server.

`--no-backup` makes Atlas show backups as "not set up". After doing step 12, run the second command again without it, then the third. Keep `--live` in it if you had it.

Open Atlas on the phone. The server shows first, marked as sample data. To mark its readings as real, in the `atlas` folder:

    echo 'ATLAS_LIVE_STATUS=on' >> .env
    sudo docker compose up -d --wait
    sudo python3 /usr/local/lib/atlas/reporter.py --units /etc/systemd/system --no-backup --live
    sudo systemctl daemon-reload

Within a minute the server is no longer marked as sample data. The label at the top of the page stays, because the rest is still a sandbox, and the box under it keeps saying that the Windows desktop does not report yet. If the reporter stops, Atlas shows unknown after five minutes.

## If something goes wrong

- **No network after a change:** use the server's own screen and keyboard.
- **A bad configuration file:** delete the one file that step created, then restart that service or the server.
- **Atlas will not start:** `sudo docker compose ps` and `sudo docker compose logs --tail 50 atlas`. Read them privately.
- **Start again:** reinstalling is safe as long as step 1 was finished. It also erases everything in Atlas unless you have a tested backup (step 12).
