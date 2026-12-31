"""DRAFT-11: the agents' loop brings a draft that the owner asked for to the pretend AI, and its answer back. The owner of this test is made up."""
import unittest
from unittest.mock import patch
import asking, loop, test_job_drafts, ways

NEXT = "job-search/drafts/next"
class Looping(test_job_drafts.Case):
    def setUp(self):
        super().setUp(); self.scoped("look","read"); self.ready(); case = self
        class S:
            down,base,no,seen = 0,"http://atlas",None,[]
            def call(self,path,body=None,token=None,rid=None):
                self.seen.append(path); who = {"worker-secret":"w"}.get(token,"look")
                if self.no and self.no in path: return 409,dict(detail="No")
                if path.endswith("/give") and self.down: self.down -= 1; raise OSError("away")
                r = case.http.get("/v1/"+path,headers={"Authorization":"Bearer "+case.tokens[who]}) if body is None else case.post(who,path,**({"rid":rid} if rid else {}),**body); return r.status_code,r.json()
            def ok(self,path,body=None,token=None): code,said = self.call(path,body,token); assert code==200,(code,said); return said
        self.s = S(); self.s.seen = []; self.loop = loop.Loop(self.s,".","worker-secret","review-secret",advice=True)
    def turn(self,mode="draft"):
        real = ways.Ways.fake
        with patch.object(ways.Ways,"fake",lambda s,p,m:real(s,p,mode)),patch.object(loop.time,"time",lambda:self.clock),patch.object(loop.time,"sleep",lambda s:None): return self.loop.turn()
    def state(self): return [s for s, in self.sql("SELECT state FROM draft_runs ORDER BY seq")]
    def test_it_brings_exactly_what_is_kept_and_no_tool(self):
        self.assertEqual("wait",self.turn()[0]); n = self.ask(); kept = self.one(n); seen = []; real = asking.checker.run
        def run(cmd,*a,**k): seen.append((cmd,k.get("told"))); return real(cmd,*a,**k)
        with patch.object(asking.checker,"run",run): self.assertEqual(("question",f"Draft {n}: answered"),self.turn())
        cmd,told = seen[-1]; self.assertEqual(kept["about"]+"\n\n"+kept["text"],told); self.assertEqual("",cmd[cmd.index("--tools")+1]); self.assertEqual(("sonnet","medium"),(cmd[cmd.index("--model")+1],cmd[cmd.index("--effort")+1]))
        d = self.one(n); self.assertEqual(("done",True),(d["state"],d["simulated"])); self.assertTrue(d["parts"]); self.assertEqual("wait",self.turn()[0]); self.assertEqual(["done"],self.state())
    def test_only_a_loop_that_brings_questions(self): self.ask(); self.loop.advice = False; self.assertEqual("wait",self.turn()[0]); self.assertEqual((["waiting"],False),(self.state(),NEXT in self.s.seen))
    def test_it_goes_before_a_product_owner_and_after_an_advisor(self):
        n = self.ask()
        with patch.object(self.loop,"look",lambda:self.fail("the Product Owner went first")): self.assertEqual("question",self.turn()[0])
        self.ask(2)
        with patch.object(self.loop,"advise",lambda:("question","x")): self.assertEqual(("question","x"),self.turn())
        self.assertEqual(["done","waiting"],self.state())
    def test_a_text_that_was_not_handed_out_waits_on_and_stops_nothing_else(self):
        n = self.ask(); self.s.no = "/sent?"; self.assertEqual(("question",f"Draft {n}: unsent"),self.turn()); self.assertEqual((["waiting"],2),(self.state(),self.see()["left"]["today"])); self.s.no = None
        with patch.object(self.loop,"look",lambda:("question","the Product Owner")): self.assertEqual("the Product Owner",self.turn()[1])      # it is left alone for a while, and the others go on
        self.assertEqual(["waiting"],self.state()); self.loop.rest.clear(); self.turn(); self.assertEqual(["done"],self.state())
    def test_the_yes_taken_back_in_between(self):
        self.ask(); self.agree(False); self.assertEqual("wait",self.turn()[0]); self.assertEqual(["waiting"],self.state()); self.agree(); self.turn(); self.assertEqual(["done"],self.state())
    def test_atlas_away_and_a_stop(self):
        n = self.ask(); self.s.down = 99; asked = []; real = asking.ask
        def ask(*a): asked.append(1); return real(*a)
        with patch.object(asking,"ask",ask):
            with self.assertRaisesRegex(RuntimeError,"kept for later"): self.turn()
            self.s.down = 0; self.ok("owner","controls/stop"); self.assertEqual(["asking"],self.state()); self.ok("owner","controls/resume",revision=self.get("owner","overview")["controls"]["revision"]); self.loop.due = 0; self.turn()
        self.assertEqual((["done"],1),(self.state(),len(asked)),"it is asked once")
    def test_a_stop_before_it_left_counts_nothing(self):
        self.ask()
        with patch.object(self.loop.c,"over",lambda:"All work was stopped"): self.turn()
        self.assertEqual(["waiting"],self.state())
    def test_it_ends_well_when_the_program_does_not(self):
        for n,(mode,paused) in enumerate((("quota","quota"),("credits","billing"),("ok",None)),1):
            with self.subTest(mode): self.ask(n); self.turn(mode); self.assertEqual(("failed",paused),(self.state()[-1],self.sql("SELECT paused FROM providers WHERE name='claude'")[0][0])); self.sql("UPDATE providers SET paused=NULL")
    def test_a_real_program_says_so(self):
        """Nothing real is asked here: the way is only told that it would be, and what comes back is made up."""
        n = self.ask(); real,said = self.s.call,[]
        def call(path,body=None,*a,**k):
            if path.endswith("/begin"): said.append(body)
            return real(path,body,*a,**k)
        self.s.call = call
        with patch.object(ways.Ways,"truly",True),patch.object(ways.Ways,"holds",lambda *a:None),patch.object(ways.Ways,"gateway",lambda *a:None),patch.object(asking,"ask",lambda *a:dict(outcome="failed",text="made up")): self.turn()
        self.assertEqual([dict(provider="claude",real=True)],said); self.assertFalse(self.one(n)["simulated"])

if __name__=="__main__": unittest.main()
