"""SERV-1 to SERV-4: the list, readings that count once, honest history, and services kept apart."""
import os, unittest
from datetime import datetime, timezone
from unittest.mock import patch
from api_case import ApiCase
import services

class Case(ApiCase):
    def setUp(self):
        super().setUp()
        self.clock = 1798416000.0   # 00:00 UTC on a day
        self.scoped("probe","report"); self.scoped("phone","read")
        live = patch.dict(os.environ,ATLAS_LIVE_STATUS="on"); live.start(); self.addCleanup(live.stop)
    def add(self,id="web",**more): return self.ok("owner","services",**{**dict(id=id,name=id.title()),**more})
    def body(self,service="web",state="running",**more):
        return dict(service=service,simulated=False,state=state,observed_at=datetime.fromtimestamp(self.clock,timezone.utc).isoformat(),**more)
    def send(self,service="web",state="running",who="probe",**more):
        self.clock += 1; return self.ok(who,"services/report",**self.body(service,state,**more))
    def one(self,id="web"): return next(s for s in self.get("phone","services")["services"] if s["id"]==id)
    def history(self,id="web"): return self.get("phone",f"services/{id}/history")

class List(Case):
    def test_add_change_retire_and_bring_back(self):
        self.add(address="http://box:8090/",host="box")
        self.assertEqual(self.refused(409,"owner","services",id="web",name="Again"),"Service exists")
        self.refused(409,"owner","services/web/change",revision=2,name="Site")
        self.assertEqual(self.ok("owner","services/web/change",revision=1,name="Site")["address"],None)
        self.send(opens_total=1); self.send(opens_total=5)
        self.ok("owner","services/web/retire",revision=2,retired=True)
        self.refused(409,"probe","services/report",**self.body())
        d = self.get("phone","services"); self.assertEqual(([],["web"]),(d["services"],[s["id"] for s in d["retired"]]))
        self.assertEqual(self.history()["year"]["opens"],4)
        self.refused(409,"owner","services/web/retire",revision=3,retired=True)
        self.ok("owner","services/web/retire",revision=3,retired=False)
        self.assertEqual(self.one()["this_week"]["opens"],4)
    def test_bad_addresses_are_refused(self):
        for n,bad in enumerate(("javascript:alert(1)","ftp://box/","box:8090","http://","http://cole:secret1@box/","http://box/?token=abc","http://box/#x","http://lap top/","http://box:99999/","http://[bad/")):
            self.refused(422,"owner","services",id=f"s{n}",name="x",address=bad)
        self.assertEqual(self.get("phone","services")["services"],[])
    def test_who_may_do_what(self):
        self.add()
        self.refused(403,"phone","services",id="b",name="B"); self.refused(403,"probe","services/web/retire",revision=1,retired=True)
        self.refused(403,"phone","services/report",**self.body()); self.get("probe","services",403); self.get("probe","services/web/history",403)
        self.get("phone","services/none/history",404); self.refused(404,"probe","services/report",**self.body("none"))
    def test_the_list_has_a_limit(self):
        for n in range(services.MAX_SERVICES): self.add(f"s{n}")
        self.assertEqual(self.refused(409,"owner","services",id="more",name="x"),"Too many services")

class Readings(Case):
    def test_running_totals(self):
        self.add()
        self.send(opens_total=100); self.assertIsNone(self.one()["this_week"]["opens"],"the first total has nothing to compare with")
        self.send(opens_total=104); self.assertEqual(self.one()["this_week"]["opens"],4)
        self.send(opens_total=3); self.assertEqual(self.one()["this_week"]["opens"],7,"a restart starts again from zero")
        self.send(); self.send(opens_total=5); self.assertEqual(self.one()["this_week"]["opens"],9,"a total left out once loses nothing")
        w = self.one()["this_week"]; self.assertEqual((w["errors"],w["memory_mb"],w["storage_mb"]),(None,None,None))
    def test_a_real_zero_stays_zero(self):
        self.add(); self.send(errors_total=0,memory_mb=0); self.send(errors_total=0,memory_mb=0)
        w = self.one()["this_week"]; self.assertEqual((w["errors"],w["memory_mb"]),(0,0))
    def test_a_repeat_counts_once_and_an_older_one_is_refused(self):
        self.add(); self.send(opens_total=1); old = self.body(opens_total=2); self.clock += 10; new = self.body(opens_total=3)
        for _ in range(3): self.assertEqual(self.post("probe","services/report",rid="same",**new).status_code,200)
        self.assertEqual(self.post("probe","services/report",rid="same",**{**new,"opens_total":9}).status_code,409)
        self.refused(409,"probe","services/report",**old)
        w = self.one()["this_week"]; self.assertEqual((w["checks"],w["opens"]),(2,2))
        self.refused(422,"probe","services/report",**{**new,"observed_at":"2099-01-01T00:00:00Z"})
    def test_one_reporter_per_service(self):
        self.add(); self.send(who="owner"); self.send(); self.scoped("other","report"); self.clock += 1
        self.refused(403,"other","services/report",**self.body())
        self.ok("owner","identities/probe/revoke"); self.send(who="other")

