"""Dependencies, cancellation, and limits on attempts and running time."""
import unittest
from api_case import ApiCase

class Limits(ApiCase):
    def setUp(self):
        super().setUp()
        self.scoped("phone","read","task"); self.scoped("robot","worker"); self.scoped("reader","read")
    def new(self,id,**kw): return self.ok("phone","tasks",id=id,title="synthetic "+id,**kw)
    def task(self,id): return next(t for t in self.get("owner","overview")["tasks"] if t["id"]==id)
    def attempt(self,id,outcome="failed",who="phone"):
        return self.post(who,f"tasks/{id}/attempt",revision=self.task(id)["revision"],provider="script",outcome=outcome,evidence="x",command="c")
    def claim(self,id,ttl=30): return self.post("robot","workers/claim",task_id=id,revision=self.task(id)["revision"],ttl=ttl)

    def test_a_task_waits_for_what_it_needs(self):
        self.new("a"); t = self.new("b",needs=["a"])
        self.assertEqual((t["needs"],t["blocked_by"]),(["a"],["a"]))
        for r in (self.attempt("b"),self.claim("b")):
            self.assertEqual(r.status_code,409); self.assertIn("Waiting for a",r.json()["detail"])
        self.attempt("a","passed")
        self.assertEqual(self.attempt("b").status_code,409,"A result nobody accepted is not finished")
        self.ok("owner","tasks/a/accept",revision=2)
        self.assertEqual(self.task("b")["blocked_by"],[])
        self.assertEqual(self.attempt("b","passed").status_code,200)

    def test_needs_must_exist_so_no_loop_can_form(self):
        self.refused(404,"phone","tasks",id="b",title="x",needs=["missing"])
        self.refused(404,"phone","tasks",id="b",title="x",needs=["b"])
        self.assertEqual(self.get("owner","overview")["tasks"],[])
        self.new("a"); self.assertEqual(self.new("c",needs=["a","a"])["needs"],["a"])

    def test_cancel_ends_work_and_is_final(self):
        self.new("a"); self.new("b",needs=["a"])
        lease = self.claim("a").json()
        self.refused(409,"phone","tasks/a/cancel",revision=1)
        self.refused(403,"reader","tasks/a/cancel",revision=2)
        self.assertEqual(self.ok("phone","tasks/a/cancel",revision=2)["status"],"cancelled")
        self.refused(409,"robot","workers/heartbeat",lease_id=lease["lease_id"])
        self.refused(409,"robot","workers/finish",lease_id=lease["lease_id"],outcome="passed",evidence="late")
        a = self.get("owner","overview")["attempts"][0]
        self.assertEqual((a["outcome"],a["evidence"]),("interrupted","cancelled"))
        self.assertEqual(self.attempt("a").status_code,409); self.assertEqual(self.claim("a").status_code,409)
        self.refused(409,"phone","tasks/a/cancel",revision=3)
        self.assertEqual(self.task("b")["blocked_by"],["a"])
        self.assertIn("cancelled",self.attempt("b").json()["detail"])

    def test_accepted_work_cannot_be_cancelled(self):
        self.new("a"); self.attempt("a","passed"); self.ok("owner","tasks/a/accept",revision=2)
        self.refused(409,"phone","tasks/a/cancel",revision=3)

    def test_attempts_run_out(self):
        self.new("a",max_attempts=2)
        for _ in range(2): self.assertEqual(self.attempt("a").status_code,200)
        for r in (self.attempt("a"),self.claim("a")):
            self.assertEqual(r.status_code,409); self.assertIn("2 of 2 attempts",r.json()["detail"])
        self.refused(403,"phone","tasks/a/limits",revision=3,max_attempts=3)
        self.ok("owner","tasks/a/limits",revision=3,max_attempts=3)
        self.assertEqual(self.attempt("a","passed").status_code,200)

    def test_every_task_has_a_limit(self):
        t = self.new("a")
        self.assertEqual((t["max_attempts"],t["max_seconds"]),(5,600))
        for bad in (dict(max_attempts=0),dict(max_attempts=21),dict(max_seconds=0),dict(max_seconds=3601)):
            self.refused(422,"phone","tasks",id="z",title="x",**bad)

    def test_heartbeats_cannot_outlast_the_time_limit(self):
        self.new("a",max_seconds=60)
        lease = self.claim("a",ttl=50).json(); start = self.clock
        self.clock += 40
        beat = self.ok("robot","workers/heartbeat",lease_id=lease["lease_id"],ttl=50)
        self.assertEqual(beat["expires_epoch"],start+60)
        self.clock += 21
        self.refused(409,"robot","workers/heartbeat",lease_id=lease["lease_id"],ttl=50)
        self.assertTrue(self.ok("owner","workers/sweep")["reclaimed"])
        self.assertIn("time limit",self.get("owner","overview")["attempts"][0]["evidence"])
        self.assertEqual(self.task("a")["status"],"failed")

    def test_changing_limits_does_not_orphan_a_running_worker(self):
        self.new("a"); lease = self.claim("a").json()
        self.assertIn("running",self.refused(409,"owner","tasks/a/limits",revision=2,max_attempts=9))
        self.ok("robot","workers/finish",lease_id=lease["lease_id"],outcome="passed",evidence="x")

    def test_short_limit_caps_the_first_lease(self):
        self.new("a",max_seconds=5); start = self.clock
        self.assertEqual(self.claim("a",ttl=60).json()["expires_epoch"],start+5)

if __name__=="__main__": unittest.main()
