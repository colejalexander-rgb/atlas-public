"""INCOME-04: the income experiments that Atlas keeps. Every experiment, item and figure here is made up."""
import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from api_case import ApiCase
import income, test_resale

TODAY = "2026-12-30"
GUESS = dict(name="Made-up forecasts",question="Are the made-up guesses right often enough?",continue_if="3 of 4 are right.",stop_if="2 are wrong.",
    needs_owner=False,records=4,passes=3,minutes=60,end_date="2027-01-31")
HIT = dict(day="2026-12-29",source="Made-up source",passed=True,minutes=5)

class Income(ApiCase):
    def view(self,today=TODAY): return {e["id"]:e for e in self.get("owner",f"income?today={today}")["experiments"]}
    def add(self,id="a",**change): return self.ok("owner","income",id=id,**{**GUESS,**change})
    def on(self,today): self.clock = datetime.fromisoformat(today+"T12:00:00+00:00").timestamp()
    def setUp(self): super().setUp(); self.on(TODAY)
    def call(self,path,today=TODAY,code=200,**body):
        self.on(today)
        r = self.post("owner",f"income/{path}?today={today}",**body); self.assertEqual(code,r.status_code,r.text); return r.json()
    def stage(self,id,stage,code=200,today=TODAY,**body): return self.call(f"{id}/stage",today,code,revision=self.view()[id]["revision"],stage=stage,**body)
    def start(self,id="a",**change): self.add(id,**change); self.stage(id,"paper")
    def hit(self,id,n,code=200,today=TODAY,**change): return self.call(f"{id}/records",today,code,id=f"r{n}",**{**HIT,**change})
    def change(self,id="a",code=200,today=TODAY,**change):
        old = self.view()[id]
        body = {**{k:old[k] for k in ("name","question","continue_if","stop_if","next_step","needs_owner")},**old["limits"],**change}
        return self.call(id,today,code,revision=old["revision"],**body)
    def correct(self,id,n,code=200,today=TODAY,revision=1,**change): return self.call(f"{id}/records/r{n}",today,code,revision=revision,**{**HIT,**change})
    def finish_first(self):
        """300 lookup minutes end the arbitrage test."""
        self.ok("owner","resale/items",id="slow",day="2026-12-29",**{**test_resale.USUAL,**test_resale.GOOD,"lookup":"300"})

    def test_the_first_one_shows_its_own_answer(self):
        """STORE-1."""
        for n,change in enumerate((dict(),dict(sold="1"),dict(sold_price=""),dict(price="90.00"),dict())):
            self.ok("owner","resale/items",id=f"i{n}",day="2026-12-29",**{**test_resale.USUAL,**test_resale.GOOD,**change})
        for today in (TODAY,"2027-02-01"):
            theirs,ours = self.get("owner",f"resale?today={today}")["verdict"],self.view(today)["arbitrage-01"]["verdict"]
            self.assertEqual([theirs[k] for k in ("answer","done","passes","lookup","hourly")],[ours[k] for k in ("answer","done","passes","minutes","hourly")])
        self.finish_first(); self.assertEqual("stop",self.view()["arbitrage-01"]["verdict"]["answer"])
        self.assertEqual({e["id"] for e in income.REGISTER},set(self.view())); self.assertFalse(self.view()["arbitrage-01"]["own"])
        self.assertIn("Atlas's own files",self.call("arbitrage-01/stage",code=409,revision=1,stage="stopped",outcome="x")["detail"])
        self.assertEqual(409,self.post("owner","income",id="arbitrage-01",**GUESS).status_code)

    def test_written_unfinished_and_started_complete(self):
        """STORE-2."""
        self.ok("owner","income",id="a",name="Only a name")
        shown = self.view()["a"]; self.assertEqual(("idea",None),(shown["stage"],shown["verdict"])); self.assertGreaterEqual(len(shown["lacking"]),6)
        self.assertNotIn("a:",shown["lacking"][0])
        self.assertIn("cannot start yet",self.stage("a","paper",422)["detail"])
        self.change(**GUESS); self.assertEqual([],self.view()["a"]["lacking"])
        self.stage("a","parked"); self.stage("a","idea")
        self.assertIn("after its end date",self.stage("a","paper",422,today="2027-02-01")["detail"])
        self.stage("a","paper"); shown = self.view()["a"]
        self.assertEqual(("paper",TODAY,"keep going"),(shown["stage"],shown["started"],shown["verdict"]["answer"]))
        self.assertIn("can only be stopped",self.stage("a","idea",409)["detail"]); self.assertIn("already",self.stage("a","paper",409)["detail"])
        self.assertIn("must stay complete",self.change(code=422,question="")["detail"])
        self.assertIn("changed somewhere else",self.call("a",code=409,revision=1,**GUESS)["detail"])
        for bad in (dict(records=0),dict(records=True),dict(hourly_dollars=0),dict(end_date="2027-02-30"),dict(needs_owner="yes"),dict(budget_dollars=5),dict(name="")):
            with self.subTest(bad): self.assertEqual(422,self.post("owner","income",id="b",**{**GUESS,**bad}).status_code)

    def test_room(self):
        """STORE-3."""
        self.add("mine",needs_owner=True)
        self.assertIn("Only 1 that needs your time can run at once. Running now: Retail arbitrage",self.stage("mine","paper",409)["detail"])
        self.assertEqual("idea",self.view()["mine"]["stage"])      # the refused start left nothing behind
        self.start("a"); self.start("b"); self.add("c")
        self.assertIn("Only 2 that do not need",self.stage("c","paper",409)["detail"])
        self.assertIn("Only 1",self.change("a",409,needs_owner=True)["detail"])
        self.hit("a",1,minutes=60); self.assertEqual("stop",self.view()["a"]["verdict"]["answer"])      # its answer makes room
        self.stage("c","paper")
        self.assertIn("Only 2",self.correct("a",1,409)["detail"]); self.assertIn("Only 2",self.change("a",409,minutes=90,new_round=True)["detail"])
        self.assertEqual(60,self.get("owner","income/a/records")["records"][0]["minutes"])
        self.finish_first(); self.stage("mine","paper")

    def test_records(self):
        """STORE-4."""
        self.add(); self.assertIn("Only an experiment on paper",self.hit("a",1,409)["detail"]); self.stage("a","paper")
        self.assertIn("future",self.hit("a",1,422,day="2026-12-31")["detail"])
        self.assertIn("end date",self.hit("a",1,409,today="2027-02-01")["detail"])      # the test ended on its date
        self.assertEqual(dict(id="r1",added=True),self.hit("a",1)); self.assertEqual(dict(id="r1",added=False),self.hit("a",1))
        self.assertIn("already",self.hit("a",1,409,passed=False)["detail"]); self.assertEqual(1,self.view()["a"]["verdict"]["done"])
        self.assertIn("after the end date",self.correct("a",1,422,today="2027-02-02",day="2027-02-01")["detail"])
        self.correct("a",1,passed=False); self.assertEqual(0,self.view()["a"]["verdict"]["passes"]); self.assertIn("somewhere else",self.correct("a",1,409)["detail"])
        self.assertEqual(404,self.post("owner",f"income/a/records/none?today={TODAY}",revision=1,**HIT).status_code)
        self.hit("a",2,spent=100); self.assertIn("$1.00 was spent",self.view()["a"]["verdict"]["why"])
        self.assertIn("has its answer: stop",self.hit("a",3,409)["detail"]); self.correct("a",2)      # a typing mistake does not end it
        self.hit("a",3); self.hit("a",4); v = self.view()["a"]["verdict"]
        self.assertEqual(("promising",4,3),(v["answer"],v["done"],v["passes"])); self.assertIn("Only the owner",v["why"]); self.assertIn("promising",self.hit("a",5,409)["detail"])
        for bad in (dict(passed="yes"),dict(minutes=-1),dict(minutes=True),dict(spent=-5),dict(source=""),dict(by="atlas"),dict(day="soon")):
            with self.subTest(bad): self.assertEqual(422,self.post("owner",f"income/a/records?today={TODAY}",id="x",**{**HIT,**bad}).status_code)

    def test_money_figures_only_where_there_is_a_target(self):
        self.start(hourly_dollars=25); self.assertIn("left after all costs",self.hit("a",1,422)["detail"])
        self.hit("a",1,left=-250); self.hit("a",2,left=1500); self.assertEqual(7500,self.view()["a"]["verdict"]["hourly"])      # $12.50 in 10 minutes

    def test_a_new_round(self):
        """STORE-5."""
        self.start(); self.change(records=5); self.hit("a",1)
        self.change(name="Another name",next_step="Go on"); self.assertEqual(1,self.view()["a"]["verdict"]["done"])
        self.assertIn("new round",self.change(code=409,passes=2)["detail"])
        self.change(passes=2,new_round=True); v = self.view()["a"]["verdict"]; self.assertEqual((0,1),(v["done"],v["left_out"]))
        self.assertEqual([False],[r["counts"] for r in self.get("owner","income/a/records")["records"]]); self.assertIn("earlier round",self.correct("a",1,409,minutes=9)["detail"])
        self.hit("a",2); self.assertEqual([True,False],[r["counts"] for r in self.get("owner","income/a/records")["records"]])

    def test_going_back_to_the_first_rules_hides_nothing(self):
        """STORE-5. Bad results do not go away by changing a rule and changing it back."""
        self.start()
        for n in range(3): self.hit("a",n)
        self.change(records=5,new_round=True); self.hit("a",3,passed=False); self.change(records=4,new_round=True)
        v = self.view()["a"]["verdict"]; self.assertEqual((0,4,"keep going"),(v["done"],v["left_out"],v["answer"]))

    def test_a_mistyped_amount_can_be_put_right_in_a_later_round(self):
        self.start(); self.hit("a",1,spent=100); self.change(hourly_dollars=25,end_date="2026-12-28",new_round=True); self.assertEqual("stop",self.view()["a"]["verdict"]["answer"])
        self.assertIn("earlier round",self.correct("a",1,409,passed=False)["detail"])
        self.correct("a",1); v = self.view()["a"]["verdict"]; self.assertEqual(0,v["spent"]); self.assertIn("end date",v["why"])

    def test_a_wrong_date_changes_nothing(self):
        """STORE-3."""
        for id in "ab": self.start(id)
        self.add("c")
        for today in ("2027-02-01","2026-12-28"):
            for path,body in (("c/stage",dict(revision=1,stage="paper")),("c",dict(revision=1,**GUESS)),("a/records",dict(id="r",**HIT)),("a/stage",dict(revision=2,stage="stopped",outcome="x"))):
                with self.subTest(today=today,path=path):
                    r = self.post("owner",f"income/{path}?today={today}",**body); self.assertEqual(422,r.status_code); self.assertIn("date differs",r.json()["detail"])

    def test_an_ended_first_one_takes_no_room(self):
        self.add("mine",needs_owner=True)
        with patch.dict(income.FIRST,stage="stopped",results=[dict(text="Made up")]): self.stage("mine","paper")

    def test_the_end_is_kept(self):
        """STORE-6."""
        self.start(); self.hit("a",1); self.assertIn("what came of it",self.stage("a","stopped",422)["detail"])
        self.stage("a","stopped",outcome="Not worth it.")
        shown = self.view("2027-06-01")["a"]; self.assertEqual(("stopped","Not worth it.",TODAY,"keep going"),(shown["stage"],shown["outcome"],shown["ended"],shown["verdict"]["answer"]))
        for call in (lambda:self.stage("a","paper",409),lambda:self.change(code=409,name="x"),lambda:self.hit("a",2,409),lambda:self.correct("a",1,409)): call()
        self.assertEqual(1,len(self.get("owner","income/a/records")["records"]))

    def test_only_the_owner(self):
        """STORE-7."""
        self.start(); self.hit("a",1); self.scoped("agent","read","task","memory","report")
        for path in (f"income?today={TODAY}","income/a/records"): self.get("agent",path,403)
        for path,body in (("income",dict(id="b",**GUESS)),(f"income/a?today={TODAY}",dict(revision=2,**GUESS)),(f"income/a/stage?today={TODAY}",dict(revision=2,stage="stopped",outcome="x")),
                          (f"income/a/records?today={TODAY}",dict(id="r2",**HIT)),(f"income/a/records/r1?today={TODAY}",dict(revision=1,**HIT))):
            with self.subTest(path): self.assertEqual(403,self.post("agent",path,**body).status_code)
        self.assertEqual(401,self.http.get(f"/v1/income?today={TODAY}").status_code)
        first,again = (self.post("owner",f"income/a/records?today={TODAY}",rid="same",id="r3",**HIT).json() for _ in range(2)); self.assertEqual(first,again)

