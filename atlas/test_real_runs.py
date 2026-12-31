"""TEAM-02. A run by a real AI is stored, counted and shown as one, and nothing else is."""
import unittest
from unittest.mock import patch
from api_case import ApiCase
import isolated, loop, ways

RESULT = dict(base="a"*40,commit="b"*40,diff="d",log="l",command="c",exit_code=0)
class Real(ApiCase):
    def setUp(self):
        super().setUp(); self.scoped("robot","worker"); self.scoped("phone","read","task"); self.scoped("judge","read","review")
        for p in ("claude","codex"): self.ok("owner",f"providers/{p}/switch",revision=1,enabled=True)
        for id in ("builder","checker"): self.ok("owner","crew",id=id,name=id.title(),duty="x",part="staff",provider="claude"); self.ok("owner",f"crew/{id}/switch",revision=1,enabled=True)
    def job(self,id,**more): self.ok("phone","tasks",id=id,title="x",agent="builder",needs_review=True)
    def see(self,id): return next(a for a in reversed(self.get("phone","overview")["attempts"]) if a["task"]==id)
    def claim(self,id,**more): return self.post("robot","workers/claim",**{**dict(task_id=id,revision=1,adapter="claude",agent="builder"),**more})
    def provider(self,name="claude"): p = next(p for p in self.get("phone","overview")["providers"] if p["name"]==name); return p["simulated"],p["real_runs"]

    # SHOWN-1
    def test_real_from_its_first_moment_and_after_a_crash(self):
        self.job("a"); self.job("b"); r = self.claim("a",real=True); self.assertEqual(r.status_code,200,r.text); self.assertEqual((self.see("a")["simulated"],self.see("a")["evidence"]),(0,"Waiting for the result"))
        self.clock += 60; self.ok("owner","workers/sweep"); self.assertEqual((self.see("a")["outcome"],self.see("a")["simulated"]),("interrupted",0)); self.assertEqual(self.provider(),(False,1))
        lease = self.claim("b").json()["lease_id"]; self.ok("robot","workers/finish",lease_id=lease,outcome="passed",evidence="x",result=RESULT); self.assertEqual(self.see("b")["simulated"],1); self.assertEqual(self.provider(),(False,1))
    def test_the_word_is_refused_where_nothing_real_can_run(self):
        self.job("a"); self.ok("phone","tasks",id="s",title="x")
        self.assertIn("no real run",self.claim("a",adapter="codex",real=True).json()["detail"]); self.assertEqual(self.claim("s",adapter="isolated",agent=None,real=True).status_code,422)
        for wrong in (False,"yes"): self.assertEqual(self.claim("a",real=wrong).status_code,422)
        self.claim("a",real=None); self.assertEqual(self.see("a")["simulated"],1)
        self.assertEqual(self.provider(),(True,0))
    # SHOWN-2
    def test_a_check_and_an_opinion(self):
        self.job("a"); lease = self.claim("a").json()["lease_id"]; self.ok("robot","workers/finish",lease_id=lease,outcome="passed",evidence="x",result=RESULT); body = dict(revision=3,number=1,agent="checker",provider="claude")
        self.assertIn("no real run",self.refused(422,"judge","tasks/a/check",**{**body,"provider":"codex"},real=True))
        self.assertFalse(self.ok("judge","tasks/a/check",**body,real=True)["simulated"]); self.assertEqual(self.provider(),(False,1)); self.assertEqual(self.see("a")["simulated"],1)
        self.ok("owner","crew/checker/versions",revision=2,instructions="Look twice"); self.ok("judge","tasks/a/review",revision=3,number=1,commit="b"*40,verdict="approved",evidence="x",agent="checker")
        self.ok("owner","crew/checker/versions/1/opinion",revision=3); self.refused(422,"judge","opinions/1/begin",provider="codex",real=True)
        self.assertFalse(self.ok("judge","opinions/1/begin",provider="claude",real=True)["simulated"])
        self.assertFalse(self.ok("judge","opinions/1/say",verdict="approved",evidence="x")["simulated"]); self.assertEqual(self.provider(),(False,2))
        self.assertEqual([r["real"] for r in self.get("phone","overview")["reviews"]],[1]); self.assertEqual([o["real"] for o in self.get("phone","crew/checker/versions")["versions"][0]["opinions"]],[1])
    # SHOWN-3
    def test_the_worker_says_what_it_starts(self):
        for options,real in ((["--fake",'["python3","x"]'],None),(["--gate","g","--box","b"],True),(["--gate","g","--box","b","--stand-in","{}"],None),(["--gate","g","--box","b","--stand-in","{}","--fake",'["python3","x"]'],None)):
            sent = []
            def post(base,token,path,body,*a,**k): sent.append(body); raise isolated.Ended("enough")
            with self.subTest(options), patch.object(isolated,"post",post), patch.object(isolated,"setting",lambda k:"t"), patch.object(isolated,"usable"), patch.object(isolated,"tidy"), patch.object(isolated,"program",lambda *a,**k:["x"]), patch.object(isolated.gate,"key",lambda p:"k"), \
                 patch.object(isolated.gate,"stand_in",lambda s:s), patch.object(isolated,"sign_in",lambda *a:type("R",(),dict(returncode=0,stdout='{"authMethod": "claude.ai"}',stderr=""))), patch("sys.argv",["isolated.py","t","1","--repo",".","--provider","claude","--test","[]","--proof","{}",*options]), self.assertRaises(SystemExit): isolated.main()
            self.assertEqual([b.get("real") for b in sent],[real])
        class S: 
            def ok(self,*a,**k): return dict(model=None)
        self.assertEqual([loop.Loop(S(),".","w","r",way=w).model("a",1) for w in (ways.Ways(),ways.Ways(("claude",),"g"))],[{},{"real":True}])
    # SHOWN-4
    def test_counted_apart(self):
        used = dict(model="m",fresh_tokens=5,cached_tokens=0,output_tokens=1,effort="low")
        for id,more in (("a",{}),("b",dict(real=True))):
            self.job(id); lease = self.claim(id,**more).json()["lease_id"]; self.ok("robot","workers/finish",lease_id=lease,outcome="passed",evidence="x",result=RESULT,usage=used)
        o = self.get("phone","overview"); self.assertEqual([(u["simulated"],u["attempts"],u["fresh_tokens"]) for u in o["usage"]],[(False,1,5),(True,1,5)])
        self.assertEqual([(g["task"],g["simulated"]) for g in o["usage_log"]["ledger"]],[("a",True),("b",False)]); self.assertTrue(all(p["last_real_epoch"]==self.clock for p in o["providers"] if p["name"]=="claude"))

if __name__=="__main__": unittest.main()
