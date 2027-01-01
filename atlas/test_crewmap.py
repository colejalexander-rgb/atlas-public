"""MAP-01. The conversation between agents is read from what Atlas stored, in order and without guesses."""
import unittest
from api_case import ApiCase

class Map(ApiCase):
    def setUp(self):
        super().setUp(); self.scoped("robot","worker"); self.scoped("phone","read","task"); self.scoped("judge","read","review"); self.scoped("maker","task")
        self.ok("owner","providers/claude/switch",revision=1,enabled=True)
        for id in ("builder","checker","idle"): self.ok("owner","crew",id=id,name=id.title(),duty="x",part="staff",provider="claude")
        for id in ("builder","checker"): self.ok("owner",f"crew/{id}/switch",revision=1,enabled=True)
    def rev(self,id): return next(t for t in self.get("phone","overview")["tasks"] if t["id"]==id)["revision"]
    def work(self,id,outcome="passed",agent="builder",**kw):
        lease = self.ok("robot","workers/claim",task_id=id,revision=self.rev(id),adapter="claude",**({"agent":agent} if agent else {}))["lease_id"]; self.clock += 10
        if outcome=="passed": kw["result"] = dict(base="a"*40,commit="b"*40,diff="d",log="l",command="c",exit_code=0)
        self.ok("robot","workers/finish",lease_id=lease,outcome=outcome,evidence=f"{outcome} it",**kw); self.clock += 10
    def review(self,id,number,verdict,agent="checker"):
        if agent: self.ok("judge",f"tasks/{id}/check",revision=self.rev(id),number=number,agent=agent,provider="claude")
        self.ok("judge",f"tasks/{id}/review",revision=self.rev(id),number=number,commit="b"*40,verdict=verdict,evidence="Read it",**({"agent":agent} if agent else {})); self.clock += 60
    def talk(self,one,other,**kw): return self.get("phone",f"crew/messages?one={one}&other={other}"+"".join(f"&{k}={v}" for k,v in kw.items()))
    def lines(self,one,other): return [(m["sender"],m["receiver"],m["kind"],m["attempt"]) for m in reversed(self.talk(one,other)["messages"])]

    # MAP-1 and MAP-2
    def test_a_whole_job_reads_as_a_conversation(self):
        self.ok("phone","tasks",id="t",title="Fix it",needs_review=True,retry_wait=1); start = self.clock; self.work("t")
        self.assertEqual(self.lines("builder","checker"),[]); self.assertEqual(self.lines("builder","@atlas"),[("@atlas","builder","job",1),("builder","@atlas","result",1)],"Nobody has checked it yet")
        self.refused(404,"judge","tasks/t/review",revision=self.rev("t"),number=1,commit="b"*40,verdict="changes",evidence="x",agent="nobody"); self.review("t",1,"changes")
        self.work("t"); self.review("t",2,"approved"); self.ok("owner","tasks/t/accept",revision=self.rev("t"))
        self.assertEqual(self.lines("builder","checker"),[("builder","checker","result",1),("checker","builder","changes",1),("builder","checker","result",2)])
        self.assertEqual(self.lines("checker","@cole"),[("checker","@cole","approved",2)]); self.assertEqual(self.lines("@cole","builder"),[("@cole","builder","accepted",2)])
        m = self.talk("@atlas","builder")["messages"]; self.assertEqual([(x["text"],x["at_epoch"],x["provider"]) for x in reversed(m)],[("Fix it",start,"claude"),("Fix it (try 2)",start+80,"claude")])
    def test_the_owners_words_on_a_result_are_part_of_it(self):
        self.ok("phone","tasks",id="t",title="Fix it",needs_review=True); self.work("t"); self.review("t",1,"approved"); self.ok("owner","tasks/t/send-back",revision=self.rev("t"),words="Shorter, please"); at = self.clock
        self.clock += 5; self.work("t"); self.review("t",2,"approved"); self.ok("owner","tasks/t/accept",revision=self.rev("t")); self.assertEqual(self.lines("@cole","builder"),[("@cole","builder","changes",1),("@cole","builder","accepted",2)])
        m = self.talk("@cole","builder")["messages"][1]; self.assertEqual((m["text"],m["at_epoch"],m["id"]),("Shorter, please",at,"t/1/changes"))
    def test_runs_that_did_not_pass_say_so(self):
        for id,outcome,kw in (("a","failed",{}),("b","paused",dict(pause=dict(reason="quota",detail="Used up")))): self.ok("phone","tasks",id=id,title="x"); self.work(id,outcome,**kw)
        self.ok("owner","providers/claude/resume",revision=next(p for p in self.get("owner","overview")["providers"] if p["name"]=="claude")["revision"])
        self.ok("phone","tasks",id="c",title="x"); self.ok("robot","workers/claim",task_id="c",revision=1,adapter="claude",agent="builder"); self.assertEqual(self.lines("builder","@atlas")[-1][2],"job","Still running")
        self.clock += 100; self.ok("owner","workers/sweep"); self.assertEqual([k for _,_,k,_ in self.lines("builder","@atlas") if k!="job"],["failed","paused","interrupted"])
    def test_an_unknown_end_is_left_out(self):
        self.ok("phone","tasks",id="t",title="x"); self.work("t","failed"); self.sql("UPDATE attempts SET duration_ms=NULL"); self.assertEqual([k for _,_,k,_ in self.lines("builder","@atlas")],["job"])
    def test_a_review_by_nobody_in_the_crew_is_not_guessed(self):
        self.ok("phone","tasks",id="t",title="x",needs_review=True); self.work("t"); self.review("t",1,"approved",None)
        self.assertEqual(self.lines("builder","checker"),[]); self.assertEqual(self.lines("builder","@reviewer"),[("builder","@reviewer","result",1)])
        self.assertIn("@reviewer",[n["id"] for n in self.get("phone","crew/map")["nodes"]])

    # MAP-3
    def test_the_map(self):
        self.ok("phone","tasks",id="t",title="x",needs_review=True); self.work("t"); self.review("t",1,"approved"); at = self.clock
        self.ok("phone","tasks",id="free",title="x"); self.work("free",agent=None); m = self.get("phone","crew/map")
        self.assertEqual([(n["id"],n["kind"]) for n in m["nodes"]],[("@cole","owner"),("@atlas","atlas"),("builder","agent"),("checker","agent"),("idle","agent")]); self.assertFalse(m["nodes"][-1]["agent"]["enabled"])
        self.assertEqual([(l["between"],l["messages"]) for l in m["links"]],[(["@cole","checker"],1),(["builder","checker"],1),(["@atlas","builder"],1)]); self.assertEqual(m["links"][0]["last_at_epoch"],at-60)

    # MAP-4
    def test_pages_days_and_permission(self):
        for n in range(60): self.ok("phone","tasks",id=f"t{n}",title="x"); self.work(f"t{n}","failed")
        a = self.talk("builder","@atlas"); b = self.talk("builder","@atlas",skip=100); self.assertEqual((a["total"],len(a["messages"]),a["more"],len(b["messages"]),b["more"]),(120,100,True,20,False))
        ids = [m["id"] for m in a["messages"]+b["messages"]]; self.assertEqual((len(set(ids)),ids[0],ids[-1]),(120,"t59/1/failed","t0/1/job"))
        self.clock += 8*86400; self.assertEqual((self.talk("builder","@atlas")["total"],self.talk("builder","@atlas",days=30)["total"],self.get("phone","crew/map")["links"]),(0,120,[]))
        self.get("maker","crew/map",403); self.get("maker","crew/messages?one=builder&other=checker",403)
        for bad,code in (("one=builder&other=nobody",404),("one=builder",422),("one=builder&other=checker&days=0",422),("one=builder&other=checker&days=367",422),("one=builder&other=checker&skip=-1",422)): self.get("phone","crew/messages?"+bad,code)
    def test_a_database_from_before_opens(self):
        self.get("owner","overview"); self.sql("ALTER TABLE task_reviews DROP COLUMN agent"); import storage; storage._initialized = None
        self.ok("phone","tasks",id="t",title="x",needs_review=True); self.work("t"); self.review("t",1,"approved"); self.assertEqual(len(self.lines("checker","@cole")),1)

if __name__=="__main__": unittest.main()
