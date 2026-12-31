"""JOB-16: a job the owner adds, by its link or by typing it. The sites are pretend ones and every record is made up."""
import json, os, unittest
from unittest.mock import patch
import app, job_add, job_sources as sources
import test_job_fetch as jobs
import test_job_search as shared
from api_case import ApiCase
from test_job_search import one

A,B = (f"0a1b2c3d-0000-4000-8000-00000000000{n}" for n in (1,2))
PLANTS = "Seedlings, compost and pruning in a greenhouse. $45,000 to $52,000 a year."
class Adding(jobs.Fetching):
    begin,send,finish,about,decide,undo = (getattr(shared.Kept,n) for n in ("begin","send","finish","about","decide","undo"))
    def add(self,code=200,rid=None,**job):
        r = self.post("owner","job-search/add",rid=rid,job=json.dumps({**dict(title="Fern Keeper",company="Fern & Co"),**job})); self.assertEqual(code,r.status_code,r.text); return r.json() if code==200 else r.json()["detail"]
    def look(self,link,code=200):
        r = self.post("owner","job-search/add/read",link=link); self.assertEqual(code,r.status_code,r.text); return r.json()
    def whole(self,id): return self.get("owner","job-search/postings/"+id)
class Add(Adding):
    def test_by_typing(self):
        """ADD-2 and 4."""
        self.ready(); id = self.add(url="https://jobs.example.invalid/7?utm_source=x",location="Exampleton, OH",pay="$45,000 to $52,000 a year",text=PLANTS)["id"]; d = self.whole(id)
        self.assertEqual(("own","Fern Keeper",1,45000,52000,PLANTS),tuple(d["posting"][k] for k in ("source","title","active","salary_min","salary_max","text"))); self.assertEqual("shortlisted",d["decision"]["status"])
        self.assertIsNotNone(d["rating"]["rank"],"It is rated at once"); self.assertEqual("atlas",d["shown"]["by"]); self.assertEqual([[None,"shortlisted"]],[h["what"] for h in d["change"]["history"]]); self.assertEqual([],self.sites.asked)
        self.ok("owner","job-search/undo",posting=id,version=d["change"]["version"]); d = self.whole(id); self.assertEqual((None,"none"),(d["decision"],d["shown"]["status"]),"Undo takes back the decision, not the job")
    def test_the_rules_drop_nothing(self):
        """ADD-4."""
        self.ready(); d = self.whole(self.add(title="Head of Fern Planning",location="Berlin, Germany",text="15 years of experience.")["id"]); self.assertFalse(d["shown"]["dropped"]); self.assertEqual("shortlisted",d["shown"]["status"]); self.assertTrue(d["shown"]["flags"]+d["shown"]["why_not"]+d["shown"]["gaps"])
    def test_held_already(self):
        """ADD-3."""
        self.ready(); self.send(dict(postings=[one(1,url="https://www.example.invalid/jobs/9/?gh_src=a&id=4"),one(2,duplicate_of="0"*11+"1",url="https://b.example.invalid/2"),one(3,title="Old",active=0,dedupe_key="fern|old|"),one(4,url="https://c.example.invalid/?jk=1",title="Other")])); self.finish()
        for url in ("https://example.invalid/jobs/9?id=4","https://b.example.invalid/2"): self.assertEqual(dict(added=0,id="0"*11+"1"),self.add(url=url,title="seed packer"),url)
        self.assertEqual(1,self.add(url="https://c.example.invalid/?jk=2")["added"],"Another posting of the same site"); self.assertEqual([1,1],[self.add(url="https://d.example.invalid/careers",title=t,company="One House")["added"] for t in ("Gardener","Bus planner")],"One page of one employer"); before = len(self.postings())
        self.assertEqual(0,self.add(title="FERN keeper",company="Fern & Co, Inc.")["added"]); self.assertEqual(before,len(self.postings())); self.assertIsNone(self.whole("0"*11+"1")["decision"])
    def test_one_address_for_several_jobs(self):
        """ADD-3. What tells two jobs apart is no trace of a visitor, and one page can list several."""
        self.ready(); u = "https://jobs.example.invalid"
        for n,(a,b) in enumerate(((u+"/job?ref=101",u+"/job?ref=102"),(u+"/careers#/job/1",u+"/careers#/job/2"),(u+"/page",u+"/page"))): self.assertEqual([1,1],[self.add(url=link,title=f"{word} keeper {n}",company=f"{word} House {n}")["added"] for link,word in ((a,"Moss"),(b,"Ivy"))],a)
        self.assertEqual(0,self.add(url=u+"/page?ref=mail",title="Moss keeper 2",company="Spelled otherwise")["added"])
    def test_pay_and_mode(self):
        """ADD-1 and 2. A lone amount counts, and so does what the site says about the place of work."""
        for said,want in (("$60,000",60000),("60k",60000),("$30 an hour",62400),("$25",52000),("$45,000-$52,000",52000),("Good",None),("",None),("$5",None),("401",None)): self.assertEqual(want,job_add.paid(said)[1],said)
        self.ready(); self.assertEqual("remote",self.whole(self.add(location="San Francisco, CA",mode="remote")["id"])["rating"]["work_mode"]); self.add(422,mode="moon")
        self.sites.has["lever"] = []; job = sources.Job("greenhouse","samplegardens:1","Sample Gardens","T","https://a.example.invalid","X","t",work_mode_hint="remote",salary_min=60000,salary_max=60000)
        with patch.dict(sources.COMPANY,greenhouse=lambda e,w:([job],True,{})): d = self.look("https://boards.greenhouse.io/embed/job_app?for=SampleGardens&token=1")["job"]
        self.assertEqual(("remote","$60,000"),(d["mode"],d["pay"]))
    def test_not_a_decision_of_the_day(self):
        """ADD-4."""
        import job_day; self.ready(); id = self.add()["id"]; day = lambda:self.sql("SELECT 1") and self.count(job_day); self.assertEqual(0,day())
    def count(self,job_day):
        with job_add.store(False) as c: return job_day.decided_since(c,"2020-01-01T00:00:00+00:00")
    def test_either_case(self):
        """ADD-5."""
        self.ready(); self.send(dict(postings=[one(5,source="lever",external_id="Fern-Co:"+A,title="Else",company="Else")])); self.finish(); self.assertEqual(0,self.add(url=f"https://jobs.lever.co/fern-co/{A.upper()}")["added"])
    def test_by_its_link(self):
        """ADD-1 and 5. The posting gets the ID that a fetch gives it."""
        self.ready(); self.sites.has["greenhouse"] = [1,2]; asked = self.look("https://boards.greenhouse.io/samplegardens/jobs/1?gh_src=mail"); self.assertIsNone(asked["why"]); self.assertEqual(1,len(self.sites.asked)); self.assertEqual("boards-api.greenhouse.io",self.sites.asked[0].host)
        job = asked["job"]; self.assertEqual("Sample Gardens",job["company"]); self.assertIn("Pack seeds",job["text"]); url = "https://job-boards.greenhouse.io/SampleGardens/jobs/1"; got = self.add(url=url,**job); self.assertEqual(dict(added=1,id=jobs.ident("greenhouse",1)),got)
        self.fetch(); self.assertEqual({"greenhouse"},{p["source"] for p in self.postings().values() if p["company"]=="Sample Gardens"}); self.assertEqual("shortlisted",self.whole(got["id"])["decision"]["status"])
        self.sites.has["greenhouse"] = [2]; self.fetch(); self.assertEqual(0,self.postings()[got["id"]]["active"],"The fetch says when it is gone"); self.assertIn("closed",self.look(url)["why"])
    def test_which_sites(self):
        s = lambda link:(lambda f:f and (f[0],f[1]["slug"],f[1]["region"],f[2]))(job_add.at_site(job_add.safe(link),None))
        for link,said in ((f"https://jobs.lever.co/fern-co/{A}/apply",("lever","fern-co","",A)),(f"https://jobs.eu.lever.co/fern/{A}",("lever","fern","eu",A)),(f"https://jobs.ashbyhq.com/Fern/{B}?x=1",("ashby","Fern","",B)),
            ("https://boards.greenhouse.io/fern",None),("https://boards.greenhouse.io/fern/jobs/x1",None),("https://jobs.lever.co/fern/../x",None),("https://boards.greenhouse.io.example.invalid/fern/jobs/1",None),("https://www.linkedin.com/jobs/view/1",None)): self.assertEqual(said,s(link),link)
        self.assertEqual("Fern Co",job_add.at_site(job_add.safe(f"https://jobs.lever.co/fern-co/{A}"),None)[1]["name"])
    def test_what_cannot_be_read(self):
        """ADD-1. The link itself is never asked for."""
        self.ready(); self.assertIn("cannot read this site",self.look("https://jobs.example.invalid/1")["why"]); self.assertEqual([],self.sites.asked); link = "https://boards.greenhouse.io/samplegardens/jobs/1"
        for how in ((500,b"",{}),"offline",(200,b"[]",{}),(200,b'{"jobs":4}',{})):
            self.sites.broken["greenhouse"] = how; d = self.look(link); self.assertIsNone(d["job"]); self.assertIn("Type what the job says",d["why"])
        os.environ.pop("ATLAS_JOB_FETCH"); n = len(self.sites.asked); self.assertIn("switched off",self.look(link)["why"]); self.assertEqual(n,len(self.sites.asked))
        os.environ["ATLAS_JOB_FETCH"] = "on"
        with job_add._one: self.look(link,409)
    def test_what_is_refused(self):
        """ADD-6."""
        self.assertIn("settings are missing",self.add(409)); self.ready()
        for words,job in (("title is missing",dict(title=" ")),("employer is missing",dict(company="")),("title is too long",dict(title="x"*301)),("place is not readable",dict(location=4)),("not readable",dict(more=1)),("https",dict(url="http://a.example.invalid/1")),("https",dict(url="javascript:alert(1)")),
            ("https",dict(url="https://a.example.invalid/a b")),("sign-in",dict(url="https://me:hunter22x@a.example.invalid/1")),("https",dict(url="https://[x"))): self.assertIn(words,self.add(422,**job),job)
        self.look("http://a.example.invalid/1",422); self.assertEqual({},self.postings()); self.assertIn("not readable",self.add(422,title="Fern \ud800"))
    def test_counts_once_and_stays_private(self):
        """ADD-6 and 7."""
        self.ready(); job = dict(title="Zebra Keeper",company="Giraffe House",text="Okapi",url="https://lion.example.invalid/1"); a,b = (self.add(rid="same",**job) for _ in range(2)); self.assertEqual(a,b); self.assertEqual(1,len(self.postings()))
        said = json.dumps(self.sql("SELECT * FROM request_log"))+json.dumps(self.sql("SELECT * FROM events")); self.assertFalse([w for w in ("Zebra","Giraffe","Okapi","lion.") if w in said])
        self.assertEqual({"/v1/job-search/add","/v1/job-search/add/read"},{r.path for r in job_add.router.routes},"Try a new route here too"); self.scoped("helper","read","task","memory","home","report"); self.scoped("maker","worker")
        for who in ("helper","maker"): self.refused(403,who,"job-search/add",job="{}"); self.refused(403,who,"job-search/add/read",link="https://boards.greenhouse.io/samplegardens/jobs/1")
        self.assertEqual([],self.sites.asked)
    def test_an_import_keeps_it(self):
        """ADD-4. Also where the copy holds the same job."""
        self.ready(); id = self.add(location="Exampleton, OH")["id"]; key = self.postings()[id]["dedupe_key"]; self.send(dict(postings=[one(1,title="Fern Keeper",company="Fern & Co",dedupe_key=key)])); self.finish()
        self.assertEqual("0"*11+"1",self.postings()[id]["duplicate_of"]); d = self.whole("0"*11+"1"); self.assertEqual("shortlisted",d["shown"]["status"]); self.assertEqual(id,d["shown"]["decided_on"])
    def test_not_in_the_comparison(self):
        """ADD-7."""
        self.ready(jobs.only("greenhouse")); self.fetch(); self.clock += 60; self.add(); self.clock += 60; self.send(dict(postings=[one(9,title="Else")]),as_of=job_add.job_store.moment()); self.finish()
        self.assertEqual(0,(d := self.get("owner","job-search/compare"))["only_atlas"],d); self.sql("DELETE FROM job_own"); self.assertEqual(1,self.get("owner","job-search/compare")["only_atlas"],"It would count")
    def test_found_by_the_older_app_alone(self):
        """ADD-7. The copy brings it under another ID, and no fetch found it."""
        self.ready(jobs.only("greenhouse")); self.fetch(); self.clock += 60; id = self.add()["id"]; at = job_add.job_store.moment(); key = self.postings()[id]["dedupe_key"]; self.clock += 60; self.send(dict(postings=[one(9,title="Fern Keeper",company="Fern & Co",dedupe_key=key,first_seen=at,last_seen=at)]),as_of=job_add.job_store.moment()); self.finish()
        d = self.get("owner","job-search/compare"); self.assertEqual((0,0),(d["both"],d["only_atlas"]),d); self.assertEqual(1,d["only_older"]+d["not_read"],d)
    def test_a_rating_that_fails(self):
        self.ready()
        with patch.object(job_add.job_fetch,"rate_found",side_effect=RuntimeError): id = self.add()["id"]
        self.assertIsNone(self.whole(id)["rating"]["rank"]); self.fetch(); self.assertIsNotNone(self.whole(id)["rating"]["rank"])

for name in [n for n in dir(jobs.Fetching) if n.startswith("test_")]: setattr(Adding,name,None)
if __name__=="__main__": unittest.main()
