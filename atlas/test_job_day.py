"""JOB-12: the picks of a day, what the owner's reasons change about them, the next steps and the applications. Every record is made up."""
import json, unittest, unittest.mock
import app, job_day, storage
import test_job_search as shared
from api_case import ApiCase
from test_job_search import blank, decided, nearby, one, own, rated, refusal, T1, T2, T3

TODAY = "job-search/day?day=2026-12-28&since=2026-12-28T06:00:00%2B00:00"      # the owner is six hours behind, and it is six in the morning there
def fit(n,rank=50,verdict="maybe",**more): return rated(n,**{**dict(rank=rank,rule_components="{}",rule_verdict=verdict),**more})
def many(*numbers,**more): return [one(n,company=f"Garden {n}",**more) for n in numbers]
id = lambda n:f"{n:012x}"

class Day(ApiCase):
    begin,send,finish,about,decide,undo = (getattr(shared.Kept,n) for n in ("begin","send","finish","about","decide","undo"))
    # The tests of the base class run in their own file.
    def hold(self,**records): self.send(records); self.finish()
    def day(self,size=5): return self.get("owner",TODAY+f"&size={size}")
    def picks(self,size=5): return [int(p["id"],16) for p in self.day(size)["picks"]]
    def test_which_are_picked(self):
        """DAY-1, by hand: by score (JOB-30). The rest each fail one condition."""
        self.hold(postings=many(1,2,3)+many(4,active=0)+many(5,link_status="closed")+many(6,7,8)+many(9,duplicate_of=id(1))+[one(10,company="Garden 2"),one(11,company="Garden 11")],
            ratings=[fit(1,40,"apply"),fit(2,60),fit(3,55),*(fit(n,90) for n in (4,5,9)),fit(6,90,"skip"),fit(7,90,passed=0),fit(10,58)],locals=[nearby(11,score=30)])
        d = self.day(); self.assertEqual([2,10,3,1,11],[int(p["id"],16) for p in d["picks"]],"8 has no rating. 10 is of the same employer as 2 and stands there too (JOB-27)")
        self.assertEqual((11,0,5),(d["held"],d["decided"],d["waiting"]))
    def test_one_list_in_parts(self):
        """LOOK-6 and 11. Every job once, in the order of the whole, and a later part holds nothing else."""
        self.hold(postings=many(*range(1,61)),ratings=[fit(n,90-n/2) for n in range(1,61)])
        part = lambda start,size=25:self.get("owner",TODAY+f"&start={start}&size={size}"); got = [part(n) for n in (0,25,50)]
        self.assertEqual(list(range(1,61)),[int(p["id"],16) for d in got for p in d["picks"]]); self.assertEqual([60]*3,[d["waiting"] for d in got]); self.assertEqual({"picks","waiting","before","mark"},set(got[1])); self.assertEqual([got[0]["mark"],got[1]["mark"]],[got[1]["before"],got[2]["before"]])
        self.assertEqual(25,len(self.get("owner",TODAY)["picks"])); self.assertEqual([],part(60)["picks"]); self.assertEqual(60,len(part(0,1000)["picks"]))
        self.decide(1,status="shortlisted"); self.decide(2,status="passed",reasons=[]); d = part(0); self.assertEqual((2,58,3,27),(d["decided"],d["waiting"],*(int(d["picks"][n]["id"],16) for n in (0,-1))))
        self.decide(1,status="applied"); self.assertEqual(2,self.day()["decided"],"A second change to one job is no second decision"); self.undo(2); self.assertEqual([2,3,4,5,6],self.picks())
        for wrong in ("&start=-1","&size=0","&size=1001"): self.get("owner",TODAY+wrong,422)
    def test_pay_teaches(self):
        """DAY-2. The highest pay refused is 52,000. By the hour, 25 is 52,000 and 26 is more. Unknown pay is no reason."""
        pay = lambda n,high:fit(n,90-n,sal_max=high)
        self.hold(postings=[p|dict(salary_min=None) for p in many(*range(1,8))],ratings=[pay(1,52000),pay(2,51000),pay(3,52001),pay(4,None),pay(5,25),pay(6,26),pay(7,52000)])
        self.decide(1,status="passed",reasons=["pay"]); d = self.day(); self.assertEqual(([3,4,6],dict(pay=3)),(self.picks(),d["left_out"])); self.assertEqual(6,d["way"]["worth"])
        self.assertEqual([(2,"pay"),(5,"pay"),(7,"pay")],sorted((int(a["id"],16),a["why"]) for a in d["aside"]),"SHOW-2: the jobs behind the count"); self.assertEqual({"id","title","company","why"},set(d["aside"][0]))
        self.assertEqual(7,self.ok("owner","job-search/find")["found"],"They stay in the list")
        self.undo(1); self.assertEqual({},self.day()["left_out"])
        self.hold(passes=[refusal(1,job_id=id(9),reasons='["pay"]',created_at="2026-09-01T10:00:00+00:00")],postings=[one(9,company="Old")],ratings=[pay(9,90000)]); self.assertEqual({},self.day()["left_out"],"After 90 days it no longer counts")
    def test_other_reasons_teach(self):
        self.hold(postings=many(1,2,3,location="Exampleton")+many(4,5,6,7,8,location="Sampleville")+many(20,21,location="Remote"),
            ratings=[fit(1,90,family="shop"),fit(2,80,family="shop"),fit(3,70,senior=1),fit(4,69,senior=1),*(fit(n,60-n,family="grounds") for n in (5,6,7,8)),fit(20,30,work_mode="remote"),fit(21,29,work_mode="remote")])
        self.decide(1,status="passed",reasons=["location"]); self.assertEqual(dict(location=2),self.day()["left_out"])
        self.decide(20,status="passed",reasons=["location"]); self.assertEqual(dict(location=2),self.day()["left_out"],"Remote is no place to refuse")
        self.decide(4,status="passed",reasons=["too_senior"]); self.assertEqual(dict(location=1,too_senior=1),self.day()["left_out"],"The first reason that holds counts")
        for n in (5,6): self.decide(n,status="passed",reasons=["work"])
        self.assertNotIn("work",self.day()["left_out"]); self.decide(7,status="passed",reasons=["work"]); self.assertEqual(1,self.day()["left_out"]["work"])
    def test_what_a_pick_says(self):
        """DAY-3. Beside the owner's own figures, and unknown as unknown."""
        self.hold(postings=many(1,first_seen=T3)+many(2),ratings=[fit(1,60,yoe=3,sal_min=50000,sal_max=60000,kw_hits='["compost"]',kw_missing='["pruning"]',commute_min=12,work_mode="onsite"),fit(2,50)])
        d = self.day(); self.assertEqual((None,None),(d["floor"],d["your_years"])); self.assertIn("missing",d["problem"])
        self.ok("owner","job-search/settings",revision=0,settings=json.dumps(own())); d = self.day(); a,b = d["picks"]
        self.assertEqual((50000,2,None),(d["floor"],d["your_years"],d["problem"]))
        self.assertEqual((True,60000,3,12,["compost"],["pruning"],True),tuple(a[k] for k in ("new","yearly","years","commute","have","missing","compared")))
        self.assertEqual((False,50000.5,None,None,[],[],False),tuple(b[k] for k in ("new","yearly","years","commute","have","missing","compared")))
        self.assertEqual(1,self.ok("owner","job-search/decide",posting=a["id"],version=a["version"],change='{"status":"shortlisted"}')["changed"],"The version fits a decision")
    def test_a_due_follow_up_has_its_note_at_every_open_stage(self):
        """SHOW-4. As on the application's page: not with an offer written down, and the page is told of a talk to come."""
        sent = lambda n,status:decided(n,status=status,applied_at="2026-12-01T20:00:00+00:00",updated_at="2026-12-01T20:00:00+00:00",next_action="Follow up",next_action_at="2026-12-26",notes=None)
        self.hold(postings=many(1,2,3,4,5),decisions=[sent(1,"applied"),sent(2,"recruiter_screen"),sent(3,"interview"),sent(4,"offer"),sent(5,"rejected")])
        with storage.db() as c:
            c.execute("INSERT INTO job_talks VALUES(?,1,?,'[]',0)",(id(3),json.dumps(dict(talks=[dict(day="2027-01-05",time="10:00")],offer=None))))
            c.execute("INSERT INTO job_talks VALUES(?,1,?,'[]',0)",(id(4),json.dumps(dict(talks=[],offer=dict(accepted=False)))))
        d = self.day(); fill = {int(s["id"],16):s["fill"] for s in d["steps"] if "fill" in s}
        self.assertEqual({1,2,3},set(fill)); self.assertEqual([dict(day="2027-01-05",time="10:00")],fill[3]["talks"]); self.assertNotIn("talks",fill[1]); self.assertIn("{title}",d["note"])
    def test_held_counts_what_its_list_shows(self):
        """SHOW-2. One that left the older app's copy is listed only when asked for, so it is not counted."""
        self.hold(postings=many(1,2,3))
        with storage.db() as c: c.execute("INSERT INTO job_signs(id,absent) VALUES(?,?)",(id(2),"2026-12-27T00:00:00+00:00"))
        self.assertEqual((2,2),(self.day()["way"]["found"],self.ok("owner","job-search/find",weak=True)["found"]))
    def test_the_left_out_list_keeps_the_best(self):
        """SHOW-2. Cut by rank, not by where a posting stood."""
        self.hold(postings=many(1,2,3),ratings=[fit(1,10,sal_max=30000),fit(2,30,sal_max=30000),fit(3,90,sal_max=30000)]); self.ok("owner","job-search/settings",revision=0,settings=json.dumps(own()))
        with unittest.mock.patch.object(job_day,"ASIDE",2): d = self.day()
        self.assertEqual(([3,2],3),([int(a["id"],16) for a in d["aside"]],d["way"]["worth"]))
    def test_applications_and_steps(self):
        """DAY-5, 6 and 7. Worked out by hand on 28 December."""
        at = lambda d:f"2026-12-{d:02d}T20:00:00+00:00"
        app = lambda n,status,sent,changed,**more:decided(n,status=status,applied_at=at(sent),updated_at=at(changed),notes=None,**more)
        self.hold(postings=many(*range(1,11))+many(11,duplicate_of=id(1)),decisions=[app(1,"applied",20,20),app(2,"applied",22,22),app(3,"interview",10,20,next_action="Interview",next_action_at="2026-12-29"),app(4,"rejected",1,15),
            app(5,"offer",2,26),app(6,"applied",5,5,next_action="Call",next_action_at="2026-12-26"),app(7,"applied",5,5,next_action="Call",next_action_at="2027-01-20"),
            blank("decisions",id=id(8),status="shortlisted",updated_at=T2,next_action="Write",next_action_at="2026-12-28"),blank("decisions",id=id(9),status="passed",updated_at=T2),blank("decisions",id=id(10),status="withdrawn",updated_at=at(9)),app(11,"applied",19,19)])
        d = self.day(); by = {int(a["id"],16):a for a in d["applications"]}
        self.assertEqual({1,2,3,4,5,6,7,10},set(by),"11 is another copy of 1"); self.assertEqual([1,1,1,1,1,1,0,0],[a["open"] for a in d["applications"]])
        self.assertEqual([("applied",at(10),True),("interview",at(20),False)],[tuple(e[k] for k in ("status","at","sure")) for e in by[3]["events"]])
        self.assertEqual([("withdrawn",False)],[(e["status"],e["sure"]) for e in by[10]["events"]],"The day of applying was never kept")
        self.assertEqual((8,True,6,False,False),(by[1]["silent"],by[1]["quiet"],by[2]["silent"],by[2]["quiet"],by[7]["quiet"]))
        self.assertEqual([("late",6),("offer",5),("today",8),("quiet",1),("soon",3)],[(s["kind"],int(s["id"],16)) for s in d["steps"]])
        self.assertEqual(dict(found=11,worth=0,applied=8,answered=3,offers=1),d["way"])
        self.assertEqual(({3,4,5},{5}),({n for n,a in by.items() if a["answered"]},{n for n,a in by.items() if a["offer"]}),"SHOW-2: the applications behind each count"); self.assertFalse(any("fill" in a for a in d["applications"]))
        fill = {int(s["id"],16):s["fill"] for s in d["steps"] if "fill" in s}; self.assertEqual({1},set(fill),"SHOW-4: only a follow-up with no other step"); self.assertEqual(dict(title="Seed Packer",company="Garden 1",applied_at=at(20)),fill[1]); self.assertIn("{title}",d["note"])
        # A change made in Atlas has its own day, and one that was undone is not a stage.
        self.decide(2,status="recruiter_screen"); self.decide(2,status="interview"); self.undo(2)
        self.assertEqual([("applied",True),("recruiter_screen",True)],[(e["status"],e["sure"]) for e in next(a for a in self.day()["applications"] if a["id"]==id(2))["events"]])
    def test_the_older_apps_stages_are_kept(self):
        """What the older app said stays on the line, with its own day, whatever the owner does after it."""
        at = "2026-12-20T20:00:00+00:00"; old = lambda n,status,**more:blank("decisions",id=id(n),status=status,updated_at=at,**more)
        self.hold(postings=many(1,2,3,4,5,6),decisions=[old(1,"interview",applied_at=T1),old(2,"offer"),old(3,"shortlisted"),old(4,"closed")])
        line = lambda n:next(([(e["status"],e["sure"]) for e in a["events"]] for a in self.day()["applications"] if a["id"]==id(n)),None)
        self.decide(1,note="Called"); self.assertIn(dict(status="interview",at=at,sure=False),next(a for a in self.day()["applications"] if a["id"]==id(1))["events"],"A note is no new stage")
        self.decide(1,status="withdrawn"); self.decide(2,status="closed"); self.decide(3,status="closed")
        self.assertEqual([[("applied",True),("interview",False),("withdrawn",True)],[("offer",False),("closed",True)],None,None],[line(n) for n in (1,2,3,4)],"3 and 4 were never applied to")
        self.assertEqual((2,2,1),tuple(self.day()["way"][k] for k in ("applied","answered","offers")))
        for status in ("applied","interview","applied"): self.decide(5,status=status); self.clock += 60
        self.assertEqual([("applied",True),("interview",True),("applied",True)],line(5)); self.decide(6,status="interview"); self.decide(6,status="applied"); self.assertEqual([("interview",True),("applied",True)],line(6))
    def test_a_stage_taken_back_is_not_counted(self):
        """DAY-7. Applied again after an offer is how the owner corrects it, as in JOB-19. The line keeps what was said."""
        self.hold(postings=many(1,2)); way = lambda:tuple(self.day()["way"][k] for k in ("applied","answered","offers"))
        for status in ("applied","offer"): self.decide(1,status=status); self.clock += 60
        self.assertEqual((1,1,1),way()); self.decide(1,status="applied"); self.assertEqual((1,0,0),way()); self.assertEqual(3,len(self.day()["applications"][0]["events"]))
        self.clock += 60; self.decide(1,status="rejected"); self.assertEqual((1,1,0),way())
    def test_copies_of_one_job(self):
        """The list shows what is decided on the posting shown for the others. So does this."""
        copy = lambda n,of:one(n,company=f"Garden {of}",duplicate_of=id(of)); write = dict(next_action="Write",next_action_at="2026-12-20")
        self.hold(postings=many(1,2,3)+[copy(11,1),copy(12,2),copy(13,3)],decisions=[decided(1,status="passed"),decided(11),decided(2),decided(12,status="shortlisted",**write),decided(13,next_action="Call",next_action_at="20261229")])
        d = self.day(); self.assertIn((id(3),"2026-12-29",1),[(s["id"],s["next_day"],s["days"]) for s in d["steps"]],"A date without dashes comes out with them"); self.assertEqual({id(2),id(3)},{a["id"] for a in d["applications"]}); self.assertNotIn("Write",[s["next_action"] for s in d["steps"]])
    def test_a_step_that_gave_way_is_not_due(self):
        """The page Today of Atlas asks for the same steps. 1 was refused, and 11 repeats it. 2 and 12 were not listed at the same time."""
        step = lambda n:decided(n,status="shortlisted",applied_at=None,next_action=f"Write {n}",next_action_at="2026-12-29")
        self.hold(postings=many(1,2,3,last_seen="2026-12-27T10:00:00+00:00")+[one(11,company="Garden 1",duplicate_of=id(1),last_seen="2026-12-27T10:00:00+00:00"),one(12,company="Garden 2",duplicate_of=id(2),first_seen="2026-01-02T10:00:00+00:00",last_seen="2026-01-03T10:00:00+00:00",active=0)],decisions=[decided(1,status="passed"),step(11),decided(2,status="passed"),step(12),step(3)])
        due = lambda:sorted(d["next_action"] for d in self.get("owner","job-search/due?day=2026-12-28")["due"]); self.assertEqual(["Write 12","Write 3"],due()); self.assertEqual(due(),sorted(s["next_action"] for s in self.day()["steps"]))
    def test_a_copy_of_a_copy_keeps_its_application(self):
        self.hold(postings=many(3)+[one(1,company="Garden 3",duplicate_of=id(3)),one(2,company="Garden 3",duplicate_of=id(1))],decisions=[decided(2)])
        self.assertEqual([id(2)],[a["id"] for a in self.day()["applications"]])
    def test_silence_counts_the_owners_days(self):
        """T is 03:00 UTC on the 22nd, which is still the 21st where the owner is: seven days."""
        self.hold(postings=many(1),decisions=[decided(1,applied_at="2026-12-22T03:00:00+00:00",updated_at="2026-12-22T03:00:00+00:00")]); self.assertEqual((7,True),tuple(self.day()["applications"][0][k] for k in ("silent","quiet")))
    def test_the_list_without_weak_matches(self):
        """DAY-8. 1 is rated skip, 2 was dropped, 3 fits, 4 is rated skip but saved, and 5 has no rating."""
        self.hold(postings=many(1,2,3,4,5),ratings=[fit(1,80,"skip"),fit(2,passed=0),fit(3),fit(4,20,"skip")],decisions=[decided(4,status="shortlisted")])
        def find(**q): d = self.ok("owner","job-search/find",**q); return sorted(int(r["id"],16) for r in d["rows"]),d["weak"]
        self.assertEqual(([1,2,3,4,5],0),find()); self.assertEqual(([3,4,5],2),find(weak=False)); self.assertEqual(([3,5],2),find(weak=False,status="none"))
        self.assertEqual(([1,2,3,4,5],0),find(weak=False,words="seed")); self.assertEqual(([4],0),find(weak=False,status="shortlisted"))
    def test_nothing_yet(self):
        d = self.day(); self.assertEqual((0,[],[],[]),tuple(d[k] for k in ("held","picks","steps","applications"))); self.assertEqual(dict(found=0,worth=0,applied=0,answered=0,offers=0),d["way"])
    def test_only_the_owner_and_nothing_is_written(self):
        """DAY-9."""
        self.assertEqual({"/v1/job-search/day"},{r.path for r in job_day.router.routes},"Try a new route here too")
        self.hold(postings=many(1),ratings=[fit(1)],decisions=[decided(1,next_action_at="soon",next_action="Call")])
        for who,scopes in dict(helper=("read","task","memory","home","report"),maker=("worker",)).items(): self.scoped(who,*scopes); self.get(who,TODAY,403)
        self.assertEqual(401,self.http.get("/v1/"+TODAY).status_code)
        tables = [t for t, in self.sql("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'job\\_%' ESCAPE '\\'")]; held = lambda:[self.sql(f"SELECT * FROM {t}") for t in tables]
        was = held(); self.day(); self.assertEqual(was,held())
        for wrong in ("day?day=2026-12-28","day?day=x&since="+T3.replace("+","%2B"),"day?day=2026-12-28&since=2026-12-28","day?day=2020-01-01&since=2026-12-28T06:00:00%2B00:00","day?day=2026-11-01&since=2026-11-01T06:00:00%2B00:00"): self.get("owner","job-search/"+wrong,422)

if __name__=="__main__": unittest.main()
