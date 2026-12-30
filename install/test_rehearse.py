"""INSTALL-3 and INSTALL-4: the rehearsal runs, reports honestly and cannot reach real data."""
import json, os, re, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
def run(**env):
    r = subprocess.run([sys.executable,"-B",str(HERE/"rehearse.py")],capture_output=True,text=True,timeout=110,env={**os.environ,**env})
    return r,json.loads(r.stdout) if r.stdout else {}

@unittest.skipUnless(os.name=="posix","Linux only")
class Rehearsal(unittest.TestCase):
    @unittest.skipUnless(shutil.which("restic"),"restic is not installed")
    def test_every_step_passes_and_nothing_is_left(self):
        with tempfile.TemporaryDirectory() as d:
            r,found = run(TMPDIR=d)
            self.assertEqual((r.returncode,found["failed"]),(0,0),r.stdout+r.stderr); self.assertGreaterEqual(found["passed"],15)
            self.assertEqual([p.name for p in Path(d).iterdir() if p.name.startswith("atlas-rehearsal")],[])
        steps = {s["step"] for s in found["steps"]}
        for want in ("Restore from the copy and the password alone","Data newer than its backup stops the install","A failure after the new release starts","Repeat 1 changes nothing","Repeat 2 changes nothing"): self.assertIn(want,steps)
        self.assertTrue(any("Windows" in x for x in found["pending"]))
    def test_a_missing_tool_is_pending_and_never_passed(self):
        with tempfile.TemporaryDirectory() as d:
            r,found = run(PATH=d)
            self.assertEqual((r.returncode,found["passed"],found["steps"]),(0,0,[]))
            self.assertEqual(len([x for x in found["pending"] if "not installed" in x]),2)
    def test_a_wrong_answer_fails_the_step(self):
        sys.path.insert(0,str(HERE)); import rehearse
        with tempfile.TemporaryDirectory() as d:
            h = rehearse.Home(d)
            self.assertTrue(h.step("same",1,lambda: 1)); self.assertFalse(h.step("differs",1,lambda: 2)); self.assertFalse(h.step("stops",1,lambda: 1/0))
            self.assertEqual([s["result"] for s in h.log],["passed","failed","failed"])
    def test_no_way_to_name_real_data_or_remove_a_volume(self):
        for f in HERE.glob("*.p*"):
            if f.name.startswith("test_") or f.suffix not in (".py",".ps1"): continue
            self.assertNotRegex(f.read_text(encoding="utf-8"),r"volume['\", ]+(rm|remove|prune)|--volumes|down['\", ]+-v|system['\", ]+prune",f.name)
        self.assertEqual(re.findall(r'add_argument\("([^"]+)"',(HERE/"rehearse.py").read_text()),["--image"])

if __name__=="__main__": unittest.main()
