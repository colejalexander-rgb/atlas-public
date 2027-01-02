"""Send this Linux host's CPU, memory, disk, temperature and uptime to Atlas. Reads only.

It needs an identity with the "report" scope, which can do nothing else in Atlas.
Readings are marked as sample data unless --live is given and Atlas has ATLAS_LIVE_STATUS=on.
Anything that cannot be read is sent as missing, never as zero.
"""
import argparse, http.client, json, os, re, subprocess, sys, time, urllib.error, urllib.parse, urllib.request, uuid
from datetime import datetime, timezone
from pathlib import Path

DRIVE_OLD = 15*60     # seconds. The drive is read every five minutes
CPU_SENSORS = ("coretemp","k10temp","zenpower","cpu_thermal","acpitz")
SERVICE = """[Unit]
Description=Atlas host reporter (reads only)
After=network-online.target

[Service]
Type=oneshot
DynamicUser=yes
LoadCredential=token:/etc/atlas-reporter/token
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
NoNewPrivileges=yes
CapabilityBoundingSet=
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX
MemoryMax=64M
TimeoutStartSec=30
ExecStart=/usr/bin/python3 {tool} --id linux-host --token-file %d/token {backup} --service docker --service tailscaled{live}{compare}
"""
TIMER = """[Unit]
Description=Send host status to Atlas every minute

[Timer]
OnBootSec=60
OnUnitActiveSec=60
AccuracySec=5

[Install]
WantedBy=timers.target
"""

def attempt(read):
    """A value that cannot be read is missing. It must never stop the rest of the report."""
    try: return read()
    except (OSError,ValueError,IndexError,KeyError,TypeError,ZeroDivisionError,subprocess.SubprocessError): return None

def cpu(root):
    def ticks():
        n = [int(x) for x in (root/"proc/stat").read_text().splitlines()[0].split()[1:9]]
        return sum(n),n[3]+n[4]
    total,idle = ticks()
    time.sleep(.5)
    total2,idle2 = ticks()
    return round(min(100,max(0,100*(1-(idle2-idle)/(total2-total)))),1)
def memory(root):
    m = {k:int(v.split()[0]) for k,v in (line.split(":") for line in (root/"proc/meminfo").read_text().splitlines())}
    return round(100*(1-m["MemAvailable"]/m["MemTotal"]),1)
def disk(root):
    s = os.statvfs(root)
    used = s.f_blocks-s.f_bfree
    return round(100*used/(used+s.f_bavail),1)
def temperature(root):
    found = [int(t.read_text())/1000 for h in (root/"sys/class/hwmon").iterdir()
             if (h/"name").read_text().strip() in CPU_SENSORS for t in h.glob("temp*_input")]
    return max(found) if found else None
def group(root,name):
    """What the kernel says when systemd cannot be asked: its bus refuses the reporter's temporary user on some systems.
    A running service has a group of processes, and a stopped one has none. Reading this needs no rights.
    Only services in system.slice that keep a process running can be read so, as Docker and Tailscale do."""
    top = root/"sys/fs/cgroup"
    # Only the one layout where a missing folder does mean that nothing runs.
    if not ((top/"cgroup.controllers").is_file() and (top/"system.slice").is_dir()): return "unknown"
    try: events = (top/"system.slice"/(name+".service")/"cgroup.events").read_text()
    except FileNotFoundError: return "stopped"
    except OSError: return "unknown"
    return {"populated 1":"running","populated 0":"stopped"}.get(next((l for l in events.splitlines() if l.startswith("populated ")),""),"unknown")
def services(names,root):
    out = []
    for name in names:
        state = attempt(lambda:subprocess.run(["systemctl","is-active",name+".service"],capture_output=True,text=True,timeout=5).stdout.strip())
        # No answer at all, not an answer such as "activating".
        said = {"active":"running","inactive":"stopped","failed":"stopped"}.get(state,"unknown") if state else group(root,name)
        out.append(dict(name=name,state=said))
    return out
MOST_UNITS = 150
def program(root,folder):
    """What a container mainly runs: the short name of its process that holds the most memory. Never what it was started with."""
    found = []
    for pid in (folder/"cgroup.procs").read_text().split():
        held = attempt(lambda:int((root/"proc"/pid/"statm").read_text().split()[1]))
        name = attempt(lambda:(root/"proc"/pid/"comm").read_text().strip())
        if held is not None and name: found.append((held,name))
    return re.sub(r"[^A-Za-z0-9_.:+-]","_",max(found)[1])[:32] if found else None
