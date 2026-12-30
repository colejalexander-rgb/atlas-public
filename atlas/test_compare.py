"""The two providers side by side: actual cost apart from estimates, and a shared feature counted once."""
from datetime import datetime, timezone
import unittest
from api_case import ApiCase

class Compare(ApiCase):
    def setUp(self):
        super().setUp()   # 28 December 2026
        for t in ("a","b"): self.ok("owner","tasks",id=t,title=t)
    def now(self): return datetime.fromtimestamp(self.clock,timezone.utc).isoformat()
    def attempt(self,task,rev,provider,outcome):
        self.ok("owner",f"tasks/{task}/attempt",revision=rev,provider=provider,outcome=outcome,evidence="x",command="c")
    def view(self,month=""): return self.get("owner","compare"+month)
    def cost(self,provider,cents):
        self.ok("owner","costs/reading",provider=provider,observed_at=self.now(),cost_cents=cents,period_start="2026-12-01T00:00:00Z",period_end="2027-01-01T00:00:00Z")

    def test_a_handoff_counts_one_feature_and_shows_as_mixed(self):
        self.attempt("a",1,"codex","failed"); self.attempt("a",2,"claude","passed"); self.ok("owner","tasks/a/accept",revision=3)
        self.attempt("b",1,"claude","passed"); self.ok("owner","tasks/b/accept",revision=2)
        self.cost("claude",2000); self.cost("codex",2000)
        v = self.view()
        self.assertEqual((v["combined"]["accepted"],v["combined"]["mixed"],v["combined"]["subscription_cents"],v["combined"]["cost_per_feature_cents"]),(2,1,4000,2000))
        codex,claude = sorted(v["providers"],key=lambda p:p["provider"]!="codex")
        self.assertEqual((codex["failed"],codex["retries"],codex["accepted_alone"],claude["retries"],claude["accepted_alone"]),(1,0,0,1,1))
    def test_a_yearly_cost_is_shared_across_its_months(self):
        self.ok("owner","costs/reading",provider="claude",observed_at=self.now(),cost_cents=36500,period_start="2026-01-01T00:00:00+00:00",period_end="2027-01-01T00:00:00+00:00")
        claude = next(p for p in self.view()["providers"] if p["provider"]=="claude")
        self.assertEqual(claude["subscription_cents"],3100)
    def paid(self,cents,start,end,month=""):
        self.ok("owner","costs/reading",provider="claude",observed_at=self.now(),cost_cents=cents,period_start=start,period_end=end)
        return self.claude(month)
    def claude(self,month=""): return next(p["subscription_cents"] for p in self.view(month)["providers"] if p["provider"]=="claude")
    def test_a_month_adds_up_every_period_that_touches_it(self):
        self.assertIsNone(self.paid(2000,"2026-12-15T00:00:00Z","2027-01-15T00:00:00Z"),"1 to 14 December is not covered")
        self.assertEqual(self.paid(2000,"2026-11-15T00:00:00Z","2026-12-15T00:00:00Z"),2030)   # 14/30 and 17/31 of $20
        self.assertIsNone(self.claude("?month=2026-11"))
    def test_a_month_not_yet_paid_to_today_is_unknown(self):
        self.assertIsNone(self.paid(2000,"2026-11-20T00:00:00Z","2026-12-20T00:00:00Z"))
    def test_overlapping_periods_are_not_counted_twice(self):
        year = "2026-01-01T00:00:00Z","2027-01-01T00:00:00Z"
        self.assertEqual(self.paid(36500,*year),3100)
        self.assertEqual(self.paid(73000,*year),6200,"a later reading of the same period replaces it")
        # The newer reading prices its own ten days. The year still prices the other 21.
        self.assertEqual(self.paid(1000,"2026-12-11T00:00:00Z","2026-12-21T00:00:00Z"),5200)
    def test_periods_typed_in_local_time_cover_the_whole_month(self):
        self.assertEqual(self.paid(2000,"2026-12-01T00:00:00-06:00","2027-01-01T00:00:00-06:00"),2000)
        self.assertEqual(self.paid(2000,"2026-12-01T00:00:00+10:00","2027-01-01T00:00:00+10:00"),2000)
    def test_a_missing_cost_makes_the_total_unknown(self):
        self.cost("claude",2000)
        self.assertIsNone(self.view()["combined"]["subscription_cents"])
    def test_estimate_uses_a_dated_rate_and_stays_apart(self):
        self.ok("owner","usage",task_id="a",provider="claude",observed_at=self.now(),fresh_tokens=1_000_000,cached_tokens=0,output_tokens=500_000)
        claude = lambda: next(p for p in self.view()["providers"] if p["provider"]=="claude")
        self.assertIsNone(claude()["api_equivalent_cents"],"no rate read yet")
        self.ok("owner","compare/rate",provider="claude",observed_at=self.now(),fresh_cents=300,cached_cents=30,output_cents=1500)
        self.assertEqual((claude()["api_equivalent_cents"],claude()["subscription_cents"]),(1050,None))
        self.ok("owner","usage",task_id="a",provider="claude",observed_at=self.now(),fresh_tokens=5)
        self.assertIsNone(claude()["api_equivalent_cents"],"one missing figure makes it unknown")
    def test_months_are_separate_and_checked(self):
        self.attempt("a",1,"codex","failed")
        self.assertEqual(sum(p["attempts"] for p in self.view("?month=2026-11")["providers"]),0)
        self.assertEqual(sum(p["attempts"] for p in self.view("?month=2026-12")["providers"]),1)
        self.get("owner","compare?month=2026-13",422)

class Index(ApiCase):
    def setUp(self):
        super().setUp(); self.scoped("phone","read")
    def entry(self,**over):
        return {**dict(revision=1,project="atlas",source="colejalexander-rgb/Atlas",verified="verify.py passed",next="Home day"),**over}
    def test_index_is_revisioned_and_owner_written(self):
        self.ok("owner","projects",**self.entry())
        self.refused(409,"owner","projects",**self.entry(next="stale"))
        self.ok("owner","projects",**self.entry(revision=2,blocker="box"))
        [p] = self.get("phone","projects")
        self.assertEqual((p["revision"],p["blocker"],p["next"]),(3,"box","Home day"))
        self.refused(403,"phone","projects",**self.entry(revision=3))
    def test_secrets_are_refused(self):
        for bad in ("password: hunter22x","api_key=abcdef123456","ghp_"+"a"*30,"-----BEGIN RSA PRIVATE KEY-----"):
            self.assertIn("password manager",self.refused(422,"owner","projects",**self.entry(next=bad)))
            self.refused(422,"owner","memory",revision=1,project="P",note=bad)
        self.ok("owner","memory",revision=1,project="P",note="Keep the password in the password manager. Token handling is tested.")
    def test_an_earlier_note_comes_back_as_a_new_revision(self):
        for rev,note in ((1,"first"),(2,"second")): self.ok("owner","memory",revision=rev,project="P",note=note)
        self.refused(409,"owner","memory/rollback",revision=2,project="P",to=2)
        self.assertEqual(self.ok("owner","memory/rollback",revision=3,project="P",to=2)["revision"],4)
        self.assertEqual([(h["revision"],h["note"]) for h in self.get("owner","memory/P/history")],[(4,"first"),(3,"second"),(2,"first")])
        self.get("phone","memory/P/history",403)

if __name__=="__main__": unittest.main()
