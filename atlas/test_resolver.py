"""The home DNS page: honest readings, one alert per problem, and changes that stay simulated."""
import json, storage
import os
import unittest
from unittest import mock
from api_case import ApiCase

READING = dict(resolver="sample-pihole",answering=True,api_ok=True,blocking="enabled",queries_total=200,queries_blocked=30,domains_blocked=90000,clients_active=7)

class Dns(ApiCase):
    def report(self,**changes): return self.ok("report","dns/report",**{**READING,**changes})
    def one(self): return self.get("owner","dns")["resolvers"][0]
    def alerts(self): return [a for a in self.get("owner","overview")["status"]["alerts"] if a["source"].startswith("dns:")]
    def state(self): return self.get("owner","dns")["simulated_changes"]

class Readings(Dns):
    def setUp(self):
        super().setUp(); self.scoped("report","report")
    def test_sample_figures(self):
        self.report()
        r = self.one()
        self.assertEqual((r["state"],r["api"],r["blocking"],r["blocked_pct"],r["simulated"]),("answering","ok","enabled",15.0,True))
        self.assertEqual(self.alerts(),[])
        self.assertEqual(self.get("owner","overview")["dns"]["resolvers"][0]["name"],"sample-pihole")
    def test_old_figures_become_unknown_not_zero(self):
        self.report(); self.clock += 301
        r = self.one()
        self.assertEqual((r["state"],r["blocking"],r["queries_total"],r["queries_blocked"],r["blocked_pct"]),("unknown","unknown",None,None,None))
        self.assertEqual([a["level"] for a in self.alerts()],["unknown"])
    def test_a_resolver_that_stops_answering_is_told_once(self):
        self.report(); self.report(answering=False); self.report(answering=False)
        self.assertEqual([a["key"] for a in self.alerts()],["answer"])
        self.assertEqual(self.sql("SELECT count(*) FROM notices WHERE lines LIKE '%not answering%'"),[(1,)])
    def test_recovery_is_told_after_it_stays_fixed(self):
        import alerts, core
        def check():
            with core.store() as c: alerts.check(c)
        self.report(answering=False); self.report()
        self.clock += 601; self.report(); check()
        self.assertEqual(self.sql("SELECT kind FROM notices ORDER BY id"),[("problem",),("recovery",)])
    def test_blocking_off_for_good_is_an_alert_but_a_timed_pause_is_not(self):
        self.report(blocking="disabled",timer=120)
        self.assertEqual(self.alerts(),[])
        self.report(blocking="disabled",timer=None)
        self.assertEqual([a["key"] for a in self.alerts()],["blocking"])
    def test_blocking_that_cannot_be_told_is_unknown_not_fine(self):
        self.report(blocking="unknown")
        self.assertEqual([(a["key"],a["level"]) for a in self.alerts()],[("blocking","unknown")])
        self.assertEqual(self.get("owner","status")["overall"],"unknown")
        for _ in range(4): self.clock += 40; self.report(blocking="unknown")
        self.assertEqual(self.sql("SELECT count(*) FROM notices WHERE kind='problem'"),[(1,)],"Told once, after the grace time")
    def test_blocking_known_off_then_unknown_stays_one_alert(self):
        self.report(blocking="disabled")
        for _ in range(16): self.clock += 60; self.report(blocking="unknown")
        self.report()
        for _ in range(11): self.clock += 60; self.report()
        self.assertEqual(self.sql("SELECT kind,lines FROM notices ORDER BY id"),[("problem",'["sample-pihole: blocking is switched off"]'),("recovery",'["sample-pihole: blocking is on again"]')])
    def test_a_pause_is_not_told_as_blocking_that_is_back(self):
        self.report(blocking="disabled")
        for _ in range(12): self.clock += 60; self.report(blocking="disabled",timer=900)
        self.assertEqual(self.sql("SELECT lines FROM notices WHERE kind='recovery'"),[('["sample-pihole: blocking is paused and comes back by itself"]',)])
    def test_dns_that_is_back_says_so(self):
        for bad in (dict(answering=False),dict(api_ok=False)):
            for _ in range(4): self.clock += 40; self.report(**bad)
            for _ in range(12): self.clock += 60; self.report()
        import alerts, resolver
        self.clock += resolver.MAX_AGE+1
        alerts.tick(); self.clock += 121; alerts.tick()
        for _ in range(12): self.clock += 60; self.report()
        self.assertEqual([l for l, in self.sql("SELECT lines FROM notices WHERE kind='recovery' ORDER BY id")],[f'["{l}"]' for l in ("DNS on sample-pihole is answering again","sample-pihole: Pi-hole\'s figures can be read again","DNS on sample-pihole is reporting again")])
    def test_a_pause_that_runs_out_between_readings_does_not_flap(self):
        self.report(blocking="disabled",timer=30)
        for wait in (31,28):
            self.clock += wait
            self.assertEqual((self.alerts(),self.one()["blocking"]),([],"unknown"))
        self.clock += 1; self.report(); self.assertEqual((self.alerts(),self.sql("SELECT * FROM alerts")),([],[]))
        # With no later reading to confirm that blocking came back, it is unknown.
        self.report(blocking="disabled",timer=30); self.clock += 30+121
        self.assertEqual([(a["key"],a["level"]) for a in self.alerts()],[("blocking","unknown")])
        # A new reading that still says the pause is over is not a pause running out.
        self.report(blocking="disabled",timer=0); self.assertEqual([a["key"] for a in self.alerts()],["blocking"])
    def test_unreadable_api_hides_the_figures(self):
        self.report(api_ok=False)
        r = self.one()
        self.assertEqual((r["state"],r["api"],r["queries_total"]),("answering","error",None))
        self.assertEqual([a["key"] for a in self.alerts()],["api"])
    def test_live_readings_need_the_switch(self):
        self.refused(403,"report","dns/report",**{**READING,"simulated":False})
        with mock.patch.dict(os.environ,{"ATLAS_LIVE_STATUS":"on"}): self.report(simulated=False)
        self.assertFalse(self.one()["simulated"])
    def test_one_reporter_owns_a_name_and_the_list_is_short(self):
        self.report(); self.scoped("other","report")
        self.refused(403,"other","dns/report",**READING)
        for n in range(4): self.report(resolver=f"r{n}")
        self.refused(409,"report","dns/report",**{**READING,"resolver":"one-too-many"})
    def test_bad_values_are_refused(self):
        for bad in (dict(queries_total=-1),dict(blocking="on"),dict(resolver="a b"),dict(client_name="x")):
            self.refused(422,"report","dns/report",**{**READING,**bad})