def whole_drives(root):
    """The computer's real drives, as "major:minor" with the bytes each has read and written. A partition has no device of
    its own, and neither has a layer laid over a drive, so nothing is counted twice."""
    found = {}
    for line in (root/"proc/diskstats").read_text().splitlines():
        n = line.split()
        if (root/"sys/dev/block"/(n[0]+":"+n[1])/"device").exists(): found[n[0]+":"+n[1]] = 512*(int(n[5])+int(n[9]))
    return found
def cards(root):
    """The names of the network cards that stand for a device, as linux/network_reader.py counts them."""
    return {p.name for p in (root/"sys/class/net").iterdir() if (p/"device").exists()}
def traffic(text):
    """Bytes received and sent by each link in a /proc/net/dev."""
    found = {}
    for line in text.splitlines()[2:]:
        name,_,figures = line.partition(":")
        n = figures.split()
        found[name.strip()] = int(n[0])+int(n[8])
    return found
def own_traffic(root,folder,real):
    """What a container with a network of its own has received and sent. None for one that shares the computer's network,
    whose figures would be everybody's. Any process of it shows the same, and anyone may read that."""
    for pid in (folder/"cgroup.procs").read_text().split():
        found = attempt(lambda:traffic((root/"proc"/pid/"net/dev").read_text()))
        if found is None: continue
        # One that shares it sees every card of the computer, and Docker's own link.
        if real<=set(found) or "docker0" in found: return None
        return sum(v for k,v in found.items() if k!="lo")
    return None
def transferred(folder,drives):
    """What a group has read from and written to the real drives. Only where the computer counts it for that group."""
    total,drive = 0,False
    # Word by word. A drive can stand with no figures, and an older kernel then runs the next drive's name onto its line.
    for word in (folder/"io.stat").read_text().split():
        name,equals,value = word.partition("=")
        if not equals: drive = name in drives
        elif drive and name in ("rbytes","wbytes"): total += int(value)
    return total
def encrypted(root):
    """Whether a drive is encrypted by the computer. What is written then reaches the drive in nobody's name, so a service
    that writes much would read as writing nothing."""
    return any(p.read_text().startswith("CRYPT-") for p in (root/"sys/block").glob("*/dm/uuid"))
def unit(root,folder,drives=None,real=None):
    """One unit's totals. Memory is without what the computer takes back when it needs room: the file cache and some of the
    kernel's own. Of a name like getty@tty1 the part after @ is left out, as it can name a device or an address."""
    def lines(name): return dict(line.split() for line in (folder/name).read_text().splitlines())
    def memory():
        cached = lines("memory.stat")
        spare = sum(int(cached[k]) for k in ("inactive_file","active_file"))+int(cached.get("slab_reclaimable",0))
        return max(0,int((folder/"memory.current").read_text())-spare)
    # A group that is made anew, as when a service starts again, gets a new number. Atlas then counts its total from nothing.
    out = dict(name=re.sub(r"@.*(\.(?:service|scope))$",r"@\1",folder.name),run=attempt(lambda:folder.stat().st_ino),cpu_us=attempt(lambda:int(lines("cpu.stat")["usage_usec"])),memory=attempt(memory))
    # Left out when unknown, like a figure this program never sent.
    if drives and (said := attempt(lambda:transferred(folder,drives))) is not None: out["disk"] = said
    if re.fullmatch(r"docker-[0-9a-f]{64}\.scope",folder.name):
        if said := attempt(lambda:program(root,folder)): out["program"] = said
        if real and (said := attempt(lambda:own_traffic(root,folder,real))) is not None: out["net"] = said
    return out
def units(root,folder,drives,real):
    """Every running service and container under a group. Docker's containers each have a group of their own."""
    for inside in sorted(folder.iterdir()):
        if not inside.is_dir(): continue
        if inside.name.endswith(".slice"): yield from units(root,inside,drives,real)
        elif inside.name.endswith((".service",".scope")) and re.fullmatch(r"[A-Za-z0-9_.@:\\-]{1,200}",inside.name): yield unit(root,inside,drives,real)
