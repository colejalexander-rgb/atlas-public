"""Keep the installed Atlas on the newest main, once the owner allows it. UPDATE-01. Standard library, Git and Docker only.

  python install/updater.py --backup D:\\AtlasBackup --print    say how things stand, change nothing and tell Atlas nothing
  python install/updater.py --backup D:\\AtlasBackup            one turn. HOST.md section 13 has the task that runs it every minute

One turn asks Atlas whether an update may start, and now and then looks at main. It installs only a commit that GitHub's own
checks passed, after a backup and a trial on a copy, and puts the old version and its database back if the new one does not work.
It has no GitHub key and merges nothing. It never opens or changes atlas/.env. Beside the token file it keeps state.json,
log.txt and, while Atlas is being replaced, under-way.json.
"""
import argparse, contextlib, hashlib, http.client, json, os, re, sqlite3, subprocess, sys, tempfile, time, urllib.error, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT/"linux"))
import desktop_backup, dns_reporter, reporter
from changes_reader import alone, note

LOOK = 10*60            # how often main is looked at. GitHub answers 60 questions an hour, and the pull request reader asks up to 50
BETWEEN = 3600          # between two updates that nobody asked for, and before a failed one is tried again by itself
FRESH = 30*60           # after this long the old database is not put back by itself: too much was recorded since
LOCKED = 5*60           # a lock of Git older than this belongs to no running Git
TRIES = 10              # at putting old data back, before it is left to a person
JOBS = ("portable","docker","browser")
WORKFLOW = ".github/workflows/verify.yml"
GITHUB = "https://api.github.com"
# What runs on the computer itself, outside the container: all of install/ and linux/, and these. test_updater.py fails when a
# program there uses a file that is not here. Also what decides the content of an image, and how GitHub checks a version.
PROGRAMS = re.compile(r"tools/loc\.py|atlas/(acceptance|advisors|agents|agents_home|agents_signin|agents-start|asking|box|checker|gate|gate_relay|gatekeeper|deliver|deliveries|isolated|loop|projects_here|proof|providers|reading|recovery|sample_work|screen|settings|shapes|trial|ways|worker)\.py|atlas/[^/]*Dockerfile|(.+/)?[^/]*\.dockerignore|\.github/(workflows|actions)/.+|atlas/(box-claude|gate)/.+",re.I)
ASIDE = re.compile(r"(.+/)?([^/]+\.md|test_[^/]+\.py)")      # in install/ and linux/: nothing runs these but a person
# The trial gets these as they are installed, because a start may clear rows by them. Without passkeys it ends every saved sign-in.
# No key and no switch for a timed job: a trial must hold no secret and look for no work.
NEEDED = ("ATLAS_PASSKEYS","ATLAS_TS_HOST","ATLAS_PRACTICE")
# The one file of settings that may not arrive by itself: it would replace the owner's own, with the owner token in it.
SETTINGS = re.compile(r"(atlas/)?\.env",re.I)
# Compose settings arrive by themselves unless they reach further than before: only these of the service atlas may differ.
# Any other difference could mount a drive, open a port or start a container that rewrites what runs on the computer.
HARMLESS = {"environment","labels","healthcheck","mem_limit","memswap_limit","cpus","pids_limit","restart","stop_grace_period","depends_on"}
def wider(old,new):
    """The names of what differs between two worked-out Compose settings and needs a yes. No value, as some are secrets."""
    out = [key for key in sorted({*old,*new}-{"services"}) if old.get(key)!=new.get(key)]
    before,after = old.get("services",{}),new.get("services",{})
    for name in sorted({*before,*after}):
        a,b = before.get(name),after.get(name)
        if a is None or b is None: out.append("service "+name)
        else: out += [f"{name}.{key}" for key in sorted({*a,*b}) if a.get(key)!=b.get(key) and not (name=="atlas" and key in HARMLESS)]
    return out
def program(path):
    """Whether this waits like a program: it runs on the computer, decides an image or the checks, or Python would load it in place
    of what does, as anything in atlas/ or tools/ with the name of one of these programs or of a module of Python's own.
    Windows does not tell big letters from small ones."""
    path = path.casefold(); top,_,rest = path.partition("/"); name = rest.split("/")[0].split(".")[0]
    if top in ("install","linux"): return not ASIDE.fullmatch(path)
    if top not in ("atlas","tools") or path.endswith(".md"): return bool(PROGRAMS.fullmatch(path))
    return bool(PROGRAMS.fullmatch(path) or PROGRAMS.fullmatch(f"{top}/{name}.py")) or "__pycache__" in path or name in NAMES
