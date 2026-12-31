"""REAL-2 and REAL-3. A loop with a real program goes by the allowance gauge and leaves other providers' agents alone."""
import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from api_case import ApiCase
import core, follow, loop, ways

RESULT = dict(base="a"*40,commit="b"*40,diff="d",log="l",command="c",exit_code=0)
class Bridge:
    """The test's own Atlas as the loop reaches it. It keeps what changes something."""
    who = {"w":"robot","r":"judge"}
    def __init__(self,case): self.case,self.sent = case,[]
    def call(self,path,body=None,token=None,rid=None):
        who = self.who.get(token,"phone")
        if body is None: r = self.case.http.get("/v1/"+path,headers={"Authorization":"Bearer "+self.case.tokens[who]})
        else: self.sent.append(path); r = self.case.post(who,path,**body)
        return r.status_code,r.json()
    def ok(self,path,body=None,token=None):
        code,said = self.call(path,body,token)
        if code!=200: raise AssertionError((code,said.get("detail")))
        return said
class Real(ApiCase):
    def setUp(self):
        super().setUp(); self.scoped("robot","worker"); self.scoped("phone","read","task"); self.scoped("judge","read","review")
        for p in ("claude","codex"): self.ok("owner",f"providers/{p}/switch",revision=1,enabled=True)
        for id,provider in (("builder","claude"),("checker","claude"),("other","codex")): self.ok("owner","crew",id=id,name=id.title(),duty="x",part="staff",provider=provider); self.ok("owner",f"crew/{id}/switch",revision=1,enabled=True)
        self.s = Bridge(self); self.loop = loop.Loop(self.s,".","w","r",way=ways.Ways(("claude",),"gate"),advice=True); self.started = []
        def start(task,mode,provider): self.started.append((task["id"],provider)); return type("P",(),dict(returncode=0,communicate=lambda s:("",None)))()
        for p in (patch.object(self.loop.c,"start",start),patch.object(loop.time,"time",lambda:self.clock)): p.start(); self.addCleanup(p.stop)
    def job(self,id,agent="builder"): self.ok("phone","tasks",id=id,title="x",agent=agent,needs_review=True)
    def done(self,id,agent="builder",provider="claude"): self.job(id,agent); lease = self.ok("robot","workers/claim",task_id=id,revision=1,adapter=provider,agent=agent)["lease_id"]; self.ok("robot","workers/finish",lease_id=lease,outcome="passed",evidence="x",result=RESULT)
    def gauge(self,**more): f = next(f for f in self.get("phone","overview")["fuel"] if f["provider"]=="claude"); self.ok("owner","fuel/claude",**{**dict(revision=f["revision"],enabled=True,keep_early=40,keep_middle=20,keep_last=5),**more})
    def reading(self,left): t = lambda s:datetime.fromtimestamp(self.clock+s,timezone.utc).isoformat(); self.ok("owner","costs/reading",provider="claude",observed_at=t(0),allowance_left_pct=left,resets_at=t(6*86400))
    # REAL-2
    def test_nothing_real_starts_without_the_gauge_a_fresh_reading_and_room(self):
        self.done("read"); self.job("next"); self.s.sent.clear()
        with patch.object(self.loop,"advise") as advise, patch.object(self.loop,"look") as look, patch.object(self.loop,"draft") as draft, patch.object(self.loop,"wish") as wish:
            self.assertEqual(self.loop.turn(),("wait","The allowance gauge for claude is switched off, so nothing real starts"))
            self.gauge(); what,why = self.loop.turn(); self.assertEqual(what,"wait"); self.assertRegex(why,"Nobody has read")
            self.reading(90); self.clock += 2*3600; self.assertEqual(self.loop.turn()[0],"wait","the reading is old"); self.reading(30); what,why = self.loop.turn(); self.assertEqual(what,"wait"); self.assertIn("kept for the owner",why)
            for m in (advise,look,draft,wish): m.assert_not_called()
        self.assertEqual((self.s.sent,self.started),([],[]))
        self.reading(90); self.loop.advice = False
        with patch.object(self.loop.c,"judge",lambda task,a,*x:dict(revision=task["revision"],number=1,commit="b"*40,verdict="approved",evidence="x",agent="checker")): self.assertEqual(self.loop.turn()[0],"review")
        self.assertEqual(self.loop.turn()[0],"work"); self.assertEqual(self.started,[("next","claude")])
        self.assertEqual([(r["real"]) for r in self.get("phone","overview")["reviews"]],[1])
    def test_a_verdict_that_was_paid_for_is_still_handed_in(self):
        self.done("read"); self.gauge(); self.reading(90); self.loop.advice = False
        def judge(task,a,*x): self.clock += 2*3600; return dict(revision=task["revision"],number=1,commit="b"*40,verdict="changes",evidence="x",agent="checker")
        with patch.object(self.loop.c,"judge",judge), patch.object(self.loop,"send",side_effect=RuntimeError("away")): self.assertRaises(RuntimeError,self.loop.turn)
        self.assertEqual(len(self.loop.kept),1); self.loop.kept = {k:(0,*v[1:]) for k,v in self.loop.kept.items()}
        with patch.object(self.loop,"send",lambda key:("review","sent")): self.assertEqual(self.loop.turn(),("review","sent"))
    def test_the_pretend_loop_needs_no_gauge(self): self.job("a"); self.loop.c.ways = ways.Ways(); self.loop.advice = False; self.assertEqual(self.loop.turn()[0],"work")
    # REAL-3
    def test_an_agent_of_another_provider_is_left_alone(self):
        self.gauge(); self.reading(90); self.loop.advice = False; self.job("theirs","other"); self.s.sent.clear(); what,why = self.loop.turn(); self.assertEqual(what,"wait"); self.assertIn("Other works on codex, and this loop runs claude alone",why)
        self.job("ours"); self.assertEqual(self.loop.turn()[0],"work"); self.assertEqual(self.started,[("ours","claude")]); self.ok("phone","tasks/ours/cancel",revision=1,reason="x")
        self.done("read"); self.loop.checker = "other"; what,why = self.loop.turn(); self.assertEqual(what,"wait"); self.assertIn("Other works on codex",why); self.assertEqual(self.s.sent,[]); self.assertEqual(self.sql("SELECT count(*) FROM task_checks")[0][0],0)
    # An update waits for these too (follow.py)
    def test_an_update_waits_for_a_question_and_a_product_owner(self):
        for name in ("_page","_sent"): p = patch.object(follow,name,None); p.start(); self.addCleanup(p.stop)      # another test in this program may have been heard a moment ago
        def busy():
            with core.store(False) as c: return follow.working(c)
        self.assertEqual(busy(),[])
        self.sql(f"INSERT INTO owner_runs(agent,kind,day,began,expires,state,worker,provider,new,stand,mark,about,text) VALUES('x','x','x',0,{self.clock+60},'asking','w','claude','','','','','')"); self.assertEqual(busy(),["agent"]); self.clock += 61; self.assertEqual(busy(),[])
        self.sql(f"INSERT INTO advisor_questions(advisor,asker,cause,files,about,text,asked,state,expires) VALUES('fable','x','x','','','',0,'asking',{self.clock+60})"); self.assertEqual(busy(),["agent"]); self.clock += 61; self.assertEqual(busy(),[])
        self.sql(f"INSERT INTO draft_runs(revision,job,state,at,day,week,expires,provider,model,resume,facts,mark,about,text,asked) VALUES(1,'x','asking',0,'x','x',{self.clock+60},'claude','','','','','','','')"); self.assertEqual(busy(),["agent"])

if __name__=="__main__": unittest.main()
