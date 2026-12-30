"""JOB-07: Atlas fetches new postings. The job boards are pretend and every employer, posting and search is made up."""
import contextlib, hashlib, io, json, os, sqlite3, tempfile, threading, time, unittest
from pathlib import Path
from unittest.mock import patch
import httpx
from api_case import OWNER, ApiCase, lasting
import app, job_fetch, job_records, job_search_import as imp, job_sources as sources
import test_job_search as kept, test_job_search_import as older

PACK = "Pack seeds at the bench. Keep the nursery tidy."
def listed(site,n,title="Seed Packer",where="Exampleton, OH",text=PACK):
    """One posting as each site gives it."""
    return dict(
        greenhouse=dict(id=n,title=title,absolute_url=f"https://jobs.example.invalid/g/{n}",location=dict(name=where),content=f"<p>{text}</p>"),
        lever=dict(id=f"L{n}",text=title,hostedUrl=f"https://jobs.example.invalid/l/{n}",categories=dict(allLocations=[where]),descriptionPlain=text,createdAt=1798000000000),
        ashby=dict(id=f"A{n}",title=title,jobUrl=f"https://jobs.example.invalid/a/{n}",location=where,descriptionPlain=text),
        smartrecruiters=dict(id=f"S{n}",name=title,location=dict(fullLocation=where)),
        workable=dict(shortcode=f"W{n}",title=title,location=dict(city="Exampleton",region="OH")),
        workday=dict(externalPath=f"/job/{n}",title=title,locationsText=where,postedOn="Posted Yesterday"),
        himalayas=dict(guid=f"https://himalayas.app/companies/sample/jobs/h{n}",companySlug="sample",companyName="Far Gardens",title=title,description=text,locationRestrictions=["United States"]),
        jobicy=dict(id=n,companyName="Far Nursery",jobTitle=title,url=f"https://jobicy.com/jobs/{n}",jobGeo="USA",jobDescription=text),
        remotive=dict(id=n,company_name="Far Seeds",title=title,url=f"https://remotive.com/jobs/{n}",candidate_required_location="Worldwide",description=text),
        weworkremotely=f"<item><title>Far Bulbs: {title}</title><link>https://weworkremotely.com/remote-jobs/w{n}</link><region>Anywhere in the World</region><description><![CDATA[<p>{text}</p>]]></description></item>")[site]
# What each site's ID for posting n is in the older app, so that both apps give it the same one.
EXTERNAL = dict(greenhouse="samplegardens:{}",lever="demonursery:L{}",ashby="exampletonseeds:A{}",smartrecruiters="PetalYard:S{}",workable="bulb-house:W{}",workday="sampleville:/job/{}",
    himalayas="h{}@sample",jobicy="{}",remotive="{}",weworkremotely="w{}")
def ident(site,n): return hashlib.sha1(f"{site}:{EXTERNAL[site].format(n)}".encode()).hexdigest()[:12]
HOSTS = {"boards-api.greenhouse.io":"greenhouse","api.lever.co":"lever","api.ashbyhq.com":"ashby","api.smartrecruiters.com":"smartrecruiters","apply.workable.com":"workable",
    "sampleville.wd5.myworkdayjobs.com":"workday","himalayas.app":"himalayas","jobicy.com":"jobicy","remotive.com":"remotive","weworkremotely.com":"weworkremotely"}
def lists():
    """Lists that are not the example."""
    s = json.loads(job_records.EXAMPLE_SEARCHES.read_text(encoding="utf-8"))
    s["companies"][-1]["search"] = ["seed"]
    return s
def only(*sites):
    s = lists()
    return dict(companies=[e for e in s["companies"] if e["ats"] in sites],remote_boards={k:v for k,v in s["remote_boards"].items() if k in sites})

