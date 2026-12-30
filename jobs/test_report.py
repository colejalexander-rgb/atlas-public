import unittest
from jobsearch import Tracker
from report import weekly, profiles

class Report(unittest.TestCase):
    def setUp(self):
        self.t = Tracker(":memory:"); self.addCleanup(self.t.db.close)
        self.keys = [self.t.add({"company":"Example","title":f"Analyst {n}"},"2026-12-01") for n in range(3)]
        for n,(key,day) in enumerate(zip(self.keys,("2026-12-07","2026-12-09","2026-12-15"))):
            self.t.event(key,f"a{n}","applied",day,"v1")
    def test_answer_before_application_is_ignored(self):
        self.t.event(self.keys[0],"early","interview","2026-12-06")
        self.assertEqual(weekly(self.t,"2026-12-31")[0]["answered"],0)
    def test_rate_by_week_applied(self):
        self.t.event(self.keys[0],"r","rejected","2026-12-20")
        self.assertEqual(weekly(self.t,"2026-12-31"),[
            dict(week_of="2026-12-07",applications=2,answered=1,rate_pct=50),
            dict(week_of="2026-12-14",applications=1,answered=0,rate_pct=0)])
    def test_later_events_are_not_counted_early_and_withdrawing_is_no_answer(self):
        self.t.event(self.keys[0],"r","interview","2026-12-20")
        self.t.event(self.keys[1],"w","withdrawn","2026-12-10")
        self.assertEqual([w["answered"] for w in weekly(self.t,"2026-12-19")],[0,0])
    def test_each_kind_of_answer_counts(self):
        for stage in ("recruiter_screen","interview","offer","rejected"):
            with self.subTest(stage):
                self.t.db.close(); self.setUp()
                self.t.event(self.keys[0],"r",stage,"2026-12-20")
                self.assertEqual([(w["answered"],w["applications"],w["rate_pct"]) for w in weekly(self.t,"2026-12-20")],[(1,2,50),(0,1,0)])
    def test_an_applied_job_cannot_go_back_before_applying(self):
        for stage in ("found","verified","shortlisted","ready_to_apply"):
            with self.assertRaisesRegex(ValueError,"cannot go back"): self.t.event(self.keys[0],"b-"+stage,stage,"2026-12-10")
        self.t.event(self.keys[0],"i","interview","2026-12-12")
        self.assertEqual(self.t.event(self.keys[0],"s","recruiter_screen","2026-12-13"),"recorded")
    def test_profiles(self):
        self.assertEqual(profiles({"title":"Records Systems Analyst","family":"specialist"}),["specialist","analyst"])
        self.assertEqual(profiles({"title":"Accountant","family":"finance"}),["finance"])
        self.assertEqual(profiles({"title":"Driver"}),[])

if __name__=="__main__": unittest.main()
