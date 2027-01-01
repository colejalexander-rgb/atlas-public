"""The copy in Google Drive on made-up databases. A folder stands in for Google Drive. With rclone installed the same tests
run through it, otherwise through a small stand-in for the few commands used. Nothing here has talked to Google."""
import io, json, os, shutil, sqlite3, subprocess, sys, tempfile, threading, unittest, time, urllib.error, urllib.request
from contextlib import closing, redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import desktop_backup as b, drive_copy as g, offsite_backup as o
import reporter

def stand_in(place,command,*args):
    args = [a for a in args if not str(a).startswith("--") and a!="MD5"]
    if command=="mkdir": Path(args[0]).mkdir(parents=True,exist_ok=True)
    elif command=="copyto": shutil.copyfile(args[0],args[1])
    elif command=="deletefile": Path(args[0]).unlink()
    elif command=="lsjson":
        if not Path(args[0]).is_dir(): raise o.Refused(g.NO_FOLDER,"directory not found")
        return json.dumps([dict(Name=p.name,Size=p.stat().st_size,Hashes=dict(md5=g.md5(p))) for p in Path(args[0]).iterdir()])
    return ""

FILL = """
import os,sys,warnings;warnings.simplefilter('ignore')
sys.path.insert(0,sys.argv[1]);os.environ['ATLAS_DB']=sys.argv[2]
from app import db
with db() as c: c.execute("INSERT INTO tasks(id,title) VALUES('a','Synthetic')")
"""

