"""JOB-20: where Atlas looks, changed on the page. The sites are pretend ones, and every employer and search is made up."""
import json, os, unittest
from unittest.mock import patch
import app, job_fetch, job_places as places, job_sources as sources
import test_job_fetch as jobs

ID = "0a1b2c3d-0000-4000-8000-000000000001"
LINKS = {       # a link: (site, how the board is known there, a guess at the name)
    "https://boards.greenhouse.io/FernCo/jobs/12?gh_src=x":("greenhouse","fernco","Fernco"),"https://boards.greenhouse.io/embed/job_board?for=fernco":("greenhouse","fernco","Fernco"),"https://job-boards.greenhouse.io/fern-co":("greenhouse","fern-co","Fern Co"),
    "https://jobs.lever.co/fern-co":("lever","fern-co","Fern Co"),f"https://jobs.eu.lever.co/fern/{ID}/apply":("lever","fern","Fern"),"https://jobs.ashbyhq.com/Fern":("ashby","Fern","Fern"),
    "https://jobs.smartrecruiters.com/FernCo/744-gardener":("smartrecruiters","FernCo","Fernco"),"https://careers.smartrecruiters.com/FernCo":("smartrecruiters","FernCo","Fernco"),"https://apply.workable.com/fern-co/j/ABC123/":("workable","fern-co","Fern Co"),
    "https://fern.wd5.myworkdayjobs.com/en-US/External/job/Exampleton/Gardener_R1?q=a":("workday","https://fern.wd5.myworkdayjobs.com/External","Fern"),"https://Careers-Fern.icims.com/jobs/12/gardener/job":("icims","https://careers-fern.icims.com","Fern"),
    f"https://recruiting2.ultipro.com/FER1000FERN/JobBoard/{ID}/OpportunityDetail?opportunityId=x":("ultipro",f"https://recruiting2.ultipro.com/FER1000FERN/JobBoard/{ID}",""),
    "https://abcd.fa.us2.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1/job/55":("oracle","https://abcd.fa.us2.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1",""),
    f"https://workforcenow.adp.com/mascsr/default/mdf/recruitment/recruitment.html?cid={ID}&ccId=19000101_000001&lang=en_US":("adp",f"https://workforcenow.adp.com/mascsr/default/mdf/recruitment/recruitment.html?cid={ID}&ccId=19000101_000001",""),
    f"https://recruiting.paylocity.com/recruiting/jobs/All/{ID}/Fern-Co":("paylocity",f"https://recruiting.paylocity.com/Recruiting/Jobs/All/{ID}",""),
    "https://ats.rippling.com/en-GB/fern/jobs/1":("rippling","fern","Fern"),"https://ats.rippling.com/ab/jobs/1":("rippling","ab","Ab"),"https://ats.rippling.com/en/fern/jobs":("rippling","fern","Fern"),"https://www.governmentjobs.com/careers/Exampleton/jobs/1/clerk":("neogov","exampleton","Exampleton"),
    "https://phe.tbe.taleo.net/phe01/ats/careers/v2/viewRequisition?org=FERN&cws=40&rid=12":("taleo_tbe","https://phe.tbe.taleo.net/phe01/ats/careers/v2/searchResults?org=FERN&cws=40","Fern"),
    "https://careers.fern.invalid/us/en/search-results":("careers","https://careers.fern.invalid","Fern")}
WORDS = dict(sites=["linkedin"],results_wanted=20,hours_old=48,searches=[dict(term="seed packer",location="Exampleton, OH",distance=25),dict(term="gardener",remote=True,sites=["indeed"])])
class Places(jobs.Fetching):
    def now(self): return self.get("owner","job-search/places")
    def do(self,code=200,revision=None,rid=None,**change):
        r = self.post("owner","job-search/places",rid=rid,revision=self.now()["revision"] if revision is None else revision,change=json.dumps(change)); self.assertEqual(code,r.status_code,r.text); return r.json() if code==200 else r.json()["detail"]
    def look(self,link,code=200):
        r = self.post("owner","job-search/places/look",link=link); self.assertEqual(code,r.status_code,r.text); return r.json()
    def saved(self): return json.loads(self.sql("SELECT data FROM job_searches")[0][0])
    def full(self,**more): self.ready({**jobs.lists(),"jobspy":WORDS,**more})
for n in dir(Places):
    if n.startswith("test_"): setattr(Places,n,None)      # those of the fetch run in its own file
