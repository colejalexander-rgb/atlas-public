"""The desktop's two tools against Atlas's own API: what Status shows for a reading, and a restored copy compared. SAFE-4,
SAFE-6, SAFE-7. It needs Atlas's requirements. Windows and Docker are made up."""
import contextlib, io, json, os, shutil, sys, tempfile, unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here),str(here.parent/"atlas")]
import desktop_reporter as r, dns_reporter, rebuild_check, recovery, reporter
import ledger_shape
from api_case import ApiCase, OWNER
from test_desktop_reporter import Machine
from test_job_search import FULL, T3, own      # made-up job records

class Runs(Machine,ApiCase):
    def setUp(self):
        super().setUp(); self.scoped("rep","report"); self.scoped("phone","read")
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        self.fake(d.name,lambda:self.clock)
        (self.folder/"token").write_text(self.tokens["rep"]); os.chmod(self.folder/"token",0o600)
        def send(base,token,body,path="/v1/status/report"):
            got = self.http.post(path,headers={"Authorization":"Bearer "+token},json=body)
            if got.status_code!=200: raise reporter.Refused(f"Atlas refused the reading: {got.status_code}")
        p = patch.object(reporter,"send",send); p.start(); self.addCleanup(p.stop)
    def run_once(self,*more):
        with contextlib.redirect_stdout(io.StringIO()) as out: r.main([*self.arguments(),*more])
        return out.getvalue()
    def shown(self): return {a["key"] for a in self.get("phone","status")["alerts"]}
    def log(self): return (self.folder/"log.txt").read_text().splitlines()
    def tick(self,**span): self.clock += timedelta(**span).total_seconds()
    def test_status_shows_each_backup_problem_until_it_is_put_right(self):
        self.copy(hours=1); self.line("run",hours=1); self.line("drill",hours=1,matches=True)
        self.run_once(); self.assertEqual(set(),self.shown()); self.assertIn("Told Atlas: 3 services, last backup success",self.log()[-1])
        self.tick(hours=48); self.run_once(); self.assertEqual({"backup"},self.shown())
        self.assertIn("backup is 49 hours old",self.get("phone","status")["alerts"][0]["text"])
        self.copy(minutes=1); self.line("run"); self.tick(minutes=5); self.run_once(); self.assertEqual(set(),self.shown())
        self.tick(hours=31); self.line("run",False,error="Atlas gave no copy"); self.run_once()
        self.assertEqual(["desktop: the last backup failed"],[a["text"] for a in self.get("phone","status")["alerts"]])
        self.copy(minutes=1); self.line("run"); self.tick(minutes=5); self.run_once(); self.assertEqual(set(),self.shown())
        self.tick(days=31); self.copy(minutes=1); self.line("run"); self.run_once(); self.assertEqual({"restore"},self.shown())
        self.line("drill",matches=True); self.tick(minutes=5); self.run_once(); self.assertEqual(set(),self.shown())
    def test_print_shows_the_reading_and_sends_and_writes_nothing(self):
        (self.folder/"token").unlink()      # none is needed
        with patch.object(reporter,"send",lambda *a:self.fail("sent")): shown = json.loads(self.run_once("--print"))
        self.assertEqual("desktop",shown["id"]); self.assertEqual([self.to.name],[p.name for p in self.folder.iterdir()])
    def test_a_reading_is_sample_data_unless_live_is_asked_for_and_allowed(self):
        self.run_once(); self.assertTrue(self.get("phone","status")["sources"][0]["simulated"])
        with self.assertRaises(SystemExit): self.run_once("--live")
        self.assertIn("live readings are switched off",self.log()[-1])
        with patch.dict(os.environ,ATLAS_LIVE_STATUS="on"):
            self.tick(minutes=5); self.run_once("--live")
        self.assertFalse(self.get("phone","status")["sources"][0]["simulated"])
    def test_a_restored_database_says_so_plainly(self):
        self.run_once(); self.sql("UPDATE identities SET revoked=1")
        with self.assertRaises(SystemExit) as stopped: self.run_once()
        self.assertIn("A restore signs every limited sign-in out",str(stopped.exception.code))
        self.assertIn("Failed: Atlas no longer accepts this sign-in",self.log()[-1])
        self.assertNotIn(self.tokens["rep"],"".join(self.log()))
    def test_a_run_counts_even_while_atlas_is_away(self):
        def away(*a): sys.exit("The reporter cannot reach Atlas")
        with patch.object(reporter,"send",away), self.assertRaises(SystemExit): self.run_once()
        self.assertEqual(self.clock,json.loads((self.folder/"seen.json").read_text())["last"]); self.assertIn("cannot reach Atlas",self.log()[-1])
    def test_a_token_that_others_can_read_is_refused(self):
        os.chmod(self.folder/"token",0o644)
        # As on Linux. On Windows the access list is read instead, which dns_reporter's own tests cover.
        with patch.object(dns_reporter,"WINDOWS",False), self.assertRaises(SystemExit): self.run_once()
        self.assertIn("Other users can read the token",self.log()[-1])
    def test_it_runs_without_a_screen_and_leaves_the_backup_folder_alone(self):
        self.copy(hours=1); before = sorted((p.name,p.read_bytes()) for p in self.to.iterdir())
        with patch.object(sys,"stdout",None): r.main(self.arguments())
        self.assertEqual(before,sorted((p.name,p.read_bytes()) for p in self.to.iterdir()))

