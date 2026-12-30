"""Ask GitHub about the open pull requests of the owner's listed public projects, and tell Atlas. Reads only.

Atlas names the projects. This program has no GitHub key, so GitHub shows it public projects only, and it cannot
merge, comment or start anything. Without a key GitHub answers 60 requests an hour for one internet address.
This program asks at most 50, counted in its state file, and says which pull requests it left out.
Run it every ten minutes. A run that gets no list tells Atlas why, and Atlas keeps the last one with its age.
A pull request belongs to an Atlas task when its description has a line such as "Task: tidy-inbox".
Required checks are GitHub check runs. One that a service reports as an older "commit status" reads as missing.
"""
import argparse, http.client, json, os, re, sys, tempfile, threading, time, urllib.error, urllib.parse, urllib.request, uuid
from datetime import datetime, timezone
from pathlib import Path
import dns_reporter, reporter

SERVICE = """[Unit]
Description=Atlas reader for open pull requests (reads only)
After=network-online.target

[Service]
Type=oneshot
DynamicUser=yes
StateDirectory=atlas-changes
LoadCredential=token:/etc/atlas-changes/token
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
NoNewPrivileges=yes
CapabilityBoundingSet=
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX
MemoryMax=256M
TimeoutStartSec=300
ExecStart=/usr/bin/python3 {tool} --token-file %d/token --state /var/lib/atlas-changes/state.json {options}
"""
TIMER = """[Unit]
Description=Ask GitHub about open pull requests every ten minutes

[Timer]
OnBootSec=120
OnUnitActiveSec=600
AccuracySec=30

[Install]
WantedBy=timers.target
"""
HOUR = 3600
MOST = 50            # requests in any hour. GitHub's own limit is 60, and others at home share it
LISTS = 7            # kept for each project's list in any hour, so asking about checks never uses them up
ROUNDS = 6           # runs in an hour
PROJECTS = 5         # as many as Atlas lists
WAIT = 15            # seconds for one whole answer
TOGETHER = 180       # seconds for all of them
LONGEST = 16<<20     # bytes in one answer. A list holds up to 100 descriptions
# No proxy and no redirects, so an answer is GitHub's own, about the project that was asked for.
OPENER = urllib.request.build_opener(reporter.Stay,urllib.request.ProxyHandler({}))
REPO = re.compile(r"[A-Za-z0-9-]{1,39}/(?!\.+$)[A-Za-z0-9._-]{1,100}")
TASK = re.compile(r"(?im)^[ \t]{0,3}(?:[-*][ \t]+)?\**task(?: id)?\**:\**[ \t]*`?([A-Za-z0-9_.][A-Za-z0-9_.-]{0,63})`?[ \t]*\r?$")

class Trouble(Exception):
    """GitHub gave no usable answer. The text is one of the reasons Atlas knows."""

def stamp(t): return datetime.fromtimestamp(t,timezone.utc).isoformat()
def line(text,most):
    """Atlas cleans these words again. Here they only have to fit."""
    if not isinstance(text,str): raise ValueError("no text")
    return " ".join("".join(x if x.isprintable() else " " for x in text).split())[:most]

class Memory:
    """What has to outlast one run: when GitHub was asked, how long to stay away, the rules and the checks read so far."""
    def __init__(self,path):
        self.path,self.asked,self.away,self.rules,self.checks = path and Path(path),[],0,{},{}
        if not self.path or not self.path.exists(): return
        try:
            d = json.loads(self.path.read_text(encoding="utf-8")); now = time.time()
            asked = [(float(t),str(kind)) for t,kind in d["asked"]]; away = float(d["away"])
            if not isinstance(d["rules"],dict) or not isinstance(d["checks"],dict): raise ValueError
            # A clock that was set back must not lock the reader out for longer than an hour.
            self.asked,self.away = [(min(t,now),kind) for t,kind in asked],min(away,now+HOUR)
            self.rules,self.checks = d["rules"],d["checks"]
        except (OSError,ValueError,KeyError,TypeError):
            # How much was asked is not known, so the hour counts as used up.
            self.asked = [(time.time(),"lost")]*MOST
    def save(self):
        if not self.path: return
        try:
            with tempfile.NamedTemporaryFile("w",dir=self.path.parent,delete=False,encoding="utf-8") as f:
                json.dump(dict(asked=self.asked,away=self.away,rules=self.rules,checks=self.checks),f)
            os.replace(f.name,self.path)
        except OSError: sys.exit(f"Cannot write the state file {self.path}, so the hourly limit could not be kept")
    def used(self,kind=None):
        self.asked = [x for x in self.asked if time.time()-x[0]<HOUR]
        return sum(kind is None or k==kind for _,k in self.asked)

