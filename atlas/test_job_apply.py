"""JOB-14: the closest resume, the owner's answers, the posting as it read, and the follow-up. Every record is made up."""
import json, unittest
import app, job_apply
import test_job_search as shared
from api_case import ApiCase
from test_job_day import id, many
from test_job_search import one, own

PLANTS = "Seedlings, compost and pruning. Labelled seed trays, planting and a greenhouse with ferns and roses."
SHOP = "Till and price tags, a window display for visitors, deliveries and pruning."
class Apply(ApiCase):
    begin,send,finish,about,decide,undo = (getattr(shared.Kept,n) for n in ("begin","send","finish","about","decide","undo"))
    def hold(self,**records): self.send(records); self.finish()
    def rules(self,**rating): s = own(); s["rating"].update(rating); self.ok("owner","job-search/settings",revision=0,settings=json.dumps(s))
    def page(self,n): return self.get("owner","job-search/apply/postings/"+id(n))
    def save(self,revision=0,note="Hello {title}",code=200,**more):
        r = self.post("owner","job-search/apply/answers",revision=revision,answers=json.dumps(dict(dict(answers=[dict(question="When?",answer="In two weeks")],note=note),**more))); self.assertEqual(code,r.status_code,r.text); return r.json()
    def test_the_closest_resume(self):
        """APPLY-1. The plants resume shares the seedlings, the shop one the till."""
        self.rules(); self.hold(postings=[one(1,description=PLANTS),one(2,description=SHOP),one(3,title="Zebra",description="Zebra."),one(4,description=None)])
        a,b = self.page(1)["resumes"],self.page(2)["resumes"]; self.assertEqual(("plants","shop"),(a[0]["name"],b[0]["name"])); self.assertEqual(3,len(a)); self.assertTrue(a[0]["near"]); self.assertFalse(a[-1]["near"])
        self.assertEqual(["seedlings","compost","pruning"],a[0]["has"][:3]); self.assertIn(dict(skill="pruning",on="plants"),b[0]["elsewhere"]); self.assertNotIn("deliveries",[e["skill"] for e in b[0]["elsewhere"]])
        self.assertEqual(([],[]),(self.page(3)["resumes"],self.page(4)["resumes"]),"Nothing in common is no choice")
        self.assertNotIn("labelled",json.dumps(self.page(1)["resumes"]),"The words of a resume stay in the settings")
    def test_about_as_close(self):
        r = own()["rating"]["resumes"]; self.rules(resumes=dict(plants=r["plants"],grounds=dict(r["plants"],extra=1),shop={})); self.hold(postings=[one(1,description=PLANTS)])
        self.assertEqual([("plants",True),("grounds",True)],[(x["name"],x["near"]) for x in self.page(1)["resumes"]])
    def test_nothing_to_compare(self):
        self.hold(postings=[one(1,description=PLANTS)]); self.assertEqual([],self.page(1)["resumes"]); self.rules(resumes={}); self.assertEqual([],self.page(1)["resumes"])
        self.decide(1,status="applied",resume_variant="Mine 2"); self.assertEqual(["Mine 2"],self.page(1)["used"]); self.get("owner","job-search/apply/postings/nothing",404)
    def test_answers(self):
        """APPLY-2 and 6."""
        d = self.get("owner","job-search/apply/answers"); self.assertEqual((0,4,[""]*4),(d["revision"],len(d["answers"]),[a["answer"] for a in d["answers"]])); self.assertIn("{title}",d["note"])
        self.save(); d = self.get("owner","job-search/apply/answers"); self.assertEqual(dict(revision=1,answers=[dict(question="When?",answer="In two weeks",share=False)],note="Hello {title}"),d)
        self.assertIn("elsewhere",self.save(revision=0,code=409)["detail"]); q = dict(question="q",answer="a")
        for words,change in (("question is empty",dict(answers=[q,dict(question=" ",answer="x")])),("Answer 2",dict(answers=[q,dict(question="q",answer="x"*4001)])),("40",dict(answers=[q]*41)),("password",dict(answers=[dict(question="q",answer="password: hunter22x")])),("password",dict(answers=[dict(question="What is your portal password?",answer="hunter22x")])),("password",dict(note="api_key=abcdef123456")),("Nothing",dict(other=1))): self.assertIn(words,self.save(revision=1,code=422,**change)["detail"])
        self.assertEqual(d,self.get("owner","job-search/apply/answers")); self.save(revision=1,answers=[]); self.assertEqual([],self.get("owner","job-search/apply/answers")["answers"],"An empty list stays empty")
    def test_the_posting_as_it_read(self):
        """APPLY-3 and 4."""
        self.hold(postings=many(1,2,description="As it read")); self.assertIsNone(self.page(1)["copy"]); self.decide(1,status="shortlisted"); self.assertIsNone(self.page(1)["copy"])
        self.decide(1,status="applied",resume_variant="plants",next_action="Follow up",next_action_at="2027-01-04"); d = self.page(1); self.assertEqual(("As it read","Garden 1","plants",d["decision"]["applied_at"]),(d["copy"]["text"],d["copy"]["company"],d["decision"]["resume_variant"],d["copy"]["at"]))
        self.send(dict(postings=many(1,2,description="Changed",title="Other")),name="b"); self.finish(name="b",update=True); d = self.page(1); self.assertEqual(("Other","As it read"),(d["title"],d["copy"]["text"]))
        self.decide(1,status="interview"); self.assertEqual("As it read",self.page(1)["copy"]["text"],"A later stage keeps it"); self.undo(1); self.undo(1); d = self.page(1); self.assertEqual((None,"shortlisted",None),(d["copy"],d["decision"]["status"],d["decision"]["resume_variant"]))
        self.clock += 60; self.decide(1,status="applied"); self.assertEqual("Changed",self.page(1)["copy"]["text"])
    def test_on_a_repeat(self):
        self.hold(postings=[one(1,description="First"),one(2,description="Second",duplicate_of=id(1))]); self.decide(1,status="applied"); self.assertEqual("First",self.page(1)["copy"]["text"])
    def test_the_posting_on_the_page(self):
        """APPLY-4. The decision can stand on another copy than the one that is shown. The shown one is kept."""
        self.hold(postings=[one(1,description="OLD"),one(2,description="NEW",title="New title")]); self.decide(1,status="shortlisted")
        self.send(dict(postings=[one(1,description="OLD",duplicate_of=id(2)),one(2,description="NEW",title="New title")]),name="b"); self.finish(name="b",update=True)
        self.assertEqual(id(1),self.about(2)["on"]); self.decide(2,status="applied"); d = self.page(2); self.assertEqual(("NEW","New title"),(d["copy"]["text"],d["copy"]["title"]))
    def test_a_skill_kept_with_none(self):
        """A count of 0 says that the resume has it, though its words alone would not show it."""
        r = own()["rating"]["resumes"]; self.rules(resumes=dict(plants={**r["plants"],"price tags":0},shop={**r["shop"],"greenhouse":2})); self.hold(postings=[one(1,description=PLANTS+" Price tags.")])
        a = self.page(1)["resumes"][0]; self.assertEqual("plants",a["name"]); self.assertIn("price tags",a["has"]); self.assertEqual([],a["elsewhere"])
    def test_from_before(self):
        self.hold(postings=many(1),decisions=[shared.decided(1,status="applied")]); d = self.page(1); self.assertTrue(d["decision"]["applied_at"]); self.assertIsNone(d["copy"],"The older app kept none")
    def test_follow_up(self):
        """APPLY-5. The page saves it as one ordinary change."""
        self.hold(postings=many(1)); self.decide(1,status="applied"); at = self.page(1)["decision"]["applied_at"]; self.clock += 86400*7; day = self.moment_day(); self.decide(1,status="applied",note="Sent a follow-up",day=day,next_action="Follow up",next_action_at="2027-01-11")
        d = self.page(1)["decision"]; self.assertEqual((at,"2027-01-11"),(d["applied_at"],d["next_action_at"])); self.assertIn("Sent a follow-up",d["notes"]); self.assertTrue(self.page(1)["copy"],"The copy is still the first")
    def moment_day(self):
        from datetime import datetime, timezone
        return datetime.fromtimestamp(self.clock,timezone.utc).strftime("%Y-%m-%d")
    def test_private(self):
        """APPLY-6 and 7."""
        body = dict(revision=0,answers=json.dumps(dict(answers=[dict(question="Zebra?",answer="Giraffe")],note="Lion"))); a,b = (self.post("owner","job-search/apply/answers",rid="same",**body).json() for _ in range(2)); self.assertEqual((a,1),(b,self.get("owner","job-search/apply/answers")["revision"]))
        self.hold(postings=many(1,description="Okapi")); self.decide(1,status="applied"); said = json.dumps(self.sql("SELECT * FROM request_log"))+json.dumps(self.sql("SELECT * FROM events")); self.assertFalse([w for w in ("Zebra","Giraffe","Lion","Okapi") if w in said])
        self.assertEqual({"/v1/job-search/apply/answers","/v1/job-search/apply/postings/{id}"},{r.path for r in job_apply.router.routes},"Try a new route here too")
        for who,scopes in dict(helper=("read","task","memory","home","report"),maker=("worker",)).items():
            self.scoped(who,*scopes); self.get(who,"job-search/apply/answers",403); self.get(who,"job-search/apply/postings/"+id(1),403); self.refused(403,who,"job-search/apply/answers",revision=1,answers="{}")
        for path in ("answers","postings/"+id(1)): self.assertEqual(401,self.http.get("/v1/job-search/apply/"+path).status_code)

if __name__=="__main__": unittest.main()