class History(Case):
    def test_an_old_reading_is_unknown(self):
        self.add(); self.assertEqual((self.one()["state"],self.one()["heard_at"]),("unknown",None))
        self.send(); self.assertEqual(self.one()["state"],"running")
        self.clock += services.MAX_AGE; self.assertEqual(self.one()["state"],"running")
        self.clock += 1; s = self.one(); self.assertEqual((s["state"],s["last_state"],s["stale"]),("unknown","running",True))
    def test_gaps_are_counted_apart(self):
        self.add(); self.send(); self.send(state="stopped"); self.clock += 3*3600; self.send(); self.send(state="unknown")
        w = self.one()["this_week"]; self.assertEqual((w["checks"],w["up_pct"],w["hours_seen"],w["hours_expected"]),(3,66.6,2,4))
        self.assertEqual([x["state"] for x in self.history()["changes"]],["unknown","running","silent","stopped","running"])
        self.clock += 2*86400; days = self.history()["days"]
        self.assertEqual([(d["up_pct"],d["hours_seen"]) for d in days],[(None,0),(None,0),(66.6,2)]); self.assertEqual(days[1]["hours_expected"],24)
    def test_an_unknown_state_is_not_a_check(self):
        self.add(); self.send(state="unknown"); w = self.one()["this_week"]
        self.assertEqual((w["checks"],w["up_pct"],w["hours_seen"],w["hours_expected"]),(0,None,0,0))
    def test_one_failure_never_reads_as_all_up(self):
        self.add(); self.send(); self.sql("UPDATE service_days SET checks=5000,up=4999")
        self.assertEqual(self.one()["this_week"]["up_pct"],99.9)
    def test_weeks_are_apart_and_a_year_is_kept(self):
        self.add(); self.send(opens_total=0); self.send(opens_total=2); self.clock += 7*86400; self.send(opens_total=7)
        self.assertEqual((self.one()["last_week"]["opens"],self.one()["this_week"]["opens"]),(2,5))
        self.clock += 358*86400; self.send(); h = self.history(); self.assertEqual((len(h["days"]),h["year"]["opens"]),(366,7),"365 days on, the first day is still there")
        self.clock += 86400; self.send(); self.assertEqual(self.history()["year"]["opens"],5); self.assertEqual(self.sql("SELECT count(*) FROM service_days"),[(3,)])
    def test_a_flapping_service_cannot_fill_the_database(self):
        self.add(); self.send(); self.sql("WITH n(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM n WHERE x<2000) INSERT INTO service_changes(service,at,state) SELECT 'web',?,'stopped' FROM n",self.clock)
        self.send(state="stopped"); self.assertEqual(self.sql("SELECT count(*) FROM service_changes"),[(services.KEEP_CHANGES,)]); self.assertEqual(len(self.history()["changes"]),100)

