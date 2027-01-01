"""A project made from the template passes its own checks, and those checks really fail when they should (DEV-03)."""
import os, re, subprocess, sys, tempfile, unittest, urllib.request
from pathlib import Path
import new

OWNERS = "someone@"+"mail-host.com"   # Built from parts, so that this file passes the check for private text.


def run(*command, cwd=None, **more):
    env = {k:v for k,v in os.environ.items() if k!="ATLAS_PRIVATE_WORDS"}
    return subprocess.run(command,cwd=cwd,env={**env,**more},capture_output=True,text=True,encoding="utf8",timeout=120)


def start(folder, kind="--public", name="Trip log", outcome="See what each trip cost", **more):
    return run(sys.executable,"-B",new.__file__,str(folder),"--name",name,"--outcome",outcome,*([kind] if kind else []),**more)


class New(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True); self.addCleanup(folder.cleanup); self.tmp = Path(folder.name).resolve()

    def made(self, kind="--public", **more):
        folder = self.tmp/"trip-log"; done = start(folder,kind,**more)
        self.assertEqual(done.returncode,0,done.stdout+done.stderr)
        return folder

    def check(self, folder, **more): return run(sys.executable,"-B","verify.py",cwd=folder,**more)

    def test_both_kinds_pass_and_hold_what_they_should(self):
        """DEV-17, DEV-19, DEV-20."""
        both = {".gitattributes",".gitignore",".github/pull_request_template.md","AGENTS.md","CLAUDE.md","DESIGN.md","README.md","SPEC.md","app.py","index.html","test_app.py","tools/files.py","tools/private.py","tools/shapes.py","verify.py"}
        for kind,more in (("--public",{".github/workflows/verify.yml",".github/dependabot.yml"}),("--private",set())):
            with self.subTest(kind):
                folder = self.tmp/kind.strip("-"); done = start(folder,kind)
                self.assertEqual(done.returncode,0,done.stdout+done.stderr); self.assertIn("All checks passed",done.stdout)
                self.assertEqual(set(run("git","ls-files",cwd=folder).stdout.split()),both|more)
                self.assertEqual(run("git","status","--porcelain",cwd=folder).stdout,"")
                rules = (folder/"AGENTS.md").read_text("utf8")
                self.assertEqual(kind=="--public","GitHub runs `python verify.py`" in rules); self.assertIn("merging, until the owner changes this line",rules)
                self.assertEqual((folder/"CLAUDE.md").read_text("utf8").splitlines()[3:],["","@AGENTS.md"])
                for name in ("AGENTS.md","README.md","SPEC.md"):
                    for link in re.findall(r"\]\(([^)#:]+)\)",(folder/name).read_text("utf8")): self.assertTrue((folder/link).is_file(),link)

    def test_what_comes_from_atlas(self):
        """DEV-19, DEV-20. The workflow asks for no more than reading."""
        folder = self.made(); atlas = (new.ATLAS/".github/workflows/verify.yml").read_text("utf8"); flow = (folder/".github/workflows/verify.yml").read_text("utf8")
        used = re.findall(r"uses: (.+)",flow); self.assertEqual(len(used),2)
        for action in used: self.assertIn(action,atlas)
        self.assertEqual(re.findall(r"(?m)^permissions:\n((?:  .+\n)+)",flow),["  contents: read\n"]); self.assertIn("- run: python verify.py\n",flow); self.assertNotIn("secrets.",flow)
        directive = (new.ATLAS/"docs/ai/DESIGN.md").read_text("utf8").split("## Cole's directive")[1].strip()
        self.assertTrue((folder/"DESIGN.md").read_text("utf8").endswith(directive+"\n"))

    def test_the_program_starts(self):
        """DEV-17."""
        with subprocess.Popen([sys.executable,"-B","app.py","0"],cwd=self.made(),stdout=subprocess.PIPE,text=True) as program:
            try:
                address = re.search(r"http://[\d.:]+\d",program.stdout.readline())[0]
                with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(address,timeout=10) as answer: self.assertIn("<h1>Trip log</h1>",answer.read().decode())
            finally: program.terminate()

    def test_its_check_fails_when_it_should(self):
        """DEV-18."""
        folder = self.made(); words = self.tmp/"words"; words.write_text("fictional works\n",encoding="utf8")
        cases = [("test_app.py",lambda t:t.replace('"ok"','"no"'),"FAILED (failures=1)"),("test_app.py",lambda t:"","NO TESTS RAN"),
                 ("note.txt",lambda t:"write to "+OWNERS,"note.txt:1 holds an email address"),(OWNERS+".txt",lambda t:"x","a file name holds an email address"),
                 ("note.txt",lambda t:"At Fictional Works","a word from the private list"),("SPEC.md",lambda t:re.sub(r"\*Last.+\n","",t),"SPEC.md does not say when"),("page.html",lambda t:"{{atlas:name}}","page.html still has the blank"),
                 ("tests/test_more.py",lambda t:"import unittest\n","tests/test_more.py would not run"),("trips_test.py",lambda t:"import unittest\n","trips_test.py would not run")]
        for name,change,said in cases:
            with self.subTest(said):
                path = folder/name; path.parent.mkdir(exist_ok=True); before = path.read_text("utf8") if path.exists() else None
                path.write_text(change(before or ""),"utf8",newline="\n"); done = self.check(folder,ATLAS_PRIVATE_WORDS=str(words))
                if before is None: path.unlink()
                else: path.write_text(before,"utf8",newline="\n")
                self.assertEqual(done.returncode,1); self.assertIn(said,done.stdout+done.stderr); self.assertIn("FAILED",done.stdout)
        (folder/"notes.md").write_bytes(b"# Notes\r\n\r\n*Last edited 1 May 2027.*\r\n"); (folder/"list.html").write_text("<li>{{name}}</li>")   # Ordinary work passes.
        done = self.check(folder,ATLAS_PRIVATE_WORDS=str(words)); self.assertEqual(done.returncode,0,done.stdout); self.assertIn("All checks passed",done.stdout)
        with (folder/"test_app.py").open("a") as tests: tests.write("\n"+"@unittest.skip('later')\nclass Later(unittest.TestCase):\n    def test_later(self): pass\n")
        self.assertIn("Passed, but 1 skipped",self.check(folder).stdout)

    def test_refused_and_nothing_made(self):
        """DEV-19, DEV-21."""
        full = self.tmp/"full"; full.mkdir(); (full/"mine.txt").write_text("keep"); run("git","init","-q",str(self.tmp/"other")); (self.tmp/"broken"/".git").mkdir(parents=True)   # Git does not answer for the last one.
        for folder,more,said in ((self.tmp/"a",{"kind":None},"--public"),(self.tmp/"a",{"name":"<b>"},"--name"),(self.tmp/"a",{"outcome":" "},"--outcome"),
                                 (full,{},"already holds something"),(full/"mine.txt",{},"already holds something"),(full/"mine.txt"/"a",{},"is a file"),(self.tmp/"broken"/"a",{},"inside another repository"),(self.tmp/"other"/"deep"/"a",{},"inside another repository")):
            with self.subTest(said,folder=folder.name):
                done = start(folder,**more); self.assertNotEqual(done.returncode,0); self.assertIn(said,done.stderr)
        self.assertEqual({p.name for p in self.tmp.iterdir()},{"full","other","broken"}); self.assertEqual([p.name for p in full.iterdir()],["mine.txt"]); self.assertEqual([p.name for p in (self.tmp/"other").iterdir()],[".git"])

    def test_private_text_in_the_outcome_is_not_committed(self):
        """DEV-21."""
        folder = self.tmp/"a"; done = start(folder,outcome="Write to "+OWNERS)
        self.assertEqual(done.returncode,1); self.assertIn("nothing was committed",done.stderr); self.assertNotEqual(run("git","rev-parse","HEAD",cwd=folder).returncode,0)

    def test_the_owners_address_stays_out(self):
        """DEV-22."""
        config = self.tmp/"config"; ignored = self.tmp/"ignored"; ignored.write_text("CLAUDE.md\n.github/\n"); config.write_text(f"[user]\n\tname = Someone\n\temail = {OWNERS}\n[author]\n\temail = {OWNERS}\n[core]\n\texcludesFile = {ignored.as_posix()}\n")
        theirs = {"GIT_CONFIG_GLOBAL":str(config)}
        folder = self.made(**theirs,GIT_AUTHOR_EMAIL=OWNERS,GIT_COMMITTER_EMAIL=OWNERS)
        run("git","commit","-q","--allow-empty","-m","later",cwd=folder,**theirs)
        self.assertEqual(run("git","log","--format=%an %ae %cn %ce",cwd=folder).stdout.splitlines(),["Claude noreply@anthropic.com Claude noreply@anthropic.com"]*2)
        self.assertIn(".github/workflows/verify.yml",run("git","ls-files",cwd=folder).stdout)   # Also when this computer ignores such files.
        self.assertEqual(run("git","remote",cwd=folder).stdout,"")

    def test_the_next_steps_are_written(self):
        """DEV-23."""
        text = (new.ATLAS/"docs/ai/setup/template.md").read_text("utf8")
        for said in ("github.com/new","git push -u origin main","status check named `verify`","HOST.md#8-show-your-real-pull-requests"): self.assertIn(said,text)


if __name__=="__main__": unittest.main()
