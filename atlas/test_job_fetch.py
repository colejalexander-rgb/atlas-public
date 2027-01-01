"""JOB-07: Atlas fetches new postings. The job boards are pretend and every employer, posting and search is made up."""
import asyncio, contextlib, hashlib, http.server, io, json, os, sqlite3, tempfile, threading, time, unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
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

class Pace:
    """Stands in for the clock that requests are paced by, so that no test waits."""
    def __init__(self): self.now,self.slept = 1000.0,[]
    def monotonic(self): return self.now
    def sleep(self,seconds):
        self.now += seconds
        if seconds: self.slept.append(round(seconds))

class Sites:
    """Stands in for every job board."""
    def __init__(self):
        self.has,self.asked,self.broken,self.hold = {site:[1] for site in EXTERNAL},[],{},None
        self.says = lambda url:None      # (status, headers) to answer this address with, instead of its board
    def rows(self,site): return [listed(site,n) if isinstance(n,int) else listed(site,**n) for n in self.has[site]]
    def __call__(self,request):
        url = request.url; self.asked.append(url)
        site = "workday" if url.host.endswith(".myworkdayjobs.com") else HOSTS[url.host]
        if said := self.says(url): return httpx.Response(said[0],headers=said[1],stream=httpx.ByteStream(b""))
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
            data = dict(greenhouse=dict(jobs=rows),lever=rows,ashby=dict(jobs=rows),smartrecruiters=dict(content=rows,totalFound=len(rows)),workable=dict(results=rows,total=len(rows)),
                workday=dict(jobPostings=rows,total=len(rows)),himalayas=dict(jobs=rows),jobicy=dict(jobs=rows),remotive=dict(jobs=rows))[site]
        return httpx.Response(200,stream=httpx.ByteStream(json.dumps(data).encode()))