class Change(Places):
    def test_what_is_shown(self):
        """PLACE-1."""
        self.full(); s = jobs.lists(); s["companies"] += [dict(name="Far Shed",ats="shedhire",slug="x"),dict(name="Old Shed",ats="lever",slug="old",enabled=False)]; self.ready({**s,"jobspy":WORDS}); self.sites.broken["lever"] = (404,b"",{}); self.fetch(); d = self.now(); by = {e["name"]:e for e in d["employers"]}
        self.assertEqual((True,False,None),(d["fetching"],d["asking"],d["problem"])); self.assertEqual(("Greenhouse",True,True,dict(ok=True,why=None,found=1)),tuple(by["Sample Gardens"][k] for k in ("site","on","readable","last")))
        self.assertIn("no such board",by["Demo Nursery"]["last"]["why"]); self.assertEqual((False,None),(by["Far Shed"]["readable"],by["Far Shed"]["last"])); self.assertFalse(by["Old Shed"]["on"]); self.assertEqual(["seed"],by["Sampleville Parks"]["words"])
        self.assertEqual([("seed packer",False,"Exampleton, OH",25,["linkedin"]),("gardener",True,None,40,["indeed"])],[tuple(s[k] for k in ("term","remote","location","distance","sites")) for s in d["searches"]])
        self.assertEqual(["plant care"],[w["term"] for w in d["words"]]); self.assertEqual({"Jobicy","Remotive","We Work Remotely"},{b["name"] for b in d["boards"]}); self.assertTrue(d["asked"]["Himalayas"]["ok"]); self.assertIsNone(d["asked"]["LinkedIn"])
    def test_only_what_was_pressed(self):
        """PLACE-2, 7 and 8."""
        self.full(); before = self.saved(); n = before["companies"].index(next(e for e in before["companies"] if e["ats"]=="ashby")); self.do(do="pause",n=n,on=False); after = self.saved(); self.assertFalse(after["companies"][n].pop("enabled")); before["companies"][n].pop("enabled"); self.assertEqual(json.dumps(before),json.dumps(after))
        self.do(do="pause",n=n,on=True); before = self.saved(); entry = self.now()["employers"][n]["entry"]; self.do(do="take",kind="employers",n=n); self.assertNotIn(entry,self.saved()["companies"]); self.do(do="back",kind="employers",n=n,entry=entry); self.assertEqual(json.dumps(before),json.dumps(self.saved()),"put back as it was")
        entry = self.now()["searches"][0]["entry"]; self.do(do="take",kind="searches",n=0); self.assertIn("last one stays",self.do(422,do="take",kind="searches",n=0)); self.do(do="back",kind="searches",n=0,entry=entry); self.assertEqual(json.dumps(before),json.dumps(self.saved()))
        self.assertIn("last one stays",self.do(422,do="take",kind="words",n=0)); self.do(do="word",term="  orchard "); self.assertEqual(["plant care","orchard"],self.saved()["remote_boards"]["himalayas"]["searches"]); self.do(do="take",kind="words",n=0); self.do(do="back",kind="words",n=0,entry="plant care"); self.assertEqual("plant care",self.now()["words"][0]["term"])
    def test_an_entry_that_would_be_refused_today_stays(self):
        """PLACE-2. An earlier version did not check the address."""
        self.full(); s = self.saved(); s["companies"].insert(0,dict(name="Odd Shed",ats="adp",url="https://odd.example.invalid"))
        with sources_db() as c: c.execute("UPDATE job_searches SET data=?",(json.dumps(s),))
        self.assertFalse(self.now()["employers"][0]["readable"]); self.do(do="word",term="orchard"); s["remote_boards"]["himalayas"]["searches"].append("orchard"); self.assertEqual(json.dumps(s),json.dumps(self.saved()))
    def test_pausing_removes_nothing(self):
        """PLACE-7 and 10."""
        self.ready(jobs.only("greenhouse","lever")); self.fetch(); held = self.postings(); self.do(do="pause",n=0,on=False); self.do(do="take",kind="employers",n=1); asked = len(self.sites.asked); self.assertEqual({k:p["active"] for k,p in held.items()},{k:p["active"] for k,p in self.postings().items()})
        self.fetch(); self.assertEqual(asked,len(self.sites.asked)); self.assertEqual(2,sum(p["active"] for p in self.postings().values()))
    def test_a_search(self):
        """PLACE-8."""
        self.full(); self.do(do="search",term="bulb sorter",remote=False,location="Exampleton, OH",distance=15); self.do(do="search",term="bulb sorter",remote=True)
        self.assertEqual([("bulb sorter",False,"Exampleton, OH",15,[]),("bulb sorter",True,None,40,[])],[tuple(s[k] for k in ("term","remote","location","distance","sites")) for s in self.saved()["jobspy"]["searches"][-2:]]); self.assertEqual((20,48,["linkedin"]),tuple(self.saved()["jobspy"][k] for k in ("results_wanted","hours_old","sites")))
        for says,more in (("already",dict(term="BULB sorter",remote=True)),("needs a place",dict(term="x",remote=False)),("miles",dict(term="x",remote=False,location="Exampleton",distance=900)),("words",dict(term=" ",remote=True)),("cannot be used",dict(term="x",remote=True,more=1))): self.assertIn(says,self.do(422,do="search",**more))
        self.assertIn("already",self.do(422,do="word",term="Plant care")); self.do(do="search",term="bulb sorter",remote=False,location="Demoville, OH")
        for _ in range(95): self.do(do="search",term=f"x{_}",remote=True)
        self.assertEqual(100,len(self.saved()["jobspy"]["searches"])); self.do(422,do="search",term="one too many",remote=True)
    def test_how_it_went_is_of_this_employer(self):
        """PLACE-1. Two of one name are not told apart, and a new one does not get what an earlier one gave."""
        s = jobs.only("lever"); s["companies"] += [{**s["companies"][0],"slug":"other"}]; self.ready(s); self.fetch(); self.assertEqual([None,None],[e["last"]["ok"] for e in self.now()["employers"]])
        self.ready(jobs.only("lever","greenhouse")); self.fetch(); n = next(n for n,e in enumerate(self.now()["employers"]) if e["site"]=="Lever"); self.assertTrue(self.now()["employers"][n]["last"]["ok"]); self.do(do="take",kind="employers",n=n); self.do(do="employer",link="https://jobs.lever.co/other",name="Demo Nursery"); self.assertIsNone(self.now()["employers"][-1]["last"])
    def test_lists_that_no_longer_fit(self):
        self.full()
        with sources_db() as c: c.execute("UPDATE job_searches SET data='{\"companies\":4}'")
        self.assertIn("no longer fit",self.now()["problem"]); self.assertIn("no longer fit",self.do(409,do="word",term="x")); self.assertIn("no longer fit",self.look("https://jobs.lever.co/x",409)["detail"])
    def test_from_nothing(self):
        """The first entry needs no file."""
        self.assertEqual((0,None,[]),tuple(self.now()[k] for k in ("revision","problem","employers"))); self.do(do="search",term="seed packer",remote=True); self.do(do="word",term="orchard"); self.do(do="employer",link="https://jobs.lever.co/fern-co",name="Fern & Co")
        self.assertEqual((3,["linkedin","indeed"]),(self.now()["revision"],self.now()["searches"][0]["sites"])); self.assertIsNone(self.get("owner","job-search/searches")["problem"])
    def test_the_only_place_stays(self): self.ready(jobs.only("lever")); self.assertIn("nowhere to look",self.do(422,do="take",kind="employers",n=0))
    def test_changed_elsewhere_and_counted_once(self):
        """PLACE-9."""
        self.full(); old = self.now()["revision"]; first = self.do(revision=old,rid="same",do="word",term="orchard"); self.assertEqual(first,self.do(revision=old,rid="same",do="word",term="orchard")); self.assertEqual(old+1,self.now()["revision"]); self.assertIn("changed elsewhere",self.do(409,revision=old,do="pause",n=0,on=False)); self.assertTrue(self.now()["employers"][0]["on"])
        self.assertIn("not on the list",self.do(422,do="pause",n=99,on=False))
    def test_only_the_owner_and_no_trace(self):
        """PLACE-11."""
        self.full(); self.scoped("w","worker","read","task"); self.get("w","job-search/places",403); self.refused(403,"w","job-search/places",revision=1,change="{}"); self.refused(403,"w","job-search/places/look",link="https://jobs.lever.co/x")
        self.do(do="employer",link="https://jobs.lever.co/quietfern",name="Quiet Fern"); self.look("https://jobs.lever.co/otherfern")
        with sources_db() as c: told = [t for t, in c.execute("SELECT name FROM sqlite_master WHERE type='table'") if t!="job_searches" and any("quietfern" in str(r).lower() or "quiet fern" in str(r).lower() or "otherfern" in str(r).lower() for r in c.execute(f"SELECT * FROM {t}"))]
        self.assertEqual([],told)
