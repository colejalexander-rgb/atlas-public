"""POOL-01, G2 and G4. A simulated sensor sees games start, end and start again, and falls silent. Automation only holds back."""
import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from test_pool import Pool as Base
import app, storage, loop, presence, recovery

class Presence(Base):
    def setUp(self):
        super().setUp(); self.size(4,2); self.scoped("sensor","report"); self.scoped("other","report")
        for id in "abcd": self.new(id,load="heavy")
    def auto(self): return self.get("owner","overview")["presence"]
    def on(self,enabled=True): return self.ok("owner","presence",revision=self.auto()["revision"],enabled=enabled)
    def say(self,seen,ago=0,code=200,who="sensor",**kw):
        r = self.post(who,"presence/report",seen=seen,observed_at=datetime.fromtimestamp(self.clock-ago,timezone.utc).isoformat(),**kw); self.assertEqual(r.status_code,code,r.text); return r.json()
    def quiet(self,seconds,seen="clear",by=("sensor",)):
        for _ in range(seconds//30):
            self.clock += 30
            for who in by: self.say(seen,who=who)
    def ready(self): self.on(); self.say("clear"); self.quiet(300)
    def beat(self,who,lease): return self.ok(who,"workers/heartbeat",lease_id=lease,ttl=120)["drain"]

    def test_it_is_off_until_the_owner_turns_it_on(self):
        self.say("game",code=409); self.lease("ann","a"); self.refused(403,"sensor","presence",revision=1,enabled=True); self.refused(403,"phone","presence/report",seen="clear",observed_at="2026-01-01T00:00:00Z"); self.assertFalse(self.auto()["enabled"])
    def test_no_name_of_a_program_is_taken(self): self.on(); self.say("game",code=422,process="secret.exe"); self.say("secret.exe",code=422)
    def test_a_game_holds_and_five_quiet_minutes_let_go(self):
        self.ready(); a = self.lease("ann","a",ttl=120); self.assertFalse(self.beat("ann",a)); self.say("game",ago=-1); self.assertTrue(self.beat("ann",a)); self.held("A game is running","ben","b"); self.new("l"); self.lease("ben","l")
        self.assertEqual(self.get("owner","overview")["modes"]["mode"],"normal"); self.quiet(30); self.assertFalse(self.beat("ann",a)); self.quiet(270); self.held("five quiet minutes","cat","b"); self.quiet(30); self.lease("cat","b")
    def test_who_can_end_a_hold(self):
        """ORBIT-01, ORB-9: time ends only the quiet minutes. The rest needs the game, the sensor or the owner."""
        self.ok("owner","crew",id="a",name="A",duty="x",part="staff",provider="claude"); self.ok("owner","crew/a/switch",revision=1,enabled=True)
        def who(): o = self.get("owner","overview"); a = o["crew"][0]; return a["who"],a["until_epoch"],next(t["waits_who"] for t in o["tasks"] if t["id"]=="a")
        self.on(); self.assertEqual(("sensor",None,"sensor"),who()); self.say("game"); self.assertEqual(("game",None,"game"),who()); self.quiet(30); self.assertEqual(("time",self.clock+300,"time"),who())
        self.clock += 600; self.assertEqual(("sensor",None,"sensor"),who()); self.on(False); self.assertNotIn("sensor",who())
        self.ok("owner","modes",revision=1,mode="gaming"); self.assertEqual(("owner",None,"owner"),who())
    def test_a_relaunch_at_minute_four_starts_the_wait_again(self):
        self.on(); self.say("game"); self.quiet(240); self.clock += 5; self.say("game"); self.quiet(270); self.held("five quiet minutes","ann","a"); self.quiet(30); self.held("five quiet minutes","ann","a"); self.quiet(30); self.lease("ann","a")
    def test_work_returns_one_at_a_time_until_the_slots_are_full(self):
        self.ready(); rows = self.together(lambda:self.claim("ann","a",ttl=120),lambda:self.claim("ben","b",ttl=120)); self.assertEqual(sorted(r.status_code for r in rows),[200,409]); left = "b" if self.task("a")["status"]=="running" else "a"; who = "ben" if left=="b" else "ann"
        self.held("one at a time",who,left); self.quiet(30); self.held("one at a time",who,left); self.quiet(30); lease = self.lease(who,left,ttl=120); self.held("No slot","cat","c")
        self.finish(who,lease); self.lease("cat","c")      # full once, so the pace is normal again
    def test_a_job_that_waits_its_minute_is_not_put_aside(self):
        why = lambda id:self.claim("cat",id,ttl=60).json()["detail"]
        self.on(); self.say("game"); self.quiet(330); self.lease("ann","a",ttl=120); self.assertTrue(any(f in why("b") for f in loop.FULL),why("b"))
        self.on(False); self.ok("owner","modes",revision=1,mode="idle"); self.clock += 60; self.lease("ben","b",ttl=120); self.assertTrue(any(f in why("c") for f in loop.FULL),why("c"))
    def test_what_runs_during_a_game_is_shown_as_stopping(self):
        self.ready(); a = self.lease("ann","a",ttl=120,can_yield=True); self.assertEqual(self.get("owner","overview")["modes"]["draining"],[]); self.say("game"); self.assertTrue(self.beat("ann",a))
        m = self.get("owner","overview")["modes"]; self.assertEqual(([(d["task"],d["can_yield"]) for d in m["draining"]],m["quiet"]),([("a",True)],False))
    def test_a_silent_or_unsure_sensor_starts_nothing_and_the_owner_can_go_on_by_hand(self):
        self.on(); self.held("not known","ann","a"); self.say("clear"); self.quiet(300); self.clock += 61; self.held("not known","ann","a"); self.assertEqual(self.auto()["seen"],"unknown")
        self.say("clear"); self.held("five quiet minutes","ann","a"); self.quiet(300); self.say("unknown",ago=-1); self.held("not known","ann","a"); self.on(False); self.lease("ann","a")
    def test_silence_during_a_game_is_not_its_end(self):
        self.ready(); a = self.lease("ann","a",ttl=120); self.say("game",ago=-1); self.clock += 90; self.assertTrue(self.beat("ann",a)); self.held("was running","ben","b")
    def test_old_late_and_future_reports_do_not_count(self):
        self.on(); self.say("game"); self.say("clear",ago=1,code=409); self.say("clear",ago=61,code=409); self.say("clear",ago=-6,code=422); self.assertEqual(self.auto()["seen"],"game")
        self.clock += 10; first,twice = self.say("clear",rid="r"),self.say("clear",rid="r"); self.assertEqual(first,twice)
    def test_it_undoes_nothing_that_someone_decided(self):
        self.on(); self.ok("owner","modes",revision=1,mode="gaming"); self.say("game"); self.quiet(600); self.held("Gaming is on","ann","a"); storage._initialized = None; self.assertEqual(self.get("owner","overview")["modes"]["mode"],"gaming")
        self.ok("owner","modes",revision=2,mode="maintenance"); self.quiet(300); self.held("Only maintenance","ann","a"); self.ok("owner","modes",revision=3,mode="normal"); self.ok("owner","controls/heavy",revision=1,paused=True); self.held("paused by the owner","ann","a")
        self.ok("owner","controls/heavy",revision=2,paused=False); self.ok("owner","identities/ann/revoke"); self.refused(401,"ann","workers/claim",task_id="a",revision=1,adapter="job-followup"); self.ok("owner","controls/stop"); self.assertEqual(self.post("ben","workers/claim",task_id="a",revision=1,adapter="job-followup").status_code,403)
    def test_a_restart_does_not_shorten_the_wait(self): self.on(); self.say("game"); self.quiet(270); storage._initialized = None; self.held("five quiet minutes","ann","a"); self.quiet(60); self.lease("ann","a")
    def test_only_reports_show_that_it_was_quiet(self):
        self.on(); self.say("clear"); self.quiet(240); self.clock += 60; self.held("five quiet minutes","ann","a"); self.say("clear"); self.lease("ann","a")
    def test_a_late_game_starts_the_wait_again(self):
        self.ready(); self.clock += 1; self.say("game",ago=3); self.assertEqual(self.auto()["seen"],"clear"); self.held("five quiet minutes","ann","a"); self.quiet(270); self.held("five quiet minutes","ann","a"); self.quiet(30); self.lease("ann","a",ttl=120)
        self.say("game",ago=90); self.held("five quiet minutes","ben","b"); self.quiet(300); self.say("unknown",ago=1); self.held("five quiet minutes","ben","b")
    def test_a_late_clear_never_shortens_the_wait(self):
        self.on(); self.say("clear"); self.quiet(240); self.clock += 30; self.say("game"); self.say("clear",ago=1,code=409); self.say("clear",code=409); self.held("A game is running","ann","a"); self.quiet(300); self.held("five quiet minutes","ann","a"); self.quiet(30); self.lease("ann","a")
    def test_a_game_counts_when_its_clock_is_wrong(self):
        self.ready(); self.say("game",ago=-3600); self.held("A game is running","ann","a"); self.say("clear",ago=-3600,code=422); self.quiet(300); self.held("five quiet minutes","ann","a"); self.quiet(30); self.lease("ann","a")
    def test_a_clock_that_jumps_back_lets_nothing_go(self):
        self.ready(); self.quiet(600); self.clock -= 3600; self.held("not known","ann","a"); self.assertEqual(self.auto()["seen"],"unknown"); self.say("game"); self.held("A game is running","ann","a"); self.clock += 1800; self.held("was running","ann","a")
        self.quiet(330); self.lease("ann","a",ttl=120); self.clock -= 3600; self.say("clear",ago=20); self.held("five quiet minutes","ben","b"); self.quiet(270); self.held("five quiet minutes","ben","b"); self.quiet(30); self.lease("ben","b")
    def test_an_old_report_is_not_new_again_once_the_clock_is_back_there(self):
        up = 1000.0
        with patch.object(presence,"steady",lambda:up):
            self.ready(); self.clock -= 3600; up += 3600; self.clock += 3600; self.held("not known","ann","a"); self.say("clear",ago=-1); self.held("five quiet minutes","ann","a")
            self.quiet(300); up = 5.0; self.held("not known","ann","a")      # the computer started again
    def test_only_the_sensor_that_saw_a_game_can_end_it(self):
        self.on(); both = ("sensor","other"); self.say("game"); self.quiet(330,by=("other",)); self.held("A game was running when sensor was last heard","ann","a"); self.assertEqual({s["name"]:s["seen"] for s in self.auto()["sensors"]},dict(sensor="unknown",other="clear"))
        self.say("clear"); self.held("five quiet minutes","ann","a"); self.quiet(300,by=both); self.lease("ann","a",ttl=120); self.say("game",ago=-1,who="other"); self.say("clear",ago=-1); self.held("A game is running","ben","b")
    def test_one_silent_sensor_holds(self): self.on(); both = ("sensor","other"); self.say("clear"); self.quiet(300,by=both); self.quiet(90,by=("other",)); self.held("sensor is silent","ann","a"); self.assertEqual(self.auto()["seen"],"unknown")
    def test_a_sensor_signed_out_holds_and_says_so_until_the_owner_starts_over(self):
        self.on(); self.say("game"); self.ok("owner","identities/sensor/revoke"); self.quiet(330,by=("other",)); self.held("sensor is signed out","ann","a"); self.assertIn("off and on again",self.auto()["holds"]); self.assertTrue(self.auto()["sensors"][0]["signed_out"])
        self.on(False); self.on(); self.assertEqual(self.auto()["sensors"],[]); self.say("clear",who="other"); self.quiet(300,by=("other",)); self.lease("ann","a")
    def test_only_changes_reach_the_audit(self):
        noted = lambda: [r["action"] for r in self.get("owner","audit") if r["action"].startswith("presence-report")][::-1]
        self.ready(); self.quiet(3000); self.assertEqual(noted(),["presence-report:clear"]); self.say("game",ago=-1); self.quiet(60,"game"); self.quiet(60); self.clock += 90; self.say("clear"); self.assertEqual(noted(),[f"presence-report:{s}" for s in ("clear","game","clear","clear")])
    def test_the_same_report_twice_counts_once_and_other_words_are_refused(self):
        self.on(); self.say("clear"); self.quiet(270); self.clock += 30; self.say("clear",rid="r"); self.assertEqual(self.say("clear",rid="r"),self.say("clear",rid="r")); self.say("game",rid="r",code=409); self.lease("ann","a")
    def test_reports_arrive_while_work_is_stopped_and_start_nothing(self):
        self.on(); self.ok("owner","controls/stop"); self.say("clear"); self.quiet(300); self.assertEqual(self.auto()["seen"],"clear"); self.assertEqual(self.post("ann","workers/claim",task_id="a",revision=1,adapter="job-followup").status_code,403); self.assertEqual(self.sql("SELECT * FROM worker_leases"),[])
        self.say("game",ago=-1); self.ok("owner","controls/resume",revision=2); self.held("A game is running","ann","a")
    def test_an_older_copy_opens_and_waits(self):
        self.get("owner","overview"); self.sql("DROP TABLE presence_sensors"); self.sql("DROP TABLE presence")
        self.sql("CREATE TABLE presence(id INTEGER PRIMARY KEY, revision INTEGER NOT NULL, enabled INTEGER NOT NULL, seen TEXT NOT NULL, observed REAL, quiet REAL, slow INTEGER NOT NULL, started REAL)"); self.sql("INSERT INTO presence VALUES(1,4,1,'clear',?,?,0,NULL)",self.clock,self.clock-900)
        storage._initialized = None; self.assertEqual((self.auto()["enabled"],self.auto()["revision"]),(True,4)); self.held("not known","ann","a"); self.say("clear"); self.quiet(300); self.lease("ann","a")
    def test_a_copy_waits_for_a_new_report(self): self.ready(); recovery.check(self.path,self.path+".copy")

for n in [n for n in dir(Base) if n.startswith("test_")]: setattr(Presence,n,None)      # the pool's own tests run in test_pool.py
del Base
if __name__=="__main__": unittest.main()
