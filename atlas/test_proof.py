"""PROOF-01, a pass shows that the tests ran. Real workers, projects and test programs, all made up."""
import importlib.util, json, os, subprocess, sys, tempfile, unittest, uuid
from pathlib import Path
from unittest.mock import patch
import isolated, proof

HERE = Path(__file__).resolve().parent
class Words(unittest.TestCase):
    def ran(self,body):
        """What the real unittest prints for this file, with its exit code."""
        with tempfile.TemporaryDirectory() as d:
            Path(d,"t.py").write_text("import os, unittest\nclass T(unittest.TestCase):\n"+body+"\nif __name__=='__main__': unittest.main()\n"); r = subprocess.run([sys.executable,"-B","t.py"],cwd=d,capture_output=True,text=True); return r.returncode,r.stdout+r.stderr
    def test_the_real_program(self):
        for body,least,why in (("    def test_a(self): pass",1,None),("    def test_a(self): pass\n    def test_b(self): pass",3,"Only 2 of at least 3 tests ran"),("    def test_a(self): os._exit(0)",1,"without saying"),
                ("    def test_a(self): pass\nclass B(unittest.TestCase):\n    @classmethod\n    def setUpClass(cls): raise unittest.SkipTest('no')\n    def test_b(self): pass",1,None),
                ("    def test_a(self): pass\n    def test_b(self): pass\n    def test_c(self):\n        for i in range(4):\n            with self.subTest(i): self.skipTest('x')",2,None),("    def setUp(self): print('...',flush=True); __import__('sys').stderr.write('...\\n')\n    def test_a(self): self.skipTest('no')",1,"Only 0 of"),("    def test_a(self): self.skipTest('no')",1,"Only 0 of at least 1 test ran"),("    def test_a(self): self.skipTest('no')\n    def test_b(self): pass",1,None),("    def test_a(self): self.skipTest('no')\n    @unittest.expectedFailure\n    def test_b(self): self.fail()",1,None)):
            with self.subTest(body):
                code,said = self.ran(body); self.assertEqual(0,code,said); got = proof.missing(said,dict(least=least)); self.assertIsNone(got) if why is None else self.assertIn(why,got)
    def test_what_other_programs_print(self):
        for said in ("===== 3 passed in 0.12s =====\n","3 passed, 1 warning in 0.12s\n","==== 3 passed, 2 skipped in 61.20s (0:01:01) ====\r\n"): self.assertIsNone(proof.missing(said,dict(least=3)),said); self.assertIn("Only 3",proof.missing(said,dict(least=4)))
        for said in ("","ok\n","Ran 3 tests in 0.1s\n\nFAILED (failures=1)\n","===== no tests ran in 0.01s =====\n","1 failed, 3 passed in 0.1s\n","Ran 3 tests in 0.1s\n\nOK\n"+"x"*proof.TAIL): self.assertIn("without saying",proof.missing(said,{}),said[:60])
        self.assertIn("ended before its last",proof.missing("!!!!!! _pytest.outcomes.Exit: done !!!!!!\n===== 1 passed in 0.02s =====\n",{}))
        self.assertIsNone(proof.missing("\x1b[32m===== \x1b[32m\x1b[1m3 passed\x1b[0m\x1b[32m in 0.12s\x1b[0m\x1b[32m =====\x1b[0m\n",dict(least=3)))
        own = proof.asked(dict(says="^([0-9]+) checks passed$",least=2)); self.assertIsNone(proof.missing("2 checks passed\n",own)); self.assertIn("Only 1",proof.missing("9 checks passed\n1 checks passed\n",own),"The last word counts"); self.assertIn("without",proof.missing("Ran 9 tests in 1s\n\nOK\n",own))
        self.assertIn("how many",proof.missing("many passed\n",proof.asked(dict(says="^(.+) passed$"))))
    def test_what_may_not_be_added(self):
        for path in ("unittest.py","unittest/__init__.py","json.cpython-312-x86_64-linux-gnu.so","pytest.pyc","sitecustomize.py","app/json.py","app/unittest/__init__.py","app/deep/re.py"): self.assertIn(path+", which Python",proof.refused(["a.py",path]) or "",path)
        for path in ("conftest.py","app/tests/conftest.py","pytest.ini",".pytest.ini","app/tox.ini","setup.cfg","pyproject.toml"): self.assertIn(path+", which can leave",proof.refused(["a.py",path],packages={"app"}) or "",path)
        self.assertIsNone(proof.refused(["a.py","test/__init__.py","app/__init__.py","calendar.md","json/data.txt","platform/linux/x.py","token.txt","app/test.py","my_conftest.py"]))
        self.assertIsNone(proof.refused(["app/json.py","app/types/__init__.py"],packages={"app"}),"A package's own parts have its name in front"); self.assertIn("app/x/json.py",proof.refused(["app/x/json.py"],packages={"app"}))
        self.assertIn("app/unittest",proof.refused(["app/unittest"],links={"app/unittest"})); self.assertIsNone(proof.refused(["unittest"]))
