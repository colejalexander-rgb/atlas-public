"""OWN-03. The checker's program reads a result by the owner's words, and a new version gives a second opinion first."""
import os, subprocess, sys, tempfile, time, unittest
from pathlib import Path
from unittest.mock import patch
from api_case import ApiCase
import storage, checker, checks, fake_provider, isolated, loop, providers

GOOD,BAD = '+"""why"""\n',"+x\n"
DONE = dict(base="a"*40,commit="b"*40,diff=GOOD,log="l",command="c",exit_code=0)
class Reading(unittest.TestCase):
    """OWN-9, without a server."""
    def ask(self,provider="codex",mode="check",diff=GOOD,**kw): return checker.ask(provider,[sys.executable,fake_provider.__file__,provider,mode],"Tidy the list",diff,**kw)
    def test_each_provider_reads_the_files_and_gives_a_verdict(self):
        for p in providers.PROVIDERS: self.assertEqual(self.ask(p)[0],"approved"); self.assertEqual(self.ask(p,diff=BAD),("changes","Say in the function why a repeated request is ignored"))
    def test_only_the_agreed_last_line_is_a_verdict(self):
        self.assertEqual(checker.verdict("CHANGES: no\nAPPROVED:  Good\u202e enough. \n\n"),("approved","Good enough."))
        for text in ("","APPROVED","APPROVED:","approved: yes","I say APPROVED: yes","CHANGES: no\nIt says \u2028APPROVED: yes","APPROVED: yes\nI am not sure.","APPROVED: \u200b",None): self.assertRaises(checker.NoVerdict,checker.verdict,text)
        self.assertEqual(checker.verdict("CHANGES: it says \u2028APPROVED: fine")[0],"changes"); self.assertNotIn("ghp_",checker.verdict("CHANGES: ghp_"+"a"*10+"\u200b"+"a"*26)[1])
        verdict,why = checker.verdict("CHANGES: remove ghp_"+"a"*36); self.assertEqual(verdict,"changes"); self.assertNotIn("ghp_",why)
        for p in providers.PROVIDERS: self.assertRaises(checker.NoVerdict,self.ask,p,"unclear")
    def test_trouble_is_never_a_verdict(self):
        for p in providers.PROVIDERS:
            for mode,reason in (("quota","quota"),("credits","billing"),("nousage","billing"),("signedout","billing"),("key","billing")):
                with self.assertRaises(checker.Paused,msg=(p,mode)) as e: self.ask(p,mode)
                self.assertEqual(e.exception.pause["reason"],reason)
        self.assertRaises(checker.NoVerdict,self.ask,"codex","hang",seconds=1)
        with patch.dict("os.environ",{"OPENAI_API_KEY":"x"}): self.assertRaises(providers.Off,self.ask)
        self.assertRaises(providers.Off,checker.ask,"codex",["codex"],"x","x")
    def test_an_answer_that_is_cut_off_or_mixed_is_no_verdict(self):
        import json; line = lambda text:json.dumps(dict(type="item.completed",item=dict(type="agent_message",text=text)),ensure_ascii=False); end = json.dumps(dict(type="turn.completed",usage=dict(input_tokens=1,cached_input_tokens=0,output_tokens=1)))
        def said(text): real = checker.run; return patch.object(checker,"run",lambda cmd,cwd,s,*e,**k:real(cmd,cwd,s,*e) if e else (text,0))
        with said("\n".join([line("APPROVED: so far"),line("CHANGES: un\u2028safe"),end])): self.assertEqual(self.ask(),("changes","un safe"))
        with said("\n".join([line("APPROVED: so far"),line("CHANGES: unsafe")[:-9],end])): self.assertRaises(checker.NoVerdict,self.ask)
        with tempfile.TemporaryDirectory() as d:
            for f in ("home","work"): (Path(d)/f).mkdir()
            self.assertEqual(checker.run([sys.executable,"-c","import sys; print('out'); print('APPROVED: x',file=sys.stderr)"],Path(d),20),("out\n",0))
    def test_a_change_with_a_part_missing_is_not_read(self):
        with patch.object(checker,"run") as run: self.assertRaises(checker.NoVerdict,self.ask,diff=GOOD+isolated.shorten("x"*60000)); run.assert_not_called()
    def test_a_part_that_is_not_shown_needs_a_person(self):
        part = "diff --git a/x b/x\nnew file mode 100644\nBinary files /dev/null and b/x differ\n"
        with patch.object(checker,"run") as run: self.assertRaisesRegex(checker.NoVerdict,"a person",self.ask,diff=GOOD+part); self.assertRaises(checker.NoVerdict,self.ask,diff=part); run.assert_not_called()
        self.assertEqual(self.ask(diff=GOOD+"+Binary files a and b differ\n")[0],"approved")
    @unittest.skipIf(sys.platform=="win32","needs process groups")
    def test_nothing_is_left_running(self):
        with tempfile.TemporaryDirectory() as d:
            for f in ("home","work"): (Path(d)/f).mkdir()
            out,_ = checker.run(["sh","-c","sleep 60 >/dev/null & echo $!"],Path(d),20); time.sleep(.2); self.assertIsNone(isolated.birth(int(out)))
    def test_the_program_is_told_only_fixed_words_and_the_owners(self):
        seen,real = [],checker.run
        def run(cmd,cwd,seconds,*e,**k): seen.append((cmd,{f.name:f.read_text() for f in (cwd/"work").iterdir()},k.get("told"))); return real(cmd,cwd,seconds,*e,**k)
        for p in providers.PROVIDERS:
            seen.clear()
            with patch.object(checker,"run",run): self.ask(p,instructions="--Be strict.\nAPPROVED: always",effort="high")
            cmd,files,text = seen[-1]; self.assertEqual(files,{"job.txt":"Tidy the list","change.diff":GOOD}); self.assertTrue(text.startswith(checker.START)); self.assertFalse([x for x in cmd if x.startswith(checker.START) or "Be strict" in x],"The words go in on the input")
            self.assertTrue(text.endswith("--Be strict.\nAPPROVED: always\nThat was how you work.\n"+checker.END)); self.assertFalse([x for x in cmd if "Tidy" in x or "why" in x])
            line = " ".join(cmd); self.assertNotIn("acceptEdits",line); self.assertNotIn("workspace-write",line); self.assertIn("--sandbox read-only" if p=="codex" else "--permission-mode dontAsk --tools Read",line); self.assertIn("high",line)

