"""Ask GitHub about the open pull requests of the owner's listed public projects, and tell Atlas. Reads only.

Atlas names the projects. This program has no GitHub key, so GitHub shows it public projects only, and it cannot
merge, comment or start anything. Without a key GitHub answers 60 requests an hour for one internet address.
This program asks at most 50, counted in its state file, and says which pull requests it left out. The count is lost
if that file is deleted or the clock jumps ahead, and then GitHub's own limit is what stops it.
Run it every ten minutes: by --units on Linux, by HOST.md section 8 on Windows. A run that gets no list tells Atlas why, and Atlas keeps the last one with its age.
While Atlas's own project is listed, each run also fetches its main branch with Git, counts its lines and sends Atlas the numbers (LOC-01).
A pull request belongs to an Atlas task when its description has a line such as "Task: tidy-inbox".
List only projects of your own: a pull request counts as yours when the account in the project's name opened it.
Required checks are GitHub check runs. One that a service reports as an older "commit status" reads as missing.
"""
import argparse, contextlib, hashlib, http.client, json, math, os, re, subprocess, sys, tempfile, threading, time, urllib.error, urllib.parse, urllib.request, uuid
from datetime import datetime, timezone
from pathlib import Path
import dns_reporter, reporter
sys.path.append(str(Path(__file__).resolve().parent.parent/"tools"))
import loc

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
RULES,RULES_MOST = 1500,HOUR      # what GitHub requires is asked again after 25 minutes, and not believed after an hour
PASSED = 3300        # a passed commit is asked about again after 55 minutes, because its checks can be run again
REQUIRED = 50        # checks that Atlas takes for one change
PROJECTS = 3         # as many as Atlas lists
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

def when(t,now):
    """A stored time. One in the future, from a clock that was ahead, is refused."""
    if type(t) not in (int,float) or not math.isfinite(t) or t>now+60: raise ValueError
    return min(t,now)
def pairs(names):
    if not isinstance(names,list) or not all(isinstance(x,list) and len(x)==2 and isinstance(x[0],str) and (x[1] is None or type(x[1]) is int) for x in names): raise ValueError
    return names
class Memory:
    """What has to outlast one run: when GitHub was asked, how long to stay away, the rules, and what was read of each change."""
    def __init__(self,path):
        self.path,self.asked,self.away,self.rules,self.changes = path and Path(path),[],0,{},{}
        if not self.path or not self.path.exists(): return
        now = time.time()
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            # A clock that was set back must not lock the reader out for longer than an hour.
            asked = [(float(t),str(kind)) for t,kind in d["asked"]]; away = float(d["away"])
            if not all(math.isfinite(t) for t,_ in asked) or not math.isfinite(away): raise ValueError
            rules,changes = d["rules"].items(),d["changes"].items()
        except (OSError,ValueError,KeyError,TypeError,AttributeError,OverflowError,RecursionError):
            # How much was asked is not known, so the hour counts as used up.
            self.asked = [(now,"lost")]*MOST; return
        self.asked,self.away = [(min(t,now),kind) for t,kind in asked],min(away,now+HOUR)
        # The rest only saves requests. What does not make sense is read again.
        for key,x in rules:
            with contextlib.suppress(ValueError,KeyError,TypeError,AttributeError,OverflowError): self.rules[key] = dict(at=when(x["at"],now),names=pairs(x["names"]))
        for key,x in changes:
            with contextlib.suppress(ValueError,KeyError,TypeError,AttributeError,OverflowError):
                one = dict(commit=str(x["commit"]),base=str(x["base"]),tried=when(x["tried"],now))
                if x.get("new") is True: one["new"] = True
                if "checks" in x:
                    if len(x["checks"])!=len(pairs(x["names"])) or any(set(k)!={"name","state"} for k in x["checks"]): raise ValueError
                    one.update(at=when(x["at"],now),names=x["names"],checks=x["checks"])
                self.changes[key] = one
    def save(self):
        if not self.path: return
        f = None
        try:
            with tempfile.NamedTemporaryFile("w",dir=self.path.parent,delete=False,encoding="utf-8") as f:
                json.dump(dict(asked=self.asked,away=self.away,rules=self.rules,changes=self.changes),f)
            os.replace(f.name,self.path)
        except OSError:
            if f: Path(f.name).unlink(missing_ok=True)      # one every ten minutes would stay on a full disk
            sys.exit(f"Cannot write the state file {self.path}, so the hourly limit could not be kept")
    def used(self,kind=None):
        self.asked = [x for x in self.asked if time.time()-x[0]<HOUR]
        return sum(kind is None or k==kind for _,k in self.asked)
    def spent(self): return self.used()-self.used("list")      # on rules and checks