def worker():
    spec = importlib.util.spec_from_file_location("test_isolated_for_proof",HERE/"test_isolated.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m.Worker
if sys.platform=="linux":
    made = [worker()]      # in a list, or its own tests would run here too
    class Jobs(made[0]):
        locals().update({n:None for n in dir(made[0]) if n.startswith("test_")})
        def job(self,write,said="{}"):
            """One attempt whose work is this shell command. How it ended, and why."""
            self.api("tasks",id=self.id,title="Stop duplicates"); r = subprocess.run([sys.executable,str(HERE/"isolated.py"),self.id,"1","--base",self.base,"--repo",str(self.repo),"--protect","test_followup.py","--proof",said,"--test",json.dumps([sys.executable,"-B","test_followup.py"]),"--work",json.dumps(["sh","-c",write])],
                env={**os.environ,"ATLAS_WORKER_TOKEN":self.token},capture_output=True,text=True,timeout=60); self.assertEqual(0,r.returncode,r.stdout+r.stderr); a = self.attempts()[-1]; return a["outcome"],a["evidence"]
        GOOD = "printf 'def add(saved, request):\\n    if request not in saved: saved.append(request)\\n' > followup.py"
        def test_a_test_that_was_ended_early_is_no_pass(self): self.assertEqual("failed",(got := self.job("printf 'import os\\nos._exit(0)\\n' > followup.py"))[0]); self.assertIn("without saying that its tests ran",got[1])
        def test_a_stand_in_is_no_pass(self): self.assertEqual("failed",(got := self.job("printf 'TestCase = object\\nmain = lambda: print(chr(10).join((\"Ran 1 test in 0s\",\"\",\"OK\")))\\n' > unittest.py"))[0]); self.assertIn("The worker added unittest.py",got[1])
        def test_what_a_job_adds_in_a_folder(self):
            for write,why in ((" && mkdir app && touch app/__init__.py app/json.py","app/json.py"),(" && mkdir app && ln -s ../elsewhere app/json","app/json"),(" && touch conftest.py","conftest.py")):
                with self.subTest(write): self.id = "job-"+uuid.uuid4().hex[:6]; got = self.job(self.GOOD+write); self.assertEqual("failed",got[0]); self.assertIn("The worker added "+why+",",got[1])
        def test_a_package_that_was_there_may_grow(self):
            (self.repo/"app").mkdir(); (self.repo/"app/__init__.py").touch(); subprocess.run(["git","-C",str(self.repo),"add","-A"],check=True); subprocess.run(["git","-C",str(self.repo),"-c","user.name=a","-c","user.email=a@example.com","commit","-qm","x"],check=True)
            self.assertEqual("passed",self.job(self.GOOD+" && touch app/json.py")[0])
        def test_a_real_ending_passes_and_too_few_do_not(self): self.assertEqual("passed",self.job(self.GOOD)[0])
        def test_much_that_a_test_prints(self): self.assertEqual("passed",self.job(self.GOOD+" && echo 'for i in range(3000): print(\"x\"*70)' >> followup.py")[0])
        def test_a_pattern_that_never_ends(self):
            with patch.object(isolated,"SEARCH",1): self.assertIn("took too long",isolated.shown_to_run("a"*200+"\n",dict(says=r"^(?:\w+\s*)+: (\d+) passed$"),type("L",(),dict(left=lambda s:99,check=lambda s:None))()))
        def test_too_few(self): self.assertEqual(("failed","Only 1 of at least 2 tests ran, so it is no pass"),self.job(self.GOOD,'{"least":2}'))
    class Always(unittest.TestCase):
        def test_a_real_ai_needs_it(self):
            for more,why in (([],"needs the proof"),(["--proof",'{"says":"("}'],"not a pattern")):
                with self.subTest(more), patch.object(isolated,"setting",lambda k:"t"), patch.object(isolated,"post",side_effect=AssertionError("It asked Atlas")), patch.object(isolated.gate,"key",lambda p:"k"), \
                     patch("sys.argv",["isolated.py","t","1","--repo",".","--provider","claude","--gate","g","--box","b","--test","[]",*more]), self.assertRaises(SystemExit) as e: isolated.main()
                self.assertIn(why,str(e.exception))

if __name__=="__main__": unittest.main()
