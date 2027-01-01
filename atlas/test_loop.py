"""LOOP-01. The loop takes the right job, stops when it should and survives being killed."""
import contextlib, http.client, json, os, shutil, signal, sqlite3, subprocess, sys, tempfile, time, unittest
from pathlib import Path
from unittest.mock import patch
from api_case import ApiCase
import acceptance, agents, agents_home, controls, isolated, loop, projects_here, providers, sample_work, ways

HERE = Path(__file__).parent
class Picking(ApiCase):
    def setUp(self):
        super().setUp(); self.scoped("robot","worker"); self.scoped("phone","read","task"); self.scoped("judge","read","review")
        for p in ("claude","codex"): self.ok("owner",f"providers/{p}/switch",revision=1,enabled=True)
        for id,part,provider in (("builder","staff","claude"),("contest","experiment","claude"),("checker","staff","codex")):
            self.ok("owner","crew",id=id,name=id.title(),duty="x",part=part,provider=provider); self.switch(id,True)
    def switch(self,id,on): self.ok("owner",f"crew/{id}/switch",revision=next(a for a in self.get("owner","overview")["crew"] if a["id"]==id)["revision"],enabled=on)
    def job(self,id,agent="builder",**kw): self.ok("phone","tasks",id=id,title="x",needs_review=True,**({"agent":agent} if agent else {}),**kw)
    def pick(self,change=lambda d:None):
        d = self.get("phone","overview"); change(d); w = self.get("robot","workers/status")
        what,t,a,why = loop.pick(d,w if w["active"] else None,self.clock); return what,t and t["id"],a and a["id"],why
    def claim(self,id,**kw): return self.post("robot","workers/claim",task_id=id,revision=next(t for t in self.get("phone","overview")["tasks"] if t["id"]==id)["revision"],adapter="claude",**kw)
    def finished(self,id,outcome="passed"):
        lease = self.claim(id,agent="builder").json()["lease_id"]
        self.ok("robot","workers/finish",lease_id=lease,outcome=outcome,evidence="x",**({"result":dict(base="a"*40,commit="b"*40,diff="d",log="l",command="c",exit_code=0)} if outcome=="passed" else {}))
    def approve(self,id,number=1):
        t = next(t for t in self.get("phone","overview")["tasks"] if t["id"]==id); self.ok("judge",f"tasks/{id}/review",revision=t["revision"],number=number,commit="b"*40,verdict="approved",evidence="x")

    # LOOP-1
    def test_a_job_is_done_by_its_agent_only(self):
        self.job("a"); self.job("free",None); self.refused(404,"phone","tasks",id="b",title="x",agent="nobody")
        self.assertIn("belongs to the agent builder",self.claim("a").json()["detail"]); self.assertIn("belongs",self.claim("a",agent="contest").json()["detail"])
        self.switch("builder",False); self.assertIn("switched off",self.claim("a",agent="builder").json()["detail"])
        self.assertEqual(self.pick()[:2],("wait",None),"A task without an agent is left alone"); self.assertEqual(self.claim("free").status_code,200)

    # LOOP-2
    def test_the_order(self):
        def spare(d):  # an experiment that may start, whatever the gauge
            for a in d["crew"]: a.update(may_start=True,runs_on="claude")
        self.job("trial","contest",priority=1); self.job("later",priority=8); self.job("normal"); self.job("soon",priority=2); self.job("old",priority=2)
        self.assertEqual(self.pick(spare)[:3],("work","soon","builder")); self.finished("later","failed"); self.clock += 60; self.assertEqual(self.pick(spare)[1],"later","Started jobs go first")
        self.finished("later"); self.assertEqual(self.pick()[:3],("review","later","checker"))
        self.switch("builder",False); self.approve("later",2); self.assertIn("Builder is switched off",self.pick()[3])
        def only(d): next(a for a in d["crew"] if a["id"]=="contest").update(may_start=True,runs_on="claude")
        self.assertEqual(self.pick(only)[1],"trial","An agent that may not start does not hold up the others")
    def test_one_job_at_a_time_and_a_stop(self):
        self.job("a"); self.job("b"); self.claim("a",agent="builder"); self.assertEqual(self.pick()[3],"A job is running")
        self.clock += 60; self.assertEqual(self.pick()[:2],("retry","a"),"Its worker died"); self.assertEqual(self.pick(lambda d:d["controls"].update(stopped=True))[3],"All work is stopped")

    # POOL-01
    def test_loops_beside_each_other(self):
        self.ok("owner","pool",revision=1,slots=3,heavy=2); self.scoped("second","worker")
        for id in "abc": self.job(id,output="docs" if id in "ab" else None)
        self.claim("a",agent="builder"); d = self.get("phone","overview"); own,other = self.get("robot","workers/status"),self.get("second","workers/status")
        self.assertEqual(loop.pick(d,own,self.clock)[3],"A job is running"); self.assertEqual(loop.pick(d,other,self.clock)[1]["id"],"c","b would write where a does")
        self.post("second","workers/claim",task_id="c",revision=1,adapter="claude",agent="builder"); self.assertIn("Every slot",loop.pick(self.get("phone","overview"),None,self.clock)[3])
        self.clock += 60; self.finished("a"); d = self.get("phone","overview"); self.assertEqual(loop.pick(d,None,self.clock)[0],"review")
        self.assertEqual([loop.pick(d,None,self.clock,checks=False)[0],loop.pick(d,None,self.clock,checks=False)[1]["id"]],["work","c"],"Only one loop checks. The others go on, first with the run that died")

    # LOOP-3
    def test_new_jobs_stop_when_three_wait(self):
        for id in "abcde": self.job(id)
        self.finished("d","failed"); self.clock += 60
        for id in "abc": self.assertEqual(self.pick()[1],"d","A started job goes before a new one"); self.finished(id); self.approve(id)
        self.assertEqual(self.pick()[1],"d","A started job may finish"); self.finished("d"); self.approve("d",2)
        what,_,_,why = self.pick(); self.assertEqual(what,"wait"); self.assertIn("4 items wait for you",why)
        for id in "ab": self.ok("owner",f"tasks/{id}/accept",revision=next(t for t in self.get("phone","overview")["tasks"] if t["id"]==id)["revision"])
        self.assertEqual(self.pick()[1],"e")

    # LOOP-4
    def test_without_the_checker_nothing_is_checked_and_work_piles_up_to_three(self):
        for id in "abcd": self.job(id)
        self.switch("checker",False)
        for id in "abc": self.assertEqual(self.pick()[1],id); self.finished(id)
        what,_,_,why = self.pick(); self.assertEqual(what,"wait"); self.assertIn("The checker cannot start: Checker is switched off",why)
        self.switch("checker",True); self.assertEqual(self.pick()[:3],("review","a","checker"))

    def test_the_checker_never_checks_its_own_or_unreadable_work(self):
        self.job("own","checker"); self.assertIn("the checker cannot check itself",self.pick()[3]); self.job("byhand"); self.job("next")
        t = self.ok("robot","workers/claim",task_id="own",revision=1,adapter="codex",agent="checker"); self.ok("robot","workers/finish",lease_id=t["lease_id"],outcome="passed",evidence="x",result=dict(base="a"*40,commit="b"*40,diff="d",log="l",command="c",exit_code=0))
        self.ok("phone","tasks/byhand/attempt",revision=1,provider="claude",outcome="passed",evidence="x",commit="b"*40)
        self.assertEqual(self.pick()[1],"next"); self.switch("builder",False); why = self.pick()[3]; self.assertIn("2 items wait for you",why); self.assertIn("own needs a review from another reviewer, or cancel it",why); self.assertIn("recorded by hand",why)

    # CHECK-4
    def test_a_check_is_announced_before_the_result_is_read_and_a_refusal_lets_the_others_go(self):
        self.job("a"); self.finished("a"); self.job("b"); d = self.get("phone","overview"); asked = []
        class S:
            def ok(self,path,body=None,token=None):
                if path=="overview": return d
                if path=="workers/status": return {"active":False}
                asked.append(path); raise AssertionError((409,"Checker may not start"))
        l = loop.Loop(S(),".","worker-secret","review-secret"); started = []
        def start(task,mode,provider): started.append(task["id"]); raise RuntimeError("enough")
        with patch.object(l.c,"start",start),patch.object(loop.time,"time",lambda:self.clock),patch.object(loop.time,"sleep",lambda s:None): l.run(until=lambda:bool(started))
        self.assertEqual((asked,started),(["tasks/a/check"],["b"]))

    # CHECK-01: a verdict that was worked for is not thrown away
    def test_a_verdict_is_kept_during_a_stop_or_trouble_and_read_once(self):
        self.assertEqual(loop.STOPPED,controls.STOPPED); case,read = self,[]; self.job("a"); self.finished("a")
        class S:
            answer = None
            def ok(self,path,body=None,token=None):
                if body is None: r = case.http.get("/v1/"+path,headers={"Authorization":"Bearer "+case.tokens[{"worker-secret":"robot","review-secret":"judge"}.get(token,"phone")]}); assert r.status_code==200,r.text; return r.json()
                return case.ok("judge",path,**body)
            def call(self,path,body=None,token=None):
                if path=="workers/status": return 200,{}      # whether work is stopped
                if self.answer: a,self.answer = self.answer,None; return a()
                r = case.post("judge",path,**body); return r.status_code,r.json()
        s = S(); l = loop.Loop(s,".","worker-secret","review-secret"); real,at = l.c.judge,[1000.]
        def judge(*a): read.append(1); review = real(*a); case.ok("owner","controls/stop"); return review
        def turn():
            try: return l.turn()
            except Exception as e: return str(e)
        def away(): raise OSError("away")
        with patch.object(l.c,"judge",judge),patch.object(loop.time,"time",lambda:self.clock),patch.object(loop.time,"monotonic",lambda:at[0]):
            self.assertIn("kept for later",turn()); at[0] += 999; self.assertIn(loop.STOPPED,turn()); self.assertEqual(len(l.kept),1)
            self.ok("owner","controls/resume",revision=self.get("owner","overview")["controls"]["revision"]); self.switch("checker",False)      # what a check may use was decided when it began
            s.answer = away; self.assertEqual(turn(),"away"); l.failed[("a",3)] = (at[0]+loop.SKIP,"x"); self.assertEqual(turn()[0],"wait","It tries again without a pause")
            at[0] += loop.SEND; s.answer = lambda:(503,{"detail":"busy"}); self.assertIn("kept for later",turn())
            at[0] += loop.SEND; self.assertEqual(turn()[0],"review"); self.assertEqual((l.kept,len(read)),({},1))
            t, = self.get("phone","overview")["tasks"]; self.assertIn(t["review"],("approved","changes"))
        self.job("b"); self.switch("checker",True)
        # Refused for another reason, it is dropped. Taken with a lost answer, it is not sent twice.
        l.kept = {("b",1):(0,dict(revision=1,number=1,verdict="approved",evidence="x"),"x")}
        with patch.object(loop.time,"monotonic",lambda:at[0]): self.assertIn("refused, 409",turn()); self.assertEqual(l.kept,{})
        self.finished("b"); n = next(t for t in self.get("phone","overview")["tasks"] if t["id"]=="b")["revision"]
        def lost(): case.ok("judge","tasks/b/review",**l.kept[("b",n)][1]); raise OSError("the answer got lost")
        def once(*a): s.answer = lost; return real(*a)
        with patch.object(l.c,"judge",once),patch.object(loop.time,"time",lambda:self.clock),patch.object(loop.time,"monotonic",lambda:at[0]):
            self.assertIn("lost",turn()); at[0] += loop.SEND; self.assertEqual((turn()[0],l.kept),("wait",{}),"It is sent twice")

    # LOOP-2 and LOOP-5
    def test_a_step_that_keeps_failing_lets_the_others_go(self):
        self.job("bad",priority=1); self.job("good"); d = self.get("phone","overview")
        skip = {("bad",1):"Atlas refused"}; self.assertEqual(loop.pick(d,None,self.clock,skip=skip)[1]["id"],"good")
        self.ok("phone","tasks/good/cancel",revision=1); d = self.get("phone","overview"); self.assertIn("bad failed and is tried again later: Atlas refused",loop.pick(d,None,self.clock,skip=skip)[3])
        self.assertEqual(loop.pick(d,None,self.clock,skip={("bad",7):"old"})[1]["id"],"bad","A changed task is tried at once")
    def test_what_a_computer_is_missing_is_shown_however_long_it_is(self):
        self.job("a",project="p",test="unit"); case = self
        class S:
            def call(self,path,body,token): r = case.post("robot",path,**body); return r.status_code,r.json()
        l = loop.Loop(S(),".","worker-secret","review-secret"); why = "The copy of p has no "+"deep/"*50; l.tell(self.get("phone","overview")["tasks"],{"a":why}); m, = self.get("phone","overview")["tasks"][0]["missing"]; self.assertTrue(why.startswith(m["why"]) and len(m["why"])>150,m)
    def test_many_failing_jobs_do_not_starve_a_good_one(self):
        for n in range(15): self.job(f"bad{n}",priority=1)
        self.job("good"); at,tried = [0.0],[]; d = self.get("phone","overview")
        class S:
            def ok(self,path,**kw): return d if path=="overview" else {"active":False}
        l = loop.Loop(S(),".","worker-secret","review-secret")
        def start(task,mode,provider): at[0] += 1; tried.append(task["id"]); raise RuntimeError("no")
        with patch.object(l.c,"start",start),patch.object(loop.time,"time",lambda:self.clock),patch.object(loop.time,"monotonic",lambda:at[0]),patch.object(loop.time,"sleep",lambda s:at.__setitem__(0,at[0]+s)):
            l.run(until=lambda:"good" in tried or len(tried)>40); self.assertEqual(len(tried),16); self.assertLess(at[0],30)
            for id in list(l.failed): l.failed[id] = (0,"no")
            self.job("late",priority=9); d = self.get("phone","overview"); l.run(until=lambda:len(tried)>16); self.assertEqual(tried[-1],"late","One not tried yet goes before those that failed")
    def test_a_run_whose_worker_died_is_no_try_of_the_pretend_ai(self):
        """Until the next claim that run still reads as running, even though its lease is over."""
        self.job("a"); self.claim("a",agent="builder",ttl=1); self.clock += 2; modes = []; case = self
        class S:
            def ok(self,path,**kw): return case.get("robot" if path=="workers/status" else "phone",path)
        l = loop.Loop(S(),".","worker-secret","review-secret")
        def start(task,mode,provider): modes.append(mode); raise RuntimeError("enough")
        with patch.object(l.c,"start",start),patch.object(loop.time,"time",lambda:self.clock),self.assertRaisesRegex(RuntimeError,"enough"): l.turn()
        self.assertEqual("running",self.get("phone","overview")["attempts"][-1]["outcome"]); self.assertEqual(["ok"],modes)
    def test_a_paused_job_still_counts_as_started(self):
        for id in "abcd": self.job(id)
        lease = self.claim("d",agent="builder").json()["lease_id"]; self.ok("robot","workers/finish",lease_id=lease,outcome="paused",evidence="x",pause=dict(reason="quota",detail="Used up"))
        self.ok("owner","providers/claude/resume",revision=next(p for p in self.get("owner","overview")["providers"] if p["name"]=="claude")["revision"]); self.assertEqual(self.pick()[1],"d")

