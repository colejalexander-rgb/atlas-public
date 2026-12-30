"""Ask each listed app's web address whether it answers, and tell Atlas. Reads only.

The file names each service by its ID in Atlas and gives the address to ask:
    {"finance": "http://127.0.0.1:8001/", "job-search": "http://127.0.0.1:8002/health"}
It sends one plain request per app. It never signs in or follows a redirect, and Atlas gets a state and a short
reason, never the address. An answer shows that the app's web page is up, not that everything behind it works.
An app that counts its own use (usage.py) adds two totals to its answer, and they are passed on. Nothing else
in the answer is read. Without them, opens and errors are left out, as memory and storage always are.
Readings are marked as sample data unless --live is given and Atlas has ATLAS_LIVE_STATUS=on.
"""
import argparse, http.client, json, queue, re, socket, ssl, sys, threading, time, urllib.error, urllib.parse, urllib.request, uuid
from datetime import datetime, timezone
from pathlib import Path
import dns_reporter, reporter

SERVICE = """[Unit]
Description=Atlas service reporter (reads only)
After=network-online.target

[Service]
Type=oneshot
DynamicUser=yes
LoadCredential=token:/etc/atlas-services/token
LoadCredential=services:/etc/atlas-services/services.json
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
NoNewPrivileges=yes
CapabilityBoundingSet=
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX
MemoryMax=128M
TimeoutStartSec=60
ExecStart=/usr/bin/python3 {tool} --token-file %d/token --file %d/services {options}
"""
TIMER = """[Unit]
Description=Check the listed services every minute

[Timer]
OnBootSec=90
OnUnitActiveSec=60
AccuracySec=5

[Install]
WantedBy=timers.target
"""
MOST = 50       # as many as Atlas lists
WAIT = 25       # seconds for all apps together. They are asked at the same time
SEND = 15       # seconds to start telling Atlas after that. With the last send, all of it stays within the minute

AWAY = "unknown","Its machine could not be reached"
# No proxy and no redirects, so the answer is the app's own. One for all apps: each loads every known certificate, about a megabyte.
OPENER = urllib.request.build_opener(reporter.Stay,urllib.request.ProxyHandler({}))

def totals(headers):
    """The app's own running totals. One that is missing or not a sensible number is left out."""
    out = {}
    for name,field in (("Atlas-Opens","opens_total"),("Atlas-Errors","errors_total")):
        value = headers.get(name) or ""
        if re.fullmatch("[0-9]{1,13}",value) and int(value)<=10**12: out[field] = int(value)
    return out

def ask(url,timeout=5,note=None):
    """One request. Gives the state and, unless it is running, why. Notes when the machine's name is known, and any totals."""
    note = {} if note is None else note
    note.pop("totals",None)
    try:
        # The timeout does not cover this lookup, which can take far longer when the home DNS is down.
        parts = urllib.parse.urlsplit(url); socket.getaddrinfo(parts.hostname,parts.port or parts.scheme,type=socket.SOCK_STREAM)
    except (OSError,UnicodeError): return AWAY
    note["known"] = True; silent = "unhealthy",f"It gave no answer in {timeout} seconds"
    try:
        with OPENER.open(urllib.request.Request(url,headers={"User-Agent":"atlas-service-reporter"}),timeout=timeout) as r: note["totals"] = totals(r.headers)
        return "running",None
    except urllib.error.HTTPError as e:
        note["totals"] = totals(e.headers); e.close()
        # A redirect or a sign-in page means that something is there and working.
        return ("running",None) if e.code<400 or e.code in (401,403) else ("unhealthy",f"It answered with error {e.code}")
    except urllib.error.URLError as e:
        if isinstance(e.reason,ConnectionRefusedError): return "stopped","Nothing answers at its address"
        if isinstance(e.reason,ssl.SSLCertVerificationError): return "unhealthy","Its certificate is not trusted"
        if isinstance(e.reason,(ssl.SSLError,ConnectionError)): return "unhealthy","It broke off the connection"
        # Reached, but it hung while setting up https.
        if isinstance(e.reason,TimeoutError) and "handshake" in str(e.reason): return silent
        return AWAY
    except TimeoutError: return silent
    except (OSError,http.client.HTTPException,ValueError): return "unhealthy","Its answer was broken"

def check(url,pause=10,note=None):
    """An app that is just restarting must not raise an alarm, so a bad answer is asked for again."""
    first = ask(url,note=note)
    if first[0]=="running": return first
    time.sleep(pause)
    return ask(url,note=note)

