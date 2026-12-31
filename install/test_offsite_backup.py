"""The encrypted copy on made-up databases. With restic and rclone installed the whole way is real, except that rclone keeps
its files in a local folder instead of Google Drive. Nothing here has talked to Google or run on Windows."""
import io, json, os, shutil, sqlite3, subprocess, sys, tempfile, unittest
from contextlib import closing, redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import desktop_backup as b, offsite_backup as o

PASSWORD = "made-up words for this test only"
SECRET = "Synthetic-private-marker"
TOOLS = shutil.which("restic") and shutil.which("rclone")

class Case(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = tempfile.TemporaryDirectory(); cls.addClassCleanup(d.cleanup); cls.made = Path(d.name)/"atlas.db"
        subprocess.run([sys.executable,"-c",FILL,str(Path(b.recovery.__file__).parent),str(cls.made),SECRET],check=True)
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.dir = Path(d.name)
        self.live,self.to,self.home,self.cloud = (self.dir/n for n in ("live.db","copies","home","cloud"))
        shutil.copy(self.made,self.live)
        self.home.mkdir(mode=0o700); self.cloud.mkdir(); self.said = None
        self.time = datetime(2026,12,30,9,tzinfo=timezone.utc)
        for where,name,fake in ((b,"now",lambda:self.time),(b,"fetch",lambda into:shutil.copy(self.live,into)),(o,"PLACE",f"rclone:atlas-drive:{self.cloud}/AtlasEncrypted")):
            p = patch.object(where,name,fake); p.start(); self.addCleanup(p.stop)
    def connect(self):
        conf = self.home/"rclone.conf"; conf.write_text("[atlas-drive]\ntype = local\n"); conf.chmod(0o600)
    def copy(self):
        with redirect_stdout(io.StringIO()): self.assertEqual(0,b.main(["run",str(self.to)]))
    def go(self,*args,typed=(),code=0):
        out,answers = io.StringIO(),iter(typed)
        with redirect_stdout(out), patch.object(o.getpass,"getpass",lambda prompt:next(answers)): got = o.main([*map(str,args),"--home",str(self.home)])
        self.assertEqual(code,got,out.getvalue()); self.assertNotIn(PASSWORD,out.getvalue())
        self.said = json.loads(out.getvalue()) if out.getvalue().startswith("{") else {}
        return self.said
    def log(self): return [json.loads(l) for l in (self.home/"log.jsonl").read_text().splitlines()]

FILL = """
import os,sys,warnings;warnings.simplefilter('ignore')
sys.path.insert(0,sys.argv[1]);os.environ['ATLAS_DB']=sys.argv[2]
from app import db
with db() as c:
    c.execute("INSERT INTO tasks(id,title) VALUES('a',?)",(sys.argv[3],))
    c.execute("INSERT INTO identities VALUES('phone','x','read',0)")
"""

@unittest.skipUnless(TOOLS,"restic and rclone are not installed")
@unittest.skipIf(sys.platform=="win32","The stand-in for Google Drive needs a Linux path")
class Real(Case):
    def setUp(self):
        super().setUp(); self.connect(); self.copy(); self.go("init",typed=[PASSWORD,PASSWORD])
        self.place = self.cloud/"AtlasEncrypted"
    def files(self): return [p for p in self.place.rglob("*") if p.is_file()]
    def test_a_new_computer_gets_everything_back_from_the_copy_and_the_password_alone(self):
        self.go("run",self.to); whole = b.facts(self.live)["counts"]
        # As downloaded from the website: a plain folder, without the empty ones. Everything else is lost.
        saved = self.dir/"downloaded"
        for p in self.files(): (saved/p.relative_to(self.place)).parent.mkdir(parents=True,exist_ok=True); shutil.copy(p,saved/p.relative_to(self.place))
        for gone in (self.to,self.home,self.cloud): shutil.rmtree(gone)
        self.live.unlink()
        self.go("fetch",self.dir/"back","--repository",saved,"--ask",typed=[PASSWORD]); given = []
        def put(path):
            with closing(sqlite3.connect(path)) as c: given.append((b.facts(path)["counts"],c.execute("SELECT title FROM tasks").fetchall(),c.execute("SELECT revoked FROM identities").fetchall()))
        with patch.object(b,"put",put), patch.object(b,"running",lambda:False), redirect_stdout(io.StringIO()): self.assertEqual(0,b.main(["restore",str(self.dir/"back")]))
        (counts,tasks,out), = given
        self.assertEqual(([(SECRET,)],[(1,)]),(tasks,out)); self.assertEqual(whole["tasks"],counts["tasks"]); self.assertEqual(set(whole),set(counts))
        with patch.object(b,"fetch",None): self.go("fetch",self.dir/"again","--repository",saved,"--ask",typed=["another password altogether"],code=1)
        self.assertIn("does not open",self.said["error"]); self.assertFalse((self.dir/"again").exists())
    def test_nothing_readable_leaves_the_computer(self):
        self.go("run",self.to); self.assertIn(SECRET.encode(),b.newest(self.to).read_bytes()); self.assertTrue(self.files())
        for p in self.files():
            for word in (SECRET,"SQLite format","atlas-2026","tasks",PASSWORD): self.assertNotIn(word.encode(),p.read_bytes()); self.assertNotIn(word,p.name)
    def test_the_same_copy_is_sent_once_and_the_folder_of_copies_is_not_touched(self):
        before = {p:p.read_bytes() for p in self.to.iterdir()}
        self.go("run",self.to); there = self.files(); self.go("run",self.to); self.go("run",self.to)
        self.assertEqual((there,before,1),(self.files(),{p:p.read_bytes() for p in self.to.iterdir()},len(self.log())))
        self.go("drill"); self.assertTrue(self.said["matches"]); self.assertEqual(before,{p:p.read_bytes() for p in self.to.iterdir()})
    def test_only_the_days_and_weeks_to_keep_stay(self):
        real = o.Place.restic
        def sending(place,*args,**kw): return "" if args[0] in ("unlock","forget","check") else real(place,*args,**kw)
        for step in range(12):
            self.time += timedelta(days=1 if step>7 else 4); self.copy()
            if step<11:
                with patch.object(o.Place,"restic",sending): self.go("run",self.to)
        self.assertEqual(11,len(self.go("status")["copies"])); self.go("run",self.to); kept = self.go("status")["copies"]
        self.assertEqual([p.name for p in b.copies(self.to)],kept,"the same ones as on the second disk"); self.assertLess(len(kept),11)
        older = kept[-1]; self.go("fetch",self.dir/"older","--copy",older); self.assertEqual(older,b.newest(self.dir/"older").name)
        self.go("fetch",self.dir/"older",code=1); self.assertIn("already holds",self.said["error"])
        self.go("fetch",self.dir/"none","--copy","atlas-20200101-000000.db",code=1); self.assertFalse((self.dir/"none").exists())
    def test_a_damaged_encrypted_file_fails_the_test(self):
        self.go("run",self.to); self.go("drill"); self.assertTrue(o.healthy(self.home))
        big = max(self.files(),key=lambda p:p.stat().st_size); data = bytearray(big.read_bytes()); data[len(data)//2] ^= 1
        big.chmod(0o600); big.write_bytes(data)
        self.go("drill",code=1); self.assertFalse(o.healthy(self.home))
    def test_a_missing_destination_fails_and_is_made_up_for(self):
        self.go("run",self.to); self.time += timedelta(days=1); self.copy(); self.cloud.rename(self.dir/"away")
        self.go("run",self.to,code=1); self.assertFalse(self.log()[-1]["ok"]); self.assertFalse(self.cloud.exists())
        (self.dir/"away").rename(self.cloud); self.go("run",self.to); self.assertEqual(2,len(self.go("status")["copies"]))
    def test_a_run_cut_off_after_sending_is_finished_the_next_time(self):
        def cut(place,*args,**kw):
            if args[0]=="forget": raise RuntimeError("cut off")
            return real(place,*args,**kw)
        real = o.Place.restic
        with patch.object(o.Place,"restic",cut): self.go("run",self.to,code=1)
        self.go("run",self.to); self.assertEqual([False,True],[l["ok"] for l in self.log()]); self.assertEqual(1,len(self.go("status")["copies"]))
    def test_a_copy_that_arrived_in_part_is_sent_again_and_never_counts(self):
        real,src = o.Place.restic,b.newest(self.to); place = o.Place(o.PLACE,self.home)
        for lost in (src,src.with_suffix(".json")):
            data = lost.read_bytes()
            def losing(place,*args,**kw):
                if args[0]=="backup": lost.unlink()      # gone between the check and the sending
                return real(place,*args,**kw)
            with patch.object(o.Place,"restic",losing): self.go("run",self.to,code=1)
            lost.write_bytes(data); self.assertEqual([],place.copies())
        self.assertEqual([False]*2,[c[3] for c in place.there()]); self.assertFalse(o.healthy(self.home))
        self.go("run",self.to); self.assertEqual([True],[c[3] for c in place.there()]); self.go("drill")
    def test_a_killed_run_is_finished_though_an_older_one_was_fine(self):
        self.go("run",self.to); self.time += timedelta(days=1); self.copy(); real = o.Place.restic
        class Killed(BaseException): pass
        def kill(place,*args,**kw):
            if args[0]=="forget": raise Killed
            return real(place,*args,**kw)
        with patch.object(o.Place,"restic",kill), self.assertRaises(Killed): self.go("run",self.to)
        self.assertEqual(1,len(self.log())); self.go("run",self.to); self.assertEqual(b.newest(self.to).name,self.log()[-1]["copy"])
    def test_a_copy_from_the_future_does_not_stop_the_others(self):
        self.time += timedelta(days=700); self.copy(); ahead = b.newest(self.to).name; self.go("run",self.to)
        self.time -= timedelta(days=699); self.copy(); self.go("run",self.to); self.assertNotEqual(ahead,self.said["copy"]); right = self.said["copy"]
        self.assertTrue(o.healthy(self.home)); self.assertEqual(right,self.go("status")["copy"]); self.assertEqual(right,self.go("drill")["copy"])
    def test_a_new_copy_pushed_out_by_later_dates_is_not_called_arrived(self):
        self.go("run",self.to); real = o.Place.copies; gone = b.newest(self.to).name; asked = []
        def copies(place):
            asked.append(1); return [c for c in real(place) if len(asked)<2 or c[0]!=gone]
        (self.home/"log.jsonl").unlink()      # so that the run goes on to the end
        with patch.object(o.Place,"copies",copies): self.go("run",self.to,code=1)
        self.assertIn("pushed out",self.said["error"]); self.assertFalse(o.healthy(self.home))
    def test_a_damaged_copy_is_never_sent(self):
        with open(b.newest(self.to),"ab") as f: f.write(b"x")
        self.go("run",self.to,code=1); self.go("status",code=1); self.assertIn("no finished copy",self.said["error"])
    def test_a_second_computer_connects_to_the_same_copies(self):
        self.go("run",self.to); (self.home/"password").unlink()
        self.go("init",typed=["a wrong password that is long"],code=1); self.assertFalse((self.home/"password").exists())
        self.go("init",typed=[PASSWORD]); self.assertIn("already there",self.said["set_up"]); self.assertEqual(1,len(self.go("status")["copies"]))
        self.go("init",typed=[PASSWORD],code=1); self.assertEqual(PASSWORD,(self.home/"password").read_text())
    def test_settings_of_another_restic_do_not_lead_a_copy_elsewhere(self):
        with patch.dict(os.environ,{"RESTIC_REPOSITORY":str(self.dir/"elsewhere"),"RESTIC_PASSWORD_COMMAND":"false","RCLONE_CONFIG":str(self.dir/"none")}): self.go("run",self.to)
        self.assertTrue(self.files()); self.assertFalse((self.dir/"elsewhere").exists())

class Rules(Case):
    """What holds before restic is ever started."""
    def setUp(self):
        super().setUp(); self.calls = []
        def restic(place,*args,cwd=None):
            self.calls.append(args[0])
            if args[0]=="cat": raise o.Refused(o.NO_PLACE,"nothing there")
            return "[]"
        p = patch.object(o.Place,"restic",restic); p.start(); self.addCleanup(p.stop)
    def test_the_password_is_long_typed_twice_and_saved_for_you_alone(self):
        self.go("init",typed=["short"],code=1); self.assertEqual([],self.calls)
        self.go("init",typed=["caf\u00e9 "*6],code=1); self.assertIn("plain letters",self.said["error"])
        self.go("init",typed=["\x16"],code=1); self.assertIn("paste",self.said["error"])
        self.go("init",typed=[PASSWORD,PASSWORD+"x"],code=1); self.assertNotIn("init",self.calls); self.assertFalse((self.home/"password").exists())
        self.go("init",typed=[PASSWORD,PASSWORD]); self.assertEqual("init",self.calls[-1]); self.assertEqual(PASSWORD,(self.home/"password").read_text())
        if os.name!="nt": self.assertEqual(0o600,(self.home/"password").stat().st_mode & 0o777)
    def test_a_failed_set_up_leaves_no_password_behind(self):
        def broken(place,*args,**kw): raise o.Refused(o.NO_PLACE if args[0]=="cat" else 1,"no")
        with patch.object(o.Place,"restic",broken): self.go("init",typed=[PASSWORD,PASSWORD],code=1)
        self.assertFalse((self.home/"password").exists())
    @unittest.skipIf(os.name=="nt","Windows has no such mode. test_dns_reporter covers its access list")
    def test_files_that_others_can_read_are_refused(self):
        place = o.Place(o.PLACE,self.home); (self.home/"password").write_text(PASSWORD); (self.home/"password").chmod(0o644); self.connect()
        with self.assertRaisesRegex(RuntimeError,"Other users can read the backup password"): place.environment()
        (self.home/"password").chmod(0o600); (self.home/"rclone.conf").chmod(0o644)
        with self.assertRaisesRegex(RuntimeError,"Other users can read the Google Drive connection"): place.environment()
        (self.home/"rclone.conf").unlink()
        with self.assertRaisesRegex(RuntimeError,"not connected yet"): place.environment()
    def write(self,**line):
        with open(self.home/"log.jsonl","a") as f: f.write(json.dumps(line)+"\n")
    def test_status_hears_of_an_old_copy_and_a_failed_test(self):
        self.assertFalse(o.healthy(self.home)); self.write(at="2026-12-30 08:00 UTC",action="run",ok=True,made="2026-12-30T08:00:00+00:00"); self.assertTrue(o.healthy(self.home))
        self.write(at="2026-12-30 08:30 UTC",action="run",ok=False,error="no internet"); self.assertTrue(o.healthy(self.home),"one missed hour is no problem")
        self.write(at="2026-12-30 08:40 UTC",action="drill",ok=False); self.assertFalse(o.healthy(self.home))
        self.write(at="2026-12-30 08:50 UTC",action="drill",ok=True); self.assertTrue(o.healthy(self.home))
        with open(self.home/"log.jsonl","a") as f: f.write('{"cut off')
        self.time += timedelta(hours=47); self.assertTrue(o.healthy(self.home)); self.time += timedelta(hours=1,minutes=1); self.assertFalse(o.healthy(self.home))
    def test_status_hears_when_no_restore_was_tested_for_two_weeks(self):
        def run(): self.write(at="x",action="run",ok=True,copy="c",made=self.time.isoformat())
        run(); self.time += timedelta(days=13); run(); self.assertTrue(o.healthy(self.home)); self.time += timedelta(days=2); run(); self.assertFalse(o.healthy(self.home))
        self.write(at=f"{self.time:%Y-%m-%d %H:%M} UTC",action="drill",ok=True); self.assertTrue(o.healthy(self.home))
        self.time += timedelta(days=15); run(); self.assertFalse(o.healthy(self.home))
    def test_a_daily_task_tests_a_restore_once_a_week(self):
        self.write(at="2026-12-30 08:00 UTC",action="drill",ok=True); self.go("drill","--every","6.5"); self.assertEqual([],self.calls)
        self.time += timedelta(days=7); self.go("drill","--every","6.5",code=1); self.assertIn("check",self.calls)      # there is no copy, so it fails, and the next day tries again
        self.time += timedelta(hours=1); self.calls.clear(); self.go("drill","--every","6.5",code=1); self.assertIn("check",self.calls)
    def test_options_belong_to_their_action(self):
        for args in (["run"],["fetch"],["drill","x"],["run","x","--copy","y"],["run","x","--every","1"]):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit): o.main(args)

class Words(Case):
    def test_what_goes_wrong_is_said_in_words(self):
        (self.home/"password").write_text(PASSWORD); (self.home/"password").chmod(0o600)
        place = o.Place("folder",self.home)
        for code,said,wanted in ((1,b"oauth2: invalid_grant","rclone config reconnect atlas-drive:"),(12,b"x","does not open"),(10,b"x","no encrypted copies"),(1,b"disk full","disk full")):
            with patch.object(o,"program",lambda n:n), patch.object(o.subprocess,"run",lambda *a,**k:subprocess.CompletedProcess(a,code,b"",said)), self.assertRaisesRegex(o.Refused,wanted): place.restic("check")
        with patch.object(o.shutil,"which",lambda *a,**k:None), self.assertRaisesRegex(RuntimeError,"restic is not installed"): place.restic("check")

if __name__=="__main__": unittest.main()