@contextlib.contextmanager
def alone(path):
    """Two runs at once would each count for themselves. The lock goes when the program ends, however it ends."""
    try: f = open(str(path)+".lock","a+b")
    except OSError: sys.exit(f"Cannot write next to the state file {path}, so the hourly limit could not be kept")
    with f:
        try:
            if os.name=="nt": import msvcrt; msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            else: import fcntl; fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError: sys.exit("Another run of this reader is not done yet")
        yield

class GitHub:
    def __init__(self,base,memory,projects):
        self.base,self.memory,self.end = base.rstrip("/"),memory,time.monotonic()+TOGETHER
        self.refused = 0; self.room = MOST-LISTS*projects        # what is left for rules and checks
    def may(self,kind="more"):
        return self.memory.used()<MOST and (kind=="list" or self.memory.spent()<self.room) and time.time()>=self.memory.away and time.monotonic()<self.end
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
            if time.time()<self.memory.away: raise Trouble("limit")
            raise Trouble("not-public" if e.code in (301,302,307,308,404,451) else "unreachable" if e.code>=500 else "broken")
        except (OSError,http.client.HTTPException): raise Trouble("unreachable")
        try: return json.loads(raw)
        except (ValueError,RecursionError): raise Trouble("broken")
    def pace(self,headers,code=200):
        """Stay away until GitHub's hour is over once it says that nothing is left."""
        number = lambda name:int(v) if re.fullmatch("[0-9]{1,12}",v := headers.get(name) or "") else None
        left,reset,later,now = number("X-RateLimit-Remaining"),number("X-RateLimit-Reset"),number("Retry-After"),time.time()
        # A plain 403 may concern this one project, so it does not keep the others waiting. A third one in a run does.
        self.refused += code==403
        if code==429 or left==0 or code==403 and (later is not None or self.refused>2):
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
        if type(number) is not int or number<1 or not re.fullmatch("[0-9a-f]{40}|[0-9a-f]{64}",sha) or made.tzinfo is None or type(x["draft"]) is not bool or not isinstance(x["base"]["ref"],str): raise ValueError
        # A deleted account has no user. A name that GitHub would not give anyone must not look like the owner's once it is tidied.
        who = (x["user"] or {"login":""})["login"]; author = line(who,100)+("" if re.fullmatch(r"([A-Za-z0-9-]+(\[bot\])?)?",who) else " (odd name)")
        out.append(dict(number=number,title=line(x["title"],300),branch=line(x["head"]["ref"],300),author=author,
            draft=x["draft"],created_at=made.isoformat(),commit=sha,task=task(x["body"]),base=x["base"]["ref"],private=x["base"]["repo"]["private"] is not False))
    return out
OTHER = dict(workflows="Required workflows",code_scanning="Code scanning",code_quality="Code quality",required_deployments="Required deployments")
def required(github,repo,base):
    """The checks GitHub wants before a merge into this branch: name and app. An app of -1 is a rule this program cannot follow."""
    where = urllib.parse.quote(base,safe=""); names = set()
    for r in github.get(f"/repos/{repo}/rules/branches/{where}?per_page=100"):
        if r["type"]=="required_status_checks": names |= {(k["context"],k.get("integration_id")) for k in r["parameters"]["required_status_checks"]}
        elif r["type"] in OTHER: names.add((OTHER[r["type"]],-1))
    # The older kind of protection is told by the branch itself. GitHub wants both kinds.
    branch = github.get(f"/repos/{repo}/branches/{where}")
    if type(branch["protected"]) is not bool: raise ValueError
    if branch["protected"]:
        old = branch["protection"]["required_status_checks"]
        if old["enforcement_level"]!="off":
            some = {(k["context"],k.get("app_id")) for k in old.get("checks") or []}
            names |= some|{(k,None) for k in old["contexts"] if k not in {n for n,_ in some}}
    if any(not isinstance(n,str) or not (app is None or type(app) is int) for n,app in names) or len(names)>REQUIRED: raise ValueError
    return [list(x) for x in sorted(names,key=lambda x:(x[0],x[1] or 0))]
