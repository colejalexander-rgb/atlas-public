"""FUEL-01. The gauge holds agents back, says why, and never lets anything start that was refused before."""
import unittest
from datetime import datetime, timezone
from api_case import ApiCase
import fuel

DAY = 86400
class Fuel(ApiCase):
    def setUp(self):
        super().setUp()
        self.scoped("robot","worker"); self.scoped("phone","read","task")
        self.ok("owner","providers/claude/switch",revision=1,enabled=True); self.count = 0
    def iso(self,seconds=0): return datetime.fromtimestamp(self.clock+seconds,timezone.utc).isoformat()
    def gauge(self,name="claude"): return next(f for f in self.get("phone","overview")["fuel"] if f["provider"]==name)
    def set(self,on=True,early=40,middle=20,last=5): return self.ok("owner","fuel/claude",revision=self.gauge()["revision"],enabled=on,keep_early=early,keep_middle=middle,keep_last=last)
    def read(self,left,resets=5*DAY,**kw): self.ok("owner","costs/reading",**{**dict(provider="claude",observed_at=self.iso(),allowance_left_pct=left,resets_at=self.iso(resets)),**kw})
    def claim(self,adapter="claude"):
        """The refusal, or None when the claim went through. A lease taken here is ended again."""
        self.count += 1; id = f"t{self.count}"; self.ok("phone","tasks",id=id,title="x")
        r = self.post("robot","workers/claim",task_id=id,revision=1,adapter=adapter)
        if r.status_code==200: self.ok("robot","workers/finish",lease_id=r.json()["lease_id"],outcome="failed",evidence="x"); return None
        self.assertEqual(r.status_code,409,r.text); return r.json()["detail"]

    # FUEL-1
    def test_what_is_kept_shrinks_exactly_three_days_and_one_day_before_the_reset(self):
        self.set()
        for resets,keep in ((3*DAY+1,40),(3*DAY,20),(DAY+1,20),(DAY,5),(60,5)):
            self.read(keep+5,resets); self.assertIn("kept for the owner",self.claim(),resets); self.assertEqual(self.gauge()["usable_pct"],0)
            self.clock += 1; self.read(keep+6,resets); g = self.gauge(); self.assertEqual((g["kept_pct"],g["usable_pct"],g["may_start"]),(keep,6,True))
            self.assertIsNone(self.claim(),resets); self.clock += 8*DAY

    # FUEL-2
    def test_a_reading_that_cannot_be_trusted_allows_nothing(self):
        self.set(); self.assertIn("Nobody has read",self.claim())
        self.ok("owner","costs/reading",provider="claude",observed_at=self.iso(),allowance_left_pct=90); self.assertIn("no reset time",self.claim())
        self.clock += 1; self.read(90); self.clock += 3600; self.assertIsNone(self.claim())
        self.clock += 1; self.assertIn("more than an hour old",self.claim()); self.assertIsNone(self.gauge()["opens_at_epoch"])
        self.read(90,60); self.clock += 60; self.assertIn("has reset since",self.claim())
    def test_an_old_reading_still_knows_when_the_week_resets(self):
        self.set(); self.read(90); reset = self.clock+5*DAY; self.clock += 3601; g = self.gauge()
        self.assertEqual((g["may_start"],g["kept_pct"],g["usable_pct"],g["opens_at_epoch"]),(False,None,None,None)); self.assertAlmostEqual(g["resets_at_epoch"],reset,places=3)
        self.clock = reset; self.assertIsNone(self.gauge()["resets_at_epoch"],"That reset is over")
    def test_the_five_hour_limit_holds_until_it_resets(self):
        self.set(); self.read(90,short_left_pct=10,short_resets_at=self.iso(1800))
        self.assertIn("five-hour",self.claim()); self.assertEqual(self.gauge()["opens_at_epoch"],self.clock+1800)
        self.clock += 60; self.read(90); self.assertIn("five-hour",self.claim(),"A weekly reading does not hide it")
        self.clock += 1740; self.assertIsNone(self.claim())
        self.read(90,short_left_pct=11,short_resets_at=self.iso(1800)); self.assertIsNone(self.claim())
    def test_a_five_hour_reading_needs_both_parts(self):
        for kw in (dict(short_left_pct=5),dict(short_resets_at=self.iso(9))): self.refused(422,"owner","costs/reading",provider="claude",observed_at=self.iso(),allowance_left_pct=5,**kw)

    def test_one_reading_does_not_pay_for_job_after_job(self):
        self.set(); self.read(56)
        for n in range(3): self.clock += 60; self.assertEqual(self.gauge()["jobs_since_reading"],n); self.assertIsNone(self.claim(),n)
        self.clock += 60; g = self.gauge(); self.assertIn("About 41% of the week is left after 3 jobs",self.claim()); self.assertEqual(g["opens_at_epoch"],self.clock-240+2*DAY)
        self.read(56); self.assertIsNone(self.claim(),"A new reading already includes them")
    def test_a_job_running_across_the_reading_still_counts(self):
        self.set(); self.read(51); self.ok("phone","tasks",id="long",title="x"); self.ok("robot","workers/claim",task_id="long",revision=1,adapter="claude",ttl=30)
        self.clock += 10; self.read(51); g = self.gauge(); self.assertEqual((g["jobs_since_reading"],g["usable_pct"],g["may_start"]),(1,6,True))
        self.clock += 1; self.read(45); self.assertFalse(self.gauge()["may_start"])
    def test_a_reading_ahead_of_the_clock_is_not_believed(self):
        self.set(); self.clock += DAY; self.read(90); self.clock -= DAY; self.assertIn("ahead of Atlas's clock",self.claim())
        self.setUp(); self.set(); self.read(90,observed_at=self.iso(50)); self.clock += 10; self.read(3); self.clock += 45; self.assertIn("3% of the week",self.claim())

    # FUEL-3
    def test_it_says_when_work_could_start_again(self):
        self.set()
        for left,resets,opens in ((40,5*DAY,2*DAY),(25,5*DAY,4*DAY),(15,2*DAY,DAY),(10,5*DAY,5*DAY),(0,60,60)):
            self.clock += 1; self.read(left,resets); self.assertEqual(self.gauge()["opens_at_epoch"],self.clock+opens,(left,resets))
        self.clock += 1; self.read(20,3*DAY,short_left_pct=0,short_resets_at=self.iso(3600)); self.assertEqual(self.gauge()["opens_at_epoch"],self.clock+2*DAY)
        self.clock += 1; self.read(90,1800,short_left_pct=0,short_resets_at=self.iso(3000)); self.assertEqual(self.gauge()["opens_at_epoch"],self.clock+3000,"The five-hour limit can outlast the week")
        self.clock += 1; self.read(50,5*DAY); self.clock += 3600; self.assertIsNone(self.gauge()["opens_at_epoch"])

    # FUEL-6 and FUEL-7
    def week(self,*steps,reset=6*DAY):
        """Readings of one week: (hours later, percent left, jobs that ran in between)."""
        end = self.clock+reset
        for later,left,ran in steps:
            for _ in range(ran): self.clock += 60; self.ok("phone","tasks",id=f"j{self.clock}",title="x"); lease = self.ok("robot","workers/claim",task_id=f"j{self.clock}",revision=1,adapter="claude",ttl=120)["lease_id"]; self.clock += 60; self.ok("robot","workers/finish",lease_id=lease,outcome="failed",evidence="x")
            self.clock += later*3600-ran*120; self.read(left,end-self.clock)
        return end
    def test_the_owners_use_and_a_jobs_use_are_measured_apart(self):
        self.week((0,100,0),(12,94,0)); g = self.gauge(); self.assertEqual((g["owner_pct_per_day"],g["left_at_reset_pct"]),(None,None),"12 hours is too little")
        end = self.clock+5.5*DAY; self.week((12,88,0),(4,81,4),(1,81,0),reset=5.5*DAY); g = self.gauge()
        self.assertEqual((g["jobs_measured"],g["job_pct"]),(4,None),"Four jobs are too few"); self.assertAlmostEqual(g["owner_pct_per_day"],12/25*24)
        self.week((4,75,4),reset=end-self.clock); g = self.gauge(); rate = 12/25
        self.assertEqual(g["jobs_measured"],8); self.assertAlmostEqual(g["job_pct"],(13-8*rate)/8)
        self.assertAlmostEqual(g["left_at_reset_pct"],75-rate*(end-self.clock)/3600)
    def test_a_reset_or_refill_is_not_use(self):
        self.week((0,50,0),(24,40,0),reset=2*DAY); self.clock += 2*DAY; self.week((0,90,0),(1,95,0),(1,94,0)); g = self.gauge()
        self.assertAlmostEqual(g["owner_pct_per_day"],11/25*24)
        self.clock += 29*DAY; self.assertIsNone(self.gauge()["owner_pct_per_day"],"Old weeks no longer count")
    def test_heavy_use_by_the_owner_keeps_more(self):
        self.set(); end = self.week((0,100,0),(24,85,0)); g = self.gauge()          # 15% a day with five days to go
        self.assertAlmostEqual(g["kept_pct"],75); self.assertAlmostEqual(g["left_at_reset_pct"],10); self.assertIsNone(g["runs_out_at_epoch"])
        self.assertIsNone(self.claim()); self.clock += 1; self.read(79,end-self.clock); self.assertIn("kept for the owner",self.claim())
        g = self.gauge(); at = g["opens_at_epoch"]; rate = g["owner_pct_per_day"]
        self.assertLess(self.clock,at); self.assertAlmostEqual(rate*(end-at)/DAY,79-5,delta=.01,msg="Opens when the owner's remaining days need less than what is left")
    def test_it_warns_when_the_week_would_run_out(self):
        self.set(); start = self.clock; self.week((0,100,0),(24,70,0)); g = self.gauge()
        self.assertAlmostEqual(g["pace_pct_per_day"],30); self.assertAlmostEqual(g["runs_out_at_epoch"],start+DAY+70/30*DAY,delta=1); self.assertEqual(g["left_at_reset_pct"],0); self.assertFalse(g["may_start"])
    def test_measured_jobs_replace_the_careful_default(self):
        self.set(); self.week((0,100,0),(24,100,0),(1,95,5)); self.assertAlmostEqual(self.gauge()["job_pct"],1)
        g = self.gauge(); use = dict(owner_pct_per_day=0,job_pct=1,pace_pct_per_day=None,jobs_since_reading=0); now = self.clock
        for left,ok in ((41.5,False),(41.6,True)): self.assertEqual(fuel.decide(g,(left,now,now+5*DAY),None,use,now)["may_start"],ok,left)

    def test_a_job_too_small_to_see_still_counts(self):
        self.week((0,41.5,0),(1,41.5,5)); self.set(); g = self.gauge(); self.assertEqual((g["job_pct"],g["may_start"]),(0,True))
        self.clock += 1; self.assertIsNone(self.claim()); self.clock += 1; self.assertIsNotNone(self.claim())
    def test_a_dead_worker_counts_only_until_its_lease_ran_out(self):
        end = self.clock+6*DAY; self.read(100,6*DAY); self.ok("phone","tasks",id="dead",title="x"); self.ok("robot","workers/claim",task_id="dead",revision=1,adapter="claude",ttl=30)
        self.clock += 3600; self.read(100,end-self.clock); self.clock += 2*DAY; self.read(60,end-self.clock)
        self.assertAlmostEqual(self.gauge()["owner_pct_per_day"],20)
    def test_a_corrected_typo_is_not_use(self):
        self.read(100); self.clock += DAY; self.read(10,4*DAY); self.read(90,4*DAY); g = self.gauge()
        self.assertAlmostEqual(g["owner_pct_per_day"],10)
        self.clock += 3600; self.read(40,4*DAY-3600); self.assertLessEqual(self.gauge()["kept_pct"],100)

    # FUEL-4
    def test_only_the_owner_sets_it_on_the_current_page(self):
        body = dict(revision=1,enabled=True,keep_early=40,keep_middle=20,keep_last=5)
        for who in ("robot","phone"): self.refused(403,who,"fuel/claude",**body)
        self.ok("owner","fuel/claude",**body); self.refused(409,"owner","fuel/claude",**body)
        self.refused(422,"owner","fuel/claude",**{**body,"revision":2,"keep_last":30}); self.refused(422,"owner","fuel/claude",**{**body,"revision":2,"keep_early":101})
        self.assertEqual((self.gauge()["keep_last"],self.gauge("codex")["enabled"]),(5,False))
    def test_it_only_holds_work_back(self):
        self.assertIsNone(self.claim(),"Off, claims are as before"); self.set(); self.assertIsNotNone(self.claim())
        self.assertIsNone(self.claim("job-search"),"Work without a provider is never held"); self.assertIsNone(self.claim("isolated"))
        self.read(90); p = next(p for p in self.get("owner","overview")["providers"] if p["name"]=="claude")
        self.ok("owner","providers/claude/switch",revision=p["revision"],enabled=False); self.assertIn("switched off",self.claim(),"A full tank switches nothing on")
    def test_a_running_attempt_is_left_alone(self):
        self.set(); self.read(90); self.ok("phone","tasks",id="long",title="x"); lease = self.ok("robot","workers/claim",task_id="long",revision=1,adapter="claude")["lease_id"]
        self.clock += 1; self.read(0); self.ok("robot","workers/heartbeat",lease_id=lease)
    def test_a_database_from_before_the_gauge_opens(self):
        self.get("owner","overview"); self.sql("DROP TABLE fuel"); self.sql("DROP INDEX cost_readings_short_left_pct"); self.sql("ALTER TABLE cost_readings DROP COLUMN short_left_pct"); self.sql("ALTER TABLE cost_readings DROP COLUMN short_resets_at")
        import storage; storage._initialized = None; self.assertFalse(self.gauge()["enabled"]); self.set(); self.read(90); self.assertIsNone(self.claim())

if __name__=="__main__": unittest.main()