# Names that Python 3.12 tries to load and does not list among its own.
UNLISTED = ("_winreg","_wmi","apport_python_hook","distutils","java","org","sitecustomize","usercustomize","vms_lib","win32evtlog","win32evtlogutil")
NAMES = {n.casefold() for n in ("loc",*UNLISTED,*sys.stdlib_module_names,*(p.stem for f in ("install","linux") for p in (ROOT/f).glob("*.py") if not p.name.startswith("test_")))}

# Both run on the volume while Atlas is stopped, in the image that ran before. The word they get names this one update.
# Each can be run again after being cut off, and neither ever replaces or removes what a failed version wrote.
FREEZE = """
import atexit,glob,json,os,sqlite3,sys
from settings import database
new='/state/before-update.new'; keep='/state/before-update-'+sys.argv[1]+'.db'
atexit.register(lambda:os.path.exists(new) and os.remove(new))      # half a copy would keep a full disk full, for the old version too
if os.path.exists(new): os.remove(new)
a=sqlite3.connect(database()); b=sqlite3.connect(new); a.backup(b)
assert b.execute('PRAGMA integrity_check').fetchone()==('ok',),'damaged'
names=[n for n, in b.execute("SELECT name FROM sqlite_master WHERE type='table'")]
counts={n:b.execute('SELECT count(*) FROM "'+n.replace('"','""')+'"').fetchone()[0] for n in names}
b.close(); a.close()
with open(new,'rb+') as f: os.fsync(f.fileno())
os.replace(new,keep)
for old in sorted((p for p in glob.glob('/state/before-update-*.db') if p!=keep),key=os.path.getmtime)[:-4]: os.remove(old)
print(json.dumps(counts))
"""
THAW = """
import atexit,filecmp,os,shutil,sqlite3,sys
from settings import database
live,new,keep=database(),'/state/restoring.db','/state/before-update-'+sys.argv[1]+'.db'
atexit.register(lambda:os.path.exists(new) and os.remove(new))
if not filecmp.cmp(live,keep,shallow=False) or any(os.path.exists(live+e) for e in ('-journal','-wal')):
    with open(keep,'rb') as a, open(new,'wb') as b: shutil.copyfileobj(a,b); b.flush(); os.fsync(b.fileno())
    c=sqlite3.connect(live)
    try: c.execute('PRAGMA journal_mode=DELETE').fetchone(); c.execute('SELECT count(*) FROM sqlite_master').fetchone()
    except sqlite3.Error: pass
    finally: c.close()
    n=1
    while os.path.exists(failed:='/state/failed-update-'+sys.argv[1]+'-'+str(n)+'.db'): n+=1
    os.link(live,failed)
    for end in ('-journal','-wal','-shm'):
        if os.path.exists(live+end): os.replace(live+end,failed+end)
    os.replace(new,live)
"""

# The updater reads Compose settings from the checkout alone, so that what it compares is what it starts. With these, Compose
# loads nothing from Git or a registry.
LOCAL = dict(COMPOSE_EXPERIMENTAL_GIT_REMOTE="false",COMPOSE_EXPERIMENTAL_OCI_REMOTE="false",GIT_ALLOW_PROTOCOL="none")
def outside(config):
    """Whether worked-out Compose settings build from anywhere but the checkout, which Atlas.config writes as a dot."""
    for service in config.get("services",{}).values():
        build = service.get("build") or {}
        for found in (build.get("context","."),*(build.get("additional_contexts") or {}).values()):
            if not str(found).startswith((".","service:","target:")): return True
    return False

REFUSED = "remote resource is disabled"      # what Compose says when LOCAL keeps it from loading something
def digest(config): return hashlib.sha256(json.dumps(config,sort_keys=True).encode()).hexdigest()
class Outside(Exception):
    """The new Compose settings bring in something from outside the checkout."""
class Failed(Exception):
    """A step did not work. args: the word Atlas knows, and the detail for the log on this computer."""

def now(): return time.time()
def iso(t): return datetime.fromtimestamp(t,timezone.utc).isoformat()
def command(args,wait=300,**kw):
    done = subprocess.run(args,stdin=kw.pop("stdin",subprocess.DEVNULL),stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=wait,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),**kw)
    if done.returncode: raise RuntimeError(f"{Path(args[0]).stem} {args[1]}: "+done.stderr.decode(errors="replace").strip()[-300:])
    return done.stdout.decode(errors="replace").strip()
def docker(*args,given=(),**kw):
    # A build starts other programs of Docker, which a scheduled task may not have on its path.
    exe = desktop_backup.docker(); return command([exe,*args],env={**os.environ,**dict(given),"PATH":str(Path(exe).parent)+os.pathsep+os.environ.get("PATH","")},**kw)