@unittest.skipIf(sys.platform=="win32","Linux host tool")
class Drive(unittest.TestCase):
    rclone = staticmethod(stand_in)
    @classmethod
    def setUpClass(cls):
        d = tempfile.TemporaryDirectory(); cls.addClassCleanup(d.cleanup); cls.made = Path(d.name)/"atlas.db"
        subprocess.run([sys.executable,"-c",FILL,str(Path(b.recovery.__file__).parent),str(cls.made)],check=True)
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.dir = Path(d.name)
        self.live,self.to,self.home,self.cloud = (self.dir/n for n in ("live.db","copies","state/drive","cloud"))
        shutil.copy(self.made,self.live); self.home.mkdir(parents=True,mode=0o700); self.to.mkdir(mode=0o700)
        self.time = datetime(2027,1,10,9,tzinfo=timezone.utc); self.said = None
        fakes = [(b,"now",lambda:self.time),(g,"now",lambda:self.time),(b,"fetch",lambda into:shutil.copy(self.live,into)),(g,"PLACE",str(self.cloud))]
        if self.rclone: fakes.append((g.Place,"rclone",self.rclone))
        for where,name,fake in fakes:
            p = patch.object(where,name,fake); p.start(); self.addCleanup(p.stop)
    def copy(self):
        with redirect_stdout(io.StringIO()): self.assertEqual(0,b.main(["run",str(self.to)]))
        return b.newest(self.to).name
    def go(self,*args,code=0):
        out = io.StringIO()
        with redirect_stdout(out): got = g.main([*map(str,args),"--home",str(self.home)])
        self.assertEqual(code,got,out.getvalue()); self.said = json.loads(out.getvalue()); return self.said
    def send(self,**kw): return self.go("run",self.to,**kw)
    def status(self): return json.loads((self.home.parent/"status.json").read_text())
    def there(self): return sorted(p.name for p in self.cloud.glob("*.db"))

    def test_a_copy_counts_once_the_other_side_lists_it_and_can_be_brought_back(self):
        name = self.copy(); before = {p:p.read_bytes() for p in self.to.iterdir()}
        self.send(); self.assertEqual([name],self.there()); self.assertEqual(before,{p:p.read_bytes() for p in self.to.iterdir()})
        s = self.status(); self.assertEqual(("success",self.time.isoformat(),3,None),(s["last_attempt"],s["last_success_at"],s["target_hours"],s["restore"]))
        self.assertTrue(self.go("drill")["matches"]); self.assertEqual("success",self.status()["restore"]["result"])
        shutil.rmtree(self.to); self.go("fetch",self.dir/"back"); self.assertEqual(name,b.unchanged(self.dir/"back")[0].name)
    def test_what_does_not_arrive_whole_is_not_believed_and_the_last_good_time_ages(self):
        self.copy(); self.send(); first = self.time
        self.time += timedelta(hours=5); self.copy()
        def broken(place,command,*args):
            done = (self.rclone or self.real)(place,command,*args)
            if command=="copyto" and str(args[-1]).endswith(".db"): Path(args[-1]).write_bytes(b"cut")
            return done
        self.real = g.Place.rclone
        with patch.object(g.Place,"rclone",broken): self.send(code=1)
        self.assertIn("did not arrive whole",self.said["error"]); self.assertEqual(first.isoformat(),self.status()["last_success_at"])
        self.send(); self.assertEqual(self.time.isoformat(),self.status()["last_success_at"])
    def test_a_copy_removed_on_the_other_side_is_sent_again(self):
        name = self.copy(); self.send()
        for p in self.cloud.iterdir(): p.unlink()
        self.send(); self.assertEqual([name],self.there())
    def test_no_copy_and_no_connection_are_failures(self):
        self.send(code=1); self.assertEqual(("error",None),(self.status()["last_attempt"],self.status()["last_success_at"]))
        with patch.object(g,"PLACE","atlas-drive:AtlasCopies"):
            self.copy()
            with patch.object(g.Place,"rclone",self.real_rclone): self.send(code=1)
        self.assertIn("not connected",self.said["error"])
    real_rclone = staticmethod(g.Place.rclone)
    def test_a_day_keeps_its_newest_copy_and_strangers_files_stay(self):
        self.cloud.mkdir(); (self.cloud/"notes.txt").write_text("mine")
        for day,hour in ((0,1),(0,2),(1,1),(1,2),(1,3)):
            self.time = datetime(2027,1,10+day,hour,tzinfo=timezone.utc); self.copy(); self.send()
        self.assertEqual(["atlas-20270110-020000.db","atlas-20270111-030000.db"],self.there())
        self.assertEqual(5,len(list(self.cloud.iterdir())))
    def test_a_much_smaller_copy_is_told_and_removes_nothing_older(self):
        self.copy(); self.send(); old = self.there()
        big = self.cloud/old[0]; big.write_bytes(big.read_bytes()+bytes(big.stat().st_size))
        self.time += timedelta(hours=1); self.copy(); self.assertTrue(self.send()["smaller"])
        self.assertEqual(2,len(self.there())); self.assertEqual("error",self.status()["last_attempt"])
    def test_a_real_shrink_is_accepted_once(self):
        self.copy(); self.send(); big = self.cloud/self.there()[0]; big.write_bytes(big.read_bytes()+bytes(big.stat().st_size))
        self.time += timedelta(hours=1); self.copy(); self.assertTrue(self.send()["smaller"])
        self.assertFalse(self.go("run",self.to,"--accept-smaller")["smaller"])
        self.time += timedelta(hours=1); self.copy(); self.assertFalse(self.send()["smaller"])
    def test_a_fuller_copy_stays_when_an_app_lost_its_records(self):
        p = patch.object(b.recovery,"APPS",{"made-up":{"tasks"}}); p.start(); self.addCleanup(p.stop)
        with closing(sqlite3.connect(self.live)) as c:
            c.executemany("INSERT INTO tasks(id,title) VALUES(?,'Synthetic')",[(str(i),) for i in range(40)]); c.commit()
        full = self.copy(); self.send()
        with closing(sqlite3.connect(self.live)) as c: c.execute("DELETE FROM tasks"); c.commit()
        self.time += timedelta(hours=1); self.copy(); self.send(); self.assertIn(full,self.there())
    def test_copies_that_others_can_read_are_not_sent(self):
        self.copy(); self.to.chmod(0o755); self.send(code=1); self.assertIn("chmod",self.said["error"]); self.assertEqual([],self.there())
    def test_a_trial_elsewhere_changes_no_status(self):
        self.copy(); self.go("run",self.to,"--repository",self.dir/"elsewhere")
        self.assertFalse((self.home.parent/"status.json").exists()); self.assertFalse((self.home/"log.jsonl").exists())
    def test_an_old_or_failed_restore_test_is_not_called_tested(self):
        self.copy(); self.send(); self.go("drill")
        self.time += timedelta(days=4); self.copy(); self.send(); self.assertEqual("error",self.status()["restore"]["result"])
        self.go("drill"); self.assertEqual("success",self.status()["restore"]["result"])
        with patch.object(b,"drill",lambda folder:b.fail("no")): self.go("drill",code=1)
        self.assertEqual("error",self.status()["restore"]["result"])
    def test_status_is_what_the_linux_reporter_reads(self):
        self.copy(); self.send(); self.go("drill"); part = reporter.backup(self.home.parent/"status.json")
        self.assertEqual(("success",self.time.isoformat(),3,True),(part["result"],part["completed_at"],part["target_hours"],part["restore_verified"]))
    def test_an_ended_sign_in_is_said_as_that_until_the_next_one(self):
        self.copy(); self.send(); (self.home/"signin.json").write_text(json.dumps(dict(at=self.time.isoformat(),days=7,chosen=None)))
        self.send(); self.assertEqual(dict(ends_at=(self.time+timedelta(days=7)).isoformat(),ended=False),self.status()["sign_in"])
        self.time += timedelta(days=7,hours=1); self.copy()
        with patch.object(g.Place,"rclone",lambda *a:(_ for _ in ()).throw(o.Refused(1,g.AGAIN+" (rclone mkdir)"))): self.send(code=1)
        self.assertTrue(self.status()["sign_in"]["ended"])
        part = reporter.backup(self.home.parent/"status.json"); self.assertTrue(part["sign_in_ended"]); self.assertTrue(part["sign_in_ends"])
        # Signing in again sends nothing yet, and a run that fails for another reason proves nothing.
        with patch.object(g.Place,"rclone",lambda *a:(_ for _ in ()).throw(o.Refused(1,"no network"))): self.send(code=1)
        self.assertTrue(self.status()["sign_in"]["ended"])
        (self.home/"signin.json").write_text(json.dumps(dict(at=(self.time-timedelta(days=7,hours=1)).isoformat(),days=7,chosen=None)))
        self.send(); self.assertFalse((self.status()["sign_in"] or {}).get("ended",False))
        # Copies that still arrive long after the end show that the number of days was wrong.
        self.time += timedelta(hours=3); self.copy(); self.send(); self.assertIsNone(self.status()["sign_in"])
        self.assertNotIn("sign_in_ended",reporter.backup(self.home.parent/"status.json"))
    def test_no_timer_runs_programs_that_others_can_change(self):
        with patch.object(g,"others_can_change",lambda code:True),redirect_stdout(io.StringIO()) as out:
            self.assertEqual(1,g.main(["units",str(self.dir/"u"),"--copies","/srv/atlas-backup"]))
        self.assertIn("as root",out.getvalue()); self.assertFalse((self.dir/"u").exists())
    def test_the_schedule_files_run_the_copy_then_the_sending(self):
        with patch.object(g,"others_can_change",lambda code:False),redirect_stdout(io.StringIO()): self.assertEqual(0,g.main(["units",str(self.dir/"u"),"--copies","/srv/atlas-backup"]))
        text = (self.dir/"u/atlas-drive-copy.service").read_text()
        self.assertLess(text.index("desktop_backup.py run /srv/atlas-backup"),text.index("drive_copy.py run /srv/atlas-backup"))
        self.assertIn("UMask=0077",text); self.assertEqual(4,len(list((self.dir/"u").iterdir())))