def usage(root):
    """What each service has used so far, from the kernel's groups, which anyone may read. Atlas works out the shares. SERV-06."""
    top = root/"sys/fs/cgroup"
    if not ((top/"cgroup.controllers").is_file() and (top/"system.slice").is_dir()): return None
    drives,real = attempt(lambda:whole_drives(root)),attempt(lambda:cards(root))
    # Unknown per service where that cannot be told, or would be wrong.
    if attempt(lambda:encrypted(root)) is not False: drives = None
    found = list(units(root,top/"system.slice",drives,real))
    # All who are signed in are one row, and so is systemd's own group.
    found += [unit(root,top/name,drives,real) for name in ("user.slice","init.scope") if (top/name).is_dir()]
    stat = (root/"proc/stat").read_text().splitlines()
    def busy():
        n = [int(x) for x in stat[0].split()[1:9]]
        return (sum(n)-n[3]-n[4])*1_000_000//os.sysconf("SC_CLK_TCK")
    def used():
        m = {k:int(v.split()[0]) for k,v in (line.split(":") for line in (root/"proc/meminfo").read_text().splitlines())}
        return 1024*(m["MemTotal"]-m["MemAvailable"])
    # One that ended while it was read is left out. Without its number its whole total would count as new.
    found = [u for u in found if u["run"] is not None]
    # The smallest give way if there are ever too many. They then count under Everything else.
    found = sorted(found,key=lambda u:-(u["memory"] or 0))[:MOST_UNITS]
    said = dict(at=float((root/"proc/uptime").read_text().split()[0]),cores=sum(1 for line in stat if re.match(r"cpu[0-9]",line)),
        busy_us=attempt(busy),memory_used=attempt(used),units=found)
    # The whole computer's, read after the groups so that it holds all that they counted.
    if drives := attempt(lambda:whole_drives(root)): said["disk_total"] = sum(drives.values())
    def carried():
        seen = traffic((root/"proc/net/dev").read_text())
        return sum(seen[n] for n in real) if real else None
    if (total := attempt(carried)) is not None: said["net_total"] = total
    return said
def power(root):
    """Mains or battery. A computer that does not say gives nothing."""
    online = [(s/"online").read_text().strip() for s in (root/"sys/class/power_supply").iterdir() if (s/"type").read_text().strip()=="Mains"]
    return ("mains" if "1" in online else "battery") if online else None
DRIVE = ("healthy","temp_c","transfer_errors","reallocated","uncorrectable","timeouts","dropouts")
def drive(root):
    """What drive_reader.py last wrote. It runs as the administrator, so this program needs no rights."""
    found = json.loads((root/"run/atlas-drive/drive.json").read_text())
    # An old file says nothing about the drive now.
    if not -60<=time.time()-found["at"]<=DRIVE_OLD: return None
    return {k:found[k] for k in DRIVE if k in found} or None
def backup(path):
    s = json.loads(Path(path).read_text())
    if not s["last_attempt"]: return None
    r = s["restore"] or {}
    good = r.get("result")=="success"
    # Dates and results only. The error text can name private paths, so it stays on this host.
    said = dict(result=s["last_attempt"],completed_at=s["last_success_at"],target_hours=s.get("target_hours",48),restore_verified=good,restore_at=r["at"] if good else None)
    # Only a host whose copies need a sign-in that ends says anything about one.
    if key := s.get("sign_in"): said.update(sign_in_ends=key["ends_at"],sign_in_ended=key["ended"])
    return said

def old_copy(source):
    """Whether this program differs from the one in Atlas's folder. A file that cannot be read says nothing."""
    return bool(attempt(lambda:Path(source).read_bytes()!=Path(__file__).read_bytes()))

def without_newer(payload):
    """Take out what only a newer Atlas knows. Says whether there was any."""
    found = [payload.pop("usage",None),payload.pop("reporter_old",None),payload.pop("drive",None),payload.pop("power",None),*((payload.get("backup") or {}).pop(k,None) for k in ("sign_in_ends","sign_in_ended"))]
    return any(x is not None for x in found)

def without_flows(payload):
    """Take out disk and network per service, which an Atlas from before them does not know. Says whether there were any."""
    use = payload.get("usage") or {}
    found = [use.pop(k,None) for k in ("disk_total","net_total")]+[u.pop(k,None) for u in use.get("units",()) for k in ("disk","net")]
    return any(x is not None for x in found)

def reading(a):
    root = Path(a.root)
    payload = dict(condition="up",cpu_pct=attempt(lambda:cpu(root)),memory_pct=attempt(lambda:memory(root)),
        disk_pct=attempt(lambda:disk(root)),temp_c=attempt(lambda:temperature(root)),
        uptime_s=attempt(lambda:int(float((root/"proc/uptime").read_text().split()[0]))),
        # Atlas answers for itself: this line only arrives if it is running.
        services=[dict(name="atlas",state="running"),*services(a.service,root)],
        backup=attempt(lambda:backup(a.backup_status)) if a.backup_status and not a.no_backup else None,backup_off=a.no_backup)
    # Left out when unknown, like the words below.
    for key,read in (("drive",drive),("power",power),("usage",usage)):
        if found := attempt(lambda:read(root)): payload[key] = found
    # Only said when true, so an Atlas that does not know the word yet is not troubled by it.
    if a.compare and old_copy(a.compare): payload["reporter_old"] = True
    now = datetime.now(timezone.utc).isoformat()
    return dict(id=a.id,kind="host",simulated=not a.live,mode="active",last_attempt="success",last_attempt_at=now,
                last_success_at=now,max_age_minutes=5,payload=payload)

