"""SERV-05: Atlas's own timed jobs on Services, with history and notices. Every employer, address and project is made up."""
import io, json, os, time, unittest
from contextlib import redirect_stderr
from datetime import datetime, timezone
from unittest.mock import patch
from fastapi.testclient import TestClient
from api_case import lasting
import app, alerts, bank, job_fetch, services, upkeep, storage
import test_job_fetch as fetching, test_job_search as jobs
from test_services import Case

HOUR = 3600
SECRET = "https://user:hunter2@bank.example.invalid/Example-Employer"
REPO = "sample-owner/app"

class Jobs(Case):
    def setUp(self):
        super().setUp(); self.watch = upkeep.Watch(); self.said = io.StringIO()
        caught = redirect_stderr(self.said); caught.__enter__(); self.addCleanup(caught.__exit__,None,None,None)
    def run_for(self,seconds,step=upkeep.EVERY):
        """Atlas running: a turn every minute and the alert check in between."""
        for _ in range(int(seconds//step)): self.clock += step; self.watch.tick(); alerts.tick()
    def start(self):
        self.watch = upkeep.Watch(); self.watch.tick(); alerts.tick()
    def listed(self): return {s["name"]:s for s in self.get("phone","services")["services"]}
    def states(self): return {name:(s["state"],s["reason"]) for name,s in self.listed().items()}
    def notices(self): return [(k,json.loads(l)) for k,l in self.sql("SELECT kind,lines FROM notices ORDER BY id")]
    def told(self): return [line for _,lines in self.notices() for line in lines]

    def connect(self,good=0):
        """The bank is connected, and its last good sync was this long ago. None: there was none yet."""
        bank.save(dict(access=SECRET,zone="UTC",since=bank.iso(self.clock-(good or 0)),last_good=None if good is None else bank.iso(self.clock-good)))
    def synced(self): bank.save({**bank.load(),"last_good":bank.iso(self.clock)})
    def copied(self,ago=0): self.sql("INSERT OR REPLACE INTO job_import VALUES(2,'made-up','',1,1,'{}',?)",self.clock-ago)
    def fetching(self):
        on = patch.dict(os.environ,ATLAS_JOB_FETCH="on"); on.start(); self.addCleanup(on.stop)
        self.get("owner","job-search")
        self.ok("owner","job-search/settings",revision=self.get("owner","job-search/settings")["revision"],settings=json.dumps(jobs.own()))
        self.ok("owner","job-search/searches",revision=self.get("owner","job-search/searches")["revision"],searches=json.dumps(fetching.lists()))
    def fetched(self,*ok,ago=0):
        with storage.db() as c: job_fetch.keep(c,dict(last=dict(at=job_fetch.moment(self.clock-ago),added=0,sources=[dict(name=f"Example source {n}",ok=x,why=None if x else SECRET) for n,x in enumerate(ok)])))
    def project(self):
        self.ok("owner","changes/projects",repo=REPO); self.scoped("reader","report")
    def read(self,**brought):
        """The reader reports. By default with a list, which is empty."""
        self.ok("reader","changes/report",repo=REPO,private=False,simulated=False,observed_at=datetime.fromtimestamp(self.clock,timezone.utc).isoformat(),**(brought or dict(changes=[])))

class Allowance(Jobs):
    NAME = "Allowance reader"
    STOPPED = "Nothing heard for an hour, so the allowance figures stand still"
    def sent(self,ago=0):
        """A reader is named and signed in, and its last reading was this long ago."""
        if not self.sql("SELECT 1 FROM identities WHERE name='meter'"):
            self.scoped("meter","report"); self.sql("UPDATE allowance_readers SET reader='meter' WHERE provider='claude'")
        self.sql("UPDATE allowance_readers SET sent=? WHERE provider='claude'",self.clock-ago)
    def test_it_is_listed_once_a_reading_arrived(self):
        self.watch.tick(); self.assertEqual(self.listed(),{})
        self.sent(); self.watch.tick(); self.assertEqual(self.states(),{self.NAME:("running",None)})
    def test_a_reader_with_a_sign_in_that_stops_is_told_once(self):
        """HEALTH-6."""
        self.sent(); self.run_for(3*HOUR)
        self.assertEqual(self.states(),{self.NAME:("stopped",self.STOPPED)})
        self.assertEqual(self.told(),["Allowance reader is stopped: "+self.STOPPED])
    def test_a_reader_that_is_not_set_up_raises_nothing(self):
        """HEALTH-6. As after a restore on a new computer, or a switch off by the owner."""
        for switch_off in ("UPDATE allowance_readers SET reader=NULL","UPDATE identities SET revoked=1 WHERE name='meter'"):
            with self.subTest(switch_off):
                self.sql("DELETE FROM identities WHERE name='meter'"); self.sql("DELETE FROM notices")
                self.sent(); self.run_for(600); self.sql(switch_off); self.run_for(2*HOUR)
                self.assertEqual((self.states()[self.NAME],self.told()),(("unknown",None),[]))
    def test_an_open_notice_closes_silently_when_the_reader_is_switched_off(self):
        self.sent(); self.run_for(2*HOUR); told = self.told(); self.assertEqual(len(told),1)
        self.sql("UPDATE allowance_readers SET reader=NULL"); self.run_for(HOUR)
        self.assertEqual((self.sql("SELECT 1 FROM alerts"),self.told()),([],told))
    def test_a_newly_named_reader_is_not_late_before_its_first_reading(self):
        self.sent(); self.run_for(600); self.sql("UPDATE identities SET revoked=1 WHERE name='meter'"); self.run_for(2*HOUR)
        self.scoped("meter-2","report")
        revision = next(r["revision"] for r in self.get("owner","allowance")["readers"] if r["provider"]=="claude")
        self.ok("owner","allowance/claude",revision=revision,reader="meter-2"); self.run_for(2*HOUR)
        self.assertEqual(self.told(),[])
    def test_one_that_stopped_long_ago_is_not_listed(self):
        self.sent(upkeep.COPY+1); self.watch.tick(); self.assertEqual(self.listed(),{})

class List(Jobs):
    def test_nothing_that_is_not_set_up_is_listed(self):
        self.get("owner","job-search"); self.watch.tick()
        self.assertEqual((self.listed(),self.said.getvalue()),({},""))
    def test_each_job_is_added_the_first_time_it_is_set_up(self):
        self.connect(); self.watch.tick(); self.assertEqual(self.states(),{"Bank sync":("running",None)})
        self.fetching(); self.copied(HOUR); self.project(); self.read(); self.run_for(60)
        self.assertEqual(self.states(),{n:("running",None) for n in ("Bank sync","Job fetching","Job Search daily copy","Pull request reader")})
        one = self.listed()["Bank sync"]; self.assertEqual((one["id"],one["simulated"],one["address"],one["host"],one["this_week"]["checks"]),("atlas-bank-sync",False,None,None,2))
    def test_live_readings_off_sends_nothing(self):
        self.connect()
        with patch.dict(os.environ,ATLAS_LIVE_STATUS=""): self.watch.tick()
        self.assertEqual(self.listed(),{})
    def test_a_job_the_owner_retired_stays_retired(self):
        self.connect(); self.watch.tick(); self.ok("owner","services/atlas-bank-sync/retire",revision=1,retired=True)
        before = self.sql("SELECT checks FROM service_days"); self.run_for(HOUR)
        d = self.get("phone","services"); self.assertEqual((d["services"],[s["id"] for s in d["retired"]],self.sql("SELECT checks FROM service_days")),([],["atlas-bank-sync"],before))
        self.assertEqual(self.said.getvalue(),"")
    def test_an_old_import_does_not_list_the_daily_copy(self):
        self.get("owner","job-search"); self.copied(upkeep.COPY+1); self.watch.tick(); self.assertEqual(self.listed(),{})
        self.copied(upkeep.COPY); self.watch.tick(); self.assertEqual(list(self.listed()),["Job Search daily copy"])
    def test_fetching_that_is_switched_off_is_not_listed(self):
        self.fetching()
        with patch.dict(os.environ,ATLAS_JOB_FETCH=""): self.watch.tick()
        self.assertEqual(self.listed(),{})
    def test_the_reader_is_heard_on_any_of_its_projects(self):
        self.project(); self.read(); self.clock += 2*HOUR
        self.ok("owner","changes/projects",repo="sample-owner/other")
        self.ok("reader","changes/report",repo="sample-owner/other",private=False,simulated=False,observed_at=datetime.fromtimestamp(self.clock,timezone.utc).isoformat(),trouble="limit")
        self.watch.tick(); self.assertEqual(self.states()["Pull request reader"],("running",None))
    def test_a_reader_that_gets_no_list_is_told_once(self):
        """HEALTH-5."""
        self.project()
        for _ in range(18): self.read(trouble="limit"); self.run_for(600)
        words = "It runs, but has had no list from GitHub for an hour"
        self.assertEqual((self.states()["Pull request reader"],self.told()),(("stopped",words),["Pull request reader is stopped: "+words]))
    def test_a_pull_request_reader_whose_sign_in_was_revoked_raises_nothing(self):
        """HEALTH-6."""
        self.project(); self.read(); self.run_for(600); self.sql("UPDATE identities SET revoked=1 WHERE name='reader'"); self.run_for(3*HOUR)
        self.assertEqual(self.told(),[])
    def test_a_restored_reader_with_a_new_sign_in_and_no_list_is_told(self):
        self.project(); self.read(); self.sql("UPDATE change_latest SET old=1"); self.sql("UPDATE identities SET revoked=1 WHERE name='reader'")
        self.scoped("reader-2","report"); self.clock += 60
        for _ in range(12):
            self.ok("reader-2","changes/report",repo=REPO,private=False,simulated=False,observed_at=datetime.fromtimestamp(self.clock,timezone.utc).isoformat(),trouble="limit")
            self.run_for(600)
        self.assertEqual(len(self.told()),1)
    def test_a_disconnected_bank_raises_nothing(self):
        self.connect(); self.run_for(600); bank.file().unlink(); self.run_for(HOUR); self.assertEqual(self.told(),[])
    def test_a_sample_project_is_no_reader(self):
        self.ok("owner","changes/sample"); self.watch.tick(); self.assertEqual(self.listed(),{})
    def test_the_owner_may_rename_a_job(self):
        self.connect(); self.watch.tick(); self.ok("owner","services/atlas-bank-sync/change",revision=1,name="Money",group="House"); self.run_for(60)
        self.assertEqual(list(self.listed()),["Money"])

class NotWell(Jobs):
    def check(self,name,limit,words):
        self.watch.tick(); self.run_for(upkeep.CATCH_UP)
        self.clock = self.began+limit; self.watch.turned = self.clock; self.watch.tick(); self.assertEqual(self.states()[name],("running",None))
        self.run_for(60); self.assertEqual(self.states()[name],("stopped",words))
        alerts.tick(); self.assertEqual(self.told()[-1],f"{name} is stopped: {words}")
    def test_the_bank_after_two_missed_syncs(self):
        self.began = self.clock; self.connect(); self.check("Bank sync",13*HOUR,"No good sync for 13 hours")
        self.synced(); self.run_for(60); self.assertEqual(self.states()["Bank sync"],("running",None))
    def test_a_bank_that_never_synced_counts_from_when_it_was_connected(self):
        self.began = self.clock; self.connect(None); self.check("Bank sync",13*HOUR,"No good sync for 13 hours")
    def test_one_failed_sync_is_not_a_problem(self):
        self.connect(); bank.save({**bank.load(),"last_try":dict(at=bank.iso(self.clock),ok=False,why=SECRET)}); self.watch.tick()
        self.assertEqual(self.states()["Bank sync"],("running",None))
    def test_job_fetching_after_25_hours_without_a_run(self):
        self.fetching(); self.began = self.clock; self.fetched(True); self.check("Job fetching",25*HOUR,"No finished run for 25 hours")
    def test_job_fetching_that_never_ran_counts_from_when_it_was_listed(self):
        self.fetching(); self.began = self.clock; self.check("Job fetching",25*HOUR,"No finished run for 25 hours")
    def test_sources_that_were_not_asked_hide_no_failure(self):
        """FETCH-14 and KEEP-2. They say nothing of the run, so neither do they make an alert alone."""
        self.fetching(); idle = [dict(name="Example parks (workday)",ok=True,why="asked in the last day",asked=False),dict(name="Example board",ok=True,why="asked a short time ago")]
        for more,state in (([],"running"),([dict(name="Example source",ok=True,why=None)],"running"),([dict(name="Example source",ok=False,why=SECRET)],"unhealthy")):
            with self.subTest(state,n=len(more)):
                with storage.db() as c: job_fetch.keep(c,dict(last=dict(at=job_fetch.moment(self.clock),added=0,sources=idle+more)))
                self.run_for(60); self.assertEqual(state,self.states()["Job fetching"][0])
    def test_every_source_failing_is_told_and_one_is_not(self):
        self.fetching(); self.fetched(True,False); self.watch.tick(); self.assertEqual(self.states()["Job fetching"],("running",None))
        self.fetched(False,False); self.run_for(60)
        self.assertEqual(self.states()["Job fetching"],("unhealthy","Every source of the last run failed"))
        self.assertEqual(self.told(),["Job fetching is unhealthy: Every source of the last run failed"])
    def test_a_list_that_no_longer_fits_goes_silent(self):
        self.fetching(); self.watch.tick(); self.sql("UPDATE job_searches SET data='{}'"); self.run_for(HOUR)
        self.assertEqual(self.states()["Job fetching"],("unknown",None)); self.assertEqual(self.told(),["No current reading for Job fetching"])
    def test_the_daily_copy_after_48_hours(self):
        self.get("owner","job-search"); self.began = self.clock; self.copied(); self.check("Job Search daily copy",48*HOUR,"No copy for 48 hours")
    def test_the_reader_after_an_hour(self):
        self.project(); self.began = self.clock; self.read(); self.check("Pull request reader",HOUR,"Nothing heard for an hour, so pull requests and line counts stand still")

class NightOff(Jobs):
    def set_up(self):
        self.fetching(); self.project(); self.connect(); self.fetched(True); self.copied(); self.read(); self.watch.tick(); self.run_for(600)
        self.assertEqual({s for s,_ in self.states().values()},{"running"})
    def morning(self,night=60*HOUR):
        self.clock += night; self.start()
    def all_again(self):
        self.synced(); self.fetched(True); self.copied(); self.read()
    def test_late_jobs_count_as_running_while_they_catch_up(self):
        self.set_up(); self.morning()
        self.run_for(10*60); self.assertEqual({s for s,_ in self.states().values()},{"running"})
        self.all_again(); self.run_for(HOUR/2)
        self.assertEqual(self.notices(),[])
        h = self.history("atlas-bank-sync")
        self.assertEqual([x["state"] for x in h["changes"]],["running","silent","running"])
        self.assertEqual((h["year"]["up_pct"],h["year"]["hours_seen"]<h["year"]["hours_expected"]),(100,True),"a gap, not a failure")
    def test_a_job_still_late_after_30_minutes_is_told(self):
        self.set_up(); self.morning(); self.run_for(upkeep.CATCH_UP-60); self.assertEqual(self.notices(),[])
        self.run_for(120); self.assertEqual({s for s,_ in self.states().values()},{"stopped"})
        self.assertEqual([(k,len(l)) for k,l in self.notices()],[("problem",4)],"jobs that stop together are told together")
    def test_the_time_to_catch_up_is_30_minutes(self):
        self.connect(14*HOUR); self.watch.tick(); self.clock += HOUR*30; self.sql("DELETE FROM alerts"); self.start()
        self.run_for(29*60); self.assertEqual(self.states()["Bank sync"][0],"running"); self.run_for(2*60); self.assertEqual(self.states()["Bank sync"][0],"stopped")
    def tried(self,job):
        """One try of the job begins now, and brings nothing."""
        if job=="bank": bank.save({**bank.load(),"times":[*bank.times(bank.load()),self.clock]})
        else:
            with storage.db() as c: data = job_fetch.state(c); job_fetch.keep(c,{**data,"times":[*job_fetch.times(data),self.clock]})
    def test_one_failed_try_after_a_night_off_is_not_told(self):
        self.connect(); self.watch.tick(); self.morning(15*HOUR); self.tried("bank"); bank.save({**bank.load(),"more":[self.clock+n for n in (60,120,180,240)]})      # one sync that asked five times
        self.run_for(5*HOUR); self.assertEqual((self.states()["Bank sync"][0],self.notices()),("running",[]))
        self.tried("bank"); self.run_for(upkeep.UNDER_WAY); self.assertEqual(self.notices(),[],"the second may still be running")
        self.run_for(60); self.assertEqual(self.told(),["Bank sync is stopped: No good sync for 13 hours"],"the second is")
    def test_a_second_try_that_works_is_never_told(self):
        self.fetching(); self.fetched(True); self.watch.tick(); self.clock += 14*HOUR; self.tried("fetch")
        self.morning(12*HOUR); self.run_for(HOUR/2); self.tried("fetch"); self.run_for(job_fetch.RUN); self.fetched(True); self.run_for(HOUR)
        self.assertEqual((self.states()["Job fetching"][0],self.notices()),("running",[]))
    def test_a_job_that_fails_once_a_day_is_told_in_the_end(self):
        self.connect(); self.watch.tick()
        for day in range(6):
            self.morning(19*HOUR); self.tried("bank"); self.run_for(5*HOUR)
            if day<2: self.assertEqual(self.notices(),[],day)
        self.assertEqual(self.told(),["Bank sync is stopped: No good sync for 13 hours"])
    def test_a_try_without_a_second_is_told_after_the_next_turn(self):
        self.connect(); self.watch.tick(); self.morning(15*HOUR); self.tried("bank")
        self.run_for(bank.EVERY+upkeep.SPARE); self.assertEqual(self.notices(),[]); self.run_for(60); self.assertEqual(len(self.told()),1)
    def test_a_fetch_cut_off_or_still_under_way_is_not_late(self):
        self.fetching(); self.fetched(True); self.watch.tick(); self.clock += 14*HOUR; self.tried("fetch")
        self.morning(10*HOUR); self.run_for(2*HOUR); self.assertEqual((self.states()["Job fetching"][0],self.notices()),("running",[]))
        self.run_for(HOUR+120); self.assertEqual(self.states()["Job fetching"][0],"stopped")
    def test_an_unreadable_minute_tells_no_recovery(self):
        self.connect(14*HOUR); self.watch.tick(); self.run_for(upkeep.CATCH_UP+600); self.morning()
        with patch.object(bank,"status",side_effect=OSError): self.run_for(60)
        self.run_for(HOUR); self.assertEqual(self.states()["Bank sync"][0],"stopped"); self.assertEqual([k for k,_ in self.notices()],["problem"])
    def test_a_restored_copy_tells_no_recovery(self):
        self.connect(14*HOUR); self.watch.tick(); self.run_for(upkeep.CATCH_UP+600); self.sql("DELETE FROM service_latest")      # as recovery.py does
        self.morning(); self.run_for(HOUR); self.assertEqual([k for k,_ in self.notices()],["problem"])
    def test_what_was_stopped_before_stays_stopped(self):
        self.connect(14*HOUR); self.watch.tick(); self.run_for(upkeep.CATCH_UP+600); told = self.notices(); self.assertEqual(len(told),1)
        self.morning(); self.run_for(upkeep.CATCH_UP-60); self.assertEqual(self.states()["Bank sync"],("stopped","No good sync for 13 hours"))
        self.run_for(HOUR); self.assertEqual(self.notices(),told,"neither a recovery nor the same problem again")
    def test_a_computer_that_slept_starts_again(self):
        self.set_up(); self.clock += 20*HOUR; self.watch.tick(); alerts.tick()
        self.assertEqual({s for s,_ in self.states().values()},{"running"}); self.assertEqual(self.notices(),[])
        self.run_for(upkeep.CATCH_UP+60); self.assertEqual(self.states()["Bank sync"][0],"stopped")

class Fixed(Jobs):
    def test_nothing_of_a_job_reaches_a_reading(self):
        self.fetching(); self.connect(14*HOUR); bank.save({**bank.load(),"last_try":dict(at=bank.iso(self.clock),ok=False,why=SECRET)}); self.fetched(False); self.watch.tick(); self.run_for(upkeep.CATCH_UP+60)
        with patch.object(bank,"status",side_effect=ValueError(SECRET)): self.run_for(300)
        kept = lasting(json.dumps([self.sql(f"SELECT * FROM {t}") for t in ("services","service_latest","service_days","service_changes","alerts","notices")]))
        self.assertIn("atlas-bank-sync",kept)
        for word in ("hunter2","bank.example","Example-Employer","Example source"): self.assertNotIn(word,kept+self.said.getvalue(),word)
    def test_a_job_that_cannot_be_read_is_unknown_and_the_others_are_sent(self):
        self.connect(); self.fetching(); self.fetched(True); self.watch.tick()
        with patch.object(bank,"status",side_effect=OSError(SECRET)): self.run_for(180)
        self.assertEqual(self.states(),{"Bank sync":("unknown",upkeep.UNREAD),"Job fetching":("running",None)})
        self.assertEqual(self.listed()["Bank sync"]["last_state"],"unknown")
        self.assertEqual(self.sql("SELECT reason FROM service_latest WHERE service='atlas-bank-sync'"),[(upkeep.UNREAD,)])
        self.assertEqual(self.told(),["Bank sync cannot be checked: "+upkeep.UNREAD])
        self.assertIn("OSError",self.said.getvalue()); self.assertNotIn("hunter2",self.said.getvalue())
    def test_an_unreadable_job_that_was_never_listed_is_not_added(self):
        self.get("owner","job-search"); self.copied()
        with patch.object(bank,"status",side_effect=OSError): self.watch.tick()
        self.assertEqual(list(self.listed()),["Job Search daily copy"])
    def test_a_job_that_cannot_be_sent_holds_up_no_other(self):
        self.ok("owner","services",id="atlas-bank-sync",name="Taken"); self.send("atlas-bank-sync")
        self.connect(); self.get("owner","job-search"); self.copied(); self.watch.tick()
        self.assertEqual(self.sql("SELECT actor FROM service_latest ORDER BY service"),[("probe",),("atlas",)])
        self.assertIn("atlas-bank-sync HTTPException",self.said.getvalue())
    def test_an_outside_reporter_cannot_take_a_job_over(self):
        self.connect(); self.watch.tick(); self.clock += 1
        self.assertEqual(self.refused(403,"probe","services/report",**self.body("atlas-bank-sync")),"Another reporter owns this service")

class Busy(Jobs):
    def test_a_slow_save_leaves_no_job_unreadable(self):
        self.fetching(); self.project(); self.read(); self.copied(); self.connect()
        for check in (upkeep.job_fetching,upkeep.job_copy,upkeep.pr_reader):
            with self.slow_save(): self.assertTrue(check(None),check.__name__)
        with self.slow_save(): self.watch.tick()
        self.assertEqual(({s for s,_ in self.states().values()},len(self.states()),self.said.getvalue()),({"running"},4,""))

class Running(Jobs):
    def test_atlas_sends_by_itself_once_it_starts(self):
        self.connect()
        with TestClient(app.app,base_url="http://localhost"):
            end = time.time()+10
            while not self.listed() and time.time()<end: time.sleep(.05)
        self.assertEqual(list(self.listed()),["Bank sync"])

if __name__=="__main__": unittest.main()