@unittest.skipIf(sys.platform=="win32","Linux host tool")
class SignIn(unittest.TestCase):
    """Against a pretend Google. The wait for the browser is real, on this computer only."""
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.home = Path(d.name)/"state/drive"
        self.token = dict(access_token="made-up-access",refresh_token="made-up-refresh",expires_in=3600); self.about = (200,"{}"); self.asked = []
        def google(url,form=None,bearer=None):
            self.asked.append((url,form))
            return (200,json.dumps(self.token)) if url==g.TOKEN else self.about
        for where,name,fake in ((g,"start_copy",lambda:None),(g,"google",google),(g,"browser",lambda url,state:"made-up-code"),(g.getpass,"getpass",lambda p:"made-up-secret-123")):
            p = patch.object(where,name,fake); p.start(); self.addCleanup(p.stop)
    def go(self,code=0,typed="made-up-client.apps.googleusercontent.com",more=()):
        out = io.StringIO()
        with patch("builtins.input",lambda p:typed),redirect_stdout(out): got = g.main(["connect","--home",str(self.home),*more])
        self.assertEqual(code,got,out.getvalue()); self.assertNotIn("made-up-secret",out.getvalue()); self.assertNotIn("made-up-refresh",out.getvalue())
        return json.loads(out.getvalue())
    def test_the_sign_in_is_kept_for_the_owner_alone_and_asks_only_for_its_own_files(self):
        self.assertTrue(self.go()["connected"]); conf = self.home/"rclone.conf"
        self.assertEqual(0o600,conf.stat().st_mode&0o777); self.assertIn("scope = drive.file",conf.read_text())
        self.assertTrue(self.asked[0][1]["code_verifier"])
        self.assertTrue(self.go(typed="")["connected"])      # again: nothing is typed, the same client is used
        self.assertEqual("made-up-client.apps.googleusercontent.com",self.asked[-2][1]["client_id"])
    def kept(self): return json.loads((self.home/"signin.json").read_text())
    def test_how_long_a_sign_in_lasts_is_googles_answer_unless_the_owner_chose(self):
        said = self.go(); self.assertIsNone(said["sign_in_ends"]); self.assertIn("no reminder",said["note"])      # Google names no end
        self.token["refresh_token_expires_in"] = 604799
        self.assertTrue(self.go()["sign_in_ends"]); self.assertEqual((7,None),(self.kept()["days"],self.kept()["chosen"]))
        self.go(more=["--days","3"]); self.go(); self.assertEqual(3,self.kept()["days"])
    def test_the_secret_is_asked_for_only_when_a_new_one_is_wanted(self):
        self.go()
        with patch.object(g.getpass,"getpass",lambda p:self.fail("asked")): self.go(typed="")
        self.go(more=["--new-secret"])
    def test_the_date_of_an_earlier_sign_in_can_be_noted(self):
        def note(*words,code=0):
            out = io.StringIO()
            with redirect_stdout(out): got = g.main(["signed-in","--home",str(self.home),*words])
            self.assertEqual(code,got,out.getvalue()); return json.loads(out.getvalue())
        note("--at","2026-01-01 12:24",code=1); self.go()
        self.assertTrue(note("--at","2026-01-01T12:24:00-06:00")["sign_in_ends"])
        self.assertEqual(("2026-01-01T18:24:00+00:00",7),(self.kept()["at"],self.kept()["days"]))
        note("--at","soon",code=1); note("--at","2999-01-01",code=1)
    def test_an_api_that_is_off_is_said_plainly(self):
        self.about = (403,'{"reason": "accessNotConfigured"}')
        self.assertIn("API is off",self.go(code=1)["error"]); self.assertTrue((self.home/"rclone.conf").is_file())
    def test_a_refused_or_mistyped_client_leaves_nothing(self):
        self.assertIn("Nothing was changed",self.go(code=1,typed="x\ny = z")["error"])
        self.token = {}; self.go(code=1); self.assertFalse((self.home/"rclone.conf").exists())

