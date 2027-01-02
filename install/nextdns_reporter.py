"""Tell Atlas how many names NextDNS looked up and blocked. Reads only. NET-02.

  python install/nextdns_reporter.py --print
  python install/nextdns_reporter.py --live

It asks NextDNS for counts: never for a name that was looked up, and it changes nothing there. The key stays in one file on
this computer. Atlas gets the counts, never the key or the profile's ID. A count that cannot be read is sent as missing,
never as zero. Readings are marked as sample data unless --live is given and Atlas has ATLAS_LIVE_STATUS=on.
Standard library only. HOST.md section 12 has the task that runs it. It keeps log.txt beside the key file.
"""
import argparse, http.client, json, re, sys, urllib.error, urllib.parse, urllib.request, uuid
from datetime import datetime, timezone
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent/"linux"))      # behind atlas/, which has a usage.py of its own
import dns_reporter, reporter
from changes_reader import note

API = "https://api.nextdns.io"
PROFILE = r"[A-Za-z0-9]{1,32}"
KEY = r"[!-~]{8,200}"            # what may stand in a header

class Unread(Exception):
    """NextDNS gave no figures. The words are fit for a log: they never hold the key or an address."""

def now(): return datetime.now(timezone.utc)
def get(path,key,**query):
    request = urllib.request.Request(API+path+("?"+urllib.parse.urlencode(query) if query else ""),
        headers={"X-Api-Key":key,"Accept":"application/json","User-Agent":"atlas"})
    # No proxy and no redirects, so the key reaches NextDNS or nobody.
    opener = urllib.request.build_opener(reporter.Stay,urllib.request.ProxyHandler({}))
    try:
        with opener.open(request,timeout=15) as r: said = json.loads(r.read(1_000_000))
    except urllib.error.HTTPError as e:
        raise Unread({403:"NextDNS does not accept the key",404:"NextDNS does not know the profile",429:"NextDNS asks to slow down"}.get(e.code,f"NextDNS answered {e.code}")) from None
    except (OSError,http.client.HTTPException): raise Unread("NextDNS cannot be reached") from None
    except (ValueError,RecursionError): raise Unread("NextDNS's answer cannot be read") from None
    data = said.get("data") if isinstance(said,dict) else None
    if not isinstance(data,list): raise Unread("NextDNS's answer cannot be read")
    return data

def only_profile(key):
    found = [p.get("id") for p in get("/profiles",key) if isinstance(p,dict)]
    if len(found)!=1: raise Unread(f"The account has {len(found)} profiles. Name one in a file profile beside the key")
    if not isinstance(found[0],str) or not re.fullmatch(PROFILE,found[0]): raise Unread("NextDNS's answer cannot be read")
    return found[0]
def counts(rows):
    """(all, blocked), or (None, None) when that cannot be told. An empty answer also comes when nothing is kept, so it is no zero."""
    by = {}
    for row in rows:
        status,n = (row.get("status"),dns_reporter.count(row.get("queries"))) if isinstance(row,dict) else (None,None)
        if not isinstance(status,str) or n is None or status in by: return None,None
        by[status] = n
    return (sum(by.values()),by.get("blocked",0)) if by else (None,None)
def figures(key,profile):
    path = f"/profiles/{profile or only_profile(key)}/analytics/status"
    total,blocked = counts(get(path,key,**{"from":"-1d"}))
    month,_ = counts(get(path,key,**{"from":f"{now():%Y-%m}-01T00:00:00Z"}))
    return dict(queries_total=total,queries_blocked=blocked,queries_month=month)

def reading(a,key):
    """What Atlas is told, and what went wrong if anything did."""
    out,wrong = dict(resolver=a.id,kind="nextdns",simulated=not a.live,answering=False,api_ok=False),None
    try: out.update(figures(key,a.profile),answering=True,api_ok=True)
    except Unread as e: wrong = str(e)
    return out,wrong

REFUSED = {"401":"Atlas no longer accepts this sign-in. A restore signs every limited sign-in out. Make a new one, as in HOST.md section 12",
           "403":"Atlas refused the reading. Either live readings are switched off, or this sign-in may not send readings under this name"}
def options(argv):
    home = Path.home()/"AtlasNextDNS"
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter,allow_abbrev=False)
    p.add_argument("--id",default="nextdns",help="the name shown in Atlas")
    p.add_argument("--profile",help="the NextDNS profile's ID. Needed only when the account has several")
    p.add_argument("--key-file",default=str(home/"key"),help="a NextDNS API key")
    p.add_argument("--token-file",default=str(home/"token"),help="the reader's own Atlas sign-in")
    p.add_argument("--base",default="http://127.0.0.1:8876",help="Atlas's address")
    p.add_argument("--live",action="store_true",help="mark the reading as real, not sample data")
    p.add_argument("--print",action="store_true",help="show the reading without sending it")
    a = p.parse_args(argv)
    if a.profile and not re.fullmatch(PROFILE,a.profile): p.error("that is not a profile's ID")
    return a
def secret(path,label):
    try: return dns_reporter.secret(path,label)
    except SystemExit as e:
        said = str(e.code).replace("AtlasReader","AtlasNextDNS")      # it names another reader's folder
        # A key given by mistake in place of the file's name must not reach the screen or the log.
        sys.exit(f"Cannot read the {label} file" if said.startswith("Cannot read") else said)
def work(a):
    """One run. Gives the line for the log."""
    # An account with several profiles names one in a file beside the key, which the hourly timer reads too.
    named = Path(a.key_file).with_name("profile")
    if not a.profile and named.is_file():
        a.profile = named.read_text(encoding="utf-8",errors="replace").strip()
        if not re.fullmatch(PROFILE,a.profile): sys.exit("The profile file does not hold one profile's ID")
    key = secret(a.key_file,"key")
    if not re.fullmatch(KEY,key): sys.exit("The key file does not hold one key")
    if a.print:
        said,wrong = reading(a,key); print(json.dumps(said,indent=1))
        if wrong: sys.exit(wrong)
        return None
    token = secret(a.token_file,"token")
    said,wrong = reading(a,key)
    try: reporter.send(a.base,token,dict(request_id=uuid.uuid4().hex,**said),"/v1/dns/report")
    except reporter.Refused as e: sys.exit(REFUSED.get(str(e.code).rsplit(" ",1)[-1],str(e.code)))
    if wrong: sys.exit(wrong+". Atlas was told that there are no figures")
    return "Told Atlas the counts"+(", but NextDNS keeps none yet" if said["queries_total"] is None else "")
def main(argv=None):
    a = options(argv)
    # pythonw shows nothing, so the log is where a run says how it ended. --print writes nothing.
    log = None if a.print else Path(a.key_file).with_name("log.txt")
    try: said = work(a)
    except SystemExit as e:
        if log and e.code: note(log,f"Failed: {e.code}")
        raise
    except Exception as e:
        if log: note(log,f"Failed: {type(e).__name__}")
        raise
    if log: note(log,said)
if __name__=="__main__": main()