def readings(services,wait=None):
    """One result per service as it comes in. An app that never finishes answering holds up nobody."""
    notes = {id:{} for id in services}
    done,end = queue.Queue(),time.monotonic()+(WAIT if wait is None else wait)
    def one(id,url):
        try: found = check(url,note=notes[id])
        except Exception: found = "unknown","The check itself failed"
        done.put((id,*found))
    for id,url in services.items(): threading.Thread(target=one,args=(id,url),daemon=True).start()
    left = set(services)
    while left:
        try: id,state,reason = done.get(timeout=max(0,end-time.monotonic()))
        except queue.Empty: break
        left.discard(id); yield id,state,reason,notes[id].get("totals",{})
    for id in sorted(left): yield (id,"unhealthy","It did not finish its answer in time",{}) if "known" in notes[id] else (id,*AWAY,{})

def listed(text):
    """The services in the owner's file. A mistake is named by its entry, never by its address."""
    def once(pairs):
        if len({k for k,_ in pairs})<len(pairs): raise ValueError
        return dict(pairs)
    try: found = json.loads(text,object_pairs_hook=once)
    except ValueError: sys.exit('The services file is not valid. It should look like {"finance": "http://127.0.0.1:8001/"}, with each ID once')
    if not isinstance(found,dict) or not 0<len(found)<=MOST: sys.exit(f"The services file must name 1 to {MOST} services")
    for n,(id,url) in enumerate(found.items(),1):
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}",id): sys.exit(f"Service {n} in the file: use its ID from Atlas, in small letters, digits and dashes")
        try:
            parts = urllib.parse.urlsplit(url if isinstance(url,str) else ""); parts.port
            good = parts.scheme in ("http","https") and parts.hostname and url.isascii() and url.isprintable() and " " not in url
        except ValueError: good = False
        if not good: sys.exit(f"{id}: use a full http or https address")
        if "@" in parts.netloc: sys.exit(f"{id}: leave the sign-in out of the address")
    return found

def body(a,id,state,reason,totals):
    out = dict(request_id=uuid.uuid4().hex,service=id,simulated=not a.live,observed_at=datetime.now(timezone.utc).isoformat(),state=state,**totals)
    return out if reason is None else dict(out,reason=reason)

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--file",default="/etc/atlas-services/services.json",help="the services to ask")
    p.add_argument("--base",default="http://127.0.0.1:8876",help="Atlas's address")
    p.add_argument("--token-file",default="/etc/atlas-services/token")
    p.add_argument("--live",action="store_true",help="mark the readings as real, not sample data")
    p.add_argument("--print",action="store_true",help="show what each app answers without sending it")
    p.add_argument("--units",metavar="FOLDER",help="write the systemd schedule files, without installing them")
    a = p.parse_args(argv)
    # It ends up in a systemd command line, so no spaces, quotes or substitutions.
    if not re.fullmatch(r"[A-Za-z0-9_.:/\[\]-]{1,200}",a.base): sys.exit("Atlas's address has a character that is not allowed")
    if a.units:
        folder = Path(a.units); folder.mkdir(parents=True,exist_ok=True)
        (folder/"atlas-services.service").write_text(SERVICE.format(tool=Path(__file__).resolve(),options=f"--base {a.base}"+(" --live" if a.live else "")))
        (folder/"atlas-services.timer").write_text(TIMER)
        print(f"Wrote 2 files to {folder}. Nothing is scheduled yet"); return
    services = listed(dns_reporter.secret(a.file,"services"))
    if a.print:
        for id,state,reason,counted in readings(services):
            print(f"{id}: {state}"+(f". {reason}" if reason else "")+"".join(f". {field.split('_')[0].capitalize()} so far: {n}" for field,n in counted.items()))
        return
    token = dns_reporter.secret(a.token_file,"token")
    failed,end = [],time.monotonic()+WAIT+SEND
    for id,state,reason,counted in readings(services):
        if time.monotonic()>end: failed.append(f"{id}: no time left to tell Atlas"); continue
        try: reporter.send(a.base,token,body(a,id,state,reason,counted),"/v1/services/report")
        except reporter.Refused as e: failed.append(f"{id}: {e}")
        except SystemExit as e: failed.append(str(e)); break   # Atlas is away, so the rest would fail too
    if failed: sys.exit("\n".join(failed))

if __name__=="__main__": main()
