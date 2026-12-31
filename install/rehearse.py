"""Rehearse the installation on made-up data: back up, restore, install, fail half way, go back, and repeat. Linux only.

  python install/rehearse.py                    Atlas as a plain process on loopback
  python install/rehearse.py --image NAME       the same rehearsal in containers, from a local image that can run Atlas

It takes no path to real data. Everything happens in a new temporary folder, and it stops only what it started.
Exit codes: 0 every step passed, 1 a step failed. A step that could not run is listed as pending, never as passed.
"""
import argparse, importlib.util, json, os, secrets, shutil, signal, socket, sqlite3, subprocess, sys, tempfile, time, urllib.request
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODE = ("atlas","bridge","finance","gigcheck","burble","sdr","media","experiments")   # what atlas/Dockerfile copies from
PENDING = ["Docker Desktop on Windows: build from the pinned image, start and restart","The Windows share: only atlas-backup can open it","Backup from a Linux host to the desktop over the network",
           "Restore on the desktop with winget's restic and the saved password","A clear failure while the desktop is off or asleep","The nightly schedule and the 48-hour flag on real dates","Any real app or its data"]

def module(path):
    spec = importlib.util.spec_from_file_location(Path(path).stem,path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

class Refused(Exception): """A safe stop before anything was changed."""

class Service:
    """Atlas as one process. up() on a running service does nothing, like docker compose up."""
    def __init__(self,home,port): self.home,self.port,self.p,self.running,self.started = home,port,None,None,0
    def up(self,release,data):
        if self.p and self.p.poll() is None and self.running==release: return False
        self.down()
        env = dict(PATH=os.environ["PATH"],ATLAS_DB=str(data/"atlas.db"),ATLAS_OWNER_TOKEN=self.home.token,PYTHONDONTWRITEBYTECODE="1")
        self.p = subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--host","127.0.0.1","--port",str(self.port)],cwd=self.home.dir/"releases"/release/"atlas",env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        self.running,self.started = release,self.started+1
        return True
    def down(self):
        if self.p and self.p.poll() is None: self.p.send_signal(signal.SIGTERM); self.p.wait(timeout=20)
        self.p = None
    def count(self): return int(bool(self.p and self.p.poll() is None))

class Containers(Service):
    """The same through Compose, with the repository's own file and a local image in place of the build."""
    def __init__(self,home,port,image):
        super().__init__(home,port); self.image,self.project = image,"atlas-rehearsal-"+secrets.token_hex(3)
    def compose(self,*args,release=None,data=None):
        release,data = release or self.running,data or self.data
        extra = self.home.dir/"override.yaml"
        extra.write_text(json.dumps(dict(services=dict(atlas=dict(image=self.image,restart="no",volumes=[f"{self.home.dir/'releases'/release}:/srv:ro",f"{data}:/data"],working_dir="/srv/atlas",
            environment=dict(ATLAS_DB="/data/atlas.db"),healthcheck=dict(test=["CMD","python3","-c","import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/v1/health',timeout=3)"],interval="1s",retries=30)))))
            .replace('"atlas": {','"atlas": {"build": !reset null, "ports": !override ["127.0.0.1:%d:8000"], '%self.port,1))
        r = subprocess.run(["docker","compose","-p",self.project,"-f",str(ROOT/"compose.yaml"),"-f",str(extra),*args],capture_output=True,text=True,env=dict(PATH=os.environ["PATH"],HOME=str(self.home.dir),ATLAS_OWNER_TOKEN=self.home.token))
        if r.returncode: raise RuntimeError("docker compose "+args[0]+": "+(r.stderr.strip().splitlines() or ["no message"])[-1][:300])
        return r.stdout
    def up(self,release,data):
        before = self.ids(); self.data = data; self.running = release
        self.compose("up","-d","--wait"); after = self.ids(); self.started += before!=after
        return before!=after
    def down(self):
        if self.running: self.compose("down")   # without -v, so a volume is never removed
    def ids(self): return self.compose("ps","-q").split() if self.running else []
    def count(self): return len(self.ids())

class Home:
    """A pretend server: numbered releases, one folder of data for each, and a small file that says which is live."""
    def __init__(self,folder,image=None):
        self.dir,self.token,self.log = Path(folder),"rehearsal-"+secrets.token_urlsafe(32),[]
        with socket.socket() as s: s.bind(("127.0.0.1",0)); port = s.getsockname()[1]
        self.service = Containers(self,port,image) if image else Service(self,port)
        self.move,self.backup = module(ROOT/"migration/move.py"),module(ROOT/"linux/backup.py")
        self.app = self.dir/"example-app"; self.app.mkdir(); (self.app/"settings.yaml").write_text("synthetic: true\n")
        self.password = self.dir/"password"; self.password.write_text(secrets.token_urlsafe(24)); self.password.chmod(0o600)
        self.repo = self.dir/"desktop-share"/"atlas"; self.repo.parent.mkdir()

    # The pretend server.
    def live(self): return json.loads(p.read_text()) if (p:=self.dir/"live.json").exists() else dict(release=None)
    def point(self,release):
        tmp = self.dir/"live.tmp"; tmp.write_text(json.dumps(dict(release=release))); os.replace(tmp,self.dir/"live.json")
    def data(self,release): return self.dir/"data"/release
    def rows(self,release): return self.move.database(self.data(release)/"atlas.db")
    def ask(self,path,**body):
        r = urllib.request.Request(f"http://127.0.0.1:{self.service.port}/v1/{path}",data=json.dumps(dict(body,request_id=secrets.token_hex(8))).encode() if body else None,
            headers={"Authorization":"Bearer "+self.token,"Content-Type":"application/json"})
        with urllib.request.urlopen(r,timeout=10) as answer: return json.load(answer)
    def healthy(self,seconds=20):
        end = time.time()+seconds
        while time.time()<end:
            try: return self.ask("health")["mode"]=="simulation"
            except OSError: time.sleep(.1)
        return False
    def workflow(self):
        """What a person would check: their tasks are there and a sample total is right."""
        seen,sample = self.ask("overview"),self.ask("samples")
        return dict(tasks=[(t["id"],t["status"]) for t in seen["tasks"]],accepted=seen["accepted"],spendable=sample["totals"]["spendableCents"])

    # The backup, with the real tool.
    def settings(self,release,**change):
        c = self.dir/"backup.json"
        c.write_text(json.dumps({**dict(repository=str(self.repo),password_file=str(self.password),database=str(self.data(release)/"atlas.db"),state=str(self.dir/"state"),allow_same_disk=True,include={"example-app":str(self.app)}),**change}))
        return c
    def tool(self,action,release,*args,**change):
        r = subprocess.run([sys.executable,"-B",str(ROOT/"linux/backup.py"),"--config",str(self.settings(release,**change)),action,*map(str,args)],capture_output=True,text=True)
        return r.returncode,(r.stdout+r.stderr).strip()
    def newest_copy(self,password,repo):
        """What the newest copy holds, using nothing but the copy and the password."""
        with tempfile.TemporaryDirectory(dir=self.dir) as d:
            r = subprocess.run(["restic","-r",str(repo),"--no-cache","restore","latest","--target",d],capture_output=True,text=True,env=dict(PATH=os.environ["PATH"],HOME=d,RESTIC_PASSWORD=password))
            if r.returncode: raise RuntimeError("restic could not restore the copy")
            db = min(Path(d).rglob("atlas.db"),key=lambda p:len(p.parts)); said = json.loads((db.parent/"facts.json").read_text())
            if self.backup.facts(db)["sha256"]!=said["sha256"]: raise RuntimeError("The copy differs from what was backed up")
            return dict(tables=self.move.database(db)["tables"],app=(db.parent/"extra/example-app/settings.yaml").read_text())

    # Installing a release.
    def install(self,release,fail_after_start=False):
        """Put a release live, or leave the earlier one exactly as it was. The new one works on its own copy of the data."""
        old = self.live()["release"]
        if old==release:
            self.service.up(release,self.data(release))
            if not self.healthy(): raise RuntimeError("The installed release does not answer")
            return "already installed"
        self.service.down()                     # one writer: the old service stops before its data is compared or copied
        started = False
        try:
            if old and self.newest_copy(self.password.read_text(),self.repo)["tables"]!=self.rows(old)["tables"]:
                raise Refused("The data is newer than its backup. Back up again before installing")
            code,data = self.dir/"releases"/release,self.data(release)
            for leftover in (code,data):        # only what an unfinished attempt of this same release left behind
                if leftover.exists(): leftover.rename(leftover.with_name(leftover.name+".failed-"+secrets.token_hex(3)))
            data.mkdir(parents=True)
            for name in CODE: shutil.copytree(ROOT/name,code/name,ignore=shutil.ignore_patterns("*.db*",".env*","__pycache__"))
            if old:
                with closing(sqlite3.connect((self.data(old)/"atlas.db").as_uri()+"?mode=ro",uri=True)) as a, closing(sqlite3.connect(data/"atlas.db")) as b: a.backup(b)
            started = True; self.service.up(release,data)
            if not self.healthy(): raise RuntimeError("The new release does not answer")
            if fail_after_start:
                self.ask("tasks",id="written-by-the-failed-release",title="must not survive"); raise RuntimeError("Injected failure")
            self.point(release)
            return "installed"
        except Exception:
            if started: self.service.down()
            if old:
                self.service.up(old,self.data(old))
                if not self.healthy(): raise RuntimeError("The earlier release did not come back. Its data is untouched in "+str(self.data(old)))
            raise

    def step(self,name,expected,work):
        try: observed = work(); ok = observed==expected
        except Exception as e: observed,ok = f"{type(e).__name__}: {e}",False
        self.log.append(dict(step=name,result="passed" if ok else "failed",expected=expected,observed=observed)); return ok

def attempt(work):
    try: return work()
    except (Refused,RuntimeError) as e: return str(e)

def compose_check():
    """The Compose file as Compose itself reads it, under a project name of its own."""
    r = subprocess.run(["docker","compose","-p","atlas-rehearsal","-f",str(ROOT/"compose.yaml"),"config","--format","json"],capture_output=True,text=True,env=dict(PATH=os.environ["PATH"],HOME="/nonexistent"))
    if r.returncode: raise RuntimeError("Compose refused the file")
    c = json.loads(r.stdout); atlas = c["services"]["atlas"]
    return dict(project=c["name"],services=list(c["services"]),address=[p["host_ip"] for p in atlas["ports"]],volume=c["volumes"]["state"]["name"],health_check="HEALTHCHECK" in (ROOT/"atlas/Dockerfile").read_text())

def rehearse(folder,image=None):
    h = Home(folder,image); skipped = []
    try:
        if shutil.which("docker") and subprocess.run(["docker","compose","version"],capture_output=True).returncode==0:
            h.step("Compose file",dict(project="atlas-rehearsal",services=["atlas"],address=["127.0.0.1"],volume="atlas-rehearsal_state",health_check=True),compose_check)
        else: skipped.append("Compose file: Docker Compose is not installed here")
        if not shutil.which("restic"):
            return h,skipped+["Everything after the Compose file: restic is not installed here"]
        h.step("First install","installed",lambda: h.install("one"))
        h.ask("tasks",id="t",title="Sample task"); h.ask("tasks/t/attempt",revision=1,provider="claude",outcome="passed",evidence="sample",command="sample"); h.ask("tasks/t/accept",revision=2)
        before = h.workflow(); h.step("Sample workflow",dict(tasks=[("t","accepted")],accepted=1,spendable=9271),lambda: before)
        h.step("Backup refuses an offline destination",(1,True,None),lambda: (lambda r: (r[0],"not connected" in r[1],json.loads((h.dir/"state/status.json").read_text())["last_success_at"]))(h.tool("run","one",repository=str(h.dir/"unplugged/atlas"))))
        h.step("Encrypted backup and restore test",[0,0,0],lambda: [h.tool(a,"one")[0] for a in ("init","run","drill")])
        good = json.loads((h.dir/"state/status.json").read_text())["last_success_at"]
        h.step("An offline destination keeps the last good date",(1,good),lambda: (h.tool("run","one",repository=str(h.dir/"unplugged/atlas"))[0],json.loads((h.dir/"state/status.json").read_text())["last_success_at"]))
        moved = h.dir/"another-computer"; shutil.copytree(h.repo,moved)
        h.step("Restore from the copy and the password alone",dict(tables=h.rows("one")["tables"],app="synthetic: true\n"),lambda: h.newest_copy(h.password.read_text(),moved))
        h.step("A wrong password opens nothing","restic could not restore the copy",lambda: attempt(lambda: h.newest_copy("wrong",moved)))
        opened = h.dir/"restored.db"
        h.step("The restored copy opens with every identity signed out",(0,1),lambda: (h.tool("restore","one",opened)[0],sqlite3.connect(opened).execute("SELECT count(*) FROM tasks").fetchone()[0]))
        # Reading does not change the data, so the backup still matches. A new task does.
        h.ask("tasks",id="newer",title="Written after the backup")
        h.step("Data newer than its backup stops the install",("The data is newer than its backup. Back up again before installing","one",2),lambda: (attempt(lambda: h.install("two")),h.live()["release"],len(h.workflow()["tasks"])))
        h.tool("run","one"); before,kept = h.workflow(),h.rows("one")
        h.step("A failure after the new release starts",("Injected failure","one",before,True,1),lambda: (attempt(lambda: h.install("two",fail_after_start=True)),h.live()["release"],h.workflow(),h.rows("one")==kept,h.service.count()))
        h.step("The next install succeeds","installed",lambda: h.install("two"))
        h.step("Same tasks after installing",before,h.workflow)
        starts,rows,folders = h.service.started,h.rows("two"),sorted(p.name for p in (h.dir/"data").iterdir())
        for n in (1,2):
            h.step(f"Repeat {n} changes nothing",("already installed",1,0,True,True),lambda: (h.install("two"),h.service.count(),h.service.started-starts,h.rows("two")==rows,folders==sorted(p.name for p in (h.dir/"data").iterdir())))
        h.step("The first release's data is untouched",True,lambda: h.rows("one")==kept)
        return h,skipped
    finally: h.service.down()

def main():
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument("--image"); a = p.parse_args()
    if os.name!="posix": sys.exit("Run the rehearsal on Linux. linux/backup.py is a Linux tool")
    with tempfile.TemporaryDirectory(prefix="atlas-rehearsal-") as d: h,skipped = rehearse(d,a.image)
    failed = [s for s in h.log if s["result"]!="passed"]
    print(json.dumps(dict(mode="containers" if a.image else "processes",data="synthetic",passed=len(h.log)-len(failed),failed=len(failed),steps=[dict(step=s["step"],result=s["result"],**({} if s["result"]=="passed" else dict(expected=str(s["expected"]),observed=str(s["observed"])))) for s in h.log],
        pending=skipped+PENDING,**(dict(left_behind=f"An empty Docker volume {h.service.project}_state. Atlas does not remove volumes") if a.image else {})),indent=1))
    sys.exit(bool(failed))

if __name__=="__main__": main()