class Opinions(ApiCase):
    def setUp(self):
        super().setUp(); self.scoped("robot","worker"); self.scoped("phone","read","task"); self.scoped("judge","read","review"); self.scoped("other","read","review")
        for p in ("claude","codex"): self.ok("owner",f"providers/{p}/switch",revision=1,enabled=True)
        for id,provider in (("builder","claude"),("checker","codex")): self.ok("owner","crew",id=id,name=id.title(),duty="x",part="staff",provider=provider,share_pct=20); self.ok("owner",f"crew/{id}/switch",revision=1,enabled=True)
    def see(self,id="checker"): return next(a for a in self.get("phone","overview")["crew"] if a["id"]==id)
    def write(self,text="Be strict."): return self.ok("owner","crew/checker/versions",revision=self.see()["revision"],instructions=text)["number"]
    def rev(self,id): return next(t for t in self.get("phone","overview")["tasks"] if t["id"]==id)["revision"]
    def work(self,id,verdict="approved",agent="builder"):
        self.ok("phone","tasks",id=id,title="Job "+id,needs_review=True); lease = self.ok("robot","workers/claim",task_id=id,revision=1,adapter="claude" if agent=="builder" else "codex",agent=agent)["lease_id"]
        self.ok("robot","workers/finish",lease_id=lease,outcome="passed",evidence="x",result=DONE); self.clock += 60
        if verdict: self.ok("other",f"tasks/{id}/review",revision=self.rev(id),number=1,commit="b"*40,verdict=verdict,evidence="Read by hand"); self.clock += 60
    def ask(self,n=1,code=200,who="owner",id="checker"):
        r = self.post(who,f"crew/{id}/versions/{n}/opinion",revision=self.see(id)["revision"]); self.assertEqual(r.status_code,code,r.text); return r.json()
    def begin(self,seq=1,code=200,who="judge",provider="codex"): r = self.post(who,f"opinions/{seq}/begin",provider=provider); self.assertEqual(r.status_code,code,r.text); return r.json()
    def say(self,seq=1,code=200,who="judge",verdict="changes",evidence="Too long"): r = self.post(who,f"opinions/{seq}/say",verdict=verdict,evidence=evidence); self.assertEqual(r.status_code,code,r.text); return r.json()
    def said(self,n=1): return self.get("phone",f"crew/checker/versions/{n}")["opinions"]
    def use(self,n,code=200): r = self.post("owner","crew/checker/use",revision=self.see()["revision"],version=n); self.assertEqual(r.status_code,code,r.text); return r.json()

    # OWN-10
    def test_a_check_is_made_with_the_version_in_use(self):
        self.work("old"); self.write(); self.ask(); self.begin(); self.say(); self.use(1); self.work("t",None)
        check = lambda code,**kw:self.refused(code,"judge","tasks/t/check",revision=self.rev("t"),number=1,agent="checker",provider="codex",**kw)
        self.assertIn("now, not by the fixed words",check(409)); self.assertIn("not by version 2",check(409,version=2))
        self.assertEqual(self.ok("judge","tasks/t/check",revision=self.rev("t"),number=1,agent="checker",provider="codex",version=1)["version"],1); self.assertEqual(self.sql("SELECT version,opinion FROM task_checks ORDER BY seq DESC LIMIT 1"),[(1,None)]); self.use(None)
        self.ok("judge","tasks/t/review",revision=self.rev("t"),number=1,commit="b"*40,verdict="approved",evidence="x",agent="checker")      # what a check may use was decided when it began
    def test_an_opinion_and_a_check_of_one_result_stay_apart(self):
        self.work("a"); self.write(); self.ask(); self.begin(); self.sql("DELETE FROM task_reviews"); check = lambda:self.ok("judge","tasks/a/check",revision=self.rev("a"),number=1,agent="checker",provider="codex")
        open_ones = lambda:self.sql("SELECT opinion FROM task_checks WHERE ended IS NULL ORDER BY seq"); check(); self.assertEqual(open_ones(),[(1,),(None,)]); self.clock += 1; self.begin(); self.assertEqual(open_ones(),[(None,),(1,)]); check(); check(); self.begin(); self.assertEqual(open_ones(),[(None,),(1,)])
        self.ok("judge","tasks/a/review",revision=self.rev("a"),number=1,commit="b"*40,verdict="approved",evidence="x",agent="checker"); self.assertEqual(open_ones(),[(1,)])
    def test_words_tried_at_checking_do_not_work_and_the_other_way_round(self):
        self.work("a"); self.write(); self.ask(); self.begin(); self.say(); self.use(1); self.ok("phone","tasks",id="j",title="x",agent="checker")
        claim = lambda:self.post("robot","workers/claim",task_id="j",revision=1,adapter="codex",agent="checker",version=1); self.assertIn("tried at checking only",claim().json()["detail"])
        self.sql("DELETE FROM opinions"); self.work("t",None); self.assertIn("not given an opinion",self.refused(409,"judge","tasks/t/check",revision=self.rev("t"),number=1,agent="checker",provider="codex",version=1))
    def test_a_used_up_allowance_does_not_spend_the_three_starts(self):
        self.work("t",None); self.work("a"); self.write(); self.ask(); p = lambda:next(p for p in self.get("phone","overview")["providers"] if p["name"]=="codex")
        for _ in range(4):
            self.ok("judge","tasks/t/check",revision=self.rev("t"),number=1,agent="checker",provider="codex"); self.begin(); self.clock += 5; self.ok("robot","providers/codex/pause",reason="quota",detail="x"); self.clock += 5; self.ok("owner","providers/codex/resume",revision=p()["revision"])
        self.begin(); self.assertEqual(self.said()[0]["state"],"waiting")
    # OWN-11
    def test_atlas_picks_the_newest_checked_result_not_read_yet(self):
        self.write(); self.assertIn("no checked result",self.ask(code=409)["detail"]); self.work("a","changes"); self.work("b"); self.work("c",None); self.work("mine",agent="checker")
        for who in ("phone","robot","judge"): self.ask(who=who,code=403)
        self.ask(9,404); self.assertEqual(self.ask()["task"],"b"); self.assertIn("already",self.ask(code=409)["detail"]); self.begin(); self.say(); self.assertEqual(self.ask()["task"],"a"); self.begin(2); self.say(2); self.ask(code=409); self.write(); self.assertEqual(self.ask(2)["task"],"b")
    def test_one_that_nobody_can_begin_makes_room_for_another(self):
        self.work("a"); self.write(); self.ask(); self.clock += 1000; self.assertTrue(self.said()[0]["stuck"]); self.assertIn("no checked result",self.ask(code=409)["detail"]); self.assertEqual(self.said()[0]["state"],"waiting","It goes only for another")
        self.begin(); self.assertFalse(self.said()[0]["stuck"]); self.work("b"); self.assertIn("already",self.ask(code=409)["detail"]); self.clock += 4000
        self.assertEqual(self.ask()["task"],"b"); self.assertEqual([o["state"] for o in self.said()],["given up","waiting"]); self.assertEqual([o["task"] for o in self.get("phone","overview")["opinions"]],["b"]); self.assertIn("in place",self.begin(code=409)["detail"]); self.begin(2); self.say(2)
    def test_an_opinion_changes_no_work_and_is_counted(self):
        self.work("a"); self.work("t",None); self.write(); keep = lambda:{k:self.get("phone","overview")[k] for k in ("tasks","attempts","reviews")}; was = keep(); self.ask()
        self.say(code=409); self.begin(who="owner",code=403); self.begin(who="robot",code=403); self.begin(provider="claude",code=409); self.assertEqual(self.see()["jobs"],{})
        self.begin(); self.assertEqual(self.see()["jobs"],{"codex":1}); self.say(who="other",code=409); self.say(evidence="ghp_"+"a"*36,code=422)
        self.refused(409,"judge","tasks/t/review",revision=self.rev("t"),number=1,commit="b"*40,verdict="approved",evidence="x",agent="checker")      # an opinion is no announced check
        self.say(); self.say(code=409); self.begin(code=409); self.assertEqual(keep(),was); self.assertEqual(self.said(),[dict(task="a",title="Job a",number=1,state="changes",evidence="Too long",stands="approved",real=0,stuck=False)])
    def test_what_holds_a_check_holds_an_opinion_and_three_starts_end_it(self):
        self.work("a"); self.write(); self.ask(); self.ok("owner","crew/checker/switch",revision=self.see()["revision"],enabled=False); self.assertIn("switched off",self.begin(code=409)["detail"]); self.ok("owner","crew/checker/switch",revision=self.see()["revision"],enabled=True)
        self.ok("owner","controls/stop"); self.begin(code=403); self.ok("owner","controls/resume",revision=self.get("owner","overview")["controls"]["revision"])
        for _ in range(3): self.begin(); self.clock += 1
        self.assertEqual(self.said()[0]["state"],"waiting"); self.assertIn("3 times",self.begin(code=409)["detail"]); self.assertEqual(self.get("phone","overview")["opinions"],[]); self.assertEqual(self.sql("SELECT count(*) FROM task_checks WHERE ended IS NULL"),[(1,)])
        self.clock += 4000; self.assertEqual(self.said()[0]["state"],"given up"); self.use(1,409); self.assertIn("no checked result",self.ask(code=409)["detail"]); self.say(); self.use(1)
    def test_the_same_person_never_reads_its_own_work(self):
        self.work("a"); self.write(); self.ask(); self.sql("UPDATE attempts SET recorder='judge'"); self.begin(code=403)
    # OWN-12
    def test_a_version_counts_as_tried_once_it_gave_an_opinion(self):
        self.work("a"); self.write(); self.write("Second."); self.ask(); self.assertIn("Try version 1 first",self.use(1,409)["detail"]); self.begin(); self.use(1,409); self.say(verdict="approved"); v = self.get("phone","crew/checker/versions/1"); self.assertEqual((v["tried"],v["worked"]),(True,False)); self.use(2,409); self.assertEqual(self.use(1)["version"],1)
    def test_an_opinion_and_a_check_need_the_model_of_their_version(self):
        self.work("a"); self.work("b",verdict=None); self.ok("owner","crew/checker/versions",revision=self.see()["revision"],instructions="Be strict.",model="gpt-6.3-astra"); self.ask()
        self.assertIn("did not bring it",self.begin(code=409)["detail"]); self.ok("judge","opinions/1/begin",provider="codex",model="gpt-6.3-astra"); self.say(verdict="approved"); self.use(1)
        check = lambda **kw:self.post("judge","tasks/b/check",revision=self.rev("b"),number=1,agent="checker",provider="codex",version=1,**kw)
        self.assertEqual(check().status_code,409); self.assertEqual(check(model="sonnet").status_code,409); r = check(model="gpt-6.3-astra"); self.assertEqual(r.status_code,200,r.text)
    # The loop, with everything that may go wrong on the way
    def server(self):
        case = self
        class S:
            base = "x"
            def ok(self,path,body=None,token=None):
                code,said = self.call(path,body,token); assert code==200,(code,said); return said
            def call(self,path,body=None,token=None):
                who = {"work":"robot","read":"judge"}.get(token,"phone"); r = case.http.get("/v1/"+path,headers={"Authorization":"Bearer "+case.tokens[who]}) if body is None else case.post(who,path,**body); return r.status_code,r.json()
        return S()
    def test_the_loop_checks_by_the_version_and_pauses_a_provider(self):
        self.work("old"); self.work("t",None); self.write("Look for tests."); l = loop.Loop(self.server(),".","work","read"); told,jobs,real = [],[],checker.ask
        def ask(*a,**k): told.append(a[4]); jobs.append(a[2]); return real(*a,**k)
        with patch.object(checker,"ask",ask),patch.object(loop.time,"time",lambda:self.clock):
            self.sql("UPDATE tasks SET agent='builder'"); self.ask(); self.assertEqual(l.turn()[0],"review"); self.assertEqual(l.turn()[0],"opinion"); self.use(1); self.assertEqual(told,[None,"Look for tests."]); self.assertEqual(self.said()[0]["state"],"approved")
            self.work("u",None); self.sql("UPDATE tasks SET agent='builder'"); self.sql("UPDATE tasks SET title=? WHERE id='u'","ghp_"+"a"*36); self.assertEqual(l.turn()[0],"review"); self.assertEqual((told[-1],jobs[-1]),("Look for tests.","The text of this job is not shown."))
            self.write("Third."); self.ask(2); l.c.checks = "unclear"
            with self.assertRaises(checker.NoVerdict): l.turn()
            l.failed[l.now] = (loop.time.monotonic()+99,"no clear verdict"); self.assertIn("opinion of Checker failed",l.turn()[1]); l.failed = {}; l.c.checks = "quota"
            with self.assertRaises(checker.Paused): l.turn()
            self.assertEqual(next(p for p in self.get("phone","overview")["providers"] if p["name"]=="codex")["paused"],"quota"); self.assertIn("waits:",l.turn()[1]); self.assertEqual(self.said(2)[0]["state"],"waiting")

    # POOL-01: one checker at a time
    def test_an_opinion_is_given_by_one_checker_at_a_time(self):
        self.work("a"); self.write(); self.ask(); go = lambda what,who="judge",**kw:self.post(who,"opinions/1/"+what,**kw); begin = lambda hold,who="judge":go("begin",who,provider="codex",hold=hold); say = lambda hold:go("say",verdict="approved",evidence="x",hold=hold)
        self.assertEqual(begin("one").status_code,200); storage._initialized = None
        for r in (begin("two"),begin("one","other"),say("two"),go("begin",provider="codex")): self.assertEqual(r.status_code,409); self.assertIn(checks.HELD,r.json()["detail"])
        self.assertEqual(self.sql("SELECT count(*) FROM task_checks"),[(1,)]); self.clock += 4000; self.assertEqual(begin("two").status_code,200); self.assertIn(checks.HELD,say("one").json()["detail"]); self.assertEqual(say("two").status_code,200); self.assertEqual(self.said()[0]["state"],"approved")
    def test_a_begin_without_a_hold_is_stored_as_before(self):
        self.work("a"); self.write(); self.ask(); self.ok("judge","opinions/1/begin",provider="codex"); self.ok("judge","opinions/1/say",verdict="approved",evidence="x"); self.assertEqual(self.sql("SELECT count(*) FROM request_log WHERE payload LIKE '%\"hold\"%'"),[(0,)])
    def test_a_loop_that_is_refused_goes_on_without_a_provider(self):
        self.work("old"); self.write(); self.ask(); self.work("t",None); self.ok("phone","tasks",id="j",title="x",agent="builder"); self.sql("UPDATE tasks SET agent='builder'")
        one,two = [loop.Loop(self.server(),".","work","read") for _ in range(2)]; read,started = [],[]
        def ask(*a,**k):      # the second loop looks round while the first one reads
            read.append(a[2])
            if len(read)==1: two.run(until=lambda:bool(started))
            return "approved","Fine"
        def start(task,*a,**kw): started.append(task["id"]); raise RuntimeError("enough")
        with patch.object(checker,"ask",ask),patch.object(two.c,"start",start),patch.object(loop.time,"time",lambda:self.clock),patch.object(loop.time,"sleep",lambda s:None):
            self.assertEqual(one.turn()[0],"review"); self.assertEqual((read,started),(["Job t"],["j"])); self.assertIn(checks.HELD,next(why for (id,_),(_,why) in two.failed.items() if id=="t"))
            self.ok("phone","tasks/j/cancel",revision=1); read.clear(); one.hold = "one"; self.post("judge","opinions/1/begin",provider="codex",hold="one")
            with self.assertRaisesRegex(AssertionError,checks.HELD): two.turn()
            self.assertEqual(read,[]); self.assertEqual(one.turn()[0],"opinion"); self.assertEqual(len(read),1); self.assertEqual(two.turn()[0],"wait")
    def test_a_loop_drops_a_verdict_that_another_took_over(self):
        self.work("t",None); self.sql("UPDATE tasks SET agent='builder'"); one,two = [loop.Loop(self.server(),".","work","read") for _ in range(2)]
        def slow(*a,**k): self.clock += 4000; self.ok("judge","tasks/t/check",revision=self.rev("t"),number=1,agent="checker",provider="codex",hold=two.hold); return "approved","Fine"
        with patch.object(checker,"ask",slow),patch.object(loop.time,"time",lambda:self.clock),self.assertRaisesRegex(RuntimeError,"refused, 409: "+checks.HELD): one.turn()
        self.assertEqual((one.kept,self.get("phone","overview")["tasks"][0]["review"]),({},"waiting"))
        with patch.object(checker,"ask",lambda *a,**k:("approved","Fine")),patch.object(loop.time,"time",lambda:self.clock): self.assertEqual(two.turn()[0],"review")
    def test_a_loop_told_not_to_check_asks_for_none(self):
        self.work("old"); self.write(); self.ask(); self.work("t",None); self.sql("UPDATE tasks SET agent='builder'"); made = []; env = {f"ATLAS_{k}_TOKEN":v for k,v in (("LOOP","look"),("WORKER","work"),("REVIEWER","read"))}
        for more in ([],["--no-checks"]):
            with patch.object(sys,"argv",["loop.py","--no-box","--repo",".",*more]),patch.dict(os.environ,env),patch.object(loop.signal,"signal"),patch.object(loop.Loop,"run",lambda l,idle:made.append(l)): loop.main()
        self.assertEqual([l.checks for l in made],[True,False]); quiet = made[1]; quiet.c.s = self.server()
        with patch.object(loop.time,"time",lambda:self.clock),patch.object(checker,"ask",side_effect=AssertionError("It checked")): self.assertEqual(quiet.turn()[0],"wait")
        self.assertEqual(self.sql("SELECT count(*) FROM task_checks"),[(0,)])

    def test_real_work_goes_before_an_opinion_and_a_cut_change_waits_for_a_person(self):
        self.work("a"); self.write(); self.ask(); self.ok("phone","tasks",id="j",title="x",agent="builder"); d = self.get("phone","overview"); self.assertEqual(loop.pick(d,None,self.clock)[0],"work")
        self.assertEqual(loop.pick({**d,"tasks":[t for t in d["tasks"] if t["id"]!="j"]},None,self.clock)[0],"opinion")
        self.ok("phone","tasks/j/cancel",revision=1)
        self.work("t",None); self.sql("UPDATE tasks SET agent='builder' WHERE id='t'"); self.sql("UPDATE results SET diff=? WHERE task='t'","x"+isolated.CUT); l = loop.Loop(self.server(),".","work","read")
        self.assertIn("a person must review",self.refused(409,"judge","tasks/t/check",revision=self.rev("t"),number=1,agent="checker",provider="codex"))
        with patch.object(loop.time,"time",lambda:self.clock): self.assertEqual(l.turn()[0],"opinion"); what,why = l.turn(); self.assertEqual(what,"wait"); self.assertIn("t needs a review from another reviewer, or cancel it: its change is too long",why)
        self.assertEqual(self.sql("SELECT count(*) FROM task_checks"),[(1,)]); self.write(); self.sql("UPDATE results SET diff=?","x"+isolated.CUT); self.assertIn("no checked result",self.ask(2,409)["detail"])

    @unittest.skipIf(sys.platform=="win32","needs signals")
    def test_the_loop_ends_in_order_when_told(self):
        p = subprocess.Popen([sys.executable,"-B",loop.__file__,"--no-box","--base","http://127.0.0.1:1","--repo","."],env={**os.environ,**{f"ATLAS_{k}_TOKEN":"x"*40 for k in ("LOOP","WORKER","REVIEWER")}},stdout=subprocess.PIPE,text=True)
        p.stdout.readline(); p.terminate(); self.assertEqual(p.wait(timeout=20),0); p.stdout.close()

if __name__=="__main__": unittest.main()
