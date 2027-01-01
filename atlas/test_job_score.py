"""JOB-30: how a score is made up, as the page gets it. The job boards are pretend and every record is made up."""
import json, os, unittest
from unittest.mock import patch
import httpx
import app, job_fetch, job_industry
import test_job_day
import test_job_rating as rated_by_atlas, test_job_search as shared
from api_case import ApiCase
from test_job_day import id, many
from test_job_search import nearby, one, own, rated

class Guess(unittest.TestCase):
    def test_from_the_name_and_else_from_clear_words(self):
        """SCORE-8."""
        g = job_industry.guess
        for name,want in (("Sample Health Insurance","Insurance"),("University Hospital of Sample","Health care"),("City of Sampleville","Government"),("Sampleville School District","Education"),
            ("Demo Credit Union","Banking and lending"),("Sample Food Bank","Nonprofit"),("Demo Freight","Transport and logistics"),("Sample Builders","Construction and property"),("Demo Foundry","Manufacturing"),("Sample Stores","Retail")):
            self.assertEqual(want,g(name,""),name)
        for text,want in (("Our patients come first. Work beside the nurses.","Health care"),("We're a family-owned trucking company.","Transport and logistics"),
            ("We offer medical and dental insurance, paid bank holidays and student loan help.","Unknown"),("Help users with our software.","Unknown"),
            ("Donors fund us. We are a 501(c)(3) here.","Nonprofit"),
            ("Patient care and our patients. Policyholders and underwriting.","Unknown"),("","Unknown")):
            self.assertEqual(want,g("Acme",text),text)

class Sum:
    def score(self,n,code=200): return self.get("owner","job-search/score/"+(n if isinstance(n,str) else id(n)),code)
    def adds_up(self,d): self.assertEqual(d["total"],round(sum(x["points"] for x in d["parts"]+d["cuts"]),2))

class Fetched(Sum,ApiCase):
    save,begin,stored,opened = (getattr(rated_by_atlas.Rating,n) for n in ("save","begin","stored","opened"))
    ready,ended,fetch = (getattr(rated_by_atlas.jobs.Fetching,n) for n in ("ready","ended","fetch"))
    def setUp(self):
        super().setUp(); jobs,sources,fetch = rated_by_atlas.jobs,rated_by_atlas.sources,rated_by_atlas.job_fetch
        self.sites = jobs.Sites(); self.sites.has["greenhouse"] = [dict(n=1,text=rated_by_atlas.PAY)]
        for p in (patch.object(sources,"time",jobs.Pace()),patch.object(sources,"TRANSPORT",httpx.MockTransport(self.sites)),patch.object(sources,"GAP",0),patch.object(sources,"SLOW_GAP",0),patch.dict(os.environ,{"ATLAS_JOB_FETCH":"on"})): p.start(); self.addCleanup(p.stop)
        fetch._running,fetch._thread = False,None; self.addCleanup(self.ended); self.get("owner","job-search")
    def test_a_rating_that_breaks_does_not_stop_the_fetch(self):
        """SCORE-3."""
        self.begin(); asked = []; self.clock += job_fetch.ONCE
        with patch.object(job_fetch,"catch_up",side_effect=RuntimeError),patch.object(job_fetch,"start",lambda:asked.append(1)): job_fetch.tick()
        self.assertEqual([1],asked)
    def test_the_sum_is_that_of_the_saved_score(self):
        """SCORE-1 to 3 and 5."""
        self.begin(); id_ = rated_by_atlas.FIRST; before = self.stored(); d = self.score(id_)
        self.assertEqual(("rules",before["rank"],before["rank"],None),(d["how"],d["score"],d["total"],d["problem"])); self.adds_up(d)
        self.assertEqual(["What they ask for","Similar work and skills"],[x["name"] for x in d["parts"]]); self.assertEqual(["Pay","Growth","Hours and steadiness","Place"],[x["name"] for x in d["facts"]]); self.assertEqual(before,self.stored(),"Reading changes nothing")
        s = own(); s["rating"]["verdict"]["skip_below"] = 99; self.save(s); d = self.score(id_)
        self.assertNotEqual(d["total"],d["score"],"The saved score waits for a fetch"); self.assertEqual(before["rank"],d["score"]); self.adds_up(d)
        self.save(rated_by_atlas.with_settings(lambda s:s.pop("rating"))); d = self.score(id_); self.assertEqual(([],None),(d["parts"],d["total"])); self.assertIn("no rating part",d["problem"])

