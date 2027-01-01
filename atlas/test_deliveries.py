"""LINE-04: what Atlas hands out to be sent to GitHub, what it keeps back and what it remembers. Every record is made up."""
import os, sqlite3, tempfile, time, unittest
from pathlib import Path
from unittest import mock
import core, deliver, deliveries, isolated, recovery, shapes
from api_case import ApiCase

def new(at,*lines): return f"diff --git a/{at} b/{at}\nnew file mode 100644\nindex {'0'*40}..{deliver.named(''.join(x+chr(10) for x in lines).encode())}\n--- /dev/null\n+++ b/{at}\n@@ -0,0 +1,{len(lines)} @@\n"+"".join(f"+{x}\n" for x in lines)
class Case(ApiCase):
    def setUp(self):
        super().setUp(); d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.words = Path(d.name)/"words.txt"; self.words.write_text("Zebracorp\nBlue Heron\n")
        p = mock.patch.dict(os.environ,ATLAS_PRIVATE_WORDS=str(self.words)); p.start(); self.addCleanup(p.stop)
        self.scoped("w","worker"); self.scoped("r","read","review"); self.scoped("d","deliver"); self.scoped("t","task","read")
    def on(self,enabled=True): self.ok("owner","deliveries/switch",revision=self.list()["revision"],enabled=enabled)
    def list(self): return self.get("owner","deliveries")
    def row(self,id): return next((x for x in self.list()["deliveries"] if x["task"]==id),None)
    def next(self,who="d",code=200,**body):
        r = self.http.post("/v1/deliveries/next",headers={"Authorization":"Bearer "+self.tokens[who]},json=body); self.assertEqual(code,r.status_code,r.text); return r.json()
    def t(self,id): return next(t for t in self.get("owner","overview")["tasks"] if t["id"]==id)
    def done(self,id,diff=None,real=True,project="atlas",accept=True,title="Show the age",exit_code=0,**more):
        if id not in [t["id"] for t in self.get("owner","overview")["tasks"]]: self.ok("owner","tasks",**{**dict(id=id,title=title,needs_review=True,project=project,test="unit"),**more})
        t = self.t(id); l = self.ok("w","workers/claim",task_id=id,revision=t["revision"],adapter="isolated",brief=t["brief"])
        self.ok("w","workers/finish",lease_id=l["lease_id"],outcome="passed",evidence="x",result=dict(base="a"*40,commit="b"*40,diff=diff or new(f"{id}.py","x = 1"),log="l",command="c",exit_code=exit_code))
        if real: self.sql("UPDATE attempts SET simulated=0,provider='claude',model='claude-sonnet-5-6' WHERE task=?",id)
        t = self.t(id); self.ok("r",f"tasks/{id}/review",revision=t["revision"],number=t["attempts"],commit="b"*40,verdict="approved",evidence="x")
        if accept: self.accept(id)
    def accept(self,id): self.clock += 1; self.ok("owner",f"tasks/{id}/accept",revision=self.t(id)["revision"])

