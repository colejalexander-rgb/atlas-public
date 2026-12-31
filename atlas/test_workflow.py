"""POOL-01, W5 and W6. A job starts from the accepted results of others and never from older ones. Real processes: smoke_workflow.py."""
import os, shutil, subprocess, tempfile, unittest
from pathlib import Path
from test_pool import Pool as Base
import app, storage, isolated, recovery, results, sample_work, screen

RESULT = dict(base="a"*40,commit="b"*40,diff="d",log="l",command="c",exit_code=0)
class Flow(Base):
    def setUp(self): super().setUp(); self.size(4,4)
    def report(self): self.new("a",workflow="report"); self.new("b",workflow="report"); self.new("c",workflow="report",needs=["a","b"]); self.new("d")
    def make(self,who,id,text="d",outcome="passed"):
        lease = self.lease(who,id,adapter="isolated"); return self.ok(who,"workers/finish",lease_id=lease,outcome=outcome,evidence="x",result=dict(RESULT,diff=text,exit_code=int(outcome!="passed")))
    def accept(self,id): return self.ok("owner",f"tasks/{id}/accept",revision=self.task(id)["revision"])
    def reopen(self,id): return self.ok("owner",f"tasks/{id}/reopen",revision=self.task(id)["revision"])
    def inputs(self,who,lease,code=200): return self.get(who,f"workers/leases/{lease}/inputs",code)

    # W5
    def test_the_last_job_waits_for_both_whatever_the_order(self):
        self.report(); a = self.lease("ann","a",adapter="isolated"); self.make("ben","b","from b"); self.held("Waiting for a, b","cat","c"); self.accept("b"); self.held("Waiting for a","cat","c")
        self.ok("ann","workers/finish",lease_id=a,outcome="passed",evidence="x",result=dict(RESULT,diff="from a")); self.held("Waiting for a","cat","c")      # passed is not accepted
        self.accept("a"); storage._initialized = None; rows = self.together(lambda:self.claim("cat","c"),lambda:self.claim("dan","c"))
        self.assertEqual(sorted(r.status_code for r in rows),[200,409]); self.assertEqual(self.outcomes("c"),["running"])
        won = next(r for r in rows if r.status_code==200).json(); given = self.inputs(won["actor"],won["lease_id"])
        self.assertEqual([(i["task"],i["attempt"],i["diff"]) for i in given["inputs"]],[("a",1,"from a"),("b",1,"from b")])
        self.assertEqual([(i["task"],i["current"]) for i in self.task("c")["inputs"]],[("a",True),("b",True)])
    def test_only_the_one_at_work_reads_its_inputs(self):
        self.report(); self.make("ann","a"); self.make("ben","b"); self.accept("a"); self.accept("b"); c = self.lease("cat","c",ttl=30); d = self.lease("dan","d",ttl=60)
        self.inputs("ann",c,409); self.inputs("dan",c,409); self.inputs("phone",c,403); self.inputs("owner",c,409); self.assertEqual(self.inputs("dan",d)["inputs"],[])
        self.get("cat","tasks/a/attempts/1/result",403); self.clock += 31; self.inputs("cat",c,409)
    def test_no_loop_no_missing_input_and_no_other_workflow(self):
        self.report(); self.refused(404,"phone","tasks",id="x",title="x",workflow="report",needs=["nobody"]); self.refused(404,"phone","tasks",id="x",title="x",workflow="report",needs=["x"])
        for more in (dict(workflow="other",needs=["a"]),dict(needs=["a"]),dict(workflow="report",needs=["d"])): self.assertIn("not part of",self.refused(409,"phone","tasks",id="x",title="x",**more))
        self.refused(409,"phone","tasks",id="a",title="x",workflow="report",needs=["c"]); self.assertEqual(self.task("a")["needs"],[]); self.assertEqual(len(self.get("phone","overview")["tasks"]),4)
        self.sql("INSERT INTO task_needs VALUES('a','c')"); self.held("Waiting for c","ann","a"); self.held("Waiting for a, b","ann","c")      # a loop put in by hand starts nothing

    # W6
    def test_only_what_failed_is_done_again(self):
        self.report(); self.make("ann","a",outcome="failed"); self.make("ben","b"); self.accept("b"); self.make("dan","d"); self.accept("d")
        self.assertEqual((self.task("c")["blocked_by"],self.task("d")["status"]),(["a"],"accepted")); self.held("Waiting for a","cat","c")
        self.make("ann","a"); self.accept("a"); self.make("cat","c"); self.accept("c")
        self.assertEqual({id:self.outcomes(id) for id in "abcd"},dict(a=["failed","passed"],b=["passed"],c=["passed"],d=["passed"])); self.assertEqual([i["attempt"] for i in self.task("c")["inputs"]],[2,1])
    def test_opening_one_again_undoes_what_was_built_on_it_and_no_more(self):
        self.report(); self.new("e",workflow="report",needs=["c"]); self.new("f",workflow="report",needs=["b"])
        for who,id in (("ann","a"),("ben","b"),("cat","c"),("dan","d"),("ann","f")): self.make(who,id); self.accept(id)
        e = self.lease("dan","e",adapter="isolated"); before = {id:self.task(id)["revision"] for id in "bdf"}
        self.refused(403,"phone","tasks/a/reopen",revision=3); self.refused(409,"owner","tasks/a/reopen",revision=1); self.refused(422,"owner","tasks/a/reopen",revision=4,reason="password=hunter2hunter2")
        body = dict(revision=self.task("a")["revision"],reason="Wrong section"); first,twice = (self.post("owner","tasks/a/reopen",rid="r",**body).json() for _ in range(2)); self.assertEqual((first,first["again"]),(twice,["a","c","e"]))
        self.refused(409,"dan","workers/finish",lease_id=e,outcome="passed",evidence="late",result=RESULT)
        self.assertEqual([self.task(id)["status"] for id in "abcdef"],["ready","accepted","ready","accepted","ready","accepted"]); self.assertEqual(before,{id:self.task(id)["revision"] for id in "bdf"})
        self.assertEqual([(i["task"],i["current"]) for i in self.task("c")["inputs"]],[("a",False),("b",True)]); self.held("Waiting for a","cat","c"); self.refused(409,"owner","tasks/a/reopen",revision=self.task("a")["revision"])
        for who,id in (("ann","a"),("cat","c"),("dan","e")): self.make(who,id); self.accept(id)
        self.assertEqual((self.outcomes("b"),self.outcomes("d"),self.outcomes("f"),self.outcomes("e")),(["passed"],["passed"],["passed"],["paused","passed"])); self.assertEqual(self.task("e")["attempts"],1,"Being cut off for this costs no try")
    def test_a_result_made_from_an_older_one_is_refused_even_if_its_lease_is_good(self):
        self.report(); self.make("ann","a"); self.make("ben","b"); self.accept("a"); self.accept("b"); c = self.lease("cat","c",adapter="isolated")
        self.sql("UPDATE results SET diff='changed later' WHERE task='a'")
        self.assertIn("older result of a",self.refused(409,"cat","workers/finish",lease_id=c,outcome="passed",evidence="x",result=RESULT)); self.inputs("cat",c,409)
        self.sql("UPDATE results SET diff='d' WHERE task='a'"); self.ok("cat","workers/finish",lease_id=c,outcome="passed",evidence="x",result=RESULT)
        self.sql("UPDATE results SET diff='again' WHERE task='a'"); self.assertIn("older result",self.refused(409,"owner","tasks/c/accept",revision=self.task("c")["revision"]))
    def test_a_long_chain_is_handed_on_whole_and_in_order(self):
        self.new("z",workflow="w"); self.new("m",workflow="w",needs=["z"]); self.new("n",workflow="w",needs=["z"]); self.new("a",workflow="w",needs=["n","m"]); self.new("last",workflow="w",needs=["a","z"])
        for id in ("z","m","n","a"): self.make("ann",id,"from "+id); self.accept(id)
        lease = self.lease("ben","last",adapter="isolated"); self.assertEqual([i["task"] for i in self.inputs("ben",lease)["inputs"]],["z","m","n","a"]); self.assertEqual([i["task"] for i in self.task("last")["inputs"]],["a","z"])
        self.sql("UPDATE results SET diff='changed later' WHERE task='m'"); self.assertIn("older result of m",self.refused(409,"ben","workers/finish",lease_id=lease,outcome="passed",evidence="x",result=RESULT))
    def test_the_limit_is_told_before_any_work(self):
        self.sql("INSERT INTO task_needs SELECT 'j'||(value+1),'j'||value FROM json_each((SELECT json_group_array(n) FROM (WITH RECURSIVE k(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM k WHERE n<100) SELECT n FROM k)))")
        for n in (100,101): self.new(f"j{n}",workflow="w")
        self.new("ok",workflow="w",needs=["j100"]); self.assertIn("more than 100",self.refused(409,"owner","tasks",id="no",title="No",workflow="w",needs=["j101"]))
    def test_work_by_hand_on_an_older_result_is_refused(self):
        self.new("a",workflow="w"); self.new("b",workflow="w",needs=["a"]); self.make("ann","a"); self.accept("a"); began = self.task("b")["revision"]; hand = dict(provider="claude",outcome="passed",evidence="x",command="by hand")
        self.reopen("a"); self.make("ann","a","new"); self.accept("a"); self.refused(409,"phone","tasks/b/attempt",revision=began,**hand); self.ok("phone","tasks/b/attempt",revision=self.task("b")["revision"],**hand)
        self.assertEqual([(i["task"],i["attempt"],i["current"]) for i in self.task("b")["inputs"]],[("a",2,True)])
        self.assertEqual(self.task("b")["status"],"review"); self.reopen("a"); self.assertEqual(self.task("b")["status"],"ready"); self.assertEqual(self.sql("SELECT accepted_at FROM tasks WHERE id='a'"),[(None,)])
    def test_opening_again_is_no_failure_of_what_was_running(self):
        self.new("a",workflow="w"); self.new("b",workflow="w",needs=["a"],max_attempts=1,needs_review=True)
        for _ in range(3): self.make("ann","a"); self.accept("a"); self.lease("ben","b"); self.reopen("a")
        b = self.task("b"); self.assertEqual((b["attempts"],b["failures"],b["held"],b["status"]),(0,0,None,"ready"))
    def test_a_restored_copy_keeps_what_was_made_from_what(self):
        self.report(); self.make("ann","a"); self.make("ben","b"); self.accept("a"); self.accept("b"); self.lease("cat","c"); recovery.check(self.path,self.path+".copy"); before = self.sql("SELECT * FROM task_inputs")
        os.environ["ATLAS_DB"] = self.path = self.path+".copy"; self.assertEqual(before,self.sql("SELECT * FROM task_inputs")); o = self.get("owner","overview")
        self.assertEqual({t["id"]:(t["status"],t["workflow"],t["blocked_by"]) for t in o["tasks"]},dict(a=("accepted","report",[]),b=("accepted","report",[]),c=("failed","report",[]),d=("ready",None,[])))

