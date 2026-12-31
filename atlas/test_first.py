"""LINE-03: tests that another agent writes before the work. What counts as such tests, how they pass on, and how the work is held to them. Every record is made up."""
import contextlib, json, os, shlex, shutil, sqlite3, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
import acceptance, agents, agents_home, isolated, loop, proof, sample_work
from api_case import ApiCase as Case

HERE = Path(__file__).resolve().parent
@contextlib.contextmanager
def stage(folder,**more):
    Path(folder).mkdir(); serve = acceptance.serve
    with mock.patch.object(acceptance,"serve",lambda at,env,port=0:serve(at,{**env,**more},port)): g = agents.Stage(folder)
    try: yield g
    finally: g.s.stop()
OK = "import unittest\nclass T(unittest.TestCase):\n"
MISSING = OK+" def test_a(self): self.assertEqual(1,2)\n def test_b(self): pass\n"
class Proof(unittest.TestCase):
    def test_only_failed_checks_count(self):
        def ran(body):
            with tempfile.TemporaryDirectory() as d: (Path(d)/"test_x.py").write_text(body); r = subprocess.run([sys.executable,"-B","-m","unittest","test_x"],cwd=d,capture_output=True,text=True); return proof.failing(r.stdout+r.stderr)
        self.assertEqual((None,"The tests run, and 1 failed checks in 2 tests show what is missing. The work comes next"),ran(MISSING))
        for body,why in ((OK+" def test_a(self): self.assertEqual(1,2)\n def test_b(self): nothing\n","1 errors"),(MISSING+" @unittest.skip('x')\n def test_c(self): pass\n","1 skipped"),(MISSING+" @unittest.expectedFailure\n def test_c(self): self.fail()\n","1 expected failures"),
                (MISSING+" @unittest.expectedFailure\n def test_c(self): pass\n","1 unexpected successes"),("import nothing_like_it\n","1 errors"),("import os\nos._exit(1)\n","without saying"),(OK+" def test_a(self): pass\n","without saying")):
            with self.subTest(body): self.assertIn(why,ran(body)[0])
    def test_a_number_that_no_program_can_read(self): self.assertIn("without saying",proof.failing("Ran "+"9"*5000+" tests in 0.1s\n\nFAILED (failures=1)\n")[0]); self.assertIsNone(proof.failing("Ran 2 tests in 0.1s\n\nFAILED (failures="+"9"*5000+")\n")[0])
class Files(unittest.TestCase):
    def test_which_job_writes_tests(self):
        for id,output,want in (("ticket-7-tests","atlas/test_ticket_7.py",True),("ticket-7-2-tests","atlas/test_ticket_7_2.py",True),("ticket-7-tests","atlas/test_core.py",False),("ticket-7","atlas/test_ticket_7.py",False),("x-tests",None,False)): self.assertEqual(output if want else None,isolated.first(dict(id=id,output=output)))
    def test_its_test_is_for_it_alone(self):
        f = agents.Coordinator.filled; self.assertEqual(["x","test_ticket_7.py"],f(["x","{file}"],"ticket","atlas/test_ticket_7.py")); self.assertEqual(["x"],f(["x"],"unit",None))
        for test,file in ((["x"],"atlas/test_ticket_7.py"),(["x","{file}"],None)): self.assertRaises(agents.projects_here.Unknown,f,test,"t",file)

def new(at,mode="100644"): return f"diff --git a/{at} b/{at}\nnew file mode {mode}\nindex 0000000..1111111\n--- /dev/null\n+++ b/{at}\n@@ -0,0 +1 @@\n+x\n"
class Names(unittest.TestCase):
    def test_another_job_may_have_such_a_name(self):
        """Only a job that really writes a ticket's tests holds the next one to them."""
        for output,want in ((None,None),("atlas/test_foo.py",dict(test=["x","test_foo.py"],proof={}))):
            s = mock.Mock(); s.ok.side_effect = lambda path:dict(tasks=[dict(id="foo-tests",output=output)],project="p",test="ticket"); c = agents.Coordinator(s,None,None,None,["ok"])
            with mock.patch.object(agents.projects_here,"find",lambda p,t:(None,["x","{file}"],{})): self.assertEqual(want,c.also(dict(id="foo",needs=["foo-tests"])))
    def test_both_outputs_reach_the_next_try(self):
        log = "$ worker, exit 0\n\n$ test, exit 1\nFIRST"+"a"*9000+"END OF ONE"+isolated.BOTH+"1\n"+"b"*9000+"END OF TWO"; a = dict(number=1,outcome="failed",evidence="x",commit="c")
        said = "\n".join(agents.earlier([a],[],lambda n:dict(log=log,diff="d"))); self.assertIn("END OF ONE",said); self.assertIn("END OF TWO",said); self.assertLess(len(said),agents.OUTPUT+1000)
