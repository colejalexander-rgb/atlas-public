"""The scanner page: decoded public alerts, once each, with a receiver that can go stale."""
import os, unittest
from api_case import ApiCase
import storage, recovery

H = "ZCZC-WXR-TOR-039001+0045-3630000-KABC/NWS-"   # day 363 of 2026 is 29 December

class Radio(ApiCase):
    def setUp(self):
        super().setUp(); self.clock = 1798502400.0   # 29 December 2026, 00:00 UTC
        self.scoped("sdr","report"); self.scoped("phone","read")
    def report(self,headers=(),decoder="ok",**kw):
        return self.ok("sdr","radio/report",receiver="attic",decoder=decoder,headers=list(headers),**kw)
    def view(self): return self.get("phone","radio")
    def test_an_alert_is_listed_once_and_ends(self):
        self.report([H,H]); self.report([H])
        v = self.view(); [e] = v["events"]
        self.assertEqual((e["event"],e["times"],e["active"],e["ends_at"],v["recording"]),("TOR",2,True,"2026-12-29T00:45:00+00:00",False))
        self.clock += 46*60
        v = self.view()
        self.assertEqual((v["events"][0]["active"],v["receivers"][0]["state"]),(False,"stale"))
    def test_a_retry_is_not_a_second_hearing(self):
        for _ in range(2): self.post("sdr","radio/report",rid="same",receiver="attic",decoder="ok",headers=[H])
        self.assertEqual(self.view()["events"][0]["times"],1)
        self.assertEqual(self.sql("SELECT count(*) FROM request_log WHERE actor='sdr'"),[(0,)])
    def test_health_and_refusals(self):
        self.report(decoder="failed")
        self.assertEqual(self.view()["receivers"][0]["state"],"error")
        self.refused(422,"sdr","radio/report",receiver="attic",decoder="ok",headers=["NNNN"])
        self.refused(403,"sdr","radio/report",receiver="attic",decoder="ok",simulated=False)
        self.scoped("other","report")
        self.refused(403,"other","radio/report",receiver="attic",decoder="ok")
        self.refused(403,"phone","radio/report",receiver="attic",decoder="ok")
    def test_old_alerts_are_dropped_and_the_owner_can_clear(self):
        self.report([H]); self.clock += 31*86400
        self.assertEqual(self.view()["events"],[])
        self.report([H]); self.refused(403,"phone","radio/clear"); self.ok("owner","radio/clear")
        self.assertEqual(self.view()["events"],[])
    def hear(self,receiver,*headers): return self.ok("sdr","radio/report",receiver=receiver,decoder="ok",headers=list(headers))
    def test_an_alert_two_receivers_heard_outlives_either(self):
        self.hear("attic",H); self.clock += 1; self.hear("shed",H)
        [e] = self.view()["events"]; self.assertEqual((e["receiver"],e["times"]),("attic",2))
        self.ok("owner","radio/forget",receiver="attic")
        [e] = self.view()["events"]; self.assertEqual((e["receiver"],e["times"]),("shed",1))
        self.ok("owner","radio/forget",receiver="shed"); self.assertEqual(self.view()["events"],[])
    def test_a_busy_receiver_keeps_anothers_copy_of_a_shared_alert(self):
        self.hear("shed",H); self.clock += 1; self.hear("attic",H)
        for n in range(5): self.clock += 1; self.hear("shed",*[H.replace("039001",f"{n*10+i:06d}") for i in range(10)])
        self.assertEqual(self.sql("SELECT receiver FROM radio_events WHERE header=?",H),[("attic",)])
        self.assertEqual(self.sql("SELECT count(*) FROM radio_events WHERE receiver='shed'"),[(40,)])
    def test_clear_counts_alerts_not_hearings(self):
        self.hear("attic",H); self.hear("shed",H)
        self.assertEqual(self.ok("owner","radio/clear")["removed"],1)
    def older(self):
        """Put back the table as it was when an alert belonged to one receiver."""
        self.sql("DROP TABLE radio_events")
        self.sql("CREATE TABLE radio_events(header TEXT PRIMARY KEY, receiver TEXT NOT NULL, first REAL NOT NULL, last REAL NOT NULL, times INTEGER NOT NULL, simulated INTEGER NOT NULL)")
        self.sql("INSERT INTO radio_events VALUES(?,'attic',?,?,3,1)",H,self.clock,self.clock)
        storage._initialized = None
    def test_an_older_database_upgrades_with_its_alerts(self):
        self.hear("attic"); self.older()
        [e] = self.view()["events"]; self.assertEqual((e["receiver"],e["times"]),("attic",3))
        self.hear("shed",H); self.ok("owner","radio/forget",receiver="attic")
        self.assertEqual([e["receiver"] for e in self.view()["events"]],["shed"])
        self.assertEqual(self.sql("SELECT name FROM sqlite_master WHERE name LIKE 'radio_%'"),[("radio_events",)])
        storage._initialized = None; self.assertEqual(len(self.view()["events"]),1)
    def test_a_recovery_copy_keeps_alerts_and_drops_receivers(self):
        for older in (False,True):
            with self.subTest(older=older):
                self.hear("attic",H); self.hear("shed",H)
                if older: self.older()
                live,copy = self.path,f"{self.path}.{older}.copy"
                recovery.check(live,copy); os.environ["ATLAS_DB"] = self.path = copy
                self.sql("UPDATE identities SET revoked=0")   # stands in for issuing new ones
                v = self.view(); self.assertEqual((v["receivers"],len(v["events"])),([],1))
                # No receiver is listed after a restore, but the alerts it heard can still be forgotten.
                self.ok("owner","radio/forget",receiver="attic")
                self.refused(404,"owner","radio/forget",receiver="attic")
                self.assertEqual(len(self.view()["events"]),0 if older else 1)
                os.environ["ATLAS_DB"] = self.path = live

if __name__=="__main__": unittest.main()