class Running(unittest.TestCase):
    # LOOP-5
    def test_trouble_is_said_and_waited_out(self):
        said,naps = [],[]; l = loop.Loop(None,".","worker-secret","review-secret",say=said.append)
        answers = iter([OSError("Atlas is away"),("wait","Nothing to do"),("wait","Nothing to do"),AssertionError("409"),*[("wait","Nothing to do")]*12,("work","x")])
        def turn():
            a = next(answers)
            if isinstance(a,Exception): raise a
            return a
        with patch.object(l,"turn",turn),patch.object(loop.time,"sleep",naps.append): l.run(until=lambda:said and said[-1]=="work: x")
        self.assertEqual(said,["wait: That did not work: OSError: Atlas is away","wait: Nothing to do","wait: That did not work: AssertionError: 409","wait: Nothing to do","work: x"])
        self.assertEqual((max(naps),len(naps)),(60,16))

    def test_a_failed_step_is_left_alone_for_a_while_and_no_token_is_printed(self):
        class S: token = "loop-secret"
        said = []; l = loop.Loop(S(),".","worker-secret","review-secret",say=said.append)
        def turn(): l.now = ("bad",3); raise http.client.IncompleteRead(b"loop-secret worker-secret review-secret")
        with patch.object(l,"turn",turn),patch.object(loop.time,"sleep"): l.run(until=lambda:bool(said))
        self.assertIn(("bad",3),l.failed); self.assertIn("IncompleteRead",said[0]); self.assertNotIn("secret",said[0]+l.failed[("bad",3)][1])
        l.c.repo = "."
        with patch.dict(os.environ,ATLAS_LOOP_TOKEN="a",ATLAS_REVIEWER_TOKEN="b",ATLAS_OWNER_TOKEN="c"),patch.object(agents.subprocess,"Popen") as p:
            l.c.s.base = "x"; l.c.start(dict(id="t",revision=1,title="x"),"ok"); env = p.call_args.kwargs["env"]
        self.assertEqual([k for k in env if k.endswith("_TOKEN") and k.startswith("ATLAS_")],["ATLAS_WORKER_TOKEN"])
    def test_a_token_with_a_stray_character_is_refused_unprinted(self):
        env = {**os.environ,"ATLAS_LOOP_TOKEN":"se cret","ATLAS_WORKER_TOKEN":"w","ATLAS_REVIEWER_TOKEN":"r"}
        r = subprocess.run([sys.executable,"-B",str(HERE/"loop.py"),"--no-box","--repo","."],env=env,capture_output=True,text=True,timeout=20); self.assertEqual(r.returncode,2); self.assertNotIn("se cret",r.stderr)

    # TEAM-1, TEAM-3, TEAM-4 and TEAM-5
    @unittest.skipIf(sys.platform=="win32" or not shutil.which("git"),"needs git on Linux")
    def test_each_job_goes_to_its_own_project_test_and_model(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); rows = {n:{"from":str(sample_work.make(d/n)),"folder":str(d/"copies"),"tests":{"unit":[sys.executable,"-B","test_followup.py"]},"protect":["test_followup.py"] if n=="one" else ["followup.py"]} for n in ("one","two")}
            (d/"projects.json").write_text(json.dumps(rows)); (d/"atlas").mkdir(); g = agents.Stage(d/"atlas"); asked = []
            try:
                with patch.dict(os.environ,ATLAS_PROJECTS=str(d/"projects.json")):
                    for n in rows: projects_here.refresh(n)
                    g.s.ok("providers/codex/switch",dict(revision=1,enabled=True))
                    for id,provider,model in (("builder","claude","sonnet"),("checker","codex","gpt-6-astra")):
                        g.s.ok("crew",dict(id=id,name=id.title(),duty="x",part="staff",provider=provider)); g.s.ok(f"crew/{id}/switch",dict(revision=1,enabled=True))
                        g.s.ok(f"crew/{id}/versions",dict(revision=2,instructions="Keep it short",effort="low",model=model))
                    with contextlib.closing(sqlite3.connect(d/"atlas"/"atlas.db")) as db, db:      # as if the checker's version had been tried
                        db.execute("INSERT INTO opinions(agent,version,task,number,asked,verdict) VALUES('checker',1,'x',1,1,'approved')"); db.execute("UPDATE crew SET version=1 WHERE id='checker'")
                    def job(id,project,test="unit",**more): g.s.ok("tasks",dict(id=id,title="Do it",agent="builder",trial=1,needs_review=True,project=project,test=test,**more))
                    job("good","one",details="First.\n--Second; $(rm -rf /)"); job("guarded","two",details="Question for an advisor: Which order?"); job("nowhere","three"); job("untested","one","slow")
                    l = loop.Loop(g.s,None,g.worker,g.reviewer,["corrected"]); real = agents.checker.ask
                    def ask(*a,**k): asked.append((a[2],a[-2],sorted(a[-1].files))); return real(*a,**k)
                    with patch.object(agents.checker,"ask",ask):
                        for _ in range(3): l.turn()
                    o = g.s.ok("overview"); seen = {t["id"]:t for t in o["tasks"]}; tries = {a["task"]:a for a in o["attempts"]}
                    self.assertEqual({k:t["status"] for k,t in seen.items()},{"good":"review","guarded":"failed","nowhere":"ready","untested":"ready"}); self.assertEqual(seen["good"]["review"],"approved")
                    self.assertEqual(tries["guarded"]["evidence"],"The worker changed a protected file: followup.py\nQuestion for an advisor: Which order?")
                    self.assertEqual(asked,[("Do it\n\nFirst.\n--Second; $(rm -rf /)","gpt-6-astra",["after/followup.py","after/test_followup.py","before/followup.py","before/test_followup.py","files.txt"])])
                    self.assertEqual([seen["nowhere"]["missing"][0]["why"],seen["untested"]["missing"][0]["why"]],["The project three is not set up on this computer","The project one has no test called slow on this computer"])
                    self.assertEqual(seen["good"]["missing"],[])
                    command = l.c.command(seen["good"],"ok"); self.assertEqual("{}",command[command.index("--proof")+1]); self.assertEqual((command[command.index("--model")+1],command[command.index("--repo")+1]),("sonnet",str(projects_here.find("one","unit")[0].copy)))
                    self.assertIn("More about the job:\nFirst.\n--Second; $(rm -rf /)",command[command.index("--prompt")+1])
                    l.c.agent = "builder"
                    with self.assertRaisesRegex(providers.Off,"which codex does not have"): l.c.command(seen["good"],"ok",provider="codex")
                    rows["three"] = {**rows["one"],"copy":str(projects_here.find("one","unit")[0].copy)}; said = json.loads((d/"projects.json").read_text()); (d/"projects.json").write_text(json.dumps({**said,"three":rows["three"]}))
                    again = loop.Loop(g.s,None,g.worker,g.reviewer,["corrected"]); again.checks = False      # started anew, it takes back what it said before
                    self.assertEqual(again.turn()[0],"work"); t = next(t for t in g.s.ok("overview")["tasks"] if t["id"]=="nowhere"); self.assertEqual((t["missing"],t["status"]),([],"review"))
                    # Another computer without the project says so once and uses up no check of the result.
                    whole = (d/"projects.json").read_text(); (d/"projects.json").write_text(json.dumps({k:v for k,v in said.items() if k!="three"})); other = loop.Loop(g.s,None,g.worker,g.reviewer,["corrected"])
                    for _ in range(4): self.assertRaisesRegex(projects_here.Unknown,"three is not set up",other.turn)
                    with contextlib.closing(sqlite3.connect(d/"atlas"/"atlas.db")) as db: self.assertEqual(db.execute("SELECT count(*) FROM task_checks WHERE task='nowhere'").fetchone()[0],0)
                    (d/"projects.json").write_text(whole); self.assertEqual(l.turn()[0],"review")
            finally: g.s.stop()
    # LOOP-6
    @unittest.skipIf(sys.platform=="win32" or not shutil.which("git"),"needs git on Linux")
    def test_two_agents_finish_after_the_loop_is_killed(self):
        with tempfile.TemporaryDirectory() as d:
            g = agents.Stage(d); p = None
            try:
                look = g.s.ok("identities",dict(name="loop",scopes=["read"]))["token"]; g.s.ok("providers/codex/switch",dict(revision=1,enabled=True))
                for id,provider in (("builder","claude"),("fixer","codex"),("checker","codex")):
                    g.s.ok("crew",dict(id=id,name=id.title(),duty="x",part="staff",provider=provider)); g.s.ok(f"crew/{id}/switch",dict(revision=1,enabled=True))
                for id,agent in (("one","builder"),("two","fixer")): g.s.ok("tasks",dict(id=id,title="x",agent=agent,needs_review=True,retry_wait=1))
                env = {**os.environ,"ATLAS_LOOP_TOKEN":look,"ATLAS_WORKER_TOKEN":g.worker,"ATLAS_REVIEWER_TOKEN":g.reviewer}
                def begin(modes,log): return subprocess.Popen([sys.executable,"-B",str(HERE/"loop.py"),"--no-box","--base",g.s.base,"--repo",str(g.repo),"--pretend",modes,"--ttl","2","--idle",".5"],env=env,stdout=log,stderr=log,start_new_session=True)
                with open(d+"/log","w+") as log:
                    p = begin("hang",log); g.running("one"); os.killpg(p.pid,signal.SIGKILL); p.wait()
                    g.s.stop(); g.s.start(); p = begin("ok,corrected",log)
                    for _ in range(300):
                        tasks = {t["id"]:t for t in g.s.ok("overview")["tasks"]}
                        if all(t["review"]=="approved" for t in tasks.values()): break
                        time.sleep(.2)
                    log.seek(0); text = log.read()
                self.assertEqual({k:t["review"] for k,t in tasks.items()},{"one":"approved","two":"approved"},text)
                o = g.s.ok("overview"); seen = [(a["task"],a["agent"],a["provider"],a["outcome"]) for a in o["attempts"]]
                self.assertEqual(seen,[("one","builder","claude","interrupted"),("one","builder","claude","passed"),("one","builder","claude","passed"),("two","fixer","codex","passed"),("two","fixer","codex","passed")],text)
                self.assertEqual([r["evidence"].startswith("Same provider") for r in o["reviews"]],[False,False,True,True]); self.assertEqual(o["accepted"],0,"Only the owner accepts")
                self.assertEqual({a["id"]:a["jobs"] for a in o["crew"]},{"builder":{"claude":3},"fixer":{"codex":2},"checker":{"codex":4}},"Every check is announced and counted")          # CHECK-4
                self.assertIsNone(p.poll(),text)
                talk = [(m["kind"],m["sender"]) for m in reversed(g.s.ok("crew/messages?one=fixer&other=checker")["messages"])]          # MAP-5
                self.assertEqual(talk,[("result","fixer"),("changes","checker"),("result","fixer")]); self.assertEqual(sorted((m["kind"],m["task"]) for m in g.s.ok("crew/messages?one=checker&other=@cole")["messages"]),[("approved","one"),("approved","two")])
            finally:
                if p and p.poll() is None: os.killpg(p.pid,signal.SIGKILL); p.wait()
                g.s.stop()

    @unittest.skipIf(sys.platform=="win32","Windows ends a program without telling it")
    def test_a_loop_that_is_told_to_end_takes_its_worker_with_it(self):
        with tempfile.TemporaryDirectory() as d:
            it = loop.Loop(object(),".","w","r"); made = []; it.now = None
            code = "import time,pathlib; pathlib.Path(%r).touch(); time.sleep(60)"%(d+"/up")
            def start(*a,**kw): made.append(subprocess.Popen([sys.executable,"-c",code],stdout=subprocess.PIPE,text=True)); return made[0]
            def told(*a):
                while not os.path.exists(d+"/up"): time.sleep(.02)
                raise SystemExit(0)
            with patch.object(it.c,"start",start), patch.object(it.c,"lacks",lambda t:None), patch.object(it.c,"s",type("S",(),dict(ok=lambda *a,**kw:dict(tasks=[],opinions=[],attempts=[],controls=dict(stopped=False),active=None)))()), \
                 patch.object(loop,"pick",lambda *a:("work",dict(id="a",revision=1),dict(id="b",name="B",runs_on="claude",provider="claude"),"")), patch.object(subprocess.Popen,"communicate",told):
                with self.assertRaises(SystemExit): it.turn()
            self.assertIsNotNone(made[0].poll()); made[0].stdout.close()
    # LINE-02, DESIGN-2. The approval, the loop and Git are real. Only the AI is pretend.
    @unittest.skipIf(sys.platform=="win32" or not shutil.which("git"),"needs git on Linux")
    def test_a_design_goes_first_and_the_work_is_built_on_it(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); repo = sample_work.make(d/"one"); (repo/"atlas").mkdir(); (repo/"docs").mkdir(); shutil.copy(HERE/"test_design.py",repo/"atlas"); (repo/"docs"/"keep").write_text("x"); isolated.git(repo,"add","."); isolated.git(repo,"commit","-qm","x"); at = "docs/ai/designs/ticket-1-design.md"
            seen = f"import unittest,followup\nclass T(unittest.TestCase):\n def test(self):\n  self.assertIn('# Pretend design',open('{at}').read()); s = []; followup.add(s,'a'); followup.add(s,'a'); self.assertEqual(s,['a'])\nunittest.main()"
            (d/"projects.json").write_text(json.dumps({"one":{"from":str(repo),"folder":str(d/"copies"),"tests":{"unit":[sys.executable,"-B","-c",seen],"design":agents_home.ATLAS["tests"]["design"]},"protect":["docs","atlas"]}})); (d/"words").write_text("Zebracorp\n"); (d/"atlas").mkdir(); serve = acceptance.serve
            with patch.object(acceptance,"serve",lambda folder,env,port=0:serve(folder,{**env,"ATLAS_PRIVATE_WORDS":str(d/"words")},port)): g = agents.Stage(d/"atlas")
            try:
                with patch.dict(os.environ,ATLAS_PROJECTS=str(d/"projects.json")):
                    projects_here.refresh("one"); copy = projects_here.find("one","unit")[0].copy; g.s.ok("providers/codex/switch",dict(revision=1,enabled=True))
                    for id,provider in (("builder","claude"),("architect","claude"),("checker","codex")): g.s.ok("crew",dict(id=id,name=id.title(),duty="x",part="staff",provider=provider)); g.s.ok(f"crew/{id}/switch",dict(revision=1,enabled=True))
                    with contextlib.closing(sqlite3.connect(d/"atlas"/"atlas.db")) as db, db: db.execute("INSERT INTO tickets(agent,run,revision,body,state,at) VALUES('po',1,1,?,'proposed',1)",(json.dumps(dict(title="Show the age",notice="a",today="b",checks=["c","e"],unchanged="f",size="large")),))
                    g.s.ok("tickets/1/approve",dict(revision=1,agent="builder",project="one",test="unit",architect="architect",design_test="design")); l = loop.Loop(g.s,None,g.worker,g.reviewer,["corrected"]); task = lambda id:next(t for t in g.s.ok("overview")["tasks"] if t["id"]==id)
                    post = lambda id,what,**more:g.s.ok(f"tasks/{id}/{what}",dict(revision=task(id)["revision"],**more)); claim = lambda:g.s.call("workers/claim",dict(task_id="ticket-1",revision=task("ticket-1")["revision"],brief=task("ticket-1")["brief"],adapter="claude",agent="builder"),token=g.worker)
                    self.assertEqual(["work","review"],[l.turn()[0] for _ in range(2)]); o = g.s.ok("overview"); self.assertEqual([("ticket-1-design","architect","passed")],[(a["task"],a["agent"],a["outcome"]) for a in o["attempts"]]); self.assertEqual("approved",task("ticket-1-design")["review"])
                    what,why = l.turn(); self.assertEqual("wait",what); self.assertIn("Waiting for ticket-1-design",why); waits = lambda:self.assertIn("Waiting for ticket-1-design",str(claim())); waits()      # passed and approved is not accepted
                    post("ticket-1-design","accept"); self.assertEqual("work",l.turn()[0]); a = next(a for a in g.s.ok("overview")["attempts"] if a["task"]=="ticket-1"); self.assertEqual(("ticket-1","builder","passed"),(a["task"],a["agent"],a["outcome"]),a)
                    r,plan = g.s.ok("tasks/ticket-1/attempts/1/result"),g.s.ok("tasks/ticket-1-design/attempts/1/result"); self.assertEqual(isolated.git(copy,"show",plan["commit"]+":"+at),isolated.git(copy,"show",r["base"]+":"+at)); self.assertNotIn("Pretend design",r["diff"]); self.assertIn(f"in this folder as {at}",r["log"])
                    self.assertEqual("review",l.turn()[0]); post("ticket-1","accept"); self.assertEqual(["ticket-1-design","ticket-1"],post("ticket-1-design","reopen")["again"]); t = task("ticket-1"); self.assertEqual(("ready",["ticket-1-design"]),(t["status"],t["blocked_by"])); waits()
                    # The second design is sent back with words, and the third is what the work is built on.
                    self.assertEqual(["work","review"],[l.turn()[0] for _ in range(2)]); post("ticket-1-design","send-back",words="Keep the order of the list."); waits(); self.assertEqual("work",l.turn()[0]); self.assertIn("own words:\\nKeep the order of the list.",g.s.ok("tasks/ticket-1-design/attempts/3/result")["log"])
            finally: g.s.stop()