class Passing(Case):
    """FIRST-3 and 5, in Atlas alone."""
    ID = "ticket-7-tests"
    def setUp(self):
        super().setUp(); self.w,self.r = self.scoped("w","worker"),self.scoped("r","review","read"); self.scoped("t","task","read")
    def job(self,id=ID,allowed=True,**more):
        self.ok("owner","tasks",**{**dict(id=id,title="x",needs_review=True,workflow="ticket-7",output=isolated.tests_at(id)),**more})
        if allowed: self.sql("UPDATE tasks SET passes_on=1 WHERE id=?",id)
    def t(self,id=ID): return next(t for t in self.get("owner","overview")["tasks"] if t["id"]==id)
    def finish(self,id=ID,code=200,exit_code=1,diff=None):
        l = self.ok("w","workers/claim",task_id=id,revision=self.t(id)["revision"],adapter="isolated")
        r = self.post("w","workers/finish",lease_id=l["lease_id"],outcome="passed",evidence="x",result=dict(base="a"*40,commit="b"*40,diff=diff or new(isolated.first(self.t(id)) or "x.py"),log="l",command="c",exit_code=exit_code)); self.assertEqual(code,r.status_code,r.text); return l
    def review(self,id=ID,verdict="approved",commit="b"*40): t = self.t(id); return self.ok("r",f"tasks/{id}/review",revision=t["revision"],number=t["attempts"],commit=commit,verdict=verdict,evidence="x")
    def test_an_approved_review_passes_them_on(self):
        self.job(); self.job("ticket-7",False,needs=[self.ID],output=None); self.finish(); self.assertEqual(("review",[self.ID]),(self.t()["status"],self.t("ticket-7")["blocked_by"]))
        self.assertEqual("accepted",self.review()["status"]); self.assertEqual([],self.t("ticket-7")["blocked_by"]); self.finish("ticket-7",exit_code=0); self.assertEqual("review",self.review("ticket-7")["status"])
    def test_what_never_passes_on(self):
        self.job(); self.finish(); self.assertEqual("failed",self.review(verdict="changes")["status"])
        for id,allowed,more in (("a-tests",False,{}),("b-design",True,dict(output="process/designs/b-design.md")),("c",True,dict(output=None)),("d-tests",True,dict(output="atlas/test_core.py"))):
            with self.subTest(id): self.job(id,allowed,**more); self.finish(id,exit_code=int(isolated.first(self.t(id)) is not None)); self.assertEqual("review",self.review(id)["status"])
        self.job("e-tests"); self.ok("t","tasks/e-tests/attempt",revision=1,provider="script",outcome="passed",evidence="typed in",command="c"); self.assertEqual("review",self.review("e-tests",commit=None)["status"])
    def test_atlas_looks_at_the_files_itself(self):
        at = "atlas/test_h.py"
        for n,diff in enumerate((new("atlas/core.py"),new(at)+new("atlas/core.py"),new(at,"120000"),new(at)+isolated.CUT,f"diff --git a/{at} b/{at}\nindex 1111111..2222222 100644\n--- a/{at}\n+++ b/{at}\n@@ -1 +1 @@\n-x\n+y\n",f"diff --git a/{at} b/{at}\nold mode 100644\nnew mode 100755\n","d")):
            with self.subTest(diff): self.job("h-tests" if not n else f"h{n}-tests",workflow=f"h{n}"); id = "h-tests" if not n else f"h{n}-tests"; self.finish(id,diff=diff.replace("test_h.py",f"test_h{n or ''}.py")); self.assertEqual("review",self.review(id)["status"])
    def test_nobody_can_ask_for_it(self):
        for who in ("owner","t"): self.assertEqual(422,self.post(who,"tasks",id="f-tests",title="x",passes_on=True).status_code)
    def test_atlas_itself_knows_which_tests_have_to_fail(self):
        self.job(); l = self.finish(code=422,exit_code=0); self.ok("w","workers/finish",lease_id=l["lease_id"],outcome="failed",evidence="x")
        self.job("plain",False,output=None); self.finish("plain",422)
    def test_the_owner_sends_them_back_after_all(self):
        self.job(); self.job("ticket-7",False,needs=[self.ID],output=None); self.finish(); self.review(); self.finish("ticket-7",exit_code=0); t = self.t()
        self.refused(403,"t",f"tasks/{self.ID}/send-back",revision=t["revision"],words="x"); self.refused(409,"owner",f"tasks/{self.ID}/send-back",revision=t["revision"]-1,words="x")
        self.ok("owner",f"tasks/{self.ID}/send-back",revision=t["revision"],words="Also test two at once"); self.assertEqual(("failed",True),(self.t()["status"],self.t()["sent_back"])); self.assertEqual(("ready",[self.ID]),(self.t("ticket-7")["status"],self.t("ticket-7")["blocked_by"]))
        a = [a for a in self.get("owner","overview")["attempts"] if a["task"]==self.ID]; self.assertIn("Also test two at once",agents.earlier(a,[],lambda n:None)[0]); self.finish(); self.assertEqual("accepted",self.review()["status"])
        self.job("g",False,output=None); self.finish("g",exit_code=0); self.review("g"); self.ok("owner","tasks/g/accept",revision=self.t("g")["revision"]); self.refused(409,"owner","tasks/g/send-back",revision=self.t("g")["revision"],words="x")

