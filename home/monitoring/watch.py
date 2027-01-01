"""Watch Atlas from a second machine, so an Atlas that is completely unreachable is still noticed (roadmap E5).

  python watch.py --base https://name.tailnet.ts.net --state watch.json

Run it every few minutes from a scheduler on another computer. It asks only Atlas's public health
line, sends no credential, and prints a line only when something changes. It sends no message anywhere.
"""
import argparse, http.client, json, os, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path

FAILS = 3      # checks in a row before it is called unreachable
CLEARS = 3     # checks in a row before it is called back
EMPTY = dict(state="unknown",fails=0,clears=0,since=None,checked_at=None)

class Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a): return None

def probe(base):
    """True only for Atlas's own health answer. A sign-in page or a proxy error is not Atlas."""
    parts = urllib.parse.urlsplit(base)
    if parts.scheme!="https" and not (parts.scheme=="http" and parts.hostname in ("127.0.0.1","localhost")):
        sys.exit("Atlas's address must use https, or be this machine")
    opener = urllib.request.build_opener(Stay,urllib.request.ProxyHandler({}))
    try:
        with opener.open(base.rstrip("/")+"/v1/health",timeout=8) as r: return "mode" in json.loads(r.read(4096))
    except (OSError,ValueError,TypeError,http.client.HTTPException): return False

def step(state,reached,now,planned=None):
    """The next state, and the one line to say if something changed."""
    s = {**EMPTY,**state,"checked_at":now}
    if reached:
        s["fails"],s["clears"] = 0,s["clears"]+1
        if s["state"]=="unknown": s.update(state="up",since=now)
        elif s["state"]=="down" and s["clears"]>=CLEARS:
            down = s["since"]; s.update(state="up",since=now)
            return s,f"Atlas is reachable again. It was unreachable from {down}"
    else:
        s["clears"] = 0
        # A planned shutdown holds the count, so the silence is not reported or saved up.
        if planned and datetime.fromisoformat(now)<planned: s["fails"] = 0; return s,None
        s["fails"] += 1
        if s["state"]!="down" and s["fails"]>=FAILS:
            s.update(state="down",since=now)
            return s,f"Atlas has been unreachable for {s['fails']} checks"
    return s,None

def load(path):
    try:
        s = json.loads(path.read_text())
        return s if isinstance(s,dict) and s.get("state") in ("up","down","unknown") else EMPTY
    except (OSError,ValueError): return EMPTY
def save(path,state):
    tmp = path.with_name(path.name+".tmp")
    tmp.write_text(json.dumps(state))
    os.replace(tmp,path)

def main(argv=None,reach=probe):
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--base",required=True)
    p.add_argument("--state",type=Path,required=True,help="where the last result is kept")
    p.add_argument("--planned-until",help="a time with offset, such as 2026-12-29T08:00:00-05:00")
    a = p.parse_args(argv)
    planned = None
    if a.planned_until:
        planned = datetime.fromisoformat(a.planned_until)
        if planned.tzinfo is None: p.error("--planned-until needs a time zone offset")
    state,line = step(load(a.state),reach(a.base),datetime.now(timezone.utc).isoformat(timespec="seconds"),planned)
    save(a.state,state)
    if line: print(line)
    return 1 if state["state"]=="down" else 0

if __name__=="__main__": sys.exit(main())
