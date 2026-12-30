"""Host history: days and weeks from readings, with gaps kept as gaps and planned downtime left out."""
from datetime import datetime, timezone
import unittest
from api_case import ApiCase

class History(ApiCase):
    def setUp(self):
        super().setUp()   # the clock starts at 00:00 UTC on a day
        self.clock = 1798416000.0
    def send(self,**payload):
        self.clock += 1
        now = datetime.fromtimestamp(self.clock,timezone.utc).isoformat()
        self.ok("owner","status/report",reading=dict(id="box",kind="host",mode="active",last_attempt="success",last_attempt_at=now,
            last_success_at=now,max_age_minutes=5,payload={**dict(condition="up"),**payload}))
    def host(self):
        [h] = self.get("owner","overview")["history"]; return h
    def test_no_readings_means_no_history(self):
        self.assertEqual(self.get("owner","overview")["history"],[])
    def test_averages_peaks_and_missing_hours(self):
        self.send(cpu_pct=10,disk_pct=50)
        self.send(cpu_pct=30,disk_pct=60)
        self.clock += 3*3600
        self.send()   # nothing readable but the host itself
        d = self.host()["daily"][0]
        self.assertEqual((d["hours_expected"],d["hours_seen"],d["up_pct"],d["cpu_avg"],d["memory_avg"],d["disk_max"],d["backup_failed"]),
                         (4,2,50,20.0,None,60.0,None))
    def test_planned_hours_are_left_out(self):
        self.send()
        until = datetime.fromtimestamp(self.clock+5*3600,timezone.utc).isoformat()
        self.ok("owner","alerts/planned",source="box",until=until)
        self.clock += 5*3600
        self.send()
        d = self.host()["daily"][0]
        self.assertEqual((d["hours_expected"],d["hours_seen"],d["up_pct"]),(2,2,100))
    def test_a_hosts_own_shutdown_message_counts_until_it_returns(self):
        self.send(planned=True); self.clock += 3*3600; self.send(); self.clock += 2*3600; self.send()
        d = self.host()["daily"][0]
        self.assertEqual((d["hours_expected"],d["hours_seen"]),(4,3),"only the unplanned gap counts against it")
    def test_repeated_shutdown_messages_keep_one_window(self):
        for _ in range(5): self.clock += 60; self.send(planned=True)
        self.assertEqual(self.sql("SELECT count(*) FROM planned_log"),[(1,)])
    def test_weeks_compare_and_failures_show(self):
        self.send(disk_pct=40,backup=dict(result="success"))
        self.clock += 7*86400
        self.send(disk_pct=55,backup=dict(result="error"))
        h = self.host()
        self.assertEqual((h["last_week"]["disk_max"],h["this_week"]["disk_max"]),(40.0,55.0))
        self.assertEqual((h["last_week"]["backup_failed"],h["this_week"]["backup_failed"]),(False,True))
    def test_old_hours_are_dropped(self):
        self.send(); self.clock += 36*86400; self.send()
        self.assertEqual(self.sql("SELECT count(*) FROM metric_hours"),[(1,)])

class Heavy(ApiCase):
    def setUp(self):
        super().setUp(); self.scoped("robot","worker"); self.scoped("phone","read","task")
        self.ok("owner","tasks",id="t",title="x")
    def test_pausing_heavy_jobs_leaves_light_ones_and_the_page_working(self):
        rev = self.get("owner","overview")["controls"]["heavy"]["revision"]
        self.refused(403,"phone","controls/heavy",revision=rev,paused=True)
        self.ok("owner","controls/heavy",revision=rev,paused=True)
        self.assertIn("Heavy jobs are paused",self.refused(409,"robot","workers/claim",task_id="t",revision=1,adapter="isolated"))
        self.assertTrue(self.get("phone","overview")["controls"]["heavy"]["paused"])
        self.ok("robot","workers/claim",task_id="t",revision=1,adapter="job-followup")
    def test_resuming_needs_the_current_page(self):
        self.ok("owner","controls/heavy",revision=1,paused=True)
        self.refused(409,"owner","controls/heavy",revision=1,paused=False)
        self.ok("owner","controls/heavy",revision=2,paused=False)
        self.ok("robot","workers/claim",task_id="t",revision=1,adapter="isolated")

if __name__=="__main__": unittest.main()
