"""JOB-18: interviews and offers of an application, what is ready for them, and how the stage and the next step follow. Every record is made up."""
import json, unittest
from datetime import datetime, timedelta, timezone
import app, job_talks
import test_job_search as shared
from api_case import ApiCase
from test_job_day import id, many
from test_job_search import one, own

PLANTS = "Seedlings, compost and pruning. Labelled seed trays, planting and a greenhouse with ferns and roses."
def talk(day,**more): return dict(dict(day=day,time="10:00",kind="video",minutes=45,who="Ms Fern",where="A link",notes=""),**more)
def offer(**more): return dict(dict(pay=66000,per="year",hours=40,extra=0,costs=140,share=75,start="",answer_by="",accepted=False,notes=""),**more)
class Talks(ApiCase):
    begin,send,finish,about,decide,undo = (getattr(shared.Kept,n) for n in ("begin","send","finish","about","decide","undo"))
    def hold(self,**records): self.send(records); self.finish()
    def rules(self): self.ok("owner","job-search/settings",revision=0,settings=json.dumps(own()))
    def day(self,ahead=0): return (datetime.fromtimestamp(self.clock,timezone.utc)+timedelta(days=ahead)).strftime("%Y-%m-%d")
    def page(self,n): return self.get("owner",f"job-search/talks/postings/{id(n)}?day={self.day()}")
    def save(self,n,talks=(),offer=None,code=200,**more):
        d = self.page(n); r = self.post("owner","job-search/talks/save",**dict(dict(posting=id(n),version=d["version"],revision=d["revision"],day=self.day(),told=json.dumps(dict(talks=list(talks),offer=offer))),**more)); self.assertEqual(code,r.status_code,r.text); return r.json()
    def stands(self,n): d = self.about(n)["decision"]; return d["status"],d["next_action"],d["next_action_at"]
    def today(self): return self.get("owner",f"job-search/day?day={self.day()}&since={self.day()}T00:00:00%2B00:00")
    def applied(self,*ns):
        self.hold(postings=many(*range(1,max(ns)+1)))
        for n in ns: self.decide(n,status="applied",next_action="Follow up",next_action_at=self.day(7))
    def test_stage_and_next_step(self):
        """TALK-1 to 3."""
        self.applied(1); self.assertEqual((0,[],None),tuple(self.page(1)[k] for k in ("revision","talks","offer")))
        self.assertEqual(dict(revision=1,moved=1,kept_step=0),self.save(1,[talk(self.day(3),kind="phone",time="")])); self.assertEqual(("recruiter_screen","Phone screen",self.day(3)),self.stands(1))
        self.save(1,[talk(self.day(9)),talk(self.day(3),kind="phone",time="13:05")]); self.assertEqual(("interview","Phone screen at 1:05 PM",self.day(3)),self.stands(1)); self.assertEqual([self.day(3),self.day(9)],[t["day"] for t in self.page(1)["talks"]],"In order")
        self.save(1,[talk(self.day(9),time="00:30")]); self.assertEqual(("interview","Interview at 12:30 AM",self.day(9)),self.stands(1))
        self.save(1,[talk(self.day(9),kind="phone")]); self.assertEqual("interview",self.stands(1)[0],"It never moves back")
        self.save(1,[],offer(answer_by=self.day(4))); self.assertEqual(("offer","Answer the offer",self.day(4)),self.stands(1)); self.save(1,[]); self.assertEqual(("offer","Follow up",self.day(7)),self.stands(1))
    def test_undo_and_history(self):
        self.applied(1); self.save(1,[talk(self.day(3))]); s = self.about(1); self.assertEqual(["applied","interview","next"],s["history"][0]["what"]); self.undo(1); self.assertEqual(("applied","Follow up",self.day(7)),self.stands(1)); self.assertEqual(1,len(self.page(1)["talks"]))
        self.save(1,[talk(self.day(4))]); self.assertEqual(("interview","Interview at 10:00 AM",self.day(4)),self.stands(1)); n = len(self.about(1)["history"]); self.save(1,[talk(self.day(4),notes="Bring the photos")]); self.assertEqual(n,len(self.about(1)["history"]),"A note alone changes no decision")
    def test_a_step_of_the_owners_stays(self):
        """TALK-3."""
        self.applied(1); self.decide(1,next_action="Call Ms Fern",next_action_at=self.day(1)); self.assertEqual(dict(revision=1,moved=1,kept_step=1),self.save(1,[talk(self.day(3))])); self.assertEqual(("interview","Call Ms Fern",self.day(1)),self.stands(1))
        self.decide(1,next_action="",next_action_at=""); self.save(1,[talk(self.day(3))]); self.assertEqual("Interview at 10:00 AM",self.stands(1)[1]); self.decide(1,next_action_at=self.day(2)); self.assertEqual(1,self.save(1,[talk(self.day(5))])["kept_step"],"The owner moved it")
    def test_after_the_day(self):
        """TALK-3. Today asks how it went, and a save makes it a follow-up."""
        self.applied(1,2); self.save(1,[talk(self.day(1))]); s = self.today()["steps"]; self.assertEqual(("soon",1),(s[0]["kind"],s[0]["days"]))
        self.clock += 2*86400; s = self.today()["steps"]; self.assertEqual(("after",-1,"interview"),(s[0]["kind"],s[0]["days"],s[0]["status"])); past = self.page(1)["talks"][0]; self.save(1,[dict(past,notes="Went well")]); self.assertEqual(("interview","Follow up",self.day(7)),self.stands(1)); self.assertNotIn("after",[x["kind"] for x in self.today()["steps"]])
        self.save(1,[past],offer(answer_by=self.day(1))); self.clock += 2*86400; s = self.today()["steps"]; self.assertEqual([("late","Answer the offer")],[(x["kind"],x["next_action"]) for x in s if x["id"]==id(1)],"An offer can be late")
    def test_undo_brings_back_a_step_of_atlas(self):
        """TALK-3. A step that Atlas set is known as its own after Undo."""
        self.applied(1); self.save(1,[talk(self.day(3))]); self.save(1,[talk(self.day(5))]); self.undo(1); self.assertEqual(self.day(3),self.stands(1)[2]); self.assertEqual(0,self.save(1,[talk(self.day(8))])["kept_step"]); self.assertEqual(self.day(8),self.stands(1)[2])
        self.save(1,[talk(self.day(8))],offer()); self.undo(1); self.assertEqual("offer",self.save(1,[talk(self.day(8))],offer()) and self.stands(1)[0]); self.assertEqual("Answer the offer",self.stands(1)[1])
    def test_an_old_follow_up(self):
        self.applied(1); self.clock += 15*86400; self.save(1,[talk(self.day(-1))]); self.assertEqual(("Follow up",self.day(7)),self.stands(1)[1:])
        self.save(1,[talk(self.day(0),time="09:00")],time="08:00"); self.assertEqual(self.day(0),self.stands(1)[2]); self.save(1,[talk(self.day(0),time="09:00",notes="Now")],time="09:44"); self.assertEqual(self.day(0),self.stands(1)[2],"It is under way"); self.save(1,[talk(self.day(0),time="09:00",notes="Went well")],time="09:46"); self.assertEqual(("Follow up",self.day(7)),self.stands(1)[1:])
    def test_accepted(self):
        """TALK-9."""
        self.applied(1,2); self.save(1,[],offer(answer_by=self.day(2))); self.save(1,[],offer(accepted=True)); self.assertEqual(("offer","First day",None),self.stands(1)); at = lambda:[x["kind"] for x in self.today()["steps"] if x["id"]==id(1)]; self.assertEqual([],at())
        self.assertEqual([],self.page(2)["others"]); self.save(1,[],offer(accepted=True,start=self.day(3))); self.assertEqual(("First day",self.day(3)),self.stands(1)[1:]); self.assertEqual(["soon"],at()); self.clock += 5*86400; self.assertEqual([],at()); self.save(1,[],offer()); self.assertEqual(("Answer the offer",None),self.stands(1)[1:])
    def test_due_on_the_page_today(self):
        """TALK-3 and 9. The page Today of Atlas says the same as the one of Job Search."""
        due = lambda:[(int(d["id"],16),d["next_action"],d["days"],d["after"]) for d in self.get("owner",f"job-search/due?day={self.day()}")["due"]]
        self.applied(1,2); self.save(1,[],offer(accepted=True,start=self.day(1))); self.save(2,[talk(self.day(1))]); self.assertEqual([(1,"First day",1,False),(2,"Interview at 10:00 AM",1,False)],due())
        self.clock += 2*86400; self.assertEqual([(2,"Say how your interview went",-1,True)],due()); self.decide(2,next_action="Call Ms Fern"); self.assertEqual([(2,"Call Ms Fern",-1,False)],due(),"The owner's own step can be late")
    def test_only_an_application(self):
        self.hold(postings=many(1,2)); self.decide(1,status="shortlisted"); self.assertIn("applied first",self.save(1,[talk(self.day(3))],code=409)["detail"]); self.save(2,[talk(self.day(3))],code=409)
        self.decide(1,status="applied"); self.decide(1,status="rejected",next_action="",next_action_at=""); self.save(1,[talk(self.day(3))]); self.assertEqual(("rejected",None,None),self.stands(1)); self.get("owner",f"job-search/talks/postings/nothing?day={self.day()}",404)
    def test_the_offer(self):
        """TALK-6 and 7."""
        self.rules(); self.applied(1,2,3,4); self.save(1,[],offer(extra=1200)); d = self.page(1); self.assertEqual([67200,round(5600*.75-140)],d["worth"]); self.assertEqual(own()["pay"]["floor"],d["floor"]); self.assertEqual([],d["others"])
        self.save(2,[],offer(pay=20,per="hour",hours=30,costs=0,share=80)); self.assertEqual([31200,2080],self.page(2)["worth"]); self.save(3,[talk(self.day(2)),talk(self.day(5))]); self.save(4,[talk(self.day(-1))])
        o = self.page(1)["others"]; self.assertEqual([(id(2),31200,None),(id(3),None,self.day(2))],[(x["id"],x["offer"] and x["offer"]["yearly"],x["talk"] and x["talk"]["day"]) for x in o]); self.decide(2,status="withdrawn"); self.assertEqual([id(3)],[x["id"] for x in self.page(1)["others"]])
    def test_get_ready(self):
        """TALK-4 and 5."""
        self.hold(postings=[one(1,description=PLANTS)]); self.decide(1,status="applied",resume_variant="shop"); self.assertEqual((False,[]),tuple(self.page(1)[k] for k in ("knows","asked"))); self.rules()
        r = self.page(1)["ready"]; self.assertEqual((0,3,4),(r["revision"],len(r["stories"]),len(r["questions"]))); self.assertIn("{day}",r["thanks"])
        body = dict(stories=[dict(title="The wet summer",text="I saved the seedlings."),dict(title="Compost",text="")],questions=["Who waters?"],thanks="Thanks",more_time="Wait"); self.ok("owner","job-search/talks/ready",revision=0,ready=json.dumps(body)); d = self.page(1)
        self.assertEqual(dict(revision=1,**body),d["ready"]); found = {a["skill"]:(a["has"],a["stories"]) for a in d["asked"]}; self.assertEqual((False,["The wet summer"]),found["seedlings"]); self.assertEqual((False,[]),found["compost"],"A story without words is none"); self.assertFalse(found["pruning"][0]); self.decide(1,status="applied",resume_variant="plants"); self.assertTrue(next(a for a in self.page(1)["asked"] if a["skill"]=="pruning")["has"])
        self.assertEqual(409,self.post("owner","job-search/talks/ready",revision=0,ready=json.dumps(body)).status_code); self.decide(1,status="applied",resume_variant="Another"); self.assertIsNone(self.page(1)["asked"][0]["has"],"An unknown resume is not said to lack it")
    def test_refused(self):
        """TALK-1, 6 and 10."""
        self.applied(1); good = talk(self.day(1))
        for words,talks,o in (("Interview 1: day",[talk("soon")],None),("interview 2 is not a day",[good,talk("2027-02-30")],None),("Interview 1: time",[talk(self.day(1),time="25:00")],None),("at most 12",[good]*13,None),("The offer: pay",[],offer(pay=0)),("The offer: share",[],offer(share=101)),("answer by",[],offer(answer_by="2027-13-01")),("password",[talk(self.day(1),notes="password: hunter22x")],None),("Extra",[dict(good,more=1)],None)):
            said = self.save(1,talks,o,code=422)["detail"]; self.assertIn(words,said); self.assertNotIn("hunter22x",said)
        self.assertEqual((0,[]),(self.page(1)["revision"],self.page(1)["talks"])); self.assertIn("not today's",self.save(1,[good],code=422,day=self.day(9))["detail"]); self.save(1,[good]); self.save(1,[],code=409,revision=0); self.save(1,[],code=409,version="old"); self.assertEqual(1,len(self.page(1)["talks"]))
        r = lambda **m:self.post("owner","job-search/talks/ready",revision=0,ready=json.dumps(dict(dict(stories=[],questions=[],thanks="",more_time=""),**m))); self.assertIn("Story 1",r(stories=[dict(title=" ",text="x")]).json()["detail"]); self.assertEqual(422,r(questions=["q"]*31).status_code); self.assertEqual(422,r(stories=[dict(title="My password",text="hunter22x")]).status_code)
    def test_on_a_repeat(self):
        """The interviews stand with the decision, whichever copy is shown."""
        self.applied(1); self.save(1,[talk(self.day(3))]); self.send(dict(postings=[*many(2),one(1,duplicate_of=id(2))]),name="b"); self.finish(name="b",update=True); self.assertEqual(1,len(self.page(2)["talks"])); self.save(2,[talk(self.day(3)),talk(self.day(4))]); self.assertEqual(1,self.sql("SELECT count(*) FROM job_talks")[0][0])
        self.save(2,[],offer()); self.applied_again()
    def applied_again(self):
        """Two copies with an offer each are one job, and never the rival of itself."""
        self.sql("INSERT INTO job_decisions(id,status,updated_at) VALUES(?,?,?)",id(2),"offer","2026-12-28T00:00:00+00:00"); self.sql("INSERT INTO job_talks VALUES(?,1,?,'[]',0)",id(2),json.dumps(dict(talks=[],offer=offer()))); self.assertEqual([],self.page(2)["others"])
    def test_private(self):
        """TALK-10 and 11."""
        self.applied(1); d = self.page(1); body = dict(posting=id(1),version=d["version"],revision=0,day=self.day(),told=json.dumps(dict(talks=[talk(self.day(1),who="Zebra",notes="Giraffe")],offer=offer(notes="Okapi"))))
        a,b = (self.post("owner","job-search/talks/save",rid="same",**body).json() for _ in range(2)); self.assertEqual((a,1),(b,self.page(1)["revision"])); self.ok("owner","job-search/talks/ready",revision=0,ready=json.dumps(dict(stories=[dict(title="Lion",text="")],questions=[],thanks="",more_time="")))
        said = json.dumps(self.sql("SELECT * FROM request_log"))+json.dumps(self.sql("SELECT * FROM events")); self.assertFalse([w for w in ("Zebra","Giraffe","Lion","Okapi") if w in said])
        self.assertEqual({"/v1/job-search/talks/save","/v1/job-search/talks/ready","/v1/job-search/talks/postings/{id}"},{r.path for r in job_talks.router.routes},"Try a new route here too"); at = f"job-search/talks/postings/{id(1)}?day={self.day()}"
        for who,scopes in dict(helper=("read","task","memory","home","report"),maker=("worker",)).items():
            self.scoped(who,*scopes); self.get(who,at,403); self.refused(403,who,"job-search/talks/save",**body); self.refused(403,who,"job-search/talks/ready",revision=1,ready="{}")
        self.assertEqual(401,self.http.get("/v1/"+at).status_code)

if __name__=="__main__": unittest.main()
