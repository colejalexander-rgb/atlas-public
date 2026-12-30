"""Tell an outside service that this server, Atlas and home DNS are alive, so silence sends an email.

Atlas cannot report that the server under it has stopped. An outside service can: it expects a check-in every few
minutes and sends the email when one stays away. Each address in the file is one such check:

  server=https://hc-ping.com/...   always sent. Silence means no power, a crash, or no internet at home
  atlas=https://hc-ping.com/...    held back while Atlas does not answer
  dns=https://hc-ping.com/...      held back while Pi-hole does not answer

An address is a secret: whoever has it can fake a check-in. It is never printed. Nothing else is sent.
"""
import argparse, http.client, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
import dns_reporter, reporter

NAMES = ("server","atlas","dns")
SERVICE = """[Unit]
Description=Atlas check-in with an outside service
After=network-online.target

[Service]
Type=oneshot
DynamicUser=yes
LoadCredential=addresses:/etc/atlas-checkin/addresses
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
NoNewPrivileges=yes
CapabilityBoundingSet=
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX
MemoryMax=64M
TimeoutStartSec=120
ExecStart=/usr/bin/python3 {tool} --file %d/addresses {options}
"""
TIMER = """[Unit]
Description=Check in every five minutes

[Timer]
OnBootSec=60
OnUnitActiveSec=300
AccuracySec=5

[Install]
WantedBy=timers.target
"""

def addresses(text):
    """The checks named in the file. A mistake stops the run here, by line number, without showing the address."""
    found = {}
    for n,line in enumerate(text.splitlines(),1):
        line = line.strip()
        if not line or line.startswith("#"): continue
        name,_,url = (x.strip() for x in line.partition("="))
        if name=="relay": name = "atlas"   # its name before 30 December 2026
        if name not in NAMES: raise ValueError(f"Line {n}: start with one of {', '.join(NAMES)} and =")
        if name in found: raise ValueError(f"Line {n}: {name} is there twice")
        try: parts = urllib.parse.urlsplit(url); parts.port
        except ValueError: parts = None
        if not parts or not parts.hostname or not re.fullmatch(r"[!-~]+",url) or "@" in parts.netloc or parts.fragment \
           or not (parts.scheme=="https" or (parts.scheme=="http" and parts.hostname=="127.0.0.1")):
            raise ValueError(f"Line {n}: the address for {name} must be a full https address")
        if url in found.values(): raise ValueError(f"Line {n}: {name} needs an address of its own")
        found[name] = url
    if not found: raise ValueError("The file has no address")
    return found

def place(text):
    """The resolver as address and port. IPv4 or a name: the test question is sent over IPv4."""
    server,_,port = text.partition(":")
    if not server or not re.fullmatch(r"\d{1,5}",port or "53") or not 0<int(port or 53)<65536: raise ValueError("Give --dns as address or address:port, such as 192.168.1.50:53")
    return server,int(port or 53)

def fetch(url,opener):
    with opener.open(url,timeout=8) as r: return r.read(4096)

def atlas_answers(base,tries=3):
    """True only for Atlas's own health answer. One slow moment must not count as silence, so it asks again."""
    opener = urllib.request.build_opener(reporter.Stay,urllib.request.ProxyHandler({}))
    for n in range(tries):
        if n: time.sleep(2)
        try:
            if "mode" in json.loads(fetch(base.rstrip("/")+"/v1/health",opener)): return True
        except (OSError,ValueError,TypeError,http.client.HTTPException): pass
    return False

def checkin(url,tries=3):
    """None if the check-in was accepted, else why not."""
    # No redirects, so the secret address reaches the service or nobody.
    opener = urllib.request.build_opener(reporter.Stay)
    why = ""
    for n in range(tries):
        if n: time.sleep(2)
        try: said = fetch(url,opener).decode("utf-8","replace").strip()
        except urllib.error.HTTPError as e: why = f"the service refused it: {e.code}"; continue
        except (OSError,ValueError,http.client.HTTPException): why = "the service cannot be reached"; continue
        # Healthchecks.io answers 200 "OK (not found)" for an address it does not know.
        if said=="OK": return None
        return "the service does not know this address" if "not found" in said else "the service did not accept it"
    return why

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--file",default="/etc/atlas-checkin/addresses",help="the addresses, one name=address a line")
    p.add_argument("--base",default="http://127.0.0.1:8876",help="Atlas's address")
    p.add_argument("--dns",default="127.0.0.1:53",help="the resolver to ask, as address or address:port")
    p.add_argument("--name",default="example.com",help="the name to look up as the test")
    p.add_argument("--print",action="store_true",help="show what is alive without checking in")
    p.add_argument("--units",metavar="FOLDER",help="write the systemd schedule files, without installing them")
    a = p.parse_args(argv)
    # These end up in a systemd command line, so no spaces, quotes or substitutions.
    if not all(re.fullmatch(r"[A-Za-z0-9_.:/\[\]-]{1,200}",getattr(a,k)) for k in ("base","dns","name")): sys.exit("That value has a character that is not allowed")
    try: server,port = place(a.dns)
    except ValueError as e: sys.exit(str(e))
    if a.units:
        folder = Path(a.units); folder.mkdir(parents=True,exist_ok=True)
        (folder/"atlas-checkin.service").write_text(SERVICE.format(tool=Path(__file__).resolve(),options=" ".join(f"--{k} {getattr(a,k)}" for k in ("base","dns","name"))))
        (folder/"atlas-checkin.timer").write_text(TIMER)
        print(f"Wrote 2 files to {folder}. Nothing is scheduled yet"); return 0
    try: urls = addresses(dns_reporter.secret(a.file,"address"))
    except ValueError as e: sys.exit(str(e))
    alive = dict(server=lambda:True,atlas=lambda:atlas_answers(a.base),dns=lambda:dns_reporter.answers(server,port,a.name))
    failed = False
    for name,url in urls.items():
        # Whatever goes wrong with one part, the others still check in. The kind of error is safe to show, its text may not be.
        try: up = alive[name]()
        except Exception as e: print(f"{name}: could not be checked, {type(e).__name__}"); failed = True; continue
        if not up: print(f"{name}: not answering, so its check-in is held back"); continue
        if a.print: print(f"{name}: answering"); continue
        problem = checkin(url)
        print(f"{name}: "+(problem or "checked in"))
        failed |= bool(problem)
    return int(failed)

if __name__=="__main__": sys.exit(main())
