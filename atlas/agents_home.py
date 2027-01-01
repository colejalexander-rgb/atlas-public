"""Where the loop lives on the owner's computer: the container `agents` (TEAM-03). agents-start.py runs this from Atlas's own image.

  python agents_home.py              keep the loop running, and say what is missing until it can
  python agents_home.py --look       what it said last

It builds the images of the sandbox and the gateway from the files that came with this version, keeps the copy of Atlas's own
project fresh, and starts loop.py for the real Claude. It holds no switch: Claude, each agent and the gauge are switched on in
Atlas, by the owner alone. It never ends because something is missing. The loop itself decides nothing and gives no permission.
"""
import argparse, hashlib, json, os, re, shutil, signal, subprocess, sys, time, urllib.request
from pathlib import Path
import gate, isolated, projects_here
from box import docker
from providers import Off

HERE = Path(__file__).resolve().parent
WORK = Path(os.environ.get("ATLAS_AGENTS_WORK","/work")); BASE = os.environ.get("ATLAS_AGENTS_BASE","http://127.0.0.1:8000")
STATE = Path(os.environ.get("ATLAS_AGENTS_STATE","/tmp"))      # in memory there, as it is written every few seconds
# In this order, as each may stand on the ones before it.
IMAGES = {"atlas-box":"box.Dockerfile","atlas-gate":"gate.Dockerfile","atlas-box-claude":"box-claude.Dockerfile","atlas-box-atlas":"box-atlas.Dockerfile"}
SIGNINS = ("loop","worker","reviewer")
CHECKER = "code-reviewer"
EVERY,LOOK,AGAIN = 3600,10,300      # seconds between two copies of the project, two looks here, and two tries of what failed
OLD = 7*86400                       # an older copy goes after this long, once all it holds is in the newer one
def unit(*names): return ["python3","-B","-m","unittest","discover","-s","atlas","-p",*names]
# What a job for the project Atlas may name, and what no job may change: the tests and what runs them, the rules, and all that keeps an agent in.
ATLAS = {"from":"https://github.com/colejalexander-rgb/atlas-public.git","branch":"main","folder":str(WORK/"copies"),
    "tests":{"jobs":unit("test_job*.py"),"money":unit("test_ledger*.py"),"core":unit("test_core*.py"),"page":unit("test_page*.py"),"cards":unit("test_s*.py"),"team":unit("test_crew*.py"),"design":unit("test_design*.py"),"ticket":unit("{file}")},
    "named":["test_*","smoke_*.py","*.Dockerfile","Dockerfile","compose*","AGENTS.md","CLAUDE.md","*requirements*"],
    "protect":[".github",".dockerignore",".gitattributes","verify.py","tools","docs/ai/specs","docs/ai/designs","docs/ai/handoffs","docs/ai/setup",*(f"docs/ai/{n}.md" for n in ("STATUS","MEMORY","SHARED-MEMORY","reuse")),"install","linux","atlas/box-claude","atlas/gate",*(f"atlas/{n}.py" for n in ("api_case","browser_case","isolation","settings","agents","agents_home","agents-start","asking","box","checker","gate","gate_relay","gatekeeper","isolated","loop","proof","projects_here","providers","reading","screen","ways","worker","acceptance","agents_signin","recovery","sample_work","trial","follow","deliver","deliveries","advisors","shapes"))]}

class Missing(Exception):
    """What keeps the loop from running, in words for the owner. what: one word for it, for install/connect_agents.py. later: seconds before it is worth another try."""
    def __init__(self,what,why,later=LOOK): super().__init__(why); self.what,self.later = what,later

def files(name):
    """What an image is made from, as its Dockerfile says it: that file and what it copies in."""
    text = (HERE/IMAGES[name]).read_text(encoding="utf-8"); found = [HERE/IMAGES[name]]
    for line in re.findall(r"^COPY (?!--from)(.+)$",text,re.M):
        for f in line.split()[:-1]: found.append(HERE.parent/f)
    return found
def mark(name):
    """One number for all of that and for the image it stands on."""
    h = hashlib.sha256()
    for f in files(name): h.update(f.name.encode()+b"\0"+f.read_bytes()+b"\0")
    for below in re.findall(r"^FROM (atlas-[a-z-]+)",(HERE/IMAGES[name]).read_text(encoding="utf-8"),re.M): h.update(mark(below).encode())
    return h.hexdigest()
