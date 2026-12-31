"""FUEL-03: readings that a named sign-in sends. FUEL-20 and FUEL-21. Every reading is made up."""
import unittest
from datetime import datetime, timezone
from api_case import ApiCase

DAY = 86400
class Allowance(ApiCase):
    def setUp(self):
        super().setUp()
        for name,*scopes in (("reader","report"),("other","report"),("phone","read"),("both","read","report"),("robot","worker"),("job","task")): self.scoped(name,*scopes)
    def iso(self,s=0): return datetime.fromtimestamp(self.clock+s,timezone.utc).isoformat()
    def name(self,reader="reader",provider="claude"):
        now = next(r for r in self.get("phone","allowance")["readers"] if r["provider"]==provider)
        return self.ok("owner","allowance/"+provider,revision=now["revision"],reader=reader)
    def body(self,left=70,**kw): return {**dict(observed_at=self.iso(),left_pct=left,resets_at=self.iso(2*DAY)),**kw}
    def rows(self): return [r for r in self.get("phone","overview")["costs"] if r["provider"]=="claude"][0]
    def gauge(self): return next(g for g in self.get("phone","overview")["fuel"] if g["provider"]=="claude")

    def test_off_until_the_owner_names_a_sign_in(self):
        self.assertEqual([(None,False,None)]*2,[(r["reader"],r["signed_in"],r["last_sent"]) for r in self.get("phone","allowance")["readers"]])
        self.refused(403,"reader","allowance/claude/report",**self.body())
        for who in ("reader","phone","job","robot"): self.refused(403,who,"allowance/claude",revision=1,reader="reader")
        for bad,code in (("nobody",404),("phone",409),("both",409),("robot",409),("owner",404)): self.refused(code,"owner","allowance/claude",revision=1,reader=bad)
        self.assertEqual("reader",self.name()["reader"]); self.refused(409,"owner","allowance/claude",revision=1,reader="other")
        self.refused(422,"owner","allowance/other",revision=1,reader="reader")
        self.assertIsNone(self.rows()["allowance_left_pct"])
    def test_only_the_named_one_and_only_that(self):
        self.name()
        for who in ("other","both","phone","robot","job","owner"): self.refused(403,who,"allowance/claude/report",**self.body())
        self.refused(403,"reader","allowance/codex/report",**self.body())
        self.get("reader","allowance",403); self.get("reader","overview",403)
        self.refused(403,"reader","costs/reading",provider="claude",observed_at=self.iso(),allowance_left_pct=100)
        self.refused(403,"reader","fuel/claude",revision=1,enabled=False,keep_early=0,keep_middle=0,keep_last=0)
        self.refused(422,"reader","allowance/claude/report",**self.body(cost_cents=5))
        self.assertIsNone(self.rows()["allowance_left_pct"])
        self.ok("reader","allowance/claude/report",**self.body()); self.assertEqual(70,self.rows()["allowance_left_pct"])
        self.clock += 120; self.name("other"); self.refused(403,"reader","allowance/claude/report",**self.body())
        self.ok("other","allowance/claude/report",**self.body(60)); self.clock += 120; self.name(None); self.refused(403,"other","allowance/claude/report",**self.body())
    def test_a_revoked_reader_is_refused(self):
        self.name(); self.ok("owner","identities/reader/revoke")
        self.assertEqual(401,self.post("reader","allowance/claude/report",**self.body()).status_code)
        self.assertEqual(("reader",False),[(r["reader"],r["signed_in"]) for r in self.get("phone","allowance")["readers"] if r["provider"]=="claude"][0])
    def test_the_gauge_acts_on_it_and_on_typed_ones(self):
        self.name(); self.ok("owner","fuel/claude",revision=1,enabled=True,keep_early=40,keep_middle=20,keep_last=5)
        self.assertFalse(self.gauge()["may_start"])
        self.ok("reader","allowance/claude/report",**self.body(70)); self.assertTrue(self.gauge()["may_start"])
        self.clock += 1200; self.ok("reader","allowance/claude/report",**self.body(70,short_left_pct=4,short_resets_at=self.iso(3600)))
        self.assertIn("five-hour",self.gauge()["why"])
        self.clock += 3601; self.assertIn("more than an hour old",self.gauge()["why"])
        self.ok("owner","costs/reading",provider="claude",observed_at=self.iso(),allowance_left_pct=22,resets_at=self.iso(2*DAY))
        self.assertIn("22%",self.gauge()["why"]); self.assertFalse(self.gauge()["may_start"])
        self.clock += 60; self.ok("reader","allowance/claude/report",**self.body(80)); self.assertTrue(self.gauge()["may_start"])
    def test_a_repeat_is_stored_once(self):
        import app
        self.name(); b = self.body()
        for _ in range(2): self.assertEqual(200,self.post("reader","allowance/claude/report",rid="same",**b).status_code)
        self.assertEqual(409,self.post("reader","allowance/claude/report",rid="same",**{**b,"left_pct":99}).status_code)
        with app.db() as c: self.assertEqual(1,c.execute("SELECT count(*) FROM cost_readings").fetchone()[0])
        self.assertEqual(self.iso(),self.get("phone","allowance")["readers"][0]["last_sent"] or self.get("phone","allowance")["readers"][1]["last_sent"])
    def test_what_cannot_be_right_changes_nothing(self):
        self.name(); self.ok("reader","allowance/claude/report",**self.body(50)); self.clock += 600
        for code,kw in ((422,dict(observed_at=self.iso(120))),(422,dict(observed_at=self.iso(-3700))),(409,dict(observed_at=self.iso(-600))),(409,dict(observed_at=self.iso(-560))),
                (422,dict(resets_at=self.iso(-1))),(422,dict(resets_at=self.iso())),(422,dict(resets_at=self.iso(9*DAY))),(422,dict(resets_at=None)),(422,dict(left_pct=None)),(422,dict(left_pct=101)),(422,dict(left_pct=-1)),
                (422,dict(short_left_pct=5)),(422,dict(short_resets_at=self.iso(60))),(422,dict(short_left_pct=5,short_resets_at=self.iso(7*3600))),(422,dict(short_left_pct=5,short_resets_at=self.iso(-5)))):
            self.refused(code,"reader","allowance/claude/report",**self.body(90,**kw))
        self.assertEqual(50,self.rows()["allowance_left_pct"])
        self.ok("reader","allowance/claude/report",**self.body(90,observed_at=self.iso(30)))
        self.assertEqual(self.iso(),self.rows()["allowance_read_at"],"a clock a little ahead is not believed")

if __name__=="__main__": unittest.main()
