"""CREW-01. Each agent has its own switch and provider, and experiments only get what is spare."""
import os, unittest
from datetime import datetime, timezone
from unittest.mock import patch
from api_case import ApiCase

DAY = 86400
class Crew(ApiCase):
    def setUp(self):
        super().setUp()
        self.scoped("robot","worker"); self.scoped("phone","read","task"); self.count = 0; self.end = self.clock+7*DAY
        for p in ("claude","codex"): self.ok("owner",f"providers/{p}/switch",revision=1,enabled=True)
    def iso(self,t): return datetime.fromtimestamp(t,timezone.utc).isoformat()
    def add(self,id,on=True,**kw):
        body = {**dict(name=id.title(),duty="Does small jobs",part="staff",provider="claude",share_pct=20),**kw}
        if body["part"]=="experiment": body["share_pct"] = 0
        self.ok("owner","crew",id=id,**body)
        if on: self.ok("owner",f"crew/{id}/switch",revision=1,enabled=True)
        return body
    def see(self,id): return next(a for a in self.get("phone","overview")["crew"] if a["id"]==id)
    def gauge(self,left,name="claude"):
        """Switch the gauge on, keeping nothing, with a fresh reading."""
        f = next(f for f in self.get("phone","overview")["fuel"] if f["provider"]==name)
        if not f["enabled"]: self.ok("owner","fuel/"+name,revision=f["revision"],enabled=True,keep_early=0,keep_middle=0,keep_last=0)
        self.clock += 1; self.ok("owner","costs/reading",provider=name,observed_at=self.iso(self.clock),allowance_left_pct=left,resets_at=self.iso(self.end)); self.clock += 1
    def claim(self,agent=None,adapter="claude"):
        """The refusal, or None when the job started and ended."""
        self.count += 1; id = f"t{self.count}"; self.ok("phone","tasks",id=id,title="x")
        r = self.post("robot","workers/claim",task_id=id,revision=1,adapter=adapter,**({"agent":agent} if agent else {}))
        if r.status_code==200: self.ok("robot","workers/finish",lease_id=r.json()["lease_id"],outcome="failed",evidence="x"); return None
        self.assertEqual(r.status_code,409,r.text); return r.json()["detail"]

    # CREW-1
    def test_only_the_owner_adds_changes_and_switches(self):
        body = self.add("builder",on=False); self.assertEqual((self.see("builder")["enabled"],self.see("builder")["may_start"]),(False,False))
        self.assertIn("switched off",self.claim("builder")); self.refused(409,"owner","crew",id="builder",**body)
        for who in ("robot","phone"):
            self.refused(403,who,"crew",id="other",**body); self.refused(403,who,"crew/builder/change",revision=1,**body); self.refused(403,who,"crew/builder/switch",revision=1,enabled=True)
        self.ok("owner","crew/builder/switch",revision=1,enabled=True); self.refused(409,"owner","crew/builder/switch",revision=1,enabled=False); self.refused(409,"owner","crew/builder/change",revision=1,**body)
        self.assertIsNone(self.claim("builder")); self.ok("owner","crew/builder/switch",revision=2,enabled=False); self.assertIn("switched off",self.claim("builder"))
        self.refused(404,"owner","crew/nobody/switch",revision=1,enabled=True)
        self.refused(422,"owner","crew",id="x",**{**body,"fallback":"claude"}); self.refused(422,"owner","crew",id="x",**{**body,"part":"experiment"}); self.refused(422,"owner","crew",id="x",**{**body,"provider":"other"})
    def test_an_unknown_agent_or_other_kind_of_work_is_refused(self):
        self.ok("phone","tasks",id="t",title="x"); self.refused(404,"robot","workers/claim",task_id="t",revision=1,adapter="claude",agent="nobody")
        self.add("builder"); self.refused(422,"robot","workers/claim",task_id="t",revision=1,adapter="isolated",agent="builder")
        self.assertIsNone(self.claim(),"Work that names no agent is as before")

    # CREW-2
    def test_changing_the_provider_keeps_the_agent_and_its_record(self):
        body = self.add("builder"); self.assertIsNone(self.claim("builder")); self.assertIn("runs on claude",self.claim("builder","codex"))
        self.ok("owner","crew/builder/change",revision=2,**{**body,"provider":"codex"})
        self.assertIn("runs on codex",self.claim("builder")); self.assertIsNone(self.claim("builder","codex"))
        a = self.see("builder"); self.assertEqual((a["jobs"],a["enabled"],a["runs_on"]),({"claude":1,"codex":1},True,"codex"))
        self.assertEqual([x["agent"] for x in self.get("phone","overview")["attempts"]],["builder","builder"])

    def test_the_owner_chooses_the_topic(self):
        """ORB-8: a name never decides, an older page does not take the topic away, and Recipes has a place without an app."""
        body = self.add("finance"); self.assertIsNone(self.see("finance")["topic"])
        self.ok("owner","crew/finance/change",revision=2,**body,topic="recipes"); self.assertEqual("recipes",self.see("finance")["topic"])
        self.ok("owner","crew/finance/change",revision=3,**body); self.assertEqual("recipes",self.see("finance")["topic"],"A change that names no topic")
        self.ok("owner","crew/finance/change",revision=4,**body,topic=None); self.assertIsNone(self.see("finance")["topic"])
        self.refused(422,"owner","crew/finance/change",revision=5,**body,topic="cooking")
        names = lambda who:[t["name"] for t in self.get(who,"crew/map")["topics"]]
        self.assertEqual(["Development","Finance","Job Search","Recipes","GigCheck","Burble","Income experiments"],names("owner")); self.assertEqual(["Development","Finance","Job Search","Recipes","GigCheck"],names("phone"))
        with patch.dict(os.environ,{"ATLAS_PRACTICE":"off"}):
            self.assertNotIn("GigCheck",names("owner")); self.ok("owner","crew/finance/change",revision=5,**body,topic="gigcheck"); self.assertIn("GigCheck",names("owner"))
    def test_who_can_free_a_waiting_agent(self):
        """ORB-9: what blocks an agent, who can change that, and when if it is known."""
        self.add("a"); see = lambda:(lambda a:(a["may_start"],a["who"],a["until_epoch"]))(self.see("a")); self.assertEqual((True,None,None),see())
        self.gauge(1); free,who,until = see(); self.assertEqual((False,"reading"),(free,who),"The reading is too old by the time it opens"); self.assertLessEqual(until,self.end); self.gauge(90); self.assertEqual((True,None,None),see())
        self.clock += 7200; self.assertEqual((False,"reading",None),see(),"The reading is old, and only the owner can type a new one")
        self.ok("robot","providers/claude/pause",reason="quota",detail="Used up",resets_at=self.end); self.assertEqual((False,"owner",self.end),see())
    def test_only_the_owner_can_free_shares(self):
        self.add("main",share_pct=100); self.add("trial",part="experiment"); self.gauge(100); a = self.see("trial"); self.assertEqual((False,"owner",None),(a["may_start"],a["who"],a["until_epoch"]),a["why"])
    def test_fallback_expires_then_primary_recovers(self):
        self.add("writer",fallback="codex")
        self.gauge(1)
        self.gauge(96,"codex")
        self.assertEqual(self.see("writer")["runs_on"],"codex")
        self.clock += 3601
        self.assertIsNone(self.see("writer")["runs_on"])
        self.assertIsNotNone(self.claim("writer","codex"))
        self.gauge(99)
        self.assertEqual(self.see("writer")["runs_on"],"claude")

    # CREW-3
    def test_it_shifts_when_the_first_choice_is_held(self):
        self.add("builder",fallback="codex"); self.add("loyal"); self.assertEqual(self.see("builder")["runs_on"],"claude")
        self.gauge(3); a = self.see("builder"); self.assertEqual(a["runs_on"],"codex"); self.assertIn("Shifted from claude: 3% of the week",a["why"])
        self.assertIn("runs on codex",self.claim("builder")); self.assertIsNone(self.claim("builder","codex")); self.assertIn("claude: 3%",self.claim("loyal"),"Without a fallback it waits")
        self.ok("robot","providers/codex/pause",reason="quota",detail="Used up"); a = self.see("builder")
        self.assertEqual((a["may_start"],a["runs_on"]),(False,None)); self.assertIn("claude: 3%",a["why"]); self.assertIn("codex: paused, Used up",a["why"])
        self.gauge(90); self.assertEqual(self.see("builder")["runs_on"],"claude","It comes back")
    def test_it_shifts_when_only_the_first_choice_would_run_out(self):
        self.add("builder",fallback="codex"); self.gauge(100); self.gauge(100,"codex"); self.assertIsNone(self.claim("builder")); self.clock += 2*DAY; self.gauge(60); self.gauge(95,"codex")
        a = self.see("builder"); self.assertEqual(a["runs_on"],"codex"); self.assertIn("forecast to run out",a["why"])
        self.assertIsNone(self.claim(None,"codex")); self.assertIsNone(self.claim()); self.clock += DAY; self.gauge(40); self.gauge(20,"codex"); self.assertEqual(self.see("builder")["runs_on"],"claude","Both would run out")
    def test_an_agent_waits_for_games_and_modes(self):
        self.add("builder"); why = lambda: (self.see("builder")["may_start"],self.see("builder")["why"]); mode = lambda n,m: self.ok("owner","modes",revision=n,mode=m)
        mode(1,"gaming"); self.assertEqual(why(),(False,"Heavy jobs wait while Gaming is on")); mode(2,"maintenance"); self.assertEqual(why(),(False,"Only maintenance starts now")); mode(3,"normal"); self.assertTrue(why()[0])
        self.ok("owner","presence",revision=1,enabled=True); self.assertEqual(why(),(False,"It is not known whether a game runs")); self.scoped("sensor","report"); self.ok("sensor","presence/report",seen="game",observed_at=self.iso(self.clock)); self.assertEqual(why(),(False,"A game is running"))
        self.ok("owner","presence",revision=2,enabled=False); self.assertTrue(why()[0])
    def test_naming_an_agent_gets_past_nothing(self):
        self.add("builder"); self.ok("owner","providers/claude/switch",revision=2,enabled=False); self.assertIn("switched off",self.claim("builder"))
        self.ok("owner","providers/claude/switch",revision=3,enabled=True); self.ok("owner","controls/heavy",revision=1,paused=True); self.assertIn("Heavy jobs",self.claim("builder"))

    def test_crew_status_obeys_global_controls(self):
        self.add("builder"); self.assertTrue(self.see("builder")["may_start"])
        self.ok("owner","controls/heavy",revision=1,paused=True)
        a = self.see("builder")
        self.assertEqual((a["may_start"],a["runs_on"]),(False,None))
        self.assertIn("Heavy jobs",a["why"])
        self.ok("owner","controls/heavy",revision=2,paused=False)
        self.assertTrue(self.see("builder")["may_start"])
        self.ok("owner","controls/stop")
        a = next(a for a in self.get("owner","overview")["crew"] if a["id"]=="builder")
        self.assertEqual((a["may_start"],a["runs_on"]),(False,None))
        self.assertIn("Work is stopped",a["why"])
        self.ok("owner","controls/resume",revision=2)
        self.assertTrue(self.see("builder")["may_start"])

    # CREW-4. A job counts as 5% until enough are measured.
    def test_small_share_cannot_take_another_staff_reservation(self):
        self.add("small",share_pct=1); self.add("large",share_pct=99); self.gauge(100)
        self.assertIn("remaining share and spare capacity",self.claim("small"))
        self.assertFalse(self.see("small")["may_start"])
        self.ok("owner","crew/large/switch",revision=2,enabled=False)
        self.assertIsNone(self.claim("small"),"Spare capacity now covers the full job")

    def test_last_job_cannot_exceed_remaining_share_without_spare(self):
        self.add("small",share_pct=6); self.add("large",share_pct=94); self.gauge(100)
        self.assertIsNone(self.claim("small"),"The first job fits its share")
        self.clock += 6*DAY; self.gauge(95)
        self.assertIn("remaining share and spare capacity",self.claim("small"))
        self.ok("owner","crew/large/change",revision=2,name="Large",duty="Does small jobs",part="staff",provider="claude",share_pct=90)
        self.assertIsNone(self.claim("small"),"Own 1% plus 4% spare covers exactly one job")

    def test_a_share_builds_up_evenly_and_then_only_spare_is_left(self):
        self.add("builder",share_pct=20); self.add("checker",share_pct=75); self.gauge(100)
        self.assertIsNone(self.claim("builder"),"The first job may start at once"); self.gauge(95)
        self.assertIn("share so far is used and no capacity is spare",self.claim("builder"),"15 of its own and 75 of the checker leave 5, just one job")
        self.clock += 2*DAY; self.gauge(95); self.assertIsNone(self.claim("builder"),"Two days build up 5.7%")
    def test_staff_past_their_share_use_what_is_spare(self):
        self.add("builder",share_pct=5); self.gauge(100); self.assertIsNone(self.claim("builder")); self.assertIsNone(self.claim("builder"))
        self.assertIsNone(self.see("builder")["fallback"])
    def test_one_share_counts_on_both_providers(self):
        self.add("builder",share_pct=20,fallback="codex"); self.add("other",share_pct=80); self.add("third",share_pct=95,provider="codex")
        self.clock += 7*DAY-3600; self.gauge(100); self.gauge(100,"codex")
        for _ in range(4): self.assertIsNone(self.claim("builder"))
        self.gauge(80); self.assertEqual(self.see("builder")["may_start"],False,"The same share is not given twice")
        for other in ("other","third"):
            a = self.see(other); self.ok("owner",f"crew/{other}/switch",revision=a["revision"],enabled=False)
        self.assertTrue(self.see("builder")["may_start"],"Spare capacity is still open to it")
    def test_a_reset_more_than_a_week_away_gives_no_share_yet(self):
        self.end += DAY; self.add("builder",share_pct=5); self.add("other",share_pct=95); self.gauge(100)
        self.assertIn("no capacity is spare",self.claim("builder"))
    def test_staff_without_a_share_are_told_so_plainly(self):
        self.add("builder",share_pct=0); self.add("other",share_pct=95); self.gauge(90); self.assertEqual(self.claim("builder"),"claude: no capacity is spare")
    def test_without_a_gauge_staff_have_no_pace(self):
        self.add("builder",share_pct=1)
        for _ in range(3): self.assertIsNone(self.claim("builder"))

    # CREW-5
    def test_an_experiment_gets_only_what_is_spare(self):
        self.add("builder",share_pct=50); self.add("idle",on=False,share_pct=40); self.add("contest",part="experiment")
        self.assertIn("spare capacity is unknown",self.claim("contest")); self.gauge(55); self.assertIn("no capacity is spare",self.claim("contest"))
        self.gauge(56); self.assertIsNone(self.claim("contest")); self.assertIsNotNone(self.claim("contest"),"One reading does not pay twice")
        self.gauge(55); self.assertIsNone(self.claim("builder"),"Main staff still work"); self.ok("owner","crew/builder/switch",revision=2,enabled=False); self.assertIsNone(self.claim("contest"),"Staff who are off need nothing")
    def test_room_is_kept_where_shifted_staff_work(self):
        self.add("builder",share_pct=50,fallback="codex"); self.add("contest",part="experiment",provider="codex"); self.gauge(60,"codex")
        self.assertIsNone(self.claim("contest","codex"),"Nobody on the main staff needs codex")
        self.ok("owner","providers/claude/switch",revision=2,enabled=False); self.gauge(55,"codex")
        self.assertEqual(self.see("builder")["runs_on"],"codex"); self.assertIn("no capacity is spare",self.claim("contest","codex")); self.assertIsNone(self.claim("builder","codex"))
    def test_an_old_reading_does_not_count_last_weeks_jobs_again(self):
        self.add("builder",share_pct=40,fallback="codex"); self.add("contest",part="experiment")
        for _ in range(7): self.assertIsNone(self.claim("builder"))
        self.ok("owner","crew/builder/change",revision=2,name="Builder",duty="x",part="staff",provider="codex",fallback="claude",share_pct=40)
        self.gauge(50); self.end += 8*DAY; self.clock += 7.5*DAY                  # claude's week ends here, codex is read fresh
        self.ok("owner","crew/contest/change",revision=2,name="Contest",duty="x",part="experiment",provider="codex"); self.gauge(45,"codex")
        self.assertIn("no capacity is spare",self.claim("contest","codex"),"The builder has used nothing this week")
        self.clock += 1; self.ok("owner","costs/reading",provider="claude",observed_at=self.iso(self.clock),allowance_left_pct=50)
        self.assertIn("no capacity is spare",self.claim("contest","codex"),"A reading without its reset time does not hide the reset")
    def test_an_experiment_goes_where_more_is_spare(self):
        self.add("contest",part="experiment",fallback="codex"); self.gauge(50); self.gauge(80,"codex"); a = self.see("contest"); self.assertEqual((a["runs_on"],a["why"]),("codex","More is spare here than on claude"))
        self.gauge(90); self.assertEqual(self.see("contest")["runs_on"],"claude")

    def test_the_list_has_an_end(self):
        for n in range(30): self.add(f"a{n}",on=False)
        self.assertIn("at most 30",self.refused(409,"owner","crew",id="more",name="x",duty="x",part="staff",provider="claude"))

if __name__=="__main__": unittest.main()