class AddOne(Places):
    def test_which_employer(self):
        """PLACE-3. Every link that is known gives an entry that a fetch can read."""
        for link,(site,known,name) in LINKS.items():
            with self.subTest(link): e,guess = places.at_link(link); self.assertEqual((site,known,name),(e["ats"],e.get("slug") or e["url"],guess)); self.assertTrue(sources.readable(places.job_records.Employer.model_validate({**e,"name":"x"}).model_dump()))
        for link,known in (("https://jobs.lever.co/ni","ni"),("https://boards.greenhouse.io/fern/jobs/1?utm_campaign="+"spring-"*90,"fern"),("https://fern.wd5.myworkdayjobs.com/en-us/External","https://fern.wd5.myworkdayjobs.com/External"),("https://fern.wd5.myworkdayjobs.com/hr/introduceYourself","https://fern.wd5.myworkdayjobs.com/hr")): e = places.at_link(link)[0]; self.assertEqual(known,e.get("slug") or e["url"])
        self.assertEqual("eu",places.at_link("https://jobs.eu.lever.co/fern")[0]["region"]); self.assertEqual({k for k in places.SITES if k!="peoplesoft"},{v[0] for v in LINKS.values()},"every site has a link here")
    def test_other_links(self):
        """PLACE-3."""
        self.full(); asked = len(self.sites.asked)
        for link,says in (("https://jobs.example.invalid/fern","cannot tell"),("https://boards.greenhouse.io","cannot tell"),("https://boards.greenhouse.io.example.invalid/fern","cannot tell"),("https://apply.workable.com/j/ABC","cannot tell"),(f"https://recruiting.paylocity.com/Recruiting/Jobs/Details/12","cannot tell"),("https://www.icims.com/x","cannot tell"),("https://jobs.smartrecruiters.com/ni/FernCo/1","cannot tell"),("https://www.governmentjobs.com/careers/home/index","cannot tell"),("https://"+"a"*600+".wd1.myworkdayjobs.com/x","cannot tell"),
            ("https://www.linkedin.com/company/fern","cannot tell"),("https://jobs.lever.co/..","cannot tell"),("http://jobs.lever.co/fern","https"),("https://me:hunter22x@a.example.invalid/fern","sign-in"),("https://jobs.lever.co:8443/fern/x y","https")):
            with self.subTest(link): self.assertIn(says,self.look(link,422)["detail"]); self.assertIn(says,self.do(422,do="employer",link=link,name="Fern"))
        self.assertEqual(asked,len(self.sites.asked))
    def test_looked_at_first(self):
        """PLACE-4."""
        self.full(); before = self.saved(); self.sites.has["lever"] = [1,2,3]; d = self.look("https://jobs.lever.co/fern-co"); self.assertEqual(("Lever","Fern Co",3,True,None,None,False),tuple(d[k] for k in ("site","name","found","whole","why","held","words"))); self.assertEqual((before,{}),(self.saved(),self.postings()))
        self.sites.broken["lever"] = (404,b"",{}); d = self.look("https://jobs.lever.co/fernn"); self.assertIsNone(d["found"]); self.assertIn("no such board",d["why"]); n = len(self.sites.asked)
        with patch.object(job_fetch,"_running",True): self.assertIn("fetch is running",self.look("https://jobs.lever.co/fern-co")["why"])
        with places.job_add._one: self.look("https://jobs.lever.co/fern-co",409)
        os.environ.pop("ATLAS_JOB_FETCH"); self.assertIn("switched off",self.look("https://jobs.lever.co/fern-co")["why"]); self.assertEqual(n,len(self.sites.asked))
    def test_no_fetch_meanwhile(self):
        """PLACE-4. A fetch keeps notes of its own of which site wants rest, and would write over what the look learned."""
        self.full(); self.clock += job_fetch.BOARD_GAP; says = []
        def read(e,web): says.append(self.refused(409,"owner","job-search/fetch")); job_fetch.tick(); says.append(job_fetch._running); return [],True,{}
        with patch.dict(sources.COMPANY,lever=read): self.assertEqual(0,self.look("https://jobs.lever.co/fern-co")["found"])
        self.assertIn("reading a link",says[0]); self.assertFalse(says[1]); self.assertTrue(self.fetch(60)["sources"])
    def test_a_look_at_workday_ends_its_connection(self):
        """PLACE-4 and FETCH-13. Also when nothing usable came."""
        self.full(); ended = []; real = sources.Web.close
        def close(web): ended.append(bool(web.line)); real(web)
        with patch.object(sources.Web,"close",close):
            self.look("https://birch.wd5.myworkdayjobs.com/External"); self.sites.broken["workday"] = (500,b"",{}); self.look("https://birch.wd5.myworkdayjobs.com/External")
        self.assertEqual([True,True],ended)
    def test_a_site_that_asked_for_rest(self):
        """PLACE-4. It is left alone by the page and by the next fetch."""
        self.full(); self.sites.broken["lever"] = (429,b"",{"Retry-After":"7200"}); self.assertIn("slow down",self.look("https://jobs.lever.co/fern-co")["why"]); del self.sites.broken["lever"]; n = len(self.sites.asked); self.assertIn("slow down",self.look("https://jobs.lever.co/fern-co")["why"]); self.assertEqual(n,len(self.sites.asked))
        self.assertIn("slow down",self.by(self.fetch(60))["Demo Nursery (lever)"]["why"])
    def test_a_look_meets_a_check_for_automated_visitors(self):
        """JOB-07, FETCH-15. The page's own look stops there too, and neither it nor a fetch asks Workday again."""
        self.full(); self.sites.says = lambda url:(429,{"cf-mitigated":"challenge"}) if url.host.endswith(".myworkdayjobs.com") else None; link = "https://birch.wd5.myworkdayjobs.com/External"; n = len(self.sites.asked)
        for _ in range(2): self.assertIn("checks for automated visitors",self.look(link)["why"]); self.assertEqual(n+1,len(self.sites.asked))
        self.fetch(job_fetch.DAY*2); self.assertFalse([u for u in self.sites.asked[n+1:] if u.host.endswith(".myworkdayjobs.com")])
    def test_added_and_read(self):
        """PLACE-3 and 10."""
        self.ready(jobs.only("greenhouse")); self.do(do="employer",link="https://jobs.lever.co/demonursery",name=" Fern & Co ",place="Exampleton, OH"); self.fetch(); self.assertIn("Fern & Co",{p["company"] for p in self.postings().values()}); self.assertEqual("Exampleton, OH",self.saved()["companies"][-1]["place"])
    def test_on_the_list_already(self):
        """PLACE-5."""
        self.full(); self.do(do="employer",link=f"https://recruiting.paylocity.com/Recruiting/Jobs/All/{ID}",name="Fern"); asked = len(self.sites.asked)
        for link,name in (("https://boards.greenhouse.io/SampleGardens","Sample Gardens"),("https://sampleville.wd5.myworkdayjobs.com/en-US/external","Sampleville Parks"),(f"https://recruiting.paylocity.com/recruiting/jobs/All/{ID.upper()}/x","Fern")):
            with self.subTest(link): self.assertEqual(name,self.look(link)["held"]); self.assertIn(name,self.do(422,do="employer",link=link,name="Another"))
        self.assertEqual(asked,len(self.sites.asked)); self.do(do="employer",link=f"https://recruiting.paylocity.com/Recruiting/Jobs/All/{ID[:-1]}2",name="Fern again"); eu = "https://jobs.eu.lever.co/demonursery"; self.assertIsNone(self.look(eu)["held"])
        taleo,adp = "https://phe.tbe.taleo.net/phe01/ats/careers/v2/searchResults?org=FERN&cws=",f"https://workforcenow.adp.com/mascsr/default/mdf/recruitment/recruitment.html?cid={ID}&ccId="
        for n in "12": self.do(do="employer",link=taleo+n,name="Taleo "+n); self.do(do="employer",link=adp+n,name="Adp "+n)
        self.assertIn("Adp 2",self.do(422,do="employer",link=adp.replace(ID,ID.upper())+"2",name="Else")); self.assertIn("Taleo 1",self.do(422,do="employer",link=taleo.replace("FERN","fern")+"1",name="Else")); self.assertIn("a name of its own",self.do(422,do="employer",link=taleo+"3",name="taleo 1"))
    def test_words_for_workday(self):
        """PLACE-6."""
        self.full(); self.assertTrue(self.look("https://fern.wd5.myworkdayjobs.com/External")["words"]); self.do(do="employer",link="https://fern.wd5.myworkdayjobs.com/External",name="Fern",words=["seed"," bulb "]); self.assertEqual(["seed","bulb"],self.saved()["companies"][-1]["search"])
        self.assertIn("Only a Workday",self.do(422,do="employer",link="https://jobs.lever.co/fern",name="Fern",words=["seed"])); self.assertIn("name",self.do(422,do="employer",link="https://jobs.lever.co/fern",name=" ")); self.assertIn("The titles cannot",self.do(422,do="employer",link="https://fern2.wd5.myworkdayjobs.com/External",name="F",words=["x"*101]))
def sources_db():
    from core import store
    return store()
if __name__=="__main__": unittest.main()
