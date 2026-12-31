"""SALERT-1 to SALERT-4: a listed service that stops or goes silent is told once, and one cause gives one line."""
import json, unittest
from datetime import datetime, timezone
from test_services import Case
import alerts, services

class Alerts(Case):
    def lines(self): return [(a["source"],a["level"],a["text"]) for a in sorted(self.get("owner","overview")["status"]["alerts"],key=lambda a:a["source"]) if a["source"].startswith("service")]
    def notices(self): return [(k,json.loads(l)) for k,l in self.sql("SELECT kind,lines FROM notices ORDER BY id")]
    def later(self,seconds): self.clock += seconds; alerts.tick()

    def host(self,name="box",condition="up",planned=False,services=()):
        at = self.stamp()
        self.ok("host","status/report",reading=dict(id=name,kind="host",mode="active",last_attempt="success",last_attempt_at=at,last_success_at=at,max_age_minutes=5,
            payload=dict(condition=condition,planned=planned,services=list(services),backup=dict(result="success",completed_at=at,restore_verified=True,restore_at=at))))
    def stamp(self,seconds=0): return datetime.fromtimestamp(self.clock+seconds,timezone.utc).isoformat()
    def setUp(self): super().setUp(); self.scoped("host","report")

    def test_a_stopped_service_is_told_once_with_its_reason(self):
        self.add(name="Site"); self.send(); self.assertEqual((self.lines(),self.notices()),([],[]))
        for _ in range(4): self.send(state="stopped",reason="Ran out of memory"); self.later(60)
        self.assertEqual(self.lines(),[("service:web","problem","Site is stopped: Ran out of memory")]); self.assertEqual(self.get("owner","status")["overall"],"attention")
        self.assertEqual(self.notices(),[("problem",["Site is stopped: Ran out of memory"])])
        self.send(); self.assertEqual(self.lines(),[])
        for _ in range(9): self.later(60); self.send()
        self.assertEqual(len(self.notices()),1,"Ten clear minutes come first")
        for _ in range(2): self.later(60); self.send()
        self.assertEqual(self.notices()[1:],[("recovery",["Site is running again"])])
    def test_unhealthy_is_a_problem_and_unknown_is_not(self):
        self.add(); self.add("db"); self.send(state="unhealthy"); self.send("db","unknown")
        self.assertEqual(self.lines(),[("service:db","unknown","Db cannot be checked"),("service:web","problem","Web is unhealthy")])
        self.assertEqual(self.notices(),[("problem",["Web is unhealthy"])],"Not knowing waits two minutes")
        self.later(121); self.assertEqual(self.notices()[1:],[("problem",["Db cannot be checked"])])
    def test_silence_shares_one_line_and_each_service_is_told(self):
        for n in "abcde": self.add(n); self.send(n)
        self.add("never"); self.later(270)
        for n in "bcde": self.send(n)
        self.later(40); self.assertEqual(self.lines(),[("services","unknown","No current reading for A")])
        self.assertEqual(self.notices(),[],"Two minutes first"); self.later(121); self.assertEqual(self.notices(),[("problem",["No current reading for A"])])
        self.later(160); self.assertEqual(self.lines(),[("services","unknown","No current reading for A, B, C and 2 more")])
        self.later(121); self.assertEqual(self.notices()[1:],[("problem",["No current reading for B, C, D and 1 more"])])
        for _ in range(12):
            for n in "abcde": self.send(n)
            self.later(60)
        self.assertEqual(self.notices()[2:],[("recovery",["A, B, C and 2 more are reporting again"])]); self.assertEqual(self.lines(),[])
        self.later(290); self.later(121); self.assertEqual(len(self.notices()),4,"Silent again is told again")
    def test_going_silent_is_not_a_recovery(self):
        self.add(); self.send(state="stopped")
        for _ in range(30): self.later(60)
        self.assertEqual([k for k,_ in self.notices()],["problem","problem"]); self.assertNotIn("recovery",str(self.notices()))
        self.send(state="stopped"); self.later(1); self.assertEqual(len(self.notices()),2,"It was already told")
    def test_a_host_that_is_off_covers_its_services(self):
        self.add(host="box"); self.add("db",host="desk"); self.host(); self.send(); self.send("db")
        self.later(301); self.send("db"); self.later(121)
        self.assertEqual(self.lines(),[],"The host's own line says it"); self.assertEqual(self.notices(),[("problem",["No current reading from box"])])
        self.host(condition="down"); self.send(state="stopped"); self.assertEqual(self.lines(),[])
        self.host(); self.send(state="stopped"); self.assertEqual([l[0] for l in self.lines()],["service:web"])
    def test_a_planned_shutdown_covers_its_services_and_ends_nothing(self):
        self.add(host="box"); self.add("db",host="box"); self.host(); self.send(); self.send("db","stopped"); before = self.notices()
        self.ok("owner","alerts/planned",source="box",until=self.stamp(3600))
        self.send(state="stopped"); self.assertEqual([l[2] for l in self.lines()],["Db is stopped"],"Told before the plan, so it still shows")
        self.assertEqual(self.get("owner","status")["overall"],"attention")
        for _ in range(12): self.send("db","stopped"); self.later(60)
        self.host(); self.send(); self.send("db","stopped")
        for _ in range(12): self.later(60)
        self.assertEqual([n for n in self.notices() if "box" not in str(n)],before,"Neither a new problem nor a recovery"); self.assertIn("Db is stopped",[a["text"] for a in self.get("owner","overview")["alerts"]["open"]])
    def test_a_problem_seen_fixed_during_a_plan_is_over(self):
        self.add(host="box"); self.host(); self.send(state="stopped"); self.ok("owner","alerts/planned",source="box",until=self.stamp(7200))
        for _ in range(13): self.host(); self.send(); self.later(60)
        self.assertEqual([k for k,_ in self.notices()],["problem","recovery"])
    def test_a_service_gets_two_minutes_when_its_host_wakes(self):
        self.add(host="box"); self.send(); self.later(30); self.host(); self.later(280); self.assertEqual(self.sql("SELECT source,told FROM alerts"),[("service:web",None)])
        self.later(60); self.assertEqual([a for a, in self.sql("SELECT source FROM alerts")],["box"])
        self.later(8*3600); self.host(); self.later(20); self.assertNotIn("Web",str(self.notices())); self.send(); self.later(700); self.assertNotIn("Web is",str(self.notices())); self.assertNotIn("Web is reporting again",str(self.notices()))
    def test_what_was_told_still_shows_once_the_service_is_silent_too(self):
        for gone in ("stopped","running"):
            with self.subTest(gone):
                self.clock += 1; id = "a"+gone; self.add(id,host="box"); self.host(); self.send(id,gone); self.later(301); self.host(); self.later(121); self.host()
                self.assertIn("unknown",[l[1] for l in self.lines()]); self.ok("owner","alerts/planned",source="box",until=self.stamp(7200))
                self.assertIn(f"A{gone}",str(self.lines())); self.assertEqual(self.get("owner","status")["overall"],"attention")
                self.ok("owner","alerts/planned",source="box",until=None)
    def test_services_that_come_back_together_share_one_notice(self):
        names = [f"s{n}" for n in range(8)]
        for n in names: self.add(n); self.send(n)
        self.later(301); self.later(121); self.assertEqual(len(self.notices()),1)
        for _ in range(12):
            for n in names: self.send(n)
            self.later(26); self.later(26)   # a round is a minute, so a service can reach its ten minutes in its own report
        self.assertEqual(self.notices()[1:],[("recovery",["S0, S1, S2 and 5 more are reporting again"])])
    def test_the_line_for_those_that_are_back(self):
        back = " is reporting again"
        self.assertEqual(["x","A, B (happened 3 times) are reporting again"],services.brief(["A"+back,"x","B"+back+" (happened 3 times)"])); self.assertEqual(["A"+back],services.brief(["A"+back]))
    def test_a_plan_raises_nothing_new_whatever_was_told_before(self):
        self.add(host="box"); self.host(); self.send(state="unknown"); self.later(121); self.host(); self.assertEqual(len(self.notices()),1)
        self.add("db",host="box"); self.send("db"); self.later(200); self.host(); self.later(110); self.later(121); self.host(); self.assertIn("No current reading for Db",str(self.notices())); told = len(self.notices())
        self.ok("owner","alerts/planned",source="box",until=self.stamp(7200)); self.send(state="stopped"); self.send("db","unknown"); self.assertNotIn("Db cannot",str(self.lines())); self.send("db","stopped"); self.later(30)
        self.assertEqual(len(self.notices()),told); self.assertNotIn("is stopped",str(self.lines()))
    def test_a_paused_host_covers_nothing(self):
        self.add(host="box"); self.host()
        self.sql("UPDATE readings SET envelope=json_set(envelope,'$.mode','paused')"); self.send(state="stopped")
        self.assertEqual([l[0] for l in self.lines()],["service:web"])
    def test_samples_are_told_and_gone_at_once(self):
        self.ok("owner","services/sample"); self.assertIn("Sample Finance is stopped",str(self.notices()))
        self.ok("owner","services/sample/clear"); self.assertEqual(self.sql("SELECT * FROM alerts"),[])
    def test_only_a_host_that_is_off_covers(self):
        self.add(host="box"); self.host(condition="unknown"); self.send(state="stopped"); self.assertEqual([l[0] for l in self.lines()],["service:web"]); self.send()
        self.add("db",host="desk"); self.host("desk",planned=True); self.send("db","stopped"); self.assertNotIn("service:db",str(self.lines()),"The host said it is going off")
        self.host("desk"); self.add("tv",host="desk"); self.send("tv"); self.ok("owner","alerts/planned",source="desk",until=self.stamp(7200)); self.ok("owner","status/desk/remove"); self.send("tv","stopped")
        self.assertIn("service:tv",str(self.lines()),"A removed host has no plan left to hide behind")
    def test_silence_a_host_explains_later_is_not_a_recovery(self):
        self.add(host="box"); self.host(); self.send()
        for _ in range(9): self.later(60); self.host()
        self.assertEqual(len(self.notices()),1)
        for _ in range(30): self.later(60)
        self.assertNotIn("recovery",str(self.notices()))
    def test_retiring_and_removing_samples_is_not_a_recovery(self):
        for n in ("web","db","old"): self.add(n); self.send(n)
        self.send("web","stopped"); self.later(290); self.send("web","stopped"); self.send("db"); self.later(130); self.later(1); self.send("web","stopped"); self.later(121); self.assertEqual([l[0] for l in self.lines()],["service:web","services"]); self.assertIn("No current reading for Old",str(self.notices()))
        told = len(self.notices())
        for n in ("web","old"): self.ok("owner",f"services/{n}/retire",revision=1,retired=True)
        self.assertEqual(self.lines(),[]); self.assertEqual(self.sql("SELECT * FROM alerts"),[])
        for _ in range(12): self.send("db"); self.later(60)
        self.assertEqual(len(self.notices()),told)
        self.ok("owner","services/sample"); self.assertIn("Sample Finance is stopped: Ran out of memory",[l[2] for l in self.lines()]); self.assertNotIn("Sample new service",str(self.lines()))
        self.ok("owner","services/sample/clear"); self.assertEqual(self.lines(),[])
        for _ in range(12): self.send("db"); self.later(60)
        self.assertNotIn("recovery",str(self.notices()))
    def test_names_shared_with_a_host_stay_apart(self):
        self.add("box"); self.add("db"); self.send("box","stopped"); self.send("db","stopped"); self.host(services=[dict(name="db",state="stopped")])
        self.assertEqual(self.sql("SELECT source,key FROM alerts ORDER BY source,key"),[("box","service:db"),("service:box","state"),("service:db","state")])
        self.send("db"); self.assertEqual([l[0] for l in self.lines()],["service:box"])

if __name__=="__main__": unittest.main()
