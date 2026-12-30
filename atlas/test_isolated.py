"""A scripted worker in its own worktree, from claim to one accepted feature."""
import json, os, shutil, socket, subprocess, sys, tempfile, time, unittest, urllib.error, urllib.request
from pathlib import Path
from unittest import mock
from api_case import ApiCase
import isolated, sample_work, screen

HERE = Path(__file__).resolve().parent
RESULT = dict(base="a"*40,commit="b"*40,diff="+x",log="ok",command="python test.py",exit_code=0)

class Results(ApiCase):
    """The server side: what may be stored and who may read it."""
    def setUp(self):
        super().setUp()
        self.scoped("robot","worker"); self.scoped("phone","read"); self.ok("owner","tasks",id="t",title="x")
        self.lease = self.ok("robot","workers/claim",task_id="t",revision=1,adapter="isolated")["lease_id"]
    def finish(self,code=200,outcome="passed",**over):
        r = self.post("robot","workers/finish",lease_id=self.lease,outcome=outcome,evidence="x",result={**RESULT,**over})
        self.assertEqual(r.status_code,code,r.text)
    def test_a_result_is_kept_and_shown(self):
        self.finish()
        a = self.get("phone","overview")["attempts"][0]
        self.assertEqual((a["commit"],a["command"],a["has_result"]),("b"*40,"python test.py",True))
        self.assertEqual(self.get("phone","tasks/t/attempts/1/result")["diff"],"+x")
        self.get("robot","tasks/t/attempts/1/result",403); self.get("phone","tasks/t/attempts/2/result",404)
    def test_a_pass_must_match_its_test(self):
        self.finish(422,exit_code=1); self.finish(422,diff=""); self.finish(422,exit_code=None)
        self.finish(outcome="failed",exit_code=1)
    def test_an_isolated_pass_needs_its_result(self):
        self.refused(422,"robot","workers/finish",lease_id=self.lease,outcome="passed",evidence="trust me")
    def stored(self):
        """Everything in the database as text, to show that something is nowhere in it."""
        import core
        with core.store(False) as c: return "\n".join(c.iterdump())
    def test_a_change_that_adds_a_secret_cannot_pass(self):
        key = "ghp_"+"a1"*18
        self.finish(diff=f"@@ x\n a = 1\n+KEY = '{key}'\n+b = 2",log=f"start\nused {key}\nend")
        a = self.get("phone","overview")["attempts"][0]; got = self.get("phone","tasks/t/attempts/1/result")
        self.assertEqual(a["outcome"],"failed"); self.assertIn("password, token or key",a["evidence"])
        self.assertEqual(got["diff"],f"@@ x\n a = 1\n+{screen.HIDDEN}\n+b = 2"); self.assertEqual(got["log"],f"start\n{screen.HIDDEN}\nend")
        self.assertNotIn(key,self.stored(),"Not in the result, the history or the request log")
    def test_a_secret_that_was_there_or_goes_away_does_not_stop_a_pass(self):
        key = "ghp_"+"a1"*18
        self.finish(diff=f"@@ -1,2 +1,2 @@\n-KEY = '{key}'\n {key}\n+KEY = setting('KEY')",log="password: hunter2hunter2",command=f"run {key}")
        got = self.get("phone","tasks/t/attempts/1/result")
        self.assertEqual(self.get("phone","overview")["attempts"][0]["outcome"],"passed")
        self.assertEqual((got["diff"],got["log"],got["command"]),(f"@@ -1,2 +1,2 @@\n-{screen.HIDDEN}\n {screen.MORE}\n+KEY = setting('KEY')",screen.HIDDEN,screen.HIDDEN))
        self.assertNotIn(key,self.stored()); self.assertNotIn("hunter2hunter2",self.stored())
    def test_a_program_that_answers_in_json_or_takes_its_secret_as_an_option(self):
        key = "ghp_"+"a1"*18; self.finish(log=json.dumps({"message":f"cat t.txt\n{key}\n"}),command=json.dumps(["deploy","--password","hunter22x"]))
        self.assertNotIn(key,self.stored()); self.assertNotIn("hunter22x",self.stored())
    def test_evidence_with_a_hidden_character_in_a_secret_is_refused(self):
        self.refused(422,"robot","workers/finish",lease_id=self.lease,outcome="failed",evidence="gh\u200bp_"+"a1"*18)
    def test_a_repeat_of_the_same_report_gets_the_same_answer(self):
        body = dict(rid="again",lease_id=self.lease,outcome="passed",evidence="x",result={**RESULT,"diff":"+token = 'abcdef123456'"})
        first,second = (self.post("robot","workers/finish",**body) for _ in range(2))
        self.assertEqual((first.status_code,first.json()["status"],second.json()),(200,"failed",first.json()))
    def test_size_is_limited(self):
        self.finish(422,diff="x"*70000); self.finish(422,log="x"*70000)

