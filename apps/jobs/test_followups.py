"""JOB-02 criterion JOB-2. Late and due-today follow-ups for a supplied date."""
import tempfile, unittest
from pathlib import Path
from jobsearch import Tracker
from report import followups

TODAY = "2026-12-28"

class FollowUps(unittest.TestCase):
    def setUp(self):
        self.t = Tracker(":memory:"); self.addCleanup(lambda: self.t.db.close())
        self.fill()
    def fill(self):
        self.keys = [self.t.add({"company":"Example","title":f"Analyst {n}"},"2026-12-01") for n in range(3)]
        for n,(key,day) in enumerate(zip(self.keys,("2026-12-27","2026-12-28","2026-12-29"))):
            self.t.event(key,f"f{n}","shortlisted","2026-12-20",next_action_at=day)
    def groups(self,asof=TODAY):
        found = followups(self.t,asof)
        self.assertEqual(found["overdue"]+found["due_today"],self.t.summary(asof)["followups_due"],"Both groups together are the combined list")
        return [[d["job_key"] for d in found[g]] for g in ("overdue","due_today")]
    def test_yesterday_today_and_tomorrow(self):
        late,today,later = self.keys
        self.assertEqual(self.groups(),[[late],[today]])
        self.assertEqual(self.groups("2026-12-26"),[[],[]])
        self.assertEqual(self.groups("2026-12-30"),[[late,today,later],[]])
    def test_moving_or_finishing_clears_the_late_one(self):
        self.t.event(self.keys[0],"move","shortlisted",TODAY,next_action_at="2026-12-30")
        self.assertEqual(self.groups(),[[],[self.keys[1]]])
        self.assertEqual(self.groups("2026-12-30"),[[self.keys[1],self.keys[2]],[self.keys[0]]])
        self.t.event(self.keys[0],"done","shortlisted",TODAY,next_action_at="done")
        self.assertEqual(self.groups("2026-12-31")[0],[self.keys[1],self.keys[2]])
    def test_the_last_recorded_date_counts_even_if_its_event_is_dated_earlier(self):
        self.t.event(self.keys[0],"late-entry","shortlisted","2026-12-02",next_action_at="2026-12-28")
        self.assertEqual(self.groups(),[[],[self.keys[1],self.keys[0]]])
    def test_a_stage_change_keeps_the_follow_up_and_a_closed_role_drops_it(self):
        self.t.event(self.keys[0],"apply","applied",TODAY,"v1")
        self.assertEqual(self.groups()[0],[self.keys[0]])
        for n,stage in enumerate(("closed","rejected")):
            self.t.event(self.keys[1-n],"end"+str(n),stage,TODAY)
        self.assertEqual(self.groups(),[[],[]])
    def test_dates_in_other_forms_are_refused(self):
        for bad in ("20261228","2026-W53-1","2026-02-30","","2026-12-28T00:00"," 2026-12-28",None):
            with self.subTest(bad):
                with self.assertRaises(ValueError): followups(self.t,bad)
                with self.assertRaises(ValueError): self.t.summary(bad)
                with self.assertRaises(ValueError): self.t.event(self.keys[0],"x","shortlisted",bad)
                if bad: # An event without a follow-up date is allowed.
                    with self.assertRaises(ValueError): self.t.event(self.keys[0],"y","shortlisted",TODAY,next_action_at=bad)
        self.assertEqual(self.t.db.execute("SELECT count(*) FROM events").fetchone()[0],3)
    def test_a_repeat_changes_nothing(self):
        before = self.groups()
        self.assertEqual(self.t.event(self.keys[0],"f0","shortlisted","2026-12-20",next_action_at="2026-12-27"),"duplicate")
        self.assertEqual(self.groups(),before)
    def test_the_answer_survives_a_restart(self):
        with tempfile.TemporaryDirectory() as d:
            self.t.db.close(); self.t = Tracker(Path(d)/"jobs.sqlite"); self.fill()
            before = self.groups(); self.t.db.close(); self.t = Tracker(Path(d)/"jobs.sqlite")
            self.assertEqual(self.groups(),before); self.assertEqual(before,[[self.keys[0]],[self.keys[1]]]); self.t.db.close()

if __name__=="__main__": unittest.main()