class Code:
    """The checkout that Atlas is built from."""
    def __init__(self,root): self.root = Path(root)
    def git(self,*args,**kw): return command(["git","-C",str(self.root),*args],env={**os.environ,"GIT_TERMINAL_PROMPT":"0"},**kw)
    def head(self): return self.git("rev-parse","HEAD")
    def newest(self): return self.git("rev-parse","refs/remotes/origin/main")
    def fetch(self): self.git("fetch","--quiet","--no-tags","origin","+refs/heads/main:refs/remotes/origin/main")
    def project(self):
        found = re.fullmatch(r"https://github\.com/([A-Za-z0-9-]{1,39}/[A-Za-z0-9._-]{1,100}?)(\.git)?/?",self.git("remote","get-url","origin"))
        if not found: raise RuntimeError("origin is not a project at github.com")
        return found[1]
    def loose(self): return [x for x in self.git("ls-files","-z","--others","--exclude-standard").split("\0") if x]
    def restore(self,old,new,loose):
        """Back to the old commit after a turn that was cut short, maybe while Git wrote files. The files were clean when that
        turn began. What differs now goes into Git's stash, so that nothing of anybody's is lost, and a file that Git did not
        know before is left alone. Gives whether something was put there."""
        stash = ["-c","user.name=Atlas","-c","user.email=atlas@localhost","stash","push","--quiet"]
        half = sorted((set(self.loose())-set(loose))&set(self.files(old,new))); changed = self.changed(); head = self.head()
        if not half and not changed and head==old: return False
        if not self.unlock(): raise RuntimeError("Git is busy in this folder")
        if changed: self.git(*stash)
        if half: self.git(*stash,"--include-untracked","--",*half)
        if head!=old: self.git("reset","--quiet","--keep",old)
        return bool(half or changed)
    def unlock(self):
        """Takes away the lock of a Git that is gone, as after a power cut. It would stop every later update. Gives whether the folder is free."""
        lock = self.root/".git/index.lock"
        if lock.exists() and now()-lock.stat().st_mtime>=LOCKED: lock.unlink()
        return not lock.exists()
    def changed(self): return bool(self.git("status","--porcelain","--untracked-files=no"))
    def earlier(self,a,b): return self.git("merge-base",a,b)==a
    def files(self,a,b): return [x for x in self.git("diff","-z","--name-only","--no-renames",a,b).split("\0") if x]
    def behind(self,a,b): return int(self.git("rev-list","--count","--first-parent",f"{a}..{b}"))
    def news(self,a,b):
        """What each merge says it does. GitHub puts the title of the pull request under its own line."""
        out = []
        for one in self.git("log","-20","--first-parent","--format=%B%x00",f"{a}..{b}").split("\0"):
            lines = [x.strip() for x in one.strip().splitlines() if x.strip()]
            if lines: out.append((lines[1] if len(lines)>1 and lines[0].startswith("Merge pull request") else lines[0])[:300])
        return out
def needed(config):
    found = config["services"]["atlas"].get("environment") or {}
    return {name:found[name] for name in NEEDED if found.get(name)}
def holds(files): return [name for name,of in (("settings",lambda f:SETTINGS.fullmatch(f)),("programs",program)) if any(map(of,files))]

def ask(path):
    """One question to GitHub. No key, no proxy settings and no redirects."""
    opener = urllib.request.build_opener(reporter.Stay,urllib.request.ProxyHandler({}))
    request = urllib.request.Request(GITHUB+path,headers={"User-Agent":"atlas-updater","Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28"})
    with opener.open(request,timeout=15) as r: return json.loads(r.read(8<<20))
def checked(project,sha):
    """passed, failed, running or unknown, for the check workflow's own run on this very commit of main."""
    found = [r for r in ask(f"/repos/{project}/actions/runs?head_sha={sha}&event=push&branch=main&per_page=50")["workflow_runs"]
        if (r["head_sha"],r["event"],r["head_branch"],r["path"].split("@")[0])==(sha,"push","main",WORKFLOW)]
    if not found: return "unknown"
    run = max(found,key=lambda r:r["run_number"])
    if run["status"]!="completed": return "running"
    if run["conclusion"]!="success": return "failed"
    jobs = ask(f"/repos/{project}/actions/runs/{int(run['id'])}/jobs?filter=latest&per_page=100")["jobs"]
    said = {name:[(j["status"],j["conclusion"]) for j in jobs if j["name"]==name and j["head_sha"]==sha] for name in JOBS}
    return "passed" if all(v==[("completed","success")] for v in said.values()) else "failed"

