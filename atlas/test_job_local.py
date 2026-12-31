"""JOB-22: Atlas makes the list of local jobs itself. Every employer, posting and word is made up."""
import json, os, sys, tempfile, types, unittest
from pathlib import Path
from unittest.mock import patch
import job_fetch, job_records, job_search_import as imp
from adapters.jobsearch import local, posting
import test_job_fetch as jobs, test_job_rating as rating, test_job_search as kept, test_job_search_import as older

STALL,TEXT = jobs.ident("greenhouse",1),"Sell flowers. $18.00 - $19.50 per hour. Weekly pay."
def stall(n=1,**more): return dict(dict(n=n,title="Market Stall Helper",text=TEXT),**more)
def without(s): s.pop("local")
class Local(rating.Rating):
    # The tests of the base class run in their own file.
    locals().update({n:None for n in dir(rating.Rating) if n.startswith("test_")})
    def begin(self,*rows,settings=None): self.sites.has["greenhouse"] = list(rows or [stall()]); return super().begin(settings)
    def older_app(self,posting={},**more):
        """A copy that holds the same posting."""
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.open,self.copy = None,Path(d.name)/"copy.db"
        older.Importing.write(self,dict(postings=[self.old(STALL)|posting],ratings=[kept.rated(1,passed=0)|dict(id=STALL)],**more),end=kept.T3); self.bring()
    def near(self,id=STALL): return self.opened(id)["local"]
    def found(self): return {r["title"] for r in self.ok("owner","job-search/find")["rows"]}
    def test_found_and_shown(self):
        """NEAR-3 and NEAR-5."""
        self.assertEqual(2,self.begin(stall(),dict(n=2),stall(3,where="Farsample, OH"),stall(4,text="$9.00 - $10.00 per hour"),stall(5,title="Lion Tamer"),stall(6,where="Remote, US"))["added"]); r = self.listed(); d = self.opened()
        self.assertEqual((True,"atlas",None,"$18 to $19.50 an hour"),(r["local"],r["by"],r["verdict"],r["pay"])); self.assertEqual(d["local"]["score"],r["rank"]); self.assertEqual((["weekly pay"],"stall",20,None,False),(r["why"],d["local"]["kind"],d["local"]["commute_min"],d["rating"],d["fetched"]))
        got = self.ok("owner","job-search/find",status="local"); self.assertEqual(([STALL],1),([r["id"] for r in got["rows"]],got["local"])); self.assertFalse(self.listed(jobs.ident("greenhouse",2))["local"])
    def test_without_the_part(self):
        """NEAR-2."""
        self.assertEqual(1,self.begin(stall(),dict(n=2),settings=rating.with_settings(without))["added"]); self.assertIsNone(self.get("owner","job-search/fetch")["no_local"])
        self.save(kept.own()); self.assertEqual(1,self.fetch()["added"],"With the part everything is judged afresh"); self.assertEqual("stall",self.near()["kind"])
    def test_a_part_that_does_not_fit(self):
        """NEAR-2."""
        self.begin(dict(n=2)); broken = rating.with_settings(lambda s:s["local"].update(off=["zoo"])); self.assertIn("unknown kind: zoo",self.save(broken,422)["detail"])
        self.sql("UPDATE job_settings SET data=?,revision=revision+1",json.dumps(broken)); self.sites.has["greenhouse"] = [stall(),dict(n=2),dict(n=3,title="Bulb Packer")]; self.assertEqual(1,self.fetch()["added"]); self.assertIn("unknown kind: zoo",self.get("owner","job-search/fetch")["no_local"]); self.assertIsNotNone(self.stored(jobs.ident("greenhouse",3))["rank"])
    def test_the_main_list_is_read_first(self):
        """NEAR-4. Of a site that gives the text only when asked, with room for two."""
        self.sites.has["smartrecruiters"] = [stall(1),stall(2,title="Flower Stall Clerk"),dict(n=3),stall(4,title="Lion Tamer")]; self.ready(jobs.only("smartrecruiters"))
        with patch.object(job_fetch,"DETAILS",2): last = self.fetch()
        at = [u.path.rsplit("/",1)[1] for u in self.sites.asked if "/postings/" in u.path]; self.assertEqual(["S3","S1"],at); self.assertEqual((2,1),(last["added"],last["sources"][0]["waiting"]))
        self.assertEqual(1,self.fetch()["added"]); self.assertEqual({"Market Stall Helper","Flower Stall Clerk","Seed Packer"},self.found()); self.assertIn("Pack seeds",self.opened(jobs.ident("smartrecruiters",1))["posting"]["text"])
    def test_last_among_the_picks(self):
        """NEAR-4."""
        self.sites.has.update(greenhouse=[stall(text="$26.00 - $30.00 per hour. Now hiring, weekly pay.")],lever=[dict(n=2,text="Pay $51,000 a year. On-call.")]); self.ready(jobs.only("greenhouse","lever")); self.fetch(); main = jobs.ident("lever",2); self.assertGreater(self.listed()["rank"],self.listed(main)["rank"])
        from datetime import datetime, timezone
        day = datetime.fromtimestamp(self.clock,timezone.utc).date().isoformat(); picks = self.get("owner",f"job-search/day?day={day}&since={day}T00:00:00%2B00:00")["picks"]
        self.assertEqual([main,STALL],[p["id"] for p in picks])
    def test_rated_again(self):
        """NEAR-6."""
        self.begin(stall(),stall(2,title="Flower Stall Clerk",text="Pay $30 per hour")); before = self.near(); self.fetch(); self.assertEqual(before,self.near(),"Nothing changed")
        self.save(rating.with_settings(lambda s:s["local"].update(hourly_floor=20,hourly_good=29))); self.fetch(); self.assertEqual(before,self.near(),"One that would now be dropped keeps its rating"); self.assertNotEqual(before["scored_at"],self.near(jobs.ident("greenhouse",2))["scored_at"])
        self.save(rating.with_settings(lambda s:(s["titles"]["families"]["plants"].append("market stall"),s["pay"].update(floor=30000)))); self.fetch(); r = self.listed(); self.assertEqual((False,"atlas"),(r["local"],r["by"])); self.assertIsNotNone(r["rank"]); self.assertIsNone(self.near(),"The main rules keep it now")
    def test_the_copy_wins(self):
        """NEAR-7."""
        self.begin(stall()); made = self.near(); self.older_app(locals=[kept.nearby(1,score=12.5)|dict(id=STALL)]); self.assertEqual((12.5,"local"),(self.near()["score"],self.listed()["by"])); self.assertNotEqual(made["score"],12.5)
        self.save(rating.with_settings(lambda s:s["local"].update(hourly_good=16))); self.fetch(); self.assertEqual(12.5,self.near()["score"])
    def test_the_copy_brings_it_under_another_id(self):
        """NEAR-7. As a local job there, and as one of its main list. The next copies come in as well."""
        for near in (True,False):
            with self.subTest(near=near):
                if not near: self.setUp()
                self.begin(stall()); key = self.sql("SELECT dedupe_key FROM job_postings")[0][0]; d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.open,self.copy = None,Path(d.name)/"copy.db"; other = "a"*12
                older.Importing.write(self,dict(postings=[kept.one(1,title="Market Stall Helper",dedupe_key=key)|dict(id=other)],ratings=[kept.rated(1,passed=int(not near))|dict(id=other)],locals=[kept.nearby(1)|dict(id=other)] if near else []),end=kept.T3); self.bring()
                self.assertEqual([(other,)],self.sql("SELECT id FROM job_postings")); self.assertEqual([(other,)]*near,self.sql("SELECT id FROM job_locals")); self.bring()
    def test_a_main_posting_goes_before_a_local_one_of_the_same_job(self):
        """NEAR-3. In either order, and only once."""
        for sites in (("greenhouse","lever"),("lever","greenhouse")):
            with self.subTest(first=sites[0]):
                if sites[0]=="lever": self.setUp()
                s = jobs.only(*sites); [e.update(name="Sample Gardens") for e in s["companies"]]; s["companies"].sort(key=lambda e:sites.index(e["ats"])); title = "Bulb Packer, Market Stall"
                self.sites.has.update(greenhouse=[stall(title=title)],lever=[dict(n=2,title=title,text="Pay $60,000 a year.")]); self.ready(s); self.assertEqual(1,self.fetch()["added"]); main = jobs.ident("lever",2)
                shown = self.ok("owner","job-search/find")["rows"]; self.assertEqual([(main,False)],[(r["id"],r["local"]) for r in shown]); n = self.sql("SELECT count(*) FROM job_postings"); self.assertEqual(0,self.fetch()["added"]); self.assertEqual(n,self.sql("SELECT count(*) FROM job_postings"))
    def test_a_closed_local_job_that_comes_back_stays_behind_the_main_one(self):
        """NEAR-3. The main posting came while the local one was closed."""
        title = "Bulb Packer, Market Stall"; s = jobs.only("greenhouse","lever"); [e.update(name="Sample Gardens") for e in s["companies"]]; self.sites.has.update(greenhouse=[stall(title=title),dict(n=9)],lever=[dict(n=8,title="Lion Tamer")]); self.ready(s); self.fetch()
        self.sites.has["greenhouse"] = [dict(n=9)]; self.fetch(); self.assertEqual([(0,)],self.sql("SELECT active FROM job_postings WHERE id=?",STALL)); self.sites.has["lever"] = [dict(n=2,title=title,text="Pay $60,000 a year.")]; self.assertEqual(1,self.fetch()["added"]); main = jobs.ident("lever",2)
        self.sites.has["greenhouse"].append(stall(title=title)); self.fetch(); self.assertEqual([(main,None)],self.sql("SELECT id,duplicate_of FROM job_postings WHERE dedupe_key LIKE '%stall%'")); self.assertFalse(self.listed(main)["local"])
    def test_a_local_job_of_the_copy_is_left_as_it_is(self):
        """NEAR-7. It closed, Atlas found it again as a local one, and then a main posting came. The same copy still comes in."""
        title = "Bulb Packer, Market Stall"; s = jobs.only("greenhouse","lever"); [e.update(name="Sample Gardens") for e in s["companies"]]; self.sites.has.update(greenhouse=[stall(title=title),dict(n=9)],lever=[]); self.ready(s); self.fetch(); self.older_app(dict(title=title,company="Sample Gardens",dedupe_key=self.sql("SELECT dedupe_key FROM job_postings WHERE id=?",STALL)[0][0]),locals=[kept.nearby(1)|dict(id=STALL)])
        self.sites.has["greenhouse"] = [dict(n=9)]; self.fetch(); self.sites.has["greenhouse"].append(stall(2,title=title)); self.assertEqual(1,self.fetch()["added"]); two = jobs.ident("greenhouse",2); self.assertEqual([(STALL,)],self.sql("SELECT duplicate_of FROM job_postings WHERE id=?",two))
        self.sites.has["lever"] = [dict(n=2,title=title,text="Pay $60,000 a year.")]; self.fetch(); main = jobs.ident("lever",2); self.assertEqual([(STALL,None),(main,STALL)],sorted(self.sql("SELECT id,duplicate_of FROM job_postings WHERE dedupe_key LIKE '%stall%'"),key=lambda r:r[1] is not None)); self.bring()
    def test_a_decided_local_job_stays_when_a_main_posting_comes(self):
        """NEAR-3. What the owner decided holds for both."""
        title = "Bulb Packer, Market Stall"; s = jobs.only("greenhouse","lever"); [e.update(name="Sample Gardens") for e in s["companies"]]; self.sites.has.update(greenhouse=[stall(title=title)],lever=[]); self.ready(s); self.fetch()
        self.ok("owner","job-search/decide",posting=STALL,version=self.opened()["change"]["version"],change=json.dumps(dict(status="applied"))); self.sites.has["lever"] = [dict(n=2,title=title,text="Pay $60,000 a year.")]; self.fetch(); main = jobs.ident("lever",2)
        self.assertEqual([(main,)],self.sql("SELECT duplicate_of FROM job_postings WHERE id=?",STALL)); self.assertEqual("applied",self.listed(main)["status"])
    def test_a_local_job_that_cannot_be_read_costs_nothing_else(self):
        """NEAR-4. Not the main job, nor the other local ones until three have failed."""
        for how,bad in (((500,{}),("S1",)),((429,{}),("S1","S3","S4","S5"))):
            with self.subTest(how=how[0]):
                if how[0]==429: self.setUp()
                self.sites.has["smartrecruiters"] = [stall(1),dict(n=2),*(stall(n,title=f"Flower Stall Clerk {n}") for n in (3,4,5))]; self.sites.says = lambda url:how if url.path.endswith(bad) else None; self.ready(jobs.only("smartrecruiters")); said = self.fetch()["sources"][0]
                self.assertEqual((True,None,4-(how[0]==429)*3,1+(how[0]==429)*3),tuple(said[k] for k in ("ok","why","added","waiting"))); self.assertIn("Seed Packer",self.found())
        self.setUp(); self.sites.has["smartrecruiters"] = [stall(n,title=f"Flower Stall Clerk {n}") for n in range(1,7)]; self.sites.says = lambda url:(500,{}) if "/postings/" in url.path else None; self.ready(jobs.only("smartrecruiters")); said = self.fetch()["sources"][0]
        self.assertEqual((True,6,3),(said["ok"],said["waiting"],sum("/postings/" in u.path for u in self.sites.asked)))
    def test_an_ordinary_local_wage_is_no_pick(self):
        """NEAR-4 and JOB-13. The owner's main limits hold for the picks."""
        from datetime import datetime, timezone
        self.begin(stall()); day = datetime.fromtimestamp(self.clock,timezone.utc).date().isoformat(); d = self.get("owner",f"job-search/day?day={day}&since={day}T00:00:00%2B00:00"); self.assertEqual([],d["picks"]); self.assertEqual({"Market Stall Helper"},self.found())
    def test_a_copy_that_does_not_call_it_local(self):
        """NEAR-7. The older app sends such a posting only when the owner decided about it there."""
        self.begin(stall()); self.assertIsNotNone(self.near()); self.older_app(decisions=[self.said(STALL)]); self.assertIsNone(self.near()); self.assertFalse(self.listed()["local"]); self.fetch(); self.assertIsNone(self.near())
    def test_the_comparison(self):
        """NEAR-8."""
        p = dict(near=1,kept=0,source="greenhouse",external_id="samplegardens:9",first_seen="2026-01-01",last_seen="2026-01-03"); args = p,job_records.searches(json.dumps(jobs.only("greenhouse"))),{}
        self.assertEqual("local",job_fetch.why(*args)); self.assertEqual("unread",job_fetch.why(*args,True)); self.assertEqual("local",job_fetch.why(*args,False))