class Offered(Case):
    def test_only_what_was_accepted_since_the_switch(self):
        self.done("before"); self.assertEqual(dict(on=False,delivery=None),self.next()); self.on(); self.assertEqual(dict(on=True,delivery=None),self.next()); self.assertEqual("older",self.row("before")["state"])
        self.done("a",accept=False); self.assertIsNone(self.next()["delivery"]); self.accept("a"); self.assertEqual("waiting",self.row("a")["state"]); d = self.next()["delivery"]
        self.assertEqual(("a",1,"agents/a-1-"+d["digest"][:8],"Show the age"),(d["task"],d["number"],d["branch"],d["title"])); self.assertEqual(d,self.next()["delivery"]); self.assertEqual("sending",self.row("a")["state"])
        p, = d["parts"]; self.assertEqual(new("a.py","x = 1"),p["diff"]); self.assertEqual("Claude <noreply@anthropic.com>",p["author"]); self.assertIn("\nAI-Provider: Anthropic\nAI-Model: Claude Sonnet 5.6\n",p["text"]); self.assertTrue(d["body"].endswith("\nTask: a"))
        self.ok("d","deliveries/a/done",digest=d["digest"],state="opened",pull=160); self.assertIsNone(self.next()["delivery"]); r = self.row("a"); self.assertEqual(("opened",f"https://github.com/{deliver.TO}/pull/160",True),(r["state"],r["url"],r["current"]))
        self.ok("owner","deliveries/before/send",digest=self.row("before")["digest"]); self.assertEqual("before",self.next()["delivery"]["task"])
    def test_what_is_never_offered(self):
        self.on(); self.done("practice",real=False); self.done("other",project="sample"); self.done("none",project=None,test=None)
        self.done("x-design",output=isolated.DESIGN.format("x-design"),diff=new("docs/ai/designs/x-design.md","a")); self.done("x-tests",output=isolated.tests_at("x-tests"),diff=new("atlas/test_x.py","a"),exit_code=1)
        self.ok("owner","tasks",id="typed",title="x",project="atlas",test="unit"); self.ok("t","tasks/typed/attempt",revision=1,provider="claude",outcome="passed",evidence="x",commit="b"*40); self.accept("typed")
        self.assertEqual((None,[]),(self.next()["delivery"],self.list()["deliveries"]))
    def test_the_whole_workflow_in_one(self):
        self.on(); flow = dict(workflow="k"); self.done("k-design",output=isolated.DESIGN.format("k-design"),diff=new("docs/ai/designs/k-design.md","a"),**flow); self.done("k-tests",output=isolated.tests_at("k-tests"),diff=new("atlas/test_k.py","a"),needs=["k-design"],exit_code=1,**flow)
        self.done("k",needs=["k-design","k-tests"],**flow); d = self.next()["delivery"]; self.assertEqual(["k-design","k-tests","k"],[p["task"] for p in d["parts"]]); self.assertEqual("k",d["task"])
        # Taken back, it is no longer offered, and neither is work on an older part.
        self.ok("owner","tasks/k-design/reopen",revision=self.t("k-design")["revision"]); self.assertIsNone(self.next()["delivery"]); self.assertFalse(self.row("k")["current"])
        self.ok("d","deliveries/k/done",digest=d["digest"],state="opened",pull=5); self.assertEqual("opened",self.row("k")["state"])      # it was under way, so the owner has to see it
    def test_a_job_that_goes_on_waits_for_the_end(self):
        self.on(); self.done("a",workflow="k"); self.ok("owner","tasks",id="b",title="x",project="atlas",test="unit",workflow="k",needs=["a"]); self.assertIsNone(self.next()["delivery"])
        self.ok("owner","tasks/b/cancel",revision=self.t("b")["revision"]); self.assertEqual("a",self.next()["delivery"]["task"])
    def test_a_job_without_a_workflow_goes_alone(self):
        """It only waited for what it needs, and was made without that work."""
        self.done("old"); self.done("else",project="sample",diff=new("other.py","mine")); self.on(); self.done("a",needs=["old","else"]); d = self.next()["delivery"]; self.assertEqual(["a"],[p["task"] for p in d["parts"]]); self.assertNotIn("other.py",str(d))
        self.ok("d","deliveries/a/done",digest=d["digest"],state="opened",pull=5); self.done("b"); self.ok("owner","tasks",id="c",title="x",project="atlas",test="unit",needs=["b"]); self.assertEqual("b",self.next()["delivery"]["task"])
    def test_work_of_another_project_stays(self):
        """A workflow has one project, so this only happens when something else went wrong."""
        self.on(); self.done("else",diff=new("other.py","mine"),workflow="k"); self.done("middle",needs=["else"],workflow="k"); self.done("a",needs=["middle"],workflow="k"); self.sql("UPDATE tasks SET project='sample' WHERE id='else'")
        self.assertIsNone(self.next()["delivery"]); self.assertEqual(("stopped","It was built on work of another project, and that stays here"),(self.row("a")["state"],self.row("a")["why"]))
    def test_a_title_does_nothing_at_github(self):
        self.on(); self.done("a",title="Fixes #12, closes GH-3 and https://github.com/x/y/issues/4 @someone"); d = self.next()["delivery"]
        self.assertEqual("Fixes number 12, closes GH 3 and github.com/x/y/issues/4 (at)someone",d["title"]); text = str([d["body"],d["parts"][0]["text"]]); self.assertNotIn("#",text); self.assertNotIn("@",text); self.assertNotIn("https:",text)
    def test_a_new_try_is_sent_anew(self):
        self.on(); self.done("a"); d = self.next()["delivery"]; self.ok("d","deliveries/a/done",digest=d["digest"],state="opened",pull=5)
        self.ok("owner","tasks/a/reopen",revision=self.t("a")["revision"]); self.done("a",diff=new("a.py","y = 1")); e = self.next()["delivery"]; self.assertTrue(e["branch"].startswith("agents/a-2-")); self.assertNotEqual(d["digest"],e["digest"])