class Atlas:
    """The installed containers and the volume."""
    def __init__(self,code,project,base):
        self.code,self.project,self.base = code,project,base.rstrip("/")
        self.image,self.volume = project+"-atlas",project+"_state"
    def compose(self,*args,**kw): return docker("compose","-p",self.project,*args,cwd=self.code.root/"atlas",given=LOCAL,**kw)
    def tag(self,name): return f"{self.image}:{name}"
    def ident(self,name): return docker("image","inspect","--format","{{.Id}}",self.tag(name))
    def label(self,name):
        with contextlib.suppress(RuntimeError): return docker("image","inspect","--format",'{{index .Config.Labels "atlas.commit"}}',self.tag(name))
    def config(self,root,files=(),flags=(),**given):
        """The Compose settings of the checkout at root, as Docker works them out with this computer's settings file."""
        env = self.code.root/"atlas/.env"
        said = docker("compose","-p",self.project,*(("--env-file",str(env)) if env.exists() else ()),*(x for f in files for x in ("-f",f)),"--profile","*","config",*flags,"--format","json",cwd=Path(root)/"atlas",given={**LOCAL,**given})
        # The copy lies elsewhere, which is no difference.
        return json.loads(said.replace(json.dumps(str(root))[1:-1],"."))
    def build(self,sha):
        """From a copy of the checkout, so that nothing on this computer changes before the new version has proved itself.
        Gives what of its Compose settings needs a yes, and the settings for the trial."""
        with tempfile.TemporaryDirectory(prefix="atlas-next-") as d:
            copy = Code(d); copy.git("init","--quiet"); copy.git("fetch","--quiet","--no-tags",str(self.code.root),"refs/remotes/origin/main"); copy.git("checkout","--quiet","--detach",sha)
            # On every update, as one file can bring in another. They must read with the owner's settings before anything stops.
            # Docker's words can quote .env, so they are not kept.
            try: old,new = self.config(self.code.root),self.config(os.path.realpath(d))
            except (RuntimeError,ValueError) as e:
                if REFUSED in str(e): raise Outside() from None
                raise RuntimeError("The new Compose settings do not fit the settings file of this computer") from None
            if outside(new): raise Outside()
            self.others(os.path.realpath(d))
            found,self.read = (wider(old,new),needed(new)),digest(new)
            docker("build","--quiet","--label","atlas.commit="+sha,"-f",str(Path(d)/"atlas/Dockerfile"),"-t",self.tag("next"),d,wait=1800)
            return found
    def others(self,root):
        """Every Compose file of the new version, also one that this computer does not use yet and may be told to later."""
        for f in sorted(Path(root).rglob("*compose*.y*ml")):
            name = os.path.relpath(f,Path(root)/"atlas")
            # Atlas's further files build on its first one.
            files = ("compose.yaml",name) if f.parent.name=="atlas" and f.name!="compose.yaml" else (name,)
            for flags in ((),("--no-interpolate",)):      # the second reads a file that needs a setting this computer does not have
                try: found = self.config(root,files,flags,ATLAS_OTHER_TOKEN="x")
                except (RuntimeError,ValueError) as e:
                    if REFUSED in str(e): raise Outside() from None
                    continue
                if outside(found): raise Outside()
                break
    def same(self,read):
        """Whether the checkout, now that it holds the new version, reads as the settings that were compared."""
        return digest(self.config(os.path.realpath(self.code.root)))==read
    def settings(self):
        """Those of NEEDED that are set, worked out by Docker as for the start itself."""
        return needed(json.loads(self.compose("config","--format","json")))
    def trial(self,copy,given):
        # By name only, so that no list of running programs shows the address.
        with open(copy,"rb") as f: return json.loads(docker("run","--rm","-i","--network","none","--memory","512m",*(x for name in given for x in ("-e",name)),self.tag("next"),"python","trial.py","start",stdin=f,given=given,wait=desktop_backup.DATA_WAIT).splitlines()[-1])
    def volume_run(self,script,name): return docker("run","--rm","--network","none","-v",self.volume+":/state",self.tag("before"),"python","-c",script,name,wait=desktop_backup.DATA_WAIT)
    def up(self): self.compose("up","-d","--wait","--wait-timeout","240","--no-build",wait=400)
    def look(self): return json.loads(self.compose("exec","-T","atlas","python","trial.py","look",wait=desktop_backup.DATA_WAIT).splitlines()[-1])
    def page(self,path):
        opener = urllib.request.build_opener(reporter.Stay,urllib.request.ProxyHandler({}))
        try:
            with opener.open(self.base+path,timeout=10) as r: return r.status
        except urllib.error.HTTPError as e: e.close(); return e.code
    def answers(self,tries=6):
        for left in range(tries,0,-1):      # Docker's own door to the container can open a little later
            with contextlib.suppress(OSError,http.client.HTTPException):
                if [self.page(p) for p in ("/v1/health","/","/v1/overview")]==[200,200,401]: return True
            if left>1: time.sleep(5)
        return False
    def runs(self,image):
        """Whether this very image runs and answers."""
        with contextlib.suppress(RuntimeError,OSError,subprocess.SubprocessError):
            return docker("inspect","--format","{{.Image}}",self.compose("ps","-q","atlas"))==image and self.answers(1)
        return False
    def works(self,sha,before):
        """Why the version that runs now is not good, or None."""
        if docker("inspect","--format",'{{index .Config.Labels "atlas.commit"}}',self.compose("ps","-q","atlas"))!=sha: return "another version runs"
        if not self.answers(): return "it does not answer as it should"
        found = self.look()
        if not found["whole"]: return "the database is not whole"
        lost = [t for t in found["apps"] if 2*found["counts"].get(t,0)<before.get(t,0)]
        return "records are gone: "+", ".join(lost) if lost else None

