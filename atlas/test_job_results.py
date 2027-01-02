"""JOB-19: which applications were answered, by what, and what the owner's reasons and the good jobs say. Every record is made up."""
import json, unittest
import app, job_results
import test_job_search as shared
from api_case import ApiCase
from test_job_day import id, many, fit
from test_job_search import blank, one, refusal, T2

at = lambda d,month=12:f"2026-{month:02d}-{d:02d}T20:00:00+00:00"
weeks = lambda *days:"".join(f"&week={d}T06:00:00%2B00:00" for d in days)
PATH = "job-search/results?day=2026-12-28&since=2026-12-28T06:00:00%2B00:00"+weeks("2026-12-22","2026-12-15","2026-12-08","2026-12-01")
def sent(n,status,day,changed=None,month=12,**more): return blank("decisions",**{**dict(id=id(n),status=status,applied_at=at(day,month),updated_at=at(changed or day),resume_variant="plants"),**more})
class Results(ApiCase):
    begin,send,finish,about,decide,undo = (getattr(shared.Kept,n) for n in ("begin","send","finish","about","decide","undo"))
    def hold(self,**records): self.send(records); self.finish()
    def page(self): return self.get("owner",PATH)
    def way(self,key,d=None,cells=4):
        w = next(w for w in (d or self.page())["ways"] if w["key"]==key); return dict(w,lines=[line[:cells] for line in w["lines"]])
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
        path = "job-search/results?day=2027-01-06&since=2027-01-06T06:00:00%2B00:00"+weeks("2026-12-31","2026-12-24","2026-12-17","2026-12-10"); self.assertEqual((4,3),tuple(self.get("owner",path)[k] for k in ("takes","answered"))); self.undo(3); self.assertEqual((None,2),tuple(self.get("owner",path)[k] for k in ("takes","answered")))
    def test_a_claim_needs_enough(self):
        """RESULT-3."""
        b = lambda *a:job_results.best([[n,s,k,0] for n,s,k in a]); self.assertEqual("a",b(("a",10,7),("b",10,1))); self.assertAlmostEqual(1,job_results.chance(["a",10,0,0],20,0))
        self.assertAlmostEqual(252/15504,job_results.chance(["a",10,5,0],20,5),msg="5 answers, all on one of two lines of 10: C(10,5) of C(20,5)"); self.assertIsNone(b(("a",10,5),("b",10,0)),"More than once in a hundred times")
        self.assertIsNone(b(("a",200,100),("b",200,64)),"18 points apart"); self.assertIsNone(b(("a",10,8),("b",7,0))); self.assertIsNone(b(("a",7,7),("b",10,0))); self.assertIsNone(b(("a",20,9))); self.assertIsNone(b(("",10,9),("b",10,0)),"What is not known answers nothing")
    def test_a_new_resume_is_not_judged(self):
        """RESULT-3. Eight sent yesterday do not make the old one a winner."""
        self.hold(postings=many(*range(1,31),first_seen=at(1,10)),decisions=[sent(n,"rejected" if n<9 else "applied",2,20,month=11,resume_variant="old") for n in range(1,13)]+[sent(n,"applied",27,resume_variant="new") for n in range(13,31)])
        w = self.way("resume"); self.assertEqual(([["new",18,0,0],["old",12,8,0]],None),(w["lines"],w["best"])); self.assertEqual(18,self.page()["early"])
    def test_copies_and_corrections(self):
        """RESULT-1, 2 and 4: the first copy says where and when, another "applied" takes a stage back, and catching up takes no time."""
        self.hold(postings=many(1,first_seen=at(20),last_seen=at(27))+many(2,duplicate_of=id(1),source="jobspy-linkedin",first_seen=at(1),last_seen=at(27))+many(3,source="jobspy-glassdoor")+many(4),ratings=[fit(2,family="grounds")],decisions=[sent(1,"applied",15),blank("decisions",id=id(4),status="applied",updated_at=at(27))])
        d = self.page(); self.assertEqual([["Employers’ own sites",1,0,0],["LinkedIn",1,0,0]],self.way("source",d)["lines"]); self.assertEqual([["Later",1,0,0]],self.way("soon",d)["lines"]); self.assertEqual([["",1,0,0],["grounds",1,0,0]],self.way("family",d)["lines"]); self.assertEqual(1,d["early"],"The day of 4 is not known")
        self.decide(3,status="applied"); self.clock += 20; self.decide(3,status="interview"); d = self.page(); self.assertEqual((1,1),(d["answered"],d["interviews"])); self.assertIn(["Other sites",1,1,1],self.way("source",d)["lines"])
        self.decide(3,status="applied"); d = self.page(); self.assertEqual((0,0),(d["answered"],d["interviews"]))
        self.assertIsNone(job_results.waited(dict(events=[dict(status="applied",at="2026-12-28T10:00:00+00:00",sure=True),dict(status="rejected",at="2026-12-28T10:00:20+00:00",sure=True)])))
    def test_reasons(self):
        """RESULT-5. By job, only those that stand, and 90 days."""
        self.hold(postings=many(1,2,3)+many(4,duplicate_of=id(1)),passes=[refusal(1,job_id=id(1),reasons='["pay","location"]'),refusal(2,job_id=id(4),reasons='["pay"]'),refusal(3,job_id=id(2),reasons='["pay","unheard of"]'),refusal(4,job_id=id(3),reasons='["work"]',active=0),refusal(5,job_id=id(3),reasons='["schedule"]',created_at="2026-09-01T10:00:00+00:00"),refusal(6),refusal(7,job_id=id(3),reasons='["closed","other"]')])
        self.assertEqual([["pay",2],["location",1]],self.page()["refused"])
    def test_skills(self):
        """RESULT-6."""
        good = lambda n,*w,**m:fit(n,80,**{**dict(kw_missing=json.dumps(w)),**m})
        self.hold(postings=many(1,2,3,5)+many(4,duplicate_of=id(1))+many(6,first_seen="2026-08-01T10:00:00+00:00"),ratings=[good(1,"Pruning","ferns"),good(2,"pruning"),good(3,"pruning",verdict="apply"),good(4,"ferns"),good(5,"ferns","roses",verdict="skip"),good(6,"ferns")])
        d = self.page(); self.assertEqual(([["pruning",3]],3),([g[:2] for g in d["skills"]],d["compared"]))
        self.assertEqual({id(1),id(2),id(3)},{job[0] for job in d["skills"][0][2]},"The jobs that ask")
    def test_experience_that_comes_back(self):
        """ROLE-7. Other numbers of years are one gap, and a certificate is no experience."""
        gap = lambda n,years:fit(n,80,kw_missing="[]",rule_gaps=json.dumps([f"{years}+ years of grafting","certification: CGK"]))
        self.hold(postings=many(1,2,3),ratings=[gap(1,2),gap(2,3),gap(3,5)]); d = self.page(); self.assertEqual([["experience in grafting",3]],[g[:2] for g in d["skills"]])
    def test_no_and_waiting(self):
        """ROLE-6. A no is apart from what still waits, with the day of the first one sent."""
        self.hold(postings=many(1,2,3,first_seen=at(1)),decisions=[sent(1,"rejected",2,9),sent(2,"applied",6),sent(3,"withdrawn",10,11)])
        self.assertEqual([["plants",3,1,0,1,1,"2026-12-02"]],self.way("resume",cells=7)["lines"])
    def test_yours(self):
        self.ok("owner","job-search/settings",revision=0,settings=json.dumps(shared.own()))
        self.ok("owner","job-search/add",job=json.dumps(dict(url="",title="Fern Keeper",company="Fern Co",location="",mode="",pay="",text="Ferns."))); n = self.sql("SELECT id FROM job_own")[0][0]; self.assertEqual(0,self.page()["sent"]); v = self.get("owner","job-search/apply/postings/"+n)["version"]
        self.ok("owner","job-search/decide",posting=n,version=v,change='{"status":"applied"}'); self.assertEqual([["Jobs you added",1,0,0]],self.way("source")["lines"])
    def test_empty_and_private(self):
        """RESULT-8 and 9."""
        d = self.page(); self.assertEqual((0,[0]*4,[],[]),(d["sent"],d["weeks"],d["refused"],d["skills"])); self.get("owner",PATH.replace("day=2026-12-28","day=2026-12-20"),422); self.get("owner",PATH.rsplit("&",1)[0],422)
        for who,scopes in dict(helper=("read","task","memory","home","report"),maker=("worker",)).items(): self.scoped(who,*scopes); self.get(who,PATH,403)
        self.assertEqual(401,self.http.get("/v1/"+PATH).status_code); self.assertEqual({"/v1/job-search/results"},{r.path for r in job_results.router.routes},"Try a new route here too")

if __name__=="__main__": unittest.main()
