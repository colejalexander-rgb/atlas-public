"""JOB-09: what Atlas fetched is rated by the older app's rules without AI. Every employer, posting and word is made up."""
import json, os, unittest
from datetime import datetime, timezone
from unittest.mock import patch
import httpx
from api_case import ApiCase
import job_fetch, job_list, job_sources as sources
from adapters.jobsearch import rating as scoring
import test_job_fetch as jobs, test_job_search as kept

FIRST = jobs.ident("greenhouse",1)
PAY = "Pay $55,000 a year. "+jobs.PACK
def with_settings(change=lambda s:None):
    s = kept.own(); change(s); return s

class Rating(ApiCase):
    ready,ended,fetch = jobs.Fetching.ready,jobs.Fetching.ended,jobs.Fetching.fetch
    a_copy,bring,old,said,shut = jobs.Fetching.a_copy,jobs.Fetching.bring,jobs.Fetching.old,jobs.Fetching.said,jobs.Fetching.shut
    def setUp(self):
        super().setUp()
        self.sites = jobs.Sites(); self.sites.has["greenhouse"] = [dict(n=1,text=PAY)]
        for p in (patch.object(sources,"time",jobs.Pace()),patch.object(sources,"TRANSPORT",httpx.MockTransport(self.sites)),patch.object(sources,"GAP",0),patch.object(sources,"SLOW_GAP",0),patch.dict(os.environ,{"ATLAS_JOB_FETCH":"on"})):
            p.start(); self.addCleanup(p.stop)
        job_fetch._running,job_fetch._thread = False,None
        self.addCleanup(self.ended); self.get("owner","job-search")
    def save(self,settings,code=200):
        r = self.post("owner","job-search/settings",revision=self.get("owner","job-search/settings")["revision"],settings=json.dumps(settings))
        self.assertEqual(code,r.status_code,r.text); return r.json()
    def begin(self,settings=None,*sites):
        self.ready(jobs.only(*sites or ("greenhouse",)))
        if settings: self.save(settings)
        return self.fetch()
    def listed(self,id=FIRST): return next(r for r in self.ok("owner","job-search/find")["rows"] if r["id"]==id)
    def opened(self,id=FIRST): return self.get("owner","job-search/postings/"+id)
    def stored(self,id=FIRST): return self.opened(id)["rating"]
    def unrated(self): return self.get("owner","job-search/fetch")["unrated"]
    def passes(self,detail,id=FIRST):
        day = datetime.fromtimestamp(self.clock,timezone.utc).date().isoformat()
        self.ok("owner","job-search/decide",posting=id,version=self.opened(id)["change"]["version"],change=json.dumps(dict(status="passed",reasons=["experience"],detail=detail,day=day)))

    def test_rated_by_the_end_of_the_run(self):
        """RATE-3. Each posting says that Atlas rated it, and the best come first."""
        self.sites.has["greenhouse"] = [dict(n=1,text=PAY),dict(n=2,title="Night Seed Packer",text="Pay $40,000 a year. Minimum of 3 years of experience.")]
        self.begin(with_settings(lambda s:s["pay"].update(floor=30000)))
        rows = self.ok("owner","job-search/find",order="best")["rows"]
        self.assertEqual(["atlas","atlas"],[r["by"] for r in rows]); self.assertGreater(rows[0]["rank"],rows[1]["rank"]); self.assertEqual(FIRST,rows[0]["id"])
        d = self.opened(); self.assertFalse(d["fetched"]); self.assertIn("rule_components",d["rating"])
        self.assertEqual((d["rating"]["rank"],d["rating"]["rule_verdict"]),(d["shown"]["rank"],d["shown"]["verdict"]))
        self.assertTrue(d["shown"]["why"] or d["shown"]["why_not"]); self.assertIsNotNone(d["rating"]["kw_score"]); self.assertNotIn(job_list.UNCOMPARED,d["shown"]["flags"])
        self.assertIsNone(self.unrated())
    def test_without_the_part_nothing_is_rated_and_fetching_goes_on(self):
        """RATE-2, and those fetched before get a rating in the next run."""
        self.assertEqual(1,self.begin(with_settings(lambda s:s.pop("rating")))["added"])
        self.assertEqual((None,None),(self.listed()["by"],self.listed()["rank"])); self.assertTrue(self.opened()["fetched"]); self.assertIn("no rating part",self.unrated())
        self.save(kept.own()); self.assertIsNone(self.unrated()); self.assertIsNone(self.listed()["rank"],"Only a run rates")
        self.assertEqual(0,self.fetch()["added"]); self.assertEqual("atlas",self.listed()["by"])
    def test_a_saved_part_that_no_longer_fits(self):
        """RATE-2."""
        self.begin(with_settings(lambda s:s.pop("rating")))
        broken = with_settings(lambda s:s["rating"].update(fallback_family="orchids"))
        self.sql("UPDATE job_settings SET data=?,revision=revision+1",json.dumps(broken))
        self.sites.has["greenhouse"].append(dict(n=2,title="Bulb Packer"))
        last = self.fetch(); self.assertEqual((1,True),(last["added"],last["sources"][0]["ok"]))
        self.assertIn("no longer fits",self.unrated()); self.assertEqual([None,None],[r["rank"] for r in self.ok("owner","job-search/find")["rows"]])
    def test_a_part_that_does_not_fit_is_not_saved(self):
        self.save(kept.own())
        for change in (lambda s:s["rating"].update(fallback_family="orchids"),lambda s:s["rating"].pop("lens"),lambda s:s.update(rating=[])):
            self.assertIn("The settings were not saved",self.save(with_settings(change),422)["detail"])
        self.assertEqual(1,self.get("owner","job-search/settings")["revision"])
        self.save(with_settings(lambda s:s.pop("rating")))
    def test_rated_again_after_the_settings_change(self):
        """RATE-3. Pay, place and the rest are judged by today's settings, and what was kept stays kept."""
        self.begin(); before = self.stored()
        self.assertEqual("compromise",before["salary_lane"]); self.assertEqual(55,json.loads(before["rule_components"])["compensation"])
        self.fetch(); self.assertEqual(before["scored_at"],self.stored()["scored_at"],"Nothing changed")
        self.save(with_settings(lambda s:s["pay"].update(target=52000))); self.fetch(); after = self.stored()
        self.assertEqual(78,json.loads(after["rule_components"])["compensation"]); self.assertGreater(after["scored_at"],before["scored_at"])
        self.assertEqual({k:before[k] for k in ("passed","eligible","salary_lane","loc_weight","family","reasons")},{k:after[k] for k in ("passed","eligible","salary_lane","loc_weight","family","reasons")})
        self.save(with_settings(lambda s:s["pay"].update(floor=90000,target=99000))); self.fetch()
        self.assertEqual(15,json.loads(self.stored()["rule_components"])["compensation"]); self.assertEqual(1,self.stored()["passed"])
    def test_rated_again_after_an_answer_about_experience(self):
        """RATE-3."""
        self.sites.has["greenhouse"] = [dict(n=1,text=PAY),dict(n=2,title="Bulb Packer",text=PAY)]
        self.begin(); other = jobs.ident("greenhouse",2); self.assertNotEqual("skip",self.listed(other)["verdict"])
        self.passes("nursery"); self.assertNotEqual("skip",self.listed(other)["verdict"]); self.fetch()
        p = self.listed(other); self.assertEqual("skip",p["verdict"]); self.assertIn("asks for nursery (you passed on Seed Packer for this)",p["why_not"])
    def test_without_word_counts_the_posting_says_so(self):
        """RATE-6."""
        self.begin(with_settings(lambda s:s["rating"].pop("resumes")))
        d = self.opened(); self.assertEqual((None,None),(d["rating"]["kw_score"],d["rating"]["kw_missing"])); self.assertEqual("atlas",d["shown"]["by"])
        self.assertIn(job_list.UNCOMPARED,d["shown"]["flags"])
    def test_the_copy_wins(self):
        """RATE-4. The older app's rating takes Atlas's place. Atlas then rates it by the same rules (JOB-30), and a copy that says nothing new leaves that."""
        self.begin(); self.assertEqual("atlas",self.listed()["by"])
        self.a_copy(self.old()); self.bring()
        theirs = self.stored(); self.assertEqual((61.5,None),(theirs["rank"],theirs["rule_components"])); self.assertEqual((None,True),(self.listed()["by"],self.listed()["old"]))
        job_fetch.tick(); ours = self.stored(); self.assertEqual(("atlas",False),(self.listed()["by"],self.listed()["old"])); self.assertNotEqual(61.5,ours["rank"])
        self.bring(); self.assertEqual(ours,self.stored(),"The same copy again needs no update and undoes nothing")
        job_fetch.tick(); self.assertEqual(ours["rank"],self.stored()["rank"])
    def test_a_copy_without_a_rating_is_not_given_atlas_s(self):
        """RATE-4. The older app holds Atlas's posting as a repeat, which it does not rate."""
        self.begin(); other = "0"*11+"9"
        lead = self.old(other,"9",title="Bulb Sorter",dedupe_key="sample gardens|bulb sorter|exampleton")
        self.a_copy(lead,self.old(duplicate_of=other),decisions=[self.said()]); self.bring()
        p = self.listed(); self.assertEqual((None,None,None,other),(p["by"],p["rank"],p["verdict"],p["duplicate_of"])); self.assertEqual([],p["why"])
        self.save(with_settings(lambda s:s["pay"].update(target=52000))); self.fetch()
        self.assertIsNone(self.listed()["rank"])
    def test_a_rating_that_fails_keeps_what_was_fetched(self):
        with patch.object(scoring,"rate",side_effect=KeyError("boom")):
            last = self.begin()
        self.assertEqual((1,True),(last["added"],last["sources"][0]["ok"])); self.assertIsNone(self.listed()["rank"])
        self.fetch(); self.assertEqual("atlas",self.listed()["by"])
    def test_a_rating_again_that_fails_is_tried_in_the_next_run(self):
        self.begin(); self.save(with_settings(lambda s:s["pay"].update(target=52000)))
        with patch.object(scoring,"rate",side_effect=KeyError("boom")): self.fetch()
        self.assertEqual(55,json.loads(self.stored()["rule_components"])["compensation"])
        self.fetch(); self.assertEqual(78,json.loads(self.stored()["rule_components"])["compensation"])

    def three(self): self.sites.has["greenhouse"] = [dict(n=n,title=t,text=PAY) for n,t in ((1,"Seed Packer"),(2,"Bulb Packer"),(3,"Night Seed Packer"))]
    def test_every_posting_and_the_words_of_those_listed(self):
        """More than one batch is rated, and how rare a word is, is counted over the postings listed."""
        self.three(); counted,real = [],scoring.stock
        def counting(texts): counted.append(real(texts)); return counted[-1]
        with patch.object(job_fetch,"BATCH",1),patch.object(scoring,"stock",counting):
            self.begin(); self.assertEqual((3,["atlas"]*3),(counted[-1][0],[r["by"] for r in self.ok("owner","job-search/find")["rows"]]))
            del self.sites.has["greenhouse"][2]; self.sql("UPDATE job_postings SET duplicate_of=? WHERE id=?",FIRST,jobs.ident("greenhouse",2))
            self.save(with_settings(lambda s:s["pay"].update(target=52000))); self.fetch()
        self.assertEqual(1,counted[-1][0])
    def test_words_weigh_by_the_counts_in_the_settings(self):
        """RATE-8. Putting the counts in rates the postings again, and what Atlas holds is then not counted."""
        self.begin(); before = json.loads(self.stored()["rule_components"])
        words = {w:1000 for w in scoring.words(PAY)}; resume = {"shop":dict.fromkeys(scoring.words(PAY)[:3],1)}
        def rarer(s): s["rating"].update(resumes=resume,rarity=dict(postings=1000,other=0,words=dict(words,**dict.fromkeys(resume["shop"],1))))
        self.save(with_settings(rarer))
        with patch.object(job_fetch,"listed_texts",side_effect=AssertionError("counted")): self.fetch()
        after = json.loads(self.stored()["rule_components"]); self.assertIsNone(self.unrated())
        self.assertTrue(scoring.SQUEEZE_FROM<after["skill_fit"]<scoring.SKILL_CAP); self.assertLess(before["skill_fit"],after["skill_fit"])
        self.assertEqual({k:v for k,v in before.items() if k!="skill_fit"},{k:v for k,v in after.items() if k!="skill_fit"})
        self.save(with_settings(lambda s:s["rating"].update(rarity=dict(postings=1,other=0,words={}))),422)
    def test_a_copy_that_takes_a_posting_over_during_a_run(self):
        """RATE-4, when the copy comes between what is read and what is written."""
        real = scoring.stored
        def taken(*given):
            self.sql("UPDATE job_fetched SET added=0"); self.sql("UPDATE job_ratings SET rank=61.5"); return real(*given)
        with patch.object(scoring,"stored",taken): self.begin()
        self.assertEqual((61.5,None),(self.stored()["rank"],self.stored()["rule_components"]))
    def test_a_posting_that_goes_during_a_run(self):
        self.three(); real,gone = scoring.stored,[]
        def removing(held,*given):
            if not gone:
                gone.append(next(jobs.ident("greenhouse",n) for n in (1,2,3) if jobs.ident("greenhouse",n)!=held["id"]))
                for table in ("postings","ratings","fetched"): self.sql(f"DELETE FROM job_{table} WHERE id=?",gone[0])
            return real(held,*given)
        with patch.object(job_fetch,"BATCH",1),patch.object(scoring,"stored",removing): self.begin()
        self.assertEqual(["atlas"]*2,[r["by"] for r in self.ok("owner","job-search/find")["rows"]])
    def test_a_pay_label_does_not_contradict_the_rating(self):
        self.begin(); self.assertTrue(any(f.startswith("compromise pay") for f in self.opened()["shown"]["flags"]))
        self.save(with_settings(lambda s:s["pay"].update(target=52000))); self.fetch(); p = self.opened()["shown"]
        self.assertIn("pay meets your target",p["why"]); self.assertFalse(any(f.startswith("compromise pay") for f in p["flags"]))
    def test_rated_when_workday_stops_half_way(self):
        """What was read before Workday refused is rated by the end of that run, and so is the rest of the run."""
        self.sites.has["workday"] = [1,dict(n=2,title="Seed Packer II")]
        self.sites.says = lambda url:(429,{}) if url.path.endswith("/job/2") else None
        last = self.begin(None,"workday","greenhouse")
        said = next(r for r in last["sources"] if "workday" in r["name"]); self.assertEqual((True,1,"the site asked Atlas to slow down"),(said["ok"],said["waiting"],said["why"]))
        self.assertEqual(["atlas"]*2,[r["by"] for r in self.ok("owner","job-search/find")["rows"]]); self.assertEqual("atlas",self.listed(jobs.ident("workday",1))["by"])
    def test_a_save_under_way_does_not_stop_the_rating(self):
        self.begin(with_settings(lambda s:s.pop("rating"))); self.save(kept.own())
        with self.slow_save(): job_fetch.rate_found()
        self.assertEqual("atlas",self.listed()["by"])

if __name__=="__main__": unittest.main()