class State:
    """What has to outlast one turn. Anything unreadable is looked up again."""
    def __init__(self,folder):
        self.folder,self.data = Path(folder),{}
        with contextlib.suppress(OSError,ValueError):
            found = json.loads((self.folder/"state.json").read_text(encoding="utf-8"))
            if isinstance(found,dict): self.data = found
    def get(self,name,default=None): return self.data.get(name,default)
    def put(self,**more): self.data.update(more); write(self.folder/"state.json",self.data)
    @property
    def journal(self): return self.folder/"under-way.json"
def write(path,data):
    new = path.with_suffix(".new")
    with open(new,"w",encoding="utf-8") as f: json.dump(data,f); f.flush(); os.fsync(f.fileno())
    for left in range(5,0,-1):
        try: return os.replace(new,path)
        except PermissionError:      # another program on Windows looks at the file for a moment
            if left==1: raise
            time.sleep(.2)

class Turn:
    def __init__(self,a,code=None):
        self.a = a; self.state = State(Path(a.token_file).parent); self.code = code or Code(a.root); self.atlas = Atlas(self.code,a.project,a.base)
        self.token = None if a.print else dns_reporter.secret(a.token_file,"token")
        self.trouble,self.known = None,(None,None)
    def log(self,said): note(self.state.folder/"log.txt",said)
    # ── What Atlas is told, and what it answers ──
    def report(self,step="idle",answered=None):
        head,new = self.head,self.new; s = self.state
        if self.known[:2]!=(head,new):      # the same for the whole turn, and Git is slow to start on Windows
            c = self.code; self.known = head,new,*(([],0,[]) if head==new else ([] if self.trouble=="line" else holds(c.files(head,new)),c.behind(head,new),c.news(head,new)))
        holding,behind,news = self.known[2:]
        found = [*holding,*(["data"] if new in s.get("data",[]) else []),*(["settings"] if new in s.get("wide",[]) else [])]
        holding = [h for h in ("data","settings","programs") if h in found]
        self.holding = holding; last,changed = s.get("last"),s.get("changed")
        # Named only when there is something to name, as an older Atlas refuses what it does not know.
        if last and changed and changed["commit"]==last["commit"]: last = dict(last,changed=changed["tables"])
        return dict(observed_at=iso(now()),installed=head,newest=new,behind=behind,news=news,checks=self.checks,
            holds=holding,step=step,trouble=self.trouble,last=last,answered=answered)
    def tell(self,*args):
        body = self.report(*args)
        opener = urllib.request.build_opener(reporter.Stay,urllib.request.ProxyHandler({}))
        request = urllib.request.Request(self.a.base.rstrip("/")+"/v1/updates/report",data=json.dumps(body).encode(),headers={"Authorization":"Bearer "+self.token,"Content-Type":"application/json"})
        try:
            with opener.open(request,timeout=15) as r: said = json.loads(r.read(1<<20))
            pull = said["pull"]
            if pull is not None: pull = dict(asked=float(pull["asked"]),commit=pull["commit"],accept=list(pull["accept"]))
            return dict(pull=pull,free=said["free"] is True,may=said["may"] is True)
        except urllib.error.HTTPError as e: e.close(); raise Failed("computer",f"Atlas refused the report: {e.code}"+(". Make the updater a new sign-in, as in HOST.md section 13" if e.code==401 else ""))
        except (OSError,http.client.HTTPException,ValueError,KeyError,TypeError): raise Failed("computer","Atlas does not answer")
    # ── Looking at main ──
    def see(self):
        self.head = self.code.head(); self.trouble = None
        try: self.new = self.code.newest()
        except RuntimeError: self.new = self.head
        if self.code.changed(): self.trouble = "changed"
        elif self.head!=self.new and not self.code.earlier(self.head,self.new): self.trouble = "line"
        self.checks = "passed" if self.new==self.head else (self.state.get("checks") or {}).get(self.new,"unknown")
        if self.state.get("other"): self.trouble = self.trouble or "image"
        if self.state.get("lost"): self.trouble = self.trouble or "github"
    def look(self):
        """Fetch main, and ask GitHub how its checks went. Written down first, so that a turn that is cut short still counts."""
        # An image that this program made says its commit. Another than the checkout's means that a step by hand was left out.
        runs = self.atlas.label("latest"); self.state.put(looked=now(),lost=False,other=bool(runs) and runs!=self.head)
        try:
            self.code.fetch(); new = self.code.newest()
            if new!=self.head and (self.state.get("checks") or {}).get(new)!="passed": self.state.put(checks={new:checked(self.code.project(),new)})
        except (RuntimeError,OSError,http.client.HTTPException,ValueError,KeyError,TypeError,AttributeError,subprocess.SubprocessError) as e:
            self.state.put(lost=True); self.log(f"Main could not be looked at: {type(e).__name__} {str(e)[:200]}")
        self.see()
    # ── One turn ──
    def run(self):
        clear = not self.state.journal.exists() or self.mend()
        if clear is None: return
        if clear and (self.state.get("last") or {}).get("outcome")=="stuck": self.state.put(last=None)      # a person settled it and took the journal away
        self.see(); said = self.tell(); press = said["pull"]
        if not clear:      # a person has to look first. Until then nothing is changed
            if press: self.tell("idle",press["asked"])
            return
        since = now()-self.state.get("looked",0)
        if not 0<=since<LOOK or press and press["asked"]!=self.state.get("press"):
            if press: self.state.put(press=press["asked"])      # a new press looks at once, and then waits like any turn
            self.look(); said = self.tell(); press = said["pull"]
        if press and press["asked"]==self.state.get("used"): self.tell("idle",press["asked"]); return      # its turn was cut short, and mend() ended it
        if not press and not said["may"]: return
        answer = lambda:self.tell("idle",press["asked"]) if press else None
        if self.trouble in ("changed","line","image") or self.head==self.new or self.checks=="failed": answer(); return
        if self.checks!="passed": return      # a press waits for the checks until it lapses
        # What waits for a yes needs one that names it. A change to stored data that removes nothing is no such thing.
        accepted = set(press["accept"]) if press and press["commit"]==self.new else set()
        if set(self.holding)-accepted: answer(); return
        if press and not said["free"]: return      # it waits for what runs. A trial on a copy of unfinished work would say little
        if not press:
            failed = self.state.get("failed") or {}
            if failed.get("commit")==self.new and (failed["final"] or now()-failed["at"]<BETWEEN): return
            if 0<=now()-self.state.get("began",0)<BETWEEN: return
        try:
            if not self.ready() and self.prepare()-accepted: return self.tell("idle",press and press["asked"])
            if not desktop_backup.fresh(self.a.backup,.25): self.backup()
            said = self.tell("switching")      # nothing slow may come between this answer and the stop
            if press and (not said["pull"] or said["pull"]["asked"]!=press["asked"]): return self.tell()      # taken back meanwhile
            if not (said["free"] if press else said["may"]): return self.tell()
            if press: self.state.put(used=press["asked"])
            self.switch()
        except (Failed,sqlite3.Error,OSError,ValueError,KeyError,RuntimeError,subprocess.SubprocessError) as e:
            why,detail = e.args if isinstance(e,Failed) else ("computer",f"{type(e).__name__}: {str(e)[:300]}")
            if self.state.journal.exists(): raise      # mend() has the last word on those
            self.finish("failed",self.new,why,detail,final=why=="trial")
        self.see()
        with contextlib.suppress(Failed): self.tell("idle",press and press["asked"])
    def ready(self): return self.state.get("prepared")==self.new and bool(self.state.get("read")) and self.atlas.label("next")==self.new
    def prepare(self):
        """Everything that can go wrong while the old version still runs. Gives what of it needs a yes."""
        self.tell("preparing"); self.log("Preparing "+self.new[:12]); self.backup()
        try: given = self.atlas.settings()      # a fault here says nothing about the new version
        except (RuntimeError,OSError,ValueError,KeyError,TypeError,AttributeError,subprocess.SubprocessError) as e: raise Failed("computer",f"The settings could not be read: {type(e).__name__} {str(e)[-200:]}")
        try: compose = self.atlas.build(self.new)
        except Outside:      # no yes installs this, so "outside" stands among what no press can accept
            self.log("Its Compose settings bring in something from outside the checkout. The updater does not install it. See HOST.md section 13")
            self.state.put(prepared=None,data=[],wide=[self.new]); return {"settings","outside"}
        except (RuntimeError,OSError,subprocess.SubprocessError) as e: raise Failed("build",str(e)[-300:])
        reaches,given = compose or ([],given)      # the trial gets the settings that the start will have
        if reaches: self.log("Its settings reach further: "+", ".join(reaches)[:500])
        try: found = self.atlas.trial(desktop_backup.newest(self.a.backup),given)
        except (RuntimeError,OSError,ValueError,IndexError,subprocess.SubprocessError) as e: raise Failed("trial",str(e)[-300:])
        changes = bool(found["shape"] or found["tables"])
        if changes: self.log("Its start changes the data: "+(", ".join(found["tables"]) or "the shape of a table"))
        # A trial that does not say what it removed is taken to have removed something.
        removes = bool(found.get("removed",changes))
        if removes: self.log("Its start removes stored data: "+(", ".join(found.get("removed") or found["tables"]) or "the shape of a table"))
        self.state.put(prepared=self.new,read=self.atlas.read,data=[self.new] if removes else [],wide=[self.new] if reaches else [],found=dict(commit=self.new,tables=[t for t in found["tables"] if re.fullmatch(r"\w{1,80}",t)][:50]) if changes else None)
        return {*(["data"] if removes else []),*(["settings"] if reaches else [])}
    def backup(self):
        try: desktop_backup.run(self.a.backup)
        except Exception as e: raise Failed("backup",f"{type(e).__name__}: {str(e)[:200]}")
    def switch(self):
        old = self.atlas.ident("latest"); had = None
        with contextlib.suppress(RuntimeError): had = self.atlas.ident("before")
        docker("tag",old,self.atlas.tag("before"))
        # opened: the new version may have written to the database, so going back needs the copy.
        self.note = dict(old=self.head,new=self.new,image=old,at=now(),name=f"{datetime.now(timezone.utc):%Y%m%d-%H%M%S}",stopped=False,opened=False,back=None,tries=0,counts={},loose=self.code.loose()); write(self.state.journal,self.note)
        self.state.put(began=now()); self.log(f"Replacing {self.head[:12]} by {self.new[:12]}")
        try: self.code.unlock(); self.code.git("merge","--quiet","--ff-only",self.new)
        except (RuntimeError,OSError,subprocess.SubprocessError) as e:      # Atlas still runs, so only the files are put right
            self.put_back(); self.state.journal.unlink(); raise Failed("computer",str(e)[-300:])
        try: same = self.atlas.same(self.state.get("read"))
        except (RuntimeError,OSError,ValueError,subprocess.SubprocessError): same = False
        if not same:      # Atlas still runs. The next try prepares anew
            self.put_back(); self.state.journal.unlink(); self.state.put(prepared=None)
            raise Failed("build","The new Compose settings read differently once in place")
        try:
            # Only now, so that tries that change nothing do not use up the marks. A copy left unmarked is no reason to give the version up.
            with contextlib.suppress(OSError,ValueError): desktop_backup.mark(self.a.backup)
            self.keep(stopped=True); self.atlas.compose("stop"); self.keep(counts=json.loads(self.atlas.volume_run(FREEZE,self.note["name"])))
            docker("tag",self.atlas.tag("next"),self.atlas.tag("latest")); self.keep(opened=True); self.atlas.up()
            bad = self.atlas.works(self.new,self.note["counts"])
        except (OSError,ValueError,KeyError,IndexError,RuntimeError,http.client.HTTPException,subprocess.SubprocessError) as e: bad = f"{type(e).__name__}: {str(e)[-300:]}"
        if bad:
            why = "check" if self.note["opened"] else "start"
            # A start and a check may take long on a large database, so the age of the copy is looked at again here.
            if self.note["opened"] and not 0<=now()-self.note["at"]<FRESH:
                self.log("The new version does not work: "+bad); self.keep(back=why)
                return self.stuck("The new version does not work, and it is too late to put the old data back by itself")
            return self.back(why,bad)
        self.done(had)
    def keep(self,**more): self.note.update(more); write(self.state.journal,self.note)
    def done(self,had=None):
        self.finish("updated",self.note["new"]); self.state.journal.unlink()
        if had and had!=self.note["image"]:      # the version before the one before. Docker refuses if anything still uses it
            with contextlib.suppress(RuntimeError): docker("image","rm",had)
    def back(self,why,detail):
        """The old version with the database it had. Anything that fails here is tried again by the next turn."""
        n = self.note; self.keep(tries=n["tries"]+1,tried=now(),back=why)
        if n["tries"]==1 or detail!=n.get("said"): self.keep(said=detail); self.log(f"Going back to {n['old'][:12]}: {detail}")
        # latest names the old version only once its database is back. Whatever starts Atlas in between, by itself or by hand, then
        # starts the version that wrote the database that is there.
        self.put_back(); opened = n["opened"]
        if opened: self.atlas.compose("stop"); self.atlas.volume_run(THAW,n["name"])
        docker("tag",n["image"],self.atlas.tag("latest"))
        if opened: self.keep(opened=False)      # last, so that a turn cut short before it puts the database back again
        if n["stopped"] and (opened or not self.atlas.runs(n["image"])):
            if not opened: self.atlas.compose("stop")
            self.atlas.up()
            if not self.atlas.answers(): raise RuntimeError("The version before does not answer")
        self.finish("went-back",n["new"],why,"The version before runs again",final=True); self.state.journal.unlink()
    def put_back(self):
        n = self.note
        if self.code.restore(n["old"],n["new"],n["loose"]): self.log("Half-written files were put aside. In the folder of the code, git stash list names them")
    def by_hand(self):
        """--go-back: a person decided that the database from before the update counts, however long ago that was."""
        try: self.note = json.loads(self.state.journal.read_text(encoding="utf-8")); self.note["old"]
        except (OSError,ValueError,KeyError,TypeError): sys.exit("No update was cut short, or under-way.json cannot be read")
        self.back(self.note["back"] or "cut-short","asked for by hand")
    def mend(self):
        """An earlier turn was cut short, by a shutdown or because going back failed. Gives whether updates may go on, or None when it is not yet time to try again."""
        try: self.note = json.loads(self.state.journal.read_text(encoding="utf-8")); n = self.note; age = n.get("left") or now()-n["at"]
        except (OSError,ValueError,KeyError,TypeError,AttributeError):
            self.note = dict(new=self.code.head()); return self.stuck("under-way.json cannot be read")
        if n.get("left"): return False
        docker("version")      # when Docker is not up yet this turn ends here and counts for nothing
        if 0<=now()-n.get("tried",0)<60*min(n["tries"],3 if n["opened"] else 30)-30: return None      # longer pauses, so that Atlas is not restarted every minute, yet all TRIES fit within FRESH
        if n["opened"] and not n["back"]:
            good = False
            with contextlib.suppress(OSError,ValueError,KeyError,IndexError,RuntimeError,http.client.HTTPException,subprocess.SubprocessError):
                self.atlas.up(); good = self.atlas.works(n["new"],n["counts"]) is None
            if good: self.log("The update that was cut short works"); self.done(); return True
        # Before the new version ran, going back costs nothing, so that is tried for ever.
        if n["opened"] and n["tries"]>=TRIES: return self.stuck("Going back failed too often")
        if n["opened"] and not 0<=age<FRESH: return self.stuck("The new version does not work, and it is too late to put the old data back by itself")
        self.back(n["back"] or "cut-short","an earlier turn was cut short"); return True
    def stuck(self,detail):
        self.finish("stuck",self.note["new"],"cut-short",detail+". See HOST.md section 13",final=True); self.keep(left=True)
        # Atlas itself carries the news to the page and the phone, so some version should run.
        with contextlib.suppress(OSError,RuntimeError,subprocess.SubprocessError): self.atlas.up()
        return False
    def finish(self,outcome,commit,why=None,detail="",final=False):
        # Beside last and not in it, or an older updater would send it on to an older Atlas.
        found = self.state.get("found")
        changed = found if outcome=="updated" and found and found["commit"]==commit else None
        self.state.put(other=False,changed=changed,last=dict(outcome=outcome,commit=commit,why=why,at=iso(now())),failed=None if outcome=="updated" else dict(commit=commit,at=now(),final=final))
        self.log(f"{outcome} {commit[:12]} {why or ''} {detail}".rstrip())

