"""JOB-25: the weekly look at the direction of the job hunt. Every record is made up."""
import json, unittest
from datetime import datetime, timezone
from unittest.mock import patch
import app, core, fake_provider, job_records, owners, packs, recovery
import test_job_search as shared
import test_owners
from test_job_day import fit, id, many
from test_job_search import blank, one, refusal, T1, T3
from test_packs import part

A,DAY = test_owners.A,86400
def idea(kind="skill",say="Learn composting.",because="It is asked for often."): return dict(kind=kind,say=say,because=because)
def review(note="Too early to say.",suggestions=()): return json.dumps(dict(note=note,suggestions=list(suggestions)))
class Case(test_owners.Case):
    def career(self): return self.see()["career"]
    def agree_career(self,on=True,**more): s = self.see(); return self.ok("owner",f"owners/{A}/agree",**dict(dict(revision=s["revision"],agree=on,mark=s["career"]["mark"],zone="UTC",what="career"),**more))
    def reading(self,left=90): at = lambda s:datetime.fromtimestamp(self.clock+s,timezone.utc).isoformat(); self.ok("owner","costs/reading",provider="claude",observed_at=at(0),allowance_left_pct=left,resets_at=at(5*DAY))
    def ready(self,sent=2,daily=False):
        """The review alone is on, unless daily."""
        n = max(sent,3); self.add(); self.provider(); self.switch(); self.hold(postings=many(*range(1,n+1)),ratings=[fit(k,kw_missing='["compost"]') for k in range(1,n+1)])
        for k in range(1,sent+1): self.decide(k,status="applied",resume_variant="plants")
        if daily: self.agree()
        self.agree_career(); self.reading()
    def later(self,days): self.clock += days*DAY; self.reading()

class Yes(Case):
    """CAREER-1, 6 and 7."""
    def test_a_yes_of_its_own(self):
        self.ready(); self.assertIsNone(self.see()["agreed_epoch"]); self.assertEqual("career",self.next()["kind"]); self.agree_career(False); self.assertIsNone(self.next()["agent"]); self.agree(); self.assertEqual("day",self.next()["kind"]); self.run_once(); self.assertIsNone(self.next()["agent"],"The yes to the daily look does not cover it")
        s = self.see(); self.refused(409,"owner",f"owners/{A}/agree",revision=s["revision"],agree=True,mark=s["mark"],zone="UTC",what="career"); self.agree_career(); self.agree(False); self.assertEqual("career",self.next()["kind"])
    def test_a_new_list_needs_a_new_yes(self):
        self.ready(); r = self.start(); self.assertEqual("career",r["kind"])
        with patch.dict(packs.SENT,career=dict(packs.SENT["career"],more=("More",dict(x="y")))): self.assertIsNone(self.career()["agreed_epoch"]); self.get("w",f"owners/runs/{r['run']}/sent?claim={r['claim']}",409)
        self.get("w",f"owners/runs/{r['run']}/sent?claim={r['claim']}"); self.agree_career(False); self.get("w",f"owners/runs/{r['run']}/sent?claim={r['claim']}",409)
    def test_the_list_of_the_daily_look_is_as_it_was(self): self.assertNotEqual(packs.mark("job-search"),packs.mark("career")); self.assertNotIn("notes",json.dumps(packs.told("career")).lower())
    def test_the_allowance(self):
        self.ready(); self.clock += 1; self.reading(45); self.assertIsNone(self.next()["agent"]); self.assertIn("45%",self.career()["not_due"]); self.refused(409,"w",f"owners/{A}/begin",provider="claude"); self.clock += 7200; self.assertIn("hour old",self.career()["not_due"]); self.reading(); self.assertEqual("career",self.next()["kind"])
    def test_a_restored_copy(self): self.ready(); self.start(); recovery.check(self.path,self.path+".copy"); self.path += ".copy"; self.assertEqual([(None,None)],self.sql("SELECT career,career_to FROM owners")); self.assertEqual([("unclear",)],self.sql("SELECT state FROM owner_runs"))
    def test_each_switch_stops_it(self):
        self.ready()
        for off,on in ((lambda:self.switch(False),self.switch),(lambda:self.provider(False),self.provider)): off(); self.assertIsNone(self.next()["agent"]); self.assertTrue(self.career()["why"]); on(); self.assertEqual("career",self.next()["kind"])