class Taken(unittest.TestCase):
    """NEAR-9. The files are JSON here, which is YAML too, because the tests have no YAML reader."""
    def setUp(self):
        folder = tempfile.TemporaryDirectory(); self.addCleanup(folder.cleanup); self.at = Path(folder.name); p = patch.dict(sys.modules,yaml=types.SimpleNamespace(safe_load=json.loads,YAMLError=json.JSONDecodeError)); p.start(); self.addCleanup(p.stop)
        self.file = self.write("settings.json",{k:v for k,v in kept.own().items() if k!="local"})
        self.base = dict(enabled=True,hourly_floor=15,hourly_good=18,commute_max_min=25,part_time=True,weights=dict(pay=40,commute=20,schedule=15,stability=15,fast=10),kinds=["stall","gate"],kind_titles=dict(stall=["market stall"],gate=["ticket booth"],ferry=["ferry steward"]),exclude=[r"\bchief\b"],exclude_in_posting=[],exclude_companies=["Sample Bargains"],staffing_agencies=["Demo","Demo"],searches=[dict(term="secretword")])
    def write(self,name,what): (self.at/name).write_text(json.dumps(what)); return self.at/name
    def run_it(self,*profiles):
        said = []
        with patch("builtins.print",lambda *a,**k:said.append(" ".join(map(str,a)))): code = imp.main(["--settings",str(self.file),"--local",*(str(self.write(f"p{n}.yaml",p)) for n,p in enumerate(profiles))])
        return code,"\n".join(said)
    def test_taken(self):
        code,said = self.run_it(dict(bridge=self.base,other=1),dict(bridge=dict(kinds=["gate"],hourly_floor=16.5,weights=dict(pay=30)))); self.assertEqual(0,code,said); s = json.loads(self.file.read_text()); part = s["local"]; local.check(part)
        self.assertEqual((16.5,18,25,["stall","ferry"],30,20,["Demo"]),(part["hourly_floor"],part["hourly_good"],part["commute_max"],part["off"],part["weights"]["pay"],part["weights"]["commute"],part["staffing_agencies"])); self.assertIn("1 of 3 kinds",said); self.assertNotIn("secretword",self.file.read_text()+said); self.assertNotIn("ticket",said)
        self.assertEqual({k:v for k,v in kept.own().items() if k!="local"},{k:v for k,v in s.items() if k!="local"}); posting.settings(s)
    def test_what_changes_nothing(self):
        before = self.file.read_bytes()
        for profiles,says in ((({},),"no kinds"),((dict(bridge=[]),),"another shape"),((dict(bridge=self.base|dict(enabled=False)),),"switched off"),((dict(bridge=self.base|dict(exclude=["("])),),"cannot be read"),((dict(bridge=self.base|dict(kinds=3)),),"another shape"),(([],),"holds no settings")):
            with self.subTest(says): code,said = self.run_it(*profiles); self.assertEqual(1,code); self.assertIn(says,said); self.assertEqual(before,self.file.read_bytes())
        for change in (dict(exclude="chief"),dict(staffing_agencies="Demo"),dict(kinds="stall"),dict(kind_titles=dict(stall="market stall")),dict(exclude=[1]),dict(kinds=["stal"]),dict(commute_max_min=float("inf"))):
            with self.subTest(change): code,said = self.run_it(dict(bridge=self.base|change)); self.assertEqual(1,code); self.assertRegex(said,"another shape|misspelled"); self.assertEqual(before,self.file.read_bytes())
        self.assertIn("longer than the main limit",self.run_it(dict(bridge=self.base|dict(commute_max_min=45)))[1])
        self.assertEqual(["p0.yaml","settings.json"],sorted(os.listdir(self.at)))
if __name__=="__main__": unittest.main()