def options(argv):
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--backup",required=True,help="the folder that desktop_backup.py copies into")
    p.add_argument("--token-file",default=str(Path.home()/"AtlasUpdater"/"token"),help="the updater's own sign-in")
    p.add_argument("--base",default="http://127.0.0.1:8876",help="Atlas's address on this computer")
    p.add_argument("--project",default=desktop_backup.PROJECT,help="the Compose project")
    p.add_argument("--root",default=str(ROOT),help="the checkout that Atlas is built from")
    p.add_argument("--print",action="store_true",help="only say how things stand")
    p.add_argument("--go-back",action="store_true",help="after an update that was cut short: put back the version and the database from before it. HOST.md section 13")
    a = p.parse_args(argv)
    if not re.fullmatch(r"http://(127\.0\.0\.1|localhost)(:\d{1,5})?/?",a.base): p.error("--base must be this computer")
    return a
def main(argv=None):
    a = options(argv); desktop_backup.PROJECT = a.project; folder = Path(a.token_file).parent
    if a.print:
        t = Turn(a); t.see(); print(json.dumps(t.report(),indent=1)); return 0
    folder.mkdir(parents=True,exist_ok=True)
    with alone(folder/"state.json"):
        try: Turn(a).by_hand() if a.go_back else Turn(a).run()
        except (Exception,SystemExit) as e:
            said = str(e.args[-1]) if isinstance(e,Failed) else f"{type(e).__name__}: {str(e)[-300:]}"
            state = State(folder)
            # Every minute the same line would push everything else out of the log.
            if state.get("said")!=said: note(folder/"log.txt","Failed: "+said); state.put(said=said)
            if a.go_back and sys.stdout: print("Failed: "+said)
            return 1
        state = State(folder)
        if state.get("said"): state.put(said=None)
        if a.go_back and sys.stdout: print("The version and the database from before the update are back")
    return 0
if __name__=="__main__": sys.exit(main())
