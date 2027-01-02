"""Alerts: one notice per problem, one per recovery, and silence during a planned shutdown."""
import contextlib, io, os, sqlite3, time, unittest
from datetime import datetime, timezone
from unittest.mock import patch
from fastapi.testclient import TestClient
from api_case import ApiCase
import alerts, app, storage

MIN,HOUR = 60,3600
class Alerts(ApiCase):
    def setUp(self):
        super().setUp(); self.scoped("rep","report"); self.scoped("phone","read"); self.start = self.clock
    def iso(self,seconds=0): return datetime.fromtimestamp(self.clock+seconds,timezone.utc).isoformat()
    def report(self,host="pc",mode="active",down=(),real=False,**payload):
        self.clock += 1
        services = [dict(name=n,state="stopped" if n in down else "running") for n in ("web","db")]
        r = dict(id=host,kind="host",mode=mode,last_attempt="success",last_attempt_at=self.iso(),last_success_at=self.iso(),max_age_minutes=5,
            payload={**dict(condition="up",services=services,backup=dict(result="success",completed_at=self.iso(-60),restore_verified=True,restore_at=self.iso(-60))),**payload})
        if real: r["simulated"] = False
        with patch.dict(os.environ,ATLAS_LIVE_STATUS="on"): self.ok("rep","status/report",reading=r)
    def later(self,seconds): self.clock += seconds; alerts.tick()
    def view(self): return self.get("phone","overview")["alerts"]
    def told(self): return [(n["kind"],n["lines"]) for n in reversed(self.view()["notices"])]
    def kinds(self): return [k for k,_ in self.told()]
    def planned(self,hours=8,who="owner",**kw): return self.ok(who,"alerts/planned",**{**dict(source="pc",until=self.iso(hours*HOUR)),**kw})

    def test_healthy_is_quiet_and_without_a_phone_nothing_is_sent(self):
        self.report(); self.later(30)
        self.assertEqual(self.view(),dict(delivery="page",open=[],notices=[],planned=[]))
        self.report(down=["web"]); self.assertEqual({n["delivery"] for n in self.view()["notices"]},{"page"})
    def test_a_repeated_problem_is_told_once(self):
        for _ in range(20): self.report(down=["web"]); self.later(MIN)
        self.assertEqual(self.told(),[("problem",["pc: web is stopped"])])
    def test_a_check_that_finds_nothing_new_writes_nothing(self):
        # An open page reads again at every write it is told of (LIVE-6).
        self.report(down=["web"]); self.later(30)
        seen,_ = storage.written_since(None); self.later(30); self.later(30)
        self.assertEqual(storage.written_since(seen)[1],[])
        self.planned(); self.later(9*HOUR); self.assertEqual(self.view()["planned"],[],"A plan that is over still goes")
    def test_problems_found_together_are_one_notice(self):
        self.report(down=["web","db"],disk_pct=95)
        self.assertEqual(self.kinds(),["problem"]); self.assertEqual(len(self.told()[0][1]),3)
        self.report(disk_pct=40); self.later(11*MIN); self.report(disk_pct=40); self.later(1)
        self.assertEqual(self.kinds(),["problem","recovery"]); self.assertEqual(len(self.told()[1][1]),3)
    def test_a_figure_that_cannot_be_read_is_not_a_recovery(self):
        self.report(disk_pct=95); self.report(); self.later(11*MIN); self.report(); self.later(1)
        self.assertEqual(self.kinds(),["problem"])
    def test_a_service_missing_from_the_readings_is_not_a_recovery(self):
        gone = dict(services=[])
        self.report(down=["web"]); self.report(**gone); self.later(11*MIN); self.report(**gone); self.later(1)
        self.assertEqual(self.kinds(),["problem"])
        s = self.get("phone","status")
        self.assertEqual((s["overall"],[(a["key"],a["level"]) for a in s["alerts"]]),("unknown",[("service:web","unknown")]),"It must not read as all healthy")
        self.assertIn("missing from the readings",s["alerts"][0]["text"]); self.assertIn("24 hours",s["alerts"][0]["text"],"It says what clears it")
        self.report(); self.later(9*MIN); self.report(); self.assertEqual(self.kinds(),["problem"],"Ten clear minutes count from when it is seen running")
        self.later(2*MIN); self.assertEqual(self.told()[-1],("recovery",["pc: web is running again"])); self.report(); self.assertEqual(self.get("phone","status")["overall"],"ok")
    def test_a_removed_service_is_let_go_after_a_day_without_claiming_recovery(self):
        gone = dict(services=[])
        self.report(down=["web"]); self.report(**gone)
        self.later(23*HOUR); self.report(**gone); self.assertEqual(len([a for a in self.view()["open"] if "web" in a["text"]]),1)
        self.later(HOUR); self.report(**gone)
        self.assertEqual([a for a in self.view()["open"] if "web" in a["text"]],[])
        self.assertEqual([t for t in self.told() if "web" in t[1][0]][1:],[("unchecked",["Missing from the readings for 24 hours, so no longer checked. Last alert: pc: web is stopped"])])
        self.assertEqual(self.get("phone","status")["overall"],"ok")
        self.report(down=["web"]); self.assertEqual(self.told()[-1],("problem",["pc: web is stopped"]),"If it returns broken it is told again")
    def test_removing_the_host_clears_a_missing_service_at_once(self):
        self.report(down=["web"]); self.report(services=[]); self.ok("owner","status/pc/remove"); self.later(30); self.report(services=[])
        self.assertEqual((self.view()["open"],self.kinds()),([],["problem"]))
    def test_a_removed_host_that_reports_before_the_next_check_starts_clean(self):
        self.report(down=["web"]); self.report(services=[]); self.ok("owner","status/pc/remove"); self.report(services=[])
        self.assertEqual((self.view()["open"],self.get("phone","status")["overall"]),([],"ok"))
    def test_a_down_or_silent_host_does_not_count_its_services_as_missing(self):
        self.report(down=["web"]); self.report(condition="down",services=[]); self.later(25*HOUR)
        self.report(services=[]); self.later(MIN)
        self.assertIn("pc: web is stopped",[a["text"] for a in self.view()["open"]])
    def test_flapping_is_one_problem_and_one_recovery(self):
        for _ in range(6): self.report(down=["web"]); self.clock += MIN; self.report(); self.clock += MIN
        self.assertEqual(self.kinds(),["problem"])
        for _ in range(11): self.report(); self.later(MIN)
        self.assertEqual(self.told()[1:],[("recovery",["pc: web is running again (happened 6 times)"])])
        self.report(down=["web"]); self.assertEqual(self.kinds()[-1],"problem","A new problem after recovery is told again")
    def test_what_is_over_says_how_things_are_now(self):
        def told(host,bad,good={},real=True):
            bad,good = dict(bad,real=real),dict(good,real=real); before = len(self.told()); self.report(host,**bad); self.later(3*MIN); self.report(host,**good); self.later(1); self.clock += 9*MIN; self.report(host,**good); self.later(2*MIN); self.report(host,**good)
            new = self.told()[before:]; self.assertEqual(["problem","recovery"],[k for k,_ in new],new); self.ok("owner",f"status/{host}/remove"); return new[1][1]
        one = lambda state:dict(services=[dict(name="google-drive",state=state),dict(name="web",state=state)])
        self.assertEqual(["Google Drive is running again","web is running again"],told("desktop",one("stopped"),one("running")))
        self.assertEqual(["pc: google-drive is running again","pc: web is running again"],told("pc",one("stopped"),one("running")))
        self.assertEqual(["desktop: google-drive is running again","desktop: web is running again"],told("desktop",one("stopped"),one("running"),False),"The name is what tells that it is a sample")
        full,cool = dict(disk_pct=95,temp_c=95),dict(disk_pct=50,temp_c=50)
        self.assertEqual(["Your PC: disk is below 90% full again","Your PC: temperature is below 90 °C again"],told("desktop",full,cool))
        self.assertEqual(["pc is up again"],told("pc",dict(condition="down")))
        old = dict(backup=dict(result="error",completed_at=self.iso(-60),restore_verified=False,restore_at=None))
        self.assertEqual(["Your PC: a restore has been tested","Your PC: backup is up to date again"],sorted(told("desktop",old)))
        self.assertEqual(["Your PC: backups are switched off, so they are no longer checked"]*2,told("desktop",old,dict(backup=None,backup_off=True)))
        for kind,lines in self.told(): self.assertFalse(kind=="recovery" and [l for l in lines if "Over" in l or "stopped" in l])
    def test_an_ending_sign_in_is_a_reminder_then_its_end_then_one_way_back(self):
        def send(ends,ended=False,result="success"):
            self.report(backup=dict(result=result,completed_at=self.iso(-60),restore_verified=True,restore_at=self.iso(-60),sign_in_ends=self.iso(ends),sign_in_ended=ended))
        send(20*HOUR); send(19*HOUR); self.assertEqual(["problem"],self.kinds())
        send(-HOUR,True,"error"); self.assertIn("none has arrived",self.told()[-1][1][0]); send(-HOUR,True,"error")
        self.later(11*MIN); send(-HOUR,True,"error"); self.assertEqual(["problem","problem"],self.kinds())
        for _ in range(12): send(7*24*HOUR); self.later(MIN)
        self.assertEqual(("recovery",["pc: the Google sign-in is no longer about to end","pc: copies to Google Drive run again"]),(self.told()[-1][0],sorted(self.told()[-1][1],reverse=True)))
        self.assertEqual([],self.view()["open"])
    def test_an_old_copy_of_the_reporter_is_told_and_its_renewal_too(self):
        self.report(reporter_old=True); self.assertIn("old copy",self.told()[-1][1][0])
        for _ in range(12): self.report(); self.later(MIN)
        self.assertEqual(("recovery",["pc: the reporter is up to date again"]),self.told()[-1])
    def test_an_open_backup_problem_is_not_called_fixed_by_the_sign_in_ending(self):
        old = dict(result="error",completed_at=self.iso(-60),restore_verified=True,restore_at=self.iso(-60))
        self.report(backup=old)
        for _ in range(12): self.report(backup={**old,"sign_in_ended":True}); self.later(MIN)
        self.assertEqual(["problem","problem"],self.kinds())
    def test_a_computer_that_is_back_says_so(self):
        for host in ("desktop","pc"): self.report(host,real=True)
        self.later(6*MIN); self.later(3*MIN); self.assertEqual([("problem",["No current reading from desktop","No current reading from pc"])],self.told())
        for _ in range(12): self.report("desktop",real=True); self.later(MIN)
        self.assertEqual(("recovery",["Your PC is reporting again"]),self.told()[-1])
    def test_silence_is_told_after_a_grace_time(self):
        self.report(); self.later(5*MIN+5); self.assertEqual(self.told(),[],"A late reading is not an outage yet")
        self.later(3*MIN); self.assertEqual(self.told(),[("problem",["No current reading from pc"])])
    def test_a_short_gap_is_never_mentioned(self):
        self.report(); self.later(5*MIN+5); self.report(); self.later(11*MIN-1); 
        self.assertNotIn("recovery",self.kinds())
    def test_silence_does_not_mean_the_other_problem_is_fixed(self):
        self.report(down=["web"]); self.later(6*MIN); self.later(HOUR)
        self.assertEqual(self.kinds(),["problem","problem"])
        self.assertIn("pc: web is stopped",[a["text"] for a in self.view()["open"]])
    def test_getting_worse_is_told(self):
        r = dict(services=[dict(name="web",state="unknown")])
        self.report(**r); self.later(3*MIN); self.assertEqual(self.kinds(),["problem"])
        self.report(down=["web"]); self.report(**r); self.report(down=["web"])
        self.assertEqual([l for _,l in self.told()],[["pc: web is unknown"],["pc: web is stopped"]])
    def test_planned_shutdown_is_silent_until_it_ends(self):
        self.report(); self.planned(8); self.later(HOUR); self.later(5*HOUR)
        self.assertEqual(self.told(),[]); self.assertTrue(self.view()["open"][0]["held"])
        self.assertEqual(self.get("phone","status")["overall"],"unknown","Quiet is not the same as healthy")
        self.later(3*HOUR); self.later(3*MIN); self.assertEqual(self.kinds(),["problem"]); self.assertEqual(self.view()["planned"],[])
    def test_only_silence_is_held(self):
        self.report(); self.planned(); self.report(down=["web"]); self.assertEqual(self.kinds(),["problem"])
        self.report(host="box"); self.later(6*MIN); self.later(3*MIN)
        self.assertEqual(self.told()[-1],("problem",["No current reading from box"]))
    def test_coming_back_early_ends_the_plan(self):
        self.report(); self.planned(8); self.later(HOUR); self.report(); self.assertEqual(self.view()["planned"],[])
        self.assertEqual(self.told(),[]); self.later(6*MIN); self.later(3*MIN); self.assertEqual(self.kinds(),["problem"])
    def test_a_host_that_says_it_is_shutting_down_is_held_for_a_day(self):
        self.report(planned=True); self.later(6*HOUR); self.later(6*HOUR); self.assertEqual(self.told(),[])
        self.later(13*HOUR); self.later(3*MIN); self.assertEqual(self.kinds(),["problem"])
    def test_planned_limits(self):
        self.report()
        for bad in (dict(until=self.iso(-5)),dict(until=self.iso(8*24*HOUR))): self.refused(422,"owner","alerts/planned",source="pc",**bad)
        self.refused(404,"owner","alerts/planned",source="nope",until=self.iso(HOUR))
        for who in ("rep","phone"): self.refused(403,who,"alerts/planned",source="pc",until=self.iso(HOUR))
        self.planned(); self.ok("owner","alerts/planned",source="pc",until=None); self.assertEqual(self.view()["planned"],[])
    def restart(self,off):
        """The computer, and Atlas with it, was off this long. No check ran meanwhile."""
        self.clock += off
        p = patch.object(alerts,"started",self.clock); p.start(); self.addCleanup(p.stop)
    def test_after_a_night_off_the_silence_waits_a_quarter_of_an_hour(self):
        self.report(); self.restart(9*HOUR)
        for _ in range(14): self.later(MIN)
        self.assertEqual(self.told(),[])
        self.later(2*MIN); self.later(HOUR)
        self.assertEqual(self.told(),[("problem",["No current reading from pc"])])
    def sleep(self,long):
        """The computer slept with Atlas running: its clock moved on and nothing looked meanwhile."""
        for name,value in (("started",self.clock-HOUR),("looked",self.clock)):
            p = patch.object(alerts,name,value); p.start(); self.addCleanup(p.stop)
        self.clock += long
    def test_after_a_night_asleep_the_silence_waits_too(self):
        self.report(); self.sleep(9*HOUR)
        for _ in range(8): self.later(MIN); alerts.looked = self.clock      # as the running server does
        self.assertEqual(self.told(),[])
        self.report(); self.later(30); self.assertEqual((self.told(),self.view()["open"]),([],[]))
    def test_a_host_still_silent_after_a_sleep_is_told_once(self):
        self.report(); self.sleep(9*HOUR)
        for _ in range(20): self.later(MIN); alerts.looked = self.clock
        self.assertEqual(self.told(),[("problem",["No current reading from pc"])])
    def test_a_reading_that_arrives_before_the_first_look_after_a_sleep_tells_nothing(self):
        self.report(); self.later(5*MIN+30)      # silent for a moment when the computer fell asleep, and not told yet
        self.sleep(9*HOUR); self.report("nas")
        self.assertEqual(self.told(),[])
    def test_the_running_server_notices_a_sleep_by_itself(self):
        self.report(); p = patch.object(alerts,"started",self.clock-HOUR); p.start(); self.addCleanup(p.stop)
        def until(what):
            end = time.time()+5
            while not what() and time.time()<end: time.sleep(.01)
            self.assertTrue(what())
        with patch.object(alerts,"EVERY",.02), TestClient(app.app,base_url="http://localhost"):
            until(lambda:alerts.looked==self.clock)
            self.clock += 9*HOUR
            until(lambda:alerts.looked==self.clock)
            self.assertEqual(alerts.started,self.clock)
        self.assertEqual((alerts.looked,self.told()),(None,[]))
    def test_a_host_that_reports_within_the_quarter_is_never_told(self):
        self.report(); self.restart(9*HOUR); self.later(30); self.later(10*MIN); self.report(); self.later(30)
        self.assertEqual((self.told(),self.view()["open"]),([],[]))
    def test_a_silence_that_begins_while_atlas_runs_is_told_as_before(self):
        self.report(); self.restart(9*HOUR); self.report()
        self.later(5*MIN+5); self.later(2*MIN)
        self.assertEqual(self.told(),[("problem",["No current reading from pc"])])
    def test_after_a_start_other_problems_are_told_at_once(self):
        self.report(); self.restart(9*HOUR); self.later(30); self.report("nas",down=["web"])
        self.assertEqual(self.told(),[("problem",["nas: web is stopped"])])
        self.report(disk_pct=95); self.assertEqual(self.told()[-1],("problem",["pc: disk is 95% full"]))
    def test_a_silent_resolver_and_service_wait_too(self):
        dns = dict(resolver="pihole",answering=True,api_ok=True,blocking="enabled")
        self.ok("rep","dns/report",**dns)
        self.ok("owner","services",id="files",name="Files")
        with patch.dict(os.environ,ATLAS_LIVE_STATUS="on"): self.ok("rep","services/report",service="files",simulated=False,observed_at=self.iso(),state="running")
        self.restart(9*HOUR); self.later(3*MIN); self.later(3*MIN); self.assertEqual(self.told(),[])
        self.later(10*MIN); self.later(3*MIN)
        self.assertEqual(sorted(l for _,lines in self.told() for l in lines),["No current DNS reading from pihole","No current reading for Files"])
    def test_alerts_keep_working_while_work_is_stopped(self):
        self.report(); self.ok("owner","controls/stop"); self.report(down=["web"]); self.later(MIN)
        self.assertEqual([n["lines"] for n in self.get("owner","overview")["alerts"]["notices"]],[["pc: web is stopped"]])
    def test_removed_or_paused_hosts_are_quiet(self):
        self.report(down=["web"]); self.report(mode="paused",down=["web"]); self.later(HOUR); self.assertEqual(self.kinds(),["problem"])
        self.ok("owner","status/pc/remove"); self.later(HOUR); self.assertEqual((self.kinds(),self.view()["open"]),(["problem"],[]))
    def test_notices_are_limited(self):
        self.report(); self.sql("WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM n WHERE i<400) INSERT INTO notices(at,kind,lines) SELECT i,'problem','[]' FROM n")
        self.report(down=["web"]); self.assertEqual(self.sql("SELECT count(*) FROM notices"),[(200,)]); self.assertEqual(len(self.view()["notices"]),20)
    def test_the_running_server_checks_by_itself(self):
        self.report(); self.clock += 6*MIN
        real = alerts.tick; calls = []
        def flaky():
            calls.append(1)
            if len(calls)==1: raise sqlite3.OperationalError("database is locked")
            real()
        with patch.object(alerts,"EVERY",.02), patch.object(alerts,"tick",flaky), contextlib.redirect_stderr(io.StringIO()) as err, TestClient(app.app,base_url="http://localhost"):
            end = time.time()+5
            while len(calls)<4 and time.time()<end: time.sleep(.01)
        self.assertGreaterEqual(len(calls),4,"One failed check must not stop the later ones"); self.assertIn("locked",err.getvalue())
        self.assertEqual(self.sql("SELECT key FROM alerts"),[("contact",)])
        n = len(calls); time.sleep(.1); self.assertEqual(len(calls),n,"The checks end with the server")

if __name__=="__main__": unittest.main()
