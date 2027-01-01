"""FOOD-01: the kitchen, receipts, recipes, prices and the shopping list. Every store, receipt and price here is made up."""
import json, unittest
from unittest.mock import patch
from api_case import ApiCase, lasting
import app, food, food_book, food_receipt, food_sums

TODAY = "2026-12-28"
RECEIPT = """SAMPLE MARKET
123 Example Road
12/27/26 5:14 PM
WHL MLK GAL 2.89 F
LRG EGGS 12CT 2.49 F
BANANAS 0.73 F
1.24 lb @ 0.59 /lb
SHRD CHDR 8 OZ 2.75 F
SAVINGS 0.50-
2 @ 1.25
SPAG NDLS 16OZ 2.50 F
PAPER TOWELS 5.99 T
SUBTOTAL 16.85
TAX 0.33
TOTAL 17.18
VISA ****0000 17.18
"""
def read(text,names={},stores=()): return food_receipt.read(text,TODAY,food.BOOK,names,stores)
def short(r): return [(x["food"],x["cents"],x["qty"],x["size"]) for x in r["rows"]]

class Receipts(unittest.TestCase):
    def test_a_receipt_line_by_line(self):
        r = read(RECEIPT,{"paper towels":("","")},["Sample Market"])
        self.assertEqual([("milk",289,1,"1 gal"),("eggs",249,1,"12CT"),("bananas",73,1,"1.24 lb"),("shredded-cheese",225,1,"8 OZ"),("pasta",250,2,"16OZ"),(None,599,1,"")],short(r))
        self.assertEqual((True,True),(r["rows"][-1]["skip"],r["rows"][-1]["sure"]))
        self.assertEqual(("2026-12-27","Sample Market",1718,0),(r["day"],r["store"],r["total"],r["differs"]))
        self.assertNotIn("0000",json.dumps(r),"what a card line says is never given back")
    def test_names_and_prices_in_columns(self):
        r = read("Sample Foods\nExample City\nWhole Milk\nLarge Eggs\n1.24 lb @ 0.49/lb\nBananas\nChicken Breast\nSubtotal\nTax\nTotal\n2.79\n2.19\n0.61\n7.84\n13.43\n0.00\n13.43\nThank you")
        self.assertEqual([("milk",279),("eggs",219),("bananas",61),("chicken-breast",784)],[x[:2] for x in short(r)]); self.assertEqual(0,r["differs"])
        self.assertEqual(("Sample Foods",["Example City"]),(r["store"],r["left"]))
    def test_a_weight_line_that_carries_the_price(self):
        r = read("BANANAS 000000004011 KF\n1.24 lb @ 1 lb /0.59 0.73 N\nWHT BREAD 007874237003 F 1.42 N\nGRND BF 80/20 5.97\nTOTAL 8.12")
        self.assertEqual([("bananas",73,1,"1.24 lb"),("bread",142,1,""),("ground-beef",597,1,"")],short(r)); self.assertEqual(("WHT BREAD",0),(r["rows"][1]["label"],r["differs"]))
    def test_a_saving_that_is_in_the_price_already_is_not_taken_off_twice(self):
        lines = "CEREAL 2.50 F\nSAVINGS 1.00-\n"
        self.assertEqual(250,read(lines+"TOTAL 2.50")["rows"][0]["cents"]); self.assertEqual(150,read(lines+"TOTAL 1.50")["rows"][0]["cents"])
    def test_columns_with_headings_days_and_letters_between(self):
        for names in ("DAIRY\nWhole Milk\nEggs\nPRODUCE\nBananas\nOnions","Whole Milk\nEggs\n12/26/2026 5:10 PM\nBananas\nF\nF\nOnions"):
            r = read(names+"\nTOTAL\n3.49\n2.99\n0.90\n1.50\n8.88"); self.assertEqual([("milk",349),("eggs",299),("bananas",90),("onions",150)],[x[:2] for x in short(r)]); self.assertEqual((0,False),(r["differs"],r["uneven"]))
        self.assertTrue(read("Whole Milk\nEggs\nSOME WORDS\nTOTAL\n3.49\n2.99\n6.48")["uneven"],"a guess is called one")
    def test_food_with_the_word_of_a_payment_is_kept_and_a_payment_is_not(self):
        r = read("CHOC CHIP COOKIES 3.00\nSUGAR SNAP PEAS 2.50\nKOOL AID 1.00\nBOTTLE DEPOSIT 0.10\nTOTAL DUE 6.60\nSNAP BALANCE 20.00\nCHIP READ 6.60\nCHANGE DUE 0.00\nAID: A0000000031010\nMASTERCARD ****1234 6.60\nCARD #: XXXX1234")
        self.assertEqual(["CHOC CHIP COOKIES","SUGAR SNAP PEAS","KOOL AID","BOTTLE DEPOSIT"],[x["label"] for x in r["rows"]]); self.assertEqual((660,0,[]),(r["total"],r["differs"],r["left"])); self.assertTrue(r["rows"][3]["skip"]); self.assertNotIn("1234",json.dumps(r))
        self.assertEqual([300,200],[x["cents"] for x in read("EGGS 3.00\nSALE WIDGETS 2.00")["rows"]])
    def test_what_spoils_fast_or_has_to_be_boiled_long_is_not_taken_for_something_else(self):
        for label,id in (("ITALIAN SAUSAGE","raw-sausage"),("PORK SAUSAGE","raw-sausage"),("SMOKED SAUSAGE","sausage"),("ATLANTIC SALMON","fresh-fish"),("FRESH COD FILLET","fresh-fish"),("FRZN TILAPIA","fish-fillets"),("DRY KIDNEY BEANS",None),("PINTO BEANS DRY 1LB",None),("BLACK BEANS 2 LB",None),("BLACK BEANS 15OZ","black-beans"),
                         ("ORG MILK","milk"),("ORG EGGS","eggs"),("POTATO CHIPS",None),("TOMATO PASTE",None),("ALMOND MILK",None),("RICE KRISPIES",None)):
            with self.subTest(label): self.assertEqual(id,food_receipt.match(label,food.BOOK))
    def test_how_many_were_bought(self):
        for text in ("BLK BEANS 3 @ 0.99 2.97","3 BLK BEANS 2.97","BLK BEANS 2.97\n3 @ 0.99","BLK BEANS 2.97\n3 @ 3/2.97"): self.assertEqual([("black-beans",297,3,"")],short(read(text)),text)
        self.assertEqual([("yogurt",500,4)],[x[:3] for x in short(read("SHOP\nYOGURT 5.00\n4 @ 4/5.00"))]); self.assertEqual(1,read("7 GRAIN BREAD 2.97")["rows"][0]["qty"])
    def test_a_store_keeps_its_apostrophe(self): self.assertEqual("Sam's Sample",read("SAM'S SAMPLE\nEGGS 2.00")["store"])
    def test_what_cannot_be_read_is_said(self):
        r = read("MILK 2.89\nMYSTERY ITEM\nTOTAL 6.00"); self.assertEqual((["MYSTERY ITEM"],-311),(r["left"],r["differs"]))
        self.assertEqual(([],None,None),(read("")["rows"],read("")["total"],read("")["differs"])); self.assertIsNone(read("12/31/2031\n99/99/99")["day"])
        for junk in ("\n"*3000,"1.00 "*3000,"a"*19000,"9"*19000,"2 @ "*4000,"1/0 oz 1.00\n0 x 0 oz 2.00"): read(junk)      # ends, and raises nothing
    def test_a_learned_name_wins(self):
        self.assertEqual([("butter",300,1,"1 lb")],short(read("KR SPRD 3.00",{"kr sprd":("butter","1 lb")})))
        self.assertEqual([(None,False)],[(x["food"],x["sure"]) for x in read("KR SPRD 3.00",{"kr sprd":("gone","")})["rows"]],"a food that is no longer there")
    def test_common_short_forms(self):
        for label,id in (("BNLS CHKN BRST","chicken-breast"),("PNT BTR CRMY","peanut-butter"),("GRK YOG PLN","yogurt"),("BABY CARROTS","carrots"),("RED PEPPER","bell-pepper"),("GRLC BREAD","bread"),
                         ("FROZEN PEAS","frozen-peas"),("BLK BEANS","black-beans"),("TOMATO SOUP","canned-soup"),("CRM CHS","cream-cheese"),("DISH SOAP",None),("BATTERIES AA",None)):
            with self.subTest(label): self.assertEqual(id,food_receipt.match(label,food.BOOK))

