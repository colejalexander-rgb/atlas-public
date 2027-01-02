"""Status readings: only a current, successful reading may look healthy."""
import json, os, tempfile, unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from fastapi.testclient import TestClient
from isolation import isolate
import app, core
from api_case import ApiCase

OWNER = "monitor-owner-token-"*2
START = datetime(2026,12,28,12,tzinfo=timezone.utc)

class Status(unittest.TestCase):
    def setUp(self):
        isolate(self)
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        os.environ.update(ATLAS_DB=d.name+"/m.db",ATLAS_OWNER_TOKEN=OWNER)
        self.clock = START.timestamp()
        p = patch.object(core,"now",lambda:self.clock)
        p.start(); self.addCleanup(p.stop)
        self.http = TestClient(app.app,base_url="http://localhost")
        self.n = 0
        self.host = self.issue("box-reporter","report")
        self.phone = self.issue("phone","read")

    def call(self,method,path,token,**kw):
        return self.http.request(method,"/v1/"+path,headers={"Authorization":"Bearer "+token},**kw)
    def issue(self,name,*scopes):
        r = self.call("POST","identities",OWNER,json=dict(request_id="i-"+name,name=name,scopes=scopes))
        self.assertEqual(r.status_code,200,r.text)
        return r.json()["token"]
    def at(self,minutes=0):
        return (datetime.fromtimestamp(self.clock,timezone.utc)-timedelta(minutes=minutes)).isoformat()
    def reading(self,**over):
        payload = dict(condition="up",cpu_pct=16,memory_pct=44,disk_pct=72,temp_c=None,uptime_s=900,
            services=[dict(name="atlas",state="running")],
            backup=dict(result="success",completed_at=self.at(300),target_hours=24,restore_verified=True,restore_at=self.at(300)))
        payload.update(over.pop("payload",{}))
        return {**dict(id="box",kind="host",mode="active",last_attempt="success",last_attempt_at=self.at(),
            last_success_at=self.at(),max_age_minutes=5,payload=payload),**over}
    def send(self,reading=None,token=None,rid=None,**over):
        self.n += 1
        return self.call("POST","status/report",token or self.host,json=dict(request_id=rid or f"r{self.n}",reading=reading or self.reading(**over)))
    def status(self):
        r = self.call("GET","status",self.phone)
        self.assertEqual(r.status_code,200,r.text)
        return r.json()
    def one(self): return self.status()["sources"][0]
    def alerts(self): return " / ".join(a["text"] for a in self.status()["alerts"])

    def test_a_sign_in_that_ends_is_told_a_day_before_and_again_once_it_has(self):
        def send(ends,ended=False):
            self.clock += 60
            self.send(payload=dict(backup=dict(result="success",completed_at=self.at(300),restore_verified=True,restore_at=self.at(300),
                sign_in_ends=self.at(-ends*60),sign_in_ended=ended)))
            return self.alerts()
        self.assertNotIn("sign-in",send(25)); self.assertIn("ends within a day",send(23))
        self.assertIn("was due to end",send(-1))
        said = send(-1,ended=True); self.assertIn("stopped when the Google sign-in ended",said); self.assertNotIn("backup failed",said)
        self.assertEqual("error",self.one()["backup"]["status"])
        self.assertNotIn("sign-in",send(7*24))
    def test_a_host_without_backups_says_so_and_raises_no_alarm(self):
        self.send(payload=dict(backup=None,backup_off=True)); s = self.status()
        self.assertEqual((s["overall"],s["sources"][0]["backup"]["status"],s["sources"][0]["backup"]["restore_verified"]),("ok","off",False))
        self.clock += 60; self.send(payload=dict(backup=None)); self.assertEqual(self.status()["overall"],"attention","A backup that should exist is still missed")
        self.clock += 60; self.assertEqual(self.send(payload=dict(backup_off=True)).status_code,422,"Off and a backup contradict")
    def test_nothing_reported_is_unknown(self):
        s = self.status()
        self.assertEqual((s["overall"],s["sources"]),("unknown",[]))

    def test_current_reading_is_shown(self):
        self.assertEqual(self.send().status_code,200)
        s = self.status()
        host = s["sources"][0]
        self.assertEqual((s["overall"],host["feed"],host["condition"],host["cpu_pct"]),("ok","healthy","up",16))
        self.assertIsNone(host["temp_c"])
        self.assertEqual((host["backup"]["status"],host["backup"]["age_hours"]),("healthy",5))
        self.assertTrue(host["simulated"])
        self.assertEqual(s["alerts"],[])

    def test_an_old_reading_becomes_unknown(self):
        self.send()
        self.clock += 6*60
        s = self.status(); host = s["sources"][0]
        self.assertEqual((s["overall"],host["feed"],host["condition"]),("unknown","stale","unknown"))
        for k in ("cpu_pct","memory_pct","disk_pct","uptime_s"): self.assertIsNone(host[k],k)
        self.assertEqual(host["services"],[dict(name="atlas",state="unknown")])
        self.assertEqual(host["last_contact"][:16],START.isoformat()[:16])
        self.assertIn("No current reading from box",self.alerts())

    def test_failed_paused_and_running_never_look_healthy(self):
        for over,feed in ((dict(last_attempt="error"),"error"),(dict(mode="paused"),"paused"),(dict(last_attempt="running"),"unknown"),(dict(last_success_at=None),"unknown")):
            self.clock += 1
            self.send(**over)
            host = self.one()
            self.assertEqual((host["feed"],host["condition"],host["cpu_pct"]),(feed,"unknown",None),over)
            self.assertNotEqual(self.status()["overall"],"ok")

    def test_backup_age_is_separate_from_host_health(self):
        self.send(payload=dict(backup=dict(result="success",completed_at=self.at(1800),target_hours=24,restore_verified=False)))
        host = self.one()
        self.assertEqual((host["condition"],host["backup"]["status"]),("up","stale"))
        self.assertIn("backup is 30 hours old",self.alerts()); self.assertIn("restore has not been tested",self.alerts())
        self.clock += 1
        self.send(payload=dict(backup=None))
        self.assertEqual(self.one()["backup"]["status"],"unknown")
        self.assertIn("backup age is unknown",self.alerts())
        self.assertEqual(self.status()["overall"],"attention")

    def test_an_old_restore_test_no_longer_counts(self):
        self.send(payload=dict(backup=dict(result="success",completed_at=self.at(60),restore_verified=True,restore_at=self.at(31*1440))))
        self.assertIn("restore has not been tested",self.alerts())

    def test_a_restore_test_needs_a_date_that_has_come(self):
        for date,counts in ((None,False),(self.at(-60),False),(self.at(60),True)):
            self.clock += 1
            self.send(payload=dict(backup=dict(result="success",completed_at=self.at(60),restore_verified=True,restore_at=date)))
            self.assertEqual("restore has not been tested" not in self.alerts(),counts,date)

    def test_problems_are_alerts(self):
        self.send(payload=dict(condition="down")); self.assertIn("box is down",self.alerts())
        self.clock += 1
        self.send(payload=dict(condition="down",planned=True)); self.assertNotIn("is down",self.alerts())
        self.clock += 1
        self.send(payload=dict(disk_pct=95,services=[dict(name="atlas",state="stopped")]))
        self.assertIn("disk is 95% full",self.alerts()); self.assertIn("atlas is stopped",self.alerts())

    def test_only_the_computer_atlas_runs_on_has_the_last_minutes(self):
        import live
        self.assertEqual(self.send(payload=dict(uptime_s=900)).status_code,200)
        def told(started):
            with patch.object(live,"booted",return_value=started):
                h = self.call("GET","status/history?source=box&range=10m",self.phone).json()
            return "here" if h.get("here") else next(k for k in ("elsewhere","unsure") if h.get(k))
        same = self.clock-900
        self.assertEqual([told(same+n) for n in (0,30,31,-31)],["here","here","elsewhere","elsewhere"])
        self.assertEqual(told(None),"unsure")
        self.clock += 600      # the reading is old by now
        self.assertEqual(told(same),"unsure")
    def test_replay_and_order(self):
        first = self.reading()
        self.assertEqual(self.send(first,rid="same").status_code,200)
        self.assertEqual(self.send(first,rid="same").status_code,200)
        self.assertEqual(self.send(self.reading(payload=dict(cpu_pct=99)),rid="same").status_code,409)
        self.clock += 60
        self.send()
        self.assertEqual(self.send(first,rid="late").status_code,409)
        self.assertEqual(self.one()["cpu_pct"],16)

    def test_future_and_malformed_readings_are_refused(self):
        for over in (dict(last_attempt_at=self.at(-10)),dict(last_attempt_at="yesterday"),dict(last_attempt_at="2026-12-28T12:00:00"),
                     dict(max_age_minutes=0),dict(last_success_at=self.at(-10)),dict(payload=dict(cpu_pct=101)),dict(payload=dict(token="x"))):
            self.assertEqual(self.send(**over).status_code,422,over)
        self.assertEqual(self.status()["sources"],[])

    def test_a_reporter_can_do_nothing_else(self):
        for method,path in (("GET","overview"),("GET","status"),("GET","audit"),("GET","workers/status")):
            self.assertEqual(self.call(method,path,self.host).status_code,403,path)
        self.assertEqual(self.send(token=self.phone).status_code,403)
        self.assertEqual(self.http.get("/v1/status").status_code,401)

    def test_one_reporter_cannot_speak_for_another(self):
        self.send()
        other = self.issue("other","report")
        self.clock += 1
        self.assertEqual(self.send(token=other).status_code,403)
        self.call("POST","identities/box-reporter/revoke",OWNER,json=dict(request_id="x"))
        self.assertEqual(self.send(token=other).status_code,200,"A replaced reporter must be able to take over")

    def test_storage_stays_small(self):
        for _ in range(30):
            self.clock += 1
            self.send()
        self.assertLess(self.call("GET","overview",OWNER).json()["audit_count"],5)
        codes = [self.send(id=f"s{n}").status_code for n in range(25)]
        self.assertIn(409,codes)
        self.assertLessEqual(len(self.status()["sources"]),20)

    def test_live_readings_are_off_by_default(self):
        self.assertEqual(self.send(simulated=False).status_code,403)
        os.environ["ATLAS_LIVE_STATUS"] = "on"
        self.assertEqual(self.send(simulated=False).status_code,200)
        self.assertFalse(self.one()["simulated"])

    def test_one_real_reading_of_any_kind_is_live(self):
        def live(): return self.call("GET","overview",self.phone).json()["live"]
        def post(path,**body):
            self.n += 1; r = self.call("POST",path,OWNER,json=dict(request_id=f"r{self.n}",**body)); self.assertEqual(r.status_code,200,r.text)
        os.environ["ATLAS_LIVE_STATUS"] = "on"
        self.send(); post("services/sample"); post("services",id="web",name="Web"); self.assertIs(live(),False,"a service that never reported is no reading")
        post("services/report",service="web",simulated=False,state="running",observed_at=self.at()); self.assertIs(live(),True)
        post("services/web/retire",revision=1,retired=True); self.assertIs(live(),False)
        post("status/box/remove"); self.assertEqual(self.send(simulated=False).status_code,200); self.assertIs(live(),True); post("status/box/remove"); self.assertIs(live(),False)
        dns = dict(resolver="pi",answering=True,api_ok=False); post("dns/report",simulated=False,**dns); self.assertIs(live(),True); post("dns/forget",resolver="pi"); self.assertIs(live(),False)
        post("radio/report",receiver="attic",decoder="ok",headers=[],simulated=False); self.assertIs(live(),True)

    def test_new_samples_clear_the_sample_of_the_old_name(self):
        names = lambda:[s["id"] for s in self.status()["sources"]]
        self.send(id="sample-laptop"); self.clock += 400; self.assertIn("No current reading from sample-laptop",self.alerts())
        self.send(); self.assertIn("sample-laptop",names(),"only the new sample clears it")
        self.send(id="sample-computer"); self.assertEqual((sorted(names()),self.alerts()),(["box","sample-computer"],""))
        os.environ["ATLAS_LIVE_STATUS"] = "on"; self.send(id="sample-laptop",simulated=False); self.clock += 1; self.send(id="sample-computer")
        self.assertIn("sample-laptop",names(),"a real computer of that name stays")

    def test_owner_can_remove_a_source(self):
        self.send()
        self.assertEqual(self.call("POST","status/box/remove",self.host,json=dict(request_id="d")).status_code,403)
        self.assertEqual(self.call("POST","status/box/remove",OWNER,json=dict(request_id="d")).status_code,200)
        self.assertEqual(self.status()["sources"],[])

    def test_overview_carries_status(self):
        self.send()
        self.assertEqual(self.call("GET","overview",self.phone).json()["status"]["overall"],"ok")

