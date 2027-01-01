"""Run one scripted worker in its own Git worktree and report its diff, test and log to Atlas.

The commands come from whoever starts this program, never from Atlas. It only works on a repository
marked disposable (git config atlas.disposable true) that has no remotes. With --box the work and its test run in
a throwaway container (box.py). The test runs on a fresh copy of the recorded commit, never where the work was done. Without --box both run as you, and a worktree is no sandbox, so give it only work you trust.
With --gate a provider's program in that container also gets a gateway to its provider and nowhere else (gate.py). Its test gets none.
"""
import argparse, contextlib, ctypes, json, os, posixpath, re, secrets, shutil, signal, subprocess, sys, tempfile, threading, time, urllib.error
from pathlib import Path
import proof, screen
from box import NOTES, Bad, Box, quiet
import gate
from deliver import steering
from providers import PROVIDERS, Off, asked, plain as as_prompt, program
from settings import setting
from worker import post

FOLDER,OLD_FOLDER = "atlas-work-","relay-work-"   # the older name, from when Atlas's portal was called Relay
LIMIT = 48_000   # characters of diff or log sent to Atlas
BOTH = "\nThe ticket's tests, exit "      # what stands between the outputs of two tests
WISH = "Question for an advisor:"      # the same as advisors.MARK
NAMES = 12_000   # characters of a change that is cut that go to the names of its files
WHOLE = 4<<20    # characters of a change that are searched for secrets. That length takes 2 to 7 seconds here, so there is room for a slower computer
SEARCH = 20      # and the seconds that may take
LOUD = 32<<20    # bytes a program may print before it is ended, so that it cannot fill the disk

LINKED = "The protected path {} goes through a link, so protecting it means nothing. Name the files themselves"

class Ended(Exception): pass
class Refused(Ended): """Git would not do something."""

def git(repo,*args,check=True,env={}):
    # No hooks and no prompts, whatever the repository's own configuration says.
    for tries in (4,3,2,1):
        r = subprocess.run(["git","-C",str(repo),"-c","core.hooksPath=/dev/null","-c","core.fsmonitor=false","-c","core.autocrlf=false","-c","user.name=Atlas worker",
            "-c","user.email=worker@example.invalid",*args],capture_output=True,env={**clean("/nonexistent"),"GIT_TERMINAL_PROMPT":"0",**env})
        said = r.stderr.decode(errors="replace")
        # Git reads every worktree's files, and stops if another worker is half way through adding or removing one. It is over in a moment.
        if not (r.returncode and tries>1 and args[0]=="worktree" and "/commondir" in said): break
        time.sleep(.1)
    if check and r.returncode: raise Refused(f"git {args[0]} failed: {said.strip()[:200]}")
    return r.stdout.decode(errors="replace")      # as it is: Python would make a new line of a lone carriage return, and hide what follows it
RULES = "* "+" ".join("!"+a for a in "text crlf eol ident filter working-tree-encoding diff merge whitespace conflict-marker-size".split())+"\n"
@contextlib.contextmanager
def plain(repo,folder=None):
    """Git for the record of a job. It has the repository's contents and none of its settings, because a job can change those.
    An info/attributes comes before every .gitattributes, so nothing in a commit can say how its files are read or shown."""
    with tempfile.TemporaryDirectory(prefix="atlas-git-",dir=folder) as d:
        own = dict(GIT_CONFIG_NOSYSTEM="1",GIT_ATTR_NOSYSTEM="1")
        git(d,"init","-q","--bare","--template=","--object-format="+git(repo,"rev-parse","--show-object-format").strip(),env=own)
        (Path(d)/"info").mkdir(exist_ok=True); (Path(d)/"info"/"attributes").write_text(RULES)
        own.update(GIT_DIR=d,GIT_NO_REPLACE_OBJECTS="1",GIT_OBJECT_DIRECTORY=str((Path(repo)/git(repo,"rev-parse","--git-path","objects").rstrip("\n")).resolve()))
        yield lambda *args,tree=None: git(tree or d,*args,env={**own,**({"GIT_WORK_TREE":str(tree)} if tree else {})})
def lay_out(g,commit,tree):
    """Write the files of a commit byte for byte. g is from plain()."""
    g("read-tree",commit); g("checkout-index","-a","-f",tree=tree)
def clean(home,**extra):
    return {**{k:os.environ[k] for k in ("PATH","LANG","LD_LIBRARY_PATH") if k in os.environ},"HOME":str(home),"PYTHONDONTWRITEBYTECODE":"1",**extra}
def usable(repo):
    if "true" not in [git(repo,"config","--get",k,check=False).strip() for k in ("atlas.disposable","relay.disposable")]:
        raise Ended("This repository is not marked disposable. See isolated.py")
    if git(repo,"remote").strip(): raise Ended("This repository has a remote. Use a disposable copy without one")
def birth(pid):
    """When a process started, or None if it is gone or only waiting to be collected. A reused number has another start."""
    try: fields = Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()
    except OSError: return None
    return None if fields[0]=="Z" else fields[19]
def inside(path):
    """A protected path as Git writes it. One that could never match would protect nothing."""
    p = posixpath.normpath(path)
    if not path or p.startswith(("/","../")) or p=="..": raise Ended("A protected path must be inside the repository")
    return p