class GitHub:
    def __init__(self,base,memory,projects):
        self.base,self.memory,self.end = base.rstrip("/"),memory,time.monotonic()+TOGETHER
        self.room = MOST-LISTS*projects        # what is left for rules and checks
    def may(self,kind="more"):
        return self.memory.used()<MOST and (kind=="list" or self.memory.used()-self.memory.used("list")<self.room) and time.time()>=self.memory.away and time.monotonic()<self.end
    def get(self,path,kind="more"):
        if time.time()<self.memory.away: raise Trouble("limit")
        if not self.may(kind): raise Trouble("budget")
        # Written down before it is asked, so that a run that is cut short still counts.
        self.memory.asked.append((time.time(),kind)); self.memory.save()
        box = []
        def one():
            try: box.append(self.fetch(path))
            except Trouble as e: box.append(e)
            except Exception: box.append(Trouble("broken"))
        # In its own thread, because an answer that drips in would never reach the timeout of a single read.
        t = threading.Thread(target=one,daemon=True); t.start(); t.join(WAIT)
        found = box[0] if box else Trouble("unreachable")
        if isinstance(found,Trouble): raise found
        return found
    def fetch(self,path):
        request = urllib.request.Request(self.base+path,headers={"User-Agent":"atlas-changes-reader","Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28"})
        try:
            with OPENER.open(request,timeout=WAIT) as r:
                raw = r.read(LONGEST+1)
                if len(raw)>LONGEST: raise Trouble("broken")
                self.pace(r.headers)
        except urllib.error.HTTPError as e:
            with e: self.pace(e.headers,e.code)
            if e.code in (403,429): raise Trouble("limit")
            raise Trouble("not-public" if e.code in (301,302,307,308,404,451) else "unreachable" if e.code>=500 else "broken")
        except (OSError,http.client.HTTPException): raise Trouble("unreachable")
        try: return json.loads(raw)
        except (ValueError,RecursionError): raise Trouble("broken")
    def pace(self,headers,code=200):
        """Stay away until GitHub's hour is over once it says that nothing is left."""
        number = lambda name:int(v) if re.fullmatch("[0-9]{1,12}",v := headers.get(name) or "") else None
        left,reset,later,now = number("X-RateLimit-Remaining"),number("X-RateLimit-Reset"),number("Retry-After"),time.time()
        if code in (403,429) or left==0:
            until = now+later if later is not None else reset if reset is not None and left==0 else now+(600 if code!=200 else HOUR)
            self.memory.away = min(max(until,now+60),now+HOUR)

def task(body):
    """The one task a description names. Two different ones are none."""
    found = set(TASK.findall(body)) if isinstance(body,str) else set()
    return found.pop() if len(found)==1 else None
def listed(found):
    """The open changes as GitHub gave them, checked. One that makes no sense makes the whole list unusable."""
    if not isinstance(found,list): raise ValueError
    out = []
    for x in found:
        if x["state"]!="open": raise ValueError
        number,sha,made = x["number"],x["head"]["sha"],datetime.fromisoformat(x["created_at"])
        if type(number) is not int or number<1 or not re.fullmatch("[0-9a-f]{40}|[0-9a-f]{64}",sha) or made.tzinfo is None or type(x["draft"]) is not bool: raise ValueError
        # A deleted account has no user.
        out.append(dict(number=number,title=line(x["title"],300),branch=line(x["head"]["ref"],300),author=line((x["user"] or {"login":""})["login"],100),
            draft=x["draft"],created_at=made.isoformat(),commit=sha,task=task(x["body"]),base=x["base"]["ref"],private=x["base"]["repo"]["private"] is not False))
    return out