class Pressure(Status):
    """MON-02: memory that stays high and a disk that fills fast."""
    def run_for(self,minutes,**payload):
        import alerts
        for _ in range(minutes):
            self.clock += 60; r = self.send(payload=payload); self.assertEqual(r.status_code,200,r.text); alerts.tick()
    def told(self):
        import storage
        with storage.db() as c: return [line for lines, in c.execute("SELECT lines FROM notices ORDER BY id") for line in json.loads(lines)]
    def open(self):
        import storage
        with storage.db() as c: return [k for k, in c.execute("SELECT key FROM alerts WHERE key='memory'")]
    def test_memory_that_stays_high_is_told_once(self):
        """HEALTH-1."""
        self.run_for(30,memory_pct=40); self.run_for(5,memory_pct=95); self.assertEqual(self.told(),[],"a busy moment")
        self.run_for(60,memory_pct=95); self.assertEqual(self.told(),["box: memory has been 90% full or more on average for half an hour"])
        self.run_for(60,memory_pct=88); self.assertEqual((self.open(),len(self.told())),(["memory"],1),"not clearly lower yet")
        self.run_for(60,memory_pct=80); self.assertEqual(self.told()[1:],["box: memory is no longer staying high"])
    def test_a_disk_that_fills_fast_is_told_once(self):
        """HEALTH-2."""
        self.run_for(1,disk_pct=60); self.clock += 20*3600; self.run_for(60,disk_pct=70)
        self.assertEqual(self.told()[-1],"box: the disk is filling fast. It is 70% full and at the past day's pace is full within a week")
        self.assertEqual(sum("filling" in line for line in self.told()),1)
        self.clock += 3600; self.run_for(70,disk_pct=70); self.assertEqual(sum("filling" in line for line in self.told()),1,"it stays open, quietly")
        self.run_for(1,disk_pct=92); self.run_for(20,disk_pct=92)
        self.assertEqual((self.told()[-1],sum("no longer" in line for line in self.told())),("box: disk is 92% full",0),"full is not the end of filling")
    def test_a_file_that_is_gone_again_says_nothing(self):
        """HEALTH-2."""
        self.run_for(1,disk_pct=66); self.clock += 20*3600
        for _ in range(3): self.run_for(50,disk_pct=66); self.run_for(5,disk_pct=75); self.run_for(30,disk_pct=66)
        self.assertEqual(self.told(),[])
    def test_a_rise_on_an_empty_disk_says_nothing(self):
        """HEALTH-2."""
        self.run_for(1,disk_pct=20); self.clock += 20*3600; self.run_for(60,disk_pct=30)
        self.assertNotIn("filling",self.alerts())