class Refused(SystemExit):
    """Atlas answered and said no. Another reading may still be accepted."""

class Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a): return None

# No proxy and no redirects, so the token reaches Atlas or nobody. Built once: each one loads every known certificate, and
# a program that sends every second filled its memory with old ones before Python got round to freeing them.
OPENER = urllib.request.build_opener(Stay,urllib.request.ProxyHandler({}))

def send(base,token,body,path="/v1/status/report"):
    parts = urllib.parse.urlsplit(base)
    if parts.scheme!="https" and not (parts.scheme=="http" and parts.hostname in ("127.0.0.1","localhost")):
        sys.exit("Atlas's address must use https, or be this machine")
    request = urllib.request.Request(base.rstrip("/")+path,data=json.dumps(body).encode(),
        headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
    for last in (False,True):
        try:
            OPENER.open(request,timeout=8).close(); return
        except urllib.error.HTTPError as e:
            if e.code!=503 or last: raise Refused(f"Atlas refused the reading: {e.code}")
        except (OSError,http.client.HTTPException):
            if last: sys.exit("The reporter cannot reach Atlas")
        time.sleep(1)  # The same request again, so Atlas stores it once.

def main():
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--id",default="linux-host",help="the name shown in Atlas")
    p.add_argument("--base",default="http://127.0.0.1:8876")
    p.add_argument("--token-file",default="/etc/atlas-reporter/token")
    p.add_argument("--backup-status",help="status.json written by backup.py")
    p.add_argument("--no-backup",action="store_true",help="this host has no backups for now. Atlas shows that instead of an alarm")
    p.add_argument("--service",action="append",default=[],help="a systemd service to check. Repeatable")
    p.add_argument("--live",action="store_true",help="mark the reading as real, not sample data")
    p.add_argument("--print",action="store_true",help="show the reading without sending it")
    p.add_argument("--compare",metavar="FILE",help="reporter.py in Atlas's folder. Status says when this copy differs from it")
    p.add_argument("--units",metavar="FOLDER",help="write the systemd schedule files, without installing them")
    p.add_argument("--root",default="/",help=argparse.SUPPRESS)
    a = p.parse_args()
    # It ends up in a systemd command line, so no spaces, quotes or substitutions.
    if a.compare and not re.fullmatch(r"[A-Za-z0-9_./-]+",str(Path(a.compare).resolve())): p.error("--compare names a folder with a character that is not allowed")
    if a.units:
        folder = Path(a.units); folder.mkdir(parents=True,exist_ok=True)
        (folder/"atlas-reporter.service").write_text(SERVICE.format(tool=Path(__file__).resolve(),
            backup="--no-backup" if a.no_backup else "--backup-status /var/lib/atlas-backup/status.json",
            live=" --live" if a.live else "",compare=f" --compare {Path(a.compare).resolve()}" if a.compare else ""))
        (folder/"atlas-reporter.timer").write_text(TIMER)
        print(f"Wrote 2 files to {folder}. Nothing is scheduled yet"); return
    if a.print: print(json.dumps(reading(a),indent=1)); return
    try:
        if os.stat(a.token_file).st_mode & 0o077 and "CREDENTIALS_DIRECTORY" not in os.environ:
            sys.exit(f"Other users can read the token. Run: chmod 600 {a.token_file}")
        token = Path(a.token_file).read_text().strip()
    except OSError: sys.exit(f"Cannot read the token file {a.token_file}")
    said = reading(a)
    try: send(a.base,token,dict(request_id=uuid.uuid4().hex,reading=said))
    except Refused as e:
        # An older Atlas refuses the whole reading for a word it does not know. The newest words go first, so the rest still arrives.
        for drop in (without_flows,lambda p:p.pop("usage",None) is not None,without_newer):
            if not str(e).endswith("422"): raise e
            if not drop(said["payload"]): continue
            try: send(a.base,token,dict(request_id=uuid.uuid4().hex,reading=said)); return
            except Refused as again: e = again
        raise e

if __name__=="__main__": main()