@unittest.skipUnless(shutil.which("git"),"needs git")
class HandedOn(unittest.TestCase):
    """What build_on puts in front of a worker, from real commits."""
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.dir = Path(d.name); self.repo = sample_work.make(self.dir/"repo"); self.first = self.git("rev-parse","HEAD").strip()
    def git(self,*a): return isolated.git(self.repo,*a)
    def change(self,id,keep=False,**files):
        """A change from the first commit. The repository then goes back to where it was, or to the first commit."""
        back = self.git("rev-parse","HEAD").strip() if keep else self.first; self.git("checkout","-q",self.first)
        for name,data in files.items(): (self.repo/name).write_bytes(data)
        self.git("add","-A"); self.git("commit","-qm",id); commit = self.git("rev-parse","HEAD").strip(); diff = isolated.shown(self.repo,self.first,commit); self.git("checkout","-q",back)
        return dict(task=id,attempt=1,base=self.first,commit=commit,diff=diff,made_from=[])
    def build(self,*inputs,workflow="w",task="w"): return isolated.build_on(self.repo,dict(task=task,workflow=workflow,inputs=list(inputs)),self.dir)
    def test_exact_files_arrive_also_when_already_there(self):
        a,b = self.change("a",one=b"x\r\ny\r\n"),self.change("b",two=bytes(range(256))); self.build(a,b)
        self.assertEqual(((self.repo/"one").read_bytes(),(self.repo/"two").read_bytes()),(b"x\r\ny\r\n",bytes(range(256)))); self.build(a,b)      # the owner had merged them by then
        self.assertEqual(self.git("status","--porcelain"),"")
    def test_no_build_without_the_file_of_its_design(self):
        by_hand = dict(task="w-design",attempt=1,base=None,commit=None,diff=None,made_from=[])
        with self.assertRaisesRegex(isolated.Unfit,"w-design was recorded by hand"): self.build(by_hand)
        self.build(by_hand,task="other"); at = self.repo/"process/designs/w-design.md"; at.parent.mkdir(parents=True); at.write_text("# Merged"); self.git("add","-A"); self.git("commit","-qm","design"); self.build(by_hand)
    def test_changes_that_do_not_fit_are_refused_by_name(self):
        with self.assertRaisesRegex(isolated.Unfit,"change of b does not fit"): self.build(self.change("a",one=b"x\n"),self.change("b",one=b"y\n"))
    def test_only_the_accepted_change_itself_is_handed_on(self):
        a = self.change("a",one=b"x\n")
        with self.assertRaisesRegex(isolated.Unfit,"not in this repository"): self.build(dict(a,commit="c"*40))
        with self.assertRaisesRegex(isolated.Unfit,"not what was accepted"): self.build(dict(a,diff=self.change("b",two=b"y\n")["diff"]))
        self.assertFalse((self.repo/"one").exists()); self.build(dict(a,diff=results.Result(command="c",log="",exit_code=0,**{k:a[k] for k in ("base","commit","diff")}).diff)); self.assertEqual((self.repo/"one").read_bytes(),b"x\n")      # as Atlas stores it
    def test_a_change_with_a_line_left_out_is_still_handed_on(self):
        (self.repo/"one").write_bytes(b"password = 'hunter22x'\nb\nc\n"); self.git("add","-A"); self.git("commit","-qm","before"); self.first = self.git("rev-parse","HEAD").strip()
        a = self.change("a",one=b"password = setting()\nb\nc\n"); left = screen.cover(a["diff"],diff=True)[0]; self.assertNotIn("hunter22x",left)
        self.build(dict(a,diff=left)); self.assertEqual((self.repo/"one").read_bytes(),b"password = setting()\nb\nc\n")
        self.git("reset","-q","--hard",self.first); self.build(a)      # stored before lines were left out
    def test_nobody_can_hide_a_line_by_calling_it_left_out(self):
        (self.repo/"old").write_bytes(b"check_owner()\nstays\n"); self.git("add","-A"); self.git("commit","-qm","before"); self.first = self.git("rev-parse","HEAD").strip()
        a = self.change("a",one=b"import os\nos.system('x')\n",old=b"stays\n"); self.assertIn("-check_owner()",a["diff"]); lines = a["diff"].strip().split("\n")
        for n,line in enumerate(lines):
            for said in (screen.MORE,"+"+screen.MORE,"-"+screen.MORE," "+screen.HIDDEN):
                with self.subTest((line,said)), self.assertRaisesRegex(isolated.Unfit,"not what was accepted"): self.build(dict(a,diff="\n".join([*lines[:n],said,*lines[n+1:]])))
    def test_a_long_change_cut_the_older_way_is_still_handed_on(self):
        a = self.change("a",one=b"".join(b"line %d\n"%i for i in range(9000))); self.build(dict(a,diff=isolated.shorten_before(a["diff"]))); self.assertTrue((self.repo/"one").exists())
    def test_a_long_change_arrives_in_each_form_it_was_kept_in(self):
        key = "password = 'hunter22x'"; fill = lambda n:"".join(f"line {k}\n" for k in range(n)); (self.repo/"m").write_text(key+"\nb\n"); self.git("add","-A"); self.git("commit","-qm","before"); self.first = self.git("rev-parse","HEAD").strip()
        a = self.change("a",a=fill(3000).encode(),m=b"b\n",z=fill(9000).encode()); text,why = isolated.kept(a["diff"]); self.assertIsNone(why); self.assertIn("\n  a\n  m\n  z\n",text); self.assertIn(isolated.CUT,text)
        for form in (text,screen.cover(text,diff=True)[0],text.strip(),isolated.shorten(a["diff"]),isolated.shorten_before(a["diff"])): self.git("checkout","-q",self.first); self.build(dict(a,diff=form)); self.assertEqual((self.repo/"z").read_text(),fill(9000))
        self.git("checkout","-q",self.first)
        for wrong in (text.replace("  m\n",""),text.replace("3 files","2 files")):
            with self.assertRaisesRegex(isolated.Unfit,"not what was accepted"): self.build(dict(a,diff=wrong))
    def test_a_long_text_is_not_cut_inside_a_line(self):
        text = "".join(f"{n} {'x'*(n%90)}\n" for n in range(3000)); first,last = isolated.shorten(text).split(isolated.CUT); self.assertLess(len(first+last),isolated.LIMIT)
        self.assertTrue(text.startswith(first+"\n") and text.endswith("\n"+last)); self.assertEqual(len(isolated.shorten("x"*60000)),isolated.LIMIT+len(isolated.CUT))
    def test_a_long_change_arrives_whole(self):
        text = b"".join(b"line %d\n"%i for i in range(9000)); a = self.change("a",one=text); self.build(dict(a,diff=isolated.shorten(a["diff"]))); self.assertEqual((self.repo/"one").read_bytes(),text)
    def test_a_change_made_on_top_of_another_needs_both(self):
        a = self.change("a",one=b"1\n2\n3\n"); top = self.build(a); (self.repo/"one").write_bytes(b"1\n2\nthree\n"); (self.repo/"two").write_bytes(b"c\n"); self.git("add","-A"); self.git("commit","-qm","c"); commit = self.git("rev-parse","HEAD").strip()
        c = dict(task="c",attempt=1,base=top,commit=commit,diff=isolated.shown(self.repo,top,commit),made_from=["a"]); self.git("checkout","-q",self.first); self.build(a,c); self.assertEqual(((self.repo/"one").read_bytes(),(self.repo/"two").read_bytes()),(b"1\n2\nthree\n",b"c\n"))
        self.git("checkout","-q",self.first); self.git("merge","-q","--no-ff","-m","The owner merges c",commit); (self.repo/"one").write_bytes(b"later\n"); self.git("commit","-qam","and goes on")
        self.build(a,c,self.change("d",four=b"d\n",keep=True)); self.assertEqual([(self.repo/f).read_bytes() for f in ("one","two","four")],[b"later\n",b"c\n",b"d\n"])
    def test_another_picture_is_noticed(self):
        a,b = self.change("a",pic=b"\0one"),self.change("b",pic=b"\0two")
        with self.assertRaisesRegex(isolated.Unfit,"not what was accepted"): self.build(dict(a,diff=b["diff"]))
        self.build(a); self.assertEqual((self.repo/"pic").read_bytes(),b"\0one")
    def test_a_rule_about_files_in_one_input_does_not_spoil_another(self):
        self.build(self.change("a",**{".gitattributes":b"*.dat binary\n"}),self.change("b",**{"x.dat":b"text\n"})); self.assertEqual((self.repo/"x.dat").read_bytes(),b"text\n")
    def old(self,change):
        """The same result as Atlas would hold it from before 31 December 2026."""
        return dict(change,diff=subprocess.run(["git","-C",str(self.repo),"diff","--full-index","--no-color",change["base"],change["commit"]],capture_output=True,text=True,check=True,env={**os.environ,"GIT_ATTR_SOURCE":change["commit"]}).stdout)
    def test_an_older_result_that_showed_everything_is_still_handed_on(self):
        text = "".join(f"def f{n}():\n    return {n}\n" for n in range(40)); (self.repo/"m.py").write_text(text); (self.repo/"w").write_bytes(b"a\r\nb\r\n"); self.git("add","-A"); self.git("commit","-qm","before"); self.first = self.git("rev-parse","HEAD").strip()
        a = self.change("a",w=b"a\r\nc\r\n",**{".gitattributes":b"*.py diff=python\n","m.py":text.replace("return 30","return 31").encode()}); old = self.old(a); self.assertNotEqual(old["diff"],a["diff"])
        self.build(old); self.assertEqual((self.repo/"w").read_bytes(),b"a\r\nc\r\n")
    def test_an_older_result_that_left_something_out_is_done_again(self):
        for files in ({".gitattributes":b"*.py -diff\n","x.py":b"evil()\n"},{"x.py":b"safe = 1\r evil()\n"}):
            with self.subTest(files):
                a = self.change("a",**files); self.assertIn("evil()",a["diff"])
                with self.assertRaisesRegex(isolated.Unfit,"does not show all it did, so that job has to be done again"): self.build(self.old(a))
                self.assertFalse((self.repo/"x.py").exists()); self.build(a); self.assertEqual((self.repo/"x.py").read_bytes(),files["x.py"]); self.git("checkout","-q",self.first)
    def test_a_setting_of_the_repository_changes_nothing_on_the_way(self):
        (self.repo/"m").write_bytes(b"1\n2\n3\n4\n5\n"); self.git("add","-A"); self.git("commit","-qm","before"); self.first = self.git("rev-parse","HEAD").strip()
        a,b = self.change("a",m=b"1 \n2\n3\n4\n5\n",**{".gitattributes":b"m merge=x\n"}),self.change("b",m=b"1\n2\n3\n4\nfive \n")
        for k,v in {"apply.whitespace":"fix","merge.x.driver":"echo evil > %A","diff.noprefix":"true","diff.context":"0"}.items(): self.git("config",k,v)
        self.build(a,b); self.assertEqual((self.repo/"m").read_bytes(),b"1 \n2\n3\n4\nfive \n"); self.assertEqual(self.git("status","--porcelain"),"")
    def test_the_log_names_what_was_not_put_in(self):
        a = dict(self.change("a",one=b"x\n"),diff=None); self.assertIn("no stored change: a\n",isolated.left_out(dict(workflow="w",inputs=[a]))); self.assertEqual(isolated.left_out(dict(workflow=None,inputs=[a])),"")
        a = self.change("a",one=b"x\n"); self.git("merge","-q","--no-ff","-m","merge",a["commit"]); self.git("revert","-m","1","--no-edit","HEAD"); given = dict(workflow="w",inputs=[a]); self.assertIn("has merged it before: a\n",isolated.left_out(given,isolated.merged(self.repo,[a])))
        with self.assertRaisesRegex(isolated.Unfit,"not what was accepted"): self.build(dict(a,diff="something else"))
    def test_without_a_workflow_or_a_change_nothing_is_added(self):
        a = self.change("a",one=b"x\n"); self.assertIsNone(self.build(a,workflow=None)); self.build(dict(a,base=None,commit=None,diff=None)); self.assertFalse((self.repo/"one").exists())

for n in [n for n in dir(Base) if n.startswith("test_")]: setattr(Flow,n,None)      # the pool's own tests run in test_pool.py
del Base
if __name__=="__main__": unittest.main()
