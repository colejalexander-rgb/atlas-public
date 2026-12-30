import unittest, tempfile
from copy import deepcopy
from jobsearch import *
def fixture():
    fields=("vacancy","link","states","salary","hiring_rule","qualifications","role","employment","hours","commute","relocation_approval")
    return {"synthetic":True,"company":"Fictional Works","title":"Records Systems Analyst I","requisition_id":"P-1","family":"specialist","vacancy":"open","link":"working","apply_url":"https://example.invalid/job/P-1","work_mode":"remote","states":{"OH":"allowed","TX":"allowed"},"salary_min":64000,"salary_max":70000,"salary_basis":"annual_base","hiring_rule":"green","qualifications":"met","role":"technical_ic","employment":"full_time_w2","hours":"predictable_40","junior":True,"evidence":{f:{"url":"https://example.invalid/synthetic","observed_at":"2026-12-27","excerpt":"synthetic fixture only"} for f in fields}}
class Tests(unittest.TestCase):
    def test_ready(self): self.assertEqual(screen(fixture())["lane"],"ready")
    def test_start_state_excluded(self):
        j=fixture();j["states"]["OH"]="excluded";self.assertEqual(screen(j)["lane"],"excluded")
    def test_future_warning(self):
        j=fixture();j["states"]["TX"]="excluded";r=screen(j);self.assertEqual(r["lane"],"ready");self.assertIn("future state excluded; location locked",r["warnings"])
    def test_unknown_source(self):
        j=fixture();del j["evidence"]["states"];self.assertEqual(screen(j)["lane"],"review")
    def test_hiring_rule(self):
        j=fixture();j["hiring_rule"]="red";self.assertEqual(screen(j)["lane"],"excluded")
        j["hiring_rule"]="yellow";self.assertEqual(screen(j)["lane"],"review")
    def test_commute(self):
        j=fixture();j.update(work_mode="hybrid",office_site="Synthetic site",commute_minutes=48);self.assertEqual(screen(j)["lane"],"excluded")
        j["commute_minutes"]=12;self.assertEqual(screen(j)["lane"],"ready")
        del j["office_site"];self.assertEqual(screen(j)["lane"],"review")
    def test_salary(self):
        j=fixture();j.update(salary_min=40000,salary_max=42000);self.assertEqual(screen(j)["lane"],"excluded")
        j.update(salary_min=52000,salary_max=55000);self.assertEqual(screen(j)["lane"],"compromise")
    def test_link_qualification_scope(self):
        for k,v,lane in [("link","broken","review"),("qualifications","missing","excluded"),("role","sales","excluded")]:
            j=fixture();j[k]=v;self.assertEqual(screen(j)["lane"],lane)
    def test_tracker(self):
        t=Tracker(":memory:");j=fixture();key=t.add(j,"2026-12-27");j["location"]="remote";t.add(j,"2026-12-28")
        self.assertEqual(t.summary("2026-12-28")["tracked"],1)
        self.assertEqual(t.event(key,"x","applied","2026-12-28","v1","2027-01-04"),"recorded")
        self.assertEqual(t.event(key,"x","applied","2026-12-28","v1","2027-01-04"),"duplicate")
        with self.assertRaises(ValueError):t.event(key,"y","applied","2026-12-29","v2")
        self.assertEqual(len(t.summary("2027-01-04")["followups_due"]),1)
        t.event(key,"z","rejected","2027-01-04")
        self.assertEqual(t.summary("2027-01-04")["followups_due"],[])
        self.assertEqual(t.summary("2027-01-04")["applications_recorded"],1)

class FollowUp(unittest.TestCase):
    def setUp(self):
        import jobsearch
        self.t=jobsearch.Tracker(":memory:"); self.addCleanup(self.t.db.close)
        self.key=self.t.add({"company":"Example","title":"Analyst"},"2026-12-01")
        self.t.event(self.key,"a","applied","2026-12-01","v1","2026-12-08")
    def due(self,day="2026-12-31"):
        return [(x["stage"],x["next_action_at"]) for x in self.t.summary(day)["followups_due"]]
    def test_stage_change_keeps_a_due_follow_up(self):
        self.t.event(self.key,"b","recruiter_screen","2026-12-05")
        self.assertEqual(self.due(),[("recruiter_screen","2026-12-08")])
        self.assertEqual(self.due("2026-12-07"),[])
    def test_new_date_replaces_the_old_one(self):
        self.t.event(self.key,"b","recruiter_screen","2026-12-05",next_action_at="2026-12-20")
        self.assertEqual(self.due("2026-12-10"),[])
        self.assertEqual(self.due(),[("recruiter_screen","2026-12-20")])
    def test_follow_up_can_be_marked_done(self):
        self.t.event(self.key,"b","recruiter_screen","2026-12-05",next_action_at="done")
        self.assertEqual(self.due(),[])
        self.assertEqual(self.t.event(self.key,"b","recruiter_screen","2026-12-05",next_action_at="done"),"duplicate")
        with self.assertRaises(ValueError): self.t.event(self.key,"c","interview","2026-12-06",next_action_at="soon")
    def test_closed_job_has_no_follow_up(self):
        self.t.event(self.key,"b","rejected","2026-12-05")
        self.assertEqual(self.due(),[])

if __name__=="__main__": unittest.main()
