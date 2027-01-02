"""Host history: days and weeks from readings, with gaps kept as gaps and planned downtime left out."""
from datetime import datetime, timezone
import sqlite3, unittest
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
        self.send(); self.clock += 401*86400; self.send()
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

class Graphs(History):
    def graph(self,name="24h",code=200): return self.get("owner",f"status/history?source=box&range={name}",code)
    def test_gaps_stay_gaps_and_missing_figures_unknown(self):
        self.send(cpu_pct=10,temp_c=40); self.send(cpu_pct=30)
        self.clock += 900
        self.send()
        h = self.graph()
        a,gap1,gap2,last = h["points"][-4:]
        self.assertEqual((a["cpu"],a["cpu_max"],a["temp"],a["memory"]),(20.0,30.0,40.0,None))
        self.assertEqual((gap1["cpu"],gap2["cpu"],last["cpu"]),(None,None,None))
        self.assertEqual((h["up_pct"],h["longest_gap_s"],len(h["points"])),(50.0,600,288))
    def test_an_outage_shorter_than_a_graphs_step_still_counts(self):
        for n in range(24):
            if n not in (9,10,11): self.send()
            self.clock += 3600
        for name in ("7d","30d","1y"):
            h = self.graph(name)
            self.assertEqual((h["up_pct"],h["longest_gap_s"],h["days"][-2]),(87.5,3*3600,"part"),name)
    def test_restarts_are_counted(self):
        for up in (500,600,20,80):
            self.send(uptime_s=up); self.clock += 60
        self.assertEqual(self.graph()["restarts"],1)
    def test_every_range_and_who_may_ask(self):
        self.send(cpu_pct=10)
        for name,count in (("12h",144),("24h",288),("7d",168),("30d",180),("1y",365)):
            h = self.graph(name)
            self.assertEqual((len(h["points"]),h["points"][-1]["cpu"],h["up_pct"]),(count,10.0,100.0),name)
        self.graph("2y",422)
        self.get("owner","status/history?source=none",404)
        self.assertEqual(self.http.get("/v1/status/history?source=box").status_code,401)
    def test_five_minute_tallies_are_dropped_after_two_days(self):
        self.send(cpu_pct=10); self.clock += 3*86400; self.send(cpu_pct=20)
        with sqlite3.connect(self.path) as c: self.assertEqual(c.execute("SELECT count(*) FROM metric_slots").fetchone()[0],1)
        self.assertEqual([p["cpu"] for p in self.graph("7d")["points"] if p["cpu"] is not None],[10.0,20.0])

if __name__=="__main__": unittest.main()
