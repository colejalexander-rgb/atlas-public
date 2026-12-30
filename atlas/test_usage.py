"""Usage is logged by task, typed entries stay apart from simulated attempts, and unknown stays unknown."""
from datetime import datetime, timezone
import unittest
from api_case import ApiCase

class Usage(ApiCase):
    def setUp(self):
        super().setUp()
        self.scoped("phone","read","task")
        self.ok("owner","tasks",id="t",title="synthetic")
    def now(self,back=0): return datetime.fromtimestamp(self.clock-back,timezone.utc).isoformat()
    def log(self,**over):
        return self.ok("owner","usage",**{**dict(task_id="t",provider="claude",observed_at=self.now()),**over})
    def view(self): return self.get("owner","overview")["usage_log"]

    def test_a_missing_figure_makes_the_total_unknown(self):
        self.log(fresh_tokens=10,output_tokens=0,outcome="failed")
        self.log(fresh_tokens=5,outcome="passed")
        [g] = self.view()["typed"]
        self.assertEqual((g["attempts"],g["passed"],g["failed"],g["fresh_tokens"],g["output_tokens"],g["cached_tokens"],g["accepted"]),
                         (2,1,1,15,None,None,False))

    def test_typed_entries_never_join_the_simulated_ledger(self):
        self.log(fresh_tokens=1000)
        self.ok("owner","tasks/t/attempt",revision=1,provider="claude",outcome="passed",evidence="x",command="c",fresh_tokens=7)
        self.ok("owner","tasks/t/accept",revision=2)
        v = self.view()
        self.assertEqual([g["fresh_tokens"] for g in v["typed"]],[1000])
        self.assertEqual([(g["fresh_tokens"],g["accepted"]) for g in v["ledger"]],[(7,True)])
        attempts = self.get("owner","overview")["attempts"]
        self.assertEqual([a["recorded_at"] for a in attempts],[self.clock])

    def test_a_failed_run_a_retry_and_a_handoff_count_one_feature(self):
        for rev,provider,outcome in ((1,"codex","failed"),(2,"claude","passed")):
            self.ok("owner","tasks/t/attempt",revision=rev,provider=provider,outcome=outcome,evidence="x",command="c")
        self.ok("owner","tasks/t/accept",revision=3)
        data = self.get("owner","overview")
        self.assertEqual((data["accepted"],len(data["attempts"])),(1,2))
        self.assertEqual(sorted((g["provider"],g["passed"],g["failed"]) for g in data["usage_log"]["ledger"]),[("claude",1,0),("codex",0,1)])

    def test_an_unknown_task_has_unknown_acceptance(self):
        self.log(task_id="outside-atlas")
        self.assertIsNone(self.view()["typed"][0]["accepted"])

    def test_owner_only_replay_safe_and_removable(self):
        body = dict(task_id="t",provider="codex",observed_at=self.now())
        self.refused(403,"phone","usage",**body)
        a = self.post("owner","usage",rid="one",**body).json()
        self.assertEqual(self.post("owner","usage",rid="one",**body).json(),a)
        self.assertEqual(self.view()["total_entries"],1)
        self.refused(403,"phone",f"usage/{a['id']}/remove")
        self.ok("owner",f"usage/{a['id']}/remove")
        self.assertEqual((self.view()["total_entries"],self.sql("SELECT count(*) FROM usage_log")),(0,[(1,)]))
        self.refused(404,"owner",f"usage/{a['id']}/remove")

    def test_bad_entries_are_refused(self):
        for over in (dict(observed_at=self.now(-3600)),dict(fresh_tokens=-1),dict(fresh_tokens=10**30),dict(provider="other"),dict(task_id="a b"),dict(prompt="no free text")):
            self.refused(422,"owner","usage",**{**dict(task_id="t",provider="claude",observed_at=self.now()),**over})

class Backup(ApiCase):
    def report(self,**backup):
        self.clock += 1
        now = datetime.fromtimestamp(self.clock,timezone.utc).isoformat()
        self.ok("owner","status/report",reading=dict(id="pc",kind="host",mode="active",last_attempt="success",last_attempt_at=now,last_success_at=now,
            max_age_minutes=5,payload=dict(condition="up",backup=backup)))
        return [a["text"] for a in self.get("owner","status")["alerts"] if a["key"]=="backup"]
    def old(self,hours): return datetime.fromtimestamp(self.clock-hours*3600,timezone.utc).isoformat()

    def test_older_than_48_hours_is_flagged_whatever_the_reporter_asks(self):
        self.assertEqual(self.report(result="success",completed_at=self.old(47),target_hours=1000,restore_verified=True),[])
        self.assertEqual(self.report(result="success",completed_at=self.old(60),target_hours=1000,restore_verified=True),["pc: backup is 60 hours old"])

    def test_a_failed_run_still_shows_how_old_the_good_copy_is(self):
        self.assertEqual(self.report(result="error",completed_at=self.old(10)),["pc: the last backup failed"])
        self.assertEqual(self.report(result="error",completed_at=self.old(72)),["pc: the last backup failed and the newest good copy is 72 hours old"])

if __name__=="__main__": unittest.main()
