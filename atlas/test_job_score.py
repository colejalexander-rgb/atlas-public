"""JOB-30: how a score is made up, as the page gets it. The job boards are pretend and every record is made up."""
import json, os, unittest
from unittest.mock import patch
import httpx
import app
import test_job_rating as rated_by_atlas, test_job_search as shared
from api_case import ApiCase
from test_job_day import id, many
from test_job_search import nearby, one, own, rated

class Sum:
    def score(self,n,code=200): return self.get("owner","job-search/score/"+(n if isinstance(n,str) else id(n)),code)
    def adds_up(self,d): self.assertEqual(d["total"],round(sum(x["points"] for x in d["parts"]+d["cuts"]),1))

class Fetched(Sum,ApiCase):
    save,begin,stored,opened = (getattr(rated_by_atlas.Rating,n) for n in ("save","begin","stored","opened"))
    ready,ended,fetch = (getattr(rated_by_atlas.jobs.Fetching,n) for n in ("ready","ended","fetch"))
    def setUp(self):
        super().setUp(); jobs,sources,fetch = rated_by_atlas.jobs,rated_by_atlas.sources,rated_by_atlas.job_fetch
        self.sites = jobs.Sites(); self.sites.has["greenhouse"] = [dict(n=1,text=rated_by_atlas.PAY)]
        for p in (patch.object(sources,"time",jobs.Pace()),patch.object(sources,"TRANSPORT",httpx.MockTransport(self.sites)),patch.object(sources,"GAP",0),patch.object(sources,"SLOW_GAP",0),patch.dict(os.environ,{"ATLAS_JOB_FETCH":"on"})): p.start(); self.addCleanup(p.stop)
        fetch._running,fetch._thread = False,None; self.addCleanup(self.ended); self.get("owner","job-search")
    def test_the_sum_is_that_of_the_saved_score(self):
        """SCORE-1 to 3 and 5."""
        self.begin(); id_ = rated_by_atlas.FIRST; before = self.stored(); d = self.score(id_)
        self.assertEqual(("rules",before["rank"],before["rank"],None),(d["how"],d["score"],d["total"],d["problem"])); self.adds_up(d)
        self.assertEqual(["A realistic chance now","Skill fit","Pay","Growth","Hours and steadiness","Place"],[x["name"] for x in d["parts"]]); self.assertEqual(before,self.stored(),"Reading changes nothing")
        s = own(); s["rating"]["lenses"]["steady"].update(compensation=90); self.save(s); d = self.score(id_)
        self.assertNotEqual(d["total"],d["score"],"The saved score waits for a fetch"); self.assertEqual(before["rank"],d["score"]); self.adds_up(d)
        self.save(rated_by_atlas.with_settings(lambda s:s.pop("rating"))); d = self.score(id_); self.assertEqual(([],None),(d["parts"],d["total"])); self.assertIn("no rating part",d["problem"])

class Copied(Sum,ApiCase):
    begin,send,finish,about,decide = (getattr(shared.Kept,n) for n in ("begin","send","finish","about","decide"))
    def test_each_kind_of_rating(self):
        """SCORE-2 to 5."""
        self.send(dict(postings=many(1,2,3,4,5),ratings=[rated(1,rank=70,rule_components="{}",rule_verdict="maybe",eligible=1,yoe=9,family="plants",salary_lane="compromise",loc_weight=.9,loc_note="on-site"),
            rated(2,rank=80,components='{"skill_fit":75,"growth":"<b>","actionable":40}',ai_fit=75,ai_verdict="apply",ai_scored_at=shared.T3),rated(4,passed=0,rank=0),rated(5,rank=None)],
            locals=[nearby(3,score=33,hourly_max=18,commute_min=12)])); self.finish(); self.ok("owner","job-search/settings",revision=0,settings=json.dumps(own()))
        d = self.score(1); self.adds_up(d); self.assertEqual(("rules",70),(d["how"],d["score"])); self.assertEqual(3,len(d["cuts"]),"Years, pay and the skip")
        self.assertEqual(dict(how="ai",score=80,parts=[dict(name="Skill fit",score=75),dict(name="A realistic chance now",score=40)],total=None),{k:v for k,v in self.score(2).items() if k in ("how","score","parts","total")})
        d = self.score(3); self.adds_up(d); self.assertEqual(("local",33,["Pay","Drive","Hours","Steadiness","Quick start and pay"]),(d["how"],d["score"],[x["name"] for x in d["parts"]]))
        for n in (4,5,99): self.score(n,404)
    def test_only_the_owner(self):
        self.scoped("w","worker","read","task"); self.get("w","job-search/score/"+id(1),403)
if __name__=="__main__": unittest.main()