class Copied(Sum,ApiCase):
    begin,send,finish,about,decide = (getattr(shared.Kept,n) for n in ("begin","send","finish","about","decide"))
    def test_each_kind_of_rating(self):
        """SCORE-3 to 5. An old score shows what was saved. Then Atlas rates it by the same rules, where its text is saved."""
        self.send(dict(postings=many(1,3,4,5)+many(2,description=None),ratings=[rated(1,rank=70,rule_components="{}",rule_verdict="maybe",eligible=1,yoe=9,family="plants",salary_lane="compromise",loc_weight=.9,loc_note="on-site"),
            rated(2,rank=80,components='{"skill_fit":75,"growth":"<b>","actionable":40}',ai_fit=75,ai_verdict="apply",ai_scored_at=shared.T3),rated(4,passed=0,rank=0),rated(5,rank=None)],
            locals=[nearby(3,score=33,hourly_max=18,commute_min=12)])); self.finish(); self.ok("owner","job-search/settings",revision=0,settings=json.dumps(own()))
        d = self.score(1); self.assertEqual(("old",70,[]),(d["how"],d["score"],d["parts"]))
        job_fetch.tick(); d = self.score(1); self.adds_up(d); self.assertEqual(("rules",d["total"]),(d["how"],d["score"])); self.assertEqual(2,len(d["cuts"]),"Years and the skip, and no pay")
        self.assertEqual(dict(how="old",score=80,parts=[dict(name="Similar work and skills",score=75),dict(name="What they ask for",score=40)],total=None),{k:v for k,v in self.score(2).items() if k in ("how","score","parts","total")})
        self.sql("UPDATE job_ratings SET rank=1 WHERE id=?",id(1)); job_fetch.tick(); self.assertEqual(1,self.score(1)["score"],"Rated once, and not again")
        with patch.object(job_fetch.scoring,"SCALE",job_fetch.scoring.SCALE+1): job_fetch.tick()      # a later change of what a score means
        self.assertEqual(self.score(1)["total"],self.score(1)["score"])
        d = self.score(3); self.adds_up(d); self.assertEqual(("local",33,["Pay","Drive","Hours","Steadiness","Quick start and pay"]),(d["how"],d["score"],[x["name"] for x in d["parts"]]))
        for n in (4,5,99): self.score(n,404)
    def test_sort_and_type_of_role(self):
        """SCORE-5."""
        self.send(dict(postings=many(1,2,3,salary_min=None)+[one(4,company="Garden 4",salary_min=None,first_seen=shared.T2)],
            ratings=[rated(n,rank=90-n,rule_components="{}",rule_verdict=v,family=f,sal_max=pay,commute_min=drive,work_mode=mode) for n,v,f,pay,drive,mode in
                ((1,"maybe","plants",50000,30,"on-site"),(2,"apply","shop",70000,None,"on-site"),(3,"maybe","plants",60000,None,"remote"),(4,"skip","adjacent",80000,5,"on-site"))])); self.finish()
        self.ok("owner","job-search/settings",revision=0,settings=json.dumps(own()))
        found = lambda **more:[int(p["id"],16) for p in self.ok("owner","job-search/find",**more)["rows"]]
        self.assertEqual([1,2,3,4],found(order="best"),"The long shot stands last"); self.assertEqual([4,2,3,1],found(order="pay")); self.assertEqual([3,4,1,2],found(order="drive")); self.assertEqual(4,found(order="newest")[0])
        roles = self.ok("owner","job-search/find")["roles"]; self.assertEqual(["plants","shop","grounds"],roles[:3]); self.assertEqual("Other",roles[-1])
        self.assertEqual([1,3],found(role=1)); self.assertEqual([4],found(role=len(roles)))
        day = lambda more="":self.get("owner",test_job_day.TODAY+more)
        d = day(); self.assertEqual((roles,3),(d["roles"],d["waiting"])); self.assertEqual([1,2,3],[int(p["id"],16) for p in d["picks"]])
        d = day("&role=1&sort=pay"); self.assertEqual([3,1],[int(p["id"],16) for p in d["picks"]]); self.assertEqual((2,3),(d["waiting"],d["way"]["worth"]))
        self.assertEqual(["remote",None],[d["picks"][0]["mode"],d["picks"][0]["drive"]])
    def test_equal_scores_newest_first(self):
        """SCORE-7."""
        self.send(dict(postings=many(1,3)+[one(2,first_seen=shared.T3)],ratings=[rated(n,rank=70,rule_components="{}",rule_verdict="maybe") for n in (1,2,3)])); self.finish()
        self.ok("owner","job-search/settings",revision=0,settings=json.dumps(own()))
        first = [int(p["id"],16) for p in self.ok("owner","job-search/find")["rows"]]; self.assertEqual(2,first[0]); self.assertEqual(first,[int(p["id"],16) for p in self.get("owner",test_job_day.TODAY)["picks"]])
    def test_filter_by_industry(self):
        """SCORE-8."""
        bank = "We are a small regional credit union. Keep the office computers working."
        names = {1:"Sample General Hospital",2:"Sample Gardens",3:"Sample Software",4:"Acme"}
        self.send(dict(postings=[one(1,company=names[1]),one(2,company=names[2],description=bank),one(3,company=names[3],description=bank),one(4,company=names[4])],
            ratings=[rated(n,rank=90-n,rule_components="{}",rule_verdict="maybe") for n in names])); self.finish()
        self.ok("owner","job-search/settings",revision=0,settings=json.dumps(own()))
        number = lambda name:job_industry.CHOICES.index(name)+1
        found = lambda **more:[int(p["id"],16) for p in self.ok("owner","job-search/find",**more)["rows"]]
        for name,want in (("Health care",[1]),("Banking and lending",[2]),("Software and IT",[3]),("Unknown",[4]),("Retail",[])):
            self.assertEqual(want,found(industry=number(name)),name); self.assertEqual(want,[int(p["id"],16) for p in self.get("owner",test_job_day.TODAY+f"&industry={number(name)}")["picks"]],name)
        d = self.ok("owner","job-search/find"); self.assertEqual(list(job_industry.CHOICES),d["industries"]); self.assertEqual(["Health care","Banking and lending","Software and IT","Unknown"],[p["industry"] for p in d["rows"]])
        self.assertEqual("Health care",self.get("owner","job-search/postings/"+id(1))["shown"]["industry"])
        self.get("owner",test_job_day.TODAY+"&industry=99",422)
    def test_a_copy_that_changes_the_words_is_rated_again(self):
        """SCORE-3."""
        first = [rated(1,rank=70,rule_components="{}",rule_verdict="maybe",eligible=1,yoe=1,family="plants")]
        self.send(dict(postings=many(1),ratings=first)); self.finish(); self.ok("owner","job-search/settings",revision=0,settings=json.dumps(own())); job_fetch.tick()
        before = self.score(1)["score"]
        self.clock += 60; self.send(dict(postings=[one(1,description="Water the seedlings. Minimum of 12 years of experience.")],ratings=first),name="b"); self.finish(name="b",update=True); job_fetch.tick()
        d = self.score(1); self.assertEqual(("rules",d["total"]),(d["how"],d["score"])); self.assertNotEqual(before,d["score"]); self.assertIn("12+ years",json.dumps(d["parts"]))
    def test_marked_rated_only_once_it_ran(self):
        """SCORE-3."""
        self.send(dict(postings=many(1),ratings=[rated(1,rank=70,rule_components="{}",rule_verdict="maybe",eligible=1)])); self.finish()
        without = own(); del without["rating"]
        self.ok("owner","job-search/settings",revision=0,settings=json.dumps(without)); job_fetch.tick()
        self.ok("owner","job-search/settings",revision=1,settings=json.dumps(own())); job_fetch.tick(); self.assertEqual("rules",self.score(1)["how"])
    def test_older_ai_notes_without_pay(self):
        """SCORE-9."""
        self.send(dict(postings=many(1),ratings=[rated(1,rank=70,rule_components="{}",rule_verdict="maybe",eligible=1,gaps='["No beekeeping","Pay is under $40,000"]',why_not='["Weekend work","Salary not stated"]')])); self.finish()
        self.ok("owner","job-search/settings",revision=0,settings=json.dumps(own())); job_fetch.tick()
        self.assertEqual(["No beekeeping","Weekend work"],self.get("owner","job-search/postings/"+id(1))["shown"]["noted"])
    def test_one_order_by_best_chance(self):
        """SCORE-2: long shots after the rest, local jobs after those, no score last, the same on Today."""
        self.send(dict(postings=many(1,2,3,4,5),ratings=[rated(1,rank=90,rule_components="{}",rule_verdict="skip"),rated(2,rank=40,rule_components="{}",rule_verdict="maybe"),rated(4,rank=50,rule_components="{}",rule_verdict="apply"),rated(5,rank=None)],
            locals=[nearby(3,score=99)])); self.finish(); self.ok("owner","job-search/settings",revision=0,settings=json.dumps(own()))
        self.assertEqual([4,2,1,3,5],[int(p["id"],16) for p in self.ok("owner","job-search/find",weak=True)["rows"]])
        d = self.get("owner",test_job_day.TODAY+"&role=1"); self.assertEqual(3,d["unfiltered"])
        self.assertEqual([4,2,3],[int(p["id"],16) for p in self.get("owner",test_job_day.TODAY)["picks"]])
    def test_only_the_owner(self):
        self.scoped("w","worker","read","task"); self.get("w","job-search/score/"+id(1),403)
if __name__=="__main__": unittest.main()