class DriveAndPower(ApiCase):
    def send(self,**payload):
        self.clock += 60
        now = datetime.fromtimestamp(self.clock,timezone.utc).isoformat()
        self.ok("owner","status/report",reading=dict(id="box",kind="host",mode="active",last_attempt="success",last_attempt_at=now,
            last_success_at=now,max_age_minutes=5,payload=dict(condition="up",**payload)))
    def said(self): return {a["key"] for a in self.get("owner","overview")["status"]["alerts"] if a["key"].startswith(("drive","power"))}
    def test_a_reading_without_them_is_taken_as_before(self):
        self.send()
        [s] = self.get("owner","overview")["status"]["sources"]
        self.assertEqual((s["drive"],s["power"],self.said()),(None,None,set()))
    def test_trouble_with_the_drive_or_the_power_is_said(self):
        self.send(drive=dict(healthy=True,temp_c=40,transfer_errors=7),power="mains")
        self.assertEqual(self.said(),set(),"a count that only stands there is not news")
        self.send(drive=dict(healthy=True,temp_c=40,transfer_errors=7),power="mains")
        self.assertEqual(self.said(),set())
        self.send(drive=dict(healthy=False,temp_c=70,transfer_errors=8),power="battery")
        self.assertEqual(self.said(),{"drive","drive-errors","drive-temperature","power"})
    def test_counts_already_there_when_the_drive_is_first_read_are_not_news(self):
        for _ in range(3): self.send()
        for _ in range(3): self.send(drive=dict(healthy=True,temp_c=33,reallocated=0,uncorrectable=0,timeouts=2,transfer_errors=81,dropouts=0))
        opened = [a["text"] for a in self.get("owner","overview")["alerts"]["open"] if "drive" in a["text"]]
        self.assertEqual((self.said(),opened),(set(),[]))
    def test_a_risen_count_stops_being_news_after_a_day(self):
        self.send(drive=dict(transfer_errors=7)); self.send(drive=dict(transfer_errors=8))
        self.assertEqual(self.said(),{"drive-errors"})
        self.clock += 25*3600; self.send(drive=dict(transfer_errors=8))
        self.assertEqual(self.said(),set())
    def test_a_drive_no_longer_read_is_said_and_clears_nothing(self):
        self.send(drive=dict(transfer_errors=7,dropouts=0)); self.send(drive=dict(transfer_errors=8,dropouts=0))
        self.send(drive=dict(dropouts=0))
        said = self.said()
        self.assertIn("drive-unread",said)
        for _ in range(30):
            self.clock += 60; self.send(drive=dict(dropouts=0))
        self.assertTrue(any(a["text"].endswith("error count has risen") for a in self.get("owner","overview")["alerts"]["open"]),"an unread count was told as held")
        self.clock += 25*3600; self.send()
        self.assertNotIn("drive-unread",self.said())
    def test_no_name_or_serial_number_is_taken(self):
        now = datetime.fromtimestamp(self.clock,timezone.utc).isoformat()
        r = self.post("owner","status/report",reading=dict(id="box",kind="host",mode="active",last_attempt="success",last_attempt_at=now,
            last_success_at=now,max_age_minutes=5,payload=dict(drive=dict(serial="made-up"))))
        self.assertEqual(r.status_code,422)