class Days(Dns):
    def setUp(self):
        super().setUp(); self.scoped("report","report"); self.clock = (self.clock//86400+1)*86400+60
    def days(self): return self.one()["days"]
    def test_a_day_keeps_its_last_counts_and_never_adds_them(self):
        self.report(); self.clock += 60; self.report(queries_total=300,queries_blocked=60)
        d, = self.days()
        self.assertEqual((d["checks"],d["answered_pct"],d["queries_total"],d["queries_blocked"],d["blocked_pct"],d["clients_active"]),(2,100.0,300,60,20.0,7))
        self.clock += 86400; self.report()
        self.assertEqual([(x["checks"],x["queries_total"]) for x in self.days()],[(1,200),(2,300)])
    def test_an_unreadable_figure_keeps_the_last_known_and_is_never_zero(self):
        self.report(answering=False,api_ok=False,queries_total=5)
        self.assertEqual((self.days()[0]["queries_total"],self.days()[0]["blocked_pct"],self.days()[0]["answered_pct"]),(None,None,0.0))
        self.report(); self.report(answering=False,api_ok=False)
        self.assertEqual((self.days()[0]["queries_total"],self.days()[0]["clients_active"],self.days()[0]["answered_pct"]),(200,7,33.3))
    def test_one_failure_never_reads_as_all_good(self):
        self.report(); self.sql("UPDATE dns_days SET checks=5000,answered=4999")
        self.assertEqual(self.days()[0]["answered_pct"],99.9)
    def test_a_day_of_silence_is_shown_as_a_gap(self):
        self.report(); self.clock += 2*86400; self.report()
        self.assertEqual([(x["checks"],x["answered_pct"],x["queries_total"]) for x in self.days()],[(1,100.0,200),(0,None,None),(1,100.0,200)])
    def test_days_outlast_a_stale_reading_and_are_dropped_after_five_weeks(self):
        self.report(); self.clock += 301
        self.assertEqual((self.one()["queries_total"],self.days()[0]["queries_total"]),(None,200))
        self.clock += 34*86400; self.report()
        self.assertEqual((len(self.days()),self.days()[-1]["queries_total"]),(35,200))
        self.clock += 86400; self.report()
        self.assertEqual((len(self.days()),self.sql("SELECT count(*) FROM dns_days")),(2,[(2,)]))
    def test_sample_and_real_days_are_never_mixed(self):
        self.report(); self.clock += 86400
        with mock.patch.dict(os.environ,{"ATLAS_LIVE_STATUS":"on"}): self.report(simulated=False,queries_total=900)
        self.assertEqual([(x["checks"],x["queries_total"]) for x in self.days()],[(1,900)])
    def test_forgetting_a_resolver_removes_its_days(self):
        self.report(); self.report(resolver="other")
        self.ok("owner","dns/forget",resolver="sample-pihole")
        self.assertEqual(self.sql("SELECT resolver FROM dns_days"),[("other",)])
        self.sql("DELETE FROM resolvers")   # as in a restored copy
        self.ok("owner","dns/forget",resolver="other")
        self.assertEqual(self.sql("SELECT * FROM dns_days"),[])
        self.refused(404,"owner","dns/forget",resolver="other")

class OwnerOnly(Dns):
    FIGURES = {"queries_total","queries_blocked","blocked_pct","domains_blocked","clients_active","queries_month","days"}
    def test_only_the_owner_gets_the_totals(self):
        import core
        # Between them, these two hold every scope there is. A reviewer may not also hold the working ones.
        self.scoped("report","report"); self.scoped("reviewer","read","review"); self.scoped("phone",*(x for x in core.SCOPES if x not in ("review","deliver")))
        self.report(queries_total=77123,queries_blocked=33456); self.clock += 86400; self.report(queries_total=88123,queries_blocked=44456)
        for path,part in (("dns",lambda x:x),("overview",lambda x:x["dns"])):
            mine = self.get("owner",path); full = part(mine)["resolvers"][0]
            for who in ("phone","reviewer"):
                theirs = self.get(who,path); r = part(theirs)["resolvers"][0]
                self.assertEqual(set(full)-set(r),self.FIGURES)
                self.assertEqual((r["state"],r["api"],r["blocking"]),("answering","ok","enabled"))
                for figure in ("77123","33456","88123","44456"): self.assertIn(figure,json.dumps(mine)); self.assertNotIn(figure,json.dumps(theirs))

class NextDns(Dns):
    """NET-02. Counts from NextDNS, whose reader runs once an hour. Only its counts being unread rings (MON-02)."""
    def setUp(self):
        super().setUp(); self.scoped("report","report"); self.scoped("phone","read")
    def count(self,**changes): return self.ok("report","dns/report",**{**dict(resolver="nextdns",kind="nextdns",answering=True,api_ok=True,queries_total=1000,queries_blocked=150,queries_month=9000),**changes})
    def notices(self): return self.sql("SELECT count(*) FROM notices")[0][0]
    def test_counts_are_current_for_three_hours(self):
        self.count(); self.clock += 3*3600; r = self.one()
        self.assertEqual(("nextdns","ok",1000,150,15.0,9000),tuple(r[k] for k in ("kind","api","queries_total","queries_blocked","blocked_pct","queries_month")))
        self.clock += 1; r = self.one()
        self.assertEqual((False,"unknown",None,None,None),tuple(r[k] for k in ("fresh","api","queries_total","queries_month","blocked_pct")))
        self.assertEqual(1000,r["days"][0]["queries_total"])
    def hours(self,n):
        import alerts
        for _ in range(n): self.clock += 3600; alerts.tick()
    def test_a_quiet_reader_is_told_once_and_not_after_it_is_removed(self):
        """HEALTH-4."""
        self.count(); self.hours(2); self.assertEqual(0,self.notices())
        self.hours(8); self.assertEqual((["contact"],1),([a["key"] for a in self.alerts()],self.notices()))
        self.ok("owner","dns/forget",resolver="nextdns"); self.hours(2); self.assertEqual(([],1),(self.alerts(),self.notices()))
    def test_figures_that_cannot_be_read_are_told_once(self):
        """HEALTH-4."""
        for _ in range(5): self.count(api_ok=False,queries_total=None,queries_blocked=None,queries_month=None); self.hours(1)
        self.assertEqual((["api"],1),([a["key"] for a in self.alerts()],self.notices()))
        self.count(); self.hours(1); self.count(); self.hours(1); self.assertEqual([],self.alerts())
    def test_one_failed_read_now_and_then_rings_nothing(self):
        """HEALTH-4."""
        for n in range(9): self.count(**(dict(api_ok=False,queries_total=None,queries_blocked=None,queries_month=None) if n%3==0 else {})); self.hours(1)
        self.assertEqual(0,self.notices())
    def test_a_revoked_reader_rings_nothing(self):
        self.count(); self.sql("UPDATE identities SET revoked=1 WHERE name='report'"); self.hours(8)
        self.assertEqual(([],0),(self.alerts(),self.notices()))
    def test_a_reading_without_counts_does_not_erase_the_day(self):
        self.count(); self.clock += 60; self.count(queries_total=None,queries_blocked=None); r = self.one()
        self.assertEqual((None,1000,150),(r["queries_total"],r["days"][0]["queries_total"],r["days"][0]["queries_blocked"]))
    def test_a_pihole_beside_it_still_rings(self):
        self.count(); self.report(answering=False)
        self.assertEqual(["dns:sample-pihole"],[a["source"] for a in self.alerts()])
    def test_a_name_keeps_its_kind(self):
        self.count(); self.assertEqual(409,self.post("report","dns/report",**{**READING,"resolver":"nextdns"}).status_code); self.assertEqual("nextdns",self.one()["kind"])
        self.assertEqual(422,self.post("report","dns/report",**{**READING,"kind":"other"}).status_code)
    def test_only_the_owner_gets_the_month(self):
        self.count(queries_total=77123,queries_blocked=33456,queries_month=991234)
        for path in ("dns","overview"):
            mine,theirs = (json.dumps(self.get(who,path)) for who in ("owner","phone"))
            for figure in ("77123","33456","991234"): self.assertIn(figure,mine); self.assertNotIn(figure,theirs)
    def test_an_older_database_gains_the_columns_and_keeps_its_pihole(self):
        import storage
        self.report()
        for name in ("kind","queries_month"): self.sql(f"ALTER TABLE resolvers DROP COLUMN {name}")
        storage._initialized = None
        r = self.one(); self.assertEqual(("pihole","answering",200,None),(r["kind"],r["state"],r["queries_total"],r["queries_month"]))

class Changes(Dns):
    def setUp(self):
        super().setUp(); self.scoped("phone","home","read")
    def change(self,who="owner",code=None,**body):
        body = {"revision":self.state()["revision"],**body}
        return self.ok(who,"dns/change",**body) if code is None else self.refused(code,who,"dns/change",**body)
    def test_owner_pause_and_resume_are_only_recorded(self):
        self.assertTrue(self.change(action="pause",minutes=5)["simulated"])
        self.assertIsNotNone(self.state()["paused_until"])
        self.change("phone",action="resume")
        self.assertIsNone(self.state()["paused_until"])
    def test_a_pause_ends_by_itself_and_has_a_limit(self):
        self.change(action="pause",minutes=1); self.clock += 61
        self.assertIsNone(self.state()["paused_until"])
        self.change(code=422,action="pause",minutes=61)
        self.change(code=422,action="pause")
        self.change(code=422,action="pause",minutes=5,domain="example.com")
    def test_another_identity_needs_an_approval_for_exactly_that(self):
        self.change("phone",403,action="pause",minutes=5)
        a = self.ok("phone","dns/ask",revision=1,action="pause",minutes=5)
        self.change("phone",409,action="pause",minutes=5,approval=a["id"])      # not yet approved
        self.ok("owner",f"approvals/{a['id']}/approve",minutes=5)
        self.change("phone",409,action="pause",minutes=30,approval=a["id"])     # not what was approved
        self.change("phone",409,action="deny",domain="example.com",approval=a["id"])
        self.change("phone",action="pause",minutes=5,approval=a["id"])
        self.change("phone",409,action="pause",minutes=5,approval=a["id"])      # spent
    def test_lists_and_stale_pages(self):
        self.change(action="allow",domain="example.com")
        self.change(action="deny",domain="example.com")
        self.assertEqual([(x["domain"],x["list"]) for x in self.state()["rules"]],[("example.com","deny")])
        self.refused(409,"owner","dns/change",revision=1,action="allow",domain="example.org")
        self.change(action="remove",domain="example.com")
        self.change(code=404,action="remove",domain="example.com")
        for bad in ("*.example.com","http://example.com","example","EXAMPLE.com","a..com"):
            self.change(code=422,action="allow",domain=bad)
    def test_the_stop_switch_holds_changes_but_not_readings(self):
        self.scoped("report","report")
        self.ok("owner","controls/stop")
        self.change(code=409,action="pause",minutes=5)
        self.assertEqual(self.post("phone","dns/ask",revision=1,action="pause",minutes=5).status_code,403)
        self.report()
        self.assertEqual(self.one()["state"],"answering")
    def test_a_replayed_change_happens_once(self):
        for _ in range(2): self.assertEqual(self.post("owner","dns/change",rid="same",revision=1,action="deny",domain="example.com").status_code,200)
        self.assertEqual(self.state()["revision"],2)

if __name__=="__main__": unittest.main()