class Sites:
    """Stands in for every job board."""
    def __init__(self): self.has,self.asked,self.broken,self.hold = {site:[1] for site in EXTERNAL},[],{},None
    def rows(self,site): return [listed(site,n) if isinstance(n,int) else listed(site,**n) for n in self.has[site]]
    def __call__(self,request):
        url = request.url; self.asked.append(url)
        site = HOSTS[url.host]
        if self.hold: self.hold.wait(10)
        if site in self.broken:
            how = self.broken[site]
            if how=="offline": raise httpx.ConnectError("no route to "+str(url))
            code,body,more = how
            return httpx.Response(code,headers=more,stream=httpx.ByteStream(body))
        text = "<p>"+PACK+"</p>"
        if url.path.endswith("/S1") or "/postings/S" in url.path: data = dict(jobAd=dict(sections=dict(jobDescription=dict(title="The job",text=text))))
        elif "/api/v2/accounts/" in url.path: data = dict(description=text)
        elif site=="workday" and "/job/" in url.path: data = dict(jobPostingInfo=dict(jobDescription=text,location="Exampleton, OH"))
        elif site=="weworkremotely": return httpx.Response(200,stream=httpx.ByteStream(('<?xml version="1.0"?><rss><channel>'+"".join(self.rows(site))+"</channel></rss>").encode()))
        else:
            rows = self.rows(site)
            data = dict(greenhouse=dict(jobs=rows),lever=rows,ashby=dict(jobs=rows),smartrecruiters=dict(content=rows,totalFound=len(rows)),workable=dict(results=rows),
                workday=dict(jobPostings=rows),himalayas=dict(jobs=rows),jobicy=dict(jobs=rows),remotive=dict(jobs=rows))[site]
        return httpx.Response(200,stream=httpx.ByteStream(json.dumps(data).encode()))

