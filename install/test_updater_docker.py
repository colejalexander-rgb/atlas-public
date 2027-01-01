"""UPDATE-01 for real: a made-up Atlas in Docker is updated, refuses a version that cannot start, comes back from one that loses
records and finishes an update that was cut short. Runs only with ATLAS_NEEDS_UPDATES=1, because it builds images.

GitHub is the one thing that is not asked: main is a folder here, and its checks have passed.
"""
import json, os, re, subprocess, sys, tempfile, unittest, urllib.error, urllib.request, uuid
from pathlib import Path
from unittest.mock import patch
here = Path(__file__).resolve().parent
sys.path.insert(0,str(here))
import desktop_backup, updater as u

PROJECT,PORT,OWNER = "atlas-updating",8879,"made-up-owner-"*3
EXTRA = f"""services:
  atlas:
    ports: !override ["127.0.0.1:{PORT}:8000"]
    healthcheck: {{interval: 2s}}
"""
def git(folder,*args):      # no upkeep in the background: its lock files came and went under a clone
    return u.command(["git","-C",str(folder),"-c","user.name=x","-c","user.email=x@example.com","-c","maintenance.auto=false","-c","gc.auto=0",*args])

@unittest.skipUnless(os.environ.get("ATLAS_NEEDS_UPDATES")=="1","builds images. Set ATLAS_NEEDS_UPDATES=1")
class Real(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(ignore_cleanup_errors=True); self.addCleanup(d.cleanup); d = Path(d.name)
        self.main,self.here,self.home,self.copies = d/"main",d/"here",d/"home",d/"copies"; self.home.mkdir()
        git(here,"clone","-q","--no-hardlinks",str(here.parent),str(self.main)); git(self.main,"checkout","-q","-B","main")
        if self._testMethodName=="test_from_the_version_before":      # the rehearsal starts on the version that main had
            self.target = git(self.main,"rev-parse","HEAD"); git(self.main,"checkout","-q","-B","main",os.environ["ATLAS_TEST_FROM"])
        if base := os.environ.get("ATLAS_TEST_BASE"):      # where this computer's builds reach no package index: an image that has them
            f = self.main/"atlas/Dockerfile"; f.write_text(re.sub(r"(?m)^FROM python\S+",f"FROM {base}",f.read_text()).replace("pip install --no-cache-dir --require-hashes -r requirements.txt","true").replace("pip install --no-cache-dir -r requirements.txt","true"))
        self.commit("A made-up start")
        git(d,"clone","-q","--no-hardlinks",str(self.main),str(self.here)); (d/"extra.yaml").write_text(EXTRA)
        files = os.pathsep.join(["compose.yaml","compose.desktop.yaml","compose.installed.yaml",(d/"extra.yaml").as_posix()])
        (self.here/"atlas/.env").write_text(f"COMPOSE_FILE={files}\nATLAS_OWNER_TOKEN={OWNER}\nATLAS_PASSKEYS=on\nATLAS_TS_HOST=made-up.example.ts.net\n")
        self.addCleanup(self.compose,"down","-v","--rmi","all"); self.compose("up","--build","-d","--wait",wait=600)
        self.post("gig/shifts",id="made-up",day="2026-12-28",start="17:30",platform="Spark",gross_cents=10000,miles100=6000,minutes=240)
        self.token = self.post("identities",name="updater-1",scopes=["report"])["token"]; (self.home/"token").write_text(self.token); os.chmod(self.home/"token",0o600)
        for target,name,new in ((desktop_backup,"PROJECT",PROJECT),(u,"checked",lambda p,sha:"passed"),(u.Code,"project",lambda c:"made/up"),(u,"LOOK",0),(u,"BETWEEN",0)):
            p = patch.object(target,name,new); p.start(); self.addCleanup(p.stop)
    def compose(self,*args,**kw): return u.docker("compose","-p",PROJECT,*args,cwd=self.here/"atlas",**kw)
    def ask(self,path,body=None,token=OWNER):
        r = urllib.request.Request(f"http://127.0.0.1:{PORT}/v1/{path}",data=body and json.dumps(body).encode(),headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r,timeout=15) as f: return json.loads(f.read())
        except urllib.error.HTTPError as e: self.fail(f"{path}: {e.code} {e.read()[:300]}")
    def post(self,path,**body): return self.ask(path,dict(body,request_id=uuid.uuid4().hex))
    def commit(self,title): git(self.main,"add","-A"); git(self.main,"commit","-q","--allow-empty","-m",title); return git(self.main,"rev-parse","HEAD")
    def add(self,name,text):
        with open(self.main/name,"a",encoding="utf-8") as f: f.write(text)
    def press(self,commit=None,accept=()):
        self.turn(); self.post("updates/pull",commit=commit,accept=list(accept)); return self.turn()
    def turn(self):
        u.Turn(u.options(["--backup",str(self.copies),"--token-file",str(self.home/"token"),"--root",str(self.here),"--project",PROJECT,"--base",f"http://127.0.0.1:{PORT}"])).run()
        self.log = "".join(p.read_text(encoding="utf-8") for p in self.home.glob("log.txt"))      # says why when a test fails
        return self.ask("updates")["report"]
    def runs(self): return u.docker("inspect","--format",'{{.Id}} {{index .Config.Labels "atlas.commit"}}',self.compose("ps","-q","atlas")).split(" ")
    def shifts(self): return len(self.ask("gig/shifts")["shifts"])
    def signed_in(self,*new):
        """How many devices are signed in, after adding these."""
        return int(self.compose("exec","-T","atlas","python","-c","import sqlite3,sys,time;from settings import database;c=sqlite3.connect(database());[c.execute('INSERT INTO passkey_sessions VALUES(?,?,?)',(n,n,time.time()+9999)) for n in sys.argv[1:]];c.commit();print(c.execute('SELECT count(*) FROM passkey_sessions').fetchone()[0])",*new))
    @unittest.skipUnless(os.environ.get("ATLAS_TEST_FROM"),"needs the commit before this one in ATLAS_TEST_FROM")
    def test_from_the_version_before(self):
        """The practice run for this very change: the version before, with made-up records, updated to it."""
        self.assertEqual(1,self.signed_in("made-up"))
        git(self.main,"read-tree","-u","--reset",self.target)
        if base := os.environ.get("ATLAS_TEST_BASE"):
            f = self.main/"atlas/Dockerfile"; f.write_text(re.sub(r"(?m)^FROM python\S+",f"FROM {base}",f.read_text()).replace("pip install --no-cache-dir --require-hashes -r requirements.txt","true").replace("pip install --no-cache-dir -r requirements.txt","true"))
        new = self.commit("This version"); said = self.press()
        accepted = []      # a version with a program, or one that means to reach further or remove something, asks once or twice
        while set(said["holds"])-set(accepted): accepted = sorted({*accepted,*said["holds"]}); said = self.press(new,accepted)
        self.assertEqual(("updated",new,new),(said["last"]["outcome"],said["installed"],self.runs()[1]),self.log)
        self.assertEqual((1,1),(self.shifts(),self.signed_in()))
    def test_the_whole_way(self):
        self.assertEqual(1,self.signed_in("made-up"))      # a saved sign-in is no reason to wait, and it outlives the update
        # Nobody asked, so nothing changes. Then a press.
        first = self.commit("Something small"); was = self.runs()[0]; said = self.turn(); self.assertEqual((1,["Something small"]),(said["behind"],said["news"])); self.assertEqual(was,self.runs()[0])
        said = self.press(); self.assertEqual(("updated",first),(said["last"]["outcome"],said["installed"]),self.log); self.assertEqual(first,self.runs()[1]); self.assertEqual((1,1),(self.shifts(),self.signed_in())); self.assertNotIn("changes the data",self.log)
        # It cannot start, which the trial finds. The container was not touched.
        was = self.runs(); self.add("atlas/gig.py",'\nraise RuntimeError("made up")\n'); self.commit("Cannot start")
        said = self.press(); self.assertEqual(("failed","trial"),(said["last"]["outcome"],said["last"]["why"])); self.assertEqual(was,self.runs())
        # It loses the shifts, but only where an owner is set, so the trial cannot see it. The version before comes back with them, and with its sign-ins.
        (self.main/"atlas/gig.py").write_text(git(self.main,"show",first+":atlas/gig.py")+"\n",encoding="utf-8")
        text = (self.main/"atlas/app.py").read_text(encoding="utf-8"); (self.main/"atlas/app.py").write_text(text.replace("    chat.sweep()\n",'    chat.sweep()\n    if setting("OWNER_TOKEN"):\n        with db() as c: c.execute("DELETE FROM gig_shifts")\n'),encoding="utf-8"); self.commit("Loses records")
        said = self.press(); self.assertEqual(("went-back","check",first),(said["last"]["outcome"],said["last"]["why"],said["installed"]),self.log)
        self.assertEqual((first,1),(self.runs()[1],self.shifts())); self.assertIn("gig_shifts",self.log)
        # It adds a table. One press covers that, and what changed is said afterwards.
        (self.main/"atlas/app.py").write_text(text,encoding="utf-8"); f = self.main/"atlas/gig.py"; f.write_text(f.read_text(encoding="utf-8").replace("def tables(c):\n",'def tables(c):\n    c.execute("CREATE TABLE IF NOT EXISTS made_up(x)")\n'),encoding="utf-8"); grown = self.commit("Adds a table")
        said = self.press(); self.assertEqual(("updated",grown,["made_up"],1,1),(said["last"]["outcome"],said["installed"],said["last"]["changed"],self.shifts(),self.signed_in()),self.log); self.assertEqual(grown,self.runs()[1])
        # A harmless Compose setting arrives by itself. One that reaches further waits.
        f = self.main/"atlas/compose.yaml"; text = f.read_text(encoding="utf-8")
        f.write_text(text.replace("    environment:","    labels: {made.up: x}\n    environment:",1),encoding="utf-8"); eased = self.commit("A label")
        said = self.press(); self.assertEqual(("updated",eased),(said["last"]["outcome"],said["installed"]),self.log)
        f.write_text(f.read_text(encoding="utf-8").replace("    environment:","    cap_add: [SYS_ADMIN]\n    environment:",1),encoding="utf-8"); self.commit("More access")
        was = self.runs(); said = self.press(); self.assertEqual((["settings"],eased),(said["holds"],said["installed"]),self.log); self.assertEqual(was,self.runs()); self.assertIn("atlas.cap_add",self.log)
        f.write_text(text,encoding="utf-8")
        # The computer goes off while the next one starts. The next turn finishes it.
        last = self.commit("Cut short"); self.turn(); self.post("updates/pull")
        with patch.object(u.Atlas,"works",side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt): self.turn()
        self.assertTrue((self.home/"under-way.json").exists()); said = self.turn(); self.assertEqual(("updated",last,1),(said["last"]["outcome"],self.runs()[1],self.shifts()))
        self.assertEqual([],list(self.home.glob("under-way*"))); self.assertEqual("",git(self.here,"status","--porcelain"))

if __name__=="__main__": unittest.main()
