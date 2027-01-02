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
    def test_a_change_keeps_its_white_space_and_a_repeat_stays_a_repeat(self):
        text = "@@ -1 +1,2 @@\n x\n+y\n \n"; body = lambda diff,log="ok":dict(rid="again",lease_id=self.lease,outcome="passed",evidence=" x ",result={**RESULT,"diff":diff,"log":log})
        for diff in (text,text,text.strip()): self.assertEqual(self.post("robot","workers/finish",**body(diff)).status_code,200)
        self.assertEqual(self.post("robot","workers/finish",**body("+z")).status_code,409); got = self.get("phone","tasks/t/attempts/1/result"); self.assertEqual((got["diff"],got["log"]),(text,"ok"))
    def test_a_finish_kept_before_the_line_break_was_is_still_a_repeat(self):
        first = self.post("robot","workers/finish",rid="again",lease_id=self.lease,outcome="passed",evidence="x",result={**RESULT,"diff":"+x"}); self.assertEqual(first.status_code,200)
        again = self.post("robot","workers/finish",rid="again",lease_id=self.lease,outcome="passed",evidence="x",result={**RESULT,"diff":"+x\n"}); self.assertEqual((again.status_code,again.json()),(200,first.json()))
    def test_a_change_of_white_space_alone_is_no_change(self): self.finish(422,diff=" \n")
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
        if kw.get("provider"): cmd += ["--provider",kw["provider"][0],"--prompt",kw.get("prompt","Stop duplicates"),"--effort","high","--fake",json.dumps([sys.executable,str(HERE/"fake_provider.py"),*kw["provider"]])]
        else: cmd += ["--work",json.dumps(list(work) or [sys.executable,str(HERE/"sample_work.py")])]
        cmd += kw.get("more",[])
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

    def claude(self,what="switch",**body): self.api("providers/claude/"+what,revision=next(p["revision"] for p in self.api("overview")["providers"] if p["name"]=="claude"),**body)
    def provide(self,mode,rev,ok=True):
        return self.start("unused",rev=rev,ok=ok,provider=("claude",mode))
    def test_provider_quota_pauses_and_the_retry_is_one_feature(self):
        self.api("tasks",id=self.id,title="x")
        self.assertIn("switched off",self.provide("ok",1,ok=False))
        self.claude(enabled=True)
        self.provide("wrong",1); self.provide("quota",3)
        self.assertIn("paused",self.provide("ok",5,ok=False))
        self.claude("resume")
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

    def test_files_that_steer_an_assistant_or_carry_a_kept_name_are_refused(self):
        """SAFE-06, HARD-5. New files too. A new test and a document are welcome."""
        named = ["--named","test_*","--named","Dockerfile","--named","compose*","--named","*requirements*"]
        for n,(at,why) in enumerate((("sub/CLAUDE.md","steers"),(".claude/settings.json","steers"),(".mcp.json","steers"),(".vscode/tasks.json","steers"),("sub/AGENTS.md","steers"),("codex.md","steers"),
                ("sub/Dockerfile","kept from jobs"),("compose.override.yaml","kept from jobs"),("sub/requirements-more.txt","kept from jobs"),("docs/notes.md",None),("sub/test_requirements.py",None),(".gitignore",None))):
            with self.subTest(at):
                self.id = f"named-{n}"; self.api("tasks",id=self.id,title="x")
                write = f"import pathlib; p = pathlib.Path({at!r}); p.parent.mkdir(parents=True,exist_ok=True); p.write_text('x\\n'); pathlib.Path('followup.py').write_text({sample_work.RIGHT!r})"
                self.start(sys.executable,"-c",write,more=named); a = self.attempts()[-1]
                self.assertEqual(a["outcome"],"failed" if why else "passed",a["evidence"])
                if why: self.assertIn(why,a["evidence"]); self.assertIn(at,a["evidence"])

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
    def test_a_question_that_looks_like_a_secret_does_not_cost_the_result(self):
        ask = "Do this one job from Atlas\n"+isolated.WISH; self.claude(enabled=True); self.addCleanup(self.claude,enabled=False); first = self.id
        for n,(words,kept) in enumerate(((" Which order?",True),(" Why is password: Hunter2x9 refused?",False),(" "+"x"*180+" password: Hunter2x9",False))):
            self.id = f"{first}-{n}"; self.api("tasks",id=self.id,title="x"); self.start(provider=("claude","ok"),prompt=ask+words); a, = self.attempts()
            self.assertEqual((a["outcome"],isolated.WISH in a["evidence"]),("passed",kept)); self.assertNotIn("Hunter",a["evidence"]); self.assertNotIn("Hunter",self.api(f"tasks/{self.id}/attempts/1/result")["log"])
        self.assertIn("left out",isolated.ending("The worker changed a protected file: password=Hunter2x9",None)); self.assertLessEqual(len(isolated.ending("x"*900,"y"*900)),400)
    def test_a_worker_that_commits_its_own_work_is_reported(self):
        self.api("tasks",id=self.id,title="x")
        self.start("sh","-c","echo x > new; git add new; git -c user.name=a -c user.email=a@example.invalid commit -qm mine",test=["true"])
        self.assertEqual(self.attempts()[0]["outcome"],"passed"); self.assertIn("+x",self.api(f"tasks/{self.id}/attempts/1/result")["diff"])

    def job(self,work,test=("true",)):
        """One job of its own on the same repository: how it ended and what Atlas keeps of it."""
        self.id = f"{self.id_()[-30:]}-{self.n}".strip("_").replace("_","-"); self.api("tasks",id=self.id,title="x"); self.start(*(["sh","-c",work] if isinstance(work,str) else work),test=list(test))
        a, = self.attempts(); return a,self.api(f"tasks/{self.id}/attempts/1/result")
    def test_an_id_that_git_takes_for_no_name_still_runs(self):
        for n,id in enumerate((f"v{self.n}..2",f".h{self.n}","...")): self.id = id; self.api("tasks",id=id,title="x"); self.start("sh","-c","echo x > new",test=["true"]); a, = self.attempts(); self.assertEqual(a["outcome"],"passed"); self.assertEqual(len(self.git("branch","--list","atlas/*").splitlines()),n+1)
    PLANTED = """import py_compile,pathlib,sys
here = pathlib.Path('followup.py'); bad = here.read_text(); here.write_text(sys.argv[1]); py_compile.compile('followup.py',invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
here.write_text(bad+'# touched\\n'); open('.gitignore','w').write('__pycache__/\\n')"""
    def test_a_pass_never_rests_on_an_ignored_file(self):
        a,got = self.job([sys.executable,"-c",self.PLANTED,sample_work.RIGHT],[sys.executable,"-B","test_followup.py"]); self.assertIn("The test failed",a["evidence"]); self.assertIn("NotImplementedError",got["log"])
        a,got = self.job("mkdir build; echo help > build/helper; echo build/ > .gitignore",["cat","build/helper"]); self.assertIn("The test failed",a["evidence"]); self.assertNotIn("helper",got["diff"])
        a,_ = self.job("mkdir build; echo help > build/helper; echo build/ > .gitignore; echo x > new",["cat","new"]); self.assertEqual(a["outcome"],"passed")
    def test_a_rule_about_files_hides_no_change(self):
        for rule in ("*.py -diff","* binary","*.py diff=x","*.py filter=x ident","*.py text eol=crlf working-tree-encoding=UTF-16","[attr]plain -diff\n*.py plain"):
            with self.subTest(rule):
                a,got = self.job(f"printf '%s\\n' '{rule}' > .gitattributes; printf 'hidden = 1\\n' > new.py; echo '# hidden too' >> followup.py",["grep","-c","hidden","new.py","followup.py"]); self.assertEqual(a["outcome"],"passed",got["log"])
                for line in ("+hidden = 1","+# hidden too"): self.assertIn(line,got["diff"].split("\n"))
        key = "ghp_"+"b2"*18; a,got = self.job(f"echo '* -diff' > .gitattributes; echo 'KEY = {key}' > conf.py"); self.assertEqual(a["outcome"],"failed"); self.assertIn("password, token or key",a["evidence"])
    def test_a_carriage_return_hides_no_change(self):
        a,got = self.job("printf 'safe = 1\\r evil = 2\\n' > new.py"); self.assertIn("+safe = 1\r evil = 2",got["diff"].split("\n"))
        key = "ghp_"+"b2"*18; a,got = self.job(f"printf 'safe = 1\\r KEY = {key}\\n' > new.py"); self.assertEqual(a["outcome"],"failed"); self.assertIn("password, token or key",a["evidence"])
    def test_filler_hides_neither_a_key_nor_a_file(self):
        key = "ghp_"+"b2"*18; fill = lambda name,n:f"open('{name}','w').write(''.join(f'line {{n}}\\n' for n in range({n})))\n"
        a,got = self.job([sys.executable,"-c",fill("a.txt",3000)+f"open('m.py','w').write('KEY = {key}\\n')\n"+fill("z.txt",9000)]); self.assertEqual((a["outcome"],got["exit_code"]),("failed",0),a["evidence"]); self.assertIn("password, token or key",a["evidence"]); self.assertNotIn(key,json.dumps([a,got]))
        a,got = self.job([sys.executable,"-c",fill("a.txt",3000)+"open('m.py','w').write('quiet = 1\\n')\n"+fill("z.txt",9000)]); self.assertEqual(a["outcome"],"passed",a["evidence"]); self.assertIn("3 files:\n  a.txt\n  m.py\n  z.txt\n",got["diff"]); self.assertIn(isolated.CUT,got["diff"])
        a,got = self.job([sys.executable,"-c",f"for n in range(3000): open(f'a-long-name-for-a-file-{{n:05}}','w').write('x '*20)"]); self.assertEqual(a["outcome"],"passed",a["evidence"]); self.assertRegex(got["diff"],r"3,000 files:\n  a-long.*\n(  a-long.*\n)+\(and 2,\d\d\d more"); self.assertLess(len(got["diff"]),65536)
        with mock.patch.object(isolated,"WHOLE",50): self.assertIn("too large to be searched",isolated.kept("+x\n"*20)[1])
    def test_what_is_stored_can_be_applied(self):
        for work in ("echo help > new.py","printf 'one\\n\\n  \\n' > new.py","printf 'no end' > new.py","printf '\\n\\nx\\n' | cat - followup.py > n; mv n followup.py"):
            with self.subTest(work):
                a,got = self.job(work); self.assertEqual(a["outcome"],"passed"); self.git("checkout","-q","--detach",got["base"])
                subprocess.run(["git","-C",str(self.repo),"apply","--index","-"],input=got["diff"].encode(),check=True,capture_output=True); self.assertEqual(self.git("write-tree"),self.git("rev-parse",got["commit"]+"^{tree}")); self.git("reset","-q","--hard"); self.git("checkout","-q","main")
    # What follows needs Git where the job runs, and a sandbox has none. A link out of a job's folder is harmless there.
    def test_a_link_never_leads_the_test_back_to_the_work(self):
        for work,test in (("echo ign > .gitignore; echo help > ign; ln -s ../../tree/ign link","cat link"),("echo help > $HOME/ign; ln -s ../../home/ign link","cat link"),("echo help > ../ign; ln -s ../../ign link","cat link"),
                ("echo ign > .gitignore; echo help > ign; ln -s $PWD/ign link; chmod 555 .","cat link"),("echo help > ../worker; ln -s ../../worker link","grep help link"),
                ("rm ../worker; mkdir ../worker; echo help > ../worker/ign; ln -s ../../worker link","cat link/ign"),("echo help > ../worker-1; ln -s ../../worker-1 link","grep help link")):
            with self.subTest(work): a,_ = self.job(work,["sh","-c",test]); self.assertIn("The test failed",a["evidence"]); self.assertEqual(len(self.git("worktree","list").splitlines()),1)
    def test_a_job_that_changes_gits_settings_gains_nothing(self):
        shared = "$(git rev-parse --git-common-dir)"; nested = "git init -q sub; cd sub; echo help > helper; git add .; git -c user.name=a -c user.email=a@example.invalid commit -qm x; cd .."
        for work,test in ((f"mkdir -p {shared}/info; echo secretly > {shared}/info/exclude; echo help > secretly","cat secretly"),("git config core.excludesFile $PWD/list; echo secretly > list; echo help > secretly","cat secretly"),
                (nested,"cat sub/helper"),(f"{nested}; printf '[submodule \"sub\"]\\npath = sub\\nurl = x\\nignore = all\\n' > .gitmodules","cat sub/helper"),
                ("git update-index --skip-worktree followup.py; git update-index --assume-unchanged test_followup.py; echo help > followup.py","cat followup.py; grep help followup.py"),
                ("git config filter.x.clean 'echo nothing'; echo '*.py filter=x' > .gitattributes; echo help > new.py","grep help new.py"),
                (f"mkdir -p {shared}/info; echo '*.py -diff' > {shared}/info/attributes; echo help > new.py","grep help new.py"),
                ("git config diff.x.binary true; git config diff.x.textconv 'echo nothing'; echo '*.py diff=x' > .gitattributes; echo help > new.py","grep help new.py"),
                ("echo help > $HOME/helper; echo x > new","cat $HOME/helper"),("git rm -q --cached followup.py; echo help > .git-old; echo .git-old > .gitignore","cat .git-old")):
            with self.subTest(work):
                a,got = self.job(work,["sh","-c",test]); self.assertNotIn("Binary files",got["diff"])
                # Either the test did not find it, or it is in the commit and everybody can read it.
                if a["outcome"]=="passed": self.assertIn("+help",got["diff"].split("\n"))
                else: self.assertIn("The test failed",a["evidence"])
                if "sub" in work: self.assertIn("+Subproject commit",got["diff"])
                shutil.rmtree(self.repo); self.repo = sample_work.make(self.repo)
    def test_the_record_stands_on_what_the_job_started_from(self):
        first = self.git("rev-parse","HEAD").strip(); me = "git -c user.name=a -c user.email=a@example.invalid commit -qm mine"
        a,got = self.job(f"echo gone > brief; git add .; {me}; rm brief; echo x > new; git add -A; {me}; git replace -f HEAD HEAD~2"); self.assertEqual((a["outcome"],self.git("rev-parse",got["commit"]+"^").strip()),("passed",first)); self.assertEqual(self.git("rev-list","--count",got["commit"]).strip(),"2")
        a,got = self.job(f"echo gone > brief; git add .; {me}; rm brief"); self.assertIn("no change",a["evidence"]); self.assertEqual((got["commit"],got["diff"]),(first,""))
    def test_a_worker_killed_at_any_moment_of_moving_things_aside_is_cleaned_up_after(self):
        code = """import os,subprocess,sys; from pathlib import Path; import isolated
repo,home,spoil,steps = sys.argv[1],Path(sys.argv[2]),sys.argv[3],int(sys.argv[4]); real,went = Path.rename,[]
(home/'worker').write_text(f'{os.getpid()} {isolated.birth(os.getpid())}'); subprocess.run(['sh','-c',spoil],cwd=home,check=True)
def rename(a,b):
    if len(went)==steps: os.kill(os.getpid(),9)
    went.append(real(a,b)); assert isolated.tidy(repo)==[], 'A worker that lives was taken for dead'
Path.rename = rename; isolated.set_aside(home,home/'test-1'); print('left',sorted(x.name.split('-')[0] for x in home.iterdir()),flush=True); os.kill(os.getpid(),9)"""
        for spoil in ("true","echo '1 1' > worker","rm worker; mkdir worker; echo x > worker/x","echo '1 1' > worker-1"):
            for steps in range(5):
                with self.subTest((spoil,steps)):
                    home = self.dir/f"{isolated.FOLDER}{self.id}"; home.mkdir(); self.git("worktree","add","-q","-B","atlas/x",str(home/"tree")); (home/"home").mkdir(); (home/"test-1").mkdir()
                    r = subprocess.run([sys.executable,"-B","-c",code,str(self.repo),str(home),spoil,str(steps)],cwd=HERE,capture_output=True,text=True); self.assertEqual((r.returncode,r.stderr),(-9,""))
                    if steps==4: self.assertIn("'test', 'worker']",r.stdout); self.assertFalse((home/"worker").exists())
                    self.assertEqual(isolated.tidy(self.repo),["atlas/x"]); self.assertFalse(home.exists())
    def test_a_mark_that_is_no_plain_file_is_not_read(self):
        os.mkfifo(self.dir/"worker"); os.symlink("/proc/self/stat",self.dir/"worker-1"); self.assertIsNone(isolated.alive(self.dir))
    def test_a_change_that_takes_too_long_to_search_is_a_recorded_failure(self):
        slow = self.dir/"slow.py"; slow.write_text("import time; time.sleep(60)"); wait = mock.Mock(left=lambda:1.5); start = time.monotonic()
        with mock.patch.object(isolated,"SEARCHER",[sys.executable,str(slow)]):
            text,why = isolated.kept("+x\n",wait); self.assertEqual(text,"+x\n"); self.assertIn("could not be searched",why); self.assertLess(time.monotonic()-start,5)
            with mock.patch.object(isolated,"SEARCH",.3): self.assertIn("could not be searched",isolated.kept("+x\n")[1])
            wait.check.side_effect = isolated.Ended("gone")
            with self.assertRaisesRegex(isolated.Ended,"gone"): isolated.kept("+x\n",wait)
        with mock.patch.object(isolated,"SEARCHER",["false"]): self.assertIn("could not be searched",isolated.kept("+x\n")[1])
    def test_a_change_made_of_key_marks_is_recorded_in_time(self):
        self.api("tasks",id=self.id,title="x",max_seconds=20); self.start(sys.executable,"-c","open('k','w').write('-----BEGIN PRIVATE KEY-----\\n-----END PRIVATE KEY-----\\n'*36000)",test=["true"])
        self.assertIn(self.attempts()[0]["outcome"],("passed","failed")); self.assertIn("BEGIN PRIVATE KEY",self.api(f"tasks/{self.id}/attempts/1/result")["diff"])
    def test_names_that_look_like_secrets_still_fit(self):
        a,got = self.job([sys.executable,"-c","for n in range(440): open(f'{n:03}a','w').write('x '*60); open(f'{n:03}b_token=a1b2c3d4','w')"]); self.assertEqual(a["outcome"],"failed"); self.assertIn("password, token or key",a["evidence"])
        self.assertIn("880 files:\n  000a\n",got["diff"]); self.assertIn("this list is not whole",got["diff"]); self.assertNotIn("a1b2c3d4",got["diff"]); self.assertLess(len(got["diff"]),65536)
        self.assertRegex(isolated.names("".join(f"diff --git a/{'d'*13000}{n} b/{'d'*13000}{n}\n" for n in range(2))),r"2 files:\n\(and 2 more")
    def test_all_of_it_with_longer_commit_names(self):
        with mock.patch.dict(os.environ,GIT_DEFAULT_HASH="sha256"): self.repo = sample_work.make(self.dir/(self.id+"-256"))
        a,got = self.job("echo '* -diff' > .gitattributes; echo help > new.py; echo secretly > .gitignore; echo x > secretly",["sh","-c","cat new.py; ! cat secretly"]); self.assertEqual((a["outcome"],len(got["commit"])),("passed",64),got["log"]); self.assertIn("+help",got["diff"].split("\n"))
    def test_files_arrive_and_are_recorded_byte_for_byte(self):
        (self.repo/".gitattributes").write_text("*.txt text eol=crlf\n*.id ident\n"); (self.repo/"a.txt").write_bytes(b"one\ntwo\n"); (self.repo/"b.id").write_bytes(b"$Id$\n"); self.git("add","-A"); self.git("-c","user.name=a","-c","user.email=a@example.invalid","commit","-qm","rules")
        a,got = self.job("grep -c two a.txt; printf 'three\\n' >> a.txt",["sh","-c","printf 'one\\ntwo\\nthree\\n' | cmp - a.txt"]); self.assertEqual(a["outcome"],"passed",got["log"]); self.assertEqual([l for l in got["diff"].split("\n") if l[:1] in tuple("+-")],["--- a/a.txt","+++ b/a.txt","+three"])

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
        said = [subprocess.CompletedProcess([],128 if e else 0,b"" if e else b"done",e.encode()) for e in errors]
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
