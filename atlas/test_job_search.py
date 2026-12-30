"""JOB-04: Atlas keeps the owner's Job Search records and settings. Every record here is made up."""
import json, unittest
from adapters.jobsearch import posting
from api_case import ApiCase, lasting
import app, job_records, job_search, recovery

T1,T2,T3 = (f"2026-12-{d}T10:00:00+00:00" for d in (10,20,28))
def blank(kind_,**given): return {**dict.fromkeys(job_records.KINDS[kind_].model_fields),**given}
def one(n,**more): return blank("postings",**{**dict(id=f"{n:012x}",source="greenhouse",external_id=str(n),company="Sample Gardens",title="Seed Packer",description=f"Pack seeds, bench {n}.",salary_min=50000.5,first_seen=T1,last_seen=T2,active=1),**more})
def decided(n,**more): return blank("decisions",**{**dict(id=f"{n:012x}",status="applied",applied_at=T1,updated_at=T2,notes="[2026-12-20] Called the greenhouse \n"),**more})
def refusal(n,**more): return blank("passes",**{**dict(id=n,company="Demo Nursery",reasons='["company"]',created_at=T2,active=1),**more})
def rated(n,**more): return blank("ratings",**{**dict(id=f"{n:012x}",passed=1,reasons='["salary unknown"]',rank=61.5,scored_at=T2),**more})
def nearby(n,**more): return blank("locals",**{**dict(id=f"{n:012x}",passed=1,kind="shop",hourly_min=18.5,reasons="[]",scored_at=T2),**more})
FULL = dict(postings=[one(1),one(2,duplicate_of=f"{1:012x}",description=""),one(3,description=None)],decisions=[decided(1)],passes=[refusal(1)],ratings=[rated(1),rated(3,passed=0)],locals=[nearby(3)])
def own():
    """Settings that are not the example."""
    s = posting.example(); s["pay"]["target"] = 61000
    return s

