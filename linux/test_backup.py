"""Backup tool against made-up Atlas databases. Real restic when it is installed, no network."""
import json, os, shutil, sqlite3, subprocess, sys, tempfile, time, tracemalloc, unittest
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
TOOL = HERE/"backup.py"
RESTIC = shutil.which("restic")
FILL = """
import os,sys,warnings;warnings.simplefilter('ignore')
sys.path.insert(0,sys.argv[1]);os.environ['ATLAS_DB']=sys.argv[2]
import app
from storage import db
with db() as c:
    c.execute("INSERT INTO tasks(id,title) VALUES('a','synthetic')")
    c.execute("INSERT INTO identities VALUES('phone','x','read',0)")
"""

@unittest.skipIf(sys.platform=="win32","Linux host tool")
class Backup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Creating a repository is slow, so most tests start from a copy of one empty repository.
        d = tempfile.TemporaryDirectory()
        cls.addClassCleanup(d.cleanup)
        cls.empty = Path(d.name)/"repo"
        (Path(d.name)/"pw").write_text("synthetic-password")
        if RESTIC: subprocess.run([RESTIC,"-r",cls.empty,"--password-file",Path(d.name)/"pw","init"],check=True,capture_output=True)

    def connected(self):
        shutil.copytree(self.empty,self.repo)

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        self.db = self.dir/"live.db"
        subprocess.run([sys.executable,"-c",FILL,str(HERE.parent/"atlas"),str(self.db)],check=True)
        self.password = self.dir/"password"
        self.password.write_text("synthetic-password")
        self.password.chmod(0o600)
        self.repo = self.dir/"repo"
        self.settings(allow_same_disk=True)

    def settings(self,**extra):
        self.config = self.dir/"config.json"
        self.config.write_text(json.dumps({"repository":str(self.repo),"password_file":str(self.password),
            "database":str(self.db),"state":str(self.dir/"state"),**extra}))

    def tool(self,*args,ok=True):
        r = subprocess.run([sys.executable,str(TOOL),"--config",str(self.config),*map(str,args)],capture_output=True,text=True)
        self.assertEqual(r.returncode==0,ok,r.stdout+r.stderr)
        self.assertNotIn("Traceback",r.stderr)
        self.assertNotIn("synthetic-password",r.stdout+r.stderr)
        return r.stdout+r.stderr

    def restic(self,*args):
        return subprocess.run([RESTIC,"-r",str(self.repo),"--password-file",str(self.password),"--no-cache",*map(str,args)],
                              check=True,capture_output=True,text=True).stdout

    def status(self):
        return json.loads((self.dir/"state/status.json").read_text())

    @unittest.skipUnless(RESTIC,"restic is not installed")
    def test_a_killed_run_does_not_stop_the_later_ones(self):
        self.connected(); self.tool("run")
        # A lock whose owner was killed, and the working folder that a killed run leaves.
        held = subprocess.Popen([RESTIC,"-r",str(self.repo),"--password-file",str(self.password),"--no-cache","backup","--stdin"],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        for _ in range(600):
            if any((self.repo/"locks").iterdir()): break
            time.sleep(.05)
        held.kill(); held.wait(); held.stdin.close(); self.assertTrue(any((self.repo/"locks").iterdir()))
        left = self.dir/"state/work-killed"; left.mkdir(); (left/"atlas.db").write_text("a whole copy")
        self.tool("run"); self.assertFalse(left.exists()); self.tool("drill")
        # A check that was killed holds the repository to itself. A restore must get past it.
        held = subprocess.Popen([RESTIC,"-r",str(self.repo),"--password-file",str(self.password),"--no-cache","backup","--stdin"],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        for _ in range(600):
            if any((self.repo/"locks").iterdir()): break
            time.sleep(.05)
        held.kill(); held.wait(); held.stdin.close()
        self.tool("restore",self.dir/"back.db"); self.assertTrue((self.dir/"back.db").is_file())

    # These need no restic.
    @unittest.skipUnless(RESTIC,"restic is not installed")
    def test_included_folders_are_restored_and_checked(self):
        extra = self.dir/"ha"; (extra/"sub").mkdir(parents=True)
        (extra/"config.yaml").write_text("synthetic: true"); (extra/"sub"/"atlas.db").write_text("another app's file")
        (extra/"link").symlink_to(self.password)
        self.connected(); self.settings(allow_same_disk=True,include={"homeassistant":str(extra)})
        self.tool("run"); self.tool("drill")
        listed = self.restic("ls","latest")
        self.assertIn("extra/homeassistant/config.yaml",listed)
        if os.geteuid()==0:
            for p in (extra,extra/"config.yaml",extra/"link"): os.lchown(p,4321,4322)
        (extra/"config.yaml").chmod(0o4750)
        before = self.password.stat()
        self.tool("run")
        self.tool("restore",self.dir/"back.db")
        back = self.dir/"back.db-folders"/"homeassistant"
        for n in (".","config.yaml","link","sub","sub/atlas.db"):
            a,b = (extra/n).lstat(),(back/n).lstat()
            self.assertEqual((a.st_uid,a.st_gid,a.st_mode),(b.st_uid,b.st_gid,b.st_mode),n)
        after = self.password.stat(); self.assertEqual((before.st_uid,before.st_mode),(after.st_uid,after.st_mode),"The link was followed")

    @unittest.skipUnless(RESTIC,"restic is not installed")
    def test_a_copy_from_before_the_rename_restores_and_is_kept_as_one_series(self):
        self.connected()
        old = self.dir/"old"; old.mkdir(); shutil.copy(self.db,old/"relay.db")
        sys.path.insert(0,str(HERE)); import backup
        (old/"facts.json").write_text(json.dumps(backup.facts(old/"relay.db")))
        for back in range(1,12): self.restic("backup","-q","--host","atlas","--tag","atlas-relay","--time",(datetime.now()-timedelta(days=back)).strftime("%Y-%m-%d %H:%M:%S"),old)
        self.assertIn("Restore test passed",self.tool("drill"))
        self.tool("restore",self.dir/"back.db"); self.assertTrue((self.dir/"back.db").is_file())
        self.tool("run"); self.tool("drill")
        kept = json.loads(self.restic("snapshots","--json"))
        self.assertEqual([s["tags"] for s in kept if s["tags"]!=["atlas-relay"]],[["atlas-data"]])
        self.assertTrue(8<=len(kept)<=11,"The two names are not kept as one series")

    def test_a_missing_included_folder_fails_the_run(self):
        if not RESTIC: self.repo.mkdir(); (self.repo/"config").write_text("stand-in")
        else: self.connected()
        self.settings(allow_same_disk=True,include={"gone":str(self.dir/"nowhere")})
        self.assertIn("included folder gone is missing",self.tool("run",ok=False))

    def test_nothing_recorded_is_unknown(self):
        self.assertIn("Last backup: unknown",self.tool("status",ok=False))

    def test_a_disconnected_destination_fails_and_is_never_created(self):
        self.assertIn("not connected",self.tool("run",ok=False))
        self.assertFalse(self.repo.exists())
        s = self.status()
        self.assertEqual((s["last_attempt"],s["last_success_at"]),("error",None))

    def test_a_password_others_can_read_is_refused(self):
        self.password.chmod(0o644)
        self.assertIn("chmod 600",self.tool("run",ok=False))

    def test_old_backup_fails_the_status_check(self):
        (self.dir/"state").mkdir()
        old = (datetime.now(timezone.utc)-timedelta(hours=60)).isoformat()
        (self.dir/"state/status.json").write_text(json.dumps({"last_attempt":"success","last_attempt_at":old,"last_success_at":old,"restore":None}))
        text = self.tool("status",ok=False)
        self.assertIn("60 hours ago",text)
        self.assertIn("Last restore test: never",text)

    def test_schedule_files_name_this_copy(self):
        self.tool("units",self.dir/"units")
        text = "".join(p.read_text() for p in sorted((self.dir/"units").iterdir()))
        self.assertIn(str(TOOL),text)
        self.assertIn("Persistent=true",text)
        self.assertEqual(text.count("OnCalendar="),2)

    # These run the real program.
    @unittest.skipUnless(RESTIC,"restic is not installed")
    def test_backup_drill_and_restore(self):
        self.tool("init")
        self.assertIn("Already",self.tool("init",ok=False))
        self.tool("run")
        s = self.status()
        self.assertEqual((s["last_attempt"],s["counts"]["tasks"]),("success",1))
        self.assertIsNone(s["restore"])
        with sqlite3.connect(self.db) as c: c.execute("INSERT INTO tasks(id,title) VALUES('later','after the backup')")
        self.tool("drill")
        s = self.status()
        self.assertEqual((s["restore"]["result"],s["restore"]["counts"]["tasks"]),("success",1))
        self.tool("status")
        out = self.dir/"restored.db"
        self.tool("restore",out)
        with sqlite3.connect(out) as c:
            self.assertEqual(c.execute("SELECT id FROM tasks").fetchall(),[("a",)])
            self.assertEqual(c.execute("SELECT revoked FROM identities").fetchall(),[(1,)])
        self.tool("restore",out,ok=False)
        self.assertEqual(sorted(p.name for p in (self.dir/"state").iterdir()),["lock","status.json"])
        # The host reporter may read the dates. Nobody else may list the folder.
        self.assertEqual([(self.dir/"state"/n).stat().st_mode & 0o777 for n in (".","status.json","lock")],[0o711,0o644,0o600])

    @unittest.skipUnless(RESTIC,"restic is not installed")
    def test_contents_are_encrypted_at_the_destination(self):
        self.connected(); self.tool("run")
        for p in self.repo.rglob("*"):
            if p.is_file(): self.assertNotIn(b"SQLite format",p.read_bytes())

    @unittest.skipUnless(RESTIC,"restic is not installed")
    def test_keeps_seven_daily_and_four_weekly(self):
        self.connected()
        f = self.dir/"old"; f.write_text("x")
        today = datetime.now()
        # Every day for two weeks, then every third day to day 45, so no kept week is empty.
        def old(back): self.restic("backup","-q","--host","atlas","--tag","atlas-data","--time",(today-timedelta(days=back)).strftime("%Y-%m-%d %H:%M:%S"),f)
        with ThreadPoolExecutor(6) as pool: list(pool.map(old,[*range(1,15),*range(15,46,3)]))
        self.restic("backup","-q","--host","atlas","--tag","something-else",f)
        self.tool("run")
        kept = json.loads(self.restic("snapshots","--json"))
        mine = sorted({s["time"][:10] for s in kept if s["tags"]==["atlas-data"]},reverse=True)
        self.assertEqual(mine[:7],[(today-timedelta(days=n)).strftime("%Y-%m-%d") for n in range(7)])
        weeks = {datetime.fromisoformat(d).isocalendar()[:2] for d in mine}
        self.assertEqual(len(weeks),4)
        self.assertLessEqual(len(mine),10)
        self.assertEqual(sum(s["tags"]==["something-else"] for s in kept),1,"Pruned a copy it does not own")

    @unittest.skipUnless(RESTIC,"restic is not installed")
    def test_damage_fails_the_drill_and_keeps_the_last_good_date(self):
        self.connected(); self.tool("run"); self.tool("drill")
        good = self.status()
        for p in (self.repo/"data").rglob("*"):
            if p.is_file():
                p.chmod(0o600)
                b = bytearray(p.read_bytes()); b[len(b)//3] ^= 255; p.write_bytes(b)
        self.tool("drill",ok=False)
        s = self.status()
        self.assertEqual(s["restore"]["result"],"error")
        self.assertEqual(s["last_success_at"],good["last_success_at"])

    @unittest.skipUnless(RESTIC,"restic is not installed")
    def test_wrong_password_and_damaged_source_fail(self):
        self.connected()
        self.db.write_bytes(b"not a database"*500)
        self.tool("run",ok=False)
        self.assertEqual(json.loads(self.restic("snapshots","--json")) or [],[])
        self.password.write_text("other")
        self.tool("run",ok=False)

    @unittest.skipUnless(RESTIC,"restic is not installed")
    def test_same_disk_is_refused_unless_allowed(self):
        self.connected()
        self.settings()
        self.assertIn("same disk",self.tool("run",ok=False))

    @unittest.skipUnless(RESTIC,"restic is not installed")
    def test_only_one_run_at_a_time(self):
        import fcntl
        self.connected()
        (self.dir/"state").mkdir()
        with open(self.dir/"state/lock","w") as f:
            fcntl.flock(f,fcntl.LOCK_EX)
            self.assertIn("already running",self.tool("run",ok=False))

@unittest.skipIf(sys.platform=="win32","Linux host tool")
class Folders(unittest.TestCase):
    """Restoring included folders, without restic and without needing root."""
    def setUp(self):
        sys.path.insert(0,str(HERE)); import backup
        self.b = backup
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.dir = Path(d.name)
        self.app = self.dir/"app"; (self.app/"sub").mkdir(parents=True); (self.app/"sub"/"a.txt").write_text("synthetic"); (self.app/"link").symlink_to("/nowhere")
        os.mkfifo(self.app/"pipe")
        (self.dir/"state").mkdir(); self.copy = self.dir/"copy"; self.copy.mkdir()
        (self.dir/"c.json").write_text(json.dumps(dict(repository="none:",password_file="p",state=str(self.dir/"state"),database="x",include={"app":str(self.app)})))
        self.tool = backup.Tool(self.dir/"c.json"); self.tool.ready = lambda:None
        self.owners = self.tool.extras(self.copy/"extra")[1]
        (self.copy/"atlas.db").write_bytes(b"db")
        self.tool.newest = lambda d:(self.copy/"atlas.db",{},self.owners)
        self.tool.reopen = lambda src,dest:shutil.copy(src,dest)
        self.dest = self.dir/"back.db"; self.folders = self.dir/"back.db-folders"

    def test_large_files_are_checked_without_being_held_in_memory(self):
        big = self.dir/"big"; big.mkdir(); (big/"file").write_bytes(bytes(30<<20))
        with closing(sqlite3.connect(self.dir/"big.db")) as c, c: c.execute("CREATE TABLE tasks(x)"); c.execute("INSERT INTO tasks VALUES(zeroblob(?))",(30<<20,))
        tracemalloc.start(); self.addCleanup(tracemalloc.stop)
        self.b.hashes(big); self.b.facts(self.dir/"big.db")
        self.assertLess(tracemalloc.get_traced_memory()[1],5<<20)
    def test_the_copy_is_streamed_out_of_the_container_in_pieces(self):
        self.assertNotIn(".read())",self.b.STREAM)
    def test_owners_are_recorded_for_what_is_copied(self):
        me = [os.getuid(),self.app.stat().st_gid]
        self.assertEqual(self.owners,{n:me for n in ("app","app/sub","app/link","app/sub/a.txt")})
    def test_restore_gives_every_file_its_owner_back(self):
        self.owners = {n:[1000+i,2000+i] for i,n in enumerate(sorted(self.owners))}
        given = {}
        with patch.object(self.b.os,"geteuid",lambda:0), patch.object(self.b.os,"lchown",lambda p,u,g:given.update({Path(p).relative_to(self.folders).as_posix():[u,g]})):
            self.tool.restore(self.dest)
        self.assertEqual(given,self.owners)
    def test_a_restore_that_cannot_set_owners_says_so(self):
        self.owners = {n:[1000,2000] for n in self.owners}
        with patch.object(self.b.os,"geteuid",lambda:1): self.assertIn("run it as root",self.tool.restore(self.dest))
    def test_a_copy_from_before_owners_were_recorded_still_restores(self):
        self.owners = None
        self.assertIn("does not record who owned",self.tool.restore(self.dest)); self.assertTrue((self.folders/"app/sub/a.txt").is_file())
    def test_a_failed_folder_copy_can_be_tried_again(self):
        real = shutil.copytree
        def half(src,dst,*a,**kw):
            if Path(src).name=="extra": Path(dst,"partly").write_text("x"); raise OSError("synthetic: disk full")
            return real(src,dst,*a,**kw)
        with patch.object(self.b.shutil,"copytree",half), self.assertRaisesRegex(OSError,"disk full"): self.tool.restore(self.dest)
        self.assertEqual((self.dest.exists(),self.folders.exists()),(False,False))
        with patch.object(self.b.os,"geteuid",lambda:0), patch.object(self.b.os,"lchown",side_effect=PermissionError(1,"not permitted")), self.assertRaisesRegex(self.b.Problem,"Linux disk"): self.tool.restore(self.dest)
        self.assertEqual((self.dest.exists(),self.folders.exists()),(False,False))
        self.tool.restore(self.dest); self.assertTrue(self.dest.is_file() and self.folders.is_dir())
    def test_a_failure_never_removes_what_was_already_there(self):
        self.dest.write_text("mine")
        with self.assertRaises(self.b.Problem): self.tool.restore(self.dest)
        self.assertEqual(self.dest.read_text(),"mine"); self.dest.unlink()
        # The folder appears while the database is being written.
        def late(src,dest): shutil.copy(src,dest); self.folders.mkdir(); (self.folders/"keep").write_text("mine")
        self.tool.reopen = late
        with self.assertRaises(OSError): self.tool.restore(self.dest)
        self.assertEqual((self.dest.exists(),(self.folders/"keep").read_text()),(False,"mine"))

@unittest.skipIf(sys.platform=="win32","Linux host tool")
class Secrets(unittest.TestCase):
    def test_a_copy_with_a_trigger_or_a_view_is_not_restored(self):
        sys.path.insert(0,str(HERE)); sys.path.insert(0,str(HERE.parent/"atlas")); import backup, recovery
        for add in ("CREATE TRIGGER made_up AFTER INSERT ON audit BEGIN SELECT 1; END","CREATE VIEW made_up AS SELECT 1"):
            with tempfile.TemporaryDirectory() as d:
                src,dest = Path(d)/"copy.db",Path(d)/"new.db"; c = sqlite3.connect(src)
                for t in recovery.REQUIRED: c.execute(f'CREATE TABLE "{t}"(x)')
                c.execute(add); c.commit(); c.close()
                with self.assertRaisesRegex(ValueError,"trigger or a view"): backup.Tool.reopen(None,src,dest)
                self.assertFalse(dest.exists())
    def test_errors_never_repeat_a_repository_password(self):
        import types; sys.path.insert(0,str(HERE)); import backup
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            repo = "rest:https://cole:hunter2@backup.example/atlas"
            config = Path(d)/"c.json"; config.write_text(json.dumps(dict(repository=repo,password_file=d+"/p",state=d+"/s",database=d+"/x.db")))
            tool = backup.Tool(config)
            for said in (f"Fatal: unable to open {repo}: refused","Fatal: Get https://cole:hunter2@backup.example/atlas/config: EOF"):
                with patch.object(backup.subprocess,"run",lambda *a,**k:types.SimpleNamespace(returncode=1,stderr=said,stdout="")), self.assertRaises(backup.Problem) as e: tool.restic("check")
                self.assertNotIn("hunter2",str(e.exception)); self.assertIn("backup.example",str(e.exception))

if __name__=="__main__": unittest.main()
