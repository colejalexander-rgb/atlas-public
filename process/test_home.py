"""HOME-01. The checklist stays complete, its links work, and its first step survives a missing prerequisite."""
import copy
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEXT = (ROOT/"docs/human/HOME.md").read_text(encoding="utf8")
FIELDS = ["Who","Before","Do","See","Record","Stop if","Go back","Resume"]


def steps():
    return {title:body for title,body in re.findall(r"(?ms)^### (.+?)\n(.*?)(?=^##|\Z)",TEXT)}


def anchor(heading):
    return re.sub(r"[^\w\- ]","",heading.strip().lower()).replace(" ","-")


class Checklist(unittest.TestCase):
    def test_every_step_has_every_field(self):
        found = steps()
        self.assertEqual([t.split(".")[0] for t in found],[*"123456789","A","B","C"])
        for title,body in found.items():
            with self.subTest(title):
                self.assertEqual(FIELDS,re.findall(r"(?m)^- \*\*(.+?):\*\* \S",body))

    def test_the_order_protects_data(self):
        order = list(steps())
        gates = [t for t in order if "hard gate" in t]
        self.assertEqual(["2","4","7"],[t[0] for t in gates])
        place = {word:next(i for i,t in enumerate(order) if word in t) for word in ("Save what","Docker","Private access","Install Atlas","sleep, restart","backup checks","Move one app","Observe")}
        self.assertEqual(sorted(place.values()),list(place.values()))
        self.assertNotIn("erases","".join(steps().values()),"The desktop route wipes no computer")
        self.assertNotRegex("".join(steps().values()),r"down -v|volume rm|prune|--force")

    def test_links_and_headings_exist(self):
        for page in ("docs/human/HOME.md","docs/ai/HOST.md","README.md"):
            for target in re.findall(r"\]\((?!https?:)([^)]+)\)",(ROOT/page).read_text(encoding="utf8")):
                name,_,part = target.partition("#")
                path = (ROOT/page).parent/name if name else ROOT/page
                if not path.exists() and not (ROOT/".git").exists():
                    continue   # verify.py unpacks only some of the root files
                with self.subTest(page=page,target=target):
                    self.assertTrue(path.exists())
                    if part:
                        self.assertIn(part,[anchor(h) for h in re.findall(r"(?m)^#+ (.+)$",path.read_text(encoding="utf8"))])

    def test_no_page_asks_for_hosted_ci_or_another_order(self):
        host = (ROOT/"docs/ai/HOST.md").read_text(encoding="utf8")
        self.assertNotIn("a real CI pass",host)
        for page in ("docs/ai/HOST.md","docs/ai/setup/SETUP.md","README.md","docs/ai/atlas.md"):
            self.assertIn("HOME.md",(ROOT/page).read_text(encoding="utf8"),page)

    def test_first_step_with_a_missing_prerequisite_then_a_restart(self):
        """What step 1 says without Docker, after Docker, and when run once more."""
        facts = json.loads((ROOT/"install/sample-facts.json").read_text(encoding="utf8"))
        def run(f):
            done = subprocess.run([sys.executable,"-I","-B",str(ROOT/"install/plan.py"),"-"],input=json.dumps(f),capture_output=True,text=True)
            return done.returncode,json.loads(done.stdout)
        without = copy.deepcopy(facts)
        without["tools"]["docker"] = dict(present=False,version=None)
        code,plan = run(without)
        self.assertEqual((10,False,"docker"),(code,plan["ready"],plan["first"]))
        self.assertIn("run the same command again",plan["after"])
        self.assertEqual([(0,True),(0,True)],[(c,p["ready"]) for c,p in (run(facts),run(facts))])

    @unittest.skipUnless(shutil.which("git"),"needs git")
    def test_a_windows_checkout_keeps_scripts_that_linux_can_run(self):
        """readiness.sh may be copied from Windows to a Linux computer, and Docker builds from the desktop's copy."""
        with tempfile.TemporaryDirectory() as d:
            def git(*a): subprocess.run(["git","-C",d,"-c","core.autocrlf=true","-c","core.safecrlf=false",*a],check=True,capture_output=True)
            git("init","-q")
            for name in (".gitattributes","linux/readiness.sh"):
                shutil.copy(ROOT/name,Path(d)/Path(name).name)
            git("add",".")
            (Path(d)/"readiness.sh").unlink()
            git("checkout","--","readiness.sh")
            self.assertNotIn(b"\r",(Path(d)/"readiness.sh").read_bytes())

    def test_guides_never_replace_a_saved_secret(self):
        """Making .env again would lose the owner token."""
        for page in ("docs/ai/HOST.md","docs/ai/setup/SETUP.md"):
            made = re.findall(r"(?m)^ +\(umask 077;(.+)> \.env\)$",(ROOT/page).read_text(encoding="utf8"))
            self.assertEqual([True],[line.startswith(" set -C;") for line in made],page)


if __name__ == "__main__":
    unittest.main()