def build(say=print):
    """Build the images whose files are not the ones they were made from."""
    for name in IMAGES:
        want = mark(name); r = docker("image","inspect","--format",'{{.Id}} {{index .Config.Labels "atlas.files"}}',name); had = r.stdout.decode().split() if not r.returncode else []
        if had[1:]==[want]: continue
        say(f"Building {name}. The first time this takes some minutes")
        r = docker("build","-q","--label","atlas.files="+want,"-f",str(HERE/IMAGES[name]),"-t",name,str(HERE.parent),seconds=1800)
        if r.returncode: raise Missing("images",f"The image {name} could not be built: {r.stderr.decode(errors='replace').strip()[-300:]}",AGAIN)
        if had: docker("rmi",had[0])      # it stays while something still uses it

def signins():
    try:
        said = json.loads((WORK/"signins.json").read_text(encoding="utf-8"))
        if set(said)==set(SIGNINS) and all(isinstance(v,str) and v for v in said.values()): return said
    except (OSError,ValueError): pass
    raise Missing("signins","The loop has no sign-ins to Atlas yet. Run install/connect_agents.py")
def asked(token):
    r = urllib.request.Request(BASE+"/v1/overview",headers={"Authorization":"Bearer "+token})
    try:
        with urllib.request.urlopen(r,timeout=10) as f: f.read(); return 200
    except urllib.error.HTTPError as e: return e.code
    except OSError: return 0
def ready():
    """The loop's sign-ins, or Missing."""
    said = signins(); code = asked(said["loop"])
    if code==401: raise Missing("signins","Atlas no longer takes the loop's sign-ins, as after a restore. Run install/connect_agents.py again")
    if code not in (200,403): raise Missing("atlas","Atlas does not answer yet")      # 403: the owner stopped all work. The loop then waits by itself and keeps what it has
    try: signed = gate.key("claude")
    except Off as e: raise Missing("key",f"{e}. Run install/connect_agents.py") from None
    if not re.fullmatch(gate.ROUTES["claude"].signs,signed): raise Missing("key","The sign-in for claude is not the kind a subscription gives. Run install/connect_agents.py")
    if docker("network","inspect",gate.ROUTES["claude"].out).returncode: raise Missing("network",f"The network {gate.ROUTES['claude'].out} is not on this computer. Run install/connect_agents.py")
    return said

def projects():
    """The list of projects with Atlas's own row as this version has it, and a fresh copy of it."""
    file = projects_here.where()
    try: said = json.loads(file.read_text(encoding="utf-8"))
    except FileNotFoundError: said = {}
    except ValueError: raise Missing("project",f"{file} cannot be read. Remove it, and it is written again") from None
    had = said.get("atlas",{}).get("copy"); row = {**ATLAS,**({"copy":had} if had and Path(had).is_dir() else {})}
    if said.get("atlas")!=row: new = file.with_suffix(".new"); new.write_text(json.dumps({**said,"atlas":row},indent=2)+"\n",encoding="utf-8"); os.replace(new,file)
    try: made,_ = projects_here.refresh("atlas")
    except (projects_here.Unknown,isolated.Ended) as e:
        if "copy" in row: return str(e)      # the copy from before still does
        raise Missing("project",str(e),AGAIN) from None
    gather(made.copy); tidy(made.copy)
def newest():
    """The copy that the next job begins in, or None."""
    try: copy = projects_here.read()["atlas"].get("copy")
    except (projects_here.Unknown,KeyError,AttributeError): return None
    return Path(copy) if copy and Path(copy).is_dir() else None
def older(at=Path("/opt/agents-start.py")):
    """Whether the container was made with another starter than this version of Atlas has. An update of Atlas does not make it again."""
    try: return at.read_bytes()!=(HERE/"agents-start.py").read_bytes()
    except OSError: return False
LOST = {}      # results that a damaged copy did not give, and when to ask again
def gather(copy):
    """Bring results along that an older copy got after the newest was made: a job that runs meanwhile still ends in the one it began in.
    A job's branch is there from its start and moves when it ends, so a branch that went forward counts as new. A copy that Git cannot read is passed over."""
    git = isolated.git; refs = lambda c:dict(x.split() for x in git(c,"for-each-ref","--format=%(refname) %(objectname)","refs/heads/atlas/").splitlines()); held = refs(copy)
    for old in copy.parent.iterdir():
        if old==copy or not (old/".git").is_dir(): continue
        try:
            seen = refs(old); new = [r for r,at in seen.items() if held.get(r)!=at and (r not in held or git(old,"merge-base",held[r],at,check=False).strip()==held[r])]
            if new := [r for r in new if LOST.get((str(old),r,seen[r]),0)<time.monotonic()]:
                left = projects_here.bring(old,copy,*(f"{r}:{r}" for r in new)); LOST.update({(str(old),r,seen[r]):time.monotonic()+3600 for r in new if f"{r}:{r}" in left}); held = refs(copy)
        except (isolated.Ended,subprocess.SubprocessError,OSError): continue
