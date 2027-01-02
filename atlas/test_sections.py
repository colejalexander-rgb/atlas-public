"""Which sections and apps the page is offered, and what counts in Status, with and without the practice parts. PAGE-01."""
import os, unittest
from datetime import datetime, timezone
from pathlib import Path
from api_case import ApiCase
import alerts, core

HERE = Path(__file__).resolve().parent
EVERY = ["Today","Apps","Development","Agents","Status","Work","Usage","Home","Network"]
OWNER = [*EVERY,"Settings"]

class Sections(ApiCase):
    def off(self): os.environ.update(ATLAS_PRACTICE="off",ATLAS_LIVE_STATUS="on")
    def seen(self,who="owner"):
        d = self.get(who,"overview")
        return d["practice"],d["sections"],d["apps"]
    def iso(self): return datetime.fromtimestamp(self.clock,timezone.utc).isoformat()
    def host(self,name,simulated,condition="up"):
        self.ok("owner","status/report",reading=dict(id=name,kind="host",simulated=simulated,mode="active",last_attempt="success",
            last_attempt_at=self.iso(),last_success_at=self.iso(),max_age_minutes=5,payload=dict(condition=condition,backup_off=True)))
    def resolver(self,name,simulated,answering=True):
        self.ok("owner","dns/report",resolver=name,simulated=simulated,answering=answering,api_ok=answering,blocking="enabled")
    def receiver(self,name,simulated): self.ok("owner","radio/report",receiver=name,simulated=simulated,decoder="ok",headers=[])
    def test_unset_offers_everything_as_before(self):
        self.scoped("phone","read")
        for value in (None,"","on","yes","offline"):
            if value is not None: os.environ["ATLAS_PRACTICE"] = value
            self.assertEqual((True,OWNER,["Job Search","GigCheck","Finance","Burble","Food","Shopping","Income experiments"]),self.seen(),value)
            self.assertEqual((True,EVERY,["Job Search","GigCheck","Finance"]),self.seen("phone"),value)
    def test_off_shows_only_what_has_something_real(self):
        self.off(); self.scoped("phone","read")
        self.assertEqual((False,["Today","Apps","Development","Agents","Status","Network","Settings"],["Job Search","Finance","Burble","Food","Shopping","Income experiments"]),self.seen())
        self.assertEqual((False,["Today","Development","Status"],[]),self.seen("phone"))
        # A sample resolver or receiver is not a real one.
        self.resolver("sample-pihole",True); self.receiver("sample-radio",True)
        self.assertEqual(["Today","Apps","Development","Agents","Status","Network","Settings"],self.seen()[1])
        self.receiver("attic",False); self.assertEqual(["Today","Apps","Development","Agents","Status","Home","Network","Settings"],self.seen()[1])
        self.assertEqual(["Today","Development","Status","Home"],self.seen("phone")[1])      # NEXT-7: no resolver yet
        self.resolver("pihole",False); self.assertEqual(["Today","Apps","Development","Agents","Status","Home","Network","Settings"],self.seen()[1])
        self.ok("owner","services",id="web",name="Web app")
        self.assertEqual(["Today","Apps","Development","Agents","Status","Home","Network","Settings"],self.seen()[1])
        self.assertEqual(["Today","Development","Status","Home","Network"],self.seen("phone")[1])
    def test_gigcheck_waits_for_its_first_shift(self):
        self.off()
        self.assertNotIn("GigCheck",self.seen()[2])
        self.ok("owner","gig/shifts",id="made-up",day="2026-12-28",platform="Spark",gross_cents=10000,miles100=6000,minutes=240)
        self.assertEqual(["Job Search","GigCheck","Finance","Burble","Food","Shopping","Income experiments"],self.seen()[2])
        # Removed by mistake, it can still be put back, so the app stays.
        self.ok("owner","gig/shifts/made-up/removed",removed=True)
        self.assertIn("GigCheck",self.seen()[2])
    def test_status_counts_real_hosts_services_and_resolvers_alone(self):
        self.scoped("maker","report")
        self.host("sample-computer",True,"down"); self.resolver("sample-pihole",True,False)
        self.ok("owner","services",id="pretend-web",name="Pretend web")
        self.sql("UPDATE services SET simulated=1 WHERE id='pretend-web'")
        self.ok("maker","services/report",service="pretend-web",simulated=True,observed_at=self.iso(),state="stopped")
        self.clock += 7200; self.host("sample-computer",True,"down")
        before = self.get("owner","overview")
        self.assertEqual("attention",before["status"]["overall"]); self.assertEqual(["sample-computer"],[s["id"] for s in before["status"]["sources"]])
        self.assertTrue(before["history"])
        self.off()
        after = self.get("owner","overview")
        self.assertEqual(dict(overall="unknown",sources=[],alerts=[]),after["status"]); self.assertEqual([],after["history"])
        # The samples are only left out of the answer. They are all still stored.
        self.assertEqual([("sample-computer",)],self.sql("SELECT source FROM readings"))
        self.host("box",False); self.ok("owner","services",id="web",name="Web app")
        status = self.get("owner","overview")["status"]
        self.assertEqual(("ok",["box"],[]),(status["overall"],[s["id"] for s in status["sources"]],status["alerts"]))
        self.assertEqual(["box"],[h["source"] for h in self.get("owner","overview")["history"]])
        self.clock += 1; self.host("box",False,"down"); self.assertEqual("attention",self.get("owner","overview")["status"]["overall"])
    def test_a_silent_real_service_is_named_without_the_sample_one(self):
        os.environ["ATLAS_LIVE_STATUS"] = "on"; self.scoped("maker","report"); self.host("box",False)
        for name,sample in (("web",0),("pretend-web",1)):
            self.ok("owner","services",id=name,name=name); self.sql("UPDATE services SET simulated=? WHERE id=?",sample,name)
            self.ok("maker","services/report",service=name,simulated=bool(sample),observed_at=self.iso(),state="running")
        self.clock += 3600; self.host("box",False); self.off()
        self.assertEqual(["No current reading for web"],[a["text"] for a in self.get("owner","overview")["status"]["alerts"]])
    def test_notices_and_plans_about_samples_are_left_out(self):
        os.environ["ATLAS_LIVE_STATUS"] = "on"
        self.host("sample-computer",True,"down"); self.host("box",False,"down")
        self.ok("owner","alerts/planned",source="sample-computer",until=datetime.fromtimestamp(self.clock+3600,timezone.utc).isoformat())
        with core.store() as c: alerts.check(c)
        lines = lambda:[line for n in self.get("owner","overview")["alerts"]["notices"] for line in n["lines"]]
        self.assertEqual(["box is down","sample-computer is down"],sorted(lines()))
        self.off()
        self.assertEqual(["box is down"],lines()); self.assertEqual([],self.get("owner","overview")["alerts"]["planned"])
        # One line about a real service and a sample one is kept, and says so.
        self.sql("INSERT INTO notices(at,kind,lines) VALUES(?,?,?)",self.clock,"problem",'["No current reading for Web app, Sample Network"]')
        self.ok("owner","services",id="web",name="Web app")
        self.assertIn("No current reading for Web app, Sample Network · sample data",lines())
    def test_the_demo_addresses_are_gone(self):
        event = dict(key="a",revision=1,action="advance")
        self.assertEqual(200,self.http.get("/state").status_code)
        self.off()
        for got in (self.http.get("/state"),self.http.get("/state/"),self.http.post("/event",json=event)):
            self.assertEqual((404,{"detail":"Practice disabled"}),(got.status_code,got.json()))
        del os.environ["ATLAS_PRACTICE"]
        self.assertEqual(0,self.http.get("/state").json()["step"],"The refused event changed something")
    def test_the_served_page_says_that_practice_is_off(self):
        said = lambda:self.http.get("/").text.split("<script>")[0]
        self.assertNotIn("data-bare>",said()); self.assertIn("agents run on a pretend AI",said())
        for value in ("off","OFF","Off"):
            os.environ["ATLAS_PRACTICE"] = value
            self.assertIn("<html lang=en data-bare>",said(),value)
            for word in ("Sandbox","Sample data","pretend AI"): self.assertNotIn(word,said(),value)
            for kept in ("<span class=tag>Live data</span>",">Credential<","The credential stays in page memory.</p>"): self.assertIn(kept,said(),value)
    def test_no_sign_in_may_be_named_atlas(self):
        # Atlas writes its own entries under this name.
        for name in ("atlas","Atlas","a.t.l.a.s"):
            self.assertEqual("Identity exists",self.refused(409,"owner","identities",name=name,scopes=["report"]),name)
    def test_a_real_name_inside_a_sample_name_does_not_keep_the_line(self):
        self.ok("owner","services",id="finance",name="Finance")
        self.ok("owner","services",id="pretend-finance",name="Sample Finance")
        self.sql("UPDATE services SET simulated=1 WHERE id='pretend-finance'")
        add = lambda line:self.sql("INSERT INTO notices(at,kind,lines) VALUES(?,?,?)",self.clock,"problem",'["%s"]'%line)
        add("Sample Finance is stopped"); add("Finance is stopped"); add("Finance, Sample Finance are silent")
        self.off()
        lines = [line for n in self.get("owner","overview")["alerts"]["notices"] for line in n["lines"]]
        self.assertEqual(["Finance, Sample Finance are silent · sample data","Finance is stopped"],lines)
    def test_newer_sample_notices_do_not_push_a_real_one_away(self):
        self.ok("owner","services",id="web",name="Web app")
        self.sql("INSERT INTO notices(at,kind,lines) VALUES(?,?,?)",self.clock,"problem",'["Web app is stopped"]')
        for _ in range(alerts.SHOWN+1):
            self.sql("INSERT INTO notices(at,kind,lines) VALUES(?,?,?)",self.clock,"problem",'["sample-computer is down"]')
        self.off()
        self.assertEqual([["Web app is stopped"]],[n["lines"] for n in self.get("owner","overview")["alerts"]["notices"]])
    def test_a_sample_service_has_no_open_alert(self):
        self.ok("owner","services",id="pretend-web",name="Pretend web")
        self.sql("UPDATE services SET simulated=1 WHERE id='pretend-web'")
        for source in ("service:pretend-web","service:web"):
            self.sql("INSERT INTO alerts(source,key,text,opened) VALUES(?,?,?,?)",source,"down",source+" is stopped",self.clock)
        self.ok("owner","services",id="web",name="Web app")
        self.off()
        self.assertEqual(["service:web"],[a["source"] for a in self.get("owner","overview")["alerts"]["open"]])
    def test_the_installed_copy_leaves_practice_off(self):
        # The image holds no Compose files, so there is nothing to read there.
        for name,line in (("compose.installed.yaml","ATLAS_PRACTICE: ${ATLAS_PRACTICE:-off}"),("compose.yaml","ATLAS_PRACTICE: ${ATLAS_PRACTICE:-}")):
            if (HERE/name).is_file(): self.assertIn(line,(HERE/name).read_text(encoding="utf-8"),name)

if __name__=="__main__": unittest.main()
