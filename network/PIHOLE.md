# Pi-hole: install, check, roll back

*Last edited 31 December 2026.*

**Waiting for a computer that is always on.** Atlas runs on the desktop, and the desktop is sometimes off, restarting or busy with a game. If the house asked it for every address, the internet would stop with it. So home ad blocking is not part of the current plan. This guide is for a Linux computer that stays on, set up as in [SETUP.md](../linux/SETUP.md), and is called the server below.

**Not run at home yet.** Nothing here has touched your router. On 28 December 2026 these settings started a real Pi-hole in a throwaway test in the cloud. It blocked a listed name, answered another, and came back with its counts after a restart. The reporter and the check-in worked against it. The outside DNS servers, the block list download and the email were not tested, because that test had no open internet.

## How it works

When a phone or computer wants to reach a name such as `example.com`, it first asks a DNS server for the address. Pi-hole becomes that server for the house. It checks each name against its blocklists. A listed name gets an empty answer, so the advert or tracker never loads. Anything else is passed on to Cloudflare's [1.1.1.2](https://developers.cloudflare.com/1.1.1.1/ip-addresses/), which also refuses known malware sites, and the answer comes back. So Cloudflare sees the names your house looks up, but not which device asked.

Pi-hole itself records which device looked up which name. These settings keep that for seven days instead of Pi-hole's usual 91. Tell the people you live with. Atlas only ever receives totals, and shows them only to its owner.

It cannot remove adverts that come from the same address as the content, which covers much of YouTube. A device with its own encrypted DNS, such as a browser's "secure DNS" setting, skips it.

## Read this before you start

**If the server stops, the house loses DNS.** Sleep, a restart, a power cut, a full disk or a bad update all look like "the internet is down" on every device that uses it. Three things follow:

- Write down the router's current DNS settings before you change them. That note is your way back.
- Keep that note on paper or on your phone, not only on the server.
- Do the sleep and power steps in [SETUP.md](../linux/SETUP.md) section 8 first.

Adding a public DNS server as the router's second server keeps the house online when the server stops, but devices use either one at any time, so some adverts get through. Choose one: reliable fallback, or consistent blocking. The plan starts with the fallback and uses 1.1.1.2 for it, so known malware sites stay refused either way.

If Atlas runs on the same server, **Atlas cannot tell you that the server is down**. It can tell you that Pi-hole stopped answering while the server is still up.

## 1. Before

1. Give the server a fixed address: [SETUP.md](../linux/SETUP.md) section 6. Pi-hole's [requirements](https://docs.pi-hole.net/main/prerequisites/) are 512 MB of memory and 2 GB of disk, with 4 GB recommended.
2. Install Docker: SETUP.md section 9.
3. In the router, find the DHCP or LAN DNS setting. Write down what it says now, including "automatic". Change nothing yet. Some internet providers' routers do not let you change it. Then you can only set DNS on each device.
4. Note these too. They decide how step 4 goes. Never write the router's password here or in Git.

| About the router | Why it matters |
|---|---|
| Make and model, and whether the internet provider supplied it | Finds the right instructions |
| Whether the DNS setting accepts two servers | The second one is the fallback |
| Whether it hands out an IPv6 DNS server | Devices may use that and skip Pi-hole |
| Mesh Wi-Fi or a second router | The setting may be in another place, or in two |
| "Secure DNS", parental controls or provider security | These can override the setting |

## 2. Start it

First let Docker start Pi-hole even if the router has not yet handed the server its address after a power cut:

    echo 'net.ipv4.ip_nonlocal_bind=1' | sudo tee /etc/sysctl.d/60-atlas-dns.conf
    sudo sysctl --system

From the `atlas` folder. Replace the address with the server's own, and use a password that you use nowhere else.

    (umask 077; printf 'PIHOLE_LAN_IP=%s\n' 192.168.1.50 > network/.env)
    chmod 600 network/.env
    read -rsp 'Pi-hole settings password: ' P && printf "PIHOLE_WEB_PASSWORD='%s'\n" "$P" >> network/.env; unset P; echo
    sudo docker compose -f network/compose.yaml up -d
    sudo docker compose -f network/compose.yaml ps

Add your time zone to that file as `PIHOLE_TZ=Area/City`, using a name from `timedatectl list-timezones`. Without it, Pi-hole's own logs use UTC. Then run the `up -d` line again, which applies it. `network/.env` is ignored by git. The `chmod` line matters when that file already exists: `umask` only affects new files. A password containing a single quote will not work in that file.