class Start(unittest.TestCase):
    def test_a_copy_is_asked_for_only_where_the_hourly_timer_is_on(self):
        for code,want in ((3,["is-active"]),(0,["is-active","start"])):
            asked = []
            def run(command,**kw): asked.append(command[1]); return subprocess.CompletedProcess(command,code)
            with patch.object(g.subprocess,"run",run): g.start_copy()
            self.assertEqual(want,asked)

class Browser(unittest.TestCase):
    def test_only_the_answer_with_our_state_is_taken(self):
        seen = []
        def visit():
            for q in ("state=other&code=bad","state=ours&code=good"):
                for _ in range(50):
                    try: urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{g.PORT}/?{q}",timeout=5); break
                    except urllib.error.HTTPError as e: seen.append(e.code); break
                    except OSError: time.sleep(.1)
        with patch.object(g,"PORT",53699):
            t = threading.Thread(target=visit); t.start()
            with redirect_stdout(io.StringIO()): self.assertEqual("good",g.browser("http://example.invalid","ours"))
            t.join()
        self.assertEqual([404],seen)

@unittest.skipUnless(shutil.which("rclone"),"rclone is not installed")
@unittest.skipIf(sys.platform=="win32","Linux host tool")
class Real(Drive):
    rclone = None

if __name__=="__main__": unittest.main()