class Kept(Case):
    def test_what_may_not_leave(self):
        self.on(); cases = dict(word=new("a.py","for zebracorp"),split=new("a.py","blue","heron"),glued=new("a.py","ZebracorpIncome = 1"),name=new("zebracorp.py","x"),mail=new("a.py","write to someone@mail-host"+".net"),cut=new("a.py","x")+isolated.CUT)
        for id,diff in cases.items():
            with self.subTest(id): self.done(id,diff=diff); self.assertIsNone(self.next()["delivery"]); r = self.row(id); self.assertEqual("stopped",r["state"]); self.assertNotIn("zebra",r["why"].lower()); self.assertNotIn("mail-host",r["why"])
        for id,line in (("seam","Zebra"),("seams","ghp_a1B2a1B2a1B2a1")):      # two lines that a program could read as one
            with self.subTest(id): self.done(id,diff=new("a.py",line,"corp" if id=="seam" else "B2a1B2a1B2a1B2a1B2a1").replace(f"+{line}\n",f"+{line}\n\\ No newline at end of file\n")); self.assertIsNone(self.next()["delivery"]); self.assertIn("cannot be read",self.row(id)["why"])
        self.done("title",title="Ask Zebracorp"); self.assertIsNone(self.next()["delivery"]); self.assertIn("title",self.row("title")["why"]); self.assertNotIn("Zebra",self.row("title")["why"])
        # A line that was there before may hold anything: it is public already.
        self.done("old",diff=new("a.py","x").replace("new file mode 100644\n","").replace("/dev/null","a/a.py").replace("-0,0 +1,1","-1 +1,2").replace("+x\n"," zebracorp\n+x\n")); self.assertEqual("old",self.next()["delivery"]["task"])
        self.words.write_text("Nothing here\n"); self.ok("d","deliveries/old/done",digest=self.next()["delivery"]["digest"],state="there"); self.ok("owner","deliveries/word/send",digest=self.row("word")["digest"]); self.assertEqual("word",self.next()["delivery"]["task"])
    def test_a_secret(self):
        self.on(); self.done("a"); self.sql("UPDATE results SET diff=? WHERE task='a'",new("a.py","k = 'ghp_"+"a1B2"*9+"'")); self.assertIsNone(self.next()["delivery"]); self.assertIn("password, token or key",self.row("a")["why"])
    def test_a_password_of_plain_words(self):
        self.on(); self.done("a"); self.sql("UPDATE results SET diff=? WHERE task='a'",new("a.py","pass"+"word = 'correct horse battery'")); self.assertIsNone(self.next()["delivery"]); self.assertIn("password, token or key",self.row("a")["why"])
    def test_without_the_list(self):
        self.on(); self.done("a"); self.words.unlink(); self.assertEqual(dict(on=True,delivery=None),self.next()); l = self.list(); self.assertEqual((False,"waiting"),(l["words"],l["deliveries"][0]["state"]))
        self.on(False); self.assertIn("ATLAS_PRIVATE_WORDS",self.refused(409,"owner","deliveries/switch",revision=self.list()["revision"],enabled=True))
    def test_a_part_by_the_practice_ai_or_by_hand(self):
        self.on(); self.done("a",workflow="k",real=False); self.done("b",workflow="k",needs=["a"]); self.next(); self.assertIn("practice AI",self.row("b")["why"])
        self.ok("owner","tasks",id="c",title="x",project="atlas",test="unit",workflow="m"); self.ok("t","tasks/c/attempt",revision=1,provider="claude",outcome="passed",evidence="x",commit="b"*40); self.accept("c"); self.done("d",workflow="m",needs=["c"]); self.next(); self.assertIn("by hand",self.row("d")["why"])