If port 53 is reported as in use, run `sudo ss -lntup | grep ':53 '` to see what holds it. Ubuntu's own resolver listens on `127.0.0.53` only, which this setup avoids. Pi-hole's [Docker notes](https://docs.pi-hole.net/docker/tips-and-tricks/) describe turning that resolver off; do that only if it is really in the way.

The settings page is at `http://127.0.0.1:8053/admin` on the server. From the desktop, run `ssh -L 8053:127.0.0.1:8053 USER@SERVER` and open the same address there.

## 3. Test before the house depends on it

From another computer, ask the Pi-hole directly:

    nslookup example.com 192.168.1.50

It should return an address. Next, restart the server and ask again. Then cut power to the router and the server together, restore both, and ask once more. **Do not move the house over until Pi-hole comes back by itself.**

Then set only your own computer or phone to use that DNS server, and use it for a day. Open the things that matter at home: work VPN, streaming, printers, smart plugs.

## 4. Move the house over

1. In the router, set the first DNS server handed to devices to the server's address and the second to `1.1.1.2`. Leave DHCP itself on the router. Do not turn on Pi-hole's DHCP server.
2. If the router also hands out an IPv6 DNS server, devices may use that and skip Pi-hole. Turn it off in the router, or accept that some blocking is missed.
3. Reconnect a device to Wi-Fi so it picks up the change. Others follow as their leases renew, which can take a day.
4. Do not open or forward any router port. Pi-hole must not be reachable from the internet.

Now prove the fallback. Do this while nobody needs the internet:

1. Stop Pi-hole: `sudo docker compose -f network/compose.yaml stop`
2. On a phone and a computer, open three sites you have not visited today. The first page may be slow.
3. Start it again: `sudo docker compose -f network/compose.yaml start`

That is the easy case, because the server still says at once that nobody is there. A server that is off says nothing, and devices wait before they try the second server. So do it once more with the server's network cable out, and plug it back in afterwards.

If pages do not open in either test, the fallback does not work on this router. Put the router back as it was before you go on.

Do not let the server depend on its own Pi-hole, or it cannot download a replacement while Pi-hole is down. Give it public DNS servers of its own. Find the wired interface name with `ip -brief link`, put it in place of `IFACE`, and check the change with `sudo netplan try`:

    sudo tee /etc/netplan/60-atlas-dns.yaml <<'YAML'
    network:
      version: 2
      ethernets:
        IFACE:
          dhcp4-overrides:
            use-dns: false
          nameservers:
            addresses: [9.9.9.9, 1.1.1.1]
    YAML
    sudo chmod 600 /etc/netplan/60-atlas-dns.yaml
    sudo netplan try

## Roll back

Order matters. Change the router **first**, so devices have somewhere to ask before Pi-hole stops.

1. Put the router's DNS settings back to what you wrote down.
2. Reconnect one device and load a page.
3. `sudo docker compose -f network/compose.yaml down`
4. If you set up the reporter: `sudo systemctl disable --now atlas-dns.timer`
5. If you set up the check-in, take the `dns=` line out of its file and pause that check on the website, or it will email you.

If the house is offline and the server is unreachable, do steps 1 and 2 only. They fix it. If you cannot reach the router's page, set DNS on your own device to automatic, or to your provider's server, while you sort it out.

Your lists stay in `network/etc-pihole`.

## Show it in Atlas

The Network page shows whether DNS answers, the query and blocked counts, and how the last days went. It raises an alert if DNS stops answering. `linux/dns_reporter.py` reads these once a minute. It cannot change anything on the Pi-hole. The pause and list buttons on that page are **simulated**: they are recorded in Atlas and nothing is sent to Pi-hole.

1. In Pi-hole's settings page, under the web interface and API settings, create an **app password** for the reporter.
2. Give the reporter its own Atlas identity and store both secrets, from the `atlas` folder:

        set -a; . ./.env; set +a
        sudo install -d -m 700 /etc/atlas-dns
        read -rsp 'Pi-hole app password: ' P && printf '%s\n' "$P" | sudo sh -c 'umask 077; cat > /etc/atlas-dns/password'; unset P; echo
        curl -sSf -H @<(printf 'Authorization: Bearer %s' "$ATLAS_OWNER_TOKEN") -H 'Content-Type: application/json' -d '{"name":"host-dns-1","request_id":"issue-host-dns-1","scopes":["report"]}' http://127.0.0.1:8876/v1/identities | python3 -c 'import json,sys; print(json.load(sys.stdin)["token"])' | sudo sh -c 'umask 077; cat > /etc/atlas-dns/token'
        unset ATLAS_OWNER_TOKEN

3. Look at what it would send, then schedule it:

        sudo install -D -m 644 linux/reporter.py /usr/local/lib/atlas/reporter.py
        sudo install -D -m 644 linux/dns_reporter.py /usr/local/lib/atlas/dns_reporter.py
        sudo python3 /usr/local/lib/atlas/dns_reporter.py --dns 192.168.1.50:53 --print
        sudo python3 /usr/local/lib/atlas/dns_reporter.py --dns 192.168.1.50:53 --units /etc/systemd/system
        sudo systemctl daemon-reload
        sudo systemctl enable --now atlas-dns.timer

4. Readings are marked as sample data. To mark them as real, add `ATLAS_LIVE_STATUS=on` to `.env`, restart Atlas, run the `--units` command again with `--live` added, then `sudo systemctl daemon-reload`.

The reporter uses the Pi-hole v6 paths `/api/auth`, `/api/stats/summary` and `/api/dns/blocking` ([sign-in](https://docs.pi-hole.net/api/auth/)). The names of the count fields come from the open-source [pihole-exporter](https://pkg.go.dev/github.com/eko/pihole-exporter/internal/pihole), not from Pi-hole's own reference. Your Pi-hole serves that reference at `/api/docs`. If a count shows as unknown while DNS is answering, compare the names there. On 28 December 2026 all of them matched image 2026.12.0.

Pi-hole's counts cover the last 24 hours. Atlas therefore keeps the last counts of each day instead of adding readings up, for five weeks. Days are UTC, so in North America a day ends in the afternoon or evening. After a restore from backup, the days show again once the reporter has a new sign-in and reports.

## Get an email when something goes silent

Atlas cannot tell you that its own computer is off. An outside service can. The server checks in every five minutes, and the service emails you when a check-in stays away. [Healthchecks.io](https://healthchecks.io/pricing) does this free for up to 20 checks. It learns that your server is on and your home's internet address, and nothing about what you browse.

1. Make a free account there and add three checks named `server`, `atlas` and `dns`. Give each a period of 5 minutes and a grace time of 10 minutes. Check that email is switched on for all three.
2. Put their addresses in a file on the server. Treat them as passwords. Each line is a name, `=` and the address. Run the first two commands only once, because the second one empties the file:

        sudo install -d -m 700 /etc/atlas-checkin
        sudo install -m 600 /dev/null /etc/atlas-checkin/addresses
        sudo nano /etc/atlas-checkin/addresses

3. Look at what it finds, check in once, then schedule it:

        for f in reporter dns_reporter checkin; do sudo install -D -m 644 linux/$f.py /usr/local/lib/atlas/$f.py; done
        sudo python3 /usr/local/lib/atlas/checkin.py --dns 192.168.1.50:53 --print
        sudo python3 /usr/local/lib/atlas/checkin.py --dns 192.168.1.50:53
        sudo python3 /usr/local/lib/atlas/checkin.py --dns 192.168.1.50:53 --units /etc/systemd/system
        sudo systemctl daemon-reload
        sudo systemctl enable --now atlas-checkin.timer

4. Test it. Stop Pi-hole and wait up to 20 minutes for the email about `dns`. Start it and wait for the one that says it is back.

| Email about | What it means |
|---|---|
| `dns` only | The server is fine, but Pi-hole does not answer, or it cannot reach 1.1.1.2 to look names up |
| `atlas` only | Atlas does not answer, and the server is fine |
| All three | The server is off or stuck, or the home's internet is down. The service cannot tell which |

Before Pi-hole exists, leave out the `dns=` line. The server must not use its own Pi-hole for DNS, as step 4 above says, or a stopped Pi-hole silences all three.

## Upgrades

Change the image tag and digest in `network/compose.yaml` on purpose, after reading the release notes. Upgrade at a time when a few minutes without DNS is acceptable. GitHub may [propose a newer version](../DEVELOPMENT.md#update-proposals) in a pull request. Merging one changes only the file, not a running Pi-hole. Do not use an automatic updater.
