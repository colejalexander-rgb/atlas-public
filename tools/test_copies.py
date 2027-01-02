"""ARCH-3. Copied files stay equal, new copies are declared, and the image holds what Atlas reads."""
import importlib.util, json, os, posixpath, re, shutil, subprocess, sys, tempfile, unittest
from fnmatch import fnmatch
from pathlib import Path
import copies

ROOT = copies.ROOT
ASK = """
import json,os,sys
os.environ.update(ATLAS_DB=sys.argv[1]+'/t.db',ATLAS_OWNER_TOKEN='image-layout-owner-'*3)
from fastapi.testclient import TestClient
import app
c=TestClient(app.app,base_url='http://localhost',headers={'Authorization':'Bearer '+os.environ['ATLAS_OWNER_TOKEN']})
got=[(p,c.get(p).status_code) for p in ('/','/v1/overview','/v1/apps','/v1/samples')]
import app_notes
got+=[('no page for '+a,0) for a in app_notes.APPS if not c.get('/v1/app-notes/'+a).json()['text']]
print(json.dumps(got))
"""


class Copies(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        for n,(copy,original) in enumerate(copies.COPIES.items()):
            for name in (copy,original):
                (self.root/name).parent.mkdir(parents=True,exist_ok=True)
                (self.root/name).write_text(f"file {n}")

    def test_a_changed_copy_is_named_and_refreshed(self):
        self.assertEqual([],copies.differences(self.root))
        (self.root/"apps/jobs/report.py").write_text("new")
        found = copies.differences(self.root)
        self.assertEqual(1,len(found))
        self.assertIn("atlas/adapters/jobsearch/report.py differs from apps/jobs/report.py",found[0])
        copies.write(self.root)
        self.assertEqual([],copies.differences(self.root))
        self.assertEqual("new",(self.root/"atlas/adapters/jobsearch/report.py").read_text())

    def test_a_missing_copy_and_an_undeclared_one_fail(self):
        (self.root/"apps/bridge/finance.py").unlink()
        self.assertEqual(["apps/bridge/finance.py is missing"],copies.differences(self.root))
        copies.write(self.root)
        (self.root/"apps/jobs/README.md").write_text("same")
        (self.root/"atlas/adapters/jobsearch/README.md").write_text("same")
        self.assertEqual(["apps/jobs/README.md and atlas/adapters/jobsearch/README.md are identical. Remove one, or declare it in tools/copies.py"],
                         copies.differences(self.root))

    def test_a_third_copy_of_a_declared_file_fails(self):
        shutil.copy(self.root/"apps/jobs/report.py",self.root/"apps/finance/report.py")
        self.assertEqual(1,len(copies.differences(self.root)))


class Repository(unittest.TestCase):
    # Apart from the class above, whose sample files can sit inside the folder that verify.py unpacks.
    def test_it_is_clean(self):
        self.assertEqual([],copies.differences())


class Image(unittest.TestCase):
    """The layout atlas/Dockerfile makes, without building it."""
    def lay_out(self, folder, dockerfile=None):
        allowed = [l[1:] for l in (ROOT/".dockerignore").read_text(encoding="utf8").split() if l.startswith("!") and not l.endswith("/")]
        self.assertEqual("**",(ROOT/".dockerignore").read_text(encoding="utf8").split()[0])
        place = "/"
        text = dockerfile or (ROOT/"atlas/Dockerfile").read_text(encoding="utf8")
        # Only the last stage is the image. An earlier one hands it the count of lines, which nothing needs to start.
        for line in text[text.rindex("\nFROM "):].splitlines():
            if line.startswith("WORKDIR "):
                place = line.split()[1]
            if not line.startswith("COPY ") or line.startswith("COPY --from="):
                continue
            *sources,target = line.split()[1:]
            to = Path(folder)/posixpath.normpath(posixpath.join(place,target)).lstrip("/")
            self.assertTrue(to.resolve().is_relative_to(Path(folder).resolve()),to)
            to.mkdir(parents=True,exist_ok=True)
            for source in sources:
                hits = sorted(ROOT.glob(source))
                self.assertTrue(hits,source)
                for hit in hits:
                    for f in ([hit] if hit.is_file() else [p for p in hit.rglob("*") if p.is_file()]):
                        name = f.relative_to(ROOT).as_posix()
                        if any(fnmatch(name,p) and name.count("/")==p.count("/") for p in allowed):
                            out = to/(f.name if hit.is_file() else f.relative_to(hit))
                            out.parent.mkdir(parents=True,exist_ok=True)
                            shutil.copy(f,out)
        return Path(folder)/"srv/atlas"

    def answers(self, folder, dockerfile=None):
        with tempfile.TemporaryDirectory() as data:
            done = subprocess.run([sys.executable,"-B","-W","ignore","-c",ASK,data],cwd=self.lay_out(folder,dockerfile),capture_output=True,text=True,
                                  env={k:v for k,v in os.environ.items() if not k.startswith(("ATLAS_","RELAY_"))})
        return json.loads(done.stdout) if done.returncode==0 else done.stderr

    def test_the_build_is_sent_only_named_files(self):
        """A line that lets a folder through sends everything in it to the build, the owner's .env too."""
        git = {".git/HEAD",".git/objects",".git/refs",".git/packed-refs",".git/shallow"}   # History alone, to count lines.
        let = [l[1:] for l in (ROOT/".dockerignore").read_text(encoding="utf8").splitlines() if l.startswith("!")]
        named = lambda l: not l.endswith("/") and "." in posixpath.basename(l) and not posixpath.basename(l).startswith(".")
        self.assertEqual([],[l for l in let if l not in git and not named(l)])

    def test_a_folder_copied_whole_arrives_whole(self):
        """Atlas reads some of these files while it runs, so one that is not named would go missing in the image alone."""
        let = [l[1:] for l in (ROOT/".dockerignore").read_text(encoding="utf8").splitlines() if l.startswith("!")]
        held = [p.relative_to(ROOT).as_posix() for folder in ("adapters","page") for p in (ROOT/"atlas"/folder).rglob("*") if p.is_file() and "__pycache__" not in p.parts]
        self.assertIn("atlas/adapters/jobsearch/example_searches.json",held)
        self.assertEqual([],[n for n in held if not any(fnmatch(n,p) and n.count("/")==p.count("/") for p in let)])

    @unittest.skipUnless(importlib.util.find_spec("fastapi") and importlib.util.find_spec("httpx"),"Atlas's packages are not installed")
    def test_atlas_answers_with_only_what_the_image_holds(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual([["/",200],["/v1/overview",200],["/v1/apps",200],["/v1/samples",200]],self.answers(d))
        without = re.sub("apps/finance/bills.py ","",(ROOT/"atlas/Dockerfile").read_text(encoding="utf8"))
        with tempfile.TemporaryDirectory() as d:
            self.assertIn("bills.py",self.answers(d,without))


class Looks(unittest.TestCase):
    """DESIGN.md: the pages that open on their own use Atlas's colors, both themes and 6px corners."""
    def test_the_standalone_pages_match_atlas(self):
        style = lambda text: "".join(re.findall(r"<style>(.*?)</style>",text,re.S)).lower()
        atlas = "".join(p.read_text(encoding="utf8") for p in sorted((ROOT/"atlas/page/style").glob("*.css"))).lower()
        known = set(re.findall(r"#[0-9a-f]{3,6}\b",atlas))
        for page in ("apps/gigcheck/template.html","apps/gigcheck/GigCheck-Lab.html","apps/finance/finance-demo.html","home/monitoring/dashboard.html"):
            css = style((ROOT/page).read_text(encoding="utf8"))
            with self.subTest(page):
                self.assertEqual(set(),set(re.findall(r"#[0-9a-f]{3,6}\b",css))-known,"a color Atlas does not use")
                self.assertTrue("prefers-color-scheme:light" in css or ":root.light" in css,"no light theme")
                self.assertLessEqual({int(n) for n in re.findall(r"border-radius:(\d+)px",css)},{4,6})


if __name__ == "__main__":
    unittest.main()