RESULT = dict(success="passed",failure="failed",timed_out="failed",startup_failure="failed",cancelled="stopped",stale="stopped",action_required="stopped",skipped="skipped",neutral="skipped")
WORST = ("failed","stopped","unknown","running","skipped","passed")
def checks(github,repo,sha,names):
    """Each required check on one commit. GitHub leaves out runs that were replaced, so of several with one name the worst counts."""
    runs,page,seen = {},1,0
    while any(app!=-1 for _,app in names):
        found = github.get(f"/repos/{repo}/commits/{sha}/check-runs?per_page=100&page={page}")
        for r in found["check_runs"]:
            if r["head_sha"]!=sha: raise ValueError
            state = RESULT.get(r["conclusion"],"unknown") if r["status"]=="completed" else "running" if r["status"] in ("queued","in_progress","waiting","requested","pending") else "unknown"
            for app in {(r["app"] or {}).get("id"),None}: runs.setdefault((r["name"],app),set()).add(state)
        seen += len(found["check_runs"])
        if page*100>=found["total_count"]:
            if seen<found["total_count"]: raise ValueError      # a part of the answer is missing
            break
        if page==3: raise ValueError      # some would be missed, so nothing is claimed
        page += 1
    return [dict(name=line(name,200),state="unknown" if app==-1 else next((w for w in WORST if w in runs.get((name,app),())),"missing")) for name,app in names]

