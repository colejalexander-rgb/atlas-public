import csv, json, subprocess, sys, tempfile, unittest
from datetime import date
from pathlib import Path
import lab

ROW = {"ID":"1","Date":"2026-12-29","Item":"Game","Condition":"New","Where to buy":"Shop","Sold price evidence":"Seen",
       "Buy price":"20.00","Buy tax":"1.40","Sale price":"55.00","Shipping":"8.00","Packaging":"1","Travel":"0.70",
       "Return allowance":"2.00","Lookup minutes":"10","Handling minutes":"20","Sold in 14 days":"3"}
LIMITS = dict(items=20,passes=5,lookup_minutes=300,hourly_dollars=25,end_date="2027-01-31")
DAY = date(2027,1,31)


def item(**change):
    return lab.work_out({**ROW,**{k.replace("_"," "):v for k,v in change.items()}})


class Register(unittest.TestCase):
    good = dict(id="a",name="n",question="q",stage="paper",budget_dollars=0,continue_if="c",stop_if="s",next_step="x",results=[])

    def test_the_real_register_is_sound(self):
        register = json.loads(Path("register.json").read_text("utf8"))
        self.assertEqual([],lab.check(register))
        self.assertEqual(LIMITS,next(e for e in register if e["id"]=="arbitrage-01")["limits"])

    def test_what_the_register_refuses(self):
        self.assertEqual([],lab.check([self.good]))
        for change in (dict(budget_dollars=1),dict(budget_dollars=None),dict(budget_dollars=False),dict(stage="live"),
                       dict(id=""),dict(results=None),dict(name=""),dict(question=" "),dict(next_step=""),dict(continue_if=" "),dict(stop_if=""),dict(stage="stopped")):
            with self.subTest(change): self.assertEqual(1,len(lab.check([{**self.good,**change}])))
        self.assertEqual(1,len(lab.check([self.good,{**self.good,"id":"b"}])))
        self.assertEqual([],lab.check([self.good,{**self.good,"id":"b","stage":"waiting"}]))
        self.assertIn("used twice",lab.check([self.good,{**self.good,"stage":"waiting"}])[0])


