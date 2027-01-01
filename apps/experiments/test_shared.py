"""INCOME-03: what every income experiment shares. Every item, figure and experiment here is made up."""
import json, random, unittest
from collections import Counter
from datetime import date, datetime
from pathlib import Path
import lab, shared

REGISTER = json.loads(Path("register.json").read_text("utf8"))
ENTRY = next(e for e in REGISTER if e["id"]=="arbitrage-01")
DAY = date(2027,1,15)
# Another kind of experiment: no money figures and no hourly target.
GUESS = dict(id="made-up-01",name="Made-up forecasts",question="Are the made-up guesses right often enough?",stage="paper",budget_dollars=0,
    limits=dict(records=4,passes=3,minutes=60,end_date="2027-01-31"),continue_if="3 of 4 are right.",stop_if="2 are wrong.",next_step="Guess.",results=[])
PRICED = dict(GUESS,limits=dict(GUESS["limits"],hourly_dollars=25))


def record(n=1,of=GUESS,**change):
    return dict(dict(id=f"r{n}",rules=shared.mark(of),day="2027-01-10",source="Made-up source",by="owner",passed=True,minutes=5),**change)
def answer(*records,of=GUESS,today=DAY): return shared.verdict(of,list(records),today)


class Written(unittest.TestCase):
    def test_a_sound_one_and_the_real_first_one(self):
        self.assertEqual([],shared.check([GUESS])); self.assertEqual([],shared.check([PRICED]))
        self.assertEqual([],shared.check([shared.arbitrage(ENTRY)]))

    def test_what_is_refused_before_the_start(self):
        for change in (dict(question=" "),dict(continue_if=""),dict(stop_if=None),dict(budget_dollars=5),dict(limits=None),dict(limits=[])):
            with self.subTest(change): self.assertEqual(1,len(shared.check([{**GUESS,**change}])))
        for change in (dict(records=0),dict(records=True),dict(records="4"),dict(passes=0),dict(passes=5),dict(minutes=0),dict(minutes=None),dict(minutes=1.5),
                       dict(end_date=""),dict(end_date="2027-02-30"),dict(end_date="31 January"),dict(end_date=None),dict(end_date="20270131"),
                       dict(hourly_dollars=0),dict(hourly_dollars=None),dict(hourly_dollars=float("nan")),dict(hourly_dollars=float("inf")),dict(hourly_dollars="25"),dict(money=3)):
            with self.subTest(change): self.assertEqual(1,len(shared.check([{**GUESS,"limits":{**GUESS["limits"],**change}}])))
        for name in shared.LIMITS:
            with self.subTest(missing=name): self.assertEqual(1,len(shared.check([{**GUESS,"limits":{k:v for k,v in GUESS["limits"].items() if k!=name}}])))

    def test_the_room_on_paper_and_a_bad_one_gets_no_verdict(self):
        first,alone = shared.arbitrage(ENTRY),[dict(GUESS,id=f"m{n}",needs_owner=False) for n in range(3)]
        self.assertIn("Only 1 that needs",shared.check([GUESS,first])[0])
        self.assertEqual([],shared.check([first,*alone[:2]])); self.assertIn("Only 2 that do not",shared.check([first,*alone])[0])
        self.assertEqual([],shared.check([first,dict(GUESS,stage="waiting")])); self.assertIn("used twice",shared.check([GUESS,dict(GUESS,stage="waiting")])[0])
        self.assertRaisesRegex(ValueError,"budget",answer,of={**GUESS,"budget_dollars":1})


class Locked(unittest.TestCase):
    def test_a_changed_rule_starts_the_count_again(self):
        held = [record(n) for n in range(1,4)]
        self.assertEqual((3,0),(answer(*held)["done"],answer(*held)["left_out"]))
        for change in (dict(question="Another?"),dict(continue_if="2 of 4"),dict(stop_if="Never"),dict(limits={**GUESS["limits"],"passes":2}),dict(limits=PRICED["limits"])):
            with self.subTest(change):
                v = answer(*held,of={**GUESS,**change})
                self.assertEqual((0,0,0,3,"keep going"),(v["done"],v["passes"],v["minutes"],v["left_out"],v["answer"]))
                self.assertIn("3 made under other rules",v["why"])

    def test_going_back_to_the_first_rules_in_a_new_round_brings_nothing_back(self):
        self.assertEqual((0,1),tuple(answer(record(),of=dict(GUESS,round=3))[k] for k in ("done","left_out")))

    def test_the_name_stage_and_next_step_are_no_rules(self):
        self.assertEqual(shared.mark(GUESS),shared.mark({**GUESS,"name":"x","stage":"stopped","next_step":"y","results":[1]}))
        self.assertEqual(shared.mark(GUESS),shared.mark({**GUESS,"limits":dict(reversed(GUESS["limits"].items()))}))


class Records(unittest.TestCase):
    def test_where_it_is_from(self):
        for change,words in ((dict(day=""),"date"),(dict(day="2027-02-30"),"date"),(dict(source=" "),"source"),(dict(source=None),"source"),(dict(by=None),"Who"),(dict(by="Claude"),"Who"),
                             (dict(by="agent"),"does not count"),(dict(passed=None),"passed"),(dict(passed="yes"),"passed"),
                             (dict(id=""),"no id"),(dict(spent=-1),"spent"),(dict(spent="1"),"spent"),(dict(spent=None),"spent")):
            with self.subTest(change):
                r = record(**change)
                self.assertEqual(1,len(shared.missing(r,None))); self.assertIn(words,shared.missing(r,None)[0]); self.assertEqual(0,answer(r)["done"])
        self.assertEqual([],shared.missing(record(by="atlas"),None))
        self.assertIn("after costs",shared.missing(record(),25)[0]); self.assertEqual([],shared.missing(record(left=0),25))

    def test_the_same_record_twice_is_refused(self):
        self.assertRaisesRegex(ValueError,"twice: r1",answer,record(),record())
        self.assertRaisesRegex(ValueError,"twice: 1",answer,record(id=1),record(id=" 1 "))
        self.assertEqual(0,answer(record(id=" "))["done"])

    def test_a_time_of_day_and_records_one_by_one_are_fine(self):
        self.assertEqual(1,shared.verdict(GUESS,(r for r in [record()]),datetime(2027,1,15,9))["done"])

    def test_an_agent_cannot_finish_an_experiment(self):
        v = answer(*[record(n,by="agent",minutes=0) for n in range(50)])
        self.assertEqual((0,0,"keep going"),(v["done"],v["passes"],v["answer"]))