class Rights(Case):
    def test_the_sign_in_can_do_two_things(self):
        for scopes in (["deliver","read"],["deliver","worker"],["deliver","review"]): self.refused(422,"owner","identities",name="x",scopes=scopes)
        for who in ("w","r","t"): self.next(who,403)
        for path in ("overview","deliveries","tickets?agent=a"): self.assertEqual(403,self.http.get("/v1/"+path,headers={"Authorization":"Bearer "+self.tokens["d"]}).status_code)
        for who in ("d","r","t","w"): self.refused(403,who,"deliveries/switch",revision=1,enabled=True); self.refused(403,who,"deliveries/a/send",digest="a"*64)
        self.refused(409,"owner","deliveries/switch",revision=9,enabled=True)
    def test_nobody_reports_what_was_not_handed_out(self):
        self.on(); self.done("a"); digest = self.row("a")["digest"]; self.refused(409,"d","deliveries/a/done",digest=digest,state="there"); self.next()
        for bad in (dict(state="opened"),dict(state="stopped"),dict(state="there",pull=1),dict(state="there",why="x")): self.refused(422,"d","deliveries/a/done",digest=digest,**bad)
        self.ok("d","deliveries/a/done",digest=digest,state="stopped",why="a.py by Zebracorp"); self.assertNotIn("Zebracorp",self.row("a")["why"]); self.refused(409,"d","deliveries/a/done",digest=digest,state="there")
        self.refused(409,"owner","deliveries/a/send",digest="0"*64)
    def test_stop_and_switch(self):
        self.on(); self.done("a"); self.sql("UPDATE controls SET stopped=1"); self.next(code=403); self.sql("UPDATE controls SET stopped=0")
        self.on(False); self.assertEqual(dict(on=False,delivery=None),self.next()); self.refused(409,"owner","deliveries/a/send",digest=self.row("a")["digest"])
    def test_off_and_on_again_makes_what_was_begun_older_work(self):
        self.on(); self.done("a"); self.next(); self.on(False); self.clock += 5; self.on(); self.assertIsNone(self.next()["delivery"]); self.assertEqual("older",self.row("a")["state"])
    def test_whether_it_listens(self):
        self.assertFalse(self.list()["listening"]); self.next(trouble="key"); l = self.list(); self.assertEqual((True,"key"),(l["listening"],l["trouble"])); self.next(); self.assertIsNone(self.list()["trouble"]); self.clock += 601; self.assertFalse(self.list()["listening"]); self.next(trouble="words of its own",code=422)
    def test_a_restored_copy(self):
        self.on(); self.done("a"); self.next(); to = self.path+".copy"; recovery.check(self.path,to)
        with sqlite3.connect(to) as c: self.assertEqual((0,None),c.execute("SELECT enabled,since FROM delivery_switch").fetchone())
        c.close()

class Shapes(unittest.TestCase):
    """SAFE-06, HARD-7. A very long line is checked in no noticeable time, and the same things are found in it."""
    def test_long_lines_are_quick(self):
        long = ["a"*200_000,"_"*200_000,"-"*200_000,"1"*200_000,"a."*100_000,"x@"+"a."*100_000,"a@"*100_000,"@"*200_000,".ts.net"*30_000,"a.ts.netx"*20_000,
            "docs.google.com/"*12_000,"drive.google.com/d/"*10_000,"claude.ai/chat/"*13_000,"c:"+"\\"*200_000,"c:\\users"+"/"*200_000,"aa:"*70_000,"(555) "*30_000]
        for line in long:
            with self.subTest(line[:20]): began = time.perf_counter(); shapes.reasons(line); self.assertLess(time.perf_counter()-began,1)
    def test_what_is_found(self):
        mail,net,google = "an email address","a Tailscale name","a private Google link"
        at,ts,doc = "@",".ts"+".net","docs."+"google.com/document/d/"      # put together, so that this file holds no such value
        for line,found in ((f"someone{at}mail-host.org",[mail]),(f"to: a.b+c-d_e{at}sub.mail-host.org.",[mail]),(f"x{at}example.com-bob{at}mail-host.org",[mail]),(f"x{at}example.com+y{at}mail-host.org",[mail]),
                ("q"*5000+f"{at}mail-host.org",[mail]),("x"+f"{at}"*3+"mail-host.org",[]),(f"{at}mail-host.org",[]),(f"someone{at}example.com",[]),(f"someone{at}host",[]),(f"someone{at}mail-host.org1",[]),
                (f"box{ts}",[net]),(f"http://my-box{ts}/x",[net]),(f"example{ts}",[]),(f"example{ts}-box{ts}",[net]),("q"*5000+ts,[net]),(ts,[]),(f"box{ts}work",[]),
                (f"https://{doc}"+"k"*30,[google]),(f"{doc}{doc}"+"k"*30,[google]),(f"{doc}x?k="+"k"*25,[google]),(f"{doc}"+"k"*20+doc,[]),(f"{doc} "+"k"*30,[])):
            with self.subTest(line[:60]): self.assertEqual(shapes.reasons(line),found)

if __name__=="__main__": unittest.main()