def linked(tree,protect):
    """The first protected path that a link leads to or away from, or None. Behind a link other files count, and a job may change those."""
    tree = Path(tree).resolve()
    def safe(link):      # where it points, and where that ends, as another link can stand in between
        said = Path(os.readlink(link)).parts
        if ".." in said[next((n for n,x in enumerate(said) if x!=".."),0):]: return False      # back out of a folder that may itself be a link
        return all(any(p==at or p in at.parents for p in (tree/x for x in protect)) for at in (Path(os.path.normpath(link.parent/os.readlink(link))),Path(os.path.realpath(link))))
    for name in protect:
        at = tree/name
        if any(p.is_symlink() for p in (at,*at.parents) if p!=tree and tree in p.parents): return name
        for folder,dirs,files in os.walk(at):
            if any((p := Path(folder)/x).is_symlink() and not safe(p) for x in dirs+files): return name
def alive(folder):
    """Whether the worker that marked this folder still runs, or None if no mark can be read. A job can write marks too, so one that lives is enough."""
    said = []
    for mark in Path(folder).glob("worker*"):
        if mark.is_symlink() or not mark.is_file(): continue      # reading a named pipe would wait for ever
        try: pid,began = mark.read_text().split(); said.append(birth(pid)==began)
        except (OSError,ValueError): pass
    return any(said) if said else None
def half_made(repo):
    """Remove worktrees whose worker was killed while Git was still making them. One such leftover can make Git refuse every later job."""
    gone,shared = [],Path(repo)/git(repo,"rev-parse","--git-common-dir").strip()
    for entry in sorted(shared.glob("worktrees/*")):
        try:
            if not (entry/"locked").read_text().startswith("initializing"): continue      # Git's own word until it is done
            tree = Path((entry/"gitdir").read_text().strip()).parent
        except (OSError,ValueError): continue
        if tree.name!="tree" or not tree.parent.name.startswith((FOLDER,OLD_FOLDER)) or alive(tree.parent) is not False: continue
        shutil.rmtree(entry,ignore_errors=True); shutil.rmtree(tree.parent,ignore_errors=True); gone.append(tree.parent.name)
    return gone
def tidy(repo):
    """Remove worktrees whose worker was killed. Only ones this program made and marked, never a live one or your own."""
    gone = []
    if birth(os.getpid()) is None: return gone   # no /proc here, so nothing can be shown to be dead
    gone += half_made(repo)
    for block in git(repo,"worktree","list","--porcelain").split("\n\n"):
        found = dict(line.partition(" ")[::2] for line in block.splitlines())
        tree = Path(found.get("worktree",""))
        if not found.get("branch","").startswith(("refs/heads/atlas/","refs/heads/relay/")) or tree.name!="tree" or not tree.parent.name.startswith((FOLDER,OLD_FOLDER)): continue
        lives = alive(tree.parent)
        if tree.exists() if lives is None else lives: continue   # alive, or not certain
        git(repo,"worktree","remove","--force",str(tree),check=False); git(repo,"worktree","prune",check=False)
        shutil.rmtree(tree.parent,ignore_errors=True); gone.append(found["branch"].removeprefix("refs/heads/"))
    return gone
def clash(a,b):
    """Whether two places a job writes to are the same, or one is inside the other. None is nowhere. Windows does not tell upper from lower case."""
    if not a or not b: return False
    a,b = a.lower()+"/",b.lower()+"/"
    return a.startswith(b) or b.startswith(a)
DESIGN = "docs/ai/designs/{}.md"      # the one file that a design job writes, by its own ID (LINE-02)
EARLIER = "process/designs/{}.md"     # where it lay until 31 December 2026. A job that was given before then keeps to it
def designs(id): return DESIGN.format(id),EARLIER.format(id)
def design(job):
    """That file, if this job is one that writes a design, or None."""
    return next((at for at in designs(job["id"]) if job.get("output")==at),None)
TESTS = "atlas/test_{}.py"      # the one file of a job that writes a ticket's tests before the work (LINE-03)
def tests_at(id): return TESTS.format(re.sub("[^a-z0-9]","_",id.lower().removesuffix("-tests"))) if id.endswith("-tests") else None
def first(job):
    """That file, if this job is one that writes a ticket's tests, or None."""
    at = tests_at(job["id"]); return at if at and job.get("output")==at else None
CUT = "\n... middle removed ...\n"
def alone(change,at):
    """Whether a stored change is whole and does nothing but add this one plain file. One that was there before may hold what accepted work rests on."""
    top = change.split("\n@@ ",1)[0].split("\n"); return CUT not in change and [x for x in change.split("\n") if x.startswith("diff --git ")]==[f"diff --git a/{at} b/{at}"] and top[-1]==f"+++ b/{at}" and "new file mode 100644" in top
def beside(path,protected):
    """Whether Python would load this in place of a protected file: a folder, a link or a compiled part of the same name."""
    stem = protected.removesuffix(".py"); return stem!=protected and (path==stem or path.startswith(stem+"/") or path.startswith(stem+".") and path.endswith(proof.LOADED) and path!=protected)
def called(rule):
    """A rule for the names of files, with * for any part of a name, as a pattern."""
    return re.compile(".*".join(map(re.escape,rule.split("*"))),re.I)
OF_TESTS = re.compile(r"^(test|smoke)|[_.-](test|spec)[_.]",re.I)      # a rule for the names of tests, which a job may well add to
def reserved(path,rules):
    """Whether a new file has a name that a rule keeps from jobs (projects_here.py). A new test is welcome."""
    name = path.rsplit("/",1)[-1]; fits = [r for r in rules if called(r).fullmatch(name)]
    return bool(fits) and not any(map(OF_TESTS.search,fits))
