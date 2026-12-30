"""Check a Pi-hole and tell Atlas whether DNS answers, and what was blocked. Reads only.

It asks the resolver one real DNS question, then reads two figures from the Pi-hole API.
It never pauses blocking or changes a list. The Pi-hole password stays on this host: Atlas gets
states and counts, never the password, a domain anyone looked up, or a device's name.
Readings are marked as sample data unless --live is given and Atlas has ATLAS_LIVE_STATUS=on.
Anything that cannot be read is sent as missing, never as zero.

The API paths and field names are those of Pi-hole v6. Each Pi-hole serves its own reference at
/api/docs: check it there after installing or upgrading.
"""
import argparse, http.client, json, os, re, socket, subprocess, sys, time, urllib.error, urllib.parse, urllib.request, uuid
from pathlib import Path
import reporter

SERVICE = """[Unit]
Description=Atlas DNS reporter (reads only)
After=network-online.target

[Service]
Type=oneshot
DynamicUser=yes
LoadCredential=token:/etc/atlas-dns/token
LoadCredential=password:/etc/atlas-dns/password
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
NoNewPrivileges=yes
CapabilityBoundingSet=
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX
MemoryMax=64M
TimeoutStartSec=60
ExecStart=/usr/bin/python3 {tool} --token-file %d/token --password-file %d/password {options}
"""
TIMER = """[Unit]
Description=Check DNS every minute

[Timer]
OnBootSec=90
OnUnitActiveSec=60
AccuracySec=5

[Install]
WantedBy=timers.target
"""

def question(name):
    labels = name.strip(".").split(".")
    if not all(0<len(l)<64 and l.isascii() for l in labels): raise ValueError("Not a domain name")
    return b"".join(bytes([len(l)])+l.encode() for l in labels)+b"\x00\x00\x01\x00\x01"

def answers(server,port,name,timeout=3,tries=3):
    """True if the resolver gives an address. One lost packet must not raise an alarm, so it asks again."""
    for _ in range(tries):
        ident = os.urandom(2)
        try:
            with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
                s.settimeout(timeout); s.connect((server,port))
                s.send(ident+b"\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00"+question(name))
                r = s.recv(1232)
        except OSError: continue
        if len(r)>=12 and r[:2]==ident and r[2]&0x80 and not r[3]&0x0F and int.from_bytes(r[6:8],"big"): return True
        time.sleep(.5)
    return False

def call(base,path,sid=None,method="GET",body=None):
    headers = {"Content-Type":"application/json"}
    if sid: headers["X-FTL-SID"] = sid
    request = urllib.request.Request(base.rstrip("/")+path,data=None if body is None else json.dumps(body).encode(),headers=headers,method=method)
    # No proxy and no redirects, so the password reaches the Pi-hole or nobody.
    opener = urllib.request.build_opener(reporter.Stay,urllib.request.ProxyHandler({}))
    with opener.open(request,timeout=8) as r:
        data = r.read(1_000_000)
    return json.loads(data) if data else {}

def count(value): return value if type(value) is int and value>=0 else None

def figures(base,password):
    """The counts and blocking state. Raises if they cannot be read."""
    sid = None
    if password:
        sid = call(base,"/api/auth",method="POST",body={"password":password})["session"]["sid"]
        if not sid: raise ValueError("Pi-hole did not open a session")
    try:
        summary = call(base,"/api/stats/summary",sid)
        blocking = call(base,"/api/dns/blocking",sid)
    finally:
        # Pi-hole allows only a few sessions at once, so each check gives its own back.
        if sid: reporter.attempt(lambda:call(base,"/api/auth",sid,"DELETE"))
    state,timer = blocking.get("blocking"),blocking.get("timer")
    state = {True:"enabled",False:"disabled"}.get(state,state) if isinstance(state,bool) else state
    queries,gravity,clients = (summary.get(k) or {} for k in ("queries","gravity","clients"))
    return dict(blocking=state if state in ("enabled","disabled","failed") else "unknown",
        timer=max(0,timer) if type(timer) in (int,float) else None,
        queries_total=count(queries.get("total")),queries_blocked=count(queries.get("blocked")),
        domains_blocked=count(gravity.get("domains_being_blocked")),clients_active=count(clients.get("active")))

def safe(url):
    """The password must not cross the network in the clear."""
    parts = urllib.parse.urlsplit(url)
    return parts.scheme=="https" or (parts.scheme=="http" and parts.hostname in ("127.0.0.1","localhost"))

