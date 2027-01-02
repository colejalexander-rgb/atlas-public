"""JOB-04: Atlas keeps the owner's Job Search records and settings. Every record here is made up."""
import json, os, unittest
from adapters.jobsearch import posting
from api_case import ApiCase, lasting
import storage, job_copy, job_decisions, job_list, job_records, job_search, job_store, recovery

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
    def about(self,n): return self.get("owner",f"job-search/postings/{n:012x}")["change"]
    def decide(self,n,code=200,version=None,**change):
        """One change. A note is of today, unless a day is given."""
        if change.get("note") or "reasons" in change: change = dict(dict(day="2026-12-28"),**change)
        r = self.post("owner","job-search/decide",posting=f"{n:012x}",version=version or self.about(n)["version"],change=json.dumps(change))
        self.assertEqual(code,r.status_code,r.text); return r.json()["changed"] if code==200 else r.json()["detail"]
    def undo(self,n,code=200,version=None):
        r = self.post("owner","job-search/undo",posting=f"{n:012x}",version=version or self.about(n)["version"])
        self.assertEqual(code,r.status_code,r.text); return self.about(n)["decision"] if code==200 else r.json()["detail"]
    def status(self,n): return next(p["status"] for p in self.ok("owner","job-search/find")["rows"] if p["id"]==f"{n:012x}")
    def page(self,kind): return self.get("owner","job-search/records/"+kind)["rows"]
    def counts(self): return list(self.get("owner","job-search")["counts"].values())

    def test_one_posting_read_alone_is_as_in_the_whole_list(self):
        """SPEED-7: only the copies of it are read then, and pay is worked out only for what is returned."""
        k = lambda n:f"{n:012x}"
        self.send(dict(postings=[one(1),one(2,duplicate_of=k(1)),one(3,duplicate_of=k(2)),one(4,duplicate_of=k(5)),one(5),one(7,company="Demo Nursery"),one(6,title="Other",salary_text="$20 an hour",salary_min=41600)],
            decisions=[decided(2),decided(4,status="shortlisted")],passes=[refusal(1),refusal(2,job_id=k(6),company=None,reasons='["pay"]')],ratings=[rated(1),rated(5,passed=0)],locals=[nearby(3),nearby(5)])); self.finish()
        with storage.db(False) as c:
            every = job_list.shown(c); self.assertEqual({k(1):"applied",k(2):"applied",k(3):"applied",k(4):"shortlisted",k(5):"shortlisted",k(6):"passed",k(7):"hidden"},{p["id"]:p["status"] for p in every})
            for p in every: self.assertEqual(p,job_list.listed(c,p["id"])); self.assertNotIn("pay",p)
            plan = " ".join(r[3] for r in c.execute("EXPLAIN QUERY PLAN "+job_list.SHOWN+" WHERE p.id IN (SELECT value FROM json_each(?))",(json.dumps([k(1)]),)) if "json_each" not in r[3]); self.assertNotIn("SCAN",plan)
        rows = {p["id"]:p for p in self.ok("owner","job-search/find",weak=True)["rows"]}; self.assertEqual("from $41,600 a year, worked out from hourly pay",rows[k(6)]["pay"]); self.assertFalse(set(job_list.RAW)&set(rows[k(6)]))
    def test_where_the_facts_come_from(self):
        """SHOW-1. Pay, drive and years each say where they come from, and nothing when it is not sure."""
        pay = dict(salary_min=None)
        self.send(dict(postings=[one(1,company="A"),one(2,company="B",**pay,description="Pay is $52,000 to $60,000 a year. Requires 3 years of experience in a greenhouse.",location="Exampleton"),
                one(3,company="C",**pay),one(4,company="D",**pay),one(5,company="E",**pay,description=None),one(6,company="F")],
            ratings=[rated(1),rated(2,sal_min=52000,sal_source="$52,000 to $60,000",yoe=3,commute_min=20,work_mode="onsite"),rated(3,sal_min=52000,sal_source="AI reading"),
                rated(4,sal_min=52000,sal_source="words that are not in the posting",commute_min=999,work_mode="onsite",yoe=7),rated(6)])); self.finish()
        self.ok("owner","job-search/settings",revision=0,settings=json.dumps(own()))
        with storage.db() as c: c.execute("INSERT INTO job_own VALUES(?,?,0)",(f"{6:012x}",T3))
        said = {n:self.get("owner",f"job-search/postings/{n:012x}")["sources"] for n in range(1,7)}
        self.assertEqual(["site","text","ai",None,None,"yours"],[said[n]["pay"] for n in range(1,7)])
        self.assertEqual(("Exampleton","Requires 3 years of experience in a greenhouse."),(said[2]["drive"],said[2]["years"]))
        self.assertEqual((None,None),(said[4]["drive"],said[4]["years"]))
    def test_where_a_local_jobs_pay_comes_from(self):
        """SHOW-1. "site" only for the site's own words that the title does not say, "text" only for words that are there, and "posted" is no source."""
        pay,hour = dict(salary_min=None),"$19 an hour"
        self.send(dict(postings=[one(1,company="A",**pay,salary_text=hour),one(2,company="B",**pay,salary_text=hour,title="Seed Packer "+hour),one(3,company="C",**pay,description="We pay $19 an hour."),
                one(4,company="D",**pay),one(5,company="E",salary_min=39520.0),one(6,company="F",**pay,description="The role was posted in May.")],
            ratings=[rated(6,sal_min=52000,sal_source="posted")],
            locals=[*(nearby(n,hourly_min=19,pay_source=hour) for n in (1,2,3,4)),nearby(5,hourly_min=19,pay_source="posted")])); self.finish()
        self.assertEqual(["site","text","text",None,None,None],[self.get("owner",f"job-search/postings/{n:012x}")["sources"]["pay"] for n in range(1,7)])
    def test_the_years_quote_holds_the_number(self):
        """SHOW-1. A long clause is cut around the number the years were read from."""
        long = "Our greenhouse team, which grows many kinds of plants for gardens all over the region, "*3+"asks for 3 years of experience in plant care"+", and for patience with seedlings"*6+"."
        self.send(dict(postings=[one(1,description=long)],ratings=[rated(1,yoe=3)])); self.finish()
        years = self.get("owner",f"job-search/postings/{1:012x}")["sources"]["years"]; self.assertIn("3 years of experience",years); self.assertLessEqual(len(years),222); self.assertTrue(years.startswith("…") and years.endswith("…"),years)
    def test_what_is_due_for_today(self):
        """ORB-5: late and coming steps by the owner's own date. No ended application, no date that is none, and nobody else's."""
        self.assertEqual(dict(held=False,due=[]),self.get("owner","job-search/due?day=2027-01-04"))
        step = lambda n,day,**more: decided(n,next_action="Call",next_action_at=day,**more)
        self.send(dict(postings=[one(n) for n in range(1,9)],decisions=[step(1,"2027-01-02"),step(2,"2027-01-04"),step(3,"2027-01-11T09:00:00"),step(4,"2027-01-12"),step(5,"soon"),step(6,"2027-01-04",status="rejected"),step(7,"2027-01-04",status="passed"),step(8,"")])); self.finish()
        d = self.get("owner","job-search/due?day=2027-01-04"); self.assertEqual((True,[(1,-2),(2,0),(3,7)]),(d["held"],[(int(x["id"],16),x["days"]) for x in d["due"]]))
        self.scoped("phone","read"); self.get("phone","job-search/due?day=2027-01-04",403)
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
        self.send(later); self.assertEqual(dict(added=1,changed=2,already=0,only_here=2,left=2),self.finish(update=True))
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
        posts = {"import":dict(import_id="a",parts=1,as_of=T3,counts=dict(postings=0,decisions=0,passes=0,ratings=0,locals=0)),"import/part":dict(import_id="a",part=1,records="{}"),"import/finish":dict(import_id="a"),"find":dict(words="Seed Packer"),"settings":dict(revision=0,settings="{}"),"decide":dict(posting="x",version="x",change="{}"),"undo":dict(posting="x",version="x")}
        gets = ["","/due?day=2027-01-04","/records/postings","/postings/x","/settings"]
        self.assertEqual({f"/v1/job-search{p}" for p in (*("/"+p for p in posts),"","/due","/records/{kind}","/postings/{id}")},{r.path for module in (job_search,job_decisions,job_copy) for r in module.router.routes},"Try a new route here too")
        for who in ("helper","checker","maker"):
            for path in gets: self.get(who,"job-search"+path,403)
            for path,body in posts.items(): self.refused(403,who,"job-search/"+path,**body)
        for path in gets: self.assertEqual(401,self.http.get("/v1/job-search"+path).status_code)
        self.send(FULL); self.finish(); self.ok("owner","job-search/settings",revision=0,settings=json.dumps(own()))
        # DECIDE-7. What the owner decides reaches no log either, and nor does a refusal of it.
        self.decide(3,status="passed",reasons=["experience"],detail="Orchid grafting",note="Greenhouse too damp",resume_variant="Bulb resume",next_action="Ask again"); self.undo(3)
        self.refused(409,"owner","job-search/decide",posting=f"{3:012x}",version="Orchid",change='{"note":"Orchid"}'); self.refused(422,"owner","job-search/decide",posting=f"{3:012x}",version="x",change='{"Orchid":"Greenhouse"}')
        self.assertEqual(3,self.ok("owner","job-search/find",words="seed packer SAMPLE")["found"])
        kept = lasting(json.dumps(self.sql("SELECT payload,result FROM request_log")+self.sql("SELECT action,result FROM audit"))+json.dumps(self.get("helper","overview")))
        for word in ("SAMPLE","Sample Gardens","Seed Packer","bench 1","greenhouse","Greenhouse","Orchid","Bulb resume","Ask again","passed","experience",f"{3:012x}","Demo Nursery","Exampleton","61000"): self.assertNotIn(word,kept)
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
        self.assertEqual(([2,1,7,5],[5,2]),(ids()[:4],ids(order="newest")[:2]))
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
        def said(local=False,**p): return job_list.pay({**dict.fromkeys(("sal_min","sal_max","sal_source","salary_min","salary_max","salary_text","hourly_min","hourly_max","pay_source")),"local":local,**p})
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
            with storage.db(False) as c:
                with self.assertRaises(Exception) as e: job_store.settings(c)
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
        with storage.db(False) as c: self.assertEqual(given,job_store.settings(c))
        self.sql("UPDATE job_settings SET data=replace(data,'\"floor\"','\"flour\"')")
        self.assertIn("pay lacks floor",now()["problem"]); self.assertIsNone(now()["settings"]); self.assertIn("no longer fit",why())
    def test_a_recovery_copy_keeps_them(self):
        """STORE-8."""
        self.send(FULL); self.finish(); self.ok("owner","job-search/settings",revision=0,settings=json.dumps(own())); self.send(FULL)
        # DECIDE-7. With a change, its history, and what the older app says instead.
        self.decide(1,status="offer",note="Said yes"); self.decide(3,employer="hide"); self.undo(3); self.send(dict(decisions=[decided(1,status="rejected")])); self.finish(); self.send(FULL)
        look = lambda:[self.sql(f"SELECT * FROM {t} ORDER BY rowid") for t in ("job_changes","job_theirs","job_postings","job_texts","job_decisions","job_passes","job_ratings","job_locals","job_settings","job_staged","job_import")]
        before = look(); self.assertTrue(all(before)); recovery.check(self.path,self.path+".copy"); self.path += ".copy"; self.assertEqual(before,look())
        os.environ["ATLAS_DB"] = self.path   # and the copy can still undo and still keeps the owner's
        self.send(dict(decisions=[decided(1,status="rejected")])); self.assertEqual(1,self.finish()["kept"]); self.assertEqual("rejected",self.undo(1)["status"])
    # JOB-06. The clock stands at 28 December 2026, 12:00 UTC.
    def test_a_decision(self):
        """DECIDE-1. The older app's rules, worked out by hand from its code."""
        now = "2026-12-28T12:00:00+00:00"
        self.send(dict(postings=[one(1),one(2),one(3)],decisions=[decided(1,resume_variant="plants ",next_action="Call ",next_action_at="soon")],ratings=[rated(1)],locals=[nearby(3)])); self.finish()
        self.assertEqual(1,self.decide(2,status="shortlisted")); self.assertEqual(blank("decisions",id=f"{2:012x}",status="shortlisted",updated_at=now),self.about(2)["decision"]); self.assertEqual("shortlisted",self.status(2))
        self.assertEqual(0,self.decide(2,status="shortlisted")); self.assertEqual(1,len(self.about(2)["history"]),"Nothing new is no change")
        self.decide(2,status="applied",resume_variant="Plants",next_action_at="2027-01-04",note=" Sent \n  it ")
        d = self.about(2)["decision"]; self.assertEqual((now,"Plants","Follow up","2027-01-04","[2026-12-28] Sent it",None),tuple(d[k] for k in ("applied_at","resume_variant","next_action","next_action_at","notes","lane")))
        self.clock += 86400*5; self.decide(2,status="interview"); self.decide(2,status="applied"); self.decide(2,note="Again",day="2027-01-03")
        d = self.about(2)["decision"]; self.assertEqual((now,"2027-01-02T12:00:00+00:00","[2026-12-28] Sent it\n[2027-01-03] Again"),(d["applied_at"],d["updated_at"],d["notes"]))
        self.clock -= 86400*5; self.decide(2,next_action="",next_action_at="",resume_variant=""); self.assertEqual([None]*3,[self.about(2)["decision"][k] for k in ("next_action","next_action_at","resume_variant")])
        self.decide(1,status="offer"); was = decided(1,resume_variant="plants ",next_action="Call ",next_action_at="soon"); self.assertEqual(dict(was,status="offer",updated_at=now),self.about(1)["decision"],"What was not changed is as it was imported")
        self.assertEqual(["plants "],self.about(3)["resumes"])
        self.decide(3,status="ready_to_apply"); self.assertEqual("bridge",self.about(3)["decision"]["lane"]); self.assertIsNone(self.about(1)["decision"]["lane"])
        for status in job_records.STATUSES: self.decide(3,status=status); self.assertEqual(status,self.status(3))
    def test_what_is_refused(self):
        self.send(dict(postings=[one(1),one(2,company="-")],decisions=[decided(1)])); self.finish(); before = self.about(1)
        for change,words in (({},"one change"),(dict(status="maybe"),"status"),(dict(more=1),"more"),(dict(note="x"*2001),"note"),(dict(next_action_at="soon"),"next_action_at"),(dict(next_action_at="2027-02-30"),"not a day"),(dict(status="applied",reasons=[]),"Not interested"),(dict(reasons=["pay"]),"Not interested"),(dict(status="passed",reasons=["bad"]),"reasons"),
                (dict(status="applied",employer="hide"),"one change"),(dict(employer="hide",take_back=1),"one change"),(dict(note="x",day="2026-12-26"),"not today"),(dict(note="x",day="2026-12-30"),"not today"),(dict(note="x",day=""),"not today"),(dict(status="passed",reasons=[],day="no"),"not today"),
                (dict(note="password: hunter2hunter2"),"password"),(dict(next_action="password: hunter2hunter2"),"password"),(dict(resume_variant="password: hunter2hunter2"),"password"),(dict(status="passed",reasons=["experience"],detail="password: hunter2hunter2"),"password")):
            with self.subTest(change): said = self.decide(1,422,**change); self.assertIn(words,said); self.assertNotIn("hunter2",said)
        for day in ("2026-12-27","2026-12-29"): self.decide(1,note="x",day=day); self.undo(1)
        self.assertIn("status first",self.decide(2,422,note="A thought")); self.assertIn("answer",self.decide(1,404,take_back=1))
        self.assertEqual(before["decision"],self.about(1)["decision"]); self.refused(404,"owner","job-search/decide",posting="none",version="x",change='{"status":"applied"}'); self.assertIn("no change to undo",self.undo(2,409))
        self.refused(422,"owner","job-search/decide",posting=f"{1:012x}",version="x",change="no")
    def test_not_interested(self):
        """DECIDE-2. As the older app's pass, hide, show and forget do it."""
        self.send(dict(postings=[one(n,company=c,title=f"Job {n}") for n,c in enumerate(("Demo Nursery","The Demo Nursery, Inc.","Sample Gardens","Sample Gardens","Sample Gardens"),1)])); self.finish(); now = "2026-12-28T12:00:00+00:00"
        self.decide(1,status="passed",reasons=["company","pay","experience"],detail="Roses",note="Too far"); a = self.about(1)
        self.assertEqual("[2026-12-28] Not interested: Needs experience I don't have (Roses), Pay too low, Not this company. Too far",a["decision"]["notes"]); self.assertEqual(["passed","hidden"],[self.status(1),self.status(2)],"The employer is hidden under each way to write it")
        self.assertEqual(refusal(job_decisions.MINE+1,job_id=f"{1:012x}",title="Job 1",reasons='["experience", "pay", "company"]',detail="Roses",note="Too far",created_at=now),self.page("passes")[0])
        self.assertIn("hides an employer",self.decide(1,409,take_back=job_decisions.MINE+1))
        self.assertEqual((1,0),(self.decide(2,employer="show"),self.decide(2,employer="show"))); self.assertEqual((["experience","pay"],1),(json.loads(self.page("passes")[0]["reasons"]),self.page("passes")[0]["active"]),"The other reasons stay"); self.assertEqual("none",self.status(2))
        self.decide(1,take_back=job_decisions.MINE+1); self.assertEqual((0,"passed"),(self.page("passes")[0]["active"],self.status(1)),"Taken back, and still not interested")
        for n,reasons,note,kept in ((3,[],"",0),(3,["closed"],"",0),(4,["other"],"",0),(4,["other"],"Odd",1),(5,[],"Odd",1),(5,["closed","work"],"",1)):
            before = len(self.page("passes")); self.decide(n,status="passed",reasons=reasons,note=note); self.assertEqual(kept,len(self.page("passes"))-before,(reasons,note))
        self.assertTrue(self.about(3)["decision"]["notes"].startswith("[2026-12-28] Not interested\n[2026-12-28] Not interested: Posting is closed or filled"))
        self.assertEqual((1,0),(self.decide(3,employer="hide"),self.decide(4,employer="hide"))); row = self.page("passes")[-1]; self.assertEqual((None,None,"Sample Gardens",'["company"]'),tuple(row[k] for k in ("job_id","title","company","reasons")))
        self.decide(4,employer="show"); self.assertEqual(0,self.page("passes")[-1]["active"]); self.decide(3,status="passed",reasons=["company","other"],detail="Roses"); self.assertIsNone(self.page("passes")[-1]["detail"],"Only a missing experience has one")
        self.decide(3,employer="show"); self.assertEqual(0,self.page("passes")[-1]["active"],"Something else teaches nothing without a note")
        self.decide(3,status="passed",reasons=["company","other"],note="Odd"); self.decide(3,employer="show"); self.assertEqual((1,'["other"]'),tuple(self.page("passes")[-1][k] for k in ("active","reasons")))
    def test_undo(self):
        """DECIDE-3. Back to the first, exactly, and in order across postings of one employer."""
        self.send(dict(postings=[one(1),one(2),one(3)],decisions=[decided(1)],passes=[refusal(5,company="Sample Gardens")])); self.finish(); first = self.about(1)["decision"]
        self.decide(1,status="interview"); second = self.about(1)["decision"]; self.decide(1,note="Went well"); self.assertEqual([["interview","interview","note"],["applied","interview"]],[h["what"] for h in self.about(1)["history"]])
        self.assertEqual(second,self.undo(1)); self.assertEqual(first,self.undo(1)); self.assertIn("no change",self.undo(1,409)); self.assertTrue(all(h["undone"] for h in self.about(1)["history"])); self.assertEqual(2,len(self.about(1)["history"]))
        self.decide(2,status="passed",reasons=["pay"]); self.assertIsNone(self.undo(2)); self.assertEqual(([5],"hidden"),([p["id"] for p in self.page("passes")],self.status(2)))
        self.decide(2,employer="show"); self.decide(3,employer="hide"); self.decide(2,employer="show"); self.assertTrue(self.about(3)["undo"]["later"]); self.assertIn("another posting",self.undo(3,409))
        self.undo(2); self.undo(3); self.undo(2); self.assertEqual([refusal(5,company="Sample Gardens")],self.page("passes"))
        self.decide(2,status="passed",reasons=["pay"]); ids = [p["id"] for p in self.page("passes")]; self.undo(2); self.decide(2,status="passed",reasons=["pay"]); self.assertEqual(1,len({p["id"] for p in self.page("passes")}&{*ids}),"An ID is not used twice")
    def test_the_version_after_a_change_on_a_repeated_posting(self):
        """DECIDE-9. Undoing the only decision can move which copy holds it. The version given back is the one read next."""
        self.send(dict(postings=[one(1),one(2,duplicate_of=f"{1:012x}")])); self.finish()
        saved = self.ok("owner","job-search/decide",request_id="save-repeat",posting=f"{2:012x}",version=self.about(2)["version"],change=json.dumps(dict(status="shortlisted")))
        self.assertEqual(saved["version"],self.about(2)["version"])
        about = self.about(1)
        undone = self.ok("owner","job-search/undo",request_id="undo-repeat",posting=f"{1:012x}",version=about["version"])
        self.assertEqual(undone["version"],self.about(1)["version"])
    def test_what_an_import_may_change(self):
        """DECIDE-4."""
        base = dict(postings=[one(n) for n in range(1,6)],decisions=[decided(1),decided(2),decided(3)],passes=[refusal(1,job_id=f"{4:012x}",reasons='["pay"]'),refusal(2)])
        self.send(base); self.finish(); self.decide(1,status="recruiter_screen"); self.decide(1,status="offer"); self.decide(4,take_back=1); self.decide(5,status="shortlisted")
        self.send(base); self.assertEqual(dict(added=0,changed=0,already=8,only_here=0,kept=2,both=0),self.finish()); self.assertEqual([],self.sql("SELECT * FROM job_theirs"),"The older app did not change them too")
        later = dict(base,decisions=[decided(1,status="rejected",updated_at=T3),decided(2,status="interview",updated_at=T3),decided(3),decided(5)])
        self.send(later); self.assertIn("1 decisions",self.finish(409)); self.assertEqual([],self.sql("SELECT * FROM job_theirs")); self.send(later)
        self.assertEqual(dict(added=0,changed=1,already=7,only_here=0,kept=3,both=2),self.finish(update=True)); self.assertEqual(["offer","interview","applied","shortlisted"],[self.status(n) for n in (1,2,3,5)])
        d = self.ok("owner","job-search/find",status="differs"); self.assertEqual(([1,5],2),(sorted(int(r["id"],16) for r in d["rows"]),d["differs"]))
        self.assertEqual([("decisions","rejected",T3)],[(t["kind"],t["row"]["status"],t["as_of"]) for t in self.about(1)["theirs"]])
        # A copy from before says nothing new about them.
        self.send(dict(decisions=[decided(1,status="closed")]),as_of=T2); self.assertEqual(dict(added=0,changed=0,already=0,only_here=5,kept=1,both=1),self.finish()); self.assertEqual("rejected",self.about(1)["theirs"][0]["row"]["status"])
        # Undone down to the first, the older app's last word stands, and the same copy finds nothing to change.
        self.decide(1,note="Wait"); self.assertEqual("offer",self.undo(1)["status"]); self.undo(1); self.assertEqual(decided(1,status="rejected",updated_at=T3),self.undo(1)); self.assertEqual(([],"applied"),(self.about(1)["theirs"],self.undo(5)["status"]))
        self.send(later); self.assertEqual(dict(added=0,changed=0,already=10,only_here=0,kept=1,both=0),self.finish()); self.assertEqual("rejected",self.status(1))
        self.send(dict(decisions=[decided(1,status="closed",updated_at=T3)])); self.assertEqual(1,self.finish(update=True)["changed"],"What was undone is the older app's again"); self.assertEqual("closed",self.status(1))
        # Both now say the same, so there is no difference left to show.
        self.decide(3,status="offer"); self.send(dict(decisions=[decided(3,status="closed")])); self.finish(); self.assertEqual(1,len(self.about(3)["theirs"])); same = self.about(3)["decision"]; self.send(dict(decisions=[same])); self.assertEqual(1,self.finish()["already"]); self.assertEqual([],self.about(3)["theirs"])
        self.send(dict(decisions=[decided(3,status="closed")])); self.finish(); self.send(dict(decisions=[decided(3)])); self.finish(); self.assertEqual([],self.about(3)["theirs"],"The older app went back to what it said")
    def test_a_hidden_employer_and_an_import(self):
        """DECIDE-4 for an employer that was hidden without a posting."""
        self.send(dict(postings=[one(1),one(2,company="Demo Nursery")],passes=[refusal(1,company="Sample Gardens")])); self.finish(); self.decide(1,employer="show")
        self.send(dict(passes=[refusal(1,company="Sample Gardens",note="Rude")])); self.assertEqual(1,self.finish(update=True)["both"]); self.assertEqual("none",self.status(1)); d = self.ok("owner","job-search/find",status="differs")
        self.assertEqual([f"{1:012x}"],[r["id"] for r in d["rows"]]); self.assertEqual(["Rude"],[t["row"]["note"] for t in self.about(1)["theirs"]]); self.assertEqual([],self.about(2)["theirs"]); self.undo(1); self.assertEqual(("hidden","Rude"),(self.status(1),self.page("passes")[0]["note"]))
    def test_a_change_counts_once(self):
        """DECIDE-5."""
        self.send(dict(postings=[one(1),one(2)],decisions=[decided(1)])); self.finish(); old = self.about(1)["version"]
        body = dict(posting=f"{1:012x}",version=old,change=json.dumps(dict(note="Rang",day="2026-12-28")))
        receipt = self.post("owner","job-search/decide",rid="same",**body).json()
        self.assertEqual(dict(changed=1,version=self.about(1)["version"]),receipt)
        self.assertEqual(receipt,self.post("owner","job-search/decide",rid="same",**body).json())
        self.assertEqual([('{"changed":1}',)],self.sql("SELECT result FROM audit WHERE action='job-search:decide'"))
        self.assertEqual(1,self.about(1)["decision"]["notes"].count("Rang")); self.assertIn("Nothing was saved",self.decide(1,409,version=old,status="offer")); self.assertIn("Nothing was saved",self.undo(1,409,version=old))
        seen = self.about(1)["version"]; body = dict(posting=f"{1:012x}",version=seen)
        undone = self.post("owner","job-search/undo",rid="back",**body).json()
        self.assertEqual(dict(changed=1,version=self.about(1)["version"]),undone)
        self.assertEqual(undone,self.post("owner","job-search/undo",rid="back",**body).json())
        self.assertNotEqual(old,self.about(1)["version"],"The same words after a change and its undo are another state"); self.assertEqual(409,self.post("owner","job-search/decide",posting=f"{1:012x}",version=old,change='{"status":"offer"}').status_code)
        self.assertEqual(self.about(1)["version"],next(r["version"] for r in self.ok("owner","job-search/find")["rows"] if r["id"]==f"{1:012x}"),"The row and the opened posting agree")
        seen = self.about(2)["version"]; self.decide(1,employer="hide"); self.decide(2,409,version=seen,status="applied")   # the employer was hidden meanwhile
        seen = self.about(1)["version"]; self.send(dict(decisions=[decided(1,status="offer")])); self.finish(update=True); self.decide(1,409,version=seen,status="closed")
        seen = self.about(2)["version"]; self.send(dict(passes=[refusal(1,job_id=f"{2:012x}",reasons='["pay"]')])); self.finish(); self.decide(2,409,version=seen,status="applied")
        # An import that Atlas kept apart changes what an undo would bring.
        self.decide(2,status="applied"); seen = self.about(2)["version"]; self.send(dict(decisions=[decided(2,status="closed")])); self.finish(); self.undo(2,409,version=seen); self.assertEqual("closed",self.undo(2)["status"])
    def test_a_repeat_changes_the_copy_that_was_decided(self):
        """DECIDE-6."""
        self.send(dict(postings=[one(1),one(2,duplicate_of=f"{1:012x}"),one(3,duplicate_of=f"{1:012x}")],decisions=[decided(2)])); self.finish()
        self.assertEqual(f"{2:012x}",self.about(1)["on"]); self.decide(1,status="offer"); self.assertEqual([(f"{2:012x}","offer")],[(d["id"],d["status"]) for d in self.page("decisions")]); self.assertEqual(["offer"]*3,[self.status(n) for n in (1,2,3)])
        self.decide(3,status="passed",reasons=["pay"]); self.assertEqual(f"{2:012x}",self.page("passes")[0]["job_id"]); self.undo(1); self.assertEqual("applied",self.undo(2)["status"])

if __name__=="__main__": unittest.main()