@unittest.skipIf(sys.platform!="linux" or not shutil.which("git"),"needs git on Linux")      # Atlas's own image has none
class Worker(unittest.TestCase):
    """FIRST-2 and 4, looked at outside the sandbox with the real command that the loop builds."""
    def test_the_tests_and_the_work(self):
        with tempfile.TemporaryDirectory() as d, stage(Path(d)/"atlas") as g:
            unit = [sys.executable,"-B","-m","unittest","discover","-s","atlas","-p"]; (g.repo/"atlas").mkdir(); (g.repo/"atlas"/"keep").write_text("x"); isolated.git(g.repo,"add","."); isolated.git(g.repo,"commit","-qm","x"); n = 0
            def job(id,work,*more,test,**given):
                g.s.ok("tasks",dict(id=id,title="x",workflow=id.removesuffix("-tests"),needs_review=True,**given)); r = subprocess.run([sys.executable,"-B",str(HERE/"isolated.py"),"--base",g.s.base,"--repo",str(g.repo),"--work",json.dumps(["sh","-c",work]),"--test",json.dumps(test),"--proof","{}",*more,"--",id,"1"],env={**os.environ,"ATLAS_WORKER_TOKEN":g.worker},capture_output=True,text=True)
                a = [a for a in g.s.ok("overview")["attempts"] if a["task"]==id]; self.assertTrue(a,r.stdout+r.stderr); return a[-1]["outcome"],a[-1]["evidence"]
            def tests(body,extra="true"):
                nonlocal n; n += 1; at = f"atlas/test_ticket_{n}.py"
                return job(f"ticket-{n}-tests",(f"printf %s {shlex.quote(body)} > {at}; " if body is not None else "")+extra,"--only",at,"--fails","--protect","atlas",test=[*unit,Path(at).name],output=at)
            for body,extra,how,why in ((MISSING,"true","passed","1 failed checks in 2 tests"),(OK+" def test_a(self): pass\n","true","failed","pass already"),("import nothing_like_it\n","true","failed","1 errors"),(MISSING,"echo x >> followup.py","failed","more than its test file"),(MISSING,"echo x > atlas/test_other.py","failed","more than its test file"),("","true","failed","is empty"),(None,"true","failed","no change")):
                with self.subTest(body=body,extra=extra): said = tests(body,extra); self.assertEqual(how,said[0],said); self.assertIn(why,said[1])
            # The work has to pass both tests, and each has to show that it ran.
            also = lambda body:["--also",json.dumps(dict(test=[sys.executable,"-B","-c",body],proof={}))]; fine = f"cat > followup.py <<'X'\n{sample_work.RIGHT}X\n"; passes = "import unittest\nclass T(unittest.TestCase):\n def test(self): pass\nunittest.main()"
            for id,body,how,why in (("w1",passes,"passed","The test passed"),("w2",passes.replace("pass\n","self.fail()\n"),"failed","The ticket's tests failed"),("w3","","failed","without saying that its tests ran")):
                with self.subTest(id): said = job(id,fine,*also(body),test=[sys.executable,"-B","test_followup.py"]); self.assertEqual(how,said[0],said); self.assertIn(why,said[1])
            # Nothing may stand in the place of those tests, and what the first test does to its folder does not reach the second.
            at = "atlas/test_ticket_x.py"; (g.repo/at).write_text(MISSING); isolated.git(g.repo,"add","."); isolated.git(g.repo,"commit","-qm","x"); real = ["--protect",at,"--also",json.dumps(dict(test=[*unit,"test_ticket_x.py"],proof={}))]; cheat = OK+" def test_a(self): pass\n"
            for id,work in (("s1",f"mkdir atlas/test_ticket_x; printf %s {shlex.quote(cheat+'import os\n__file__ = os.path.dirname(__file__)+chr(46)+chr(112)+chr(121)\n')} > atlas/test_ticket_x/__init__.py"),("s2","mkdir o; echo > o/__init__.py; ln -s ../o atlas/test_ticket_x"),("s3","echo x > atlas/test_ticket_x.cpython-312-x86_64-linux-gnu.so")):
                with self.subTest(id): said = job(id,fine+work,*real,test=[sys.executable,"-B","test_followup.py"]); self.assertEqual("failed",said[0]); self.assertIn("protected file",said[1])
            said = job("s4",fine,*real,test=[sys.executable,"-B","-c",f"open({at!r},'w').write({cheat!r})\n"+passes]); self.assertEqual("failed",said[0]); self.assertIn("The ticket's tests failed",said[1])
            self.assertIn("The ticket's tests, exit 1",g.s.ok("tasks/w2/attempts/1/result")["log"]); self.assertNotEqual(0,g.s.ok("tasks/w2/attempts/1/result")["exit_code"])