class Verdict(unittest.TestCase):
    def test_another_kind_from_start_to_both_ends(self):
        def run(marks): return answer(*[record(n,passed=m=="+") for n,m in enumerate(marks)])
        self.assertEqual(("keep going","4 more to finish"),(answer()["answer"],answer()["why"]))
        self.assertEqual("keep going",run("+-+")["answer"])
        v = run("+-++")
        self.assertEqual(("promising",4,3,20,None),(v["answer"],v["done"],v["passes"],v["minutes"],v["hourly"])); self.assertIn("Only the owner",v["why"])
        self.assertIn("no longer",run("+--")["why"])
        self.assertEqual("stop",run("+--+++")["answer"])      # more cannot rescue it

    def test_the_limits(self):
        self.assertIn("minutes are used up",answer(record(minutes=60))["why"]); self.assertEqual("keep going",answer(record(minutes=59))["answer"])
        self.assertIn("used up",answer(record(minutes=60,source=""))["why"])                 # an unfinished one took time too
        self.assertEqual("keep going",answer(today=date(2027,1,31))["answer"]); self.assertIn("end date",answer(today=date(2027,2,1))["why"])
        self.assertIn("missing for r9",answer(*[record(n) for n in range(4)],record(9,minutes=None))["why"])

    def test_money(self):
        done = [record(n) for n in range(4)]
        self.assertIn("$0.01 was spent",answer(*done,record(9,spent=1))["why"])
        self.assertEqual("stop",answer(*done,record(9,spent=1,rules="older"))["answer"])     # new rules do not forgive it
        self.assertEqual(1,answer(*done,record(8,spent=1),record(9,spent=-1))["spent"])      # a wrong figure hides none
        for spent in ("500",5.0,-500,None):
            for rules in (shared.mark(GUESS),"older"):
                with self.subTest(spent=spent,rules=rules):
                    v = answer(*done,record(9,spent=spent,rules=rules))
                    self.assertEqual("keep going",v["answer"]); self.assertIn("spent is unclear for r9",v["why"])
        rich = [record(n,of=PRICED,left=1000,minutes=5,later=19) for n in range(4)]
        self.assertEqual(("promising",2500),tuple(answer(*rich,of=PRICED)[k] for k in ("answer","hourly")))     # $40 in 96 minutes
        self.assertIn("below $25.00",answer(*rich,record(9,of=PRICED,minutes=1,passed=False,left=0),of=PRICED)["why"])
        free = [record(n,of=PRICED,left=1000,minutes=0) for n in range(4)]      # it ran without the owner
        self.assertEqual(("promising",240000),tuple(answer(*free,of=PRICED)[k] for k in ("answer","hourly")))
        self.assertEqual("stop",answer(*[dict(r,left=0) for r in free],of=PRICED)["answer"])
        self.assertIn("later minutes",answer(*rich[:3],record(4,of=PRICED,left=9000,later=None),of=PRICED)["why"])


class Arbitrage(unittest.TestCase):
    def test_the_same_answer_as_the_test_itself(self):
        dice,seen,first = random.Random(3),Counter(),shared.arbitrage(ENTRY)
        for n in range(4000):
            rows,ease,slow = [],dice.random(),dice.choice((2,16,60))
            for i in range(dice.choice((0,3,16,20,20,24))):
                good = dice.random()<ease
                rows.append({"ID":str(i),"Date":dice.choice(("2026-12-29","12/29/2026","2026-12-9","2027-1-5","1/5/2027"," 2026-12-29 ")),"Item":"Made-up","Condition":"New","Where to buy":"Sample shop","Sold price evidence":"Seen",
                    "Buy price":str(dice.randint(1,20)),"Buy tax":"1.40","Sale price":str(dice.randint(45,90) if good else dice.randint(5,40)),"Shipping":"8.00","Packaging":"1",
                    "Travel":dice.choice(("0.70",)*30+("",)),"Return allowance":"2","Lookup minutes":dice.choice((*map(str,range(slow)),)*9+("",)),
                    "Handling minutes":str(dice.randint(0,40)),"Sold in 14 days":dice.choice("23456")})
            today = dice.choice((DAY,DAY,date(2027,2,1)))
            worked = [lab.work_out(r) for r in rows]
            theirs = lab.verdict(worked,ENTRY["limits"],today)
            ours = shared.verdict(first,[shared.from_item(o,r,shared.mark(first)) for o,r in zip(worked,rows)],today)
            self.assertEqual([theirs[k] for k in ("answer","done","passes","lookup","hourly")],[ours[k] for k in ("answer","done","passes","minutes","hourly")],(theirs,ours))
            seen[next(w for w in ("no longer","used up","end date","more items","below","missing for","every rule") if w in theirs["why"])] += 1
        self.assertEqual(7,len(seen),seen)      # every reason lab.py can give came up


if __name__=="__main__":
    unittest.main()
