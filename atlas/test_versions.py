"""OWN-01. An owner writes how an agent works, tries it, puts it in use and can go back."""
import shutil, sys, tempfile, unittest
from unittest.mock import patch
from api_case import ApiCase
import agents, loop

DONE = dict(base="a"*40,commit="b"*40,diff="d",log="l",command="c",exit_code=0)
class Versions(ApiCase):
    def setUp(self):
        super().setUp(); self.scoped("robot","worker"); self.scoped("phone","read","task"); self.scoped("judge","read","review")
        self.ok("owner","providers/claude/switch",revision=1,enabled=True); self.ok("owner","crew",id="writer",name="Writer",duty="x",part="staff",provider="claude"); self.ok("owner","crew/writer/switch",revision=1,enabled=True)
    def see(self,id="writer"): return next(a for a in self.get("phone","overview")["crew"] if a["id"]==id)
    def task(self,id): return next(t for t in self.get("phone","overview")["tasks"] if t["id"]==id)
    def write(self,text="Write short sentences.",**kw): return self.ok("owner","crew/writer/versions",revision=self.see()["revision"],instructions=text,**kw)
    def use(self,n,code=200):
        r = self.post("owner","crew/writer/use",revision=self.see()["revision"],version=n); self.assertEqual(r.status_code,code,r.text); return r.json()
    def claim(self,id,**kw): return self.post("robot","workers/claim",task_id=id,revision=self.task(id)["revision"],adapter="claude",agent="writer",**kw)
    def attempt(self,id,outcome="passed",**kw):
        r = self.claim(id,**kw); self.assertEqual(r.status_code,200,r.text)
        self.ok("robot","workers/finish",lease_id=r.json()["lease_id"],outcome=outcome,evidence="x",**({"result":DONE} if outcome=="passed" else {})); self.clock += 1000
    def verdict(self,id,verdict="approved"):
        n = max(a["number"] for a in self.get("phone","overview")["attempts"] if a["task"]==id); self.ok("judge",f"tasks/{id}/review",revision=self.task(id)["revision"],number=n,commit="b"*40,verdict=verdict,evidence="x"); self.clock += 1000
    def trial(self,id,n,**kw): return self.ok("owner","tasks",id=id,title="Try it",agent="writer",trial=n,**kw)
    def proven(self,id,n): self.trial(id,n); self.attempt(id,version=n); self.verdict(id)

    # OWN-1
    def test_a_version_is_numbered_kept_and_only_the_owners(self):
        a,b = self.write("One.\t\r\nTwo\u202e lines.  \n",effort="low",note="First  go"),self.write("Better.")
        self.assertEqual((a["number"],a["instructions"],a["effort"],a["note"],b["number"],b["effort"]),(1,"One.\nTwo  lines.",'low',"First go",2,"medium"))
        seen = self.get("phone","crew/writer/versions")["versions"]; self.assertEqual([(v["number"],v["tried"],v["in_use"],v["trials"]) for v in seen],[(2,False,False,[]),(1,False,False,[])])
        self.assertEqual(self.get("phone","crew/writer/versions/1")["instructions"],a["instructions"]); self.get("phone","crew/writer/versions/9",404); self.get("phone","crew/nobody/versions",404); self.get("robot","crew/writer/versions",403)
        r = self.see()["revision"]
        for who in ("phone","robot","judge"): self.refused(403,who,"crew/writer/versions",revision=r,instructions="Mine"); self.refused(403,who,"crew/writer/use",revision=r,version=1)
        for text in ("Use ghp_"+"a"*36,"password\0: hunter2-Example9"): self.assertIn("password, token or key",self.refused(422,"owner","crew/writer/versions",revision=r,instructions=text))
        self.refused(422,"owner","crew/writer/versions",revision=r,instructions="ok",note="token: ghp_"+"a"*36); self.refused(422,"owner","crew/writer/versions",revision=r,instructions="\u200b"); self.refused(422,"owner","crew/writer/versions",revision=r,instructions="x"*4001)
        self.refused(409,"owner","crew/writer/versions",revision=r-1,instructions="Late"); self.assertEqual(len(self.get("phone","crew/writer/versions")["versions"]),2)
    # OWN-2
    def test_only_a_trial_that_passed_and_was_approved_counts(self):
        self.write(); self.write("Second."); self.assertIn("Try version 1 first",self.use(1,409)["detail"]); self.use(9,404)
        self.refused(403,"phone","tasks",id="a",title="x",agent="writer",trial=1); self.refused(404,"owner","tasks",id="a",title="x",agent="writer",trial=9); self.refused(404,"owner","tasks",id="a",title="x",trial=1); self.assertEqual(self.get("phone","overview")["tasks"],[])
        t = self.trial("a",1,needs_review=False); self.assertEqual((t["trial"],t["version"],t["needs_review"]),(1,1,True))
        self.attempt("a","failed",version=1); self.use(1,409); self.attempt("a",version=1); self.use(1,409); self.verdict("a","changes"); self.use(1,409)
        self.attempt("a",version=1); self.verdict("a"); self.use(2,409); self.assertEqual(self.use(1)["version"],1); self.assertEqual([(v["number"],v["tried"],v["in_use"]) for v in self.get("phone","crew/writer/versions")["versions"]],[(2,False,False),(1,True,True)])
    def test_another_agents_trial_or_an_ordinary_job_proves_nothing(self):
        self.ok("owner","crew",id="other",name="Other",duty="x",part="staff",provider="claude"); self.write(); self.ok("owner","crew/other/versions",revision=1,instructions="Mine"); self.proven("a",1)
        self.assertIn("Try version 1 first",self.refused(409,"owner","crew/other/use",revision=2,version=1)); self.refused(409,"owner","crew/writer/use",revision=1,version=1); self.use(1)
        self.assertEqual(self.write(note="\u200b")["note"],None); self.sql("UPDATE agent_versions SET number=100 WHERE number=2"); self.assertIn("at most 100",self.refused(409,"owner","crew/writer/versions",revision=self.see()["revision"],instructions="More"))
        self.ok("phone","tasks",id="free",title="x"); self.refused(422,"robot","workers/claim",task_id="free",revision=1,adapter="claude",version=7)
        class S:
            base = "x"
            def ok(s,path): return self.get("phone",path)
        got = agents.Coordinator(S(),".","w","r",["ok"],agent="writer").command(self.task("free"),"ok"); self.assertEqual(got[got.index("--version")+1],"1")
        l = loop.Loop(S(),".","worker-token","review-token",say=lambda t:None); said = iter(["works by version 2 now, not by version 1. Look again","broken"])
        def turn(): l.now = ("free",1); raise RuntimeError(next(said))
        for wait in (loop.AGAIN,loop.SKIP):
            with patch.object(l,"turn",turn),patch.object(loop.time,"monotonic",lambda:50.),patch.object(loop.time,"sleep"): once = iter([False,True]); l.run(until=lambda:next(once))
            self.assertEqual(l.failed[("free",1)][0],50+wait)
    def test_an_agent_that_is_off_or_stopped_tries_nothing(self):
        self.write(); self.trial("a",1); self.ok("owner","crew/writer/switch",revision=self.see()["revision"],enabled=False); self.assertIn("switched off",self.claim("a",version=1).json()["detail"])
    # OWN-3 and OWN-4
    def test_the_next_attempt_follows_the_version_in_use_and_the_way_back(self):
        self.write(); self.write("Second."); self.ok("phone","tasks",id="job",title="x",agent="writer",max_attempts=9); self.attempt("job","failed")
        self.proven("a",1); self.proven("b",2); self.use(1); self.assertEqual(self.task("job")["version"],1); self.assertIn("works by version 1 now, not by the fixed words",self.claim("job").json()["detail"]); self.assertIn("not by version 2",self.claim("job",version=2).json()["detail"]); self.assertEqual(self.task("job")["status"],"failed")
        lease = self.claim("job",version=1).json()["lease_id"]; self.use(2); self.ok("robot","workers/finish",lease_id=lease,outcome="failed",evidence="x"); self.clock += 1000; self.attempt("job","failed",version=2)
        self.use(1); self.attempt("job","failed",version=1); self.use(None); self.assertIsNone(self.see()["version"])
        self.assertTrue(self.see()["enabled"]); self.assertEqual([a["version"] for a in self.get("phone","overview")["attempts"] if a["task"]=="job"],[None,1,2,1]); self.assertEqual(self.get("phone","crew/writer/versions/1")["instructions"],"Write short sentences.")
    # OWN-5
    @unittest.skipIf(sys.platform=="win32" or not shutil.which("git"),"needs git on Linux")
    def test_the_program_gets_the_instructions_in_use(self):
        with tempfile.TemporaryDirectory() as d:
            g = agents.Stage(d); ok = g.s.ok
            try:
                ok("providers/codex/switch",dict(revision=1,enabled=True)); l = loop.Loop(g.s,str(g.repo),g.worker,g.reviewer,["corrected"],"checker")
                for id,provider in (("writer","claude"),("fixer","codex"),("checker","codex")): ok("crew",dict(id=id,name=id,duty="x",part="staff",provider=provider)); ok(f"crew/{id}/switch",dict(revision=1,enabled=True))
                for id in ("writer","fixer"):
                    ok(f"crew/{id}/versions",dict(revision=2,instructions=f"--You are {id}.\nKeep it short.",effort="high")); ok("tasks",dict(id=id+"-try",title="Try it",agent=id,trial=1)); l.turn(); l.turn()
                    ok(f"crew/{id}/use",dict(revision=3,version=1)); ok("tasks",dict(id=id+"-job",title="Tidy",agent=id,needs_review=True)); l.turn()
                    a = next(a for a in ok("overview")["attempts"] if a["task"]==id+"-job"); self.assertEqual((a["version"],a["effort"],a["outcome"]),(1,"high","passed"))
                    self.assertIn(f"How you work, in the owner's words:\\n--You are {id}.\\nKeep it short.\\nThat was how you work. The job: Tidy",ok(f"tasks/{id}-job/attempts/1/result")["log"]); l.turn()
                    for t in ok("overview")["tasks"]:
                        if t["status"]=="review": ok(f"tasks/{t['id']}/accept",dict(revision=t["revision"]))
            finally: g.s.stop()

if __name__=="__main__": unittest.main()
