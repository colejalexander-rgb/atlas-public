"""Compare what a rebuilt Atlas holds with what the running one holds. SAFE-7. It only reads. Standard library only.

  python install/rebuild_check.py http://127.0.0.1:8876 http://127.0.0.1:8877

The owner's sign-in of the first address comes from ATLAS_OWNER_TOKEN and of the second from ATLAS_OTHER_TOKEN.
It prints "same" or "different" for each area and nothing else: no value, name or amount.
Exit code 0 when all are the same, 1 when something differs and 2 when it could not compare.
"""
import argparse, http.client, json, os, sys, urllib.error, urllib.parse, urllib.request
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent/"linux"))
import reporter

LOCAL = ("127.0.0.1","localhost")
WAIT = 300

class Trouble(Exception): pass

# Each area is what Atlas gives the owner, without what says how this copy of Atlas is set up.
def finance_records(get): return json.loads(get("ledger/records")["records"])
def finance_settings(get):
    held = get("ledger/settings")
    return held["settings"] and json.loads(held["settings"]),held["at"]
def every(get,kind):
    """All pages of one kind of job record."""
    rows,yours,after = [],set(),0
    while after is not None:
        page = get(f"job-search/records/{kind}?limit=1000&after={int(after)}")
        rows += page["rows"]; yours |= set(map(str,page["yours"])); after = page["after"]
    return sorted(json.dumps(r,sort_keys=True) for r in rows),yours
def job_postings(get): return [every(get,kind) for kind in ("postings","decisions","passes","ratings","locals")]
def job_settings(get): return get("job-search/settings"),get("job-search/searches"),get("job-search/apply/answers")
def shifts(get): return get("gig/shifts")
def burble(get):
    held = get("burble")
    return {k:held[k] for k in ("revision","settings","places_revision","places")}
AREAS = (("finance records",finance_records),("finance settings",finance_settings),("job postings with decisions",job_postings),
         ("job settings",job_settings),("shifts",shifts),("Burble settings",burble))

def address(text):
    """(how to reach it, what it is) for https, or for this computer alone, so that a sign-in goes nowhere else."""
    parts = urllib.parse.urlsplit(text)
    local = parts.hostname in LOCAL
    try: port = parts.port
    except ValueError: port = -1
    if not parts.hostname or port==-1 or not (parts.scheme=="https" or parts.scheme=="http" and local): raise Trouble("An address must use https, or be this computer")
    return text.rstrip("/"),(parts.scheme,"127.0.0.1" if local else parts.hostname,port,parts.path.rstrip("/"))
def reader(base,token,which):
    # No proxy and no redirects, as for the reporters.
    opener = urllib.request.build_opener(reporter.Stay,urllib.request.ProxyHandler({}))
    def get(path):
        request = urllib.request.Request(f"{base}/v1/{path}",headers={"Authorization":"Bearer "+token})
        try:
            with opener.open(request,timeout=WAIT) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            e.close()
            if e.code in (401,403): raise Trouble(f"The {which} Atlas did not accept its sign-in. A restored database keeps none of the older ones, so use the owner's")
            raise Trouble(f"The {which} Atlas answered {e.code}")
        except (OSError,http.client.HTTPException): raise Trouble(f"The {which} Atlas cannot be reached")
        except ValueError: raise Trouble(f"The {which} address does not answer as Atlas does")
    return get

def compare(one,two):
    """(area, whether it is the same) for each, from two functions that read an Atlas."""
    for name,read in AREAS:
        try: yield name,read(one)==read(two)
        except (KeyError,TypeError,ValueError,AttributeError): raise Trouble(f"One Atlas gave {name} in a form this tool does not know. Run both on the same version") from None

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("first",help="the running Atlas"); p.add_argument("second",help="the rebuilt one")
    a = p.parse_args(argv)
    try:
        (one,what),(two,other) = address(a.first),address(a.second)
        if what==other: raise Trouble("Both addresses are the same Atlas, which would always look the same")
        tokens = [os.environ.get(name,"").strip() for name in ("ATLAS_OWNER_TOKEN","ATLAS_OTHER_TOKEN")]
        if not all(tokens): raise Trouble("Set ATLAS_OWNER_TOKEN and ATLAS_OTHER_TOKEN to the two owner sign-ins first")
        differ = False
        for name,same in compare(reader(one,tokens[0],"first"),reader(two,tokens[1],"second")):
            differ |= not same
            print(f"{name}: {'same' if same else 'different'}")
    except Trouble as e:
        print(e,file=sys.stderr); return 2
    return 1 if differ else 0
if __name__=="__main__": sys.exit(main())