class Items(unittest.TestCase):
    def test_the_agreed_example(self):
        i = item()
        self.assertEqual((848,1342,638,True),(i["fees"],i["left"],i["left_low"],i["passed"]))

    def test_each_rule_can_fail_an_item(self):
        self.assertTrue(item(Shipping="11.42")["passed"])                    # exactly $10.00 left
        self.assertFalse(item(Shipping="11.43")["passed"])
        self.assertFalse(item(Sold_in_14_days="2")["passed"])
        nothing = dict(Buy_tax="0",Shipping="0",Packaging="0",Travel="0",Return_allowance="0",Sale_price="80.00")
        i = item(Buy_price="57.61",**nothing)                                # exactly nothing left at the lower price
        self.assertGreater(i["left"],1000); self.assertEqual((0,False),(i["left_low"],i["passed"]))
        self.assertTrue(item(Buy_price="57.60",**nothing)["passed"])
        i = item(Sale_price="200.00",Buy_price="140.00")                     # fine until it sells for less
        self.assertGreater(i["left"],1000); self.assertLess(i["left_low"],0); self.assertFalse(i["passed"])

    def test_small_orders_pay_the_smaller_order_fee(self):
        self.assertEqual(118+30,lab.fees(800)); self.assertEqual(147+40,lab.fees(1000))
        self.assertEqual(30,lab.ORDER_FEE(1000)); self.assertEqual(40,lab.ORDER_FEE(1001))

    def test_blank_or_unreadable_is_named_and_never_a_pass(self):
        for name in lab.COLUMNS:
            with self.subTest(name):
                i = lab.work_out({**ROW,name:""})
                self.assertFalse(i["passed"]); self.assertIn(name,i["problems"][0])
        for text in ("$20","-1","1.999","twenty","1e3","\u0663"):
            with self.subTest(text): self.assertIn("Buy price",item(Buy_price=text)["problems"][0])
        self.assertTrue(item(Sale_price="0")["problems"])
        self.assertFalse(item(Sale_price="7500")["problems"]); self.assertTrue(item(Sale_price="7500.01")["problems"])
        self.assertIn("Date",item(Date="banana")["problems"][0]); self.assertFalse(item(Date="12/29/2026")["problems"])

    def test_a_repeated_id_and_a_missing_column_are_refused(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"x.csv"
            def save(rows,columns):
                with open(path,"w",encoding="utf8",newline="") as f:
                    w = csv.DictWriter(f,columns,extrasaction="ignore"); w.writeheader(); w.writerows(rows)
            save([ROW,{**ROW,"ID":"2"}],lab.COLUMNS); self.assertEqual(2,len(lab.read(path)))
            save([ROW,ROW],lab.COLUMNS); self.assertRaisesRegex(ValueError,"twice: 1",lab.read,path)
            save([ROW,{**ROW,"Shipping":""}],lab.COLUMNS); self.assertRaisesRegex(ValueError,"twice: 1",lab.read,path)
            text = ",".join(lab.COLUMNS)+"\n"+",".join({**ROW,"Item":"Café set"}.values())+"\n"
            for code in ("utf-8","utf-8-sig","cp1252"):   # the three ways Excel and Sheets save
                path.write_bytes(text.encode(code)); self.assertEqual("Café set",lab.read(path)[0]["item"])
            save([ROW],lab.COLUMNS[:-1]); self.assertRaisesRegex(ValueError,"Sold in 14 days",lab.read,path)


class Verdict(unittest.TestCase):
    def answer(self,items,today=DAY,**limits):
        return lab.verdict(items,{**LIMITS,**limits},today)

    def test_promising_needs_every_rule(self):
        no = item(Sold_in_14_days="0",Lookup_minutes="0")
        v = self.answer([item(Lookup_minutes="1",Handling_minutes="25")]*5+[no]*15)
        self.assertEqual(("promising",20,5,3096),(v["answer"],v["done"],v["passes"],v["hourly"]))
        self.assertIn("Only Cole",v["why"])
        self.assertEqual("stop",self.answer([item()]*4+[no]*16)["answer"])

    def test_more_items_cannot_rescue_a_failed_test(self):
        quick,no = item(Lookup_minutes="0"),item(Sold_in_14_days="0",Lookup_minutes="0")
        self.assertEqual("stop",self.answer([no]*16+[quick]*4)["answer"])
        v = self.answer([no]*16+[quick]*9)
        self.assertEqual(("stop",20,4),(v["answer"],v["done"],v["passes"]))

    def test_unknown_lookup_time_is_never_promising(self):
        good = [item(Lookup_minutes="1",Handling_minutes="20")]*5+[item(Sold_in_14_days="0",Lookup_minutes="0")]*15
        self.assertEqual("promising",self.answer(good)["answer"])
        for text in ("","400 min"):
            v = self.answer(good+[item(ID="X",Lookup_minutes=text)])
            self.assertEqual("keep going",v["answer"]); self.assertIn("X",v["why"])
        # Readable time on an unfinished item lowers the hourly rate.
        self.assertEqual("stop",self.answer(good+[item(Shipping="",Lookup_minutes="200")])["answer"])

    def test_exactly_the_hourly_target_is_enough(self):
        # 5 x $13.42 is $67.10, which is exactly $40.26 an hour over 100 minutes.
        items = [item(Lookup_minutes="0",Handling_minutes="20")]*5+[item(Sold_in_14_days="0",Lookup_minutes="0")]*15
        self.assertEqual("promising",self.answer(items,hourly_dollars=40.26)["answer"])
        self.assertEqual("stop",self.answer(items,hourly_dollars=40.27)["answer"])

    def test_no_time_at_all_is_not_zero_dollars_an_hour(self):
        free,no = item(Lookup_minutes="0",Handling_minutes="0"),item(Sold_in_14_days="0",Lookup_minutes="0")
        v = self.answer([free]*5+[no]*15)
        self.assertEqual(("promising",1342*5*60),(v["answer"],v["hourly"]))      # as if it took one minute

    def test_time_on_rejected_items_lowers_the_hourly_rate(self):
        quick = [item(Lookup_minutes="1",Handling_minutes="25")]*5
        v = self.answer(quick+[item(Sold_in_14_days="0",Lookup_minutes="10")]*15)
        self.assertEqual(("stop",1437),(v["answer"],v["hourly"]))

    def test_stop_rules_before_the_end(self):
        no = item(Sold_in_14_days="0")
        self.assertEqual("keep going",self.answer([])["answer"])
        self.assertEqual("keep going",self.answer([no]*15)["answer"])
        self.assertIn("no longer",self.answer([no]*16)["why"])
        self.assertIn("lookup minutes",self.answer([item(Lookup_minutes="150")]*2)["why"])
        self.assertIn("end date",self.answer([item()],date(2027,2,1))["why"])

    def test_an_unfinished_item_does_not_count_but_its_time_does(self):
        v = self.answer([item(Shipping="")])
        self.assertEqual((0,0,10,"keep going"),(v["done"],v["passes"],v["lookup"],v["answer"]))


class Command(unittest.TestCase):
    def run_it(self,*args):
        return subprocess.run([sys.executable,"-B","lab.py",*args],capture_output=True,text=True)

    def test_the_sheets_in_this_folder(self):
        done = self.run_it("sample-arbitrage.csv")
        self.assertEqual(0,done.returncode,done.stderr)
        for words in ("S1 Made-up board game: PASS. $13.42 left","S4 Made-up headphones: not finished. Shipping is empty","3 of 20 finished, 1 passed"):
            self.assertIn(words,done.stdout)
        self.assertEqual(0,self.run_it("arbitrage.csv").returncode)
        self.assertIn("Retail arbitrage, on paper",self.run_it().stdout)
        self.assertEqual(1,self.run_it("missing.csv").returncode)


if __name__=="__main__":
    unittest.main()