def tidy(copy):
    """Take away older copies that hold nothing the newest one lacks."""
    git = isolated.git; refs = lambda c:set(git(c,"for-each-ref","--format=%(refname) %(objectname)","refs/heads/atlas/").splitlines()); held = refs(copy)
    for old in copy.parent.iterdir():
        if old==copy or not (old/".git").is_dir() or time.time()-old.stat().st_mtime<OLD: continue
        try: git(old,"worktree","prune"); spare = refs(old)<=held and not git(old,"status","--porcelain").strip() and len(git(old,"worktree","list").splitlines())==1
        except (isolated.Ended,OSError,subprocess.SubprocessError): continue
        if spare: shutil.rmtree(old,ignore_errors=True)

class Home:
    def __init__(self,say=lambda text:print(text,flush=True)): self.say,self.p,self.told,self.with_,self.fresh,self.built,self.old = say,None,None,None,0,False,older()
    def tell(self,state,why,what=None):
        if (state,why)!=self.told: self.say(f"{state}: {why}"); self.told = state,why
        new = STATE/"status.new"; new.write_text(json.dumps(dict(state=state,why=why,what=what,built=self.built,old=self.old,at=time.time())),encoding="utf-8"); os.replace(new,STATE/"status.json")
    def command(self): return [sys.executable,"-B",str(HERE/"loop.py"),"--base",BASE,"--real","claude","--box","atlas-box-atlas","--gate","atlas-gate","--checker",CHECKER,"--ttl","120"]
    def turn(self):
        """One look. Returns how long to wait before the next."""
        try:
            if not self.built:
                self.tell("waiting","The images are being built","images"); build(self.say); self.built = True
            said = ready()
            if time.monotonic()>=self.fresh:
                if not self.p: self.tell("waiting","Atlas's own project is being copied for the agents","project")
                self.fresh = time.monotonic()+(EVERY if newest() else 0)      # so that a fault in it costs one try an hour, not the loop
                if trouble := projects(): self.say(f"The copy of Atlas's project is not fresh: {trouble}")
                self.fresh = time.monotonic()+EVERY
            elif copy := newest(): gather(copy)
        except Missing as e:
            if e.what=="atlas" and self.p and self.p.poll() is None: self.tell("running","Atlas does not answer for a moment. The loop waits for it and keeps what it has"); return LOOK
            self.end(); self.tell("waiting",str(e),e.what); return e.later
        except Off as e: self.tell("waiting",str(e)); return LOOK
        except (isolated.Ended,subprocess.SubprocessError) as e: self.say(f"The copies of Atlas's project: {e}"[:300])      # the loop itself says so at the job that needs one
        if self.p and self.p.poll() is None and self.with_!=said: self.end()
        if self.p and self.p.poll() is not None: self.tell("waiting",f"The loop ended with {self.p.returncode} and is started again"); self.p = None; return AGAIN if self.with_==said else 0
        if not self.p:
            env = {k:v for k,v in os.environ.items() if not k.endswith("_TOKEN")}
            self.p,self.with_ = subprocess.Popen(self.command(),env={**env,**{f"ATLAS_{k.upper()}_TOKEN":v for k,v in said.items()}},cwd=HERE),said
        self.tell("running","The loop runs. What may start is decided in Atlas"); return LOOK
    def end(self):
        if self.p and self.p.poll() is None:
            self.p.terminate()
            try: self.p.wait(30)
            except subprocess.TimeoutExpired: self.p.kill(); self.p.wait()
        self.p = None

def main():
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument("--look",action="store_true")
    if p.parse_args().look:
        try: print((STATE/"status.json").read_text(encoding="utf-8"))
        except OSError: print(json.dumps(dict(state="waiting",why="It has only just started",what="images",built=False,at=0)))
        return
    def stop(*_): raise SystemExit(0)
    signal.signal(signal.SIGTERM,stop); shutil.rmtree(WORK/"tmp",ignore_errors=True)      # what a power cut left
    for d in ("home","tmp"): (WORK/d).mkdir(parents=True,exist_ok=True)
    home = Home()
    if home.old: home.say("The loop's own container is from an earlier version. It works on. Run install/connect_agents.py again to make it new")
    try:
        while True: time.sleep(home.turn())
    finally: home.end()

if __name__=="__main__": main()