@unittest.skipIf(sys.platform=="win32" or not shutil.which("git"),"needs git on Linux")
class Worker(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = tempfile.TemporaryDirectory(); cls.addClassCleanup(d.cleanup); cls.dir = Path(d.name)
        with socket.socket() as s: s.bind(("127.0.0.1",0)); port = s.getsockname()[1]
        cls.base,cls.owner,cls.n = f"http://127.0.0.1:{port}","isolated-owner-token-"*2,0
        env = {k:v for k,v in os.environ.items() if not k.startswith(("ATLAS_","RELAY_"))}
        p = subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--host","127.0.0.1","--port",str(port)],cwd=HERE,
            env={**env,"ATLAS_DB":d.name+"/r.db","ATLAS_OWNER_TOKEN":cls.owner},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        cls.addClassCleanup(lambda:(p.terminate(),p.wait()))
        for _ in range(100):
            try: urllib.request.urlopen(cls.base+"/v1/health").close(); break
            except OSError: time.sleep(.05)
        cls.token = cls.api("identities",name="robot",scopes=["worker"])["token"]
    @classmethod
    def api(cls,path,**body):
        cls.n += 1
        r = urllib.request.Request(cls.base+"/v1/"+path,data=json.dumps(dict(body,request_id=f"q{cls.n}")).encode() if body or "/" in path and "attempts" not in path else None,
            headers={"Authorization":"Bearer "+cls.owner,"Content-Type":"application/json"})
        with urllib.request.urlopen(r) as f: return json.load(f)
    def setUp(self):
        self.id = self.id_().replace("_","-")[:40]
        self.repo = sample_work.make(self.dir/self.id)
    def id_(self): return self._testMethodName
    def start(self,*work,rev=1,ok=True,test=None,seconds=None,**kw):
        cmd = [sys.executable,str(HERE/"isolated.py"),self.id,str(rev),"--base",self.base,"--repo",str(self.repo),"--protect",kw.get("protect","test_followup.py"),
               "--test",json.dumps(test or [sys.executable,"-B","test_followup.py"]),"--ttl",str(seconds or 30)]
        if kw.get("provider"): cmd += ["--provider",kw["provider"][0],"--prompt","Stop duplicates","--effort","high","--fake",json.dumps([sys.executable,str(HERE/"fake_provider.py"),*kw["provider"]])]
        else: cmd += ["--work",json.dumps(list(work) or [sys.executable,str(HERE/"sample_work.py")])]
        r = subprocess.Popen(cmd,env={**os.environ,"ATLAS_WORKER_TOKEN":self.token,"PRIVATE_THING":"must-not-leak"},stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        if kw.get("wait") is False: return r
        out,_ = r.communicate(timeout=60)
        self.assertEqual(r.returncode==0,ok,out); self.assertNotIn(self.token,out)
        return out
    def attempts(self): return [a for a in self.api("overview")["attempts"] if a["task"]==self.id]
    def git(self,*a): return subprocess.run(["git","-C",str(self.repo),*a],check=True,capture_output=True,text=True).stdout

    def test_fail_then_pass_is_one_accepted_feature(self):
        before = self.git("rev-parse","HEAD"),(self.repo/"followup.py").read_text()
        accepted = self.api("overview")["accepted"]
        self.api("tasks",id=self.id,title="One follow-up")
        self.start(); self.start(rev=3)
        self.assertEqual([a["outcome"] for a in self.attempts()],["failed","passed"])
        first,second = (self.api(f"tasks/{self.id}/attempts/{n}/result") for n in (1,2))
        self.assertNotEqual(first["exit_code"],0); self.assertIn("AssertionError",first["log"])
        self.assertEqual(second["exit_code"],0); self.assertIn("+    if request not in saved:",second["diff"]); self.assertIn("fixed version",second["log"])
        self.api(f"tasks/{self.id}/accept",revision=5)
        data = self.api("overview")
        self.assertEqual(data["accepted"],accepted+1)
        self.assertEqual((self.git("rev-parse","HEAD"),(self.repo/"followup.py").read_text()),before,"The main checkout must not change")
        self.assertEqual(len(self.git("worktree","list").splitlines()),1,"Worktrees must be cleaned up")
        self.assertIn(self.git("rev-parse",f"atlas/{self.id}-2").strip(),second["commit"])

    def test_a_worker_that_writes_and_prints_a_secret_fails_without_keeping_it(self):
        key = "ghp_"+"b2"*18; self.api("tasks",id=self.id,title="x")
        self.start(sys.executable,"-c",f"open('conf.py','w').write('KEY = {key}'); print('{key}')",test=["true"])
        a, = self.attempts(); got = self.api(f"tasks/{self.id}/attempts/1/result")
        self.assertEqual((a["outcome"],got["exit_code"]),("failed",0)); self.assertIn("password, token or key",a["evidence"])
        self.assertIn("+"+screen.HIDDEN,got["diff"]); self.assertIn(screen.HIDDEN,got["log"]); self.assertNotIn(key,json.dumps([got,self.api("overview")]))
        self.assertNotIn(key.encode(),b"".join(f.read_bytes() for f in self.dir.glob("r.db*")))

    def provide(self,mode,rev,ok=True):
        return self.start("unused",rev=rev,ok=ok,provider=("claude",mode))
    def test_provider_quota_pauses_and_the_retry_is_one_feature(self):
        self.api("tasks",id=self.id,title="x")
        self.assertIn("switched off",self.provide("ok",1,ok=False))
        self.api("providers/claude/switch",revision=1,enabled=True)
        self.provide("wrong",1); self.provide("quota",3)
        self.assertIn("paused",self.provide("ok",5,ok=False))
        self.api("providers/claude/resume",revision=3)
        self.provide("ok",5)
        a = self.attempts()
        self.assertEqual([(x["outcome"],x["provider"]) for x in a],[("failed","claude"),("paused","claude"),("passed","claude")])
        self.assertEqual((a[2]["fresh_tokens"],a[2]["cached_tokens"],a[2]["output_tokens"],a[2]["model"],a[2]["effort"]),(120,300,50,"fake-model","high"))
        self.assertTrue(all(x["simulated"] for x in a))
        # Signed in with a key: paused before anything is claimed.
        self.assertIn("subscription",self.provide("key",7,ok=False)); self.assertEqual(len(self.attempts()),3)
        self.assertEqual([p["paused"] for p in self.api("overview")["providers"] if p["name"]=="claude"],["billing"])

    def test_refuses_a_repository_that_is_not_disposable(self):
        self.api("tasks",id=self.id,title="x")
        self.git("config","--unset","atlas.disposable"); self.assertIn("disposable",self.start(ok=False))
        self.git("config","atlas.disposable","true"); self.git("remote","add","origin","https://example.invalid/x")
        self.assertIn("remote",self.start(ok=False))
        self.assertEqual(self.attempts(),[],"Nothing may be claimed first")

    def test_changing_the_test_is_a_failure(self):
        self.api("tasks",id=self.id,title="x")
        self.start("sh","-c","echo 'pass' > test_followup.py")
        self.assertEqual(self.attempts()[0]["outcome"],"failed"); self.assertIn("protected",self.attempts()[0]["evidence"])

    def test_moving_or_hiding_a_changed_test_is_a_failure(self):
        self.api("tasks",id=self.id,title="x")
        for n,(work,protect) in enumerate((("mv test_followup.py other.py","test_followup.py"),("git update-index --skip-worktree test_followup.py; echo pass > test_followup.py; echo x > new","test_followup.py"),
                ("echo pass > test_followup.py","./test_followup.py"),("echo pass > test_followup.py","."))):
            with self.subTest(work,protect=protect):
                self.start("sh","-c",work,test=["true"],rev=1+2*n,protect=protect)
                self.assertEqual(self.attempts()[n]["outcome"],"failed"); self.assertIn("protected",self.attempts()[n]["evidence"])
        for outside in ("../x","/etc/x"): self.assertIn("inside the repository",self.start("true",rev=9,ok=False,protect=outside))
        self.assertEqual(len(self.attempts()),4,"Nothing may be claimed first")
    def test_a_worker_that_commits_its_own_work_is_reported(self):
        self.api("tasks",id=self.id,title="x")
        self.start("sh","-c","echo x > new; git add new; git -c user.name=a -c user.email=a@example.invalid commit -qm mine",test=["true"])
        self.assertEqual(self.attempts()[0]["outcome"],"passed"); self.assertIn("+x",self.api(f"tasks/{self.id}/attempts/1/result")["diff"])

    def test_no_change_and_a_crash_are_failures(self):
        self.api("tasks",id=self.id,title="x")
        self.start("true",test=["true"]); self.start("sh","-c","echo x > new; exit 3",test=["true"],rev=3)
        self.assertEqual([a["outcome"] for a in self.attempts()],["failed","failed"])
        self.assertIn("no change",self.attempts()[0]["evidence"]); self.assertIn("exit 3",self.attempts()[1]["evidence"])

    def test_the_worker_sees_no_secrets(self):
        self.api("tasks",id=self.id,title="x")
        self.start("sh","-c","env; echo hi > new")
        log = self.api(f"tasks/{self.id}/attempts/1/result")["log"]
        self.assertIn("ATLAS_ATTEMPT=1",log)
        for private in (self.token,"must-not-leak","ATLAS_WORKER_TOKEN"): self.assertNotIn(private,log)

    def test_cancelling_kills_the_work(self):
        self.api("tasks",id=self.id,title="x")
        mark = self.dir/"still-running"
        p = self.start("sh","-c",f"sleep 5; touch {mark}",wait=False,seconds=3)
        for _ in range(100):
            if self.attempts(): break
            time.sleep(.05)
        self.api(f"tasks/{self.id}/cancel",revision=2)
        out,_ = p.communicate(timeout=4)
        self.assertNotEqual(p.returncode,0); self.assertIn("Atlas ended this run",out)
        time.sleep(3.5)
        self.assertFalse(mark.exists()); self.assertEqual(len(self.git("worktree","list").splitlines()),1)

    def test_running_too_long_is_stopped(self):
        self.api("tasks",id=self.id,title="x",max_seconds=1)
        self.assertIn("time",self.start("sleep","20",ok=False))
        self.api("workers/sweep")
        self.assertIn("time limit",self.attempts()[0]["evidence"])

class Neighbours(unittest.TestCase):
    """Two workers on one repository. Git stops if it reads the other's worktree while that is half written."""
    HALF = "fatal: failed to read .git/worktrees/tree/commondir: Success"
    def ask(self,*args,errors):
        said = [subprocess.CompletedProcess([],128 if e else 0,"" if e else "done",e) for e in errors]
        with mock.patch.object(isolated.subprocess,"run",side_effect=said) as run, mock.patch.object(isolated.time,"sleep"):
            try: return isolated.git("repo",*args),run.call_count
            except isolated.Ended as e: return str(e),run.call_count
    def test_a_half_written_neighbour_is_tried_again(self):
        self.assertEqual(self.ask("worktree","add",errors=[self.HALF,""]),("done",2))
    def test_it_does_not_go_on_for_ever(self):
        said,tries = self.ask("worktree","add",errors=[self.HALF]*4)
        self.assertEqual(tries,4); self.assertIn("commondir",said)
    def test_any_other_failure_is_reported_at_once(self):
        self.assertEqual(self.ask("worktree","add",errors=["fatal: not a git repository"])[1],1)
        self.assertEqual(self.ask("commit",errors=[self.HALF])[1],1)

if __name__=="__main__": unittest.main()