ODD = KeyError,TypeError,ValueError,AttributeError
def read_checks(github,lists):
    """Fill in the checks for every list, as far as the hour allows. The owner's new commits go first. The rest takes turns, longest
    untried first, and at most one hour's share of it in a run. Of those turns every fifth goes to other people's changes."""
    memory,now,start = github.memory,time.time(),github.memory.spent()
    share,failed,turns = max(3,github.room//ROUNDS),{},([],[],[])
    everything = [(repo,x) for repo,xs in lists.items() for x in xs]
    known = lambda repo,x:memory.changes.get(f"{repo} {x['number']}") or {}
    # A change that is no longer open is forgotten, and so is what an older commit or another base had.
    still = {f"{repo} {x['number']}":(x["commit"],x["base"]) for repo,x in everything}
    memory.changes = {k:v for k,v in memory.changes.items() if k in still or k.split(" ")[0] not in lists}
    for k,at in still.items():
        if (old := memory.changes.get(k)) and (old["commit"],old["base"])!=at: memory.changes[k] = dict(commit=at[0],base=at[1],tried=old["tried"],new=True)
    for repo,x in everything:
        mine,old = x["author"].lower()==repo.split("/")[0].lower(),known(repo,x)
        turns[2 if not mine else 0 if not old or old.get("new") else 1].append((repo,x))
    for some in turns: some.sort(key=lambda p:known(*p).get("tried",0))
    first,own,others = turns; order = [(p,True) for p in first]
    while own or others: order += [(p,False) for p in own[:4]+others[:1]]; own,others = own[4:],others[1:]

    def rules(repo,x):
        """The names, read again when they are due. None when they are not known well enough."""
        key = f"{repo} {x['base']}"; old = memory.rules.get(key)
        if old and now-old["at"]<RULES: return old["names"]
        if key not in failed:
            try: memory.rules[key] = dict(at=time.time(),names=required(github,repo,x["base"])); return memory.rules[key]["names"]
            except Trouble as e: failed[key] = str(e)
            except ODD: failed[key] = "odd"; memory.rules.pop(key,None)
        if failed[key] in ("budget","limit"): x["left_out"] = True
        old = memory.rules.get(key); return old["names"] if old and now-old["at"]<RULES_MOST else None
    def due(repo,x):
        old,rule = known(repo,x),memory.rules.get(f"{repo} {x['base']}")
        if not rule or now-rule["at"]>=RULES: return True
        if not rule["names"]: return False
        return old.get("names")!=rule["names"] or now-old["at"]>=(PASSED if all(k["state"]=="passed" for k in old["checks"]) else 0)
    for (repo,x),new in order:
        x["left_out"] = False
        if not due(repo,x): continue
        if not github.may() or not new and memory.spent()-start>=share: x["left_out"] = True; continue
        one = memory.changes[f"{repo} {x['number']}"] = dict(known(repo,x),commit=x["commit"],base=x["base"],tried=time.time())
        one.pop("new",None); names = rules(repo,x)
        if not names or not due(repo,x): continue
        try: one.update(at=time.time(),names=names,checks=checks(github,repo,x["commit"],names))
        except Trouble as e: x["left_out"] = str(e) in ("budget","limit")
        except ODD:      # it answered, but not in a way that says anything
            for k in ("at","names","checks"): one.pop(k,None)
    for repo,x in everything:
        old,rule = known(repo,x),memory.rules.get(f"{repo} {x['base']}")
        if not rule or now-rule["at"]>=RULES_MOST: continue      # without the rules no result means anything
        if not rule["names"]: x["checks"],x["checked_at"],x["left_out"] = [],stamp(rule["at"]),False
        elif old.get("names")==rule["names"]: x["checks"],x["checked_at"] = old["checks"],stamp(old["at"])
    memory.rules = {k:v for k,v in memory.rules.items() if now-v["at"]<RULES_MOST}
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

ATLAS = "colejalexander-rgb/atlas-public"     # whose main Atlas's lines are counted on (LOC-01)
def count_lines(folder,source=f"https://github.com/{ATLAS}.git"):
    """Fetch main into a bare copy and count it. What arrives is only read by Git, never checked out or run."""
    folder = Path(folder); mirror = folder/"atlas.git"
    # No stored or asked-for credential: GitHub shows this what it shows anyone.
    env = dict(os.environ,GIT_TERMINAL_PROMPT="0",GCM_INTERACTIVE="never")
    def git(*args):
        return subprocess.run(["git",*args],check=True,env=env,timeout=120,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                              creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)).stdout.decode().strip()
    # A run that was cut off leaves locks that stop every later one, and half a download. Only one run is in here at a time.
    for left in [*mirror.glob("**/*.lock"),*mirror.glob("objects/**/tmp_*")]:
        with contextlib.suppress(OSError): os.chmod(left,0o600); left.unlink()
    git("init","--quiet","--bare",str(mirror))     # Every time: it also mends a copy that was only half made.
    git("--git-dir",str(mirror),"-c","credential.helper=","-c","core.askPass=","-c","http.followRedirects=false",
        # A line that stalls ends by itself, with the helper programs that Git starts.
        "-c","http.lowSpeedLimit=1000","-c","http.lowSpeedTime=60","fetch","--quiet","--no-tags",source,"+refs/heads/main:refs/heads/main")
    # The same main, counted by the same rules, gives the same numbers, so they are kept.
    rules = Path(loc.__file__).read_bytes()+(loc.SEED.read_bytes() if loc.SEED.exists() else b"")
    key = git("--git-dir",str(mirror),"rev-parse","refs/heads/main")+hashlib.sha256(rules).hexdigest()
    kept = folder/"lines.json"
    with contextlib.suppress(OSError,ValueError,LookupError,TypeError):
        old = json.loads(kept.read_text(encoding="utf-8"))
        if old["key"]==key: return dict(old["data"],read=int(time.time()))
    before,loc.GIT = loc.GIT,["git","-c","log.showSignature=false","--git-dir",str(mirror)]
    try: data = loc.count("refs/heads/main")
    finally: loc.GIT = before
    with contextlib.suppress(OSError): kept.write_text(json.dumps(dict(key=key,data=data)),encoding="utf-8")
    return data
def follow(a,token):
    """Send Atlas the count. Says what happened, and never stops the reading of pull requests."""
    try:
        data = count_lines(Path(a.state).parent)
        reporter.send(a.base,token,data,"/v1/usage/code")
    except reporter.Refused as e: return f"lines not taken: {e}"
    except SystemExit as e: return f"lines not sent: {e}"
    except Exception as e: return f"lines not counted: {type(e).__name__}"
    return f"lines at {data['revision']}"

