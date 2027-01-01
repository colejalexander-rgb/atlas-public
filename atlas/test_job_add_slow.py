"""JOB-16: adding by link leaves a site alone that asked Atlas to slow down, and remembers when it asks. The sites are pretend ones and every record is made up."""
import unittest
import job_add, job_fetch
import test_job_add as added
import test_job_fetch as jobs

LINK = "https://boards.greenhouse.io/samplegardens/jobs/1"
WAIT = (429,b"",{"Retry-After":"7200"})
class LeftAlone(added.Adding):
    def test_after_a_fetch_was_asked_to_wait(self):
        self.ready(jobs.only("greenhouse")); self.sites.broken["greenhouse"] = WAIT; self.fetch(); self.sites.broken = {}; n = len(self.sites.asked)
        self.clock += 60; d = self.look(LINK); self.assertIsNone(d["job"]); self.assertIn("asked Atlas to wait",d["why"]); self.assertIn("by hand",d["why"]); self.assertEqual(n,len(self.sites.asked))
        self.clock += 7200; self.assertIsNone(self.look(LINK)["why"],"The wait is over"); self.assertEqual(n+1,len(self.sites.asked))
    def test_asked_to_wait_while_a_link_is_read(self):
        self.ready(jobs.only("greenhouse")); self.sites.broken["greenhouse"] = WAIT; self.assertIn("slow down",self.look(LINK)["why"]); self.sites.broken = {}; n = len(self.sites.asked)
        self.assertIn("asked Atlas to wait",self.look(LINK)["why"],"The next link"); self.assertEqual(n,len(self.sites.asked))
        last = self.fetch(60); self.assertEqual({"the site asked Atlas to slow down"},{r["why"] for r in last["sources"]},"The next fetch"); self.assertEqual(n,len(self.sites.asked))
    def test_a_running_fetch_does_not_forget_it(self):
        self.ready(jobs.only("greenhouse"))
        with job_add.store(False) as c: before = job_fetch.state(c)      # what a run holds that began before the link was read
        before["later"] = {"jobicy.com":self.clock+100}
        self.sites.broken["greenhouse"] = WAIT; self.look(LINK); n = len(self.sites.asked)
        with job_add.store() as c: job_fetch.remember(c,before)
        self.assertIn("asked Atlas to wait",self.look(LINK)["why"]); self.assertEqual(n,len(self.sites.asked))

if __name__=="__main__": unittest.main()
