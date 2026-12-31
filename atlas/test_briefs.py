"""TEAM-1, TEAM-3 and TEAM-5 inside Atlas: a job's project, test and details, and the model of a version."""
import unittest
from api_case import ApiCase
import briefs, core

class Briefs(ApiCase):
    def setUp(self):
        super().setUp(); self.scoped("robot","worker"); self.scoped("phone","read","task"); self.scoped("meter","report")
    def task(self,id): return next(t for t in self.get("phone","overview")["tasks"] if t["id"]==id)
    def claim(self,id,**kw): return self.post("robot","workers/claim",task_id=id,revision=self.task(id)["revision"],adapter="isolated",**kw)
    def test_names_are_words_and_come_together(self):
        t = self.ok("phone","tasks",id="a",title="Fix it",project="sample",test="unit"); self.assertEqual((t["project"],t["test"],t["has_details"]),("sample","unit",False))
        for n,bad in enumerate(("../x","/srv","--box","Sample","a b","a/b","a\nb","","-a","x"*41,"sample;rm","$HOME",".")):
            with self.subTest(bad): self.refused(422,"phone","tasks",id=f"b{n}",title="x",project=bad,test="unit"); self.refused(422,"phone","tasks",id=f"b{n}",title="x",project="sample",test=bad)
        self.assertIn("password, token or key",self.refused(422,"phone","tasks",id="c",title="x",project="sk-abcdefghijklmnopqrstuv1234",test="unit"))
        self.refused(422,"phone","tasks",id="c",title="x",project="sample"); self.refused(422,"phone","tasks",id="c",title="x",test="unit")
        self.assertEqual([t["id"] for t in self.get("phone","overview")["tasks"]],["a"])
    def test_details_are_kept_as_shown_and_stay_out_of_the_overview(self):
        given = "--First line.\t\r\n\r\n  Second\u202e line; $(rm -rf /)  \n"; kept = "--First line.\n\n  Second  line; $(rm -rf /)"
        self.ok("phone","tasks",id="a",title="x",details=given); self.ok("phone","tasks",id="b",title="x")
        got = self.get("phone","tasks/a/details"); self.assertEqual((got["details"],got["has_details"]),(kept,True)); self.assertIsNone(self.get("phone","tasks/b/details")["details"])
        self.assertNotIn("Second",str(self.get("phone","overview"))); self.assertTrue(self.task("a")["has_details"])
        self.get("meter","tasks/a/details",403); self.get("phone","tasks/zz/details",404)
        self.refused(422,"phone","tasks",id="c",title="x",details="x"*8001); self.refused(422,"phone","tasks",id="c",title="x",details="\u200b \n"); self.assertEqual(len(self.ok("phone","tasks",id="d",title="x",details="x"*8000)["id"]),1)
        for text in ("Use ghp_"+"a"*36,"one\npass\u200bword: hunter2-Example9","password\0: hunter2-Example9"): self.assertIn("password, token or key",self.refused(422,"phone","tasks",id="c",title="x",details=text))
        self.assertNotIn("c",[t["id"] for t in self.get("phone","overview")["tasks"]])
    def test_what_a_computer_is_missing_is_shown_until_it_is_there(self):
        self.ok("phone","tasks",id="a",title="x",project="sample",test="unit"); say = lambda why,who="robot",**k:self.post(who,"tasks/a/missing",why=why,**k)
        self.assertEqual(self.task("a")["missing"],[]); say("The project sample is not set up"); before = self.task("a")
        self.assertEqual([(m["worker"],m["why"]) for m in before["missing"]],[("robot","The project sample is not set up")]); self.assertEqual((before["revision"],before["status"]),(1,"ready"),"It changes nothing about the job")
        say("password: hunter2-Example9"); self.assertNotIn("hunter2",str(self.get("phone","overview"))+str(self.sql("SELECT payload FROM request_log"))); say(None); self.assertEqual(self.task("a")["missing"],[])
        for who in ("phone","meter"): self.assertEqual(say("x",who).status_code,403,who)
        self.refused(404,"robot","tasks/zz/missing",why="x"); self.refused(422,"robot","tasks/a/missing",why="x"*201); self.refused(422,"robot","tasks/a/missing")
        say("x"); self.assertEqual(self.claim("a",brief=self.task("a")["brief"]).status_code,200); self.assertEqual(self.task("a")["missing"],[]); self.assertEqual(say("x").status_code,409)
    def test_a_repeat_makes_one_job_and_an_older_request_reads_as_before(self):
        body = dict(id="a",title="x",project="sample",test="unit",details="One.\nTwo.")
        one,two = self.post("phone","tasks",rid="same",**body),self.post("phone","tasks",rid="same",**body); self.assertEqual((one.status_code,two.json()),(200,one.json()))
        self.assertEqual(self.post("phone","tasks",rid="same",**{**body,"details":"Other"}).status_code,409); self.assertEqual(self.sql("SELECT count(*) FROM task_details")[0][0],1); self.assertNotIn("Two.",str(self.sql("SELECT * FROM request_log")))
        req = core.NewTask(request_id="r",id="old",title="x"); self.assertTrue({"project","test","details"}<=set(req.added))
        self.assertIsNone(self.ok("phone","tasks",id="old",title="x")["brief"])
    def test_a_worker_brings_the_mark_of_what_it_read(self):
        self.ok("phone","tasks",id="a",title="x",project="sample",test="unit"); self.ok("phone","tasks",id="b",title="x",details="More"); self.ok("phone","tasks",id="c",title="x")
        for id in "ab":
            r = self.claim(id); self.assertEqual(r.status_code,409); self.assertIn("did not read",r.json()["detail"]); self.assertIn("reads differently",self.claim(id,brief="0"*16).json()["detail"]); self.assertEqual(self.task(id)["status"],"ready")
        self.assertEqual(self.claim("c",brief="0"*16).status_code,409); self.assertNotEqual(self.task("a")["brief"],self.task("b")["brief"])
        self.assertEqual(self.claim("a",brief=self.task("a")["brief"]).status_code,200)
        self.assertEqual(briefs.mark(None,None,None),None); self.assertNotEqual(briefs.mark("a","b","c"),briefs.mark("a","b",None))
    def test_a_workflow_stays_in_one_project(self):
        self.ok("phone","tasks",id="a",title="x",workflow="w",project="sample",test="unit"); self.assertIn("belongs to the project sample",self.refused(409,"phone","tasks",id="b",title="x",workflow="w",project="other",test="unit"))
        self.refused(409,"phone","tasks",id="b",title="x",workflow="w"); self.ok("phone","tasks",id="b",title="x",workflow="w",project="sample",test="other",needs=["a"])
        self.ok("phone","tasks",id="c",title="x",workflow="v"); self.assertIn("no project",self.refused(409,"phone","tasks",id="d",title="x",workflow="v",project="sample",test="unit"))
    def test_a_version_names_its_model(self):
        self.ok("owner","crew",id="writer",name="Writer",duty="x",part="staff",provider="claude")
        see = lambda:next(a for a in self.get("phone","overview")["crew"] if a["id"]=="writer")["revision"]
        for n,model in enumerate(("sonnet","claude-opus-5-6","fable",None),1):
            v = self.ok("owner","crew/writer/versions",revision=see(),instructions="Work.",**({"model":model} if model else {})); self.assertEqual((v["number"],v["model"]),(n,model)); self.assertEqual(self.get("phone",f"crew/writer/versions/{n}")["model"],model)
        for bad in ("gpt-6.3-astra","--sonnet","sonnet --x","Sonnet","claude-","../x","",".*","claude-.*","x"*81): self.refused(422,"owner","crew/writer/versions",revision=see(),instructions="Work.",model=bad)
    def test_a_run_without_the_model_of_its_version_does_not_count(self):
        """Otherwise a version would be put in use after a trial with another model."""
        self.ok("owner","crew",id="writer",name="Writer",duty="x",part="staff",provider="claude",share_pct=50); self.ok("owner","providers/claude/switch",revision=1,enabled=True)
        see = lambda:next(a for a in self.get("phone","overview")["crew"] if a["id"]=="writer")["revision"]
        self.ok("owner","crew/writer/versions",revision=see(),instructions="Work.",model="sonnet"); self.ok("owner","crew/writer/switch",revision=see(),enabled=True); self.ok("owner","tasks",id="a",title="x",agent="writer",trial=1)
        claim = lambda **kw:self.post("robot","workers/claim",task_id="a",revision=self.task("a")["revision"],adapter="claude",agent="writer",version=1,**kw)
        r = claim(); self.assertEqual(r.status_code,409); self.assertIn("did not bring it",r.json()["detail"]); self.assertIn("brought opus",claim(model="opus").json()["detail"]); self.assertEqual(self.task("a")["attempts"],0); r = claim(model="sonnet"); self.assertEqual(r.status_code,200,r.text)
    def test_an_older_atlas_can_still_write_versions(self):
        self.assertEqual(len(self.sql("PRAGMA table_info(agent_versions)")),6)      # it writes six values without naming them

if __name__=="__main__": unittest.main()