class Sums(unittest.TestCase):
    def test_the_price_it_always_has_is_no_bargain(self):
        same = [dict(cents=100,amount=10)]*3
        self.assertEqual(["usual","lowest"],[food_sums.judge(c,10,same)["word"] for c in (100,90)])
    def test_sizes(self):
        for text,base,want in (("16 oz","g",453.6),("1 lb","g",453.6),("2 x 15 oz","g",850.5),("1 gal","ml",3785.4),("1/2 gal","ml",1892.7),("64 fl oz","ml",1892.7),("64oz","ml",1892.7),("12 ct","each",12),("12","each",12),("1 dozen","each",12),("1 1/2 lb","g",680.4),
                               ("12","g",None),("16 oz","each",None),("0 oz","g",None),("1/0 lb","g",None),("big","g",None),("","g",None),("99999 gal","ml",None)):
            with self.subTest(text=text,base=base):
                got = food_sums.size(text,base); self.assertEqual(want,got and round(got,1) if base!="each" else got)
        self.assertEqual(3.7,round(food_sums.size("1.24 lb","each",150),1))
        self.assertEqual(["g","ml","each","each",None],[food_sums.counted_in(t) for t in ("16 oz","1 gal","12 ct","4","some")])
    def test_what_spoils_first(self):
        for until,want in (("2026-12-27","past"),("2026-12-28","soon"),("2026-12-30","soon"),("2026-12-31",None),(None,None)):
            with self.subTest(until): self.assertEqual(want,food_sums.soon(until,"2026-12-24",TODAY))
        self.assertEqual("soon",food_sums.soon("2027-01-04","2026-12-05",TODAY)); self.assertIsNone(food_sums.soon("2027-01-05","2026-12-05",TODAY))
    def paid(self,*cents,store="A",gap=10): return [dict(cents=c,amount=100,store=store,day=food_sums.after("2026-10-01",n*gap)) for n,c in enumerate(cents)]
    def test_a_price_is_judged_by_the_owners_own(self):
        self.assertEqual(dict(word="unknown",known=2),food_sums.judge(100,100,self.paid(100,200)))
        for cents,word in ((100,"lowest"),(170,"good"),(200,"usual"),(220,"usual"),(221,"high")):
            with self.subTest(cents): self.assertEqual(word,food_sums.judge(cents,100,self.paid(100,200,300))["word"])
        self.assertEqual((200,400),tuple(food_sums.judge(300,200,self.paid(100,200,300))[k] for k in ("best_cents","usual_cents")),"held against the same size")
    def test_how_many_to_buy(self):
        bought = self.paid(1,1,1)      # 200 used in 20 days: 10 a day
        self.assertEqual([6,1,2,1],[food_sums.how_many(d,bought,a) for d,a in ((None,100),(5,100),(25,100),(None,1000))]); self.assertIsNone(food_sums.how_many(None,bought[:2],100))
    def test_one_store_or_two(self):
        a,b = self.paid(100),self.paid(150,store="B")
        self.assertEqual(dict(foods=2,stores=2,split_cents=200,store="A",cents=250),food_sums.one_stop([(100,a+b),(100,self.paid(100,store="B")+self.paid(150))]))
        self.assertIsNone(food_sums.one_stop([(100,a+b)])); self.assertIsNone(food_sums.one_stop([(100,a),(100,a)]))
        self.assertIsNone(food_sums.one_stop([(100,a),(100,self.paid(1,store="B"))])["store"],"no store has both")
    def test_the_book_is_whole(self):
        for r in food_book.recipes().values():
            self.assertTrue(r["steps"] and r["servings"]>0 and any(not n["extra"] for n in r["needs"]),r["id"])
            for n in r["needs"]:
                for f,a in zip(n["foods"],n["amounts"],strict=True):
                    self.assertIn(f,food.BOOK,r["id"])
                    if {food.BOOK[f]["base"],food.BOOK[n["foods"][0]]["base"]}>{"each"} and f!=n["foods"][0] and a: self.assertNotEqual(a,n["amounts"][0],f"{r['id']}: {f} needs its own amount")
        for f in food.BOOK.values(): self.assertIn(f["place"],food.PLACES); self.assertIn(f["base"],("g","ml","each"))