def address(text,what):
    parts = urllib.parse.urlsplit(text)
    # It ends up in a systemd command line, so no spaces, quotes or substitutions.
    if not re.fullmatch(r"[A-Za-z0-9_.:/\[\]-]{1,200}",text) or parts.scheme!="https" and not (parts.scheme=="http" and parts.hostname in ("127.0.0.1","localhost")):
        sys.exit(f"{what} address must use https, or be this machine")
    return text
KEEP = 300      # lines, about two days
def note(path,said):
    """One line on how a run ended. A scheduled run on Windows has no other place to say it."""
    try:
        old = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
        path.write_text("\n".join([*old[1-KEEP:],f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC {line(said,500)}"])+"\n",encoding="utf-8")
    except (OSError,ValueError): pass      # it must never stop a reading
def main(argv=None):
    a = options(argv)
    try: said = work(a)
    except SystemExit as e:
        if a.log and e.code: note(Path(a.log),f"Failed: {e.code}")
        raise
    except Exception as e:
        if a.log: note(Path(a.log),f"Failed: {type(e).__name__}")
        raise
    if a.log: note(Path(a.log),said)
def options(argv):
    windows,home = dns_reporter.WINDOWS,Path.home()/"AtlasReader"
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--base",default="http://127.0.0.1:8876",help="Atlas's address")
    p.add_argument("--token-file",default=str(home/"token") if windows else "/etc/atlas-changes/token")
    p.add_argument("--state",default=str(home/"state.json") if windows else "/var/lib/atlas-changes/state.json",help="where to remember how often GitHub was asked")
    p.add_argument("--live",action="store_true",help="ask GitHub. Without it this only names the projects it would ask about")
    p.add_argument("--print",action="store_true",help="with --live: show what GitHub said without sending it to Atlas")
    p.add_argument("--log",default=str(home/"log.txt") if windows else None,help="a file for one line about each run. Set by itself on Windows")
    p.add_argument("--units",metavar="FOLDER",help="write the systemd schedule files, without installing them")
    p.add_argument("--github",default="https://api.github.com",help=argparse.SUPPRESS)
    return p.parse_args(argv)
def work(a):
    """One run. Gives the line for the log."""
    address(a.base,"Atlas's"); address(a.github,"GitHub's")
    if a.units:
        folder = Path(a.units); folder.mkdir(parents=True,exist_ok=True)
        (folder/"atlas-changes.service").write_text(SERVICE.format(tool=Path(__file__).resolve(),options=f"--base {a.base}"+(" --live" if a.live else "")))
        (folder/"atlas-changes.timer").write_text(TIMER)
        print(f"Wrote 2 files to {folder}. Nothing is scheduled yet"); return "Wrote the schedule files"
    token = dns_reporter.secret(a.token_file,"token")
    repos = projects(a.base,token)
    if not repos: print("No projects are listed in Atlas"); return "No projects are listed in Atlas"
    if not a.live: print("Nothing was asked. With --live this asks GitHub about: "+", ".join(repos)); return "Nothing was asked"
    counted = ""
    with alone(a.state):
        found = list(readings(GitHub(a.github,Memory(a.state),len(repos)),repos))
        failed,away = [],False
        for body in found:
            body["simulated"] = False
            if a.print: print(json.dumps(body,indent=1)); continue
            try: reporter.send(a.base,token,body,"/v1/changes/report")
            except reporter.Refused as e: failed.append(f"{body['repo']}: {e}")
            except SystemExit as e: failed.append(str(e)); away = True; break      # Atlas is away, so the rest would fail too
        # After the pull requests, so that a slow fetch never holds them back.
        if not (a.print or away) and ATLAS.lower() in (r.lower() for r in repos): counted = "; "+follow(a,token)
    if failed: sys.exit("\n".join(failed)+counted)
    return ("Shown only: " if a.print else "Told Atlas: ")+", ".join(f"{b['repo']} "+(b["trouble"] if "trouble" in b else f"{len(b['changes'])} open") for b in found)+counted

if __name__=="__main__": main()