class Fetching(ApiCase):
    def setUp(self):
        super().setUp()
        self.sites,self.pace = Sites(),Pace()
        for p in (patch.object(sources,"time",self.pace),patch.object(sources,"TRANSPORT",httpx.MockTransport(self.sites)),patch.object(sources,"GAP",0),patch.object(sources,"SLOW_GAP",0),patch.dict(os.environ,{"ATLAS_JOB_FETCH":"on"})):
            p.start(); self.addCleanup(p.stop)
        job_fetch._running,job_fetch._thread = False,None
        self.addCleanup(self.ended); self.get("owner","job-search")
    def ready(self,searches=None):
        self.ok("owner","job-search/settings",revision=self.get("owner","job-search/settings")["revision"],settings=json.dumps(kept.own()))
        self.ok("owner","job-search/searches",revision=self.get("owner","job-search/searches")["revision"],searches=json.dumps(searches or lists()))
    def ended(self):
        if job_fetch._thread: job_fetch._thread.join(30); self.assertFalse(job_fetch._thread.is_alive())
    def fetch(self,later=job_fetch.ONCE):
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
            self.assertIn("Pack seeds",one["posting"]["text"],site); self.assertFalse(one["fetched"]); self.assertIsNotNone(one["rating"]["rank"]); self.assertIn("salary unknown",one["rating"]["reasons"])
        full = [u for u in self.sites.asked if u.path.endswith(("/S2","/W2","/job/2"))]
        self.assertEqual([],full,"A posting that the rules drop is not read in full")
        shown = self.ok("owner","job-search/find",order="newest")["rows"]; self.assertEqual({"none"},{p["status"] for p in shown}); self.assertEqual({"atlas"},{p["by"] for p in shown})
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
        """FETCH-4 and FETCH-7, for a site other than Workday."""
        self.ready(only("smartrecruiters","greenhouse")); self.sites.has["smartrecruiters"] = [1,2]
        self.sites.says = lambda url:(429,{}) if url.path.endswith("/S2") else None
        last = self.fetch()
        self.assertEqual(["the site asked Atlas to slow down"],[r["why"] for r in last["sources"] if not r["ok"]]); self.assertEqual({ident("greenhouse",1)},set(self.postings()))
        self.assertEqual(1,len([u for u in self.sites.asked if u.path.endswith("/S2")]),"Only Workday is asked again")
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
        searches = only("greenhouse","workday","jobicy"); searches["companies"][-1]["search"] = []
        self.ready(searches)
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
    def pretend(self,answer):
        return patch.object(sources,"TRANSPORT",httpx.MockTransport(lambda r:httpx.Response(200,stream=httpx.ByteStream(json.dumps(answer(r)).encode()))))
    def test_search_words_close_nothing(self):
        """FETCH-6. A board read through words is not read in full."""
        self.sites.has["workday"] = [1,dict(n=2,title="Seed Packer II")]; self.ready(only("workday")); self.fetch()
        self.sites.has["workday"] = [1]; last = self.fetch()
        self.assertEqual((0,[1,1]),(last["sources"][0]["closed"],[p["active"] for p in self.postings().values()]))
    def test_half_a_board_closes_nothing(self):
        """FETCH-6. The first page counts more postings than the pages then give."""
        for site,size,rows_of,count_of,offset_of in (
                ("workday",20,"jobPostings","total",lambda r:json.loads(r.content)["offset"]),
                ("smartrecruiters",100,"content","totalFound",lambda r:int(r.url.params["offset"])),
                ("workable",10,"results","total",lambda r:int(json.loads(r.content).get("token",0)))):
            with self.subTest(site):
                searches,short = only(site),[]
                if site=="workday": searches["companies"][0]["search"] = []
                every = [listed(site,n,title=f"Seed Packer {n}") for n in range(100,100+size+5)]
                def answer(r):
                    if "/job/" in r.url.path: return dict(jobPostingInfo=dict(jobDescription=PACK))
                    if "/postings/" in r.url.path or "/api/v2/" in r.url.path: return {}
                    at = offset_of(r); rows = [] if at and short else every[at:at+size]
                    out = {rows_of:rows,count_of:0 if at and short else len(every)}
                    if site=="workable" and not at: out["nextPage"] = str(size)
                    return out
                self.ready(searches)
                before = len(self.postings())
                with self.pretend(answer),patch.object(job_fetch,"DETAILS",500):
                    self.fetch(); held = sum(p["active"] for p in self.postings().values()); self.assertEqual(before+len(every),len(self.postings()))
                    short.append(1); last = self.fetch()
                self.assertEqual((True,0),(last["sources"][0]["ok"],last["sources"][0]["closed"])); self.assertEqual(held,sum(p["active"] for p in self.postings().values()))
    def test_a_remote_board_that_answers_nothing(self):
        """FETCH-6."""
        boards = ("himalayas","jobicy","remotive","weworkremotely"); self.ready(only(*boards)); self.fetch()
        for site in boards: self.sites.has[site] = []
        last = self.fetch(job_fetch.UNSEEN+1)
        self.assertEqual([(True,0)]*4,[(r["ok"],r["closed"]) for r in last["sources"]]); self.assertEqual([1]*4,[p["active"] for p in self.postings().values()])
    def test_a_failed_remote_board_is_not_asked_again_soon(self):
        """FETCH-7."""
        self.ready(only("jobicy")); self.sites.broken = dict(jobicy=(500,b"",{}))
        self.assertFalse(self.fetch()["sources"][0]["ok"])
        for _ in range(3): self.fetch(job_fetch.PAUSE)
        self.assertEqual(1,len(self.sites.asked)); self.fetch(job_fetch.BOARD_GAP); self.assertEqual(2,len(self.sites.asked))
    def parks(self,*names,boards=("greenhouse",)):
        """Several Workday employers, each with one posting, and then other sources."""
        others = only(*boards)
        return dict(companies=[dict(name=f"{n.title()} Parks",ats="workday",url=f"https://{n}.wd5.myworkdayjobs.com/External") for n in names]+others["companies"],
            remote_boards=others["remote_boards"])
    def asked_of(self,name,since=0): return [u.path for u in self.sites.asked[since:] if u.host.startswith(name+".")]
    def said_of(self,last): return {r["name"].split()[0].lower():r for r in last["sources"] if "(workday)" in r["name"]}
    def refusing(self,*names,how=(429,{})):
        self.sites.says = lambda url:how if url.host.split(".")[0] in names else None
    def test_workday_waits_and_asks_again(self):
        """FETCH-9 and FETCH-12."""
        self.ready(self.parks("alder")); times = iter([1,2])
        self.sites.says = lambda url:(429,{}) if "alder" in url.host and next(times,None) else None
        with patch.object(sources,"GAP",1): last = self.fetch()
        said = self.said_of(last)["alder"]; self.assertEqual((True,1,None),(said["ok"],said["added"],said["why"])); self.assertNotIn("requests",said)
        # The waits it was not given a time for, and then never less than 3 seconds between two Workday requests.
        self.assertEqual([5,10,3,1],self.pace.slept)
        self.assertEqual(4,len(self.asked_of("alder")))
    def test_workday_waits_the_time_it_names(self):
        """FETCH-9."""
        self.ready(self.parks("alder")); times = iter([1])
        self.sites.says = lambda url:(503,{"Retry-After":"40"}) if "alder" in url.host and next(times,None) else None
        self.assertTrue(self.said_of(self.fetch())["alder"]["ok"]); self.assertEqual(40,self.pace.slept[0])
        # Without a time, a 503 is an ordinary failure and is not asked again.
        self.refusing("alder",how=(503,{})); before = len(self.sites.asked)
        said = self.said_of(self.fetch())["alder"]; self.assertEqual((False,"refused with status 503"),(said["ok"],said["why"])); self.assertEqual(1,len(self.asked_of("alder",before)))
    def test_workday_is_left_alone_after_it_goes_on_refusing(self):
        """FETCH-9 and FETCH-14. Nothing more is asked in that run, nor for six hours, and what was not asked has not failed."""
        names = ("alder","birch","cedar"); self.ready(self.parks(*names)); self.refusing("alder")
        last = self.fetch(); said = self.said_of(last)
        self.assertEqual((False,"the site asked Atlas to slow down",5,None),tuple(said["alder"][k] for k in ("ok","why","requests","wait")))
        self.assertEqual([5,0,0],[len(self.asked_of(n)) for n in names]); self.assertEqual([5,10,20,30],self.pace.slept)
        for n in ("birch","cedar"): self.assertEqual(dict(name=said[n]["name"],ok=True,why="Workday asked Atlas to slow down",added=0,asked=False,before=None),said[n])
        self.assertNotIn("asked",said["alder"]); self.assertTrue(last["sources"][-1]["ok"],"The other sources are still read")
        self.sites.says = lambda url:None; before = len(self.sites.asked)
        self.fetch(job_fetch.PAUSE); self.fetch(sources.REST-job_fetch.PAUSE-1); self.assertEqual([0,0,0],[len(self.asked_of(n,before)) for n in names])
        said = self.said_of(self.fetch(job_fetch.PAUSE)); self.assertEqual([0,2,2],[len(self.asked_of(n,before)) for n in names])
        self.assertEqual((True,False,"asked in the last day"),tuple(said["alder"][k] for k in ("ok","asked","why")))
    def test_workday_checks_for_automated_visitors(self):
        """FETCH-15. One such answer is a no: it is not asked again, nor is any other employer there for thirty days."""
        names = ("alder","birch"); mark = {"CF-Mitigated":"Challenge","Retry-After":"5"}
        for code in (429,403,503):
            with self.subTest(code):
                self.sql("DELETE FROM job_fetch"); self.sql("DELETE FROM job_postings"); self.ready(self.parks(*names)); self.refusing(*names,how=(code,mark)); start = len(self.sites.asked); self.pace.slept.clear()
                last = self.fetch(); said = self.said_of(last); self.assertEqual([1,0],[len(self.asked_of(n,start)) for n in names]); self.assertEqual([],self.pace.slept)
                self.assertEqual((False,sources.CHECKS,1),tuple(said["alder"][k] for k in ("ok","why","requests"))); self.assertEqual((True,False,sources.CHECKS),tuple(said["birch"][k] for k in ("ok","asked","why")))
                self.assertTrue(last["sources"][-1]["ok"],"The other sources are still read")
        before = len(self.sites.asked); self.sites.says = lambda url:None
        self.fetch(sources.REST+job_fetch.DAY); said = self.said_of(self.fetch(20*job_fetch.DAY)); self.assertEqual([0,0],[len(self.asked_of(n,before)) for n in names]); self.assertEqual({sources.CHECKS},{r["why"] for r in said.values()})
        self.refusing(*names,how=(429,mark)); self.fetch(9*job_fetch.DAY); self.assertEqual(1,sum(len(self.asked_of(n,before)) for n in names),"One look, and thirty days more")
        self.fetch(29*job_fetch.DAY); self.assertEqual(1,sum(len(self.asked_of(n,before)) for n in names))
        self.sites.says = lambda url:None; self.assertEqual([None,None],[r["why"] for r in self.said_of(self.fetch(2*job_fetch.DAY)).values()],"The check is gone")
        # Halfway through an employer, what was read is kept (FETCH-10). Another site's check is an ordinary failure.
        self.sites.says = lambda url:None; self.sql("DELETE FROM job_fetch"); self.sql("DELETE FROM job_postings"); self.ready(self.parks("alder"))
        self.sites.says = lambda url:(403,mark) if "alder" in url.host and not url.path.endswith("/jobs") else None
        said = self.said_of(self.fetch())["alder"]; self.assertEqual((True,sources.CHECKS),(said["ok"],said["why"]))
        self.sites.says = lambda url:(403,mark); self.ready(only("greenhouse")); self.assertEqual("refused with status 403",self.fetch(job_fetch.DAY)["sources"][0]["why"])
    def test_workday_employers_take_turns(self):
        """FETCH-11. About once a day each, some in one run, the one asked longest ago first, however it went then."""
        names = ("alder","birch","cedar","damson","elm"); self.ready(self.parks(*names)); run = lambda later:(before := len(self.sites.asked),self.fetch(later),self.first_asked(before))[1:]
        with patch.object(job_fetch,"AT_ONCE",2):
            last,asked = run(job_fetch.EVERY); self.assertEqual(["alder","birch"],asked); said = self.said_of(last)
            self.assertEqual([None,None]+["left for a later fetch"]*3,[said[n]["why"] for n in names]); self.assertTrue(all(r["ok"] for r in said.values()))
            self.refusing("cedar",how=(500,{})); self.assertEqual(["cedar","damson"],run(job_fetch.EVERY)[1],"Twelve hours later")
            last,asked = run(job_fetch.EVERY); self.assertEqual(["elm","alder"],asked); self.assertEqual("asked in the last day",self.said_of(last)["damson"]["why"])
            self.assertEqual(["birch","cedar"],run(job_fetch.EVERY)[1],"One that failed waits for its turn as well")
        for _ in range(2): self.assertEqual([],run(job_fetch.PAUSE)[1][2:],"Fetch now asks nobody twice in a day")
        self.assertEqual((13,20*3600),(job_fetch.AT_ONCE,job_fetch.ONCE)); self.assertGreaterEqual(job_fetch.AT_ONCE*2,26)
    def test_two_entries_of_one_board_each_have_a_turn(self):
        """FETCH-11."""
        s = self.parks("alder"); s["companies"].insert(1,dict(s["companies"][0],search=["night"])); self.ready(s)
        self.fetch(); self.assertEqual(3,len(self.asked_of("alder")),"Two lists and one posting")
    def test_one_connection_to_workday(self):
        """FETCH-13. One client and one connection for a run, without a cookie, and an honest name. It ends with the run."""
        made,ended,sent = [],[],[]; real = httpx.AsyncClient
        class Counted(real):
            def __init__(self,**how): made.append(how); super().__init__(**how)
            async def aclose(self): ended.append(1); await super().aclose()
        def answer(r): sent.append(r); out = self.sites(r); out.headers["Set-Cookie"] = "seen=1; Path=/"; return out
        self.ready(self.parks("alder","birch",boards=()))
        with patch.object(sources.httpx,"AsyncClient",Counted),patch.object(sources,"TRANSPORT",httpx.MockTransport(answer)): self.assertTrue(all(r["ok"] for r in self.fetch()["sources"]))
        self.assertEqual((1,1,4),(len(made),len(ended),len(sent))); self.assertEqual((1,1,sources.KEPT),tuple(getattr(made[0]["limits"],k) for k in ("max_connections","max_keepalive_connections","keepalive_expiry")))
        self.assertGreater(sources.KEPT,sources.MOST_WAIT)
        self.assertEqual({(sources.CLIENT,None,sources.JSON,"identity")},{tuple(r.headers.get(k) for k in ("user-agent","cookie","accept","accept-encoding")) for r in sent})
        for name in ("Chrome","Firefox","Safari","Windows"): self.assertNotIn(name,sources.CLIENT)
    def test_the_connection_is_really_kept(self):
        """FETCH-13. A small server on this computer counts its connections, also over a refusal."""
        opened,codes = [],[200,429,200,503,200]
        class Board(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            def setup(self): opened.append(1); super().setup()
            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"])); body = b'{"jobPostings":[]}'
                self.send_response(codes[len(got)]); self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)
            def log_message(self,*a): pass
        server = http.server.ThreadingHTTPServer(("127.0.0.1",0),Board); server.daemon_threads = True; threading.Thread(target=server.serve_forever,daemon=True).start(); self.addCleanup(server.server_close); self.addCleanup(server.shutdown)
        got,url,web = [],f"http://127.0.0.1:{server.server_port}/",sources.Web(60)
        with patch.object(sources,"TRANSPORT",None):
            for _ in codes: got.append(web.kept("x",url,None,{},sources.JSON)[:2])
            self.assertEqual([(c,b'{"jobPostings":[]}' if c==200 else b"") for c in codes],got); self.assertEqual(1,len(opened)); web.close(); web.close()
            codes.append(200); got.append(web.kept("x",url,None,{},sources.JSON)[:2]); self.assertEqual(2,len(opened)); web.close()
    def test_workday_wait_over_a_minute_is_kept_for_later_runs(self):
        """FETCH-9 and FETCH-7. It is not sat out. A time longer than the rest is kept, and a shorter one does not cut the rest short."""
        for named,rest in ((3600,sources.REST),(50000,50000)):
            with self.subTest(named=named):
                self.ready(self.parks("alder","birch")); self.sql("DELETE FROM job_fetch"); self.refusing("alder",how=(429,{"Retry-After":str(named)})); before = len(self.sites.asked)
                said = self.said_of(self.fetch()); self.assertEqual((1,named),(said["alder"]["requests"],said["alder"]["wait"]))
                self.assertEqual((1,0),(len(self.asked_of("alder",before)),len(self.asked_of("birch",before)))); self.assertNotIn(named,self.pace.slept)
                self.sites.says = lambda url:None; before = len(self.sites.asked)
                self.fetch(rest-1); self.assertEqual([],self.first_asked(before))
                self.fetch(job_fetch.PAUSE); self.assertEqual(["birch"],self.first_asked(before))
    def test_workday_keeps_what_was_read(self):
        """FETCH-10. A refused full posting leaves the rest for the next run, and closes nothing."""
        self.ready(self.parks("alder")); self.sites.has["workday"] = [dict(n=9,title="Seed Packer, nights")]; self.fetch()
        self.sites.has["workday"] = [dict(n=n,title=f"Seed Packer {n}") for n in (1,2,3)]
        self.sites.says = lambda url:(429,{}) if "alder" in url.host and url.path.endswith("/job/2") else None
        said = self.said_of(self.fetch())["alder"]
        self.assertEqual((True,1,2,0,"the site asked Atlas to slow down"),tuple(said[k] for k in ("ok","added","waiting","closed","why")))
        self.assertEqual(7,said["requests"],"The list, one posting, and the refused one five times"); self.assertEqual([],[p for p in self.asked_of("alder") if p.endswith("/job/3")])
        self.assertEqual({"Seed Packer, nights","Seed Packer 1"},{p["title"] for p in self.postings().values() if p["active"] and p["source"]=="workday"})
        self.sites.says = lambda url:None; said = self.said_of(self.fetch())["alder"]
        self.assertEqual((True,2,0,1),tuple(said[k] for k in ("ok","added","waiting","closed")))
    def test_workday_takes_only_its_share(self):
        """FETCH-9. It stops at its share of requests or time, and the sources after it are still read."""
        self.ready(self.parks("alder","birch","cedar"))
        with patch.object(sources,"WORKDAY_MOST",3): last = self.fetch()
        said = self.said_of(last); self.assertEqual((None,None,False),tuple(said[n].get("asked") for n in ("alder","birch","cedar")))
        self.assertEqual((0,1),(said["birch"]["added"],said["birch"]["waiting"]),"Its list was the third request")
        self.assertEqual("Workday employers had used their share of this run",said["cedar"]["why"]); self.assertTrue(last["sources"][-1]["ok"])
        before = len(self.sites.asked); self.fetch(); self.assertEqual("cedar",self.sites.asked[before].host.split(".")[0])
        self.refusing("alder","birch","cedar",how=(429,{"Retry-After":"60"}))
        with patch.object(sources,"WORKDAY_TIME",100): last = self.fetch()
        said = self.said_of(last); self.assertIn("share of this run",said["alder"]["why"]); self.assertTrue(last["sources"][-1]["ok"])
        self.assertEqual(2,len([u for u in self.sites.asked[-3:] if "workday" in u.host]))
    def test_a_limit_keeps_what_was_read_of_workday_only(self):
        """FETCH-10 and FETCH-4."""
        self.ready(only("workday","smartrecruiters"))
        for site in ("workday","smartrecruiters"): self.sites.has[site] = [1,dict(n=2,title="Seed Packer II")]
        with patch.object(sources,"MOST_SOURCE",2): last = self.fetch()
        said = self.by(last); self.assertEqual((True,1,1),tuple(said["Sampleville Parks (workday)"][k] for k in ("ok","added","waiting")))
        self.assertEqual({"needs more requests than one run allows"},{r["why"] for r in said.values()}); self.assertFalse([r for n,r in said.items() if "smartrecruiters" in n][0]["ok"])
    def test_a_slow_site_holds_up_only_itself(self):
        """FETCH-16. Each answer of the slow one takes five minutes."""
        def says(url):
            if url.host=="api.smartrecruiters.com": self.pace.now += 300
        self.ready(only("smartrecruiters","greenhouse","workday")); self.sites.has["smartrecruiters"] = [1,dict(n=2,title="Seed Packer II"),dict(n=3,title="Seed Packer III")]; self.sites.says = says
        slow = lambda last:next(r for r in last["sources"] if "smartrecruiters" in r["name"])
        last = self.fetch(); self.assertTrue(all(r["ok"] for r in last["sources"])); self.assertEqual(("answers too slowly",1,2),tuple(slow(last)[k] for k in ("why","added","waiting")))
        self.assertEqual({ident("greenhouse",1),ident("workday",1),ident("smartrecruiters",1)},set(self.postings())); self.assertEqual([],[k for k in self.stored()["read"] if k.startswith("smart")],"Read only in part")
        self.sites.has["smartrecruiters"].pop(0); last = self.fetch()
        self.assertEqual((1,1),tuple(slow(last)[k] for k in ("added","waiting"))); self.assertEqual(1,self.postings()[ident("smartrecruiters",1)]["active"],"A part closes nothing")
        with patch.object(sources,"SLOW",-1): last = self.fetch()      # not even the list, and Workday has a share of its own
        self.assertEqual((False,"answers too slowly"),tuple(slow(last)[k] for k in ("ok","why"))); self.assertTrue(next(r for r in last["sources"] if "workday" in r["name"])["ok"])
        self.sites.says = lambda url:None; last = self.fetch(); self.assertIsNone(slow(last)["why"]); self.assertIn(ident("smartrecruiters",3),self.postings())
        self.assertEqual(0,self.postings()[ident("smartrecruiters",1)]["active"])
    def test_a_slow_site_comes_last_the_next_time(self):
        """FETCH-11. So several slow ones cannot keep the same others waiting for ever."""
        self.ready(only("smartrecruiters","workable","workday")); self.sites.has["smartrecruiters"] = [1]
        def says(url):
            if url.host=="api.smartrecruiters.com": self.pace.now += 500
        order = lambda last:[r["name"].split("(")[1][:-1] for r in last["sources"]]; usual,later = ["smartrecruiters","workable","workday"],["workable","workday","smartrecruiters"]
        self.sites.says = says; self.assertEqual([usual,later],[order(self.fetch()) for _ in range(2)])
        self.sites.says = lambda url:None; self.assertEqual([later,usual],[order(self.fetch()) for _ in range(2)])
    def stored(self): return json.loads(self.sql("SELECT data FROM job_fetch")[0][0])
    def first_asked(self,since): return list(dict.fromkeys(u.host.split(".")[0] for u in self.sites.asked[since:] if "workday" in u.host))
    def test_the_other_sources_keep_their_places(self):
        """FETCH-11."""
        s = self.parks("alder","birch"); s["companies"].insert(1,only("greenhouse")["companies"][0]); s["companies"].pop()
        self.ready(s); names = lambda last:[r["name"].split()[0] for r in last["sources"]]
        with patch.object(job_fetch,"AT_ONCE",1): self.assertEqual(["Alder","Sample","Birch"],names(self.fetch()))
        before = len(self.sites.asked); self.assertEqual(["Birch","Sample","Alder"],names(self.fetch())); self.assertEqual(["birch","alder"],self.first_asked(before))
    def test_a_run_that_stops_half_way_keeps_the_turns(self):
        """FETCH-11. So does a list that is saved again."""
        names = ("alder","birch","cedar"); self.ready(self.parks(*names))
        with patch.object(job_fetch,"note",side_effect=OSError),patch.object(job_fetch,"AT_ONCE",2): self.fetch()      # the last step is lost
        key = lambda n:json.dumps([f"workday https://{n}.wd5.myworkdayjobs.com/External/",f"{n.title()} Parks (workday)",[]])
        self.assertEqual({key("alder"),key("birch")},set(self.stored()["workday"]))
        with job_fetch.store() as c: job_fetch.keep(c,{**job_fetch.state(c),"turns":dict(unreached=["x"],refused=[])})      # what version 3 left
        self.ready(self.parks("cedar","damson","birch")); before = len(self.sites.asked); self.fetch(job_fetch.PAUSE)
        self.assertEqual(["cedar","damson"],self.first_asked(before)); self.assertEqual({key(n) for n in names+("damson",)},set(self.stored()["workday"])); self.assertNotIn("turns",self.stored())
        self.fetch(); self.assertEqual({key(n) for n in ("cedar","damson","birch")},set(self.stored()["workday"]),"One taken off the list is forgotten after a day")
    def test_what_the_last_real_reading_gave_stays(self):
        """FETCH-14 and PLACE-1. A failure and a good reading are both still told when the employer was not asked again."""
        self.ready(self.parks("alder","birch")); self.refusing("alder",how=(404,{})); first = self.said_of(self.fetch()); at = job_fetch.moment(self.clock)
        for _ in range(2): said = self.said_of(self.fetch(job_fetch.PAUSE))
        self.assertEqual([dict(at=at,**{k:first[n].get(k) for k in ("ok","why","found","waiting","skipped")}) for n in ("alder","birch")],[said[n]["before"] for n in ("alder","birch")])
        self.assertEqual([(False,"there is no such board at this site",None),(True,None,1)],[tuple(said[n]["before"][k] for k in ("ok","why","found")) for n in ("alder","birch")])
        shown = {e["name"]:e["last"] for e in self.get("owner","job-search/places")["employers"]}
        self.assertEqual(dict(ok=False,why="there is no such board at this site",found=None,at=at,later="asked in the last day"),{k:v for k,v in shown["Alder Parks"].items() if k not in ("waiting","skipped")})
    def test_new_words_count_at_once_and_a_pause_asks_no_sooner(self):
        """FETCH-11."""
        s = self.parks("alder"); self.ready(s); self.fetch(); before = len(self.sites.asked)
        s["companies"][0]["enabled"] = False; self.ready(s); self.fetch(job_fetch.PAUSE); s["companies"][0]["enabled"] = True; self.ready(s); self.fetch(job_fetch.PAUSE); self.assertEqual([],self.first_asked(before))
        s["companies"][0]["search"] = ["night"]; self.ready(s); self.fetch(job_fetch.PAUSE); self.assertEqual(["alder"],self.first_asked(before))
    def test_a_refusal_is_known_whatever_comes_with_it(self):
        """FETCH-4 and FETCH-9. The words after it break off or never end."""
        class Cut(httpx.AsyncByteStream):
            async def __aiter__(self): yield b"x"; raise httpx.ReadError("cut")
        class Hangs(httpx.AsyncByteStream):
            async def __aiter__(self): yield b"x"; await asyncio.sleep(30)
        class Endless(httpx.AsyncByteStream):
            async def __aiter__(self):
                while True: sent.append(1); yield b"x"*1024
        sent = []
        for kind in (Cut,Hangs,Endless):
            with self.subTest(kind.__name__),patch.object(sources,"DRAIN",.05 if kind is Hangs else 3),patch.object(sources,"TRANSPORT",httpx.MockTransport(lambda r:httpx.Response(codes[r.url.host],headers={"Retry-After":"3600"} if codes[r.url.host]==429 else {},stream=kind()))):
                codes = {"alder.wd5.myworkdayjobs.com":429,"boards-api.greenhouse.io":404,"jobicy.com":302}; web = sources.Web(60); began = time.perf_counter()
                for host,trouble in ((*codes,)[0],sources.Refused),((*codes,)[1],sources.Gone),((*codes,)[2],sources.Moved):
                    with self.assertRaises(trouble): web.ask(f"https://{host}/x")
                self.assertEqual({"workday":sources.REST},web.asked); web.close(); self.assertLess(time.perf_counter()-began,5)
        self.assertLessEqual(len(sent),66)
    def test_a_kept_connection_that_the_site_closed_is_opened_again_once(self):
        """FETCH-13."""
        web,asked,bad = sources.Web(60),[],[2]
        def answer(r):
            asked.append(1)
            if len(asked) in bad: raise httpx.RemoteProtocolError("closed")
            return httpx.Response(200,stream=httpx.ByteStream(b"{}"))
        with patch.object(sources,"TRANSPORT",httpx.MockTransport(answer)):
            ask = lambda:web.json("https://alder.wd5.myworkdayjobs.com/x",body={}); self.assertEqual(({},{}),(ask(),ask())); self.assertEqual((3,3,3,3),(len(asked),web.source,web.run,web.share))
            bad += [4,5]
            with self.assertRaises(sources.Trouble): ask()
            self.assertEqual(5,len(asked)); self.assertEqual({},ask()); web.close()
            web = sources.Web(60); bad += [7,9,11]
            with self.assertRaises(sources.Trouble): ask()
            self.assertEqual(7,len(asked),"A new connection is not tried twice"); ask()
            with self.assertRaises(sources.Trouble): web.json("https://birch.wd5.myworkdayjobs.com/x",body={})
            self.assertEqual(9,len(asked),"Nor is the first one to another employer"); ask(); web.warned = True; self.pace.slept.clear(); ask()
            self.assertEqual([3,3],self.pace.slept,"The second try waits as well"); bad.append(13)
            with patch.object(sources,"WORKDAY_MOST",web.share+1),self.assertRaises(sources.Stopped): ask()
            self.assertEqual(13,len(asked),"And keeps to the limits"); web.close()
    def test_a_clock_that_was_wrong_holds_nobody_back(self):
        """FETCH-11. A time that lies ahead counts as never asked."""
        self.ready(self.parks("alder","birch")); self.fetch()
        with job_fetch.store() as c: d = job_fetch.state(c); job_fetch.keep(c,{**d,"workday":{k:{**t,"at":t["at"]+(30*job_fetch.DAY if "alder" in k else -job_fetch.DAY)} for k,t in d["workday"].items()}})
        before = len(self.sites.asked); self.fetch(job_fetch.PAUSE); self.assertEqual(["alder","birch"],self.first_asked(before))
    def test_a_partly_read_board_does_not_count_as_read(self):
        """FETCH-10 and MATCH-2."""
        self.ready(self.parks("alder")); self.sites.says = lambda url:(429,{}) if "/job/" in url.path else None
        self.assertTrue(self.said_of(self.fetch())["alder"]["ok"])
        self.assertEqual([],[k for k in self.stored().get("read",{}) if k.startswith("workday")])
        self.sites.says = lambda url:None; self.fetch()
        self.assertEqual(1,len([k for k in self.stored()["read"] if k.startswith("workday")]))
    def test_a_refusal_that_ends_on_a_limit_is_still_a_refusal(self):
        """FETCH-9 and FETCH-11. So does one that ends without an answer."""
        self.ready(self.parks("alder","birch")); self.refusing("alder",how=(429,{"Retry-After":"60"}))
        with patch.object(sources,"WORKDAY_TIME",100): said = self.said_of(self.fetch())
        self.assertEqual((2,60),(said["alder"]["requests"],said["alder"]["wait"])); self.assertNotIn("requests",said["birch"])
        self.assertEqual((None,False),(said["alder"].get("asked"),said["birch"].get("asked"))); self.assertEqual(1,len(self.stored()["workday"]))
    def test_the_limits_of_a_run_hold_waits_and_repeats(self):
        """FETCH-9. Nothing is slept that would pass a limit, and what was not reached goes first."""
        self.ready(self.parks("alder","birch")); self.refusing("alder",how=(429,{"Retry-After":"60"}))
        for where,name,value,why in ((job_fetch,"RUN",100,"the run took too long"),(sources,"WORKDAY_TIME",100,"Workday employers had used their share of this run")):
            with self.subTest(name),patch.object(where,name,value):
                del self.pace.slept[:]; said = self.said_of(self.fetch())
                self.assertEqual([60],self.pace.slept,"The second wait would pass the limit"); self.assertEqual(why,said["alder"]["why"])
        with patch.object(sources,"MOST_RUN",3): said = self.said_of(self.fetch())
        self.assertEqual({"needs more requests than one run allows"},{r["why"] for r in said.values()})
        self.assertEqual((None,False),(said["alder"].get("asked"),said["birch"].get("asked")))
        self.assertEqual((600,900,60),(sources.WORKDAY_MOST,sources.WORKDAY_TIME,sources.MOST_WAIT)); self.assertEqual(6*3600,sources.REST)
    def test_a_named_wait_is_remembered_and_holds_only_workday(self):
        """FETCH-9."""
        self.ready(self.parks("alder")); times = iter([1])
        self.sites.says = lambda url:(429,{"Retry-After":"60"} if next(times,None) else {}) if "alder" in url.host else None
        said = self.said_of(self.fetch())["alder"]; self.assertEqual(60,said["wait"])
        self.assertEqual([60,10,20,30],self.pace.slept,"The next source is at another site and does not wait")
    def test_a_later_source_is_not_taken_for_a_refused_one(self):
        self.ready(self.parks("alder")); refused,failed = [],[]; real = job_fetch.moment
        self.sites.says = lambda url:(refused.append(1) or (429,{})) if "alder" in url.host else None
        def moment(*at):
            if len(refused)==5 and not failed: failed.append(1); raise sqlite3.OperationalError("database is locked")
            return real(*at)
        with patch.object(job_fetch,"moment",moment): last = self.fetch()
        self.assertEqual(["Atlas could not store what it gave",False],[last["sources"][1]["why"],"requests" in last["sources"][1]])
    def test_the_answer_to_fetch_now_does_not_wait_for_the_run(self):
        self.ready(only("greenhouse")); locked,release = threading.Event(),threading.Event()
        def holding():
            db = sqlite3.connect(self.path)
            db.execute("BEGIN EXCLUSIVE"); locked.set(); release.wait(10); db.rollback(); db.close()
        class Held(threading.Thread):
            def start(self): super().start(); locked.wait(10)
        self.addCleanup(release.set)
        with patch.object(job_fetch,"work",holding),patch.object(job_fetch,"threading",SimpleNamespace(Thread=Held)):
            said = self.ok("owner","job-search/fetch")
            release.set(); self.ended()
        self.assertEqual((True,True),(said["running"],said["on"])); self.assertEqual(job_fetch.moment(self.clock+job_fetch.PAUSE),said["fetch_from"])
    def test_retry_after(self):
        """FETCH-7. A site is left alone as long as it asks, up to a day."""
        self.ready(only("greenhouse","jobicy")); self.sites.broken = dict(greenhouse=(429,b"",{"Retry-After":"50000"}),jobicy=(503,b"",{"Retry-After":"999999999"}))
        self.fetch(); self.sites.broken = {}
        last = self.fetch(40000); self.assertEqual({"the site asked Atlas to slow down"},{r["why"] for r in last["sources"]}); self.assertEqual(2,len(self.sites.asked))
        self.fetch(11000); self.assertEqual(["boards-api.greenhouse.io"],[u.host for u in self.sites.asked[2:]])
        self.fetch(job_fetch.DAY); self.assertEqual({"boards-api.greenhouse.io","jobicy.com"},{u.host for u in self.sites.asked[3:]})
        self.assertEqual((0,0,0),(sources.pause(""),sources.pause("soon"),sources.pause("-5")))
        self.assertEqual(86400,sources.pause("Fri, 01 Jan 2100 00:00:00 GMT"))
    def test_one_bad_posting_is_left_out(self):
        """FETCH-4. The rest of its source is kept, and nothing is closed for it."""
        self.sites.has["greenhouse"] = [1,dict(n=2,title="Seed Packer II")]; self.ready(only("greenhouse")); self.fetch()
        good = [listed("greenhouse",1),listed("greenhouse",3,title="Seed Packer III")]
        bad = [dict(listed("greenhouse",4,title="Seed Packer IV"),content="bad \ud800"),dict(listed("greenhouse",5,title="Seed Packer V"),absolute_url="javascript:alert(1)"),
            dict(listed("greenhouse",6,title="Seed Packer VI"),absolute_url="http://jobs.example.invalid/6"),dict(listed("greenhouse",7,title="Seed Packer VII"),absolute_url="https://jobs.example.invalid/"+"a"*2000),
            dict(listed("greenhouse",8,title="Seed Packer VIII"),id="8"*700),dict(listed("greenhouse",9,title="Seed Packer \ud800"))]
        with self.pretend(lambda r:dict(jobs=good+bad)): last = self.fetch()
        said = last["sources"][0]; self.assertEqual((True,1,6,1),(said["ok"],said["added"],said["skipped"],said["closed"]))
        self.assertEqual({ident("greenhouse",n) for n in (1,2,3)},set(self.postings()))
        # One with no ID could be any that is held, so nothing is closed.
        self.sites.has["greenhouse"] = [1,dict(n=2,title="Seed Packer II")]; self.fetch()
        with self.pretend(lambda r:dict(jobs=[listed("greenhouse",1),{},"x"])): said = self.fetch()["sources"][0]
        self.assertEqual((True,2,0),(said["ok"],said["skipped"],said["closed"])); self.assertEqual(1,self.postings()[ident("greenhouse",2)]["active"])
    def test_limits_on_an_answer(self):
        self.sites.has["greenhouse"] = [1,dict(n=2,title="Seed Packer II")]; self.ready(only("greenhouse"))
        with patch.object(sources,"MOST_POSTINGS",1): said = self.fetch()["sources"][0]
        self.assertEqual((True,1,1),(said["ok"],said["added"],said["skipped"]))
        with patch.object(sources,"SALARY",3):
            rows = [dict(listed("lever",1),salaryRange=dict(min=50000,max=60000,currency="USD",interval="per-year-salary"))]
            self.ready(only("lever"))
            with self.pretend(lambda r:rows): self.fetch()
        self.assertEqual("USD",self.postings()[ident("lever",1)]["salary_text"])
    def test_the_day_at_lever(self):
        """Lever counts in thousandths of a second, so its number is far larger than any pay."""
        self.assertIsNone(sources.number(1798000000000)); self.ready(only("lever")); self.fetch()
        self.assertEqual("2026-12-23T04:26:40+00:00",self.postings()[ident("lever",1)]["posted_at"])
        for odd in (None,True,"soon",float("inf"),10**30):
            with self.subTest(odd),self.pretend(lambda r:[dict(listed("lever",2,title="Seed Packer II"),createdAt=odd)]): jobs,_,_ = sources.lever(dict(slug="demonursery",name="Demo Nursery"),sources.Web(60))
            self.assertEqual([None],[j.posted_at for j in jobs])
    def test_pay_is_judged_in_dollars_a_year(self):
        """A month's pay must not drop a job as a year's. Another currency or an unknown period is no pay that the rules can judge."""
        yearly = lambda period,low,high,currency="USD":sources.yearly(low,high,period,currency)
        for period,low,high in (("per-month-salary",5000,6000),("1 MONTH",5000,6000),("monthly",5000,6000),("semi-month-salary",2500,3000),("0.5 MONTH",2500,3000),("per-year-salary",60000,72000),("Annual",60000,72000),("",60000,72000),(None,60000,72000)):
            with self.subTest(period): self.assertEqual((60000,72000),yearly(period,low,high))
        self.assertEqual([(52000,104000)]*3,[yearly("weekly",1000,2000),yearly("bi-week-salary",2000,4000),yearly("2 WEEK",2000,4000)]); self.assertEqual((65000,None),yearly("per-day-wage",250,None)); self.assertEqual((62400,None),yearly("hourly",30,0))
        for odd in (("one-time",500,900),("bi-month-salary",1,2),("per-year-salary",45000,48000,"GBP"),(["x"],"a",{}),("0 MONTH","x",None)): self.assertEqual((None,None),yearly(*odd),odd)
        # Each of these was dropped as "pay tops out at $6,000, below floor", or the like.
        lever = [dict(listed("lever",1),salaryRange=dict(min=5200,max=6000,currency="USD",interval="per-month-salary")),dict(listed("lever",2,title="Seed Packer II"),salaryRange=dict(min=45000,max=48000,currency="GBP",interval="per-year-salary")),
            dict(listed("lever",3,title="Seed Packer III"),salaryRange=dict(min=30,max=36,currency="USD",interval="per-hour-wage"))]
        ashby = dict(jobs=[dict(listed("ashby",1),compensation=dict(summaryComponents=[dict(compensationType="Salary",interval="1 MONTH",currencyCode="USD",minValue=5200,maxValue=6000),dict(compensationType="Salary",interval="1 YEAR",currencyCode="CAD",minValue=1,maxValue=2)]))])
        himalayas = dict(jobs=[dict(listed("himalayas",1),minSalary=1200,maxSalary=1400,salaryPeriod="weekly",currency="USD")]); jobicy = dict(jobs=[dict(listed("jobicy",1),salaryMin=40000,salaryMax=45000,salaryPeriod="yearly",salaryCurrency="EUR")])
        answers = {"api.lever.co":lever,"api.ashbyhq.com":ashby,"himalayas.app":himalayas,"jobicy.com":jobicy}
        self.ready(only("lever","ashby","himalayas","jobicy"))
        with self.pretend(lambda r:answers[r.url.host]): self.fetch()
        got = self.postings(); pay = lambda site,n:tuple(got[ident(site,n)][k] for k in ("salary_min","salary_max"))
        self.assertEqual([(62400,72000),(None,None),(30,36),(62400,72000),(62400,72800),(None,None)],[pay("lever",1),pay("lever",2),pay("lever",3),pay("ashby",1),pay("himalayas",1),pay("jobicy",1)])
    def test_how_often(self):
        """FETCH-7."""
        self.ready(only("greenhouse","remotive")); self.fetch()
        self.assertIn("a short time ago",self.refused(429,"owner","job-search/fetch")); self.assertEqual(job_fetch.moment(self.clock+job_fetch.PAUSE),self.get("owner","job-search/fetch")["fetch_from"])
        before = len(self.sites.asked); last = self.fetch(job_fetch.PAUSE)
        self.assertEqual("asked a short time ago",self.by(last)["Remotive"]["why"]); self.assertEqual(["boards-api.greenhouse.io"],[u.host for u in self.sites.asked[before:]])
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
        self.ready(dict(companies=[dict(name="Sample Gardens",ats="othersite",url="https://jobs.example.invalid",tags=["x"]),dict(name="Off",ats="lever",slug="off",enabled=False),dict(name="Demo",ats="lever",slug="demonursery")]))
        self.assertEqual(dict(employers=1,boards=0,unread=dict(othersite=1)),self.get("owner","job-search/fetch")["lists"])
        self.fetch(); self.assertEqual({"api.lever.co"},{u.host for u in self.sites.asked})
    def test_the_import_command(self):
        with tempfile.TemporaryDirectory() as d:
            companies,boards = Path(d,"watchlist.json"),Path(d,"boards.json")
            companies.write_text(json.dumps(dict(companies=lists()["companies"]+[dict(name="Elsewhere",ats="othersite",url="https://x.example.invalid")])),encoding="utf-8")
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
            self.assertIn("6 employers and 4 remote boards",out.getvalue()); self.assertIn("othersite, which Atlas does not read yet: 1",out.getvalue())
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
    def test_days_of_copies_and_fetches(self):
        """FETCH-5. The daily import goes on working, and an older copy is still refused."""
        first,added = ident("greenhouse",1),ident("greenhouse",2)
        self.sites.has["greenhouse"] = [1,dict(n=2,title="Seed Packer II")]
        second = lambda text:self.old(added,"2",title="Seed Packer II",dedupe_key="sample gardens|seed packer ii|exampleton",description=text)
        day = lambda n:f"2027-01-{n:02}T09:00:00+00:00"
        def copy(n,text,**more): self.a_copy(self.old(description=text,last_seen=day(n),**more),second(text),end=day(n))
        def text(id): return self.get("owner","job-search/postings/"+id)["posting"]["text"]
        copy(1,"Day 1"); self.a_copy(self.old(description="Day 1"),end=day(1)); self.bring(); self.ready(only("greenhouse")); self.fetch()
        copy(2,"Day 2"); self.bring(update=True); self.assertEqual(("Day 2","Day 2"),(text(first),text(added)))
        for n in (3,4,5):
            self.fetch(job_fetch.DAY); copy(n,f"Day {n}"); self.bring(update=True); self.assertEqual((f"Day {n}",f"Day {n}"),(text(first),text(added)))
            self.fetch(); self.bring(update=True); self.bring()
        copy(2,"Day 2")
        for update in (False,True):
            with self.assertRaisesRegex(imp.Problem,"older than what Atlas holds"): self.bring(update=update)
        copy(6,"Day 6")
        with self.assertRaisesRegex(imp.Problem,"other values"): self.bring()
        self.assertEqual(("Day 5","Day 5"),(text(first),text(added)))
    def test_only_the_day_of_looking_may_differ(self):
        """FETCH-5. Without --update, for a posting that a copy gave and a fetch has seen."""
        self.a_copy(self.old()); self.bring(); self.ready(only("greenhouse")); self.fetch(); seen = self.postings()[ident("greenhouse",1)]["last_seen"]
        with self.assertRaisesRegex(imp.Problem,"older than"): self.a_copy(self.old(description="Older words",last_seen=kept.T1),end=kept.T1) or self.bring()
        self.a_copy(self.old(last_seen=kept.T1),end=kept.T1); self.bring(); self.assertNotEqual(seen,self.postings()[ident("greenhouse",1)]["last_seen"])
        self.fetch(); self.assertEqual(1,self.postings()[ident("greenhouse",1)]["active"])
        self.a_copy(self.old(link_status="board_link")); self.bring(); self.assertEqual("board_link",self.postings()[ident("greenhouse",1)]["link_status"])
        self.a_copy(self.old(title="Seed Packer, nights"))
        with self.assertRaisesRegex(imp.Problem,"other values"): self.bring()
    def test_an_older_copy_closes_nothing(self):
        """FETCH-5. An older copy that calls a listed posting closed is refused whole."""
        id = ident("greenhouse",1); said = [self.said()]; self.a_copy(self.old(),decisions=said); self.bring(); self.ready(only("greenhouse")); self.fetch(); before = self.postings()[id]
        for closed in (dict(active=0),dict(link_status="closed"),dict(link_status="broken"),dict(active=0,link_status="closed")):
            self.a_copy(self.old(last_seen=kept.T1,**closed),decisions=said,end=kept.T1)
            for update in (False,True):
                with self.subTest(closed=closed,update=update),self.assertRaisesRegex(imp.Problem,"older than"): self.bring(update=update)
        self.assertEqual(before,self.postings()[id])
    def test_called_fetched_only_when_the_fetch_added_it(self):
        self.a_copy(self.old()); self.bring(); self.ready(only("greenhouse"))
        self.sql("UPDATE job_ratings SET rank=NULL"); self.fetch()
        self.assertFalse(self.get("owner","job-search/postings/"+ident("greenhouse",1))["fetched"])
    def test_one_job_under_two_ids_decided_in_atlas(self):
        other = "0"*11+"7"
        self.ready(only("greenhouse")); self.fetch(); self.decide(ident("greenhouse",1),"offer")
        self.a_copy(self.old(other,"other",source="lever"),decisions=[self.said(other)]); self.bring()
        rows = self.ok("owner","job-search/find")["rows"]; self.assertEqual({"offer"},{p["status"] for p in rows},rows)
        self.assertEqual(["offer"],[d["status"] for d in self.get("owner","job-search/records/decisions")["rows"] if d["id"]==ident("greenhouse",1)])

    # ---- JOB-08: compared with the older app
    def compare(self): return self.get("owner","job-search/compare")
    def counts(self):
        got = self.compare()
        return got["both"],got["only_atlas"],got["only_older"]
    def later(self,days): return job_fetch.moment(self.clock+days*job_fetch.DAY)
    def looking(self,searches=None):
        """Fetch once while every board is empty, so that Atlas has begun to look. Returns when it did."""
        has,self.sites.has = self.sites.has,{site:[] for site in EXTERNAL}
        self.ready(searches); self.fetch(); self.sites.has = has
        return self.compare()["since"]
    def held(self,since,external,source="greenhouse",day=1,title=None,company="Sample Gardens",key=None,**more):
        """A posting of the older app, first seen that many days after Atlas began to look."""
        id = hashlib.sha1(f"{source}:{external}".encode()).hexdigest()[:12]; title = title or "Seed Packer "+external.split(":")[-1]
        at = job_fetch.moment(datetime.fromisoformat(since).timestamp()+day*job_fetch.DAY)
        listed_until = job_fetch.moment(datetime.fromisoformat(since).timestamp()+3.9*job_fetch.DAY)      # as its copy of day 4 says
        return self.old(id,external_id=external,source=source,title=title,company=company,dedupe_key=key or f"{company}|{title}|exampleton".lower(),**{**dict(first_seen=at,last_seen=listed_until),**more})
    def copied(self,since,*posts,local=(),decisions=(),days=4,**more):
        """The older app's copy, that many days after Atlas began to look. Those in local are only on its list of local jobs."""
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.open,self.copy = None,Path(d.name)/"copy.db"
        end = job_fetch.moment(datetime.fromisoformat(since).timestamp()+days*job_fetch.DAY)
        rows = [*posts,*local]
        older.Importing.write(self,dict(postings=rows,decisions=list(decisions),ratings=[kept.rated(int(p["id"],16),passed=int(p not in local)) for p in rows],
            locals=[kept.nearby(int(p["id"],16)) for p in local]),end=end)
        return self.bring(**more)

    def test_compared(self):
        """MATCH-1 and MATCH-2."""
        plain = {k:v for k,v in kept.own().items() if k!="local"}      # Atlas makes no local list of its own yet (JOB-22)
        with patch.object(kept,"own",lambda:plain): since = self.looking()
        self.assertEqual((job_fetch.moment(self.clock+1),0),(since,self.compare()["days"]))
        same = self.held(since,"samplegardens:1",title="Seed Packer",day=1)
        here = self.held(since,"samplegardens:3",day=2)
        elsewhere = self.held(since,"otherfarm:4",company="Other Farm",day=3)
        unread = self.held(since,"x:5","othersite",day=1.5)
        nearby = self.held(since,"x:6","indeed",day=0.5)
        before = self.held(since,"samplegardens:7",day=-1)
        parks = self.held(since,"sampleville:/job/99","workday",company="Sampleville Parks",day=0.25,url="https://sampleville.wd5.myworkdayjobs.com/External/job/99")
        board = self.held(since,"888","jobicy",company="Far Nursery",day=0.1)
        self.copied(since,same,here,elsewhere,unread,before,parks,board,local=[nearby])
        self.sites.has = {site:[] for site in EXTERNAL}; self.sites.has["greenhouse"] = [1,dict(n=2,title="Seed Packer II")]
        self.clock += 3.5*job_fetch.DAY; self.fetch(job_fetch.BOARD_GAP); got = self.compare()
        self.assertEqual((1,1,6,0),(got["both"],got["only_atlas"],got["only_older"],got["not_read"]))
        self.assertEqual(dict(site=1,employer=1,local=1,board=3),got["why"])
        self.assertEqual([(elsewhere["id"],"employer"),(here["id"],"board"),(unread["id"],"site"),(nearby["id"],"local"),(parks["id"],"board"),(board["id"],"board")],[(m["id"],m["why"]) for m in got["missed"]],"Newest first")
        self.assertEqual(dict(id=here["id"],title="Seed Packer 3",company="Sample Gardens",source="greenhouse",why="board"),got["missed"][1])
        self.assertEqual((since,4.0,None),(got["since"],got["days"],got["problem"]))
        self.assertEqual(job_fetch.moment(datetime.fromisoformat(since).timestamp()+4*job_fetch.DAY),got["copy_as_of"])
        with patch.object(job_fetch,"MISSED",2): short = self.compare()
        self.assertEqual((2,got["why"],6),(len(short["missed"]),short["why"],short["only_older"]))
        # MATCH-5. Reading changes nothing, and it asks nothing outside.
        asked = len(self.sites.asked)
        everything = lambda:[self.sql("SELECT * FROM "+t) for t, in self.sql("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        was = everything(); self.compare(); self.assertEqual(was,everything()); self.assertEqual(asked,len(self.sites.asked))
        self.scoped("w","worker","read","task"); self.get("w","job-search/compare",403)
        self.assertEqual(401,self.http.get("/v1/job-search/compare").status_code)
        # A remote board that is not on the owner's list is a site Atlas does not read. A changed list does not start the count again.
        self.ok("owner","job-search/searches",revision=1,searches=json.dumps(only("greenhouse","workday")))
        self.fetch(); got = self.compare(); self.assertEqual((since,dict(site=2,employer=1,local=1,board=2)),(got["since"],got["why"]))
        self.ok("owner","job-search/settings",revision=self.get("owner","job-search/settings")["revision"],settings=json.dumps(kept.own())); self.assertEqual(got["why"],self.compare()["why"],"Atlas has not looked for local jobs yet")
        self.sql("UPDATE job_fetch SET data=json_set(data,'$.near_since',?)",since); self.assertEqual(dict(got["why"],site=3,local=0),self.compare()["why"],"With a list of its own it is a site that Atlas does not read")
    def test_compared_before_there_is_anything(self):
        """MATCH-5. A missing or unfitting list is told in words."""
        empty = dict(since=None,days=0,copy_as_of=None,both=0,only_atlas=0,only_older=0,not_read=0,missed=[],why=dict(site=0,employer=0,local=0,board=0))
        got = self.compare(); self.assertIn("settings are missing",got.pop("problem")); self.assertEqual(empty,got)
        self.ready(); self.assertEqual(dict(empty,problem=None),self.compare())
        self.fetch(); got = self.compare(); self.assertEqual((job_fetch.moment(self.clock+1),None,0,(0,0,0)),(got["since"],got["copy_as_of"],got["days"],self.counts()),"No copy yet")
        since = got["since"]; self.copied(since,self.held(since,"x:5","othersite"),self.held(since,"samplegardens:3"))
        self.sql("UPDATE job_searches SET data='{}'")
        got = self.compare(); self.assertIn("no longer fit",got["problem"])
        self.assertEqual((1,1,["site"],dict(site=1,employer=0,local=0,board=0)),(got["only_older"],got["not_read"],[m["why"] for m in got["missed"]],got["why"]),"A board's posting cannot be called missed without the lists")
        os.environ.pop("ATLAS_JOB_FETCH"); self.assertEqual(since,self.compare()["since"])
    def test_one_job_counts_once_when_the_copy_came_first(self):
        """MATCH-1. The copy holds it under another ID, on a list that is read in one go and on one read in full one by one."""
        since = self.looking(only("greenhouse","smartrecruiters"))
        self.copied(since,self.held(since,"other:1","lever",title="Seed Packer",key="sample gardens|seed packer|exampleton"),
            self.held(since,"other:2","lever",title="Seed Packer",company="Petal Yard",key="petal yard|seed packer|exampleton"))
        self.assertEqual((0,0,2),self.counts())
        self.assertEqual(0,self.fetch()["added"]); self.assertEqual((2,0,0),self.counts()); self.assertEqual(2,len(self.postings()))
    def test_one_job_counts_once_after_a_copy_joined_two_ids(self):
        """MATCH-1 and MATCH-5. With the fetched posting given up for the copy's, and with it kept for a decision."""
        for decided in (False,True):
            with self.subTest(decided=decided):
                if decided: self.setUp()
                since = self.looking(only("greenhouse")); self.fetch(); self.assertEqual(1,len(self.postings()))
                if decided: self.decide(ident("greenhouse",1),"offer")
                other = self.held(since,"other:1","lever",title="Seed Packer",key="sample gardens|seed packer|exampleton",day=0.5)
                self.copied(since,other); self.assertEqual((1,0,0),self.counts())
                self.assertEqual(2 if decided else 1,len(self.postings()))
                # The next import, with and without --update.
                self.copied(since,other,days=5); self.assertEqual((1,0,0),self.counts())
                again = dict(other,description="Other words")
                with self.assertRaisesRegex(imp.Problem,"other values"): self.copied(since,again,days=6)
                with self.assertRaisesRegex(imp.Problem,"other values"): self.copied(since,dict(other,last_seen=self.later(9)),days=10)
                self.copied(since,again,days=6,update=True); self.assertEqual((1,0,0),self.counts())
                self.fetch(); self.copied(since,again,days=6); self.assertEqual((1,0,0),self.counts())
    def test_closed_without_being_seen_is_not_found(self):
        """MATCH-1 and MATCH-2. A board read in full closes a posting of the copy that Atlas never saw listed."""
        since = self.looking(only("greenhouse")); gone = self.held(since,"samplegardens:3",title="Seed Packer III")
        self.copied(since,gone); self.clock += 1.5*job_fetch.DAY; self.fetch()
        self.assertEqual(1,self.compare()["why"]["board"])
        self.assertEqual(0,self.postings()[gone["id"]]["active"]); self.assertEqual((0,1,1),self.counts()); self.assertEqual("board",self.compare()["missed"][0]["why"])
        self.copied(since,dict(gone,last_seen=self.later(1)),days=5,update=True); self.assertEqual((0,1,1),self.counts(),"A later copy does not make it found")
        self.sites.has["greenhouse"] = [1,dict(n=3,title="Seed Packer III")]; self.fetch(); self.assertEqual((1,1,0),self.counts())
    def test_a_posting_the_older_app_found_closed_but_still_listed_was_seen(self):
        since = self.looking(only("greenhouse")); self.copied(since,self.held(since,"samplegardens:1",title="Seed Packer",link_status="closed"))
        self.fetch(); self.assertEqual((1,0,0),self.counts())
    def test_an_earlier_opening_is_not_this_one(self):
        """MATCH-1. Only an opening that was still there when Atlas began to look holds a job out of the comparison."""
        since = self.looking(only("greenhouse")); key = "sample gardens|seed packer|exampleton"
        then = self.held(since,"samplegardens:50",title="Seed Packer",key=key,day=-30,active=0,last_seen=self.later(-20))
        now = self.held(since,"samplegardens:51",title="Seed Packer",key=key,day=1)
        self.copied(since,then,now,decisions=[self.said(then["id"])]); self.clock += 1.5*job_fetch.DAY; self.assertEqual((0,0,0),self.counts()); self.assertEqual(1,self.compare()["not_read"])
        self.sites.has["greenhouse"] = []; self.fetch(); self.assertEqual((0,0,1),self.counts()); self.assertEqual(now["id"],self.compare()["missed"][0]["id"])
        # One the older app still had listed from before is outside, also when Atlas fetches it under another ID.
        self.copied(since,dict(then,active=1,last_seen=self.later(1)),now,decisions=[self.said(then["id"])],days=5,update=True)
        self.sites.has["greenhouse"] = [1]; self.fetch(); self.assertEqual((0,0,0),self.counts())
    def test_a_board_that_was_not_read_is_no_miss(self):
        """MATCH-2. A site refuses, so nothing of its boards is missed unless Atlas read them while they were listed."""
        since = self.looking(only("greenhouse","workday","jobicy"))
        self.copied(since,self.held(since,"sampleville:/job/99","workday",company="Sampleville Parks",url="https://sampleville.wd5.myworkdayjobs.com/External/job/99"),
            self.held(since,"888","jobicy",company="Far Nursery"),self.held(since,"samplegardens:3"))
        unknown = lambda:(self.compare()["not_read"],self.compare()["only_older"],len(self.compare()["missed"]),self.compare()["why"]["board"])
        self.assertEqual((3,0,0,0),unknown(),"Not read since the older app saw them")
        self.sites.has = {site:[] for site in EXTERNAL}; self.sites.broken = dict(workday=(429,b"",{}),jobicy=(500,b"",{}))
        self.clock += 2*job_fetch.DAY; self.fetch(); self.assertEqual((2,1,1,1),unknown())
        self.sites.broken = {}; self.fetch(); self.assertEqual((0,3,3,3),unknown())
        # Read once while the posting was listed is enough, also when the site refuses later.
        self.sites.broken = dict(workday=(429,b"",{})); self.fetch(); self.assertEqual((0,3,3,3),unknown())
    def test_one_read_after_it_closed_shows_nothing(self):
        """MATCH-2. Atlas never had a chance to see it."""
        since = self.looking(only("workday"))
        self.copied(since,self.held(since,"sampleville:/job/99","workday",company="Sampleville Parks",url="https://sampleville.wd5.myworkdayjobs.com/External/job/99",
            last_seen=job_fetch.moment(datetime.fromisoformat(since).timestamp()+1.5*job_fetch.DAY)))
        self.sites.has["workday"] = []; self.clock += 3*job_fetch.DAY; self.fetch()
        self.assertEqual((1,0),(self.compare()["not_read"],self.compare()["only_older"]))
    def test_the_first_run_is_not_counted(self):
        """MATCH-1. What the first run finds was there before Atlas began to look."""
        self.ready(only("greenhouse")); self.fetch(); since = self.compare()["since"]
        self.copied(since,self.held(since,"x:5","othersite")); self.clock += job_fetch.DAY
        self.assertEqual((0,0,1),self.counts())
        self.sites.has["greenhouse"] = [1,dict(n=2,title="Seed Packer II")]; self.fetch(); self.assertEqual((0,1,1),self.counts())
    def test_an_old_posting_that_no_copy_takes_any_more_hides_nothing(self):
        since = self.looking(only("greenhouse")); key = "sample gardens|seed packer|exampleton"
        self.copied(since,self.held(since,"x:0","othersite",title="Seed Packer",key=key,day=-30,last_seen=job_fetch.moment(datetime.fromisoformat(since).timestamp()-20*job_fetch.DAY)),
            self.held(since,"x:1","othersite",title="Seed Packer",key=key),decisions=[self.said(hashlib.sha1(b"othersite:x:0").hexdigest()[:12])])
        self.assertEqual((0,0,1),self.counts())
    def test_an_opening_atlas_saw_before_the_older_app_is_not_its_new_one(self):
        """MATCH-1. Atlas's own posting was gone before the older app saw one with the same employer, title and place."""
        self.ready(only("greenhouse")); self.fetch(); since = self.compare()["since"]
        self.sql("UPDATE job_postings SET active=0,last_seen=?",self.later(-20))
        self.copied(since,self.held(since,"x:1","othersite",title="Seed Packer",key="sample gardens|seed packer|exampleton"))
        self.assertEqual((0,0,1),self.counts())
    def test_of_two_reasons_the_one_that_says_most(self):
        """MATCH-2. One job under two IDs, on a site Atlas does not read and on a board it reads."""
        since = self.looking(only("greenhouse")); key = "sample gardens|seed packer|exampleton"
        self.copied(since,self.held(since,"x:1","othersite",title="Seed Packer",key=key,day=0.5),self.held(since,"samplegardens:3",title="Seed Packer",key=key))
        self.sites.has["greenhouse"] = []; self.assertEqual((0,1),(self.compare()["only_older"],self.compare()["not_read"]))
        self.clock += 1.5*job_fetch.DAY; self.fetch(); got = self.compare()
        self.assertEqual((["board"],["greenhouse"]),([m["why"] for m in got["missed"]],[m["source"] for m in got["missed"]]))
    def test_a_job_found_on_another_board_is_not_followed(self):
        """FETCH-6 as before. Finding a job under another ID does not make Atlas close the copy's posting 30 days later."""
        since = self.looking(only("greenhouse","jobicy"))
        theirs = self.held(since,"888","jobicy",title="Seed Packer",key="sample gardens|seed packer|exampleton")
        self.sites.has["jobicy"] = []; self.copied(since,theirs); self.fetch(); self.assertEqual((1,0,0),self.counts())
        self.sites.has["jobicy"] = [dict(n=5,title="Head Seed Packer")]; self.fetch(job_fetch.UNSEEN+job_fetch.DAY*5)
        self.assertEqual(1,self.postings()[theirs["id"]]["active"])
    def test_an_import_after_a_fetch_closed_what_it_had_only_found(self):
        """MATCH-5 and FETCH-5. Without --update, as before: found without being written on, and then closed by its board."""
        for how in ("link found closed","another ID"):
            with self.subTest(how):
                if how=="another ID": self.setUp()
                since = self.looking(only("greenhouse"))
                if how=="another ID":
                    theirs = self.held(since,"samplegardens:50",title="Seed Packer",key="sample gardens|seed packer|exampleton")
                else: theirs = self.held(since,"samplegardens:1",title="Seed Packer",link_status="closed")
                self.copied(since,theirs); self.sites.has["greenhouse"] = [1]; self.fetch(); self.assertEqual((1,0,0),self.counts())
                self.sites.has["greenhouse"] = [dict(n=9,title="Head Seed Packer")]; self.fetch(); self.assertEqual(0,self.postings()[theirs["id"]]["active"])
                self.copied(since,theirs,days=5); self.assertEqual((1,0,0),self.counts())
    def test_a_job_atlas_saw_and_lost_before_the_older_app_saw_it(self):
        """MATCH-1. Found by both, whether or not the owner had decided about Atlas's posting."""
        for decided in (False,True):
            with self.subTest(decided=decided):
                if decided: self.setUp()
                since = self.looking(only("greenhouse")); self.clock += job_fetch.DAY; self.fetch()
                if decided: self.decide(ident("greenhouse",1),"shortlisted")
                self.sites.has["greenhouse"] = [dict(n=9,title="Head Seed Packer")]; self.fetch()
                self.copied(since,self.held(since,"x:1","othersite",title="Seed Packer",key="sample gardens|seed packer|exampleton",day=3))
                self.assertEqual((1,0,0),self.counts())
    def test_after_the_last_copy_is_not_counted(self):
        since = self.looking(only("greenhouse")); self.copied(since,self.held(since,"x:5","othersite",last_seen=self.later(1)),days=2)
        self.clock += 3*job_fetch.DAY; self.fetch(); self.assertEqual((0,0,1),self.counts()); self.assertEqual(2.0,self.compare()["days"])

if __name__=="__main__": unittest.main()
