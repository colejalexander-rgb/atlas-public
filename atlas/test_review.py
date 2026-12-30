"""What a second reviewer found on 28 December. Each of these failed before it was fixed."""
import unittest
from api_case import ApiCase
import screen
from test_resolver import READING

H = "ZCZC-WXR-TOR-039001+0045-3630000-KABC/NWS-"

class Found(ApiCase):
    def setUp(self):
        super().setUp(); self.scoped("report","report"); self.scoped("phone","home","read","task")
    def dns(self,**changes): return self.ok("report","dns/report",**{**READING,**changes})
    def check(self):
        import alerts, core
        with core.store() as c: alerts.check(c)
    def over(self): return self.sql("SELECT count(*) FROM notices WHERE kind='recovery'")[0][0]
    def test_unreadable_is_not_fixed(self):
        self.dns(blocking="disabled")
        self.dns(answering=False,api_ok=False,blocking="unknown"); self.clock += 601
        self.dns(answering=False,api_ok=False,blocking="unknown"); self.check()
        self.assertEqual(self.over(),0)
    def test_reporters_can_be_forgotten(self):
        self.dns(answering=False)
        self.refused(403,"phone","dns/forget",resolver="sample-pihole")
        self.ok("owner","dns/forget",resolver="sample-pihole")
        self.assertEqual(self.sql("SELECT count(*) FROM alerts"),[(0,)])
        self.ok("report","radio/report",receiver="attic",decoder="ok",headers=[])
        self.ok("owner","radio/forget",receiver="attic")
        self.assertEqual(self.get("owner","radio")["receivers"],[])
    def test_one_receiver_cannot_push_out_another(self):
        self.clock = 1798502400.0
        self.ok("report","radio/report",receiver="attic",decoder="ok",headers=[H])
        for n in range(6): self.ok("report","radio/report",receiver="shed",decoder="ok",headers=[H.replace("039001",f"{n*10+i:06d}") for i in range(10)])
        self.assertEqual(self.sql("SELECT count(*) FROM radio_events WHERE receiver='attic'"),[(1,)])
        self.assertEqual(self.sql("SELECT count(*) FROM radio_events WHERE receiver='shed'"),[(40,)])
    def test_a_reused_radio_id_with_new_words_is_refused(self):
        self.assertEqual(self.post("report","radio/report",rid="one",receiver="attic",decoder="ok",headers=[]).status_code,200)
        self.assertEqual(self.post("report","radio/report",rid="one",receiver="attic",decoder="ok",headers=[H]).status_code,409)
    def test_this_projects_own_secrets_are_refused(self):
        made_up = "x"*24
        for text in (f"ATLAS_OWNER_TOKEN={made_up}",f"PIHOLE_WEB_PASSWORD='{made_up}'",f"access_token: {made_up}",
                     f"client_secret={made_up}",f"Authorization: Bearer {made_up}","the password is hunter22!",
                     f"eyJ{made_up}.{made_up}.{made_up}","AIza"+"b"*35):
            self.assertTrue(screen.secret(text),text)
        for text in ("Keep the password in the password manager","Bearer authentication required","The password is stored there",
                     "fresh_tokens: 1200000"):
            self.assertFalse(screen.secret(text),text)
    def say(self,text,rid=None): return self.post("phone","voice",rid=rid,source="kitchen",heard=text)
    def test_a_dns_approval_is_not_a_restart_approval(self):
        self.ok("owner","home",revision=1,action="observe-running")
        rev = self.get("owner","overview")["device"]["revision"]
        self.sql("UPDATE dns_control SET revision=?",rev)
        self.ok("phone","dns/ask",revision=rev,action="pause",minutes=5)
        self.assertIn("Approve the restart",self.say("restart the computer").json()["reply"])
    def test_looking_by_voice_writes_nothing(self):
        for _ in range(3): self.say("status")
        self.assertEqual(self.sql("SELECT count(*) FROM request_log WHERE actor='phone'"),[(0,)])
    def test_words_are_not_kept_and_long_ids_do_not_collide(self):
        self.assertEqual(self.say("play my private words").status_code,200)
        self.assertNotIn("private words",str(self.sql("SELECT payload,result FROM request_log")))
        for n in (1,2): self.say(f"add job number {n} to the backlog",rid="x"*80+str(n))
        self.assertEqual(self.sql("SELECT count(*) FROM tasks WHERE title LIKE 'job number%'"),[(2,)])
        self.assertEqual(self.say("add password: hunter2222 to the backlog").status_code,422)
    def report(self,**payload):
        from datetime import datetime, timezone
        now = datetime.fromtimestamp(self.clock,timezone.utc).isoformat()
        self.ok("report","status/report",reading=dict(id="box",kind="host",mode="active",last_attempt="success",last_attempt_at=now,
            last_success_at=now,max_age_minutes=5,payload={**dict(condition="up"),**payload}))
    def test_a_host_that_goes_down_has_not_fixed_its_disk(self):
        self.report(disk_pct=95)
        for _ in range(2): self.clock += 601; self.report(condition="down")
        self.assertEqual(self.sql("SELECT count(*) FROM notices WHERE kind='recovery'"),[(0,)])
    def test_changing_its_mind_does_not_grow_history(self):
        for n in range(20): self.clock += 1; self.report(planned=bool(n%2==0))
        self.assertLessEqual(self.sql("SELECT count(*) FROM planned_log")[0][0],2)
    def test_a_day_nothing_reported_is_unavailable(self):
        self.report(); self.clock += 2*86400; self.report()
        days = self.get("owner","overview")["history"][0]["daily"]
        self.assertEqual([d["up_pct"] for d in days if not d["hours_seen"]],[None])
    def test_a_restored_copy_has_no_plan_to_stay_quiet(self):
        import tempfile, sqlite3, recovery
        self.report()
        from datetime import datetime, timezone
        self.ok("owner","alerts/planned",source="box",until=datetime.fromtimestamp(self.clock+3600,timezone.utc).isoformat())
        with tempfile.TemporaryDirectory() as d:
            recovery.check(self.path,d+"/copy.db")
            c = sqlite3.connect(d+"/copy.db")
            try: self.assertEqual(c.execute("SELECT count(*) FROM planned").fetchone(),(0,))
            finally: c.close()

if __name__=="__main__": unittest.main()
