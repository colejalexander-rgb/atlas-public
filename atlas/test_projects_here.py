"""TEAM-3 and TEAM-4 on the worker's computer: what the names of a project and a test mean, and how a copy is made."""
import json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import isolated, projects_here as here, sample_work

class Projects(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.d = Path(d.name); self.file = self.d/"projects.json"
        p = patch.dict(os.environ,{"ATLAS_PROJECTS":str(self.file)}); p.start(); self.addCleanup(p.stop)
        self.row = {"from":str(self.d/"source"),"folder":str(self.d/"copies"),"tests":{"unit":["python3","-B","test_followup.py"]},"protect":["test_followup.py"]}
    def put(self,**more): self.file.write_text(json.dumps({"sample":{**self.row,**more}}))
    def why(self,name="sample",test="unit"):
        with self.assertRaises(here.Unknown) as e: here.find(name,test)
        return str(e.exception)
    def test_an_unknown_name_says_what_is_missing(self):
        self.assertIn("cannot be read",self.why()); self.put()
        self.assertIn("other is not set up",self.why("other")); self.assertIn("no test called slow",self.why(test="slow")); self.assertIn("no copy on this computer yet",self.why()); self.put(copy=str(self.d/"gone")); self.assertIn("no copy",self.why())
        with patch.dict(os.environ,{"ATLAS_PROJECTS":""}): self.assertIn("Set ATLAS_PROJECTS",self.why())
    def test_a_list_that_is_not_right_starts_nothing(self):
        for bad in ({"from":""},{"from":"--upload-pack=x"},{"from":"ext::sh -c x"},{"folder":"copies"},{"copy":"copies/x"},{"branch":"--x"},{"branch":"a..b"},{"tests":{}},{"tests":{"unit":"python3"}},{"tests":{"unit":[]}},{"tests":{"Unit":["x"]}},{"tests":{"unit":["a\0"]}},
                    {"protect":[]},{"protect":None},{"protect":["../x"]},{"protect":["/etc"]},{"protect":"tests"},{"more":1}):
            with self.subTest(bad): self.put(**bad); self.why()
        for text in ("","[]","{","["*5000): self.file.write_text(text); self.why()
        self.file.write_text(json.dumps({"sample":[]})); self.why()
    @unittest.skipIf(sys.platform=="win32" or not shutil.which("git"),"needs git on Linux")
    def test_a_copy_has_no_way_back_to_its_source_and_an_older_one_stays(self):
        source = sample_work.make(self.d/"source"); self.put()
        run = lambda *a:subprocess.run(["git","-C",str(source),"-c","user.name=S","-c","user.email=s@example.invalid",*a],check=True,capture_output=True)
        first,new = here.refresh("sample"); self.assertTrue(new); isolated.usable(first.copy); self.assertEqual(isolated.git(first.copy,"remote").strip(),"")
        found,command = here.find("sample","unit"); self.assertEqual((found.copy,command,found.protect),(first.copy,["python3","-B","test_followup.py"],("test_followup.py",)))
        self.assertEqual(here.refresh("sample")[1],False); (first.copy/"kept.txt").write_text("a result"); 
        (source/"more.txt").write_text("x"); run("add","."); run("commit","-qm","More")
        second,new = here.refresh("sample"); self.assertTrue(new and second.copy!=first.copy); self.assertTrue((second.copy/"more.txt").exists()); self.assertEqual((first.copy/"kept.txt").read_text(),"a result")
        self.assertEqual(sorted(p.name for p in (self.d/"copies").iterdir()),sorted(p.copy.name for p in (first,second))); self.assertEqual(json.loads(self.file.read_text())["sample"]["from"],self.row["from"])
        self.put(**{"from":str(self.d/"nowhere")+"?token=made-up"})
        with self.assertRaises(here.Unknown) as e: here.refresh("sample")
        self.assertNotIn("token",str(e.exception))
        r = subprocess.run([sys.executable,str(Path(here.__file__)),"list"],capture_output=True,text=True); self.assertIn("sample: tests unit. No copy yet",r.stdout)

if __name__=="__main__": unittest.main()