def required(github,repo,base):
    """The checks GitHub wants before a merge into this branch: name and app. None when that cannot be read."""
    key,rules = repo+" "+base,github.memory.rules
    if (old := rules.get(key)) and 0<=time.time()-old["at"]<HOUR-60: return [tuple(x) for x in old["names"]]
    where = urllib.parse.quote(base,safe="")
    found = github.get(f"/repos/{repo}/rules/branches/{where}?per_page=100")
    names = {(k["context"],k.get("integration_id")) for r in found if r["type"]=="required_status_checks" for k in r["parameters"]["required_status_checks"]}
    if not names:
        # The older kind of protection is told by the branch itself.
        kept = (github.get(f"/repos/{repo}/branches/{where}").get("protection") or {}).get("required_status_checks") or {}
        if kept.get("enforcement_level")!="off": names = {(k["context"],k.get("app_id")) for k in kept.get("checks") or []}|({(k,None) for k in kept.get("contexts") or []} if not kept.get("checks") else set())
    if any(not isinstance(n,str) or not (app is None or type(app) is int) for n,app in names): raise ValueError
    names = sorted(names,key=lambda x:(x[0],x[1] or 0))
    # What was read by the old rules says nothing about new ones.
    if old and [tuple(x) for x in old["names"]]!=names:
        for k in [k for k in github.memory.checks if k.startswith(repo+" ")]: del github.memory.checks[k]
    rules[key] = dict(at=time.time(),names=names)
    return names
RESULT = dict(success="passed",failure="failed",timed_out="failed",startup_failure="failed",cancelled="stopped",stale="stopped",action_required="stopped",skipped="skipped",neutral="skipped")
def checks(github,repo,sha,names):
    """Each required check on one commit. GitHub's newest run of a name counts."""
    if not names: return []
    runs,page = {},1
    while True:
        found = github.get(f"/repos/{repo}/commits/{sha}/check-runs?per_page=100&page={page}")
        for r in found["check_runs"]:
            if r["head_sha"]!=sha: raise ValueError
            for name in ((r["name"],(r["app"] or {}).get("id")),(r["name"],None)):
                if name not in runs or r["id"]>runs[name]["id"]: runs[name] = r
        if page*100>=found["total_count"]: break
        if page==3: raise ValueError      # some would be missed, so nothing is claimed
        page += 1
    def state(r):
        if r is None: return "missing"
        return RESULT.get(r["conclusion"],"unknown") if r["status"]=="completed" else "running" if r["status"] in ("queued","in_progress","waiting","requested","pending") else "unknown"
    return [dict(name=line(name,200),state=state(runs.get((name,app)))) for name,app in names]

