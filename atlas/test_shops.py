"""SHOP-01: the shops, one list with Food's, and prices paid. Every shop, price and bank entry here is made up."""
import json, unittest
from unittest.mock import patch
from api_case import ApiCase, lasting
import shops, ledger_shape, test_ledger_edit

TODAY = "2026-12-28"

class Case(ApiCase):
    def send(self,path,code=200,rid=None,**body):
        r = self.post("owner",path,rid=rid,today=TODAY,**body)
        self.assertEqual(code,r.status_code,r.text)
        return r.json() if code==200 else r.json()["detail"]
    def view(self): return self.get("owner","shops?today="+TODAY)
    def shop(self,id,name,**more): return self.send("shops/shop",id=id,new=True,name=name,kind="local",**more)
    def paid(self,id,store,rows,day=TODAY): return self.send("shops/prices",id=id,day=day,store=store,rows=[dict(name=n,cents=c,size=s) for n,c,s in rows])

class Shops(Case):
    def test_a_shop(self):
        """SHOP-1."""
        self.shop("a","Sample Depot",good_for="Made-up tools",link="https://shop.example.com/",search="https://shop.example.com/find?q=zzz&in=all",notes="1 Example Road")
        s = self.view()["shops"][0]
        self.assertEqual(("local","Made-up tools","https://shop.example.com/find?q={q}&in=all"),(s["kind"],s["good_for"],s["search"]))
        for bad in ("http://shop.example.com","javascript:alert(1)","https://user:word@shop.example.com","https://shop","https://shop.example.com/a b",'https://shop.example.com/"'):
            self.assertIn("https://",self.send("shops/shop",422,id="b",new=True,name="Other",kind="online",link=bad),bad)
        self.assertIn("zzz",self.send("shops/shop",422,id="b",new=True,name="Other",kind="online",search="https://shop.example.com/find"))
        self.assertIn("https://",self.send("shops/shop",422,id="b",new=True,name="Other",kind="online",search="https://{q}.example.com/"))
        self.assertIn("there already",self.send("shops/shop",409,id="b",new=True,name="sample depot",kind="online"))
        self.paid("p","sample depot",[("Made-up tape",199,"")])
        self.send("shops/items",id="i",name="Made-up tape",shop="a")
        self.send("shops/shop",id="a",new=False,name="Sample Yard",kind="online")
        self.assertEqual("Sample Yard",self.view()["things"][0]["last"]["store"],"A price follows the shop's new name")
        self.send("shops/shop/remove",id="a")
        v = self.view(); self.assertEqual(([],""),(v["shops"],v["items"][0]["shop"])); self.assertEqual("Sample Yard",v["items"][0]["price"]["last"]["store"])

    def test_links_no_browser_can_read(self):
        """SHOP-1."""
        for bad in ("https://shop.example.com:99999/","https://shop.example.com:abc/","https://1.2.3.999/","https://a|b.example.com/","https://a%zz.example.com/","https://[x.y","https://[::1.2]/"):
            self.assertIn("https://",self.send("shops/shop",422,id="b",new=True,name="Other",kind="online",link=bad),bad)
        self.shop("a","Sample Depot",link="https://shop.example.com:8443/x")

    def test_renaming_leaves_foods_rows_alone(self):
        self.paid("p","sample depot",[("Milk",300,"1 gal"),("Made-up tape",100,"")]); self.shop("a","Sample Depot")
        self.send("food/mark",food="milk",what="wanted"); before = self.sql("SELECT * FROM food_prices")
        self.send("shops/shop",id="a",new=False,name="Sample Yard",kind="local")
        v = self.view(); self.assertEqual(("a","Sample Yard"),(v["food"][0]["shop"],v["food"][0]["price"]["last"]["store"]))
        self.assertEqual("Sample Yard",v["things"][0]["last"]["store"]); self.assertEqual(before,self.sql("SELECT * FROM food_prices"))

    def test_a_thing_food_learns_later_stands_once(self):
        """SHOP-2."""
        self.send("shops/items",id="i",name="Made-up chips")
        self.send("food/foods",id="own-c",new=True,name="Made-up chips",place="pantry"); self.send("food/mark",food="own-c",what="wanted")
        v = self.view(); self.assertEqual(([],[("own-c","i")]),(v["items"],[(f["id"],f["item"]) for f in v["food"]]))

    def test_foods_undo_keeps_a_price_readable(self):
        self.send("food/foods",id="own-c",new=True,name="Made-up chips",place="pantry")
        self.paid("p","North",[("Made-up chips",100,"")])
        seq = self.get("owner","food?today="+TODAY)["undo"]["seq"]
        self.assertIn("price was kept",self.send("food/undo",409,seq=seq))
        self.send("shops/undo",seq=self.view()["undo"]["seq"]); self.send("food/undo",seq=seq)
        self.assertIsNone(self.view()["food_undo"])

    def test_foods_undo_of_a_built_in_food_stays(self):
        self.paid("p","North",[("Milk",300,"1 gal")]); self.send("food/foods",id="milk",name="Milk",place="freezer")
        self.send("food/undo",seq=self.get("owner","food?today="+TODAY)["undo"]["seq"])

    def test_cheapest_after_a_rename(self):
        """SHOP-4."""
        self.shop("a","Old Mart"); self.paid("p","Old Mart",[("Milk",200,"1 gal")],day="2026-11-01")
        self.send("shops/shop",id="a",new=False,name="New Mart",kind="local")
        self.paid("q","old mart",[("Milk",500,"1 gal")]); self.paid("r","Depot",[("Milk",400,"1 gal")])
        self.send("food/mark",food="milk",what="wanted")
        price = self.view()["food"][0]["price"]
        self.assertEqual((400,"Depot"),(price["best"]["cents"],price["best"]["store"]))
        self.assertNotIn("old mart",[s.casefold() for s in self.view()["stores"]])
        self.send("shops/place",id="milk",food=True,shop=""); self.assertEqual("",self.view()["food"][0]["shop"],"No shop stays no shop")

    def test_one_list_with_food(self):
        """SHOP-2."""
        self.shop("a","Sample Market")
        self.assertIn("It goes on Food's list",self.send("shops/items",409,id="i",name="MILK"))
        self.send("food/mark",food="milk",what="wanted")
        self.assertEqual([("milk","")],[(f["id"],f["shop"]) for f in self.view()["food"]])
        self.send("shops/place",id="milk",food=True,shop="a"); v = self.view()
        self.assertEqual([("milk","a")],[(f["id"],f["shop"]) for f in v["food"]]); self.assertEqual([],v["items"])
        self.send("food/have",food="milk",have=True)
        self.assertEqual([],self.view()["food"],"Ticked in Food, gone here")
        self.send("food/mark",food="milk",what="wanted"); self.send("shops/place",id="milk",food=True,shop="")
        self.assertEqual("",self.view()["food"][0]["shop"])
        # Without a say of its own a food stands under the shop it was cheapest at.
        self.send("food/have",food="milk",have=True); self.send("food/mark",food="eggs",what="wanted")
        self.paid("p","sample market",[("Eggs",300,"12")])
        v = self.view(); self.assertEqual("a",v["food"][0]["shop"]); self.assertEqual(("Sample Market",TODAY),(v["food"][0]["price"]["last"]["store"],v["food"][0]["price"]["last"]["day"]))
        self.assertEqual([],v["things"],"A food's price is kept with Food's and not here")
        self.assertEqual(300,next(f for f in self.get("owner","food?today="+TODAY)["foods"] if f["id"]=="eggs")["price"]["cents"])

    def test_no_request_leaves(self):
        """SHOP-3."""
        with patch("socket.socket.connect",side_effect=AssertionError("A request left")), patch("socket.getaddrinfo",side_effect=AssertionError("A name was looked up")):
            self.shop("a","Sample Depot",link="https://shop.example.com/",search="https://shop.example.com/?q=zzz")
            self.send("shops/items",id="i",name="Made-up tape",shop="a"); self.view()

    def test_cheapest_compares_like_with_like(self):
        """SHOP-4."""
        self.paid("a","North",[("Widget soap",500,"16 oz")],day="2026-10-01")
        self.paid("b","South",[("Widget soap",700,"32 oz")],day="2026-11-01")
        self.paid("c","East",[("Widget soap",100,"")],day="2026-11-02")
        self.paid("d","Old",[("Widget soap",1,"16 oz")],day="2025-01-01")
        self.paid("e","North",[("widget  SOAP",600,"16 oz")],day="2026-12-01")
        t = self.view()["things"][0]
        self.assertEqual((600,"North","2026-12-01"),(t["last"]["cents"],t["last"]["store"],t["last"]["day"]))
        self.assertEqual((700,"South"),(t["best"]["cents"],t["best"]["store"]),"The most for the money, among sizes that can be compared")
        self.assertEqual(5,len(t["rows"]))
        self.paid("f","West",[("Gadget",900,"")],day="2025-01-01")
        self.assertIsNone(next(t for t in self.view()["things"] if t["name"]=="Gadget")["best"])
        self.assertIn("future",self.send("shops/prices",422,id="g",day="2027-06-01",store="N",rows=[dict(name="x",cents=1)]))
        self.send("shops/prices",422,id="g",day=TODAY,store="",rows=[dict(name="x",cents=1)])

    def test_pasted_text_keeps_nothing(self):
        """SHOP-5."""
        self.shop("a","Sample Depot")
        text = "Sample Depot order\n12/27/26\nGIZMO CABLE 6FT 7.99\n2 @ 3.00\nSPARE BULB 6.00\nSUBTOTAL 13.99\nTOTAL 13.99"
        got = self.send("shops/read",text=text)
        self.assertEqual([("GIZMO CABLE 6FT",799),("SPARE BULB",300)],[(r["name"],r["cents"]) for r in got["rows"]])
        self.assertEqual(("Sample Depot","2026-12-27"),(got["store"],got["day"]))
        self.assertEqual([],self.view()["things"])
        self.assertNotIn("GIZMO",lasting(json.dumps(self.sql("SELECT * FROM audit")+self.sql("SELECT * FROM request_log"))))

    def test_spent_this_month(self):
        """SHOP-6."""
        self.shop("a","Paper shop"); self.shop("b","Kites",bank="Kite club"); self.shop("c","Elsewhere")
        self.assertEqual([None,None,None],[s["spent"] for s in self.view()["shops"]],"No entries is unknown, never zero")
        records = test_ledger_edit.records(); rows = records[test_ledger_edit.DATA]["transactions"]
        row = lambda id,text,amount,**more: {id:dict(rows["t1"],id=id,amount=amount,description=text,counterparty=text,**more)}
        # In the older app a positive amount is money out, and a refund is negative.
        rows.update({**row("t3","PAPER SHOP #0012","4.00"),**row("t4","Paper shop refund","-2.00"),**row("t5","Paper shop card payment","90.00"),**row("t6","Paper shop","5.00",date="2026-11-30")})
        records[test_ledger_edit.RULES]["overrides"] = {"t3":"ignore"}
        self.ok("owner","ledger/import",records=ledger_shape.write(records))
        before = self.sql("SELECT * FROM ledger_transactions")
        spent = {s["name"]:s["spent"] for s in self.view()["shops"]}
        self.assertEqual(dict(cents=1050,entries=2),spent["Paper shop"],"12.50 and the refund; not the hidden one, the card payment or last month's")
        self.assertEqual(dict(cents=1250,entries=1),spent["Kites"]); self.assertEqual(dict(cents=0,entries=0),spent["Elsewhere"])
        self.assertEqual(before,self.sql("SELECT * FROM ledger_transactions"))
        records[test_ledger_edit.RULES].update(overrides={"t5":"expense"},rules=[dict(id="r",match="paper shop #",classification="ignore")])
        self.ok("owner","ledger/import",records=ledger_shape.write(records),replace=True)
        self.assertEqual(dict(cents=10050,entries=3),self.view()["shops"][2]["spent"],"The mark counts first, then the rule")

    def test_owner_only_repeats_and_undo(self):
        """SHOP-7."""
        phone = self.scoped("phone","read","task")
        self.get(phone,"shops?today="+TODAY,403)
        self.assertEqual(403,self.post(phone,"shops/items",today=TODAY,id="i",name="x").status_code)
        self.assertEqual(403,self.post(phone,"shops/read",today=TODAY,text="x 1.00").status_code)
        for n in range(2): self.send("shops/items",rid="once",id="i",name="Made-up tape")
        self.assertEqual(1,len(self.view()["items"]))
        self.assertIn("on the list already",self.send("shops/items",409,id="j",name="made-up TAPE"))
        self.paid("p","North",[("Made-up tape",100,""),("Milk",300,"1 gal")])
        self.assertIn("saved already",self.send("shops/prices",409,id="p",day=TODAY,store="North",rows=[dict(name="x",cents=1)]))
        seq = self.view()["undo"]["seq"]; v = self.send("shops/undo",seq=seq)["view"]
        self.assertEqual(([],[]),(v["things"],v["food_prices"])); self.assertEqual("Added Made-up tape to the list",v["undo"]["said"])
        self.assertIn("changed since",self.send("shops/undo",409,seq=seq))
        self.send("shops/items/remove",id="i"); self.assertEqual([],self.view()["items"])
        self.assertEqual(1,len(self.send("shops/undo",seq=self.view()["undo"]["seq"])["view"]["items"]))

if __name__=="__main__": unittest.main()
