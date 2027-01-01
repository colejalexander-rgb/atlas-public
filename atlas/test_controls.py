"""The owner's stop switch, and approvals that work once, for one thing, for a short time."""
from datetime import datetime, timezone
import os, unittest
from api_case import ApiCase
import storage, recovery

class Stop(ApiCase):
    def setUp(self):
        super().setUp()
        self.scoped("phone","read","task","home"); self.scoped("robot","worker"); self.scoped("host","report")
        self.ok("owner","tasks",id="t",title="synthetic")
    def stop(self): return self.ok("owner","controls/stop")

    def test_stop_refuses_new_work_and_every_scoped_identity(self):
        self.stop()
        self.assertIn("stopped",self.refused(403,"phone","tasks",id="u",title="x"))
        self.get("phone","overview",403); self.get("robot","workers/status",403)
        self.refused(403,"robot","workers/claim",task_id="t",revision=1)
        # Status readings still arrive. They start nothing, and the owner needs them most while work is stopped.
        self.scoped("sensor","report"); at = datetime.fromtimestamp(self.clock,timezone.utc).isoformat()
        self.ok("sensor","status/report",reading=dict(id="pc",kind="host",mode="active",last_attempt="success",last_attempt_at=at,last_success_at=at,max_age_minutes=5,payload=dict(condition="up")))
        self.assertEqual(self.get("owner","status")["sources"][0]["condition"],"up"); self.get("sensor","overview",403)
        for path,body in (("tasks",dict(id="u",title="x")),("tasks/t/attempt",dict(revision=1,provider="script",outcome="failed",evidence="x")),
                          ("home",dict(revision=1,action="light-on"))):
            self.assertIn("stopped",self.refused(409,"owner",path,**body))
        data = self.get("owner","overview")
        self.assertTrue(data["controls"]["stopped"]); self.assertEqual(len(data["tasks"]),1)
        self.ok("owner","identities/host/revoke")

    def test_stop_ends_running_work(self):
        lease = self.ok("robot","workers/claim",task_id="t",revision=1)
        self.stop()
        data = self.get("owner","overview")
        self.assertEqual((data["tasks"][0]["status"],data["attempts"][0]["outcome"]),("failed","interrupted"))
        self.assertIn("stopped by the owner",data["attempts"][0]["evidence"])
        self.ok("owner","controls/resume",revision=data["controls"]["revision"])
        self.refused(409,"robot","workers/finish",lease_id=lease["lease_id"],outcome="passed",evidence="late")

    def test_a_run_ended_by_stop_is_no_failure(self):
        """The attempt is still used, and no wait or hold follows from it. A run that had died before the Stop still counts."""
        self.ok("owner","tasks",id="r",title="x",needs_review=True)
        task = lambda:next(t for t in self.get("owner","overview")["tasks"] if t["id"]=="r")
        def run(wait=0):
            self.ok("robot","workers/claim",task_id="r",revision=task()["revision"]); self.clock += wait; self.stop()
            self.ok("owner","controls/resume",revision=self.get("owner","overview")["controls"]["revision"])
        for _ in range(3): run()
        self.assertEqual((task()["attempts"],task()["failures"],task()["held"],task()["retry_at"]),(3,0,None,None))
        run(wait=7200)
        self.assertEqual((task()["attempts"],task()["failures"]),(4,1))
    def test_stop_survives_a_restart_and_works_twice(self):
        self.stop(); storage._initialized = None; self.stop()
        self.assertTrue(self.get("owner","overview")["controls"]["stopped"])

    def test_only_the_owner_and_only_from_a_current_page(self):
        self.refused(403,"phone","controls/stop")
        self.assertFalse(self.get("owner","overview")["controls"]["stopped"])
        old = self.stop()["revision"]
        self.ok("owner","controls/resume",revision=old)
        self.get("phone","overview")
        self.stop()
        self.refused(409,"owner","controls/resume",revision=old)
        self.assertTrue(self.get("owner","overview")["controls"]["stopped"])

class Approvals(ApiCase):
    def setUp(self):
        super().setUp()
        self.scoped("phone","read","home"); self.scoped("tablet","read","home")
        self.ok("owner","home",revision=1,action="observe-running")
    def ask(self,who="phone",revision=2): return self.ok(who,"approvals",action="restart",revision=revision)["id"]
    def restart(self,who,approval,revision=2): return self.post(who,"home",revision=revision,action="restart",approval=approval)
    def code(self,*a,**k): return self.restart(*a,**k).status_code

    def test_works_once(self):
        self.assertEqual(self.post("phone","home",revision=2,action="restart").status_code,403)
        a = self.ask()
        self.assertEqual(self.code("phone",a),409,"Not approved yet")
        self.ok("owner",f"approvals/{a}/approve",minutes=5)
        self.assertEqual(self.restart("phone",a).json()["state"],"starting")
        # Same device state again, so only the used approval can be the reason.
        self.sql("UPDATE device_state SET revision=2,state='running'")
        r = self.restart("phone",a)
        self.assertEqual(r.status_code,409); self.assertIn("already used",r.json()["detail"])

    def test_replaying_the_request_does_not_act_again(self):
        a = self.ask(); self.ok("owner",f"approvals/{a}/approve")
        body = dict(revision=2,action="restart",approval=a)
        first = self.post("phone","home",rid="same",**body).json()
        self.assertEqual(self.post("phone","home",rid="same",**body).json(),first)
        self.assertEqual(self.sql("SELECT revision FROM device_state"),[(3,)])

    def test_expires(self):
        a = self.ask(); self.ok("owner",f"approvals/{a}/approve",minutes=5)
        self.clock += 301
        self.sql("UPDATE device_state SET observed=?",self.clock)
        r = self.restart("phone",a)
        self.assertEqual(r.status_code,409); self.assertIn("expired",r.json()["detail"])
        self.assertEqual([x["status"] for x in self.get("phone","approvals")],["expired"])
        b = self.ask(); self.clock += 16*60
        self.assertIn("expired",self.refused(409,"owner",f"approvals/{b}/approve"))

    def test_covers_one_person_and_one_state(self):
        a = self.ask(); self.ok("owner",f"approvals/{a}/approve")
        self.assertEqual(self.code("tablet",a),409)
        self.assertEqual(self.code("phone",a,revision=3),409)
        self.assertEqual(self.code("phone","nonsense"),409)
        self.assertEqual(self.get("tablet","approvals"),[],"One client must not see another's requests")
        self.assertEqual(self.code("phone",a),200)

    def test_only_the_owner_decides(self):
        a = self.ask()
        self.refused(403,"phone",f"approvals/{a}/approve")
        self.ok("owner",f"approvals/{a}/deny")
        self.assertEqual(self.code("phone",a),409)
        self.refused(409,"owner",f"approvals/{a}/approve")

    def test_stop_and_recovery_cancel_approvals(self):
        a = self.ask(); self.ok("owner",f"approvals/{a}/approve"); b = self.ask()
        recovery.check(self.path,self.path+".copy")
        rev = self.ok("owner","controls/stop")["revision"]; self.ok("owner","controls/resume",revision=rev)
        self.assertEqual(self.code("phone",a),409); self.refused(409,"owner",f"approvals/{b}/approve")
        self.path += ".copy"
        self.assertEqual(self.sql("SELECT DISTINCT status FROM approvals"),[("cancelled",)])

    def test_requests_cannot_pile_up(self):
        for _ in range(5): self.ask()
        self.refused(409,"phone","approvals",action="restart",revision=2)

if __name__=="__main__": unittest.main()
