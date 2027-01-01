"""The desktop backup on made-up databases. No Docker is used."""
import io, json, os, shutil, sqlite3, subprocess, sys, tempfile, time, tracemalloc, unittest
from contextlib import closing, redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import desktop_backup as b
fetch = b.fetch      # setUp puts a pretend one in its place

class Backup(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        self.live,self.to = Path(d.name)/"live.db",Path(d.name)/"copies"
        with closing(sqlite3.connect(self.live)) as c, c:
            for t in b.recovery.REQUIRED: c.execute(f'CREATE TABLE "{t}"(x)')
            c.execute("DROP TABLE audit"); c.execute("CREATE TABLE audit(at,actor,action,result)")
            c.execute("DROP TABLE identities"); c.execute("CREATE TABLE identities(name,revoked)")
            c.execute("DROP TABLE attempts"); c.execute("CREATE TABLE attempts(outcome,evidence)")
            c.execute("DROP TABLE tasks"); c.execute("CREATE TABLE tasks(title,status,revision)"); c.execute("INSERT INTO tasks VALUES('Sample','ready',1)")
            c.execute("DROP TABLE worker_leases"); c.execute("CREATE TABLE worker_leases(status)")
            c.execute("DROP TABLE device_state"); c.execute("CREATE TABLE device_state(state,revision)")
        self.time = datetime(2026,12,30,9,tzinfo=timezone.utc)
        for name,fake in (("now",lambda:self.time),("fetch",lambda into:shutil.copy(self.live,into))):
            p = patch.object(b,name,fake); p.start(); self.addCleanup(p.stop)
    def go(self,action):
        with redirect_stdout(io.StringIO()): return b.main([action,str(self.to)])
    def test_a_copy_restores_with_the_same_counts(self):
        self.assertEqual((0,0,0),tuple(self.go(a) for a in ("run","drill","status")))
        self.assertEqual(["ok"]*2,["ok" if json.loads(l)["ok"] else "bad" for l in (self.to/"log.jsonl").read_text().splitlines()])
    def test_seven_days_and_four_weeks_stay_and_other_files_are_left_alone(self):
        self.to.mkdir(); (self.to/"mine.db").write_text("x"); (self.to/"atlas-20200101-000000.db").write_text("unfinished, so not ours to judge")
        for _ in range(60): self.go("run"); self.time += timedelta(hours=12)
        kept = [b.when(p) for p in b.copies(self.to)]
        self.assertEqual(7,len({t.date() for t in kept[:7]})); self.assertEqual(4,len({t.isocalendar()[:2] for t in kept})); self.assertLessEqual(len(kept),11)
        self.assertTrue((self.to/"mine.db").exists() and (self.to/"atlas-20200101-000000.db").exists())
    def test_the_copies_from_before_the_last_updates_stay(self):
        marked = []
        for _ in range(b.UPDATES+2): self.go("run"); b.mark(self.to); marked.append(b.newest(self.to)); self.time += timedelta(minutes=10); self.go("run"); self.time += timedelta(minutes=10)
        kept = b.copies(self.to); self.assertEqual(marked[-b.UPDATES:],[p for p in reversed(kept) if p in marked]); self.assertEqual(b.UPDATES+1,len(kept),"and the newest of the day")
        self.assertEqual(b.UPDATES,len(list(self.to.glob("*"+b.MARK))),"no mark outlives its copy"); self.assertEqual(0,self.go("drill"))
    def test_a_copy_from_the_future_is_not_the_newest(self):
        self.time += timedelta(days=400); self.go("run"); self.assertEqual(b.copies(self.to)[0],b.newest(self.to),"the only one"); ahead = b.copies(self.to)[0]; self.time -= timedelta(days=400)
        for _ in range(10): self.go("run"); self.time += timedelta(days=1)
        self.assertEqual(self.time-timedelta(days=1),b.when(b.newest(self.to))); self.assertEqual(0,self.go("status")); self.assertTrue(ahead.exists()); self.assertEqual(7,len(b.copies(self.to))-1,"it takes no other's place")
    def test_the_last_copy_from_before_a_loss_stays(self):
        """An Atlas that lost an app's records makes good copies too. They must not push out the last one that has them."""
        def shifts(n):
            with closing(sqlite3.connect(self.live)) as c, c: c.execute("CREATE TABLE IF NOT EXISTS gig_shifts(x)"); c.execute("DELETE FROM gig_shifts"); c.executemany("INSERT INTO gig_shifts VALUES(?)",[(i,) for i in range(n)])
        shifts(40); self.go("run"); self.time += timedelta(days=1); shifts(50); self.go("run"); full = b.newest(self.to); self.time += timedelta(days=1); shifts(20); self.go("run"); self.time += timedelta(days=1); shifts(3)
        for _ in range(60): self.go("run"); self.time += timedelta(days=1)
        self.assertEqual(full,b.copies(self.to)[-1]); self.assertLessEqual(len(b.copies(self.to)),13)
        with redirect_stdout(io.StringIO()): self.assertEqual((0,1),tuple(b.main(["drill",str(self.to),"--copy",name]) for name in (full.name,"atlas-20200101-000000.db")))
        given = []
        with patch.object(b,"put",lambda p:given.append(b.facts(p)["counts"]["gig_shifts"])), patch.object(b,"running",lambda:False), redirect_stdout(io.StringIO()): b.main(["restore",str(self.to),"--copy",full.name])
        self.assertEqual([50],given); shifts(30); self.go("run"); self.assertFalse(full.exists(),"no longer needed")
    def test_a_failed_run_keeps_the_last_copy(self):
        self.go("run"); before = b.copies(self.to); self.time += timedelta(hours=1)
        def broken(into): Path(into).write_bytes(b"not a database, though long enough to look like one"*50)
        def absent(into): raise RuntimeError("Atlas gave no copy")
        for bad in (broken,absent,lambda into:sqlite3.connect(into).close()):
            with patch.object(b,"fetch",bad): self.assertEqual(1,self.go("run"))
        self.assertEqual(before,b.copies(self.to)); self.assertEqual([],list(self.to.glob("unfinished-*"))); self.assertEqual(0,self.go("drill"))
    def test_a_changed_copy_fails_the_drill(self):
        self.go("run"); p = b.copies(self.to)[0]
        with closing(sqlite3.connect(p)) as c, c: c.execute("DELETE FROM tasks")
        self.assertEqual(1,self.go("drill"))
    def test_a_copy_with_a_trigger_or_a_view_is_not_restored(self):
        for add in ("CREATE TRIGGER made_up AFTER INSERT ON audit BEGIN SELECT 1; END","CREATE VIEW made_up AS SELECT 1"):
            with closing(sqlite3.connect(self.live)) as c, c: c.execute(add)
            self.go("run"); given = []
            with patch.object(b,"put",given.append), patch.object(b,"running",lambda:False): self.assertEqual((1,1),(self.go("restore"),self.go("drill")))
            self.assertEqual([],given); self.assertIn("trigger or a view",(self.to/"log.jsonl").read_text())
            with closing(sqlite3.connect(self.live)) as c, c: c.execute(f"DROP {add.split()[1]} made_up")
            self.time += timedelta(minutes=1)
    def test_a_restore_needs_a_stopped_atlas_and_a_good_copy(self):
        with closing(sqlite3.connect(self.live)) as c, c: c.execute("INSERT INTO identities VALUES('agent',0)")
        self.go("run"); given = []
        def put(path):
            with closing(sqlite3.connect(path)) as c: given.append((c.execute("SELECT * FROM identities").fetchall(),c.execute("SELECT title FROM tasks").fetchall()))
        with patch.object(b,"put",put):
            with patch.object(b,"running",lambda:True): self.assertEqual(1,self.go("restore"))
            with patch.object(b,"running",lambda:False):
                self.assertEqual(0,self.go("restore")); self.assertEqual([([("agent",1)],[("Sample",)])],given)      # signed out, so nothing removed since can come back
                with open(b.copies(self.to)[0],"ab") as f: f.write(b"x")
                self.assertEqual(1,self.go("restore"))
        self.assertEqual(1,len(given))
    def test_a_large_database_is_checked_without_being_held_in_memory(self):
        with closing(sqlite3.connect(self.live)) as c, c: c.execute("INSERT INTO tasks VALUES(?,'ready',1)",("x"*(30<<20),))
        self.assertEqual(0,self.go("run")); src = b.newest(self.to)
        tracemalloc.start(); self.addCleanup(tracemalloc.stop)
        b.facts(src); self.assertLess(tracemalloc.get_traced_memory()[1],5<<20)
    def test_steps_that_move_the_whole_database_may_take_long(self):
        waits = []
        with patch.object(b.subprocess,"run",lambda args,timeout=None,**kw:waits.append(timeout) or subprocess.CompletedProcess(args,0,b"",b"")):
            with patch.object(b,"fetch",fetch): b.fetch(self.live); b.put(self.live); b.running()
        self.assertEqual([b.DATA_WAIT,b.DATA_WAIT,300],waits)
    def swap(self,name,data=b"new",at="1"):
        """Runs what the container runs, with a folder in place of the volume."""
        state = Path(self.live).parent/"state"; state.mkdir(exist_ok=True)
        code = b.PUT.replace("/state/",state.as_posix()+"/").replace("from settings import database","database=lambda:"+repr((state/name).as_posix()))
        return state,subprocess.run([sys.executable,"-c",code,"3",at],input=data,capture_output=True).returncode
    def test_the_replaced_file_is_never_lost(self):
        state,code = self.swap("atlas.db"); self.assertEqual((0,["atlas.db"]),(code,sorted(p.name for p in state.iterdir())))
        shutil.copy(self.live,state/"atlas.db"); whole = b.facts(self.live)["counts"]
        self.assertEqual(0,self.swap("atlas.db",at="2")[1]); self.assertEqual(0,self.swap("atlas.db",at="3")[1])
        self.assertEqual(whole,b.facts(state/"before-restore-2.db")["counts"]); self.assertEqual(b"new",(state/"before-restore-3.db").read_bytes())
        self.assertNotEqual(0,self.swap("atlas.db",at="3")[1])                       # a name that is taken
        (state/"atlas.db").write_bytes(b"old"); (state/"atlas.db-journal").write_bytes(b"j")
        self.assertNotEqual(0,self.swap("atlas.db",b"cut off",at="4")[1])            # not the size that was sent
        self.assertEqual((b"old",False),((state/"atlas.db").read_bytes(),(state/"before-restore-4.db").exists()))
        self.assertEqual(0,self.swap("atlas.db",at="5")[1]); self.assertFalse((state/"atlas.db-journal").exists()); self.assertEqual(b"new",(state/"atlas.db").read_bytes())
    def test_an_hourly_task_copies_only_when_the_newest_copy_is_old(self):
        def hourly():
            with redirect_stdout(io.StringIO()): return b.main(["run",str(self.to),"--unless-newer","20"])
        lines = lambda: (self.to/"log.jsonl").read_text().splitlines()
        self.assertEqual(0,hourly()); self.assertEqual((1,1),(len(b.copies(self.to)),len(lines())))      # the first copy, with no folder yet
        self.time += timedelta(hours=19,minutes=59)
        with patch.object(b,"fetch",lambda into:self.fail("no copy is due")): self.assertEqual(0,hourly())
        self.assertEqual((1,1),(len(b.copies(self.to)),len(lines())))
        self.time += timedelta(minutes=1); self.assertEqual(0,hourly()); self.assertEqual((2,2),(len(b.copies(self.to)),len(lines())))
        self.time -= timedelta(hours=2); self.assertEqual(0,hourly()); self.assertEqual(2,len(lines()))      # the one before it is 18 hours old
        b.copies(self.to)[1].with_suffix(".json").unlink(); self.assertEqual(0,hourly()); self.assertEqual(3,len(lines()))      # a copy from the future is no reason to wait
    def test_a_missed_copy_that_fails_is_tried_again_the_next_hour(self):
        self.go("run"); self.time += timedelta(hours=30)
        def absent(into): raise RuntimeError("Atlas gave no copy")
        for bad in (absent,absent):
            with patch.object(b,"fetch",bad), redirect_stdout(io.StringIO()): self.assertEqual(1,b.main(["run",str(self.to),"--unless-newer","20"]))
            self.time += timedelta(hours=1)
        with redirect_stdout(io.StringIO()): self.assertEqual(0,b.main(["run",str(self.to),"--unless-newer","20"]))
        self.assertEqual(2,len(b.copies(self.to)))
    def test_the_age_option_belongs_to_run_alone(self):
        self.go("run")
        for action in ("drill","restore","status"):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stopped: b.main([action,str(self.to),"--unless-newer","20"])
            self.assertEqual(2,stopped.exception.code)
    def test_what_a_killed_run_left_goes_after_a_day(self):
        self.go("run")
        old,new = self.to/"unfinished-old",self.to/"unfinished-new"
        for d in (old,new): d.mkdir(); (d/"copy.db").write_text("half")
        os.utime(old,(time.time()-2*86400,)*2); self.time += timedelta(hours=1); self.go("run")
        self.assertEqual((False,True),(old.exists(),new.exists()))
    def test_a_copy_is_on_the_disk_before_it_counts(self):
        finished = []
        with patch.object(b.os,"fsync",lambda fd:finished.append(len(b.copies(self.to)) if self.to.is_dir() else 0)): self.go("run")
        self.assertEqual([0,0],finished[:2],"both files, before the copy is marked finished")
    def test_a_half_written_log_line_does_not_take_the_next_one(self):
        self.go("run"); log = self.to/"log.jsonl"
        with open(log,"a") as f: f.write('{"at": "cut')
        self.time += timedelta(hours=1); self.go("run")
        self.assertTrue(json.loads(log.read_text().splitlines()[-1])["ok"])
    def test_a_restore_that_fails_leaves_no_half_file(self):
        state,code = self.swap("atlas.db",b"cut off"); self.assertNotEqual(0,code); self.assertEqual([],list(state.iterdir()))
    def test_an_old_or_missing_copy_is_said(self):
        self.assertEqual(1,self.go("status")); self.go("run")
        self.time += timedelta(hours=48); self.assertEqual(0,self.go("status")); self.time += timedelta(minutes=5); self.assertEqual(1,self.go("status"))

if __name__=="__main__": unittest.main()
