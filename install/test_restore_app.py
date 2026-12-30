"""One app back from a copy, on made-up databases. No Docker is used: a folder stands in for the volume, and what the
containers would run runs here. atlas/test_recovery_tables.py does the same on the real tables of all four apps."""
import io, json, shutil, sqlite3, subprocess, sys, tempfile, unittest
from contextlib import closing, redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import desktop_backup as b, restore_app as r

PRIVATE = "Made-up Secret"
class OneApp(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        self.state,self.to = Path(d.name)/"state",Path(d.name)/"copies"; self.state.mkdir(); self.live = self.state/"atlas.db"
        self.time,self.up,self.calls,self.broken = datetime(2026,12,30,9,tzinfo=timezone.utc),False,[],None
        with closing(sqlite3.connect(self.live)) as c, c:
            for t in (b.recovery.REQUIRED-{"audit"}).union(*b.recovery.APPS.values()): c.execute(f'CREATE TABLE "{t}"(x)')
            c.execute("CREATE TABLE audit(seq INTEGER PRIMARY KEY AUTOINCREMENT,at,actor,action,result)")
        self.write("gig_shifts","one"); self.write("ledger_bills","one"); self.write("identities","one")
        for name,fake in (("now",lambda:self.time),("call",self.call),("fetch",lambda into:shutil.copy(self.live,into)),("PROJECT",b.PROJECT)):
            p = patch.object(b,name,fake); p.start(); self.addCleanup(p.stop)
    def write(self,table,text):
        with closing(sqlite3.connect(self.live)) as c, c: c.execute(f"INSERT INTO {table} VALUES(?)",(f"{PRIVATE} {text}",))
    def held(self,table,path=None):
        with closing(sqlite3.connect(path or self.live)) as c: return [x.removeprefix(PRIVATE+" ") for x, in c.execute(f"SELECT x FROM {table} ORDER BY rowid")]
    def call(self,*args,**kw):
        """What Docker would do."""
        self.calls.append(args)
        if args[0]=="ps": return b"id\n" if self.up else b""
        self.assertIn("none",args); at = args.index("-c")
        putting = args[at+1]==b.PUT; self.assertIn(f"{b.PROJECT}_state:/state"+("" if putting else ":ro"),args)
        if putting and self.broken: self.broken()
        code = args[at+1].replace("/state/",self.state.as_posix()+"/").replace("from settings import database","database=lambda:"+repr(self.live.as_posix()))
        done = subprocess.run([sys.executable,"-c",code,*args[at+2:]],stderr=subprocess.PIPE,**kw)
        if done.returncode: raise RuntimeError("Docker refused: "+done.stderr.decode()[-300:])
    def go(self,app="gigcheck",*more):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err: code = r.main([str(self.to),app,*more])
        self.assertNotIn(PRIVATE,out.getvalue()+err.getvalue()); return code,out.getvalue()
    def copy(self):
        with redirect_stdout(io.StringIO()): self.assertEqual(0,b.main(["run",str(self.to)]))
        return b.newest(self.to).name
    def later(self,**by):
        """A day on: something new in every place."""
        self.time += timedelta(**by or dict(hours=5))
        for t in ("gig_shifts","ledger_bills","identities"): self.write(t,"two")
    def files(self): return {str(p.relative_to(self.to.parent)):p.read_bytes() for p in self.to.parent.rglob("*") if p.is_file()}
    def log(self): return [json.loads(l) for l in (self.to/"log.jsonl").read_text(encoding="utf-8").splitlines()]

    def test_only_that_app_goes_back_and_there_is_a_way_back(self):
        """ONE-1, ONE-3, ONE-5 and ONE-6."""
        name = self.copy(); self.later(); before = b.facts(self.live)
        code,out = self.go(); self.assertEqual(0,code,out)
        self.assertEqual((["one"],["one","two"],["one","two"]),tuple(map(self.held,("gig_shifts","ledger_bills","identities"))))
        self.assertIn(f"gigcheck from {name}, made 2026-12-30 09:00 UTC, 5 hours ago",out); self.assertIn("gig_shifts: 1 went, 0 came, 1 the same",out)
        fresh, = (self.to/r.KEPT).glob("*.db"); self.assertEqual(before,b.facts(fresh)); self.assertIn("--copy "+fresh.name,out)
        replaced, = self.state.glob("before-restore-*.db"); self.assertEqual(before,b.facts(replaced))
        said = self.log()[-1]; self.assertEqual(("restore-app",True,name,fresh.name),tuple(said[k] for k in ("action","ok","copy","fresh"))); self.assertNotIn(PRIVATE,json.dumps(said))
        self.time += timedelta(minutes=1); self.write("ledger_bills","three")
        code,out = self.go("gigcheck","--copy",fresh.name); self.assertEqual(0,code,out)
        self.assertEqual((["one","two"],["one","two","three"]),tuple(map(self.held,("gig_shifts","ledger_bills"))))
        self.assertEqual(2,len(list((self.to/r.KEPT).glob("*.db"))),"Each run keeps its own")
        with closing(sqlite3.connect(self.live)) as c: self.assertEqual([("recovery","recover:gigcheck")]*2,c.execute("SELECT actor,action FROM audit").fetchall())
    def test_the_fresh_copy_is_never_taken_for_the_newest_good_one(self):
        """Or a second try would bring the damage back, and the nightly copies would make room for it."""
        name = self.copy(); self.later(); self.go(); self.time += timedelta(hours=1)
        self.assertEqual(name,b.newest(self.to).name); self.assertIn("from "+name,self.go()[1]); self.assertEqual(["one"],self.held("gig_shifts"))
        for _ in range(40): self.time += timedelta(days=1); self.copy()
        self.assertEqual(2,len(b.copies(self.to/r.KEPT)))
        whole = b.unchanged(self.to/r.KEPT)[0]; self.assertTrue(whole.is_file(),"desktop_backup.py can read that folder too")
    def test_a_trial_changes_nothing(self):
        """ONE-5."""
        self.copy(); self.later(); before = self.files(); code,out = self.go("finance","--dry-run")
        self.assertEqual(0,code,out); self.assertEqual(before,self.files()); self.assertIn("nothing was changed",out); self.assertIn("ledger_bills: 1 would go, 0 would come, 1 the same",out)
        self.assertEqual([],[a for a in self.calls if b.PUT in a])
    def refused(self,words,*more):
        before = {k:v for k,v in self.files().items() if "log.jsonl" not in k and r.KEPT not in k}
        code,out = self.go("gigcheck",*more); self.assertEqual(1,code); self.assertRegex(out,words); self.assertIn("Nothing was changed",out)
        self.assertEqual(before,{k:v for k,v in self.files().items() if "log.jsonl" not in k and r.KEPT not in k})
    def test_it_refuses_before_it_changes_anything(self):
        """ONE-3 and ONE-4."""
        self.refused("no finished copy"); name = self.copy(); self.later()
        self.up = True; self.refused("Stop Atlas first"); self.refused("Stop Atlas first","--dry-run"); self.assertFalse((self.to/r.KEPT).exists()); self.up = False
        for bad in ("nobody.db","../copies/"+name,"atlas-20200101-000000.db"): self.refused("no finished copy with that name","--copy",bad)
        with patch.object(r.recovery,"one",side_effect=ValueError("This version of Atlas does not know: later")): self.refused("does not know: later")
        with closing(sqlite3.connect(self.to/name)) as c, c: c.execute("DELETE FROM ledger_bills")
        self.time += timedelta(seconds=1); self.refused(name+" changed since it was made"); self.assertFalse(self.log()[-1]["ok"])
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit): r.main([str(self.to),"job"])
    def test_atlas_started_meanwhile(self):
        self.copy(); self.later(); real = r.recovery.one
        def slow(*a): self.up = True; return real(*a)
        with patch.object(r.recovery,"one",slow): self.refused("Stop Atlas first")
    def test_a_failed_exchange_says_that_it_is_not_certain(self):
        self.copy(); self.later(); before = b.facts(self.live)
        def fail(): raise subprocess.TimeoutExpired("docker",300)
        self.broken = fail; code,out = self.go()
        self.assertEqual(1,code); self.assertNotIn("Nothing was changed",out); self.assertIn("not certain",out); self.assertIn("--dry-run",out)
        self.assertEqual(before,b.facts(self.live)); self.assertEqual(before,b.facts(next((self.to/r.KEPT).glob("*.db"))))
        self.broken = None; self.time += timedelta(seconds=1); self.assertEqual(0,self.go()[0]); self.assertIn("All 2 tables of this app hold the same rows",self.go("gigcheck","--dry-run")[1])
    def test_a_database_that_is_damaged_all_over_needs_the_full_restore(self):
        self.copy(); self.live.write_bytes(b"not a database, though long enough to look like one"*50); self.refused("desktop_backup.py restore"); self.assertFalse((self.to/r.KEPT).exists())
    def test_a_write_that_was_cut_off_is_undone_in_what_is_read_and_not_in_the_volume(self):
        self.copy()
        cut = "import os,sqlite3,sys; c=sqlite3.connect(sys.argv[1]); c.execute('PRAGMA cache_size=1'); c.execute('BEGIN'); c.executemany('INSERT INTO gig_shifts VALUES(?)',[('x'*3000,)]*200); os._exit(0)"
        subprocess.run([sys.executable,"-c",cut,str(self.live)],check=True); self.assertTrue(Path(str(self.live)+"-journal").exists())
        before = self.files(); code,out = self.go("gigcheck","--dry-run"); self.assertEqual(0,code,out); self.assertIn("All 2 tables of this app hold the same rows",out); self.assertEqual(before,self.files())
        self.assertEqual(0,self.go()[0]); self.assertEqual(["one"],self.held("gig_shifts")); self.assertFalse(Path(str(self.live)+"-journal").exists())
    def test_another_project(self):
        self.copy(); self.assertEqual(0,self.go("burble","--project","atlas-rehearsal")[0]); self.assertTrue(any("atlas-rehearsal-atlas" in a for a in self.calls))

if __name__=="__main__": unittest.main()
