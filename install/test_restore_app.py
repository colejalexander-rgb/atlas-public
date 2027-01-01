"""One app back from a copy, on made-up databases. No Docker is used: a folder stands in for the volume, and what the
containers would run runs here. atlas/test_recovery_tables.py does the same on the real tables of all four apps."""
import io, json, os, shutil, sqlite3, subprocess, sys, tempfile, unittest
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
        self.time,self.up,self.calls,self.after = datetime(2026,12,30,9,tzinfo=timezone.utc),False,[],None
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
    def call(self,*args,wait=None,**kw):
        """What Docker would do."""
        self.calls.append(args)
        if args[0]=="ps": return b"id\n" if self.up else b""
        self.assertIn("none",args); at = args.index("-c")
        putting = args[at+1]==b.PUT; self.assertIn(f"{b.PROJECT}_state:/state"+("" if putting else ":ro"),args)
        code = args[at+1].replace("/state/",self.state.as_posix()+"/").replace("from settings import database","database=lambda:"+repr(self.live.as_posix()))
        done = subprocess.run([sys.executable,"-c",code,*args[at+2:]],stderr=subprocess.PIPE,**kw)
        if done.returncode: raise RuntimeError("Docker refused: "+done.stderr.decode()[-300:])
        if putting and self.after: self.after()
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
        fresh, = (self.to/r.KEPT).glob("*.db"); self.assertEqual(before,b.facts(fresh)); self.assertIn("--copy "+fresh.name,out); self.assertIn(f"start Atlas in {r.HOME}",out)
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
        self.refused(name+" changed since it was made"); self.assertFalse(self.log()[-1]["ok"]); self.assertFalse((self.to/r.KEPT).exists(),"What is refused leaves no copy behind")
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit): r.main([str(self.to),"job"])
    def test_a_damaged_copy_is_named_and_not_the_database(self):
        first = self.copy(); self.later(days=1); second = self.copy(); path = self.to/second; whole,note = path.read_bytes(),path.with_suffix(".json")
        for bad in (b"garbage"*999,whole[:len(whole)//2]): path.write_bytes(bad); self.refused(second+" or its .json is damaged.*Choose another copy")
        path.write_bytes(whole); note.write_text("{odd"); self.refused(second+" or its .json is damaged")
        self.assertEqual(0,self.go("gigcheck","--copy",first)[0]); self.assertEqual(["one"],self.held("gig_shifts"))
    def test_atlas_started_meanwhile(self):
        """ONE-3. Whether it still runs or was stopped again."""
        self.copy(); self.later(); real = r.recovery.one
        def slow(*a): self.up = True; return real(*a)
        with patch.object(r.recovery,"one",slow): self.refused("Stop Atlas first")
        self.up = False; self.time += timedelta(seconds=1); before = self.held("ledger_bills")
        def busy(*a): out = real(*a); self.write("ledger_bills","meanwhile"); return out
        with patch.object(r.recovery,"one",busy): code,out = self.go()
        self.assertEqual(1,code); self.assertIn("started meanwhile",out); self.assertEqual([*before,"meanwhile"],self.held("ledger_bills")); self.assertEqual(["one","two"],self.held("gig_shifts"))
        self.time += timedelta(seconds=1); self.calls.clear(); look = r.read
        def last(into): look(into); self.up = Path(into).name=="again.db"      # just before the exchange
        with patch.object(r,"read",last): self.refused("Stop Atlas first")
        self.assertEqual([],[a for a in self.calls if b.PUT in a])
    def test_a_fresh_copy_that_is_not_the_same_stops_it(self):
        self.copy(); self.later(); real = shutil.copyfile
        def poor(src,to):
            real(src,to)
            with closing(sqlite3.connect(to)) as c, c: c.execute("DELETE FROM ledger_bills")
        with patch.object(r.shutil,"copyfile",poor): self.refused("fresh copy is not the same")
        self.assertEqual([],list((self.to/r.KEPT).iterdir()))
    def test_an_exchange_that_failed_or_was_cut_short_says_that_it_is_not_certain(self):
        """ONE-3. Also when it was done by then."""
        self.copy(); self.later(); before = b.facts(self.live)
        def late(): raise subprocess.TimeoutExpired(["docker","long program"],300)
        def key(): raise KeyboardInterrupt
        for n,(fail,words) in enumerate(((late,"Docker did not finish in time"),(key,"Interrupted"),(lambda:self.write("ledger_bills","odd"),"not the one that was put there"))):
            self.after = fail; self.time += timedelta(seconds=1); code,out = self.go()
            self.assertEqual(1,code); self.assertNotIn("Nothing was changed",out); self.assertNotIn("long program",out); self.assertIn(words,out); self.assertIn("NOT certain",out); self.assertIn("--dry-run",out)
            said = self.log()[-1]; self.assertFalse(said["ok"]); self.assertIn(b.copies(self.to/r.KEPT)[0].name,said["error"])
            self.assertIn("same rows in both: 2 of 2",self.go("gigcheck","--dry-run")[1])
        self.assertEqual(before,b.facts(b.copies(self.to/r.KEPT)[-1]))
    def test_an_interruption_or_a_time_out_before_the_exchange_changes_nothing(self):
        self.copy(); self.later(); full = sqlite3.OperationalError(PRIVATE); full.sqlite_errorname = "SQLITE_FULL"
        for error,words in ((KeyboardInterrupt(),"Interrupted"),(subprocess.TimeoutExpired("long program",300),"did not finish in time"),(sqlite3.OperationalError(PRIVATE),"could not be made .OperationalError"),(full,"no room left")):
            with patch.object(r.recovery,"one",side_effect=error): self.refused(words)
        self.assertNotIn(PRIVATE,(self.to/"log.jsonl").read_text(encoding="utf-8"))
    def test_a_temporary_file_that_windows_still_holds_is_no_failure(self):
        self.copy(); self.later()
        held,real = [],os.unlink
        def unlink(path,**more):
            if Path(path).name=="live.db": held.append(path); raise PermissionError("held")
            real(path,**more)
        with patch.object(os,"unlink",unlink): code,out = self.go()
        self.assertTrue(held); self.assertEqual(0,code,out); self.assertIn("Done",out)
        self.assertNotIn("holds a file",self.go("gigcheck","--dry-run")[1]); left = Path(out.split("holds a file in ")[1].split(", so")[0]); self.assertTrue(left.is_dir()); shutil.rmtree(left)
    def test_a_database_that_is_damaged_all_over_needs_the_full_restore(self):
        self.copy(); self.live.write_bytes(b"not a database, though long enough to look like one"*50); self.refused("desktop_backup.py restore"); self.assertFalse((self.to/r.KEPT).exists())
    def test_a_write_that_was_cut_off_is_undone_in_what_is_read_and_not_in_the_volume(self):
        """ONE-1. Half of a change in another app must not become part of the new database."""
        with closing(sqlite3.connect(self.live)) as c, c: c.executemany("INSERT INTO ledger_bills VALUES(?)",[(f"{n} "+"y"*3000,) for n in range(200)])
        self.copy(); whole = self.held("ledger_bills"); self.write("gig_shifts","two")
        cut = "import os,sqlite3,sys; c=sqlite3.connect(sys.argv[1]); c.execute('PRAGMA cache_size=1'); c.execute(\"UPDATE ledger_bills SET x=replace(x,'y','z')\"); os._exit(0)"
        subprocess.run([sys.executable,"-c",cut,str(self.live)],check=True); self.assertTrue(Path(str(self.live)+"-journal").exists()); self.assertIn(b"zzzz",self.live.read_bytes())
        before = self.files(); code,out = self.go("gigcheck","--dry-run"); self.assertEqual(0,code,out); self.assertIn("gig_shifts: 1 would go, 0 would come, 1 the same",out); self.assertEqual(before,self.files())
        self.assertEqual(0,self.go()[0]); self.assertEqual((["one"],whole),(self.held("gig_shifts"),self.held("ledger_bills"))); self.assertFalse(Path(str(self.live)+"-journal").exists())
    def test_another_project(self):
        self.copy(); self.assertEqual(0,self.go("burble","--project","atlas-rehearsal")[0]); self.assertTrue(any("atlas-rehearsal-atlas" in a for a in self.calls))

if __name__=="__main__": unittest.main()