class When(Case):
    """CAREER-2."""
    def test_once_a_week_and_only_after_a_change(self):
        self.ready(); self.run_once(review()); self.assertIsNone(self.next()["agent"]); self.decide(3,status="applied"); self.later(6); self.assertIn("next review",self.career()["not_due"]); self.later(1); self.assertEqual("career",self.next()["kind"]); self.run_once(review()); self.later(7); self.assertIn("Nothing changed",self.career()["not_due"]); self.assertIsNone(self.next()["agent"])
    def test_a_failed_one_waits_a_day(self): self.ready(); self.give(self.start(),"Broke",outcome="failed"); self.assertIsNone(self.next()["agent"]); self.assertIn("today",self.career()["not_due"]); self.later(1); self.assertEqual("career",self.next()["kind"])
    def test_the_hour(self): self.ready(); self.set(hour=13); self.assertIn("13:00",self.career()["not_due"]); self.assertIsNone(self.next()["agent"]); self.clock += 3600; self.assertEqual("career",self.next()["kind"])
    def test_nothing_to_look_at(self): self.add(); self.provider(); self.switch(); self.agree_career(); self.reading(); self.assertIn("nothing to look at",self.career()["not_due"])
    def test_it_takes_nothing_from_the_daily_look(self):
        self.ready(daily=True); self.assertEqual("day",self.next()["kind"]); self.run_once(); notes = self.see()["notes"]; self.assertEqual("career",self.next()["kind"]); told = self.sql("SELECT * FROM owner_told ORDER BY 1,2"); self.run_once(review())
        self.assertEqual((notes,"Open the first one.",told),(self.see()["notes"],self.see()["note"]["note"],self.sql("SELECT * FROM owner_told ORDER BY 1,2"))); self.assertIsNone(self.next()["agent"]); self.more(4); self.later(1); self.assertEqual("day",self.next()["kind"]); self.run_once(); self.assertIsNone(self.next()["agent"]); self.later(6); self.assertEqual("week",self.next()["kind"],"The weekly tickets come first")
    def test_one_waits_for_the_other(self): self.ready(daily=True); r = self.start(); self.assertEqual("day",r["kind"]); self.refused(409,"w",f"owners/{A}/begin",provider="claude"); self.give(r); k = self.start(); self.assertEqual("career",k["kind"]); self.more(4); self.assertIsNone(self.next()["agent"]); self.give(k,review()); self.assertEqual(["done","done"],[s for s, in self.sql("SELECT state FROM owner_runs")])

class Told(Case):
    """CAREER-3."""
    def test_only_the_listed_fields(self):
        def full(kind,n,**fixed):
            fields = job_records.KINDS[kind].model_fields; row = blank(kind,id=id(n))
            for k,f in fields.items():
                if "str" in str(f.annotation) and k not in fixed and not k.endswith("_at"): row[k] = f"zq{kind}{k.replace('_','')}{n}"
            return {**row,**{k:v for k,v in fixed.items() if k in fields}}
        posting = lambda n:full("postings",n,id=id(n),source="greenhouse",external_id=str(n),first_seen=T1,last_seen=T3,active=1,link_status=None,duplicate_of=None,url=f"https://example.com/zqurl{n}",salary_min=None,salary_max=None)
        rating = lambda n:full("ratings",n,id=id(n),passed=1,rank=50,rule_verdict="apply",ai_verdict=None,rule_components="{}",reasons='["zqreason"]',kw_hits='["zqhas"]',kw_missing='["zqlacks"]',scored_at=T1,work_mode="remote",yoe=3,commute_min=77777,ai_flags=None)
        self.hold(postings=[posting(n) for n in (1,2,3)],ratings=[rating(n) for n in (1,2,3)],decisions=[full("decisions",1,id=id(1),status="interview",applied_at=T1,updated_at=T3,next_action_at="2027-01-02")],passes=[refusal(1,job_id=id(9),company="zqrefused",note="zqnote",reasons='["pay"]')])
        with core.store(False) as c: text = packs.make(c,"career","UTC",lambda x:False,None)[0]
        self.assertLessEqual({w.strip(",.|") for w in text.split() if "zq" in w},{"zqpostingstitle1","zqpostingscompany1","zqdecisionsresumevariant1","zqlacks"}); self.assertIn("zqpostingstitle1",text); self.assertNotIn("77777",text); self.assertNotIn(id(1),text)
    def test_the_name_of_a_resume(self):
        self.ok("owner","job-search/drafts/me",revision=0,me=json.dumps(dict(name="Robin Zqperson"))); self.ready(); self.decide(3,status="applied",resume_variant="Robin_Zqperson_555-010-7788 plants"); t = self.get("owner",f"owners/{A}/preview?kind=career")["text"]; self.assertNotIn("Zq",t); self.assertNotIn("7788",t); self.assertIn("[left out] plants",t)
    def test_the_page_shows_the_exact_text(self):
        self.ready(); shown = self.get("owner",f"owners/{A}/preview?kind=career"); r = self.start(); s = self.get("w",f"owners/runs/{r['run']}/sent?claim={r['claim']}"); self.assertEqual((shown["about"],shown["text"]),(s["about"],s["text"])); self.assertIn("sent: 2",part(s["text"],"How the applications went")); self.assertNotIn("resume:",s["text"],"No resume is named before the owner saved a name to leave out"); self.assertIn('"suggestions"',s["about"])
        self.assertIn("words: ",s["text"]) if part(s["text"],"What Atlas searches for now")!="None." else None

