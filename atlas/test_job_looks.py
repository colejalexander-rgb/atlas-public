"""JOB-27: what the job search looks for and what each rule leaves out. The job boards are pretend and every record is made up."""
import json, os, unittest
from unittest.mock import patch
import httpx
import app, job_fetch, job_looks
import test_job_fetch as boards, test_job_search as shared
from adapters.jobsearch import gate
from api_case import ApiCase, lasting
from test_job_day import fit, id, many
from test_job_fetch import Sites, ident, only
from test_job_search import one, own

DROPS = [dict(n=1),dict(n=2,title="Ledger Clerk"),dict(n=3,title="Seed Packer, nights",where="Newtown, OH"),dict(n=4,where="Newtown, OH"),dict(n=5,where="Oldtown, OH"),dict(n=6,where="Farsample, OH"),dict(n=7,where="Paris, France"),
    dict(n=8,text="Pack seeds. Pay $30,000 - $35,000 a year."),dict(n=9,text="Pack seeds. Minimum of 8 years of experience."),dict(n=10,title="Head Seed Packer"),dict(n=11,text="An active forklift license is required.")]
LEFT = dict(family=1,title=1,pay=1,drive=1,town=3,place=1,years=1,old=0,license=1,watch=0,hidden=0,answers=0)
class Looks(ApiCase):
    begin,send,finish,about,decide = (getattr(shared.Kept,n) for n in ("begin","send","finish","about","decide"))
    ready,ended,fetch = (getattr(boards.Fetching,n) for n in ("ready","ended","fetch"))      # its tests run in their own file
    def setUp(self):
        super().setUp(); self.sites = Sites(); sources = job_fetch.sources; job_fetch._running,job_fetch._thread = False,None
        for p in (patch.object(sources,"time",boards.Pace()),patch.object(sources,"TRANSPORT",httpx.MockTransport(self.sites)),patch.object(sources,"GAP",0),patch.object(sources,"SLOW_GAP",0),patch.dict(os.environ,{"ATLAS_JOB_FETCH":"on"})): p.start(); self.addCleanup(p.stop)
        self.addCleanup(self.ended); self.get("owner","job-search")
    def hold(self,**records): self.send(records); self.finish()
    def looks(self): return self.get("owner","job-search/looks")
    def behind(self,rule,more=""): return self.get("owner",f"job-search/looks/{rule}{more}")
    def board(self): self.ready(only("greenhouse")); self.sites.has["greenhouse"] = DROPS
    def test_why_each_was_dropped(self):
        """LOOK-2 to 5, by hand."""
        self.board(); self.assertEqual(1,self.fetch()["added"]); d = self.looks()
        self.assertEqual(LEFT,d["left"]); self.assertEqual(0,d["unsaid"]); self.assertEqual([dict(town="Newtown",jobs=2),dict(town="Oldtown",jobs=1)],d["missing"]); self.assertEqual(d["missing"],self.get("owner","job-search/options")["missing"])
        row, = self.behind("pay")["rows"]; self.assertEqual(dict(id=ident("greenhouse",8),title="Seed Packer",company="Sample Gardens",location="Exampleton, OH",url="https://jobs.example.invalid/g/8",held=False),row)
        self.assertEqual({f"https://jobs.example.invalid/g/{n}" for n in (3,4,5)},{r["url"] for r in self.behind("town")["rows"]}); self.assertEqual([1,1,1],[len(self.behind("town",f"?start={n}&size=1")["rows"]) for n in range(3)]); self.assertEqual(3,self.behind("town","?start=3")["found"])
        self.assertEqual([(None,)],self.sql("SELECT about FROM job_dropped WHERE why='family'"),"Of another kind of work only the number is kept"); self.get("owner","job-search/looks/family",422)
        # A town that is added is no longer missing, and the next fetch judges by the new list.
        o = self.get("owner","job-search/options"); self.ok("owner","job-search/options/towns",revision=o["revision"],value=json.dumps(dict(towns={**o["towns"],"Newtown":15},unlisted_is_far=True))); self.assertEqual(["Oldtown"],[m["town"] for m in self.looks()["missing"]])
        self.assertEqual(2,self.fetch()["added"]); self.assertEqual(dict(LEFT,town=1),self.looks()["left"])
    def test_what_was_dropped_before_has_no_reason_yet(self):
        """LOOK-3. The next fetch gives it one from the site's list alone, and it is judged again when it would have been."""
        self.ready(only("greenhouse","workable")); self.sites.has["greenhouse"] = DROPS; self.sites.has["workable"] = [dict(n=1,title="Seed Packer, nights")]; self.fetch(); self.sql("UPDATE job_dropped SET why=NULL,about=NULL,at=at-86400"); was = dict(self.sql("SELECT id,at FROM job_dropped")); w = ident("workable",1)
        self.sql("DELETE FROM job_ratings WHERE id=?",w); self.sql("DELETE FROM job_fetched WHERE id=?",w); self.sql("DELETE FROM job_signs WHERE id=?",w); self.sql("DELETE FROM job_postings WHERE id=?",w); self.sql("INSERT INTO job_dropped(id,at) VALUES(?,?)",w,self.clock)      # as if its full text had dropped it
        d = self.looks(); self.assertEqual((11,0),(d["unsaid"],sum(d["left"].values()))); before = len(self.sites.asked); self.fetch(); asked = self.sites.asked[before:]
        self.assertFalse([u for u in asked if "/v2/" in u.path],"Its full text is not asked for"); d = self.looks(); self.assertEqual((LEFT,1),(d["left"],d["unsaid"])); self.assertEqual(was,{k:t for k,t in self.sql("SELECT id,at FROM job_dropped") if k!=w})
    def test_what_atlas_holds(self):
        """LOOK-3 and 4. One job under one rule, the first that it fails."""
        self.ready(only("greenhouse")); self.hold(postings=[dict(j,salary_min=None) for j in many(1,2,3,4,5,6,7,8)]+[one(9,company="Garden 8",salary_min=None)],ratings=[fit(1,90),fit(2,80,sal_max=40000,yoe=9),fit(3,70,yoe=9),fit(4,60,commute_min=70),fit(5,50,bucket="local_reject"),fit(6,40,senior=1),fit(7,30,senior=1),fit(8,20),fit(9,10)])
        self.decide(6,status="passed",reasons=["too_senior"]); self.ok("owner","job-search/hidden",employer="Garden 8",hide=True)
        want = dict(dict.fromkeys(LEFT,0),pay=1,years=1,drive=1,town=1,answers=1,hidden=2); self.assertEqual(want,self.looks()["left"]); self.assertEqual([id(5)],[r["id"] for r in self.behind("town")["rows"]]); self.assertTrue(self.behind("pay")["rows"][0]["held"])
        self.assertEqual(0,self.looks()["other"]); self.hold(postings=many(20,21,22),ratings=[fit(20,5,"skip"),fit(21,90)]); self.assertEqual(2,self.looks()["other"],"A weak match, and one without a rating")
        for rule in job_looks.LISTED: self.assertEqual(want[rule],self.behind(rule)["found"])
    def test_what_it_looks_for(self):
        """LOOK-1 and 2. The settings in the answer, and nothing when they are missing."""
        self.assertEqual((None,True),(self.looks()["looks"],"missing" in self.looks()["problem"])); self.assertEqual([],self.behind("pay")["rows"]); self.ready(only("greenhouse","jobicy")); s,d = own(),self.looks()["looks"]
        self.assertEqual((s["titles"]["families"],dict(floor=50000,target=61000),3,40,8,True,True,["Texas"],"Ohio",45,["pesticide","forklift"],"Petalworks",1,1,True),tuple(d[k] for k in ("titles","pay","years","drive","towns","unlisted_is_far","remote","move_to","state","max_age_days","licenses","watch","employers","searches","local")))
        self.assertEqual(len(s["titles"]["exclude"]),len(d["leave_out"])+d["patterns"])
    def test_an_odd_posting_stops_nothing(self):
        self.ready(only("greenhouse")); self.sites.has["greenhouse"] = [dict(n=1,title="Head Seed Packer \ud800 "+"x"*900),dict(n=2,title="Head Seed Packer")]; self.assertTrue(self.fetch()["sources"][0]["ok"])
        rows = self.behind("title")["rows"]; self.assertTrue(rows and all(len(r["title"])<=300 for r in rows))
    def test_only_the_owner_and_no_trace(self):
        """LOOK-10."""
        self.board(); self.fetch(); self.scoped("w","worker","read","task"); was = self.sql("SELECT * FROM job_dropped")
        for path in ("looks","looks/town"): self.get("w","job-search/"+path,403); self.get("owner","job-search/"+path)
        self.assertEqual(was,self.sql("SELECT * FROM job_dropped")); audit = lasting(json.dumps(self.get("owner","audit")))
        for private in ("Newtown","Seed Packer","Farsample"): self.assertNotIn(private,audit)
    def test_every_reason_has_its_rule(self):
        """The words that decide() gives are those that rule_of() reads."""
        import inspect, re
        said = re.findall(r'(?:drop\(|soft\.append\(|Gate\(False,\[)f?"([^"{]+)',inspect.getsource(gate.decide)); self.assertGreater(len(said),7)
        for reason in said: self.assertTrue(reason.startswith("location: ") or any(reason.startswith(start) for start,_ in gate.RULES),reason)
if __name__=="__main__": unittest.main()
