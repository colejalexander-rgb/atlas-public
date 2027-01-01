"""JOB-28: the employers on Workday, asked for at Adzuna. Adzuna is pretend, and every employer and posting is made up."""
import io, json, logging, os, unittest
from unittest.mock import patch
import httpx
import job_service as service, job_sources as sources, test_job_fetch as jobs
from api_case import lasting

KEY = dict(ATLAS_ADZUNA_ID="madeupid",ATLAS_ADZUNA_KEY="madeupsecret")
def row(n,company,title="Seed Packer",**more):
    return {**dict(id=str(n),title=title,company=dict(display_name=company),location=dict(area=["US","Ohio","Sample County","Exampleton"],display_name="Exampleton, Sample County"),description="Pack seeds at the bench …",
        created="2026-12-30T08:00:00Z",redirect_url=f"https://www.adzuna.com/land/ad/{n}?utm_source=madeupid",salary_min=90000,salary_max=90000,salary_is_predicted="1"),**more}
class Service(jobs.Fetching):
    def setUp(self):
        super().setUp(); self.rows,self.asks,self.code = {},[],lambda p:200
        inner = self.sites
        def answer(request):
            if request.url.host!=sources.ADZUNA: return inner(request)
            p = dict(request.url.params); self.asks.append(dict(p,page=int(request.url.path.rsplit("/",1)[1])))
            if (code := self.code(p))!=200: return httpx.Response(code,stream=httpx.ByteStream(b""))
            found = self.rows.get(("company",p["company"]) if "company" in p else ("phrase",p["what_phrase"]),[]); at = (self.asks[-1]["page"]-1)*50
            return httpx.Response(200,stream=httpx.ByteStream(json.dumps(dict(results=found[at:at+50])).encode()))
        for p in (patch.object(sources,"TRANSPORT",httpx.MockTransport(answer)),patch.object(sources,"ADZUNA_GAP",0),patch.dict(os.environ,KEY)): p.start(); self.addCleanup(p.stop)
        self.sites.says = lambda url:(429,{"cf-mitigated":"challenge"}) if url.host.endswith(".myworkdayjobs.com") else None
    def lists(self,*names): return dict(companies=[dict(name=n,ats="workday",url=f"https://e{i}.wd5.myworkdayjobs.com/Jobs") for i,n in enumerate(names)],remote_boards={})
    def adzuna(self,last): return self.by(last).get("Adzuna")
    def test_off_without_a_key(self):
        """SERVICE-1."""
        for given in (dict(ATLAS_ADZUNA_ID=""),dict(ATLAS_ADZUNA_KEY=""),dict(ATLAS_ADZUNA_KEY="a b&c")):
            with patch.dict(os.environ,given): self.ready(self.lists("Bulb Works")); self.assertIsNone(self.adzuna(self.fetch())); self.assertFalse(self.get("owner","job-search/places")["service"]["on"])
        self.assertEqual([],self.asks)
    def test_found_judged_and_kept(self):
        """SERVICE-2 to 5."""
        self.rows = {("company","Bulb Works"):[row(1,"Bulb Works, Inc."),row(2,"Bulb Workshop"),row(3,"Bulb Works",title="Head Seed Packer"),row(4,"Bulb Works",redirect_url="https://evil.invalid/4"),row(5,"Bulb Works Ohio",salary_is_predicted="0",title="Seed Packer II")]}
        s = self.lists("Bulb Works","Far Shed"); s["companies"].append(dict(s["companies"][0],name="Resting",url="https://r.wd5.myworkdayjobs.com/Jobs",enabled=False)); s["companies"].append(dict(name="Sample Gardens",ats="greenhouse",slug="samplegardens")); self.sites.has["greenhouse"] = []
        self.ready(s); last = self.fetch(); got = self.adzuna(last)
        self.assertEqual((True,None,3,1),(got["ok"],got["why"],got["found"],got["skipped"]))
        held = {p["external_id"]:p for p in self.postings().values()}; self.assertEqual({"1","5"},set(held))
        self.assertEqual(("adzuna","Bulb Works","Exampleton, Ohio",None),tuple(held["1"][k] for k in ("source","company","location","salary_min"))); self.assertEqual(90000,held["5"]["salary_min"])
        one = self.get("owner","job-search/postings/"+held["1"]["id"]); self.assertIn(service.START,one["rating"]["reasons"])
        self.assertEqual({"Bulb Works","Far Shed"},{p.get("company") or p["what_phrase"] for p in self.asks}); self.assertEqual(["Far Shed"],[p["what_phrase"] for p in self.asks if "what_phrase" in p])
        said = self.get("owner","job-search/places")["service"]; self.assertEqual({"Bulb Works":3,"Far Shed":0},said["seen"]); self.assertTrue(said["on"])
        n = len(self.asks); again = self.fetch(12*3600); self.assertEqual(n,len(self.asks)); self.assertEqual(said["seen"],self.get("owner","job-search/places")["service"]["seen"])
    def test_the_same_job_from_the_older_copy(self):
        """SERVICE-4. It is one job when its Workday posting is listed already."""
        self.sites.says = lambda url:None; s = jobs.only("workday"); name = s["companies"][0]["name"]; self.rows = {("company",name):[row(1,name+" LLC")]}
        self.ready(s); last = self.fetch(); self.assertEqual(1,last["added"]); self.assertEqual({"workday"},{p["source"] for p in self.postings().values()})
    def test_pages_and_limits(self):
        """SERVICE-3. Every employer's newest come before the older ones of any."""
        names = [f"Shed {c}{d}" for c in "abcdef" for d in "ghijk"]; self.rows = {("company",n):[row(i*1000+j,n,title="Head Seed Packer") for j in range(160)] for i,n in enumerate(names)}
        self.ready(self.lists(*names)); got = self.adzuna(self.fetch())
        self.assertEqual(service.MOST,len(self.asks)); self.assertEqual([1]*30+[2]*30+[3]*5,[p["page"] for p in self.asks]); self.assertEqual((True,"needs more requests than one run allows"),(got["ok"],got["why"]))
        self.assertEqual({(str(service.DAYS),"date")},{(p["max_days_old"],p["sort_by"]) for p in self.asks})
    def test_one_failing_name_and_the_pause(self):
        """SERVICE-3."""
        self.rows = {("company",n):[row(i,n)] for i,n in enumerate(("Far Shed","Seed Barn"))}; self.ready(self.lists("Bulb Works","Far Shed","Seed Barn"))
        self.code = lambda p:500 if "Bulb Works" in p.values() else 200
        with patch.object(sources,"ADZUNA_GAP",2.6): got = self.adzuna(self.fetch())
        self.assertEqual((True,2),(got["ok"],got["added"])); self.assertIn(3,self.pace.slept)
    def test_the_longest_not_asked_goes_first(self):
        """SERVICE-3. And the page still says what the others had."""
        names = [f"Shed {c}" for c in "abcdefg"]; self.rows = {("company",n):[row(i,n)] for i,n in enumerate(names)}; self.ready(self.lists(*names))
        with patch.object(service,"MOST",3):
            for _ in range(3): self.adzuna(self.fetch(86400))
        self.assertEqual(names,[p["company"] for p in self.asks][:7]); self.assertEqual(dict.fromkeys(names,1),self.get("owner","job-search/places")["service"]["seen"])
    def test_refusals(self):
        """SERVICE-3. What was read before one counts."""
        self.code = lambda p:401; self.ready(self.lists("Bulb Works","Far Shed")); got = self.adzuna(self.fetch()); self.assertEqual((False,"the key was refused",1),(got["ok"],got["why"],len(self.asks)))
        self.rows = {("company",n):[row(i,n)] for i,n in enumerate(("Bulb Works","Far Shed"))}; self.asks.clear()
        self.code = lambda p:429 if len(self.asks)>1 else 200
        got = self.adzuna(self.fetch(86400)); self.assertEqual((True,sources.SLOWED,1,2),(got["ok"],got["why"],got["added"],len(self.asks)))
    def test_the_key_is_told_to_nobody_else(self):
        """SERVICE-7."""
        out = io.StringIO(); h = logging.StreamHandler(out); root = logging.getLogger(); was = root.level; root.addHandler(h); root.setLevel(logging.INFO); self.addCleanup(lambda:(root.removeHandler(h),root.setLevel(was)))
        self.code = lambda p:500; self.ready(self.lists("Bulb Works")); self.fetch(); self.code = lambda p:200; self.rows = {("company","Bulb Works"):[row(1,"Bulb Works")]}; self.fetch(86400)
        said = out.getvalue()+lasting(json.dumps([self.get("owner",p) for p in ("job-search/fetch","job-search/places","audit")])); self.assertNotIn("madeupsecret",said); self.assertNotIn("Bulb Works",lasting(json.dumps(self.get("owner","audit"))))
        self.assertTrue(all(u.host!=sources.ADZUNA for u in self.sites.asked)); self.assertEqual({"madeupsecret"},{p["app_key"] for p in self.asks}); self.assertNotIn("madeupid",json.dumps(list(self.postings().values())))
    def test_names(self):
        for a,b,is_it in (("Bulb Works","BULB WORKS LLC",1),("Bulb Works","Bulb Works Ohio",1),("Bulb Works Ohio","Bulb Works",1),("Delta","Delta Dental",0),("Delta Dental","Delta",0),("Bulb Works","Bulb",0),("Bulb","Bulbs",0),("Bulb Works","",0)): self.assertEqual(bool(is_it),service.same(a,b),(a,b))
    def test_places(self):
        self.assertEqual("United States",service.place(dict(area=["US"],display_name="United States"))); self.assertEqual("Ohio",service.place(dict(area=["US","Ohio","Sample County"])))

for name in [n for n in dir(jobs.Fetching) if n.startswith("test")]: setattr(Service,name,None)      # those run in their own file
if __name__=="__main__": unittest.main()