def settled(known): return bool(known) and all(x["state"]=="passed" for x in known["checks"])
def read_checks(github,lists):
    """Fill in the checks for every list. New commits go first, then those that can still change, longest unread first."""
    memory,all_changes = github.memory,[(repo,x) for repo,xs in lists.items() for x in xs]
    key = lambda repo,x:f"{repo} {x['commit']} {x['base']}"
    # A commit that is no longer the newest of an open change is forgotten.
    now_open = {key(r,x) for r,x in all_changes}
    memory.checks = {k:v for k,v in memory.checks.items() if k in now_open or k.split(" ")[0] not in lists}
    names,why = {},{}
    for repo,base in dict.fromkeys((r,x["base"]) for r,x in all_changes):
        try: names[repo,base] = required(github,repo,base)
        except (Trouble,KeyError,TypeError,ValueError,AttributeError) as e: why[repo,base] = str(e) in ("budget","limit")
    order = sorted(all_changes,key=lambda p:(k := memory.checks.get(key(*p)),0 if k is None else k["at"])[1])
    again = max(1,github.room//ROUNDS)
    for repo,x in order:
        known = memory.checks.get(key(repo,x)); base = (repo,x["base"]); x["left_out"] = False
        if base not in names:
            x["left_out"] = why[base]; continue        # without the rules no result means anything
        if not settled(known):
            if not github.may() or known and not again: x["left_out"] = True
            else:
                again -= known is not None
                try:
                    known = dict(at=time.time(),checks=checks(github,repo,x["commit"],names[base])); memory.checks[key(repo,x)] = known
                except Trouble as e: x["left_out"] = str(e) in ("budget","limit")
                except (KeyError,TypeError,ValueError,AttributeError): known = None; memory.checks.pop(key(repo,x),None)      # it answered, but not in a way that says anything
        if known: x["checks"],x["checked_at"] = known["checks"],stamp(known["at"])
    memory.rules = {k:v for k,v in memory.rules.items() if 0<=time.time()-v["at"]<24*HOUR}
    memory.save()

def readings(github,repos):
    """One reading for each project: its open changes, or why there is no list."""
    lists,times,trouble,more = {},{},{},{}
    for repo in repos:
        try:
            found = github.get(f"/repos/{repo}/pulls?state=open&per_page=100","list")
            changes = listed(found)
            if any(x["private"] for x in changes): raise Trouble("not-public")
            lists[repo],more[repo] = changes,len(found)>=100
        except Trouble as e: trouble[repo] = str(e)
        except (KeyError,TypeError,ValueError,AttributeError): trouble[repo] = "broken"
        times[repo] = time.time()
    read_checks(github,lists)
    for repo in repos:
        out = dict(request_id=uuid.uuid4().hex,repo=repo,private=False,observed_at=stamp(times[repo]))
        if repo in trouble: yield dict(out,trouble=trouble[repo])
        else: yield dict(out,more=more[repo],changes=[{k:v for k,v in x.items() if k not in ("base","private")} for x in lists[repo]])

def projects(base,token):
    """The names the owner listed in Atlas, without the made-up ones."""
    reporter_only = urllib.request.Request(base.rstrip("/")+"/v1/changes/projects",headers={"Authorization":"Bearer "+token})
    try:
        with OPENER.open(reporter_only,timeout=8) as r: found = json.loads(r.read(1<<20))
        names = [p["repo"] for p in found["projects"] if p["simulated"] is False]
    except urllib.error.HTTPError as e: e.close(); sys.exit(f"Atlas refused to name the projects: {e.code}")
    except (OSError,http.client.HTTPException): sys.exit("The reader cannot reach Atlas")
    except (ValueError,KeyError,TypeError): sys.exit("Atlas's list of projects was broken")
    if len(names)>PROJECTS or any(not isinstance(n,str) or not REPO.fullmatch(n) for n in names): sys.exit("Atlas's list of projects was broken")
    return names

def address(text,what):
    parts = urllib.parse.urlsplit(text)
    # It ends up in a systemd command line, so no spaces, quotes or substitutions.
    if not re.fullmatch(r"[A-Za-z0-9_.:/\[\]-]{1,200}",text) or parts.scheme!="https" and not (parts.scheme=="http" and parts.hostname in ("127.0.0.1","localhost")):
        sys.exit(f"{what} address must use https, or be this machine")
    return text
def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--base",default="http://127.0.0.1:8876",help="Atlas's address")
    p.add_argument("--token-file",default="/etc/atlas-changes/token")
    p.add_argument("--state",default="/var/lib/atlas-changes/state.json",help="where to remember how often GitHub was asked")
    p.add_argument("--live",action="store_true",help="ask GitHub. Without it this only names the projects it would ask about")
    p.add_argument("--print",action="store_true",help="with --live: show what GitHub said without sending it to Atlas")
    p.add_argument("--units",metavar="FOLDER",help="write the systemd schedule files, without installing them")
    p.add_argument("--github",default="https://api.github.com",help=argparse.SUPPRESS)
    a = p.parse_args(argv)
    address(a.base,"Atlas's"); address(a.github,"GitHub's")
    if a.units:
        folder = Path(a.units); folder.mkdir(parents=True,exist_ok=True)
        (folder/"atlas-changes.service").write_text(SERVICE.format(tool=Path(__file__).resolve(),options=f"--base {a.base}"+(" --live" if a.live else "")))
        (folder/"atlas-changes.timer").write_text(TIMER)
        print(f"Wrote 2 files to {folder}. Nothing is scheduled yet"); return
    token = dns_reporter.secret(a.token_file,"token")
    repos = projects(a.base,token)
    if not repos: print("No projects are listed in Atlas"); return
    if not a.live: print("Nothing was asked. With --live this asks GitHub about: "+", ".join(repos)); return
    memory = Memory(a.state); failed = []
    for body in readings(GitHub(a.github,memory,len(repos)),repos):
        body["simulated"] = False
        if a.print: print(json.dumps(body,indent=1)); continue
        try: reporter.send(a.base,token,body,"/v1/changes/report")
        except reporter.Refused as e: failed.append(f"{body['repo']}: {e}")
        except SystemExit as e: failed.append(str(e)); break      # Atlas is away, so the rest would fail too
    if failed: sys.exit("\n".join(failed))

if __name__=="__main__": main()