class Fetching(ApiCase):
    def setUp(self):
        super().setUp()
        self.sites = Sites()
        for p in (patch.object(sources,"TRANSPORT",httpx.MockTransport(self.sites)),patch.object(sources,"GAP",0),patch.object(sources,"SLOW_GAP",0),patch.dict(os.environ,{"ATLAS_JOB_FETCH":"on"})):
            p.start(); self.addCleanup(p.stop)
        job_fetch._running,job_fetch._thread = False,None
        self.addCleanup(self.ended); self.get("owner","job-search")
    def ready(self,searches=None):
        self.ok("owner","job-search/settings",revision=self.get("owner","job-search/settings")["revision"],settings=json.dumps(kept.own()))
        self.ok("owner","job-search/searches",revision=self.get("owner","job-search/searches")["revision"],searches=json.dumps(searches or lists()))
    def ended(self):
        if job_fetch._thread: job_fetch._thread.join(30); self.assertFalse(job_fetch._thread.is_alive())
    def fetch(self,later=job_fetch.BOARD_GAP):
        """Fetch now, after enough time that nothing holds it back."""
        self.clock += later
        self.ok("owner","job-search/fetch"); self.ended()
        return self.get("owner","job-search/fetch")["last"]
    def postings(self): return {r["id"]:r for r in self.get("owner","job-search/records/postings")["rows"]}
    def by(self,last): return {r["name"]:r for r in last["sources"]}

    def test_off_asks_nothing(self):
        """FETCH-1."""
        self.ready(); os.environ.pop("ATLAS_JOB_FETCH")
        self.assertEqual("Fetching is switched off",self.refused(409,"owner","job-search/fetch")); job_fetch.tick()
        self.assertEqual((False,False,None),tuple(self.get("owner","job-search/fetch")[k] for k in ("on","running","last")))
        for value in ("1","ON","true"):
            os.environ["ATLAS_JOB_FETCH"] = value; job_fetch.tick()
        self.assertEqual([],self.sites.asked); self.assertIsNone(job_fetch._thread)
    def test_without_lists_or_rules_nothing_is_asked(self):
        self.assertIn("settings are missing",self.refused(409,"owner","job-search/fetch"))
        self.ok("owner","job-search/settings",revision=0,settings=json.dumps(kept.own()))
        self.assertIn("list of employers and searches is missing",self.refused(409,"owner","job-search/fetch")); job_fetch.tick()
        self.assertEqual([],self.sites.asked)
    def test_only_the_owner(self):
        self.ready(); self.scoped("w","worker","read","task")
        for path in ("job-search/fetch","job-search/searches"): self.get("w",path,403)
        self.refused(403,"w","job-search/fetch"); self.refused(403,"w","job-search/searches",revision=1,searches=json.dumps(lists()))
        self.assertEqual([],self.sites.asked)
    def test_every_source(self):
        """FETCH-3 and FETCH-5. Each posting gets the ID the older app gives it."""
        for site in self.sites.has: self.sites.has[site] = [1,dict(n=2,title="Head Seed Packer")]
        self.ready(); last = self.fetch()
        self.assertEqual([],[r for r in last["sources"] if not r["ok"]]); self.assertEqual(10,len(last["sources"]))
        got = self.postings(); self.assertEqual({ident(s,1) for s in EXTERNAL},set(got)); self.assertEqual(10,last["added"])
        for site in EXTERNAL: self.assertEqual((site,EXTERNAL[site].format(1),1),tuple(got[ident(site,1)][k] for k in ("source","external_id","active")))
        self.assertEqual({"https"},{u.scheme for u in self.sites.asked}); self.assertEqual(set(HOSTS),{u.host for u in self.sites.asked})
        for site in ("smartrecruiters","workable","workday"):
            one = self.get("owner","job-search/postings/"+ident(site,1))
            self.assertIn("Pack seeds",one["posting"]["text"],site); self.assertTrue(one["fetched"]); self.assertIsNone(one["rating"]["rank"]); self.assertIn("salary unknown",one["rating"]["reasons"])
        full = [u for u in self.sites.asked if u.path.endswith(("/S2","/W2","/job/2"))]
        self.assertEqual([],full,"A posting that the rules drop is not read in full")
        shown = self.ok("owner","job-search/find",order="newest")["rows"]; self.assertEqual({"none"},{p["status"] for p in shown}); self.assertEqual({None},{p["rank"] for p in shown})
        before = len(self.sites.asked); again = self.fetch()
        self.assertEqual((0,10),(again["added"],len(self.postings())))
        self.assertFalse([u for u in self.sites.asked[before:] if "/job/" in u.path or "/S1" in u.path or "/accounts/" in u.path and "v2" in u.path],"Nothing held is read in full again")
        audit = lasting(json.dumps(self.get("owner","audit")))
        for private in ("samplegardens","Seed Packer","Sample Gardens","Exampleton"): self.assertNotIn(private,audit)
    def test_a_source_that_fails_changes_nothing(self):
        """FETCH-4."""
        self.ready(only("greenhouse","lever","ashby","jobicy","remotive","weworkremotely")); self.fetch(); before = self.postings()
        for site in self.sites.has: self.sites.has[site] = [{"n":3,"title":"Seed Packer, days"}]
        self.sites.broken = dict(greenhouse=(500,b"",{}),lever="offline",ashby=(302,b"",{"Location":"https://elsewhere.example.invalid/"}),jobicy=(200,b"<html>",{}),
            remotive=(200,b"x"*200,{}),weworkremotely=(200,b"nothing",{}))
        with patch.object(sources,"LARGEST",100): last = self.fetch()
        said = self.by(last)
        self.assertEqual(["refused with status 500","could not be reached","sent Atlas to another address","answer not readable","answer too large","answer not readable"],[r["why"] for r in said.values()])
        self.assertEqual(before,self.postings()); self.assertEqual(0,last["added"])
        self.assertNotIn("elsewhere",{u.host for u in self.sites.asked})
        for private in ("http","samplegardens","route to"): self.assertNotIn(private,json.dumps([r["why"] for r in last["sources"]]))
        del self.sites.broken["lever"]; self.assertTrue(self.by(self.fetch())["Demo Nursery (lever)"]["ok"]); self.assertIn(ident("lever",3),self.postings())
    def test_one_failed_request_loses_the_whole_source_and_slow_down_is_obeyed(self):
        s = only("workday","greenhouse"); s["companies"].append(dict(name="Second Parks",ats="workday",url="https://second.wd5.myworkdayjobs.com/External")); self.ready(s)
        self.sites.has["workday"] = [1,2]
        real = self.sites.__call__
        def slow(request):
            if request.url.path.endswith("/job/2"): self.sites.asked.append(request.url); return httpx.Response(429,stream=httpx.ByteStream(b""))
            return real(request)
        with patch.object(sources,"TRANSPORT",httpx.MockTransport(slow)): last = self.fetch()
        said = self.by(last)
        self.assertEqual({"the site asked Atlas to slow down"},{r["why"] for n,r in said.items() if "workday" in n}); self.assertEqual({ident("greenhouse",1)},set(self.postings()))
        self.assertNotIn("second.wd5.myworkdayjobs.com",{u.host for u in self.sites.asked},"Every Workday site is behind one front door")
    def test_limits_on_requests(self):
        self.ready(only("workday","greenhouse"))
        with patch.object(sources,"MOST_SOURCE",1): last = self.fetch()
        self.assertEqual("needs more requests than one run allows",self.by(last)["Sampleville Parks (workday)"]["why"])
        with patch.object(job_fetch,"DETAILS",1):
            self.sites.has["workday"] = [1,dict(n=2,title="Seed Packer II")]; last = self.fetch()
        self.assertEqual(1,self.by(last)["Sampleville Parks (workday)"]["waiting"]); self.assertEqual(2,len(self.postings()))
        self.fetch(); self.assertIn(ident("workday",2),self.postings())
    def test_closed(self):
        """FETCH-6."""
        self.ready(only("greenhouse","workday","jobicy"))
        for site in ("greenhouse","workday","jobicy"): self.sites.has[site] = [1,dict(n=2,title="Seed Packer II")]
        self.fetch(); active = lambda site,n:self.postings()[ident(site,n)]["active"]
        for site in ("greenhouse","workday","jobicy"): self.sites.has[site] = []
        self.fetch(); self.assertEqual([1]*6,[active(s,n) for s in ("greenhouse","workday","jobicy") for n in (1,2)],"A board that answers with nothing closes nothing")
        for site in ("greenhouse","workday","jobicy"): self.sites.has[site] = [1]
        last = self.fetch(); self.assertEqual([0,0,1],[active(s,2) for s in ("greenhouse","workday","jobicy")]); self.assertEqual(1,self.by(last)["Sample Gardens (greenhouse)"]["closed"])
        self.fetch(job_fetch.UNSEEN+1); self.assertEqual((0,1),(active("jobicy",2),active("jobicy",1)))
        self.sites.has["greenhouse"] = [1,dict(n=2,title="Seed Packer II")]; self.fetch(); self.assertEqual(1,active("greenhouse",2),"Listed again")
        self.sql("UPDATE job_postings SET link_status='closed',active=0 WHERE id=?",ident("greenhouse",2)); self.fetch(); self.assertEqual(0,active("greenhouse",2))
    def test_a_board_not_read_in_full_closes_nothing(self):
        self.ready(only("workday")); self.sites.has["workday"] = [1]; self.fetch()
        self.sites.has["workday"] = [dict(n=n,title="Head Seed Packer") for n in range(100,120)]
        self.fetch(); self.assertEqual(1,self.postings()[ident("workday",1)]["active"])
    def test_how_often(self):
        """FETCH-7."""
        self.ready(only("greenhouse","remotive")); self.fetch()
        self.assertIn("a short time ago",self.refused(429,"owner","job-search/fetch")); self.assertEqual(job_fetch.moment(self.clock+job_fetch.PAUSE),self.get("owner","job-search/fetch")["fetch_from"])
        before = len(self.sites.asked); last = self.fetch(job_fetch.PAUSE)
        self.assertEqual("read a short time ago",self.by(last)["Remotive"]["why"]); self.assertEqual(["boards-api.greenhouse.io"],[u.host for u in self.sites.asked[before:]])
        for _ in range(job_fetch.A_DAY-2): self.fetch(job_fetch.PAUSE)
        self.clock += job_fetch.PAUSE; self.refused(429,"owner","job-search/fetch")
        self.clock += job_fetch.DAY; before = len(self.sites.asked); job_fetch.tick(); self.ended(); self.assertGreater(len(self.sites.asked),before)
        before = len(self.sites.asked); self.clock += job_fetch.EVERY-1; job_fetch.tick(); self.ended(); self.assertEqual(before,len(self.sites.asked))
        self.clock += 1; job_fetch.tick(); self.ended(); self.assertGreater(len(self.sites.asked),before)
    def test_one_at_a_time_and_the_rest_of_atlas_goes_on(self):
        self.ready(only("greenhouse")); self.sites.hold = threading.Event(); self.addCleanup(self.sites.hold.set)
        self.assertTrue(self.ok("owner","job-search/fetch")["running"])
        self.assertTrue(self.get("owner","job-search/fetch")["running"]); self.get("owner","job-search"); self.clock += 3600
        self.assertEqual("A fetch is already running",self.refused(409,"owner","job-search/fetch")); job_fetch.tick()
        self.sites.hold.set(); self.ended(); self.assertEqual((1,False),(len(self.sites.asked),self.get("owner","job-search/fetch")["running"]))
    def test_the_owners_lists(self):
        """FETCH-2."""
        def refused(change,words):
            s = lists(); change(s)
            with self.assertRaisesRegex(ValueError,words): job_records.searches(json.dumps(s))
        example = job_records.EXAMPLE_SEARCHES.read_text(encoding="utf-8")
        with self.assertRaisesRegex(ValueError,"made-up example"): job_records.searches(example)
        refused(lambda s:s["companies"][0].update(slug="../x"),r"companies\.1\.slug")
        for url in ("https://example.invalid/External","http://a.wd5.myworkdayjobs.com/External","https://a.wd5.myworkdayjobs.com.example.invalid/External","https://a.wd5.myworkdayjobs.com/","https://u"+chr(64)+"a.wd5.myworkdayjobs.com/External"):
            refused(lambda s:s["companies"][-1].update(url=url),r"companies\.6\.url")
        refused(lambda s:s["remote_boards"]["jobicy"].update(industries=["a b"]),r"jobicy\.industries")
        refused(lambda s:s["remote_boards"]["remotive"].update(categories=[]),"remotive")
        refused(lambda s:s.update(other=1),"nothing else"); refused(lambda s:s.update(companies=[],remote_boards={}),"names no employer")
        self.assertIn("seed",json.dumps(job_records.searches(json.dumps(lists()))))
        self.ready(dict(companies=[dict(name="Sample Gardens",ats="icims",url="https://jobs.example.invalid",tags=["x"]),dict(name="Off",ats="lever",slug="off",enabled=False),dict(name="Demo",ats="lever",slug="demonursery")]))
        self.assertEqual(dict(employers=1,boards=0,unread=dict(icims=1)),self.get("owner","job-search/fetch")["lists"])
        self.fetch(); self.assertEqual({"api.lever.co"},{u.host for u in self.sites.asked})
    def test_the_import_command(self):
        with tempfile.TemporaryDirectory() as d:
            companies,boards = Path(d,"watchlist.json"),Path(d,"boards.json")
            companies.write_text(json.dumps(dict(companies=lists()["companies"]+[dict(name="Elsewhere",ats="oracle",url="https://x.example.invalid")])),encoding="utf-8")
            boards.write_text(json.dumps(dict(remote_boards=lists()["remote_boards"])),encoding="utf-8")
            given = imp.private_searches([companies,boards])
            self.assertEqual((7,4),(len(given["companies"]),len(given["remote_boards"])))
            self.assertEqual("The searches were saved",imp.save_settings(given,self.http,OWNER,what="searches"))
            self.assertEqual("The searches are the same as in Atlas",imp.save_settings(given,self.http,OWNER,what="searches"))
            other = dict(given,companies=given["companies"][:1])
            with self.assertRaisesRegex(imp.Problem,"--replace-searches"): imp.save_settings(other,self.http,OWNER,what="searches")
            imp.save_settings(other,self.http,OWNER,True,"searches")
            out = io.StringIO()
            with contextlib.redirect_stdout(out): self.assertEqual(0,imp.main(["--searches",str(companies),str(boards)]))
            self.assertIn("6 employers and 4 remote boards",out.getvalue()); self.assertIn("oracle, which Atlas does not read yet: 1",out.getvalue())
            for private in ("samplegardens","Sample Gardens","nursery"): self.assertNotIn(private,out.getvalue())
            boards.write_text("{",encoding="utf-8")
            with self.assertRaisesRegex(imp.Problem,"not JSON"): imp.private_searches([boards])
    def test_hostile_markup_is_read_quickly(self):
        start = time.perf_counter()
        for text in ("<"*sources.HTML,"<p"*sources.HTML,"\n "*sources.HTML,"&lt;"*sources.HTML): sources.plain(text)
        self.assertLess(time.perf_counter()-start,5)

    # ---- FETCH-5: one posting, one decision, whichever app brought it first
    def a_copy(self,*posts,decisions=(),end=kept.T3):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.open,self.copy = None,Path(d.name)/"copy.db"
        older.Importing.write(self,dict(postings=list(posts),decisions=list(decisions),ratings=[kept.rated(int(p["id"],16)) for p in posts if not p["duplicate_of"]]),end=end)
    def shut(self): pass
    def bring(self,**more):
        read = imp.Copy(self.copy)
        try: return imp.bring(read,self.http,OWNER,**more)
        finally: read.close()
    def old(self,id=None,external="1",source="greenhouse",**more):
        """A posting as the older app holds it."""
        id = id or ident("greenhouse",1)
        return kept.blank("postings",**{**dict(id=id,source=source,external_id=f"samplegardens:{external}",company="Sample Gardens",title="Seed Packer",location="Exampleton, OH",description="As the older app read it.",
            dedupe_key="sample gardens|seed packer|exampleton",first_seen=kept.T1,last_seen=kept.T2,active=1),**more})
    def said(self,id=None,**more): return kept.decided(1,**{**dict(id=id or ident("greenhouse",1)),**more})
    def decide(self,id,status):
        v = self.get("owner","job-search/postings/"+id)["change"]["version"]
        self.ok("owner","job-search/decide",posting=id,version=v,change=json.dumps(dict(status=status)))
    def one(self):
        rows = self.ok("owner","job-search/find")["rows"]; self.assertEqual(1,len(rows),rows); return rows[0]

    def test_the_copy_first_and_then_the_fetch(self):
        self.a_copy(self.old(),decisions=[self.said()]); self.bring(); self.ready(only("greenhouse"))
        self.decide(ident("greenhouse",1),"interview"); mine = self.get("owner","job-search/records/decisions")["rows"]
        self.assertEqual(0,self.fetch()["added"])
        p = self.one(); self.assertEqual((ident("greenhouse",1),"interview"),(p["id"],p["status"])); self.assertEqual(mine,self.get("owner","job-search/records/decisions")["rows"])
        self.assertEqual("As the older app read it.",self.get("owner","job-search/postings/"+p["id"])["posting"]["text"])
        self.bring(); self.assertEqual(mine,self.get("owner","job-search/records/decisions")["rows"],"The same copy, without --update")
        self.fetch(); self.bring(update=True); self.assertEqual("interview",self.one()["status"])
    def test_the_fetch_first_and_then_the_copy(self):
        self.ready(only("greenhouse")); self.fetch()
        self.a_copy(self.old(),decisions=[self.said()]); self.bring()
        p = self.one(); self.assertEqual((ident("greenhouse",1),"applied"),(p["id"],p["status"]))
        self.assertEqual("As the older app read it.",self.get("owner","job-search/postings/"+p["id"])["posting"]["text"])
        self.fetch(); self.bring(); self.assertEqual("applied",self.one()["status"])
    def test_a_decision_made_in_atlas_on_a_fetched_posting_stays(self):
        self.ready(only("greenhouse")); self.fetch(); self.decide(ident("greenhouse",1),"offer"); mine = self.get("owner","job-search/records/decisions")["rows"]
        self.a_copy(self.old(),decisions=[self.said()]); self.assertEqual(1,self.bring()["kept"])
        self.assertEqual(mine,self.get("owner","job-search/records/decisions")["rows"]); self.assertEqual("offer",self.one()["status"])
    def test_one_job_under_two_ids(self):
        other = "0"*11+"7"
        self.a_copy(self.old(other,"other",source="lever")); self.bring(); self.ready(only("greenhouse"))
        self.assertEqual(0,self.fetch()["added"]); self.assertEqual(other,self.one()["id"])
    def test_one_job_under_two_ids_fetched_first(self):
        other = "0"*11+"7"
        self.ready(only("greenhouse")); self.fetch(); self.a_copy(self.old(other,"other",source="lever"),decisions=[self.said(other)]); self.bring()
        self.assertEqual((other,"applied"),(self.one()["id"],self.one()["status"]))
        self.assertEqual(0,self.fetch()["added"]); self.one()
    def test_a_posting_that_a_copy_gave_is_never_removed(self):
        """STORE-5. The fetch has seen it since, and a later copy holds the same job under another ID instead."""
        self.a_copy(self.old()); self.bring(); self.ready(only("greenhouse")); self.fetch()
        self.a_copy(self.old("0"*11+"7","other",source="lever"),end=kept.T3); self.bring()
        self.assertEqual({ident("greenhouse",1),"0"*11+"7"},set(self.postings()))
    def test_one_job_under_two_ids_decided_in_atlas(self):
        other = "0"*11+"7"
        self.ready(only("greenhouse")); self.fetch(); self.decide(ident("greenhouse",1),"offer")
        self.a_copy(self.old(other,"other",source="lever"),decisions=[self.said(other)]); self.bring()
        rows = self.ok("owner","job-search/find")["rows"]; self.assertEqual({"offer"},{p["status"] for p in rows},rows)
        self.assertEqual(["offer"],[d["status"] for d in self.get("owner","job-search/records/decisions")["rows"] if d["id"]==ident("greenhouse",1)])

if __name__=="__main__": unittest.main()