class Kept(ApiCase):
    def begin(self,parts,name="a",as_of=T3,**counts):
        total = {k:sum(len(p.get(k,())) for p in parts) for k in job_records.KINDS}
        return self.ok("owner","job-search/import",import_id=name,as_of=as_of,parts=len(parts),counts={**total,**counts})
    def send(self,*parts,name="a",as_of=T3):
        self.begin(parts,name,as_of)
        for n,p in enumerate(parts,1): self.ok("owner","job-search/import/part",import_id=name,part=n,records=json.dumps(p))
    def finish(self,code=200,name="a",**more):
        r = self.post("owner","job-search/import/finish",import_id=name,**more)
        self.assertEqual(code,r.status_code,r.text); return r.json() if code==200 else r.json()["detail"]
    def page(self,kind): return self.get("owner","job-search/records/"+kind)["rows"]
    def counts(self): return list(self.get("owner","job-search")["counts"].values())

    def test_held_as_given(self):
        """STORE-2. A space at the end stays, and an empty text and a missing one stay two things."""
        self.send(dict(postings=FULL["postings"]),{k:v for k,v in FULL.items() if k!="postings"})
        self.assertEqual(([0]*5,None),(self.counts(),self.get("owner","job-search")["last_import"]),"Nothing is shown before the last step")
        self.assertEqual(dict(added=8,changed=0,already=0,only_here=0),self.finish())
        self.assertEqual([3,1,1,2,1],self.counts()); self.assertEqual(dict(as_of=T3,finished=self.clock),self.get("owner","job-search")["last_import"])
        for kind in ("decisions","passes","ratings","locals"): self.assertEqual(FULL[kind],self.page(kind))
        got = self.get("owner",f"job-search/postings/{1:012x}")
        self.assertEqual(("Pack seeds, bench 1.",50000.5,FULL["decisions"][0]["notes"],61.5,[]),(got["posting"]["text"],got["posting"]["salary_min"],got["decision"]["notes"],got["rating"]["rank"],got["passes"]))
        self.assertEqual([64,"",None],[r["text"] and len(r["text"]) for r in self.page("postings")])
        self.assertEqual(dict(applied=1),self.get("owner","job-search")["statuses"])
        self.get("owner","job-search/postings/none",404)
    def test_pages(self):
        self.send(dict(postings=[one(n) for n in range(1,8)])); self.finish()
        first = self.get("owner","job-search/records/postings?limit=5"); rest = self.get("owner",f"job-search/records/postings?limit=5&after={first['after']}")
        self.assertEqual(([1,2,3,4,5],[6,7],None),([int(r["id"],16) for r in first["rows"]],[int(r["id"],16) for r in rest["rows"]],rest["after"]))
        self.get("owner","job-search/records/tasks",422)
    def test_all_or_nothing(self):
        """STORE-4. Whatever is missing or wrong, Atlas shows what it showed before."""
        self.send(dict(postings=[one(9)])); self.finish(); before = self.page("postings")
        parts = [dict(postings=[one(1)]),dict(decisions=[decided(1)])]
        self.begin(parts); self.assertIn("missing",self.finish(409))
        self.assertIn("Part 1 of 2 is next",self.refused(409,"owner","job-search/import/part",import_id="a",part=2,records="{}"))
        self.ok("owner","job-search/import/part",import_id="a",part=1,records=json.dumps(parts[0])); self.assertIn("missing",self.finish(409))
        self.refused(409,"owner","job-search/import/part",import_id="other",part=2,records="{}")
        self.begin(parts,"b"); self.assertIn("another one",self.finish(409,"a"),"A new import ends the one before it")
        self.begin([{}],"c",postings=1); self.ok("owner","job-search/import/part",import_id="c",part=1,records="{}"); self.assertIn("missing",self.finish(409,"c"))
        for kind,row in (("decisions",decided(5)),("ratings",rated(5)),("locals",nearby(5)),("postings",one(5,duplicate_of=f"{6:012x}"))):
            self.send({kind:[row]}); self.assertIn("its posting is missing",self.finish(422))
        self.assertEqual(before,self.page("postings")); self.assertEqual([1,0,0,0,0],self.counts())
        self.send({}); self.assertEqual(([],1),(self.sql("SELECT * FROM job_staged"),len(self.sql("SELECT * FROM job_texts"))),"What an ended import sent is cleared")
        self.finish(); self.assertIn("over",self.finish(409))
    def test_a_bad_row_is_named(self):
        self.begin([{}])
        for kind,row,words in (("decisions",decided(1,status="maybe"),"status"),("decisions",decided(1,updated_at="yesterday"),"updated_at"),("decisions",decided(1,updated_at="2026-12-20T10:00:00-06:00"),"updated_at"),("postings",one(1,active=2),"active"),
                ("postings",one(1,title=None),"title"),("postings",one(1,salary_min="50"),"salary_min"),("postings",one(1,more=1),"more"),("postings",one(1,id="x"),"id"),("ratings",rated(1,rank=float("inf")),"rank"),("passes",refusal(1,note="password: hunter2hunter2"),"password")):
            said = self.refused(422,"owner","job-search/import/part",import_id="a",part=1,records=json.dumps({kind:[row]}))
            self.assertIn(words,said); self.assertIn(kind+", ID",said); self.assertNotIn("hunter2",said)
        for text in ("no","[]",'{"tasks":[]}','{"postings":1}',"["*5000): self.refused(422,"owner","job-search/import/part",import_id="a",part=1,records=text)
        self.assertIn("twice",self.refused(422,"owner","job-search/import/part",import_id="a",part=1,records=json.dumps(dict(postings=[one(1),one(1)]))))
        self.assertEqual([],self.sql("SELECT * FROM job_staged"))
    def test_twice_and_later(self):
        """STORE-5."""
        self.send(FULL); self.finish(); self.send(FULL); self.assertEqual(dict(added=0,changed=0,already=8,only_here=0),self.finish())
        later = dict(postings=[one(1,last_seen=T3,active=0),one(4)],decisions=[decided(1,status="interview",updated_at=T3)])
        self.send(later); said = self.finish(409)
        self.assertIn("1 postings, 1 decisions",said); self.assertIn(f"{1:012x}",said); self.assertEqual("applied",self.page("decisions")[0]["status"])
        self.send(later); self.assertEqual(dict(added=1,changed=2,already=0,only_here=2),self.finish(update=True))
        self.assertEqual(("interview",[4,1,1,2,1]),(self.page("decisions")[0]["status"],self.counts()),"What the copy lacks stays")
    def test_an_older_copy_never_replaces(self):
        self.send(dict(postings=[one(1)],passes=[refusal(1,active=0)])); self.finish()
        self.send(dict(passes=[refusal(1)]),as_of=T2)
        for update in (False,True): self.assertIn("This copy is older",self.finish(409,update=update))
        self.assertEqual((0,T3),(self.page("passes")[0]["active"],self.get("owner","job-search")["last_import"]["as_of"]))
        self.send(dict(postings=[one(1)]),as_of=T2); self.assertEqual(1,self.finish()["already"],"One that says the same does no harm")
        # Nor does it make what Atlas holds look older, so that a copy from in between could go back over it.
        self.send(dict(postings=[one(1)]),as_of=T1); self.finish()
        self.send(dict(passes=[refusal(1)]),as_of=T2); self.assertIn("This copy is older",self.finish(409,update=True)); self.assertEqual(T3,self.get("owner","job-search")["last_import"]["as_of"])
    def test_only_the_owner(self):
        """STORE-1."""
        self.scoped("helper","read","task","memory","home","report"); self.scoped("checker","read","review"); self.scoped("maker","worker")
        posts = {"import":dict(import_id="a",parts=1,as_of=T3,counts=dict(postings=0,decisions=0,passes=0,ratings=0,locals=0)),"import/part":dict(import_id="a",part=1,records="{}"),"import/finish":dict(import_id="a"),"find":dict(words="Seed Packer"),"settings":dict(revision=0,settings="{}")}
        gets = ["","/records/postings","/postings/x","/settings"]
        self.assertEqual({f"/v1/job-search{p}" for p in (*("/"+p for p in posts),"","/records/{kind}","/postings/{id}")},{r.path for r in job_search.router.routes},"Try a new route here too")
        for who in ("helper","checker","maker"):
            for path in gets: self.get(who,"job-search"+path,403)
            for path,body in posts.items(): self.refused(403,who,"job-search/"+path,**body)
        for path in gets: self.assertEqual(401,self.http.get("/v1/job-search"+path).status_code)
        self.send(FULL); self.finish(); self.ok("owner","job-search/settings",revision=0,settings=json.dumps(own()))
        self.assertEqual(3,self.ok("owner","job-search/find",words="seed packer SAMPLE")["found"])
        kept = lasting(json.dumps(self.sql("SELECT payload,result FROM request_log")+self.sql("SELECT action,result FROM audit"))+json.dumps(self.get("helper","overview")))
        for word in ("SAMPLE","Sample Gardens","Seed Packer","bench 1","greenhouse","Demo Nursery","Exampleton","61000"): self.assertNotIn(word,kept)
        self.assertEqual([dict(added=8,already=0,changed=0,only_here=0)],[json.loads(r) for r, in self.sql("SELECT result FROM audit WHERE action='job-search:import'")])
    def test_the_list(self):
        """LIST-1. The status, the rating that counts and the order, worked out by hand."""
        def find(**q): return self.ok("owner","job-search/find",**q)
        def ids(**q): return [int(r["id"],16) for r in find(**q)["rows"]]
        self.assertEqual((0,None,None),tuple(find()[k] for k in ("held","newest","as_of")))
        self.send(dict(postings=[one(1),one(2,title="Bulb Sorter",location="Exampleton",first_seen=T2),one(3,company="Demo Nursery, Inc."),one(4,duplicate_of=f"{5:012x}"),one(5,first_seen=T3),one(6),one(7)],
            decisions=[decided(1,status="interview"),decided(4)],passes=[refusal(1),refusal(2,job_id=f"{6:012x}",reasons='["pay"]'),refusal(3,company="Sample Gardens",active=0),refusal(4,company="Sample Gardens",reasons='["pay"]')],
            ratings=[rated(1,rank=70,rule_components="{}",rule_verdict="maybe",rule_why='["near"]',ai_verdict="skip",ai_why='["old"]'),rated(2,rank=80,components="{}",ai_fit=75,ai_verdict="apply",ai_summary="Good.",why_not='["far"]',rule_components="{}",rule_verdict="skip",ai_scored_at=T3),rated(7,passed=0,rank=5,reasons="broken")],
            locals=[nearby(7,score=75,signals='["starts soon"]'),nearby(1,score=99)])); self.finish()
        d = find(); row = {int(r["id"],16):r for r in d["rows"]}
        self.assertEqual(dict(interview=1,applied=2,hidden=1,passed=1,none=2),d["statuses"]); self.assertEqual((7,T3,T3),(d["held"],d["newest"],d["as_of"]))
        self.assertEqual((f"{4:012x}",None),(row[5]["decided_on"],row[4]["decided_on"]),"A decision about a repeat is about the same job")
        self.assertEqual([("rules","maybe",["near"],T2),("ai","apply",[],T3),("local",None,["starts soon"],T2),(None,None,[],None)],[(r["by"],r["verdict"],r["why"],r["rated"]) for r in (row[1],row[2],row[7],row[3])])
        self.assertEqual(([2,7,1,5],[5,2]),(ids()[:4],ids(order="newest")[:2]))
        self.assertEqual(([2],[2],[1],[],[3]),(ids(words="SORTER exampleton"),ids(words="bulb"),ids(status="interview"),ids(words="bulb",status="interview"),ids(status="hidden")))
        self.assertEqual([],ids(words="bench"),"Only title, employer and place are searched")
        for bad in (dict(status="maybe"),dict(order="worst"),dict(start=-1),dict(words="x"*201)): self.refused(422,"owner","job-search/find",**bad)
        got = self.get("owner",f"job-search/postings/{5:012x}"); self.assertEqual(([f"{4:012x}"],"applied"),(got["repeats"],got["shown"]["status"]))
        self.assertEqual([],self.sql("SELECT * FROM audit WHERE action LIKE '%find%'"))
    def test_a_repeat_points_to_the_copy_that_was_decided(self):
        self.send(dict(postings=[one(1),one(2,duplicate_of=f"{1:012x}"),one(3,duplicate_of=f"{4:012x}"),one(4),one(5,duplicate_of=f"{4:012x}"),one(6)],decisions=[decided(1),decided(3,status="offer")],passes=[refusal(1,job_id=f"{3:012x}")])); self.finish()
        d = self.ok("owner","job-search/find"); got = {int(r["id"],16):(r["status"],r["decided_on"] and int(r["decided_on"],16)) for r in d["rows"]}
        self.assertEqual({1:("applied",None),2:("applied",1),3:("offer",None),4:("offer",3),5:("offer",3),6:("none",None)},got); self.assertEqual(1,d["statuses"]["none"])
    def test_a_dropped_posting_has_no_rating(self):
        self.send(dict(postings=[one(1),one(2)],decisions=[decided(1)],ratings=[rated(1,passed=0,rank=0,components="{}",ai_fit=70,ai_verdict="apply",reasons='["asks for a license"]'),rated(2,rank=0)])); self.finish()
        rows = {r["id"][-1]:r for r in self.ok("owner","job-search/find")["rows"]}
        self.assertEqual((True,None,None,["asks for a license"]),tuple(rows["1"][k] for k in ("dropped","rank","verdict","flags"))); self.assertEqual((False,0),(rows["2"]["dropped"],rows["2"]["rank"]))
    def test_a_reason_that_is_no_list(self):
        self.send(dict(postings=[one(1)],passes=[refusal(1,job_id=f"{1:012x}",reasons="null"),refusal(2,job_id=f"{1:012x}",reasons="too far"),refusal(3,job_id=f"{1:012x}",reasons='["pay"]')])); self.finish()
        self.assertEqual([([],"null"),([],"too far"),(["pay"],'["pay"]')],[(p["why"],p["reasons"]) for p in self.get("owner",f"job-search/postings/{1:012x}")["passes"]])
    def test_pay(self):
        """LIST-1. As the posting said it, and what the older app worked out says so. By hand: $20 an hour is 20 x 2,080 = $41,600 a year."""
        def said(local=False,**p): return job_search.pay({**dict.fromkeys(("sal_min","sal_max","sal_source","salary_min","salary_max","salary_text","hourly_min","hourly_max","pay_source")),"local":local,**p})
        per_hour = ", worked out from hourly pay"
        for given,want in (
                (dict(sal_min=41600,sal_max=52000,sal_source="$20 - $25 per hour"),("$41,600 to $52,000 a year"+per_hour,"$20 - $25 per hour")),
                (dict(sal_min=41600.0,sal_max=52000.0,sal_source="$20 – $25"),("$41,600 to $52,000 a year"+per_hour,"$20 – $25")),
                (dict(sal_min=50003.2,sal_source="24.04/hr"),("from $50,003.20 a year"+per_hour,"24.04/hr")),
                (dict(sal_min=60000,sal_source="$5,000 a month"),("from $60,000 a year, worked out from monthly pay","$5,000 a month")),
                (dict(sal_min=60000,sal_max=70000,sal_source="$60k–$70k/yr"),("$60,000 to $70,000 a year","$60k–$70k/yr")),
                (dict(sal_min=41600,sal_max=41600,sal_source="$41,600 a year, $20 an hour"),("$41,600 a year","$41,600 a year, $20 an hour")),
                (dict(sal_max=52000,sal_source="posted"),("up to $52,000 a year",None)),
                (dict(sal_min=50000,sal_max=61234.5,sal_source="AI read of posting"),("$50,000 to $61,234.50 a year (AI read)",None)),
                (dict(salary_min=41600,salary_max=52000,salary_text="$20–$25/hr"),("$41,600 to $52,000 a year"+per_hour,"$20–$25/hr")),
                (dict(salary_max=25),("up to $25 an hour",None)),(dict(salary_text="Competitive"),("Competitive","Competitive")),({},("Pay unknown",None)),
                (dict(local=True,sal_min=41600,sal_max=52000,sal_source="$20 - $25 per hour",hourly_min=20.0,hourly_max=25.0,pay_source="$20 - $25 per hour"),("$20 to $25 an hour","$20 - $25 per hour")),
                (dict(local=True,hourly_min=20.0,hourly_max=20.0,pay_source="$41,600 a year"),("$20 an hour, worked out from yearly pay","$41,600 a year")),
                (dict(hourly_min=20.0,sal_min=41600,sal_source="x"),("from $41,600 a year","x"))):
            self.assertEqual(want,said(**given))
    def test_the_list_comes_in_pages(self):
        """LIST-6."""
        self.send(dict(postings=[one(n) for n in range(1,61)])); self.finish()
        pages = [self.ok("owner","job-search/find",start=n)["rows"] for n in (0,25,50,75)]
        self.assertEqual([25,25,10,0],[len(p) for p in pages]); self.assertEqual(60,len({r["id"] for p in pages for r in p}))
    def test_settings(self):
        """STORE-7. Missing or wrong ones are named, and the example never stands in."""
        def now(): return self.get("owner","job-search/settings")
        def why():
            with app.db(False) as c:
                with self.assertRaises(Exception) as e: job_search.settings(c)
            return e.exception.detail
        self.assertEqual(dict(revision=0,settings=None,problem="The Job Search settings are missing"),now()); self.assertIn("missing",why())
        def wrong(change): s = own(); change(s); return json.dumps(s)
        for text,words in ((wrong(lambda s:s["pay"].pop("floor")),"pay lacks floor"),(wrong(lambda s:s["home"].update(state="Ohio")),"home.state"),(wrong(lambda s:s.update(more=1)),"unknown more"),
                (json.dumps(posting.example()),"example"),("{","not JSON"),('{"pay":1,"pay":2}',"twice: pay"),("null","must be a group"),("["*100000,"nested")):
            self.assertIn(words,self.refused(422,"owner","job-search/settings",revision=0,settings=text))
        self.assertEqual(0,now()["revision"])
        given = own(); given["titles"]["families"] = dict(reversed(given["titles"]["families"].items()))
        self.ok("owner","job-search/settings",revision=0,settings=json.dumps(given))
        self.assertEqual(json.dumps(given),json.dumps(now()["settings"]),"The first job family wins, so the order is kept")
        self.assertIn("changed",self.refused(409,"owner","job-search/settings",revision=0,settings=json.dumps(own())))
        with app.db(False) as c: self.assertEqual(given,job_search.settings(c))
        self.sql("UPDATE job_settings SET data=replace(data,'\"floor\"','\"flour\"')")
        self.assertIn("pay lacks floor",now()["problem"]); self.assertIsNone(now()["settings"]); self.assertIn("no longer fit",why())
    def test_a_recovery_copy_keeps_them(self):
        """STORE-8."""
        self.send(FULL); self.finish(); self.ok("owner","job-search/settings",revision=0,settings=json.dumps(own())); self.send(FULL)
        look = lambda:[self.sql(f"SELECT * FROM {t} ORDER BY rowid") for t in ("job_postings","job_texts","job_decisions","job_passes","job_ratings","job_locals","job_settings","job_staged","job_import")]
        before = look(); self.assertTrue(all(before)); recovery.check(self.path,self.path+".copy"); self.path += ".copy"; self.assertEqual(before,look())

if __name__=="__main__": unittest.main()