class Reading(ApiCase):
    HARD = ("--dangerously-skip-permissions","$(touch /tmp/x); `id` && rm -rf .","Say \"one\"\nthen two\u202e\x00three","-p","{\"fake\": [\"x\"]}","Räume die Liste auf ✓","Fix the billing limit")
    # READ-1
    def test_the_text_is_one_argument_after_fixed_words(self):
        c = agents.Coordinator(type("S",(),{"base":"http://127.0.0.1:1"})(),".","w","r",["ok"]); plain = c.command(dict(id="a",revision=1,title="Tidy"),"ok"); at = plain.index("--prompt")+1
        for title in self.HARD:
            got = c.command(dict(id="a",revision=1,title=title),"ok"); self.assertEqual((got[:at],got[at+1:]),(plain[:at],plain[at+1:]),"The text changed more than the prompt")
            self.assertTrue(got[at].startswith("Do this one job from Atlas") and got[at].isprintable(),got[at])
            for p in providers.PROVIDERS.values(): self.assertEqual([x for x in p.command(got[at],"medium") if x not in p.command("Do","medium")],[got[at]])
        self.assertTrue(c.command(dict(id="a",revision=1,title=self.HARD[2]),"ok")[at].endswith('The job: Say "one" then two three'))
        for id in ("-h","--fake=x"): self.assertEqual(c.command(dict(id=id,revision=7,title="Tidy"),"ok")[-3:],["--",id,"7"])
        self.refused(422,"owner","tasks",id="-h",title="Tidy")
    def test_an_older_job_with_a_secret_or_no_text_waits_for_the_owner(self):
        self.scoped("robot","worker")
        for id in ("claude",): self.ok("owner",f"providers/{id}/switch",revision=1,enabled=True)
        self.ok("owner","crew",id="builder",name="Builder",duty="x",part="staff",provider="claude"); self.ok("owner","crew/builder/switch",revision=1,enabled=True)
        for id in "abc": self.ok("owner","tasks",id=id,title="Tidy",agent="builder",needs_review=True)
        self.sql("UPDATE tasks SET title=? WHERE id='a'","Use ghp_"+"a"*36); self.sql("UPDATE tasks SET title=? WHERE id='b'","\u200b"); d = self.get("owner","overview")
        self.assertEqual(loop.pick(d,None,self.clock)[1]["id"],"c"); d["tasks"] = d["tasks"][:2]; what,_,_,why = loop.pick(d,None,self.clock)
        self.assertEqual(what,"wait"); self.assertIn("a is not started: its text looks like a password",why); self.assertIn("b is not started: it has no text",why); self.assertNotIn("ghp_",why)
        self.assertIn("password",agents.unreadable(dict(title="password\0: hunter2-Example9")))
        with self.assertRaises(ValueError) as e: agents.prompt(d["tasks"][0])
        self.assertNotIn("ghp_",str(e.exception))
    # READ-2
    def test_text_that_looks_like_a_secret_is_refused(self):
        self.scoped("phone","read","task")
        for who in ("owner","phone"):
            for title in ("password\0: hunter2-Example9","ghp_"+"a"*36,"Sign in with password: hunter2-Example9"): self.assertIn("password, token or key",self.refused(422,who,"tasks",id="a",title=title))
            for title in ("\u200b","\0"): self.assertIn("Say what",self.refused(422,who,"tasks",id="a",title=title))
            self.assertEqual(self.get("owner","overview")["tasks"],[]); self.ok(who,"tasks",id="fine-"+who,title="Rotate the password reminder text")
            self.sql("DELETE FROM tasks")
    @unittest.skipIf(sys.platform=="win32" or not shutil.which("git"),"needs git on Linux")
    def test_what_the_agent_was_given_is_in_the_log(self):
        with tempfile.TemporaryDirectory() as d:
            g = agents.Stage(d)
            try:
                g.s.ok("providers/codex/switch",dict(revision=1,enabled=True)); helper = g.s.ok("identities",dict(name="helper",scopes=["read","task"]))["token"]
                for id,provider in (("builder","claude"),("fixer","codex")):
                    g.s.ok("crew",dict(id=id,name=id,duty="x",part="staff",provider=provider)); g.s.ok(f"crew/{id}/switch",dict(revision=1,enabled=True))
                    g.s.ok("tasks",dict(id=id+"-job",title=f"Tidy the list for {id}, --quickly",agent=id,needs_review=True),token=helper)
                l = loop.Loop(g.s,str(g.repo),g.worker,g.reviewer,["ok"],"nobody"); l.turn(); l.turn()
                for id in ("builder","fixer"): self.assertIn(f"Pretend work. Do this one job from Atlas, in this folder only. The job: Tidy the list for {id}, --quickly",g.s.ok(f"tasks/{id}-job/attempts/1/result")["log"])
            finally: g.s.stop()

if __name__=="__main__": unittest.main()