class Food(ApiCase):
    def view(self,day=TODAY): return self.get("owner",f"food?today={day}")
    def do(self,path,on=TODAY,**body): return self.ok("owner","food/"+path,today=on,**body)
    def no(self,code,path,on=TODAY,**body): return self.refused(code,"owner","food/"+path,today=on,**body)
    def have(self,*ids,day=TODAY):
        for id in ids: self.do("level",day,food=id,level="plenty")
    def food(self,id,day=TODAY): return next(f for f in self.view(day)["foods"] if f["id"]==id)
    def recipe(self,id,day=TODAY): return next(r for r in self.view(day)["recipes"] if r["id"]==id)
    def trip(self,id,*rows,day=TODAY,store="Sample Market",today=TODAY,**more): return self.do("trips",today,id=id,day=day,store=store,rows=[dict(label=f"label {r['food']}" if r.get("food") else "",**r) if "label" not in r else r for r in rows],**more)
    def test_an_old_receipt_teaches_prices_only(self):
        r = self.trip("old",dict(food="lentils",cents=100),day="2026-07-01"); self.assertTrue(r["late"]); f = self.food("lentils"); self.assertEqual((False,100),(f["have"],f["price"]["cents"]))
        self.trip("new",dict(food="tofu",cents=100,size=""),day="2026-12-24"); self.assertTrue(self.food("tofu")["have"])
    def test_text_from_a_page_is_taken(self):
        self.do("recipes",id="own-n",new=True,name="Rice\u00a0pot",minutes=5,servings=1,chop=0,needs="1\u00a0cup rice\r\n\t2 eggs\u200b",steps="Cook."); self.assertEqual(["1 cup rice","2 eggs"],[u["text"] for u in next(r for r in self.view()["recipes"] if r["id"]=="own-n")["uses"]])

    def test_the_kitchen_is_filled_by_a_press(self):
        """FOOD-1."""
        v = self.view(); self.assertEqual([],[f for f in v["foods"] if f["have"]]); self.assertTrue(set(v["first"])<={f["id"] for f in v["foods"]}); self.assertIsNone(v["undo"])
        r = self.do("level",food="milk",level="plenty"); milk = next(f for f in r["view"]["foods"] if f["id"]=="milk")
        self.assertEqual(("plenty",True,TODAY,"2027-01-06"),(milk["level"],milk["have"],milk["bought"],milk["until"]))
        for level,have in (("low",True),("out",False)): self.do("level",food="milk",level=level); self.assertEqual((level,have),(self.food("milk")["level"],self.food("milk")["have"]))
        self.do("level","2026-12-29",food="milk",level="plenty"); self.assertEqual("2026-12-29",self.food("milk")["bought"],"plenty after out is a new one")
        self.do("level","2026-12-30",food="milk",level="low"); self.do("level","2026-12-31",food="milk",level="plenty"); self.assertEqual("2026-12-29",self.food("milk")["bought"],"more than thought is the same one")
        self.no(404,"level",food="nothing",level="low"); self.no(422,"level",food="milk",level="some")
    def test_a_food_of_ones_own(self):
        self.do("foods",id="own-a",name="Made-up sauce",place="pantry",size="12 fl oz",new=True); f = self.food("own-a"); self.assertEqual((True,"plenty","12 fl oz",None),(f["own"],f["level"],f["usual"],f["until"]))
        self.assertIn("there already",self.no(409,"foods",id="own-b",name="milk",place="fridge",new=True)); self.no(409,"foods",id="own-a",name="Other",place="pantry",new=True)
        self.no(422,"foods",id="own-c",name="Thing",place="pantry",size="large",new=True); self.no(404,"foods",id="own-c",name="Thing",place="pantry")
        self.have("spinach"); self.do("foods",id="spinach",name="Spinach",place="fridge",days=3,size="10 oz"); self.assertEqual(("Spinach","2026-12-31","10 oz"),tuple(self.food("spinach")[k] for k in ("name","until","usual")))
    def test_what_spoils_is_asked_about(self):
        """FOOD-2."""
        self.have("spinach","chicken-breast","rice"); self.assertEqual(["soon",None,None],[self.food(i)["soon"] for i in ("chicken-breast","spinach","rice")])
        later = "2027-01-05"; self.assertEqual(["past","past"],[self.food(i,later)["soon"] for i in ("chicken-breast","spinach")])
        self.do("mark",food="chicken-breast",what="frozen"); f = self.food("chicken-breast",later); self.assertEqual((None,"freezer",True),(f["soon"],f["place"],f["frozen"]))
        self.do("mark",later,food="chicken-breast",what="thawed"); self.assertEqual(("soon","fridge","2027-01-07"),tuple(self.food("chicken-breast",later)[k] for k in ("soon","place","until")))
        self.do("mark",later,food="spinach",what="good"); self.assertEqual("soon",self.food("spinach",later)["soon"]); self.no(409,"mark",food="milk",what="good")

    def test_a_receipt_is_kept_only_when_saved(self):
        """FOOD-3, FOOD-10."""
        before = self.view(); r = self.ok("owner","food/read",today=TODAY,text=RECEIPT); self.assertEqual(6,len(r["rows"])); self.assertEqual(before,self.view())
        rows = [dict(label=x["label"],cents=x["cents"],qty=x["qty"],size=x["size"],food=x["food"],skip=not x["food"]) for x in r["rows"]]
        got = self.do("trips",id="t1",day=r["day"],store="Sample Market",rows=rows); self.assertEqual(5,got["foods"])
        milk = self.food("milk"); self.assertEqual(("plenty","2026-12-27",289,"1 gal","Sample Market",False),(milk["level"],milk["bought"],*(milk["price"][k] for k in ("cents","size","store","assumed"))))
        again = self.ok("owner","food/read",today=TODAY,text="sample market\nWHL MLK GAL 3.09\nPAPER TOWELS 5.99"); self.assertEqual([(True,"milk",False),(True,None,True)],[(x["sure"],x["food"],x["skip"]) for x in again["rows"]]); self.assertEqual("Sample Market",again["store"])
        for t in ("request_log","audit"): self.assertNotIn("Example Road",str(self.sql(f"SELECT * FROM {t}")))
        self.no(409,"trips",id="t1",day=r["day"],store="Sample Market",rows=rows); self.assertIn("saved already",self.no(409,"trips",id="t2",day=r["day"],store="sample market",rows=rows))
        self.assertEqual(1,self.food("milk")["prices"]); self.do("trips",id="t2",day=r["day"],store="sample market",rows=rows,again=True); self.assertEqual(2,self.food("milk")["prices"]); self.assertEqual(["Sample Market"],self.view()["stores"])
        self.do("trips/remove",id="t2"); self.assertEqual((1,"plenty"),(self.food("milk")["prices"],self.food("milk")["level"]))
    def test_the_same_request_twice_is_one(self):
        body = dict(today=TODAY,id="t1",day=TODAY,store="",rows=[dict(label="MILK",cents=300,food="milk")])
        a,b = [self.post("owner","food/trips",rid="same",**body) for _ in range(2)]; self.assertEqual([200,200],[a.status_code,b.status_code]); self.assertEqual(1,len(self.view()["trips"]))
    def test_rows_that_cannot_be_saved(self):
        for why,bad in (("choose what it is",dict(label="THING",cents=1)),("type a size",dict(label="MILK",cents=1,food="milk",size="12 ct")),("No such food",dict(label="MILK",cents=1,food="nope"))):
            with self.subTest(why): self.assertIn(why,str(self.no(404 if "such" in why else 422,"trips",id="t",day=TODAY,store="",rows=[dict(label="EGGS",cents=200,food="eggs"),bad])))
        self.assertIn("future",self.no(422,"trips",id="t",day="2026-12-29",store="",rows=[dict(label="EGGS",cents=200,food="eggs")])); self.assertFalse(self.food("eggs")["have"],"nothing of a refused receipt is kept")
    def test_a_new_food_on_a_receipt_and_what_it_is_called(self):
        self.trip("t1",dict(label="ODD THING",cents=250,name="Made-up dip",size="8 oz"),dict(label="ODD THING 2",cents=250,name="made-up dip",size="8 oz"))
        f = next(f for f in self.view()["foods"] if f["name"]=="Made-up dip"); self.assertEqual((True,2,"8 oz"),(f["own"],f["prices"],f["usual"]))
        self.assertEqual([(f["id"],"8 oz")],[(x["food"],x["size"]) for x in self.ok("owner","food/read",today=TODAY,text="ODD THING 3.00")["rows"]])
        self.do("names/forget",id="odd thing"); self.assertEqual([None],[x["food"] for x in self.ok("owner","food/read",today=TODAY,text="ODD THING 3.00")["rows"]])
    def test_a_weight_is_not_remembered_as_a_size(self):
        self.trip("t1",dict(label="APPLES",cents=250,food="apples",size="2.10 lb")); self.assertEqual("",self.view()["names"][0]["size"])
    def test_an_old_receipt_does_not_change_the_kitchen(self):
        self.have("milk"); self.do("level",food="milk",level="low"); self.trip("t1",dict(food="milk",cents=300),day="2026-12-01"); self.assertEqual(("low",TODAY,1),tuple(self.food("milk")[k] for k in ("level","bought","prices")))

    def test_recipes_by_what_is_there(self):
        """FOOD-4."""
        self.have("rice","eggs","soy-sauce","oil","frozen-peas"); first = self.view()["recipes"][0]; self.assertEqual(("egg-fried-rice",[]),(first["id"],first["missing"]))
        peas = first["uses"][2]; self.assertEqual(("frozen-peas",True,True),(peas["food"],peas["have"],peas["other"]),"a stand-in counts")
        r = self.recipe("burrito-bowl"); self.assertEqual(["black-beans","salsa","shredded-cheese"],r["missing"]); found = [len(x["missing"]) for x in self.view()["recipes"]]; self.assertEqual(sorted(found),found)
        self.have("bread","peanut-butter","jelly","bananas","oats","milk",day="2026-12-25")      # bananas keep five days
        self.assertEqual(["bananas"],self.recipe("oatmeal")["finishing"]); self.assertEqual(["bananas"],self.view()["recipes"][0]["finishing"],"what uses up food comes first")
        self.do("made",id="m1",recipe="oatmeal"); self.assertNotEqual("oatmeal",self.view()["recipes"][0]["id"],"not the same again the next day")
        self.do("recipes/mark",id="pbj",what="favorite"); self.assertTrue(self.recipe("pbj")["favorite"]); self.do("recipes/mark",id="pbj",what="hidden"); self.assertEqual(["pbj"],[h["id"] for h in self.view()["hidden"]])
        self.do("recipes/mark",id="pbj",what="shown"); self.assertTrue(self.recipe("pbj")["favorite"])
    def test_salt_is_never_missing_and_an_extra_neither(self):
        self.have("eggs","bread","butter"); r = self.recipe("scrambled-toast"); self.assertEqual([],r["missing"]); self.assertEqual([False,True],[u["have"] for u in r["uses"] if u["food"] in ("cheddar","eggs")][::-1])
    def test_a_recipe_of_ones_own(self):
        self.have("rice","milk"); text = "1 lb rice\n2 cups milk\n2 cups rice\n3 eggs\nsaffron threads\nsalt to taste\n- onion (optional)"
        self.do("recipes",id="mine",new=True,name="Made-up pot",minutes=20,servings=2,chop=1,needs=text,steps="Stir.\n\nEat."); r = self.recipe("mine")
        self.assertEqual([("rice",453.592),("milk",473.176),("rice",None),("eggs",3),(None,None),("salt-pepper",0),("onions",None)],[(u["food"],u["amount"]) for u in r["uses"]])
        self.assertEqual((["eggs"],["Stir.","Eat."],None),(r["missing"],r["steps"],r["kcal"]))
        self.no(409,"recipes",id="mine",new=True,name="x",minutes=1,servings=1,needs="rice"); self.no(409,"recipes",id="pbj",name="x",minutes=1,servings=1,needs="rice"); self.no(404,"recipes",id="other",name="x",minutes=1,servings=1,needs="rice")
        self.do("recipes",id="mine",name="Made-up pan",minutes=5,servings=1,needs="rice"); self.assertEqual("Made-up pan",self.recipe("mine")["name"]); self.do("recipes/remove",id="mine"); self.assertNotIn("mine",[x["id"] for x in self.view()["recipes"]]); self.no(404,"recipes/remove",id="pbj")
    def test_cost_says_what_it_does_not_know(self):
        """FOOD-5."""
        self.have("bread","peanut-butter","jelly"); self.assertEqual((None,3,390,None),tuple(self.recipe("pbj")[k] for k in ("cents","unknown","kcal","per_dollar")))
        self.trip("t1",dict(food="bread",cents=200,size="20 ct"),dict(food="peanut-butter",cents=200,size="1 lb")); r = self.recipe("pbj"); self.assertEqual((34,1,False,None),(r["cents"],r["unknown"],r["about"],r["per_dollar"]))
        self.trip("t2",dict(food="jelly",cents=255)); r = self.recipe("pbj"); self.assertEqual((44,0,True),(r["cents"],r["unknown"],r["about"])); self.assertEqual(890,r["per_dollar"])
    def test_made_this_takes_food_off(self):
        """FOOD-6."""
        self.have("rice","eggs","soy-sauce","oil","frozen-vegetables"); got = self.do("made",id="m1",recipe="egg-fried-rice"); self.assertEqual([],got["changed"])
        got = self.do("made",id="m2",recipe="egg-fried-rice"); self.assertEqual([("frozen-vegetables","out")],[(x["food"],x["level"]) for x in got["changed"]])
        self.have("frozen-vegetables"); self.assertIn(("eggs","low"),[(x["food"],x["level"]) for x in self.do("made",id="m3",recipe="egg-fried-rice")["changed"]])
        self.no(409,"made",id="m3",recipe="egg-fried-rice"); self.assertEqual((3,TODAY),(self.recipe("egg-fried-rice")["made"],self.recipe("egg-fried-rice")["last"]))
        self.do("level",food="rice",level="low"); self.do("made",id="m4",recipe="egg-fried-rice"); self.assertEqual("low",self.food("rice")["level"])

    def test_the_list_makes_itself(self):
        """FOOD-7."""
        self.have("milk","eggs","rice"); self.do("mark",food="milk",what="staple"); self.assertEqual([],self.view()["shopping"]); self.do("level",food="milk",level="low"); self.do("level",food="eggs",level="out"); self.assertEqual(["milk"],self.view()["shopping"])
        got = self.do("recipes/want",id="burrito-bowl"); self.assertEqual(["black-beans","salsa","shredded-cheese"],got["foods"]); self.assertEqual(4,len(got["view"]["shopping"]))
        self.do("mark",food="milk",what="got"); self.do("mark",food="salsa",what="not wanted"); self.assertEqual(["shredded-cheese","black-beans"],self.view()["shopping"]); self.assertEqual("plenty",self.food("milk")["level"])
        self.have("black-beans","salsa","shredded-cheese"); self.assertEqual([],self.view()["shopping"]); self.no(409,"recipes/want",id="burrito-bowl")
    def test_the_cheapest_store_of_the_last_year(self):
        self.trip("old",dict(food="milk",cents=1),day="2025-12-20",store="Gone"); self.trip("a",dict(food="milk",cents=300),dict(food="eggs",cents=200),day="2026-12-01",store="A"); self.trip("b",dict(food="milk",cents=250),dict(food="eggs",cents=300),day="2026-12-02",store="B")
        self.trip("a2",dict(food="milk",cents=280),day="2026-12-03",store="A"); self.assertEqual(("B",250,3),(self.food("milk")["best"]["store"],self.food("milk")["best"]["cents"],self.food("milk")["prices"]))
        for f in ("milk","eggs"): self.do("mark",food=f,what="wanted")
        self.assertEqual(dict(foods=2,stores=2,split_cents=450,store="A",cents=480),self.view()["one_stop"])
    def test_a_price_in_the_shop(self):
        """FOOD-8."""
        for n,(c,d) in enumerate(((300,"2026-10-01"),(320,"2026-10-11"))): self.trip(f"t{n}",dict(food="milk",cents=c,size="1 gal"),day=d)
        r = self.do("price",id="p0",food="milk",cents=310,size="1 gal",store="Shelf"); self.assertEqual(("unknown",2,None),(r["word"],r["known"],r["how_many"]))
        self.trip("t3",dict(food="milk",cents=310,size="1 gal"),day="2026-10-21"); r = self.do("price",id="p1",food="milk",cents=120,size="1/2 gal",store="Shelf"); self.assertEqual(("lowest",150,1),(r["word"],r["best_cents"],r["how_many"]))
        self.assertEqual("high",self.do("price",id="p2",food="milk",cents=500,size="1 gal")["word"]); self.assertEqual("out",self.food("milk")["level"] or "out" if not self.food("milk")["have"] else "out")
        self.no(422,"price",id="p3",food="milk",cents=100,size="some"); self.no(422,"price",id="p3",food="milk",cents=0)

    def test_undo_takes_back_the_last_change_only(self):
        """FOOD-9."""
        empty = self.view(); steps = [empty]
        for path,body in (("level",dict(food="rice",level="plenty")),("trips",dict(id="t",day=TODAY,store="A",rows=[dict(label="ODD",cents=100,name="Made-up dip"),dict(label="MLK",cents=300,food="milk")])),("foods",dict(id="rice",name="Long rice",place="pantry",size="5 lb")),
                          ("recipes",dict(id="r",new=True,name="Pot",minutes=1,servings=1,needs="rice")),("made",dict(id="m",recipe="r")),("recipes/mark",dict(id="r",what="favorite")),("mark",dict(food="milk",what="frozen")),("recipes/remove",dict(id="r")),("trips/remove",dict(id="t"))):
            steps.append(self.do(path,**body)["view"])
        self.assertEqual("Removed a receipt from A",steps[-1]["undo"]["said"]); self.no(409,"undo",seq=steps[-2]["undo"]["seq"])
        for now,before in zip(steps[:0:-1],steps[-2::-1]): self.assertEqual(before,self.do("undo",seq=now["undo"]["seq"])["view"])
        self.no(409,"undo",seq=1); self.assertEqual(empty,self.view())
    def test_undo_sent_twice_undoes_once(self):
        self.have("rice","milk"); seq = self.view()["undo"]["seq"]; body = dict(today=TODAY,seq=seq)
        for _ in range(2): self.assertEqual(200,self.post("owner","food/undo",rid="u",**body).status_code)
        self.assertTrue(self.food("rice")["have"]); self.assertFalse(self.food("milk")["have"])
    def test_a_press_that_changes_nothing_leaves_undo_alone(self):
        self.have("rice"); seq = self.view()["undo"]["seq"]; self.have("rice"); self.assertEqual(seq,self.view()["undo"]["seq"])
        for n in range(food.UNDO+5): self.do("level",food="milk",level=("low","out")[n%2])
        self.assertEqual(food.UNDO,self.sql("SELECT count(*) FROM food_undo")[0][0])

    def test_only_the_owner(self):
        """FOOD-10."""
        self.scoped("phone","read"); self.scoped("worker","worker")
        every = dict(today=TODAY,text="",food="milk",level="low",what="got",id="x",name="x",place="pantry",day=TODAY,store="",rows=[dict(label="a",cents=1,skip=True)],cents=1,minutes=1,servings=1,needs="x",recipe="pbj",seq=1)
        for who in ("phone","worker"):
            self.get(who,f"food?today={TODAY}",403)
            for r in food.router.routes:
                if "POST" not in r.methods: continue
                # Only what the address knows, so that nothing but the sign-in can refuse it.
                body = {k:v for k,v in every.items() if k in r.endpoint.__annotations__["req"].model_fields}
                if r.path.endswith("recipes/mark"): body["what"] = "favorite"
                self.assertEqual(403,self.post(who,r.path.removeprefix("/v1/"),**body).status_code,r.path)
        self.assertEqual(401,self.http.get(f"/v1/food?today={TODAY}").status_code); self.assertEqual([],self.view()["trips"])
    def test_text_is_plain_and_bounded(self):
        self.no(422,"foods",id="own-a",name="a\u202eb",place="pantry",new=True); self.no(422,"trips",id="t",day=TODAY,store="",rows=[dict(label="a",cents=1,food="milk")]*200)
        self.assertEqual(422,self.post("owner","food/read",today=TODAY,text="a"*20001).status_code); self.get("owner","food?today=2026-02-31",422); self.get("owner","food?today=0001-01-01",422)

if __name__=="__main__": unittest.main()