class Look(Case):
    def test_group_reason_and_since(self):
        self.add(group="House"); self.refused(422,"owner","services",id="b",name="B",group="Other")
        self.send(); began = self.one()["state_since"]; self.send(reason="ignored while it runs"); s = self.one()
        self.assertEqual((s["group"],s["state_since"],s["reason"]),("House",began,None))
        self.send(state="stopped",reason="Ran out of memory"); at = self.clock; self.send(state="stopped",reason="Ran out of memory"); s = self.one()
        self.assertEqual((s["state_since"],s["reason"]),(services.iso(at),"Ran out of memory"))
        self.clock += 400; s = self.one(); self.assertEqual((s["state"],s["state_since"],s["reason"]),("unknown",services.iso(at+1+services.MAX_AGE),None))
        self.refused(422,"probe","services/report",**self.body(state="stopped",reason="token: ghp_abcdefghijklmnopqrstuvwxyz0123"))
        self.assertEqual(self.ok("owner","services/web/change",revision=1,name="Web",group="Agents")["group"],"Agents")
    def test_a_state_older_than_a_year_still_says_since_when(self):
        self.add(); self.send(); began = self.one()["state_since"]; self.sql("UPDATE service_latest SET at=at+400*86400"); self.clock += 400*86400; self.send()
        self.assertEqual(self.one()["state_since"],began)
    def test_the_last_day_tells_four_things_apart(self):
        self.add(); half = 1800
        self.send(opens_total=5); self.clock += half; self.send(opens_total=7); self.clock += half; self.send(opens_total=7); self.clock += half
        self.send(opens_total=7); self.send(state="stopped"); self.clock += 2*half; self.send()
        d = self.one()["last_day"]; self.assertEqual(len(d),48)
        self.assertEqual([(x["state"],x["opens"]) for x in d[-7:]],[("none",None),("up",None),("up",2),("up",0),("down",0),("none",None),("up",None)])
        self.assertEqual(d[-1]["start"],services.iso(self.clock//half*half))
        self.clock += 60*half; self.assertEqual({x["state"] for x in self.one()["last_day"]},{"none"})
        self.send(); self.assertEqual(self.sql("SELECT count(*) FROM service_slots"),[(1,)])

class Apart(Case):
    def test_a_bad_or_silent_service_changes_nothing_for_another(self):
        self.add(); self.add("bad"); self.send("bad"); self.send(); before = self.one()
        self.refused(422,"probe","services/report",**self.body("bad",opens_total=-1)); self.refused(422,"probe","services/report",**self.body("bad",state="on fire"))
        self.assertEqual(self.one(),before)
        self.clock += 400; self.send(); self.assertEqual((self.one("bad")["state"],self.one()["state"]),("unknown","running"))
    def test_real_and_sample_never_mix(self):
        self.refused(422,"owner","services",id="sample-x",name="x"); self.add(); self.ok("owner","services/sample")
        self.refused(409,"probe","services/report",**{**self.body(),"simulated":True}); self.refused(409,"probe","services/report",**self.body("sample-new"))
        with patch.dict(os.environ,ATLAS_LIVE_STATUS=""): self.assertIn("switched off",self.refused(403,"probe","services/report",**self.body()))
        self.send(); self.assertEqual(len(self.ok("owner","services/sample/clear")["removed"]),5)
        self.assertEqual([s["id"] for s in self.get("phone","services")["services"]],["web"])
        for t in ("service_latest","service_days","service_slots","service_changes"): self.assertEqual(self.sql(f"SELECT DISTINCT service FROM {t}"),[("web",)],t)
    def test_the_sample_shows_each_case(self):
        for start in (0,13.5*3600,86399):
            self.clock = 1798416000.0+start; self.ok("owner","services/sample"); d = {s["id"]:s for s in self.get("phone","services")["services"]}
            self.assertEqual({k[7:]:s["state"] for k,s in d.items()},{"job-search":"running","gigcheck":"running","finance":"stopped","network":"unknown","new":"unknown"})
            self.assertEqual((d["sample-job-search"]["this_week"]["up_pct"],d["sample-gigcheck"]["this_week"]["errors"],d["sample-finance"]["reason"],d["sample-new"]["heard_at"]),(100,1,"Ran out of memory",None))
            self.assertLess(d["sample-network"]["this_week"]["hours_seen"],d["sample-network"]["this_week"]["hours_expected"])
            self.assertEqual([x["state"] for x in self.history("sample-gigcheck")["changes"]],["running","stopped","running"])
            day = lambda k:{x["state"] for x in d["sample-"+k]["last_day"]}
            self.assertEqual([day(k) for k in ("job-search","finance","network","new")],[{"up"},{"up","down"},{"none"},{"none"}])
            self.refused(409,"owner","services/sample"); self.ok("owner","services/sample/clear")

if __name__=="__main__": unittest.main()