class Rebuild(ApiCase):
    """A restored copy gives the same answers as the Atlas it came from, through the routes rebuild_check.py reads."""
    def setUp(self):
        super().setUp()
        older = json.loads((here.parent/"apps/finance/older-records.json").read_text(encoding="utf-8"))      # every name and amount in it is made up
        self.ok("owner","ledger/import",records=json.dumps(ledger_shape.leave_out(older)[0]))
        self.ok("owner","ledger/settings",settings=json.dumps(dict(words=dict(banks=["paper bank"]))))
        self.ok("owner","burble/settings",revision=1,settings=json.dumps(dict(homeLat=10.5,homeLon=20.5)))
        self.shift("made-up-1")
        total = {kind:len(rows) for kind,rows in FULL.items()}
        self.ok("owner","job-search/import",import_id="a",as_of=T3,parts=1,counts=total)
        self.ok("owner","job-search/import/part",import_id="a",part=1,records=json.dumps(FULL))
        self.ok("owner","job-search/import/finish",import_id="a")
        self.ok("owner","job-search/settings",revision=0,settings=json.dumps(own()))
        self.second = self.path+".rebuilt"; recovery.check(self.path,self.second)
    def shift(self,id):
        self.ok("owner","gig/shifts",id=id,day="2026-12-28",platform="Spark",start=None,gross_cents=2000,miles100=100,minutes=60)
    def reader(self,path):
        def get(url):
            with patch.dict(os.environ,ATLAS_DB=path):
                got = self.http.get("/v1/"+url,headers={"Authorization":"Bearer "+OWNER})
            self.assertEqual(200,got.status_code,url)
            return got.json()
        return get
    def compared(self): return dict(rebuild_check.compare(self.reader(self.path),self.reader(self.second)))
    def test_the_copy_is_the_same_and_a_change_since_shows(self):
        self.assertEqual({name:True for name,_ in rebuild_check.AREAS},self.compared())
        self.assertTrue(rebuild_check.finance_records(self.reader(self.path)),"there is something to compare")
        self.assertTrue(all(rows for rows,_ in rebuild_check.job_postings(self.reader(self.path))),"and every kind of job record")
        self.shift("made-up-2"); self.ok("owner","ledger/settings",settings=json.dumps(dict(words={})))
        on = f"{1:012x}"; version = self.get("owner","job-search/postings/"+on)["change"]["version"]
        self.ok("owner","job-search/decide",posting=on,version=version,change=json.dumps(dict(note="Made up",day="2026-12-28")))
        self.assertEqual(["finance settings","job postings with decisions","shifts"],[k for k,v in self.compared().items() if not v])
        self.ok("owner","job-search/settings",revision=1,settings=json.dumps(own()))
        self.assertIn("job settings",[k for k,v in self.compared().items() if not v])

if __name__=="__main__": unittest.main()