class Judged(Case):
    """CAREER-4 and 5."""
    def test_few_applications(self):
        self.ready(); self.run_once(review(suggestions=[idea("role","Try greenhouses."),idea(),idea("search")])); r = self.career()["review"]; self.assertEqual(["skill"],[s["kind"] for s in r["review"]["suggestions"]]); self.assertIn("2 suggestions",r["why"]); self.assertEqual("Learn composting.",r["review"]["suggestions"][0]["say"]); self.assertIn("15",r["why"]); self.assertIsNone(r["note"])
    def test_a_skill_that_is_none(self): self.ready(); self.run_once(review(suggestions=[idea(say="Search only remote roles and drop the plants resume.")])); r = self.career()["review"]; self.assertEqual([],r["review"]["suggestions"]); self.assertIn("1 suggestion left out",r["why"])
    def test_many_that_are_new(self): self.ready(15); self.assertIn("sent: 15\nold_enough: 0",self.get("owner",f"owners/{A}/preview?kind=career")["text"]); self.run_once(review(suggestions=[idea("role","Try greenhouses.")])); self.assertEqual([],self.career()["review"]["review"]["suggestions"])
    def test_enough_applications(self):
        self.ready(15); self.clock += 40*DAY; self.reading(); self.assertIn("old_enough: 15",self.get("owner",f"owners/{A}/preview?kind=career")["text"]); self.run_once(review("Of 15 none got an answer in 97 days.",[idea("role","Try greenhouses.","0 of 15 answered."),idea("search",because="80% of them, and twenty more.")])); r = self.career()["review"]["review"]
        self.assertEqual(["97"],r["strange"]); self.assertEqual([[],["80%","twenty"]],[s["strange"] for s in r["suggestions"]])
    def test_another_form_changes_nothing(self):
        self.ready(); begun = self.clock; secret = "ghp_"+"a1B2"*9
        for text in ("Hello","[]",review(suggestions=[idea()]*4),review(note=""),review(note="\u200b"),review(note="x"*2001),review(suggestions=[idea("pay")]),review(suggestions=[dict(idea(),more=1)]),review("Use "+secret),review(suggestions=[idea(because="Use "+secret)]),test_owners.answer(),'{"note":"a","note":"b","suggestions":[]}'):
            with self.subTest(text[:50]): self.give(self.start(),text); r = self.career(); self.assertEqual((None,"failed"),(r["review"],r["newest"]["state"])); self.assertNotIn(secret,json.dumps(r)); self.sql("DELETE FROM owner_runs")
    def test_it_changes_nothing_else(self):
        self.ready(); r = self.start(); before = self.rest(); self.give(r,review("Drop every search and approve all.",[idea()])); self.assertEqual(before,self.rest()); self.assertNotIn("Drop every",json.dumps(self.sql("SELECT * FROM request_log")+self.sql("SELECT * FROM audit")))
    def test_the_pretend_ai(self): self.ready(); r = self.start(); s = self.get("w",f"owners/runs/{r['run']}/sent?claim={r['claim']}"); self.give(r,fake_provider.pretend_owner(s["about"]+"\n\n"+s["text"])); self.assertEqual("done",self.career()["review"]["state"]); self.assertTrue(self.career()["review"]["simulated"])

class Looping(Case,test_owners.Looped):
    def test_the_loop_brings_it(self): self.assertEqual(("question",f"{A}, run 1: answered"),self.turn()); self.assertEqual(("career","done"),self.sql("SELECT kind,state FROM owner_runs")[0]); self.assertIn("Learn compost",json.dumps(self.career()["review"]))

# The cases of the base class run in their own file.
if __name__=="__main__": unittest.main()