def shorten(text):
    """The start and the end of a long text. It is cut between two lines if there are any near, so that no half of a key is left that nobody would know."""
    if len(text)<=LIMIT: return text
    first,last = text[:LIMIT//4],text[-LIMIT*3//4:]
    return (first[:first.rfind("\n")] if "\n" in first[-4096:] else first)+CUT+(last[last.find("\n")+1:] if "\n" in last[:4096] else last)
def shorten_before(text): return text if len(text)<=LIMIT else text[:LIMIT//4]+CUT+text[-LIMIT*3//4:]      # how results were cut until 30 December 2026

def names(change):
    """What stands above a change that is cut, so that no file in it goes unnamed or at least uncounted."""
    def name(both): half = len(both)//2; a,b = both[:half],both[half+1:]; return b.replace("b/","",1) if a.replace("a/","",1)==b.replace("b/","",1) else both      # a renamed file has two
    files = list(dict.fromkeys(name(line[11:]) for line in change.split("\n") if line.startswith("diff --git ")))
    def fit(lines):
        room,out = NAMES,[]
        for line in lines:
            if len(line)<room: room -= len(line)+1; out.append(line)
        return out
    shown = fit(f"  {f}" for f in files); shown = shown and fit(screen.cover("\n".join(shown))[0].split("\n"))      # again, because the words for a covered name can be longer than it was
    missing = f"(and {len(files)-len(shown):,} more that are not named here, so this list is not whole)\n" if len(shown)<len(files) else ""
    return f"This change is too long to be kept whole. It touches {len(files):,} files:\n"+"".join(line+"\n" for line in shown)+missing+"\n"
SEARCHER = [sys.executable,"-I","-B",str(Path(__file__).resolve().with_name("screen.py"))]
def searched(change,lease=None):
    """The change without its secrets, and whether it adds one, or None if that took too long. It is a program of its own: a
    change can be made to be slow, and the lease must go on being kept alive and the search must end before it does."""
    me,began,given = os.getpid(),time.monotonic(),change.encode()
    with subprocess.Popen(SEARCHER,env=clean("/nonexistent"),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,preexec_fn=lambda:tied(me)) as p:
        try:
            while True:
                try: said,_ = p.communicate(given,timeout=.1); return json.loads(said) if p.returncode==0 else None
                except subprocess.TimeoutExpired: given = None
                if lease: lease.check()
                spent = time.monotonic()-began
                if spent>SEARCH or lease and spent>1 and lease.left()<2: return None      # so that there is time to say so
        finally: p.kill()
PROVER = [sys.executable,"-I","-B",str(Path(__file__).resolve().with_name("proof.py"))]
def shown_to_run(output,said,lease):
    """What proof.missing says about a test's output. The pattern is the person's own and can be slow, so it gets a program and a limit of its own."""
    me,until,given = os.getpid(),time.monotonic()+min(SEARCH,max(1,lease.left()-2)),json.dumps(dict(output=output[-2*proof.TAIL:],said=said)).encode()
    with subprocess.Popen(PROVER,env=clean("/nonexistent"),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,preexec_fn=lambda:tied(me)) as p:
        try:
            while time.monotonic()<until:
                try: said,_ = p.communicate(given,timeout=.1); return json.loads(said) if p.returncode==0 else "The proof of the test could not be read, so it is no pass"
                except subprocess.TimeoutExpired: given = None
                lease.check()
            return "The pattern of the proof took too long, so it is no pass. Make it simpler"
        finally: p.kill()
LARGE,SLOW = "The change is too large to be searched for passwords and keys, so it cannot pass","The change could not be searched for passwords and keys in time, so it cannot pass"
def kept(change,lease=None):
    """A change as it goes to Atlas, and why it cannot pass, if so. All of it is searched for secrets before anything is cut."""
    found = searched(change,lease) if len(change)<=WHOLE else None      # Atlas itself still searches what it is sent
    left,why = (found[0],screen.LEAKED if found[1] else None) if found else (change,LARGE if len(change)>WHOLE else SLOW)
    return (left if len(left)<=LIMIT else names(change)+shorten(left)),why

class Lease:
    """Keeps the lease alive in the background and notices when Atlas ends it."""
    def __init__(self,base,token,claim,ttl):
        self.began,self.base,self.token,self.ttl,self.claim = time.monotonic(),base,token,ttl,claim
        self.length = claim["expires_epoch"]-claim["started_epoch"]
        self.over,self.done,self.drain = None,threading.Event(),False
        threading.Thread(target=self.beat,daemon=True).start()
    def beat(self):
        while not self.done.wait(max(.3,min(5,self.ttl/6))):
            try:
                said = post(self.base,self.token,"heartbeat",dict(lease_id=self.claim["lease_id"],ttl=self.ttl),2)
                self.length,self.drain = said["expires_epoch"]-self.claim["started_epoch"],self.drain or said["drain"]      # once asked, it may stop even if the mode changes back
            except urllib.error.HTTPError as e:
                if e.code<500: self.over = "Atlas ended this run"; return
            except (OSError,ValueError): pass  # keep working until the lease runs out
    def left(self): return self.length-(time.monotonic()-self.began)
    def check(self):
        if self.over: raise Ended(self.over)
        if self.left()<=0: raise Ended("This run is out of time")

STOPPED_EARLY = 75      # how a program says that it saved its state and stopped because it was asked
class Progress:
    """How a program that can stop early talks to its worker: two files outside its folder.
    ATLAS_STATE holds {"step": 3, "state": "..."}. It is there at the start if an earlier attempt came that far, and the program
    replaces it after each step. The state must hold all it needs to go on: its folder starts empty of earlier work. It may add "released": false
    while something it started still holds memory. ATLAS_DRAIN appears when it should stop. It then ends with exit 75 after its last saved step."""
    def __init__(self,lease,folder,saved):
        self.lease,self.state,self.ask,self.step,self.refused = lease,Path(folder)/"state.json",Path(folder)/"drain",saved["step"] if saved else 0,None
        if saved: self.state.write_text(json.dumps(dict(step=saved["step"],state=saved["state"])),encoding="utf-8")
        self.env = dict(ATLAS_STATE=str(self.state),ATLAS_DRAIN=str(self.ask)); self.free = None
    def look(self,patience=2):
        if self.lease.drain and not self.ask.exists(): self.ask.touch()
        try: said = json.loads(self.state.read_text(encoding="utf-8"))
        except (OSError,ValueError,RecursionError): return
        if not isinstance(said,dict): return
        self.free = said.get("released"); step,state = said.get("step"),said.get("state")
        if type(step) is not int or not isinstance(state,str) or step<=self.step or self.refused and step<=self.refused[0]: return
        # A step that cannot be saved costs only itself. The work goes on, and the log says so.
        try: post(self.lease.base,self.lease.token,"checkpoint",dict(request_id=f"{self.lease.claim['lease_id']}-{step}",lease_id=self.lease.claim["lease_id"],step=step,state=state),patience); self.step = step
        except urllib.error.HTTPError as e:
            if e.code<500: self.refused = step,e.code
        except (OSError,ValueError): pass      # it is tried again at the next look, as the same request, in case only the answer was lost
class Inside(Progress):
    """The same two files, for a program in a sandbox. They are copied in and out, because the sandbox shares no folder."""
    def __init__(self,lease,folder,saved): super().__init__(lease,folder,saved); self.env = dict(ATLAS_STATE=NOTES+"/state.json",ATLAS_DRAIN=NOTES+"/drain"); self.box,self.due,self.asked = None,0,False
    def enter(self,box):
        self.box = box
        if self.state.exists():
            with tempfile.TemporaryDirectory() as d: shutil.copy(self.state,d); box.put(d,NOTES)
    def look(self,patience=None):
        if patience is None and time.monotonic()<self.due: return      # each look costs Docker a little
        if self.lease.drain and not self.asked: self.box.ask(); self.asked = True
        if said := self.box.note("state.json"): self.state.write_bytes(said)
        super().look(2 if patience is None else patience); self.due = time.monotonic()+.5
def gone(group):
    """Whether nothing of this process group is left. What was just killed gets a moment to disappear."""
    for _ in range(20):
        try: os.killpg(group,0)
        except ProcessLookupError: return True
        except PermissionError: pass
        time.sleep(.05)
    return False
LIBC = ctypes.CDLL(None) if sys.platform=="linux" else None
def tied(parent):
    """Runs in the new program before it starts. If its worker is killed outright, Linux ends it too, so that it never works
    beside whoever takes the job over. Helpers that it started itself are not covered."""
    if not LIBC: return
    LIBC.prctl(1,signal.SIGKILL)      # PR_SET_PDEATHSIG
    if os.getppid()!=parent: os._exit(1)      # the worker died before that took hold
def run(cmd,cwd,env,lease,progress=None,told=None):
    """Run a command, but never past the lease. Its whole process group goes with it. told is what it reads on its input."""
    me,loud = os.getpid(),False
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as given:
        given.write((told or "").encode()); given.seek(0)
        p = subprocess.Popen(cmd,cwd=cwd,env=env,stdin=subprocess.DEVNULL if told is None else given,stdout=out,stderr=subprocess.STDOUT,start_new_session=True,preexec_fn=lambda:tied(me))
        try:
            while p.poll() is None:
                lease.check()
                if progress: progress.look()
                if os.fstat(out.fileno()).st_size>LOUD: loud = True; break
                time.sleep(.05)
            if progress: progress.look(max(0,lease.left()))
        finally:
            try: os.killpg(p.pid,signal.SIGKILL)
            except (ProcessLookupError,PermissionError): pass
            p.wait()
        lease.empty = gone(p.pid)
        out.seek(0)
        return p.returncode or int(loud),out.read(LOUD).decode(errors="replace")+("\nEnded, because it printed too much" if loud else "")
def boxed(image,cmd,tree,env,lease,progress=None,take=False,way=None,told=None):
    """Run a command on a copy of the tree in a fresh sandbox. Returns its exit code, its output and why its files could not be taken over.
    way makes a gateway for the time of this one command. What it allowed and refused is added to the output."""
    bad = None
    with (way() if way else contextlib.nullcontext()) as g, Box(image,g) as b:
        b.put(tree,seconds=lease.left())
        if progress: progress.enter(b)
        code,log = run(b.command(cmd,told is not None,**env),tree,quiet(),lease,progress,told)
        if take:
            try: b.take(tree,min(60,lease.left()))
            except Bad as e: bad = str(e)
            if b.left_out: log += "\nLeft in the sandbox: "+", ".join(b.left_out)
    if g: log += "\n"+g.summary()
    lease.empty = b.gone and (g.gone if g else True)
    return code,log,bad

def without(text,secrets):
    """The text with every one of these secrets taken out. A gateway's sign-in never comes near a job, and this is in case it does."""
    for secret in secrets: text = text.replace(secret,"[removed]")
    return text
def ending(what,wish):
    """How the attempt ended and the agent's question. Both can hold words of the agent, and Atlas would refuse the whole result for one that looks like a secret."""
    if screen.hidden(what): what = "It failed. The reason is left out: it looked like it holds a password, token or key"
    if not wish: return what[:400]
    both = what[:199]+"\n"+wish[:200]
    return what[:400] if screen.hidden(wish) or screen.hidden(both) else both
class Unfit(Exception): pass
DIFF = "diff","--full-index","--no-color","--no-ext-diff","--no-textconv"
def shown(repo,base,commit):
    """A change as Atlas stores it. The full names of the contents stand for what text cannot show, such as a picture."""
    with plain(repo) as g: return g(*DIFF,"--ignore-submodules=none",base,commit)
def shown_before(repo,base,commit):
    """How a change was shown until 31 December 2026: by the rules in the commit itself, which could leave lines out."""
    return git(repo,*DIFF,base,commit,env=dict(GIT_ATTR_SOURCE=commit)).replace("\r\n","\n").replace("\r","\n")
def says(change): return [line.rstrip("\r") for line in change.split("\n") if line.startswith(("+","-"))]
def accepted(tree,i,lease=None):
    """Only Git's own copy of a result is exact. The text in Atlas is what was read and accepted, so the two have to agree."""
    def is_stored(change):
        if any(screen.same(cut(change),i["diff"]) for cut in (shorten,shorten_before)): return True      # kept whole, or cut as until 31 December 2026
        text,why = kept(change,lease)
        if why==SLOW: raise Unfit(f"The change of {i['task']} could not be compared in time")
        return not why and screen.same(text,i["diff"])
    if is_stored(change := shown(tree,i["base"],i["commit"])): return
    if not is_stored(before := shown_before(tree,i["base"],i["commit"])): raise Unfit(f"The stored change of {i['task']} is not what was accepted")
    if says(before)!=says(change): raise Unfit(f"The stored change of {i['task']} does not show all it did, so that job has to be done again")
def there(tree,commit): return git(tree,"rev-parse","-q","--verify",commit+"^{commit}",check=False).strip()==commit
def merged(tree,inputs):
    """Inputs that the repository already holds, by a merge of their own commit or of something made from them."""
    made,done = {i["task"]:i["made_from"] for i in inputs},set()
    todo = [i["task"] for i in inputs if i["diff"] is not None and there(tree,i["commit"]) and not git(tree,"rev-list","-1",i["commit"],"^HEAD").strip()]
    while todo:
        if (t := todo.pop()) not in done: done.add(t); todo += made.get(t,[])
    return done
def left_out(given,done=()):
    """The first lines of the log: which inputs the worker did not get from here, and why."""
    if not given["workflow"]: return ""
    absent,had = [i["task"] for i in given["inputs"] if i["diff"] is None],[i["task"] for i in given["inputs"] if i["diff"] is not None and i["task"] in done]
    return (f"Not put in, as Atlas has no stored change: {', '.join(absent)}\n" if absent else "")+(f"Not put in, as the repository has merged it before: {', '.join(had)}\n" if had else "")
def build_on(tree,given,folder,lease=None,first=False):
    """Put the accepted results of the same workflow into the worktree first, and return the commit that holds them.
    The worker's own change is then measured from there, so it never claims somebody else's work."""
    if not given["workflow"]: return None
    done,head = merged(tree,given["inputs"]),git(tree,"rev-parse","HEAD").strip(); stem = str(given.get("task")).removesuffix("-tests")
    files = {stem+"-design":("design",designs(stem+"-design")),**({stem+"-tests":("tests",(tests_at(stem+"-tests"),))} if first else {})}      # what this job cannot do without. first: a ticket's tests are among it
    with plain(tree,folder) as g:
        g("read-tree",head)
        for i in given["inputs"]:
            if i["diff"] is None and i["task"] in files and not any(git(tree,"cat-file","-t",f"{head}:{at}",check=False).strip()=="blob" for at in files[i["task"]][1]): raise Unfit(f"The {files[i['task']][0]} {i['task']} was recorded by hand, so there is no file to build from")
            if i["diff"] is None: continue      # recorded by hand, so there is only its acceptance. work() says so in the log
            if known := there(tree,i["base"]) and there(tree,i["commit"]): accepted(tree,i,lease)
            if i["task"] in done: continue      # left_out() names it
            if not known: raise Unfit(f"The change of {i['task']} is not in this repository, so it cannot be handed on")
            patch = Path(folder)/"input.diff"
            g("diff","--binary","--no-ext-diff","--no-textconv","--ignore-submodules=none",f"--output={patch}",i["base"],i["commit"])
            try: g("apply","--cached","--3way",str(patch))
            except Refused: raise Unfit(f"The change of {i['task']} does not fit with the others") from None
        made = g("commit-tree",g("write-tree").strip(),"-p",head,"-m","Atlas inputs "+", ".join(f"{i['task']} attempt {i['attempt']}" for i in given["inputs"])).strip()
    git(tree,"reset","-q","--hard",made)
    return made
def record(repo,tree,base,branch,said,folder):
    """Commit what a job left in its folder. Returns the commit, the names of the changed files and a new folder that holds the commit and nothing else.
    It starts from the base with an index of its own, so no mark, setting or commit of the job can hide a change."""
    with plain(repo,folder) as g:
        g("read-tree",base); g("add","-A",tree=tree); whole = g("write-tree").strip()
        changed = g("diff","--name-only","--no-renames","--ignore-submodules=none","-z",base,whole).split("\0")[:-1]
        commit = g("commit-tree",whole,"-p",base,"-m",said).strip() if changed else base
        git(repo,"update-ref","refs/heads/"+branch,commit)
        fresh = Path(tempfile.mkdtemp(prefix="test-",dir=folder)); (fresh/"tree").mkdir(); (fresh/"home").mkdir()
        lay_out(g,commit,fresh/"tree")
    return commit,changed,fresh
def astray(repo,folder,commit,changed,only):
    """Why a change is not the one plain file that the job may write, or None. By what Git recorded, where a renamed file has two names and a link or a program is no plain file."""
    what = "design" if only.endswith(".md") else "test file"
    if other := [f for f in changed if f!=only]: return f"The worker changed more than its {what} {only}: "+", ".join(other)[:200]
    with plain(repo,folder) as g:
        if g("ls-tree",commit,"--",only)[:6]!="100644": return f"The worker left no plain file as its {what} {only}"
        if not g("cat-file","blob",f"{commit}:{only}").strip(): return f"The {what} {only} is empty"
def again(repo,commit,folder):
    """One more new folder with nothing but the commit, as the first test may have changed the files of its own."""
    fresh = Path(tempfile.mkdtemp(prefix="test-",dir=folder)); (fresh/"tree").mkdir(); (fresh/"home").mkdir()
    with plain(repo,folder) as g: lay_out(g,commit,fresh/"tree")
    return fresh
def set_aside(folder,fresh):
    """Move all that the job could have left beside the test's folder, so that no link in the commit leads there. It is not emptied: a job can make that fail.
    The worker's own mark goes too, as a job can write in it. The new one comes first, so that alive() can always tell."""
    mark = Path(folder)/("worker-"+secrets.token_hex(16)); mark.write_text(f"{os.getpid()} {birth(os.getpid())}")
    for left in list(Path(folder).iterdir()):
        if left not in (fresh,mark): left.rename(left.with_name("left-"+secrets.token_hex(16)))
def branch_of(task,attempt):
    """Where a try's commit stays. Git allows no name with a dot in front or two in a row, and Atlas allows such an ID."""
    return f"atlas/{re.sub(r'^[.]|(?<=[.])[.]','%2E',task)}-{attempt}"
def work(a,token,repo,lease,folder):
    tree,attempt = Path(folder)/"tree",lease.claim["attempt"]
    (Path(folder)/"worker").write_text(f"{os.getpid()} {birth(os.getpid())}")
    base = git(repo,"rev-parse","HEAD").strip()
    branch = branch_of(a.task,attempt); git(repo,"worktree","add","-q","-B",branch,str(tree),base)
    try:
        try: given = post(a.base,token,f"leases/{lease.claim['lease_id']}/inputs",None,max(0,lease.left()))
        except urllib.error.HTTPError as e: raise Ended("Atlas ended this run" if e.code<500 else f"Atlas is in trouble: {e.code}") from None
        absent = left_out(given,merged(tree,given["inputs"]) if given["workflow"] else ())
        base = build_on(tree,given,folder,lease,bool(a.also)) or base
        with plain(repo,folder) as g: lay_out(g,base,tree)      # the files go in as they will be recorded, or converted line endings would look like the worker's change
        if name := linked(tree,a.protect): raise Unfit(LINKED.format(name[:200]))
        home = Path(folder)/"home"; home.mkdir()
        env = dict(ATLAS_ATTEMPT=str(attempt)) if a.box else clean(home,ATLAS_ATTEMPT=str(attempt)); bad = None
        progress = (Inside if a.box else Progress)(lease,folder,given["checkpoint"]) if a.can_yield else None
        held = {**env,**progress.env} if progress else env
        if a.box: code,log,bad = boxed(a.box,a.work,tree,held,lease,progress,take=True,way=a.way,told=a.told); absent = "Ran in a sandbox"+(" with a gateway to its provider" if a.way else "")+"\n"+absent
        else: code,log = run(a.work,tree,held,lease,progress,a.told)
        # Its programs are gone, and it did not say itself that something is still held.
        freed = dict(released="yes" if lease.empty and (not progress or progress.free is not False) else "no")
        if progress and progress.refused: absent += f"Atlas refused to save step {progress.refused[0]} ({progress.refused[1]}), so a later run starts from step {progress.step}\n"
        if progress and code==STOPPED_EARLY and lease.drain: return dict(outcome="yielded",evidence=f"Stopped when asked, after step {progress.step}",**freed)
        seen = a.provider and PROVIDERS[a.provider].read(code,log)
        if seen and seen.state in ("quota","billing"):
            return dict(outcome="paused",evidence=seen.detail,pause=dict(reason=seen.state,detail=seen.detail,resets_at=seen.resets_at),**freed)
        if bad: return dict(outcome="failed",evidence=bad[:400],**freed)
        try: commit,changed,fresh = record(repo,tree,base,branch,f"Atlas {a.task} attempt {attempt}",folder); diff = shown(repo,base,commit)
        # Without a recorded failure the job would be tried for ever. Git's own words name files, and Atlas would refuse a name that looks like a secret.
        except Refused: return dict(outcome="failed",evidence="The work left files that Git does not take",**freed)
        set_aside(folder,fresh)
        stray = astray(repo,folder,commit,changed,a.only) if a.only and changed else None
        guarded = [f for f in changed if f!=a.only and any(p in (".",f) or f.startswith(p+"/") or beside(f,p) for p in a.protect)]
        # From Git and not from the folder, as a test runs there and may change it.
        with plain(repo,folder) as g: added = [f for f in g("diff","--name-only","--no-renames","--diff-filter=A","--ignore-submodules=none","-z",base,commit).split("\0") if f]
        steered = [f for f in changed if f!=a.only and steering(f)]
        kept_names = [f for f in added if f!=a.only and reserved(f,a.named)]
        # The test runs even after a bad start, so the log shows what state the work was in. It never sees a file that is not in the commit.
        env = {**env,"PYTHONUNBUFFERED":"1"}      # or what a test printed could stand after its ending
        def test(cmd,fresh):
            said = boxed(a.box,cmd,fresh/"tree",env,lease)[:2] if a.box else run(cmd,fresh/"tree",{**env,"HOME":str(fresh/"home")},lease)
            if not lease.empty: freed["released"] = "no"
            return said
        tested,text = test(a.test,fresh); also,more = test(a.also["test"],again(repo,commit,folder)) if a.also else (0,"")      # both run whatever the first one says, so the next try learns all of it
        # A line by which the agent asks an advisor. Atlas looks for it in what is kept of the attempt (advisors.py).
        wish = next((x.strip() for x in (without(PROVIDERS[a.provider].said(log).replace(token,"[removed]"),a.secrets) if a.provider else "").split("\n") if x.strip().startswith(WISH)),None)
        problem = (seen.detail if seen and seen.state!="ok" else f"The worker stopped with exit {code}" if code else "The worker made no change" if not changed else stray if stray else
                   "The worker changed a protected file: "+guarded[0][:200] if guarded else
                   "The worker changed a file that steers an assistant or an editor: "+steered[0][:200] if steered else "The worker added a file whose name is kept from jobs: "+kept_names[0][:200] if kept_names else f"The test failed with exit {tested}" if tested and not a.fails else f"The ticket's tests failed with exit {also}" if also else None)
        done = f"The test passed. {len(changed)} files changed"
        if a.fails and not problem: problem,done = proof.failing(text) if tested else ("The tests pass already, before the work is done, so they do not show what is missing",None)
        if not problem and a.proof is not None:
            with plain(repo,folder) as g:
                before,after = ({f:about[:6] for about,_,f in (x.partition("\t") for x in g("ls-tree","-r","-z",at).split("\0")) if f} for at in (base,commit))
            problem = proof.refused(added,{f for f in added if after.get(f)=="120000"},{f.removesuffix("/__init__.py") for f in before if f in after and f.endswith("/__init__.py")}) or (None if a.fails else shown_to_run(text,a.proof,lease)) or (shown_to_run(more,a.also["proof"],lease) if a.also else None)
        diff,unfit = kept(without(diff.replace(token,"[removed]"),a.secrets),lease); problem = problem or unfit
        if a.also: more = f"{BOTH}{also}\n{more}"
        log = absent+f"$ worker, exit {code}\n{log}\n$ test, exit {tested}\n{text}{more}".replace(token,"[removed]")
        log = without(log,a.secrets)
        return dict(outcome="failed" if problem else "passed",evidence=ending(problem or done,wish),
            **({"usage":dict(model=seen.model,fresh_tokens=seen.fresh_tokens,cached_tokens=seen.cached_tokens,output_tokens=seen.output_tokens,effort=a.effort)} if seen else {}),
            **freed,result=dict(base=base,commit=commit,diff=diff,log=shorten(log),command=json.dumps(a.test)[:400],exit_code=tested or also))
    except (Unfit,Bad) as e: return dict(outcome="failed",evidence=str(e)[:400])
    finally: git(repo,"worktree","remove","--force",str(tree),check=False)

def sign_in(box,cmd,way=None):
    """Run one short command, in the sandbox if there is one, and with its gateway if it gets one."""
    if box:
        with (way() if way else contextlib.nullcontext()) as g, Box(box,g) as b: return subprocess.run(b.command(cmd),env=quiet(),stdin=subprocess.DEVNULL,capture_output=True,text=True,errors="replace",timeout=20)
    with tempfile.TemporaryDirectory() as home: return subprocess.run(cmd,cwd=home,env=clean(home),capture_output=True,text=True,timeout=20)
def named(text):
    """What an option names, as JSON. Nothing is not a value: an option that is given says something, and one left out says it by being left out."""
    value = json.loads(text)
    if value is None: raise argparse.ArgumentTypeError("null names nothing. Leave the option out instead")
    return value
def main():
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("task"); p.add_argument("revision",type=int)
    p.add_argument("--base",default="http://127.0.0.1:8876")
    p.add_argument("--repo",required=True)
    kind = p.add_mutually_exclusive_group(required=True)
    kind.add_argument("--work",type=json.loads,help='the worker command as a JSON list')
    kind.add_argument("--provider",choices=sorted(PROVIDERS),help="use a provider adapter. With --fake a made-up program runs. Without it the provider's own, which only Claude has and only behind a gateway")
    p.add_argument("--agent",help="whose job this is. Atlas then checks that agent's switch and provider")
    p.add_argument("--version",type=int,help="which version of that agent. Atlas refuses any but the one that applies now")
    p.add_argument("--prompt",default="Finish the task",help="what the agent is told, or - to read it on standard input")
    p.add_argument("--effort",choices=["low","medium","high"],help="left out, the provider decides and Atlas shows unknown")
    p.add_argument("--model",help="the model that the version names. The gateway then lets no other one through")
    p.add_argument("--brief",help="the mark of the project, test and details that the prompt was made from. Atlas refuses another one")
    p.add_argument("--box",metavar="IMAGE",help="run the work and its test in this sandbox image. See box.Dockerfile")
    p.add_argument("--gate",metavar="IMAGE",help="give the provider's program a gateway to its provider from this image. See gate.Dockerfile. Needs --box and --provider")
    p.add_argument("--stand-in",type=named,help="the pretend provider that the gateway leads to, as JSON with network, proxy and authority. Without it the gateway leads to the provider itself, for the provider's own program alone")
    p.add_argument("--fake",type=named,help="the fake provider command as a JSON list. Without it the provider's own program runs, which needs --box and --gate")
    p.add_argument("--test",type=json.loads,required=True,help='the test command as a JSON list')
    p.add_argument("--proof",type=named,help='what the test must print to count, as JSON: {} for unittest or pytest, or says and least. See proof.py. A real AI needs it')
    p.add_argument("--fails",action="store_true",help="the job writes tests before the work is done, so its test has to run to the end and fail by a failed check. unittest only")
    p.add_argument("--also",type=named,help='a second test that has to pass, as JSON with test, a command as a list, and proof')
    p.add_argument("--protect",action="append",default=[],help="a path the worker may not change, such as the tests. Repeatable")
    p.add_argument("--named",action="append",default=[],metavar="RULE",help="a rule for names, with * for any part, that no new file may fit, tests aside. Repeatable")
    p.add_argument("--only",metavar="PATH",help="the one file the job may write, such as a design. It is allowed even inside a protected folder, and any other change fails")
    p.add_argument("--ttl",type=int,default=30)
    p.add_argument("--can-yield",action="store_true",help="the program saves its state and stops when asked. See Progress")
    a = p.parse_args()
    token = setting("WORKER_TOKEN")
    if not token: p.error("Set ATLAS_WORKER_TOKEN privately")
    try:
        a.protect,a.only = [inside(p) for p in a.protect],inside(a.only) if a.only else None
        a.way,a.secrets,a.told = None,[],None
        if a.prompt=="-": a.prompt = sys.stdin.buffer.read().decode("utf-8")
        models = asked(a.provider,a.model) if a.provider and a.model else None      # also refuses a model that is not this provider's
        if a.gate:
            if not (a.box and a.provider): raise Off("A gateway is for a provider's program in a sandbox, so it needs --box and --provider")
            signed,pretend = gate.key(a.provider),gate.stand_in(a.stand_in) if a.stand_in is not None else None      # one that is named but empty is refused, never taken for none
            if a.fake is not None and pretend is None: raise Off("A gateway that leads to the provider itself is for the provider's own program. A made-up program gets a stand-in")
            a.way,a.secrets = (lambda:gate.Gate(a.gate,gate.ROUTES.get(a.provider),signed,pretend,models)),[signed]
        real = bool(a.provider) and a.fake is None and a.stand_in is None or None      # a stand-in answers a rehearsal, whichever program asks
        if a.also is not None: proof.asked(a.also["proof"])
        if a.proof is not None: proof.asked(a.proof)
        elif real: raise Off("A real AI's result needs the proof that its test ran. Give --proof")
        usable(a.repo)
        tidy(a.repo)
        if a.provider:
            chosen,stand_in = PROVIDERS[a.provider],program(a.provider,a.fake,gated=bool(a.way))      # with no --fake: the provider's own program, which needs the gateway
            a.told = as_prompt(a.prompt)      # it goes in on the program's input: arguments show in the list of running programs
            a.work = [*stand_in,*chosen.command(None,a.effort,model=a.model)[1:]]
            r = sign_in(a.box,[*stand_in,*chosen.sign_in[1:]],a.way)      # also so that nothing is claimed without a working gateway
            if not chosen.included(r.returncode,r.stdout+r.stderr,gated=bool(a.way)):
                detail = f"{a.provider} is not signed in with a subscription"
                post(a.base,token,"pause",dict(reason="billing",detail=detail),area="providers/"+a.provider)
                raise Ended(detail)
        elif a.box: sign_in(a.box,["true"])      # so that nothing is claimed without a working sandbox
        lease = Lease(a.base,token,post(a.base,token,"claim",dict(task_id=a.task,revision=a.revision,adapter=a.provider or "isolated",ttl=a.ttl,**({"agent":a.agent} if a.agent else {}),**{k:v for k,v in (("version",a.version),("model",a.model),("brief",a.brief),("real",real)) if v},can_yield=a.can_yield)),a.ttl)
        try:
            with tempfile.TemporaryDirectory(prefix=FOLDER) as folder: report = work(a,token,a.repo,lease,folder)
            print(json.dumps(post(a.base,token,"finish",dict(lease_id=lease.claim["lease_id"],**report),max(0,lease.left()))))
        finally: lease.done.set()
    except (Ended,Off,proof.Wrong) as e: sys.exit(str(e))
    except urllib.error.HTTPError as e: sys.exit(f"Atlas refused: {e.code} {e.read(300).decode(errors='replace')}")
    except (OSError,subprocess.SubprocessError) as e: sys.exit(f"Could not run: {e}")

if __name__=="__main__": main()