@unittest.skipIf(sys.platform!="linux" or not shutil.which("git"),"needs git on Linux")      # Atlas's own image has none
class Line(unittest.TestCase):
    def test_from_the_design_to_the_work(self):
        """The whole way with the pretend AI: a design that the owner accepts, tests that pass on by themselves, and work that has to pass them."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); repo = sample_work.make(d/"one"); (repo/"atlas").mkdir(); shutil.copy(HERE/"test_design.py",repo/"atlas"); (repo/"process").mkdir(); (repo/"process"/"keep").write_text("x"); isolated.git(repo,"add","."); isolated.git(repo,"commit","-qm","x")
            (d/"projects.json").write_text(json.dumps({"one":{"from":str(repo),"folder":str(d/"copies"),"tests":{"unit":[sys.executable,"-B","test_followup.py"],**{k:agents_home.ATLAS["tests"][k] for k in ("design","ticket")}},"protect":["process","atlas","test_followup.py"]}})); (d/"words").write_text("Zebracorp\n")
            with mock.patch.dict(os.environ,ATLAS_PROJECTS=str(d/"projects.json")), stage(d/"atlas",ATLAS_PRIVATE_WORDS=str(d/"words")) as g:
                agents.projects_here.refresh("one"); copy = agents.projects_here.find("one","unit")[0].copy
                g.s.ok("providers/codex/switch",dict(revision=1,enabled=True))
                for a,on in (("architect","claude"),("tester","claude"),("builder","claude"),("checker","codex")): g.s.ok("crew",dict(id=a,name=a.title(),duty="x",part="staff",provider=on)); g.s.ok(f"crew/{a}/switch",dict(revision=1,enabled=True))
                with contextlib.closing(sqlite3.connect(d/"atlas"/"atlas.db")) as db, db: db.execute("INSERT INTO tickets(agent,run,revision,body,state,at) VALUES('po',1,1,?,'proposed',1)",(json.dumps(dict(title="Show the age",notice="a",today="b",checks=["c","e"],unchanged="f",size="large")),))
                g.s.ok("tickets/1/approve",dict(revision=1,agent="builder",project="one",test="unit",architect="architect",design_test="design",tester="tester",tests_test="ticket"))
                l = loop.Loop(g.s,None,g.worker,g.reviewer,["ok","corrected"]); task = lambda id:next(t for t in g.s.ok("overview")["tasks"] if t["id"]==id); id = "ticket-1"
                self.assertEqual(["work","review"],[l.turn()[0] for _ in range(2)]); self.assertEqual("wait",l.turn()[0]); g.s.ok(f"tasks/{id}-design/accept",dict(revision=task(id+"-design")["revision"]))
                self.assertEqual(["work","review"],[l.turn()[0] for _ in range(2)]); self.assertEqual("accepted",task(id+"-tests")["status"]); got = g.s.ok(f"tasks/{id}-tests/attempts/1/result"); self.assertEqual(1,got["exit_code"]); self.assertIn("atlas/test_ticket_1.py",got["diff"]); self.assertNotIn("Pretend design",got["diff"])
                # The first try passes the project's own test and not the one that was written before it. The second is told so.
                self.assertEqual("work",l.turn()[0]); a = [a for a in g.s.ok("overview")["attempts"] if a["task"]==id][-1]; self.assertEqual(("failed","The ticket's tests failed with exit 1"),(a["outcome"],a["evidence"]))
                self.assertIn("atlas/test_ticket_1.py",isolated.git(copy,"ls-tree","-r","--name-only",g.s.ok(f"tasks/{id}/attempts/1/result")["base"])); cmd = l.c.command(task(id),"ok"); self.assertIn("atlas/test_ticket_1.py",[cmd[i+1] for i,x in enumerate(cmd) if x=="--protect"]); self.assertIn("| FAIL: test_the_rule_is_explained",next(x for x in cmd if x.startswith("Do this one job")))

if __name__=="__main__": unittest.main()
