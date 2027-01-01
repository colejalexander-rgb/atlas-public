"""JOB-13: the owner's limits, what they change in the settings, and what the picks leave out by them. Every record is made up."""
import json, unittest
import app, job_limits
import test_job_search as shared
from adapters.jobsearch import posting
from api_case import ApiCase
from test_job_day import TODAY, fit, id, many
from test_job_search import nearby, own

class Limits(ApiCase):
    begin,send,finish,about,decide = (getattr(shared.Kept,n) for n in ("begin","send","finish","about","decide"))
    def hold(self,**records): self.send(records); self.finish()
    def setUp(self): super().setUp(); self.ok("owner","job-search/settings",revision=0,settings=json.dumps(own()))
    def now(self): return self.get("owner","job-search/limits")
    def saved(self): return json.loads(self.sql("SELECT data FROM job_settings")[0][0])
    def with_(self,**change): return json.dumps({**self.now()["limits"],**change})
    def save(self,**change): return self.ok("owner","job-search/limits",revision=self.now()["revision"],limits=self.with_(**change))
    def no(self,words,**change): self.assertIn(words,self.refused(422,"owner","job-search/limits",revision=self.now()["revision"],limits=self.with_(**change)))
    def day(self): return self.get("owner",TODAY)
    def test_what_is_shown(self):
        """LIM-1. The numbers and words of the example, with the other pay the owner hopes for."""
        d = self.now(); self.assertEqual((1,None,1),(d["revision"],d["problem"],d["patterns"]),"sr with a point is a pattern")
        self.assertEqual(dict(pay_floor=50000,pay_target=61000,commute_ideal=10,commute_acceptable=25,commute_max=40,years_stretch=1,years_max=3,experience=2,
            leave_out=["senior","staff","head","manager","night","driver"],look_for=own()["titles"]["families"]),d["limits"])
        self.assertNotIn("Petalworks",json.dumps(d))
    def test_only_the_limits_change(self):
        """LIM-2. Saving what is shown changes nothing. A change leaves the rest as it was, in its order."""
        self.save(); self.assertEqual(json.dumps(own()),json.dumps(self.saved()))
        self.save(pay_floor=55000,commute_max=45,years_max=4,experience=3,leave_out=["senior","staff","manager","Head","driver","part-time","  shift   lead "],look_for={**own()["titles"]["families"],"shop":["shop staff","cashier","Cashier"]})
        want = own(); want["pay"]["floor"] = 55000; want["commute"]["max"] = 45; want["years"]["max"] = 4; want["rating"]["experience_years"] = 3
        t = want["titles"]; t["exclude"] = [p for p in t["exclude"] if "night" not in p]+[r"\bpart-time\b",r"\bshift lead\b"]; t["exclude_unless_in_lane"] = []; t["families"]["shop"] = ["shop staff","cashier"]
        self.assertEqual(json.dumps(want),json.dumps(self.saved())); self.assertEqual(3,self.now()["revision"]); self.assertIn("part-time",self.now()["limits"]["leave_out"])
    def test_taken_back(self):
        """LIM-7. Patterns, their order and the exceptions come back too, to the letter."""
        before = self.now(); self.save(pay_floor=1,leave_out=["senior","zoo"]); self.assertEqual([],self.saved()["titles"]["exclude_unless_in_lane"])
        self.save(**before["limits"],title_rules=before["title_rules"]); self.assertEqual(json.dumps(own()),json.dumps(self.saved()))
        self.no("matches any title",title_rules=dict(exclude=[".*"],exclude_unless_in_lane=[])); self.no("is not in titles.exclude",title_rules=dict(exclude=[],exclude_unless_in_lane=["x"]))
    def test_long_titles_stay(self):
        s = own(); s["titles"]["families"]["shop"].append("till "*30+"staff"); self.ok("owner","job-search/settings",revision=1,settings=json.dumps(s)); self.save(pay_floor=1); self.assertEqual(s["titles"],self.saved()["titles"])
    def test_words_and_patterns(self):
        for pattern,word in ((r"\bhead\b","head"),(r"\bpart\-time\b","part-time"),(r"\bshift\ lead\b","shift lead"),(r"\bsr\.?\b",None),(r"\bcook|chef\b",None),(r"\bhead",None),(r"\ba.b\b",None),(r"\bniño\b","niño")): self.assertEqual(word,job_limits.word_of(pattern),pattern)
    def test_without_a_rating_part(self):
        s = own(); del s["rating"]; self.ok("owner","job-search/settings",revision=1,settings=json.dumps(s)); self.assertIsNone(self.now()["limits"]["experience"])
        self.save(pay_floor=1); self.assertNotIn("rating",self.saved()); self.assertIn("need the rating",self.refused(422,"owner","job-search/limits",revision=3,limits=self.with_(experience=3)))
    def test_the_picks_follow(self):
        """LIM-3, by hand. Lowest pay 50,000, most years 3, furthest drive 40 minutes."""
        jobs = many(*range(1,13),salary_min=None)+many(13,14,15,title="Night Manager",salary_min=None)
        jobs[13]["title"],jobs[14]["title"] = "Senior seed packer","Senior seed packer"
        self.hold(postings=jobs,ratings=[fit(1,90,sal_max=49999),fit(2,89,sal_max=50000),fit(3,88,sal_max=None),fit(4,87,sal_max=24),fit(5,86,yoe=4),fit(6,85,yoe=3),fit(7,84,commute_min=41),
            fit(8,83,commute_min=40),fit(9,82,commute_min=90,work_mode="remote"),fit(13,81),fit(14,80,yoe=2),fit(15,79)],locals=[nearby(10,score=70,commute_min=41,hourly_min=None,hourly_max=None),nearby(11,score=69,commute_min=5,hourly_min=24,hourly_max=None)])
        d = self.day(); self.assertEqual(dict(limit_pay=3,limit_years=1,limit_drive=2,limit_title=2),d["left_out"]); self.assertEqual((6,14),(d["waiting"],d["way"]["worth"]))
        self.assertEqual({2,3,6,8,9,14},{int(p["id"],16) for p in d["picks"]}); self.assertEqual(15,self.ok("owner","job-search/find")["found"],"They stay in the list")
        e = self.now()["effect"]; self.assertEqual(dict(stay=6,left=d["left_out"],answers=0),e)
        self.assertEqual(dict(stay=10,left=dict(limit_drive=2,limit_title=2),answers=0),self.ok("owner","job-search/limits/try",limits=self.with_(pay_floor=0,years_max=4)),"Three of pay and one of years are back")
        self.assertEqual(1,self.now()["revision"],"Trying saves nothing"); self.save(commute_max=41); self.assertNotIn("limit_drive",self.day()["left_out"])
        self.decide(2,status="passed",reasons=["pay"]); self.assertEqual(3,self.day()["left_out"]["limit_pay"],"A limit is named before an answer"); e = self.now()["effect"]; self.assertEqual((13,0),(e["stay"]+sum(e["left"].values())+e["answers"],e["answers"]),"One is decided")
        self.save(pay_floor=0); self.assertEqual(3,self.now()["effect"]["answers"],"1, 4 and 11 pay no more than what was refused")
    def test_senior_and_adjacent(self):
        """LIM-3. As at a fetch, senior is let through only in the owner's own kinds of work."""
        self.hold(postings=many(1,2,title="Senior helper",salary_min=None),ratings=[fit(1,90,yoe=2,family="adjacent"),fit(2,89,yoe=2,family="shop")]); self.assertEqual([2],[int(p["id"],16) for p in self.day()["picks"]])
    def test_refused(self):
        """LIM-6."""
        before = self.saved()
        self.no("above the pay you hope for",pay_floor=61001); self.no("must get longer",commute_ideal=26); self.no("above the most years",years_stretch=4); self.no("needs at least one title",look_for={**own()["titles"]["families"],"shop":[]})
        self.no("not the ones",look_for=dict(shop=["till"])); self.no("letters, numbers",leave_out=["c.*"]); self.no("Pay floor",pay_floor=-1); self.no("Pay floor",pay_floor="50000"); self.no("Other",other=1); self.no("without a letter",look_for={**own()["titles"]["families"],"shop":["--"]})
        self.assertIn("changed elsewhere",self.refused(409,"owner","job-search/limits",revision=0,limits=self.with_())); self.assertEqual(before,self.saved())
        self.refused(422,"owner","job-search/limits/try",limits="{"); self.sql("DELETE FROM job_settings"); d = self.now(); self.assertEqual((0,None),(d["revision"],d["limits"])); self.assertIn("missing",d["problem"])
        self.refused(409,"owner","job-search/limits",revision=0,limits="{}"); self.refused(409,"owner","job-search/limits/try",limits="{}")
    def test_private(self):
        """LIM-7 and LIM-8. One press counts once, and the log holds no limit."""
        body = dict(revision=1,limits=self.with_(pay_floor=54321,leave_out=["zookeeper"])); a,b = (self.post("owner","job-search/limits",rid="same",**body).json() for _ in range(2)); self.assertEqual((a,2),(b,self.now()["revision"]))
        kept = json.dumps(self.sql("SELECT * FROM request_log"))+json.dumps(self.sql("SELECT * FROM events")); self.assertNotIn("54321",kept); self.assertNotIn("zookeeper",kept)
        self.assertEqual({"/v1/job-search/limits","/v1/job-search/limits/try"},{r.path for r in job_limits.router.routes},"Try a new route here too")
        for who,scopes in dict(helper=("read","task","memory","home","report"),maker=("worker",)).items():
            self.scoped(who,*scopes); self.get(who,"job-search/limits",403); self.refused(403,who,"job-search/limits",revision=2,limits="{}"); self.refused(403,who,"job-search/limits/try",limits="{}")
        self.assertEqual(401,self.http.get("/v1/job-search/limits").status_code)

if __name__=="__main__": unittest.main()
