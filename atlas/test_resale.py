"""INCOME-02: the retail arbitrage test on the page. Every item, shop and price here is made up."""
import csv, tempfile, unittest
from datetime import date
from pathlib import Path
from api_case import ApiCase
import app, recovery, resale

lab = resale.lab
TODAY = "2026-12-30"
USUAL = dict(tax="7",shipping="8.00",packaging="1.00",travel="0.70",returns="2.00",handling="20")
# The agreed example of INCOME-01: $13.42 left after $8.48 fees, $6.38 if it sells for 15% less.
GOOD = dict(name="Made-up board game",condition="New",place="Sample shop",price="20.00",sold_price="55.00",sold="3",lookup="4")

class Resale(ApiCase):
    def item(self,id,day="2026-12-29",**change):
        return self.ok("owner","resale/items",id=id,day=day,**{**USUAL,**GOOD,**change})
    def view(self,today=TODAY): return self.get("owner",f"resale?today={today}")
    def one(self,id): return next(i for i in self.view()["items"] if i["id"]==id)
    def change(self,id,code=200,**change):
        old = self.one(id)
        body = dict({k:old[k] for k in resale.ENTRIES},**change)
        r = self.post("owner",f"resale/items/{id}",revision=old["revision"],**body)
        self.assertEqual(r.status_code,code,r.text)
        return r.json()

    def test_the_same_arithmetic_as_the_command(self):
        cases = [GOOD,dict(GOOD,sold_price="38.00",sold="9"),dict(GOOD,sold="1"),dict(GOOD,price="90.00"),
                 dict(GOOD,price="200.00",sold_price="300.00")]
        taxes,rows = ["1.40","1.40","1.40","6.30","14.00"],[]
        # The sheet as `python lab.py` reads it, with each column written out here and the tax worked out by hand.
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"sheet.csv"
            with open(path,"w",encoding="utf8",newline="") as f:
                sheet = csv.DictWriter(f,lab.COLUMNS); sheet.writeheader()
                for n,(case,tax) in enumerate(zip(cases,taxes)):
                    self.item(f"i{n}",**case)
                    sheet.writerow({"ID":str(n),"Date":"2026-12-29","Item":case["name"],"Condition":case["condition"],"Where to buy":case["place"],
                        "Sold price evidence":"Seen","Buy price":case["price"],"Buy tax":tax,"Sale price":case["sold_price"],"Shipping":"8.00",
                        "Packaging":"1.00","Travel":"0.70","Return allowance":"2.00","Lookup minutes":case["lookup"],"Handling minutes":"20",
                        "Sold in 14 days":case["sold"]})
            rows = lab.read(path)
        view = self.view()
        for row,shown in zip(rows,reversed(view["items"])):
            self.assertEqual([row[k] for k in ("fees","left","left_low","passed")],[shown[k] for k in ("fees","left","left_low","passed")])
        limits = dict(items=20,passes=5,lookup_minutes=300,hourly_dollars=25,end_date="2027-01-31")
        self.assertEqual(limits,view["limits"])
        self.assertEqual(lab.verdict(rows,limits,date.fromisoformat(TODAY)),view["verdict"])
        self.assertEqual("15% less",view["less"])
        self.assertEqual("$6.38 left",view["items"][-1]["low_says"])
        first = view["items"][-1]
        self.assertEqual((848,1342,638,True,"1.40"),(first["fees"],first["left"],first["left_low"],first["passed"],first["tax_amount"]))

    def test_the_sales_tax_is_a_percent_rounded_up_to_a_cent(self):
        for price,percent,tax in (("20.00","7","1.40"),("19.99","8.875","1.78"),("0.01","7","0.01"),("20","0","0.00"),("10","100","10.00"),
                                  ("","7",""),("20","",""),("$20","7",""),("20","101",""),("20","-1",""),("20","7.0001","")):
            with self.subTest(price=price,percent=percent): self.assertEqual(tax,resale.tax_on(price,percent))

    def test_usual_costs_start_empty_and_are_set_once(self):
        usual = self.view()["usual"]
        self.assertEqual(dict(revision=1,**dict.fromkeys(resale.USUAL,"")),usual)      # nothing is assumed to be zero
        self.ok("owner","resale/usual",revision=1,**USUAL)
        self.assertEqual(dict(revision=2,**USUAL),self.view()["usual"])
        self.assertIn("changed",self.refused(409,"owner","resale/usual",revision=1,**USUAL))
        for key,value in (("tax","101"),("tax","seven"),("shipping","$8"),("handling","1.5"),("travel","-1")):
            with self.subTest(key=key,value=value): self.refused(422,"owner","resale/usual",revision=2,**dict(USUAL,**{key:value}))
        self.ok("owner","resale/usual",revision=2,**dict(USUAL,travel=""))             # one can be left empty
        self.assertEqual("",self.view()["usual"]["travel"])

    def test_one_item_can_differ_and_later_usual_costs_leave_it_alone(self):
        self.ok("owner","resale/usual",revision=1,**USUAL)
        self.item("a",shipping="11.43")
        self.ok("owner","resale/usual",revision=2,**dict(USUAL,shipping="0"))
        a = self.one("a")
        self.assertEqual(("11.43",False,999),(a["shipping"],a["passed"],a["left"]))

    def test_worth_it_or_not_in_words(self):
        self.item("yes"); self.item("less",price="29.00"); self.item("lose",price="60.00"); self.item("slow",sold="0")
        self.item("thin",price="140.00",sold_price="205.00")
        self.assertEqual("Worth it: $13.42 left",self.one("yes")["headline"])
        less = self.one("less")
        self.assertEqual(("No: only $3.79 left",["At least $10.00 has to be left","If it sells for 15% less, you lose $3.25"]),(less["headline"],less["reasons"]))
        self.assertRegex(self.one("lose")["headline"],r"^No: you would lose \$")
        slow = self.one("slow")
        self.assertEqual(("No: $13.42 left, but it sells too slowly",["None sold in 14 days, and at least 3 are needed"]),(slow["headline"],slow["reasons"]))
        self.assertEqual("No: $12.98 left, but a lower sale leaves nothing",self.one("thin")["headline"])

    def test_an_item_that_lacks_something_is_not_finished_and_says_what(self):
        self.item("a",price="",sold="",shipping="")
        a = self.one("a")
        self.assertEqual(("Not finished",False,False,None,None),(a["headline"],a["finished"],a["counts"],a["left"],a["number"]))
        self.assertEqual(["Price in the shop is empty. Type 0 if it is nothing","Shipping is empty. Type 0 if it is nothing",
                          "Sold in 14 days is empty. Type 0 if it is nothing"],sorted(a["reasons"]))
        self.item("b",tax="",price="$5",sold_price="0",name="")
        self.assertEqual(sorted(["Item is empty","Price in the shop must be a plain number, not '$5'","Sales tax is empty. Type 0 if it is nothing",
                                 "Low sold price must be more than 0"]),sorted(self.one("b")["reasons"]))
        self.assertEqual(0,self.view()["verdict"]["done"])
        self.assertEqual(8,self.view()["verdict"]["lookup"])      # its lookup minutes still count

    def test_nothing_typed_is_refused(self):
        self.refused(422,"owner","resale/items",id="a",day=TODAY,**USUAL,lookup="1")
        self.assertEqual([],self.view()["items"])

    def test_the_first_twenty_finished_count_in_the_order_they_were_finished(self):
        self.item("late",sold="")                                     # typed first, finished last
        for n in range(20): self.item(f"i{n}",sold="0")
        self.change("late",sold="5")
        late = self.one("late")
        self.assertEqual((21,False,True),(late["number"],late["counts"],late["passed"]))
        v = self.view()["verdict"]
        self.assertEqual((20,0,"stop"),(v["done"],v["passes"],v["answer"]))      # a good twenty-first item rescues nothing

    def test_taking_out_or_emptying_makes_no_room_for_a_better_one(self):
        self.item("a",sold="0")
        self.ok("owner","resale/items/a/taken",taken=True)
        a = self.one("a")
        self.assertEqual((True,True,1),(a["taken"],a["counts"],a["number"]))
        self.assertEqual(1,self.view()["verdict"]["done"])
        self.assertIn("already counts",self.change("a",422,sold="")["detail"])
        self.assertEqual("0",self.one("a")["sold"])
        self.change("a",sold="8")                                      # a typing mistake is put right
        a = self.one("a"); self.assertEqual((1,True,True),(a["number"],a["passed"],a["taken"]))
        self.ok("owner","resale/items/a/taken",taken=False)
        self.assertFalse(self.one("a")["taken"])
        self.refused(404,"owner","resale/items/none/taken",taken=True)

    def test_a_change_needs_the_current_revision(self):
        self.item("a")
        body = {k:self.one("a")[k] for k in resale.ENTRIES}
        self.ok("owner","resale/items/a",revision=1,**dict(body,price="21.00"))
        self.assertIn("changed",self.refused(409,"owner","resale/items/a",revision=1,**body))
        self.refused(404,"owner","resale/items/none",revision=1,**body)

    def test_sent_again_it_is_never_added_twice(self):
        body = dict(id="a",day=TODAY,**USUAL,**GOOD)
        first = self.post("owner","resale/items",rid="same",**body).json()
        self.assertEqual(first,self.post("owner","resale/items",rid="same",**body).json())      # the answer was lost
        self.assertFalse(self.ok("owner","resale/items",**body)["added"])                        # a new request, the same item
        self.assertFalse(self.ok("owner","resale/items",**dict(body,sold="9"))["added"])         # corrected before trying again
        items = self.view()["items"]
        self.assertEqual((1,"9",2),(len(items),items[0]["sold"],items[0]["revision"]))

    def test_a_send_that_arrives_late_changes_nothing(self):
        body = dict(id="a",day=TODAY,**USUAL,**GOOD)
        self.ok("owner","resale/items",**dict(body,sold="",turn=1))      # kept by the press on the link
        self.ok("owner","resale/items",**dict(body,turn=3))              # then saved
        self.ok("owner","resale/items",**dict(body,sold="9",turn=2))     # an earlier send, arriving last
        self.ok("owner","resale/items",**dict(body,sold="",turn=1))
        a = self.one("a")
        self.assertEqual(("3",1,True),(a["sold"],a["number"],a["counts"]))

    def test_an_item_kept_without_the_number_sold_does_not_count_until_saved(self):
        body = dict(id="a",day=TODAY,**USUAL,**dict(GOOD,sold=""))
        self.ok("owner","resale/items",**dict(body,turn=1))
        self.assertEqual((0,"Not finished"),(self.view()["verdict"]["done"],self.one("a")["headline"]))
        self.ok("owner","resale/items",**dict(body,sold="3",turn=2))
        self.assertEqual((1,1),(self.view()["verdict"]["done"],len(self.view()["items"])))

    def test_no_send_of_the_first_form_lands_after_a_change(self):
        body = dict(id="a",day=TODAY,**USUAL,**GOOD)
        self.ok("owner","resale/items",**dict(body,sold="",turn=1,since=1798459000))
        self.assertEqual(1798459000,self.one("a")["since"])
        self.change("a",price="29.00",sold="7")
        self.assertIsNone(self.one("a")["since"])
        self.assertIn("changed after",self.refused(409,"owner","resale/items",**dict(body,turn=2)))      # it arrives late
        a = self.one("a")
        self.assertEqual(("29.00","7",False),(a["price"],a["sold"],a["passed"]))
        self.assertFalse(self.ok("owner","resale/items",**dict(body,price="29.00",sold="7",turn=2))["added"])

    def test_a_write_given_a_day_answers_with_the_test_and_the_log_does_not_keep_it(self):
        r = self.ok("owner",f"resale/usual?today={TODAY}",revision=1,**USUAL)
        self.assertEqual(2,r["view"]["usual"]["revision"])
        r = self.ok("owner",f"resale/items?today={TODAY}",id="a",day=TODAY,**USUAL,**GOOD)
        self.assertEqual("Worth it: $13.42 left",r["view"]["items"][0]["headline"])
        r = self.ok("owner",f"resale/items/a?today={TODAY}",revision=1,**USUAL,**dict(GOOD,sold="0"))
        self.assertEqual("0",r["view"]["items"][0]["sold"])
        r = self.ok("owner",f"resale/items/a/taken?today={TODAY}",taken=True)
        self.assertTrue(r["view"]["items"][0]["taken"])
        for table in ("audit","request_log"):
            self.assertNotIn("Worth it",str(self.sql(f"SELECT * FROM {table}"))); self.assertNotIn('"view"',str(self.sql(f"SELECT * FROM {table}")))
        self.refused(422,"owner","resale/items?today=soon",id="b",day=TODAY,**USUAL,**GOOD)
        self.assertEqual(1,len(self.view()["items"]))

    def test_the_verdict_and_who_decides(self):
        for n in range(5): self.item(f"g{n}",lookup="1")
        v = self.view()["verdict"]
        self.assertEqual(("keep going",5,5,5,"15 more items to finish"),(v["answer"],v["done"],v["passes"],v["lookup"],v["why"]))
        for n in range(15): self.item(f"n{n}",sold="0",lookup="1")
        v = self.view()["verdict"]
        self.assertEqual(("promising","every rule is met. Only you decide to buy anything"),(v["answer"],v["why"]))

    def test_the_end_date_stops_an_unfinished_test(self):
        self.item("a")
        self.assertEqual("keep going",self.view("2027-01-31")["verdict"]["answer"])
        self.assertEqual("stop",self.view("2027-02-01")["verdict"]["answer"])
        self.get("owner","resale?today=soon",422)

    def test_only_the_owner_reads_or_writes(self):
        self.scoped("phone","read","task","memory","home","report")
        self.item("a")
        self.get("phone",f"resale?today={TODAY}",403)
        for path,body in (("resale/usual",dict(revision=1,**USUAL)),("resale/items",dict(id="b",day=TODAY,**USUAL,**GOOD)),
                          ("resale/items/a",dict(revision=1,**USUAL,**GOOD)),("resale/items/a/taken",dict(taken=True))):
            with self.subTest(path): self.refused(403,"phone",path,**body)
        self.assertEqual(401,self.http.get(f"/v1/resale?today={TODAY}").status_code)

    def test_what_is_not_text_of_a_sensible_length_is_refused(self):
        for change in (dict(name="x"*121),dict(price="1"*13),dict(price=20),dict(extra="x")):
            with self.subTest(change): self.refused(422,"owner","resale/items",id="a",day=TODAY,**{**USUAL,**GOOD,**change})
        for change in (dict(id="a b"),dict(day="2026-13-01"),dict(day="today")):
            with self.subTest(change): self.refused(422,"owner","resale/items",**{**dict(id="a",day=TODAY),**USUAL,**GOOD,**change})

    def test_a_restored_copy_holds_the_items_and_the_usual_costs(self):
        self.ok("owner","resale/usual",revision=1,**USUAL); self.item("a")
        recovery.check(self.path,self.path+".copy")
        before = self.sql("SELECT * FROM resale_items"),self.sql("SELECT * FROM resale_about")
        self.path += ".copy"
        self.assertEqual(before,(self.sql("SELECT * FROM resale_items"),self.sql("SELECT * FROM resale_about")))

if __name__=="__main__": unittest.main()
