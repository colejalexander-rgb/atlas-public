"""TEAM-3 and TEAM-4 on the worker's computer: what the names of a project and a test mean, and how a copy is made."""
import json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import agents, isolated, projects_here as here, sample_work

class Projects(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.d = Path(d.name); self.file = self.d/"projects.json"
        p = patch.dict(os.environ,{"ATLAS_PROJECTS":str(self.file)}); p.start(); self.addCleanup(p.stop); p = patch.object(here,"PAUSE",0); p.start(); self.addCleanup(p.stop)
        self.row = {"from":str(self.d/"source"),"folder":str(self.d/"copies"),"tests":{"unit":["python3","-B","test_followup.py"]},"protect":["test_followup.py"]}
    def put(self,**more): self.file.write_text(json.dumps({"sample":{**self.row,**more}}))
    def why(self,name="sample",test="unit"):
        with self.assertRaises(here.Unknown) as e: here.find(name,test)
        return str(e.exception)
    def test_an_unknown_name_says_what_is_missing(self):
        self.assertIn("cannot be read",self.why()); self.put()
        self.assertIn("other is not set up",self.why("other")); self.assertIn("no test called slow",self.why(test="slow")); self.assertIn("no copy on this computer yet",self.why()); self.put(copy=str(self.d/"gone")); self.assertIn("no copy",self.why())
        with patch.dict(os.environ,{"ATLAS_PROJECTS":""}): self.assertIn("Set ATLAS_PROJECTS",self.why())
    @unittest.skipIf(sys.platform=="win32" or not shutil.which("git"),"needs git on Linux")
    def test_what_a_killed_refresh_left_goes_after_a_day(self):
        sample_work.make(self.d/"source"); self.put()
        old,new = self.d/"copies/.making-old",self.d/"copies/.making-new"
        old.mkdir(parents=True); new.mkdir(); os.utime(old,(0,0)); here.refresh("sample")
        self.assertEqual((False,True),(old.exists(),new.exists()))
    def test_a_list_that_is_not_right_starts_nothing(self):
        for bad in ({"from":""},{"from":"--upload-pack=x"},{"from":"ext::sh -c x"},{"folder":"copies"},{"copy":"copies/x"},{"branch":"--x"},{"branch":"a..b"},{"tests":{}},{"tests":{"unit":"python3"}},{"tests":{"unit":[]}},{"tests":{"Unit":["x"]}},{"tests":{"unit":["a\0"]}},
                    {"protect":[]},{"protect":None},{"protect":["../x"]},{"protect":["/etc"]},{"protect":["*"]},{"protect":[":(exclude)x"]},{"protect":"tests"},{"named":"test_*.py"},{"named":["*"]},{"named":[""]},{"named":["a/test_*.py"]},{"named":["**"]},{"named":[1]},{"named":["[ab].py"]},{"more":1},{"proof":[]},{"proof":{"other":{}}},{"proof":{"unit":{"says":"("}}},{"proof":{"unit":{"says":"ran"}}},{"proof":{"unit":{"says":"(x*)"}}},{"proof":{"unit":{"least":0}}},{"proof":{"unit":{"least":True}}},{"proof":{"unit":{"more":1}}},{"proof":{"unit":None}}):
            with self.subTest(bad): self.put(**bad); self.why()
        for text in ("","[]","{","["*5000): self.file.write_text(text); self.why()
        self.file.write_text(json.dumps({"sample":[]})); self.why()
    @unittest.skipIf(sys.platform=="win32" or not shutil.which("git"),"needs git on Linux")
    def test_nothing_is_copied_while_the_copy_is_the_newest_and_whole(self):
        source = sample_work.make(self.d/"source"); self.put(); first,_ = here.refresh("sample"); real,asked = subprocess.run,[]
        def run(cmd,**kw): asked.append(cmd); return real(cmd,**kw)
        with patch.object(here.subprocess,"run",run): p,new = here.refresh("sample"); self.assertEqual((first.copy,False),(p.copy,new)); self.assertFalse([c for c in asked if "clone" in c])
        self.put(copy=str(first.copy),protect=["nowhere.py"])      # what the list protects is looked at each time
        with self.assertRaisesRegex(here.Unknown,"has no nowhere.py"): here.refresh("sample")
        self.put(copy=str(first.copy),branch="none")
        with self.assertRaisesRegex(here.Unknown,"could not be copied"): here.refresh("sample")
    @unittest.skipIf(sys.platform=="win32" or not shutil.which("git"),"needs git on Linux")
    def test_a_copy_that_git_cannot_read_stops_only_its_own_jobs(self):
        """The loop asks this about every open job before it takes one. Anything but Unknown would end its whole look."""
        sample_work.make(self.d/"source"); self.put(named=["test_*.py"]); copy = here.refresh("sample")[0].copy; here.find("sample","unit"); (copy/".git"/"HEAD").write_bytes(b"")
        self.assertIn("The copy of sample on this computer cannot be read",self.why()); c = agents.Coordinator(None,None,"w","r",["ok"]); self.assertIn("cannot be read",c.lacks(dict(id="a",project="sample",test="unit")))
    @unittest.skipIf(sys.platform=="win32" or not shutil.which("git"),"needs git on Linux")
    def test_a_damaged_copy_is_replaced_and_what_can_be_read_comes_along(self):
        sample_work.make(self.d/"source"); self.put(); git = isolated.git
        def objects(c):
            for x in (c/".git/objects").rglob("*"):
                if x.is_file(): x.chmod(0o600); x.write_bytes(b"")
        empty = lambda at:lambda c:(c/at).write_bytes(b"")
        for name,harm,kept in (("HEAD",empty(".git/HEAD"),False),("index",empty(".git/index"),True),("settings",empty(".git/config"),True),("file",empty("test_followup.py"),True),("branch",lambda c:(c/".git/refs/heads"/git(c,"branch","--show-current").strip()).write_bytes(b""),True),("one result",empty(".git/refs/heads/atlas/b-1"),True),("history",objects,True)):
            with self.subTest(name):
                old = here.refresh("sample")[0].copy; git(old,"branch","atlas/a-1"); git(old,"branch","atlas/b-1"); start = here.commit(old); harm(old); p,new = here.refresh("sample")
                self.assertTrue(new and p.copy!=old and old.exists()); self.assertEqual(start,here.commit(p.copy)); self.assertEqual("atlas/a-1" if kept else "",git(p.copy,"branch","--list","atlas/a-1").strip()); self.assertEqual((p.copy,False),(lambda r:(r[0].copy,r[1]))(here.refresh("sample")))
                here.find("sample","unit"); git(p.copy,"worktree","add","-q","--detach",str(self.d/"job"),start); git(p.copy,"worktree","remove","--force",str(self.d/"job"))
                for b in ("a-1","b-1"): git(p.copy,"branch","-D","atlas/"+b,check=False)
    @unittest.skipIf(sys.platform=="win32" or not shutil.which("git"),"needs git on Linux")
    def test_an_odd_file_in_a_result_and_a_bad_disk_do_not_pile_up_copies(self):
        source = sample_work.make(self.d/"source"); self.put(); copy = here.refresh("sample")[0].copy; git = isolated.git; base = here.commit(copy)
        url = '[submodule "a"]\n path = %s\n url = %s\n'
        for n,(name,text) in enumerate(((".gitattributes","* "+"x"*3000),(".gitmodules",url%("a","-x")),(".gitmodules",url%("a",'"-u\\nmore"')),(".gitmodules",url%('"-a\\nb"',"x")),(".gitmodules",url%("a","-u\u2028x")),(".gitmodules/a","x"),(".gitattributes/a","x"),(".gitmodules","[broken"))):
            tree = self.d/f"tree{n}"; git(copy,"worktree","add","-q","--detach",str(tree),base); (tree/name).parent.mkdir(exist_ok=True); (tree/name).write_text(text); isolated.record(copy,tree,base,f"atlas/odd-{n}","Odd",self.d); git(copy,"worktree","remove","--force",str(tree))
            if n<6:
                with self.assertRaises(isolated.Ended): git(copy,"fsck","--no-dangling")      # so Git does complain
            self.assertEqual((copy,False),(lambda r:(r[0].copy,r[1]))(here.refresh("sample")))
        for n,name in enumerate((".gitmodules",".gitattributes")):      # a repository of its own in a folder of that name
            tree = self.d/f"nest{n}"; git(copy,"worktree","add","-q","--detach",str(tree),base); (tree/name).mkdir()
            for a in (("init","-q"),("commit","-q","--allow-empty","-m","x")): subprocess.run(["git","-C",str(tree/name),"-c","user.name=S","-c","user.email=s@example.invalid",*a],check=True)
            isolated.record(copy,tree,base,f"atlas/nest-{n}","Nest",self.d); git(copy,"worktree","remove","--force",str(tree))
            with self.assertRaises(isolated.Ended): git(copy,"fsck","--no-dangling")
            self.assertEqual((copy,False),(lambda r:(r[0].copy,r[1]))(here.refresh("sample")))
        # A lost file beside them still counts, also a .gitmodules.
        at = git(copy,"rev-parse","atlas/odd-1:.gitmodules").strip(); lost = copy/".git/objects"/at[:2]/at[2:]; held = lost.read_bytes(); lost.unlink(); self.assertFalse(here.whole(copy,base)); lost.write_bytes(held); self.assertTrue(here.whole(copy,base))
        tree = self.d/"tree"; git(copy,"worktree","add","-q","--detach",str(tree),base); (tree/"own.txt").write_text("own"); at = isolated.record(copy,tree,base,"atlas/own-1","Own",self.d)[0]; git(copy,"worktree","remove","--force",str(tree)); at = git(copy,"rev-parse",at+":own.txt").strip()
        lost = copy/".git/objects"/at[:2]/at[2:]; held = lost.read_bytes(); lost.unlink(); self.assertFalse(here.whole(copy,base)); lost.write_bytes(held); self.assertTrue(here.whole(copy,base))
        (source/"more.txt").write_text("x"); subprocess.run(["git","-C",str(source),"add","."],check=True); subprocess.run(["git","-C",str(source),"-c","user.name=S","-c","user.email=s@example.invalid","commit","-qm","More"],check=True)
        sound = lambda c:c.name!="copy"      # the disk spoils each new one
        with patch.object(here,"sound",sound):
            for _ in range(2):
                with self.assertRaisesRegex(here.Unknown,"Look at the disk"): here.refresh("sample")
        self.assertEqual([copy.name],[p.name for p in copy.parent.iterdir()]); self.assertEqual(str(copy),json.loads(self.file.read_text())["sample"]["copy"])
        looks = iter((False,True))      # a job began just then
        with patch.object(here,"sound",lambda c:next(looks)): self.assertTrue(here.whole(copy,base))
    @unittest.skipIf(sys.platform=="win32" or not shutil.which("git"),"needs git on Linux")
    def test_a_copy_has_no_way_back_to_its_source_and_an_older_one_stays(self):
        source = sample_work.make(self.d/"source"); self.put()
        run = lambda *a:subprocess.run(["git","-C",str(source),"-c","user.name=S","-c","user.email=s@example.invalid",*a],check=True,capture_output=True)
        first,new = here.refresh("sample"); self.assertTrue(new); isolated.usable(first.copy); self.assertEqual(isolated.git(first.copy,"remote").strip(),"")
        found,command,shows = here.find("sample","unit"); self.assertEqual({},shows); self.assertEqual((found.copy,command,found.protect),(first.copy,["python3","-B","test_followup.py"],("test_followup.py",)))
        self.assertEqual(here.refresh("sample")[1],False); (first.copy/"kept.txt").write_text("a result"); isolated.git(first.copy,"branch","atlas/one-1")
        (source/"more.txt").write_text("x"); run("add","."); run("commit","-qm","More")
        second,new = here.refresh("sample"); self.assertTrue(new and second.copy!=first.copy); self.assertTrue((second.copy/"more.txt").exists()); self.assertEqual(isolated.git(second.copy,"rev-parse","atlas/one-1").strip(),here.commit(first.copy)); self.assertEqual(isolated.git(second.copy,"remote").strip(),""); self.assertEqual((first.copy/"kept.txt").read_text(),"a result")
        self.assertEqual(sorted(p.name for p in (self.d/"copies").iterdir()),sorted(p.copy.name for p in (first,second))); self.assertEqual(json.loads(self.file.read_text())["sample"]["from"],self.row["from"])
        self.put(**{"from":str(self.d/"nowhere")+"?token=made-up"})
        with self.assertRaises(here.Unknown) as e: here.refresh("sample")
        self.assertNotIn("token",str(e.exception))
        r = subprocess.run([sys.executable,str(Path(here.__file__)),"list"],capture_output=True,text=True); self.assertIn("sample: tests unit. No copy yet",r.stdout)

    @unittest.skipIf(sys.platform=="win32" or not shutil.which("git"),"needs git on Linux")
    def test_the_source_and_the_list_stay_private(self):
        source = sample_work.make(self.d/"source"); self.put(**{"from":f"file://{source}"}); self.file.chmod(0o600); real = self.d/"real.json"; self.file.rename(real); self.file.symlink_to(real)
        p,_ = here.refresh("sample"); self.assertEqual(real.stat().st_mode&0o777,0o600); self.assertTrue(self.file.is_symlink()); self.assertEqual(json.loads(real.read_text())["sample"]["copy"],str(p.copy))
        self.assertFalse([f for f in (p.copy/".git").rglob("*") if f.is_file() and str(source).encode() in f.read_bytes()])
        self.assertEqual(sorted(f.name for f in self.d.iterdir()),["copies","projects.json","real.json","source"])
        with patch.object(here.subprocess,"run",side_effect=subprocess.TimeoutExpired(["git","https://bob:made-up@x"],1)), self.assertRaises(here.Unknown) as e: here.refresh("sample")
        self.assertNotIn("made-up",str(e.exception))
    @unittest.skipIf(sys.platform=="win32" or not shutil.which("git"),"needs git on Linux")
    def test_a_copy_that_moved_on_is_not_used_again(self):
        sample_work.make(self.d/"source"); self.put(); first,_ = here.refresh("sample"); start = here.commit(first.copy)
        subprocess.run(["git","-C",str(first.copy),"-c","user.name=S","-c","user.email=s@example.invalid","commit","-q","--allow-empty","-m","x"],check=True)
        second,new = here.refresh("sample"); self.assertTrue(new); self.assertNotEqual(second.copy,first.copy); self.assertEqual(here.commit(second.copy),start); self.assertEqual(here.refresh("sample")[0].copy,second.copy)
        self.put(protect=["gone.py"])
        with self.assertRaisesRegex(here.Unknown,"protects nothing"): here.refresh("sample")
        # The list is newer than the copy, and the refresh failed. What the copy has in place of gone.py is protected by nothing, so no job starts.
        said = json.loads(self.file.read_text()); said["sample"]["copy"] = str(second.copy); self.file.write_text(json.dumps(said))
        with self.assertRaisesRegex(here.Unknown,"it has no gone.py"): here.find("sample","unit")
        said["sample"]["protect"] = self.row["protect"]; self.file.write_text(json.dumps(said)); self.assertEqual(second.copy,here.find("sample","unit")[0].copy)
    @unittest.skipIf(sys.platform=="win32" or not shutil.which("git"),"needs git on Linux")
    def test_the_person_says_what_a_test_prints(self):
        sample_work.make(self.d/"source"); self.put(proof={"unit":{"says":"^([0-9]+) checks$","least":3}}); here.refresh("sample"); self.assertEqual({"says":"^([0-9]+) checks$","least":3},here.find("sample","unit")[2])
    @unittest.skipIf(sys.platform=="win32" or not shutil.which("git"),"needs git on Linux")
    def test_files_protected_by_a_rule_for_their_names(self):
        source = sample_work.make(self.d/"source"); git = lambda *a:subprocess.run(["git","-C",str(source),"-c","user.name=S","-c","user.email=s@example.invalid",*a],check=True)
        (source/"deep"/"er").mkdir(parents=True); (source/"deep/er/Test_more.py").write_text(""); (source/"deep/contest_x.py").write_text(""); git("add","-A"); git("commit","-qm","x")
        self.put(protect=["followup.py"],named=["test_*.py","*.md"])
        with self.assertRaisesRegex(here.Unknown,r"called \*\.md, so that rule protects nothing"): here.refresh("sample")
        self.put(protect=["followup.py"],named=["test_*.py"]); here.refresh("sample"); self.assertEqual({"followup.py","test_followup.py","deep/er/Test_more.py"},set(here.find("sample","unit")[0].protect))
        (source/"test_new.py").write_text(""); git("add","-A"); git("commit","-qm","y"); here.refresh("sample"); self.assertIn("test_new.py",here.find("sample","unit")[0].protect); self.assertEqual(json.loads(self.file.read_text())["sample"]["protect"],["followup.py"],"the list keeps the rule and not what it meant once")
        (source/"test_link.py").symlink_to("followup.py"); git("add","-A"); git("commit","-qm","z")
        (source/"followup.py").rename(source/"moved.py"); (source/"test_link.py").unlink(); (source/"test_link.py").symlink_to("moved.py"); git("add","-A"); git("commit","-qm","z"); self.put(protect=["test_new.py"],named=["test_*.py"])
        with self.assertRaisesRegex(here.Unknown,"goes through a link"): here.refresh("sample")
    @unittest.skipIf(sys.platform=="win32" or not shutil.which("git"),"needs git on Linux")
    def test_a_link_protects_nothing(self):
        for n,(made,protect,fine) in enumerate((("ln -s real.py t.py; touch real.py",["t.py"],False),("mkdir real; ln -s real t; touch real/a.py",["t/a.py"],False),("mkdir t; touch real.py; ln -s ../real.py t/a.py",["t"],False),("mkdir t; ln -s /etc/hosts t/a",["t"],False),
            ("mkdir -p t p/deep; touch p/b.py t/b.py; ln -s ../p/deep t/sub; ln -s sub/../b.py t/a.py",["t","p/deep"],False),("mkdir -p t p/deep; touch t/b.py; ln -s ../t/b.py p/b.py; ln -s ../p/deep t/sub; ln -s sub/../b.py t/a.py",["t","p/deep"],False),("mkdir t; touch t/b.py; ln -s b.py t/a.py",["t"],True),("mkdir t; touch t/b.py o.py; ln -s o.py free.py",["t"],True),("mkdir t; touch t/b.py o.py; ln -s ../o.py t/a.py",["t","o.py"],True))):
            with self.subTest(made):
                tree = self.d/f"tree{n}"; tree.mkdir(); subprocess.run(["sh","-c",made],cwd=tree,check=True); self.assertEqual(None if fine else protect[0],here.isolated.linked(tree,protect))
        sample_work.make(self.d/"source"); git = lambda *a:subprocess.run(["git","-C",str(self.d/"source"),"-c","user.name=S","-c","user.email=s@example.invalid",*a],check=True)
        (self.d/"source"/"linked.py").symlink_to("followup.py"); git("add","-A"); git("commit","-qm","x"); self.put(protect=["linked.py"])
        with self.assertRaisesRegex(here.Unknown,"goes through a link"): here.refresh("sample")

if __name__=="__main__": unittest.main()
