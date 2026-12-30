"""Usage and cost: every figure is dated, and anything missing stays unknown."""
import unittest
from datetime import datetime, timezone
from api_case import ApiCase

DAY = 86400
class Costs(ApiCase):
    def setUp(self):
        super().setUp()
        self.scoped("robot","worker"); self.scoped("phone","read","task")
    def iso(self,seconds=0): return datetime.fromtimestamp(self.clock+seconds,timezone.utc).isoformat()
    def row(self,name="claude"): return next(r for r in self.get("phone","overview")["costs"] if r["provider"]==name)
    def reading(self,code=200,**kw):
        r = self.post("owner","costs/reading",**{**dict(provider="claude",observed_at=self.iso()),**kw})
        self.assertEqual(r.status_code,code,r.text)
    def feature(self,id,provider="claude",**kw):
        self.ok("phone","tasks",id=id,title="x")
        self.ok("phone",f"tasks/{id}/attempt",revision=1,provider=provider,outcome="passed",evidence="x",command="c",**kw)
        self.ok("owner",f"tasks/{id}/accept",revision=2)
    def month(self,cents=2000): return dict(cost_cents=cents,period_start=self.iso(-10*DAY),period_end=self.iso(20*DAY))

    def test_nothing_recorded_is_unknown(self):
        r = self.row()
        for k in ("reading_at","allowance_left_pct","resets_at_epoch","cost_cents","cost_per_feature_cents"): self.assertIsNone(r[k],k)
        self.assertEqual((r["blocked_seconds"],r["efforts"]),(0,{}))
        self.assertEqual({x["provider"] for x in self.get("phone","overview")["costs"]},{"claude","codex"})

    def test_a_reading_is_dated(self):
        self.reading(allowance_left_pct=40,resets_at=self.iso(3600))
        r = self.row(); self.assertEqual((r["allowance_left_pct"],r["resets_at_epoch"]),(40,self.clock+3600))
        self.assertEqual(r["reading_at"][:16],self.iso()[:16])
        self.assertIsNone(r["cost_cents"]); self.assertIsNone(self.row("codex")["reading_at"])

    def test_a_reading_expires_at_the_reset(self):
        self.reading(allowance_left_pct=0,resets_at=self.iso(3600))
        self.assertEqual(self.row()["allowance_left_pct"],0,"A real zero is a reading")
        self.clock += 3601
        self.assertIsNone(self.row()["allowance_left_pct"]); self.assertIsNotNone(self.row()["reading_at"])

    def test_the_latest_observation_wins_not_the_latest_entry(self):
        self.clock += DAY; self.reading(allowance_left_pct=70); self.reading(allowance_left_pct=10,observed_at=self.iso(-3600))
        self.assertEqual(self.row()["allowance_left_pct"],70)

    def test_a_partial_reading_does_not_hide_the_known_cost(self):
        self.reading(**self.month()); self.clock += 60; self.reading(allowance_left_pct=50)
        r = self.row(); self.assertEqual((r["cost_cents"],r["allowance_left_pct"]),(2000,50))

    def test_cost_per_accepted_feature(self):
        self.reading(**self.month())
        self.assertIsNone(self.row()["cost_per_feature_cents"],"Nothing accepted yet is not free")
        self.feature("a"); self.feature("b"); self.feature("c",provider="codex")
        self.ok("phone","tasks",id="d",title="x"); self.ok("phone","tasks/d/attempt",revision=1,provider="claude",outcome="failed",evidence="x")
        r = self.row(); self.assertEqual((r["accepted_in_period"],r["cost_per_feature_cents"]),(2,1000))
        self.assertIsNone(self.row("codex")["cost_per_feature_cents"])

    def test_only_features_from_the_paid_period_count(self):
        self.feature("early"); self.clock += 40*DAY
        self.reading(**self.month()); self.feature("now")
        self.assertEqual(self.row()["accepted_in_period"],1)

    def test_a_feature_with_no_accepted_date_makes_the_figure_unknown(self):
        self.reading(**self.month()); self.feature("a"); self.feature("b")
        self.sql("UPDATE tasks SET accepted_at=NULL WHERE id='b'")
        r = self.row(); self.assertIsNone(r["accepted_in_period"]); self.assertIsNone(r["cost_per_feature_cents"])

    def test_time_blocked(self):
        self.ok("robot","providers/claude/pause",reason="quota",detail="x"); self.clock += 600
        self.ok("robot","providers/claude/pause",reason="billing",detail="y"); self.clock += 600
        self.assertEqual(self.row()["blocked_seconds"],1200)
        rev = next(p for p in self.get("owner","overview")["providers"] if p["name"]=="claude")["revision"]
        self.ok("owner","providers/claude/resume",revision=rev); self.clock += 9999
        self.assertEqual(self.row()["blocked_seconds"],1200)
        self.clock += 31*DAY
        self.assertEqual(self.row()["blocked_seconds"],0,"Only the last 30 days")

    def test_effort(self):
        self.feature("a",effort="high"); self.feature("b")
        self.assertEqual(self.row()["efforts"],{"high":1,"unknown":1})

    def test_bad_readings_are_refused(self):
        for bad in (dict(),dict(allowance_left_pct=101),dict(allowance_left_pct=-1),dict(cost_cents=100),dict(allowance_left_pct=5,observed_at=self.iso(3600)),
                    dict(cost_cents=1,period_start=self.iso(5),period_end=self.iso()),dict(provider="other",allowance_left_pct=1),dict(cost_cents=-1,period_start=self.iso(-9),period_end=self.iso())):
            self.reading(422,**bad)
        self.refused(403,"phone","costs/reading",provider="claude",observed_at=self.iso(),allowance_left_pct=5)

if __name__=="__main__": unittest.main()