IDEA = dict(first_days=8,name="Made-up service",demand="Two made-up requests",stop_if="No sale in 20 tries",money=30000,costs=6000,minutes=600)

class Comparison(ApiCase):
    def setUp(self): super().setUp(); self.clock = datetime.fromisoformat(TODAY+"T12:00:00+00:00").timestamp()
    def places(self,today=TODAY): return {p["slot"]:p for p in self.get("owner",f"income/compare?today={today}")["slots"]}
    def keep(self,slot="idea",code=200,revision=None,today=TODAY,**change):
        revision = self.places()[slot]["revision"] if revision is None else revision
        r = self.post("owner",f"income/compare/{slot}?today={today}",revision=revision,**{**IDEA,**change}); self.assertEqual(code,r.status_code,r.text); return r.json()

    def test_figures_only_where_the_inputs_hold(self):
        """COMPARE-1."""
        self.assertEqual({"inconclusive"},{p["state"] for p in self.places().values()})
        self.keep(); p = self.places()["idea"]
        self.assertEqual(("comparable",24000,2400,24000),(p["state"],p["net"],p["hourly"],p["preview"]["cents"]))
        for gap in (dict(demand=""),dict(stop_if=""),dict(money=None),dict(costs=None),dict(minutes=None),dict(minutes=0),dict(name="")):
            with self.subTest(gap):
                self.keep(**gap); p = self.places()["idea"]
                self.assertEqual(("inconclusive",None,None,None),(p["state"],p["net"],p["hourly"],p["preview"])); self.assertIn("Missing",p["why"][0])
        self.keep(money=1000); p = self.places()["idea"]; self.assertEqual((-5000,None),(p["net"],p["preview"]))      # a loss is shown and never previewed

    def test_a_failed_stop_rule_blocks(self):
        """COMPARE-2."""
        self.keep(choice="go"); self.assertIn("cannot go on",self.keep(code=409,stop_met=True,choice="go")["detail"])
        self.keep(stop_met=True,choice="wait"); p = self.places()["idea"]
        self.assertEqual(("blocked",None,None,"wait"),(p["state"],p["hourly"],p["preview"],p["choice"]))
        self.ok("owner","income",id="a",**GUESS); self.ok("owner",f"income/a/stage?today={TODAY}",revision=1,stage="paper")
        self.keep("experiment",plan="a",name=""); p = self.places()["experiment"]
        self.assertEqual(("comparable",GUESS["name"],"keep going"),(p["state"],p["name"],p["experiment"]["answer"])); self.assertIsNone(p["experiment"]["hourly"])
        for n in range(2): self.ok("owner",f"income/a/records?today={TODAY}",id=f"r{n}",**{**HIT,"passed":False})
        p = self.places()["experiment"]; self.assertEqual("blocked",p["state"]); self.assertIn("can no longer be reached",p["why"][0])
        self.assertEqual(404,self.post("owner",f"income/compare/experiment?today={TODAY}",revision=1,**{**IDEA,"plan":"none"}).status_code)

    def test_gig_work_reads_the_shift_log(self):
        """COMPARE-3."""
        shift = dict(id="s1",day="2026-12-29",platform="Spark",gross_cents=6000,miles100=0,minutes=120)
        for _ in range(2): self.ok("owner","gig/shifts",**shift)
        self.ok("owner","gig/shifts",**dict(shift,id="old",day="2026-10-01",gross_cents=100000))
        self.keep("gig",name="Made-up deliveries",demand="",money=None,costs=None,minutes=300); p = self.places()["gig"]
        self.assertEqual((1,3000),(p["recorded"]["shifts"],p["recorded"]["hourly"]))
        self.assertEqual(("comparable",15000,3000,True),(p["state"],p["net"],p["hourly"],p["from_shifts"]))
        self.keep("gig",name="Made-up deliveries",money=None,costs=500,minutes=300); self.assertEqual(14500,self.places()["gig"]["net"])
        self.keep("gig",name="Made-up deliveries",money=100,costs=0,minutes=60); self.assertEqual(100,self.places()["gig"]["net"])      # typed wins

    def test_a_loss_stays_a_loss_and_an_ended_one_blocks(self):
        """COMPARE-2 and COMPARE-3."""
        self.ok("owner","gig/shifts",id="s1",day="2026-12-29",platform="Spark",gross_cents=100,miles100=20000,minutes=60)
        self.keep("gig",name="Made-up deliveries",demand="",money=None,costs=None,minutes=60); p = self.places()["gig"]
        self.assertEqual(p["recorded"]["hourly"],p["net"]); self.assertLess(p["net"],0); self.assertIsNone(p["preview"])
        self.keep(first_days=None); self.assertEqual(("comparable",None),(self.places()["idea"]["state"],self.places()["idea"]["preview"]))
        self.ok("owner","income",id="a",**GUESS); self.ok("owner",f"income/a/stage?today={TODAY}",revision=1,stage="stopped",outcome="Not worth it")
        self.keep("experiment",plan="a"); p = self.places()["experiment"]; self.assertEqual("blocked",p["state"]); self.assertIn("Not worth it",p["why"][0])

    def test_corrections_age_and_clashes(self):
        """COMPARE-5."""
        self.keep(); self.keep(money=10000); self.assertEqual(4000,self.places()["idea"]["preview"]["cents"])
        self.assertIn("changed somewhere else",self.keep(code=409,revision=1,money=1)["detail"]); self.assertEqual(4000,self.places()["idea"]["net"])
        self.assertIsNone(self.places("2027-01-29")["idea"]["old"]); self.assertEqual(31,self.places("2027-01-30")["idea"]["old"])
        self.clock = datetime.fromisoformat("2027-01-30T12:00:00+00:00").timestamp(); self.keep(money=10000,choice="wait",today="2027-01-30")
        self.assertEqual(31,self.places("2027-01-30")["idea"]["old"]); self.keep(money=10000,next_test="Other words",today="2027-01-30"); self.assertEqual(31,self.places("2027-01-30")["idea"]["old"])
        self.keep(money=10000,checked=True,today="2027-01-30"); self.assertIsNone(self.places("2027-01-30")["idea"]["old"]); self.clock = datetime.fromisoformat(TODAY+"T12:00:00+00:00").timestamp()
        self.assertIn("date differs",self.keep(code=422,today="2026-11-01")["detail"])

    def test_only_the_owner(self):
        """COMPARE-7."""
        self.scoped("agent","read","task","memory","report"); self.get("agent",f"income/compare?today={TODAY}",403)
        self.assertEqual(403,self.post("agent",f"income/compare/idea?today={TODAY}",revision=0,**IDEA).status_code)
        self.assertEqual([],self.get("owner",f"income?today={TODAY}")["experiments"][3:])      # nothing here is an experiment


if __name__=="__main__": unittest.main()
