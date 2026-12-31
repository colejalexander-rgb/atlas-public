"""JOB-19: which applications were answered, by what, and what the owner's reasons and the good jobs say. Every record is made up."""
import json, unittest
import app, job_results
import test_job_search as shared
from api_case import ApiCase
from test_job_day import id, many, fit
from test_job_search import blank, one, refusal, T2

at = lambda d,month=12:f"2026-{month:02d}-{d:02d}T20:00:00+00:00"
PATH = "job-search/results?day=2026-12-28&since=2026-12-28T06:00:00%2B00:00"
def sent(n,status,day,changed=None,month=12,**more): return blank("decisions",**{**dict(id=id(n),status=status,applied_at=at(day,month),updated_at=at(changed or day),resume_variant="plants"),**more})
class Results(ApiCase):
    begin,send,finish,about,decide,undo = (getattr(shared.Kept,n) for n in ("begin","send","finish","about","decide","undo"))
    def hold(self,**records): self.send(records); self.finish()
    def page(self): return self.get("owner",PATH)
    def way(self,key,d=None): return next(w for w in (d or self.page())["ways"] if w["key"]==key)
    def test_by_hand(self):
        """RESULT-1 to 4 and 7."""
        found = lambda d:dict(first_seen=at(d))
        self.hold(postings=many(1,**found(1))+many(2,source="jobspy-linkedin",**found(1))+many(3,source="jobspy-linkedin",**found(18))+many(4,source="himalayas",**found(1))+many(5,first_seen=at(1,11))+many(6)+many(7,duplicate_of=id(1))+many(8),ratings=[fit(1,family="grounds"),fit(2,family="shop")],
            decisions=[sent(1,"rejected",2,9),sent(2,"interview",6,20,resume_variant="shop"),sent(3,"applied",20),sent(4,"applied",3),sent(5,"withdrawn",10,11,month=11,resume_variant=None),blank("decisions",id=id(6),status="shortlisted",updated_at=T2),sent(7,"applied",2),blank("decisions",id=id(8),status="offer",updated_at=at(20))])
        d = self.page(); self.assertEqual((6,3,2,1,True),tuple(d[k] for k in ("sent","answered","interviews","early","few")),"6 was not sent, and 7 is another copy of 1")
        self.assertEqual([["Employers’ own sites",3,2,1],["LinkedIn",2,1,1],["Himalayas",1,0,0]],self.way("source",d)["lines"]); self.assertEqual([["plants",3,1,0],["",2,1,1],["shop",1,1,1]],self.way("resume",d)["lines"])
        self.assertEqual([["First 2 days",3,1,0],["Within a week",1,1,1],["Later",1,0,0]],self.way("soon",d)["lines"],"The day of 8 is not known"); self.assertEqual([["",4,1,1],["grounds",1,1,0],["shop",1,1,1]],self.way("family",d)["lines"])
        self.assertIsNone(d["takes"],"The older app's days of a change are not sure"); self.assertEqual([0,1,0,3],d["weeks"]); self.assertEqual([None]*4,[w["best"] for w in d["ways"]])
    def test_how_long(self):
        """RESULT-4. 2, 4 and 9 days, by presses in Atlas. One that was undone is no answer."""
        self.hold(postings=many(1,2,3,4)); [self.decide(n,status="applied") for n in (1,2,3,4)]
        self.clock += 2*86400; self.decide(1,status="recruiter_screen"); self.clock += 2*86400; self.decide(2,status="rejected"); self.clock += 5*86400; self.decide(3,status="interview")
        path = "job-search/results?day=2027-01-06&since=2027-01-06T06:00:00%2B00:00"; self.assertEqual((4,3),tuple(self.get("owner",path)[k] for k in ("takes","answered"))); self.undo(3); self.assertEqual((None,2),tuple(self.get("owner",path)[k] for k in ("takes","answered")))
    def test_a_claim_needs_enough(self):
        """RESULT-3."""
        b = job_results.best; g = lambda *a:[[n,s,k,0] for n,s,k in a]
        self.assertEqual("a",b(g(("a",10,5),("b",10,3)),20)); self.assertIsNone(b(g(("a",10,5),("b",10,4)),20),"10 points apart"); self.assertIsNone(b(g(("a",10,5),("b",7,0)),17)); self.assertIsNone(b(g(("",10,9),("b",10,1)),20),"What is not known answers nothing"); self.assertIsNone(b(g(("a",7,7),("b",10,1)),17)); self.assertIsNone(b(g(("a",8,8),("b",6,0)),14)); self.assertIsNone(b(g(("a",20,9)),20)); self.assertIsNone(b(g(("a",7,7),("b",10,9),("c",10,1)),27),"The best of all is too few")
    def test_reasons(self):
        """RESULT-5. By job, only those that stand, and 90 days."""
        self.hold(postings=many(1,2,3)+many(4,duplicate_of=id(1)),passes=[refusal(1,job_id=id(1),reasons='["pay","location"]'),refusal(2,job_id=id(4),reasons='["pay"]'),refusal(3,job_id=id(2),reasons='["pay","unheard of"]'),refusal(4,job_id=id(3),reasons='["work"]',active=0),refusal(5,job_id=id(3),reasons='["schedule"]',created_at="2026-09-01T10:00:00+00:00"),refusal(6)])
        self.assertEqual([["pay",2],["location",1]],self.page()["refused"])
    def test_skills(self):
        """RESULT-6."""
        good = lambda n,*w,**m:fit(n,80,**{**dict(kw_missing=json.dumps(w)),**m})
        self.hold(postings=many(1,2,3,5)+many(4,duplicate_of=id(1))+many(6,first_seen="2026-08-01T10:00:00+00:00"),ratings=[good(1,"Pruning","ferns"),good(2,"pruning"),good(3,"pruning",verdict="apply"),good(4,"ferns"),good(5,"ferns","roses",verdict="skip"),good(6,"ferns")])
        d = self.page(); self.assertEqual(([["pruning",3]],3),(d["skills"],d["compared"]))
    def test_yours(self):
        self.ok("owner","job-search/settings",revision=0,settings=json.dumps(shared.own()))
        self.ok("owner","job-search/add",job=json.dumps(dict(url="",title="Fern Keeper",company="Fern Co",location="",mode="",pay="",text="Ferns."))); n = self.sql("SELECT id FROM job_own")[0][0]; self.assertEqual(0,self.page()["sent"]); v = self.get("owner","job-search/apply/postings/"+n)["version"]
        self.ok("owner","job-search/decide",posting=n,version=v,change='{"status":"applied"}'); self.assertEqual([["Jobs you added",1,0,0]],self.way("source")["lines"])
    def test_empty_and_private(self):
        """RESULT-8 and 9."""
        d = self.page(); self.assertEqual((0,[0]*4,[],[]),(d["sent"],d["weeks"],d["refused"],d["skills"])); self.get("owner",PATH.replace("day=2026-12-28","day=2026-12-20"),422)
        for who,scopes in dict(helper=("read","task","memory","home","report"),maker=("worker",)).items(): self.scoped(who,*scopes); self.get(who,PATH,403)
        self.assertEqual(401,self.http.get("/v1/"+PATH).status_code); self.assertEqual({"/v1/job-search/results"},{r.path for r in job_results.router.routes},"Try a new route here too")

if __name__=="__main__": unittest.main()