def reading(a,password):
    server,_,port = a.dns.partition(":")
    out = dict(resolver=a.id,simulated=not a.live,answering=answers(server,int(port or 53),a.name),api_ok=False,blocking="unknown")
    try:
        out.update(figures(a.pihole,password),api_ok=True)
    except (OSError,http.client.HTTPException,ValueError,KeyError,TypeError,AttributeError): pass
    return out

WINDOWS = os.name=="nt"
# Windows has no such mode, so its own access list is read: first the account that runs this, then each entry.
ACCESS = """$ErrorActionPreference='Stop'; $sid=[Security.Principal.SecurityIdentifier]
[Security.Principal.WindowsIdentity]::GetCurrent().User.Value
foreach($r in [IO.File]::GetAccessControl($env:ATLAS_SECRET_FILE).GetAccessRules($true,$true,$sid)){"$($r.AccessControlType) $($r.IdentityReference.Value)"}"""
def private(said):
    """True when only this account, Windows itself and its administrators may open the file."""
    me,*rules = said.split("\n") if (said := said.replace("\r","").strip()) else [""]
    fine = {"Allow "+who for who in (me,"S-1-5-18","S-1-5-32-544","S-1-3-4")}
    return me.startswith("S-1-") and bool(rules) and all(r in fine or r.startswith("Deny ") for r in rules)
def windows_access(path):
    shell = Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32/WindowsPowerShell/v1.0/powershell.exe"
    return subprocess.run([str(shell),"-NoProfile","-NonInteractive","-Command",ACCESS],env={**os.environ,"ATLAS_SECRET_FILE":str(Path(path).resolve())},stdin=subprocess.DEVNULL,
        capture_output=True,text=True,check=True,timeout=60,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)).stdout

def secret(path,label):
    try:
        if WINDOWS:
            os.stat(path)
            try: fine = private(windows_access(path))
            except (OSError,subprocess.SubprocessError): sys.exit(f"Cannot tell who may read the {label} file {path}")
            if not fine: sys.exit(f"Other users can read the {label}. Keep it in a folder of your own, such as {Path.home()/'AtlasReader'}")
        elif os.stat(path).st_mode & 0o077 and "CREDENTIALS_DIRECTORY" not in os.environ:
            sys.exit(f"Other users can read the {label}. Run: chmod 600 {path}")
        return Path(path).read_text().strip()
    except OSError: sys.exit(f"Cannot read the {label} file {path}")

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--id",default="pihole",help="the name shown in Atlas")
    p.add_argument("--pihole",default="http://127.0.0.1:8053",help="the Pi-hole web address: https, or this machine")
    p.add_argument("--dns",default="127.0.0.1:53",help="the resolver to ask, as address or address:port")
    p.add_argument("--name",default="example.com",help="the name to look up as the test")
    p.add_argument("--base",default="http://127.0.0.1:8876",help="Atlas's address")
    p.add_argument("--token-file",default="/etc/atlas-dns/token")
    p.add_argument("--password-file",default="/etc/atlas-dns/password",help="a Pi-hole app password")
    p.add_argument("--no-password",action="store_true",help="the Pi-hole has no password set")
    p.add_argument("--live",action="store_true",help="mark the reading as real, not sample data")
    p.add_argument("--print",action="store_true",help="show the reading without sending it")
    p.add_argument("--units",metavar="FOLDER",help="write the systemd schedule files, without installing them")
    a = p.parse_args(argv)
    if not safe(a.pihole): sys.exit("The Pi-hole address must use https, or be this machine")
    # These end up in a systemd command line, so no spaces, quotes or substitutions.
    if not all(re.fullmatch(r"[A-Za-z0-9_.:/\[\]-]{1,200}",str(getattr(a,k))) for k in ("id","pihole","dns","name","base")): sys.exit("That value has a character that is not allowed")
    if a.units:
        folder = Path(a.units); folder.mkdir(parents=True,exist_ok=True)
        options = [f"--{k} {getattr(a,k)}" for k in ("id","pihole","dns","name","base")]+(["--live"] if a.live else [])
        unit = SERVICE.format(tool=Path(__file__).resolve(),options=" ".join(options))
        if a.no_password: unit = unit.replace("LoadCredential=password:/etc/atlas-dns/password\n","").replace("--password-file %d/password","--no-password")
        (folder/"atlas-dns.service").write_text(unit)
        (folder/"atlas-dns.timer").write_text(TIMER)
        print(f"Wrote 2 files to {folder}. Nothing is scheduled yet"); return
    password = None if a.no_password else secret(a.password_file,"password")
    if a.print: print(json.dumps(reading(a,password),indent=1)); return
    token = secret(a.token_file,"token")
    reporter.send(a.base,token,dict(request_id=uuid.uuid4().hex,**reading(a,password)),"/v1/dns/report")

if __name__=="__main__": main()
