"""FIN-07: the owner changes the finance records, can undo it, and a bank sync and a change never undo each other. Everything here is made up."""
import copy, json, shutil, subprocess, unittest
from pathlib import Path
from unittest.mock import patch
from api_case import ApiCase
from test_bank import BankCase, REAL, answer
import bank, ledger_edit, screen, ledger_shape as shape

DATA,RULES,BUDGET = "finance-data","analysis-settings","budget-settings"
def records():
    account = lambda id,**more:{id:dict(dict(id=id,name=f"Made up {id}",institution="Example Bank",type="depository",subtype="checking",currency="USD",ledger="100.00",source="statements"),**more)}
    row = lambda id,text:{id:dict(id=id,accountId="a",date="2026-12-20",amount="12.50",description=text,counterparty=text,category="uncategorized",status="posted")}
    return {DATA:dict(accounts={**account("a"),**account("old",ledger="7.00")},transactions={**row("t1","Paper shop"),**row("t2","Kite club")},
            unsupportedAccounts={"u":dict(id="u",name="Made up thing",source="simplefin")}),
        RULES:dict(rollingDays=30,expenseCategoryOverrides=dict(t2="shopping"),
            runway=dict(monthlyIncome=100,everydayMonthly=20,items=[dict(id="c",name="Room",amount=300,dueDay=5,match="paper room",note="made up",paidFrom="x",matchAmount=True)]),
            manualBills=[dict(id="m",name="Parcel box",amount=12.5,dueDay=31)]),
        BUDGET:dict(monthlySpendLimit=1000,safetyBuffer=50,categoryBudgets=dict(groceries=100))}

class Case(ApiCase):
    def setUp(self):
        super().setUp(); self.ok("owner","ledger/import",records=shape.write(records()))
    def screen(self): return self.get("owner","ledger/screen")
    def files(self): return json.loads(self.get("owner","ledger/records")["records"])
    def edit(self,op,code=200,version=None,rid=None,**more):
        r = self.post("owner","ledger/edit/change",rid=rid,version=version or self.screen()["edit"]["version"],change=json.dumps(dict(op=op,**more)))
        self.assertEqual(code,r.status_code,r.text)
        if code==200:      # LEDGER-1 and EDIT-7: what is held can be laid out and built again without a change
            files = self.files(); self.assertTrue(shape.same(files,shape.build(*shape.lay(files))))
        return r.json().get("detail") if code!=200 else r.json()
    def undo(self,code=200): r = self.post("owner","ledger/edit/undo",version=self.screen()["edit"]["version"]); self.assertEqual(code,r.status_code,r.text); return r.json()

class Changes(Case):
    def test_a_save_that_does_not_come_back_leaves_nothing(self):
        """QUICK-3."""
        before = self.files()
        with patch.object(shape,"differences",lambda *_:["something"]): self.assertIn("unchanged. Nothing was saved",self.edit("row",422,id="t1",category="dining"))
        self.assertEqual(before,self.files()); self.assertIsNone(self.screen()["edit"]["undo"])
    def test_a_transaction(self):
        """EDIT-1."""
        self.edit("row",id="t1",category="dining",kind="ignore")
        rules = self.files()[RULES]; self.assertEqual(("dining","ignore"),(rules["expenseCategoryOverrides"]["t1"],rules["overrides"]["t1"]))
        self.assertEqual("transaction",self.screen()["edit"]["undo"]["what"])
        self.edit("row",id="t1",category="",kind="")
        rules = self.files()[RULES]; self.assertEqual((None,None),(rules["expenseCategoryOverrides"].get("t1"),rules["overrides"].get("t1")))
        self.undo(); self.assertEqual("ignore",self.files()[RULES]["overrides"]["t1"])
        self.assertEqual("shopping",self.files()[RULES]["expenseCategoryOverrides"]["t2"])
        self.assertEqual(0,self.edit("row",id="t1",category="dining")["changed"])
        self.assertIn("no longer",self.edit("row",404,id="gone",kind="ignore"))
        self.assertIn("not one of yours",self.edit("row",422,id="t1",category="nothing"))
        self.edit("row",422,id="t1",kind="free")
    def test_a_rule_for_a_text(self):
        """EDIT-1."""
        self.edit("row",id="t2",category="entertainment",kind="transfer",every="  kite   club ")
        rules = self.files()[RULES]
        self.assertEqual([("kite club","entertainment")],[(r["match"],r["classification"]) for r in rules["expenseCategoryRules"]])
        self.assertEqual([("kite club","transfer")],[(r["match"],r["classification"]) for r in rules["rules"]])
        self.assertNotIn("t2",rules["expenseCategoryOverrides"])
        self.edit("row",id="t1",category="travel",every="paper shop"); self.edit("row",id="t1",category="dining",every="PAPER SHOP")
        self.assertEqual([("PAPER SHOP","dining"),("kite club","entertainment")],[(r["match"],r["classification"]) for r in self.files()[RULES]["expenseCategoryRules"]])
        self.edit("unrule",list="expenseCategoryRules",at=1); self.assertEqual(1,len(self.files()[RULES]["expenseCategoryRules"]))
        self.undo(); self.assertEqual(2,len(self.files()[RULES]["expenseCategoryRules"]))
        self.edit("row",422,id="t1",category="dining",every="ab"); self.edit("unrule",409,list="rules",at=9)
    def test_the_budget(self):
        """EDIT-2."""
        self.edit("budget",limit=123456,categories=dict(dining=2050,groceries=0))
        self.assertEqual(dict(monthlySpendLimit=1234.56,safetyBuffer=50,categoryBudgets=dict(dining=20.5)),self.files()[BUDGET])
        self.assertEqual(0,self.edit("budget",limit=123456,categories=dict(dining=2050,groceries=0))["changed"])
        self.undo(); self.assertEqual(records()[BUDGET],self.files()[BUDGET])
        for bad in (dict(limit=-1),dict(limit=12.5),dict(limit="1"),dict(limit=10**10),dict(categories=dict(dining=1.5))): self.edit("budget",422,**bad)
        self.edit("budget",422,categories=dict(yachts=1))
    def test_a_loan(self):
        """LOANEDIT-1 to LOANEDIT-5."""
        loans = lambda:self.files()[DATA].get("manualLoans",{})
        given = dict(name=" Kite  boat ",lender="Example Lender",rate=6490,cents=500050,asOf="2026-12-01",payment=15000,dueDay=12,match="example lender; kite pay")
        self.edit("loan",item=given); [(id,new)] = loans().items(); made = new.pop("createdAt"); new.pop("updatedAt")
        self.assertEqual(dict(id=id,kind="other",name="Kite boat",lender="Example Lender",apr=6.49,startingBalance=5000.5,balanceAsOf="2026-12-01",monthlyPayment=150,dueDay=12,matchText="example lender, kite pay"),new)
        self.assertEqual("loan",self.screen()["edit"]["undo"]["what"])
        self.assertEqual(0,self.edit("loan",id=id,item=given)["changed"])
        self.edit("loan",id=id,item={**given,"cents":0,"rate":7000,"payment":0,"dueDay":None}); self.assertEqual((0,7,0,None,made),tuple(loans()[id][k] for k in ("startingBalance","apr","monthlyPayment","dueDay","createdAt")))
        self.undo(); self.assertEqual(5000.5,loans()[id]["startingBalance"])
        self.edit("loan",id=id,item=None); self.assertEqual({},loans()); self.undo(); self.assertIn(id,loans()); self.undo(); self.assertEqual({},loans())
        for bad in (dict(name=""),dict(rate=100001),dict(rate=6.5),dict(rate="6"),dict(cents=-1),dict(cents=1.5),dict(asOf=""),dict(asOf="2026-02-30"),dict(asOf="2999-01-01"),dict(payment=-1),dict(dueDay=0),dict(dueDay=32),dict(match="ab"),dict(match="fine, x"),dict(name="a\u0000b"),dict(kind="auto")):
            self.edit("loan",422,item={**given,**bad})
        self.assertEqual({},loans()); self.edit("loan",409,id="gone",item=given); self.edit("loan",409,id="gone",item=None); self.assertIn("nothing to add",self.edit("loan",422))
    def test_a_loan_of_the_older_app(self):
        """LOANEDIT-2 and LOANEDIT-4: what the page does not show stays, and another copy is refused."""
        old = dict(id="x",name="Barn",lender="",kind="auto",apr="6.5",originalPrincipal=9000,startingBalance="400.00",balanceAsOf="2026-08-01",monthlyPayment="",dueDay="",matchText="barn lender",accountId="a",createdAt="2026-01-01")
        files = records(); files[DATA]["manualLoans"] = {"x":old}; self.ok("owner","ledger/import",records=shape.write(files),replace=True)
        page = self.screen()["edit"]["version"]
        self.edit("loan",id="x",item=dict(name="Barn",rate=6500,cents=30000,asOf="2026-12-01",payment=0,match="barn lender"))
        new = self.files()[DATA]["manualLoans"]["x"]; self.assertEqual(("auto",9000,"a","2026-01-01",300,6.5),tuple(new[k] for k in ("kind","originalPrincipal","accountId","createdAt","startingBalance","apr")))
        self.edit("loan",409,version=page,id="x",item=None)
        self.undo(); self.assertEqual(old,self.files()[DATA]["manualLoans"]["x"])
        self.edit("loan",409,id="y",item=None)
        self.edit("loan",id="x",item=None); self.assertEqual(409,self.post("owner","ledger/import",records=shape.write(files),replace=True).status_code); self.assertEqual({},self.files()[DATA]["manualLoans"])
    def test_a_loan_in_odd_records(self):
        """LOANEDIT-4 and LOANEDIT-6: null is empty, and an entry without an ID or a name can be put right."""
        given = dict(name="Barn",rate=0,cents=100,asOf="2026-12-01",payment=0); bring = lambda loans:self.ok("owner","ledger/import",records=shape.write({**records(),DATA:{**records()[DATA],"manualLoans":loans}}),replace=True)
        bring({"q":dict(apr=3,note="kept")}); self.edit("loan",id="q",item=given); new = self.files()[DATA]["manualLoans"]["q"]; self.assertEqual(("q","Barn",0,"kept"),tuple(new[k] for k in ("id","name","apr","note"))); self.undo()
        self.assertEqual({"q":dict(apr=3,note="kept")},self.files()[DATA]["manualLoans"])
        bring(None); self.edit("loan",item=given); self.assertEqual(1,len(self.files()[DATA]["manualLoans"]))
        long = ",".join(["x"*9]*20); self.assertEqual(199,len(long)); self.edit("loan",422,item={**given,"match":long})
    def test_hotels_and_flights(self):
        """TRAVEL-3 and TRAVEL-4: where the older app keeps it, with everything else as it was, and undo also where nothing stood."""
        held = lambda:self.files()[RULES].get("profile")
        self.assertIsNone(held()); self.edit("travel",spending=True); self.assertEqual(dict(autoWorkTravel=False),held()); self.assertEqual("travel",self.screen()["edit"]["undo"]["what"])
        self.assertEqual(0,self.edit("travel",spending=True)["changed"]); self.undo(); self.assertTrue(shape.same(records(),self.files())); self.assertNotIn("profile",self.files()[RULES])
        files = records(); files[RULES]["profile"] = dict(employerMatch="paper mill",autoWorkTravel=True,reimbursementBelow=10); self.ok("owner","ledger/import",records=shape.write(files),replace=True)
        page = self.screen()["edit"]["version"]; self.edit("travel",spending=True); self.assertEqual(dict(files[RULES]["profile"],autoWorkTravel=False),held())
        self.edit("travel",409,version=page,spending=False); self.edit("travel",spending=False); self.assertEqual(files[RULES]["profile"],held())
        self.undo(); self.assertIs(False,held()["autoWorkTravel"]); self.undo(); self.assertTrue(shape.same(files,self.files()))
        for bad in ({},dict(spending=1),dict(spending="yes"),dict(spending=None),dict(spending=True,extra=1)): self.edit("travel",422,**bad)
    def test_a_typed_balance(self):
        """BALANCE-1 and BALANCE-4: only an account that statements filled, and only its amount and its day."""
        files = records(); more = files[DATA]["accounts"]; more["a"].update(balanceDate="2026-08-31",balanceAt="2026-08-31T12:00:00.000Z",available="90.00",closed=True)
        more["card"] = dict(more["old"],id="card",type="credit",subtype="credit_card",ledger="300.00"); more["fed"] = dict(more["old"],id="fed",source="simplefin"); more["bare"] = {k:v for k,v in more["old"].items() if k!="source"}|dict(id="bare"); more["out"] = dict(more["old"],id="out",type="other",subtype="")
        self.ok("owner","ledger/import",records=shape.write(files),replace=True); one = lambda id:self.files()[DATA]["accounts"][id]
        page = self.screen()["edit"]["version"]; self.edit("balance",id="a",cents=-1250,asOf="2026-12-20")
        self.assertEqual(dict(more["a"],ledger=-12.5,balanceDate="2026-12-20",balanceAt=None),one("a")); self.assertEqual("balance",self.screen()["edit"]["undo"]["what"]); self.assertNotIn("balanceSnapshots",self.files()[DATA])
        self.edit("balance",409,version=page,id="a",cents=1,asOf="2026-12-20"); self.assertEqual(0,self.edit("balance",id="a",cents=-1250,asOf="2026-12-20")["changed"])
        self.edit("balance",id="card",cents=25000,asOf="2026-12-20"); self.assertEqual((-250,"2026-12-20"),(one("card")["ledger"],one("card")["balanceDate"])); self.assertNotIn("balanceAt",one("card"))
        self.edit("balance",id="old",cents=700,asOf="2026-12-21"); self.assertEqual(("7.00","2026-12-21"),(one("old")["ledger"],one("old")["balanceDate"]))
        for id in ("fed","bare","nobody","u"): self.assertIn("came from statements",self.edit("balance",422,id=id,cents=1,asOf="2026-12-20"))
        self.assertIn("counts nowhere",self.edit("balance",422,id="out",cents=1,asOf="2026-12-20")); self.assertIn("owed",self.edit("balance",422,id="card",cents=-1,asOf="2026-12-20"))
        for bad in (dict(cents=1.5),dict(cents="1"),dict(cents=True),dict(cents=10**9+1),dict(asOf="2026-02-30"),dict(asOf=""),dict(asOf="2999-01-01"),dict(extra=1)): self.edit("balance",422,**{**dict(id="a",cents=1,asOf="2026-12-20"),**bad})
        for _ in range(3): self.undo()
        self.assertTrue(shape.same(files,self.files())); self.undo(409)
    def test_undo_leaves_an_account_that_the_bank_feeds_by_then(self):
        """BALANCE-4."""
        self.edit("income",cents=100); self.edit("balance",id="old",cents=900,asOf="2026-12-20"); files = self.files(); files[DATA]["accounts"]["old"].update(source="simplefin",ledger="55.00")
        with ledger_edit.ledger.store() as c: ledger_edit.store(c,files)
        self.undo(); self.assertEqual(("55.00","2026-12-20"),tuple(self.files()[DATA]["accounts"]["old"][k] for k in ("ledger","balanceDate"))); self.assertEqual("income",self.screen()["edit"]["undo"]["what"]); self.undo()
    def test_the_retirement_balance(self):
        """BALANCE-2 and BALANCE-4, with and without a profile before."""
        held = lambda:self.files()[RULES].get("profile"); self.edit("retirement",cents=1234550,asOf="2026-12-01"); self.assertEqual(dict(retirementBalance=12345.5,retirementAsOf="2026-12-01"),held())
        self.undo(); self.assertTrue(shape.same(records(),self.files())); self.assertNotIn("profile",self.files()[RULES])
        files = records(); files[RULES]["profile"] = was = dict(employerMatch="paper mill",retirementBalance="500",retirementAsOf="2026-01-01",retirementPerPaycheck=10); self.ok("owner","ledger/import",records=shape.write(files),replace=True)
        self.edit("retirement",cents=50000,asOf="2026-12-01"); self.assertEqual(dict(was,retirementAsOf="2026-12-01"),held()); self.edit("retirement",cents=0,asOf="2026-12-02"); self.assertEqual(dict(was,retirementBalance=0,retirementAsOf="2026-12-02"),held()); self.assertEqual("retirement",self.screen()["edit"]["undo"]["what"])
        self.undo(); self.undo(); self.assertTrue(shape.same(files,self.files()))
        for bad in (dict(cents=-1),dict(asOf="2999-01-01"),dict(id="a"),dict(cents=None)): self.edit("retirement",422,**{**dict(cents=1,asOf="2026-12-20"),**bad})
    def test_changed_terms_need_a_new_confirmation(self):
        day = "2026-12-30"
        self.edit("income",cents=5000)
        self.edit("checked",day=day)
        self.edit("income",cents=5000)
        self.assertEqual(day,self.files()["analysis-settings"]["runway"]["checkedOn"])
        version = self.screen()["edit"]["version"]
        self.edit("income",cents=0,version=version,rid="correct-income")
        self.assertNotIn("checkedOn",self.files()["analysis-settings"]["runway"])
        self.edit("income",cents=0,version=version,rid="correct-income")
        self.undo()
        self.assertEqual((50,day),tuple(self.files()["analysis-settings"]["runway"][key]
                                      for key in ("monthlyIncome","checkedOn")))

    def test_income_and_fixed_costs_are_right(self):
        """ENDDAY-6."""
        self.edit("checked",day="2026-12-20"); self.assertEqual(dict(records()[RULES]["runway"],checkedOn="2026-12-20"),self.files()[RULES]["runway"]); self.assertEqual("checked",self.screen()["edit"]["undo"]["what"])
        self.assertEqual(0,self.edit("checked",day="2026-12-20")["changed"]); self.undo(); self.assertTrue(shape.same(records(),self.files()))
        for bad in ("2999-01-01","2026-02-30","",None): self.edit("checked",422,day=bad)
    def test_what_changed_since_a_week_ago(self):
        """ENDDAY-2, ENDDAY-3, ENDDAY-4 and ENDDAY-7."""
        week = lambda today="2026-12-31",code=200,who="owner",zone="America/New_York":self.get(who,f"ledger/edit/week?today={today}&zone={zone}",code)
        self.assertIsNone(week()["week"]); files = records()
        files[DATA]["balanceSnapshots"] = [dict(date=d,netLiquidPosition=n) for d,n in (("2026-12-16",1),("2026-12-17",10.5),("2026-12-20",20),("2026-12-24",30.25),("2026-12-25",40))]; self.ok("owner","ledger/import",records=shape.write(files),replace=True)
        self.assertEqual(dict(day="2026-12-24",cash=3025,edits=[],typed=False),week()["week"]); self.assertEqual(self.screen()["edit"]["version"],week()["version"])
        self.assertEqual("2026-12-20",week("2026-12-28")["week"]["day"]); self.assertEqual("2026-12-25",week("2027-01-08")["week"]["day"]); self.assertIsNone(week("2027-01-09")["week"])
        at = lambda when,act:(act(),self.move(when))
        at("2026-12-25T04:59:59.5+00:00",lambda:self.edit("income",cents=20000))       # still the 24th for the owner
        at("2026-12-25T05:00:00.5+00:00",lambda:self.edit("income",cents=30000)); at("2026-12-26T12:00:00+00:00",lambda:self.edit("budget",limit=5)); at("2026-12-27T12:00:00+00:00",lambda:self.edit("income",cents=40000))
        self.assertEqual(([[["runway","monthlyIncome"],[200]]],False),tuple(week()["week"][k] for k in ("edits","typed")))
        self.edit("balance",id="old",cents=1,asOf="2026-12-20"); self.assertTrue(week()["week"]["typed"]); self.undo()
        # One made before and undone since stood there then.
        at("2026-12-20T12:00:00+00:00",lambda:self.edit("commitment",at=0,item=None)); self.undo()
        found = dict((tuple(p),v) for p,v in week()["week"]["edits"]); self.assertEqual([[]],found[("runway","items")]); self.assertEqual([200],found[("runway","monthlyIncome")])
        before = self.files(); week(); self.assertEqual(before,self.files())
        for bad in ("","2026-12-31T00:00:00","0001-01-01","9999-12-31","x"): week(bad,422)
        for zone in ("","Nowhere/Town","../etc/passwd","America"): week(zone=zone,code=422)
        self.scoped("phone","read","task"); week(code=403,who="phone")
    def test_the_week_the_clocks_change(self):
        """ENDDAY-2."""
        # The clocks go back on 1 November, so the 29th of October began an hour earlier by the offset of 5 November.
        files = records(); files[DATA]["balanceSnapshots"] = [dict(date="2026-10-29",netLiquidPosition=1)]; self.ok("owner","ledger/import",records=shape.write(files),replace=True)
        self.edit("income",cents=70000); self.move("2026-10-30T04:30:00+00:00"); self.assertIn([["runway","monthlyIncome"],[100]],self.get("owner","ledger/edit/week?today=2026-11-05&zone=America/New_York",200)["week"]["edits"])
        self.move("2026-10-30T03:30:00+00:00"); self.assertEqual([],self.get("owner","ledger/edit/week?today=2026-11-05&zone=America/New_York",200)["week"]["edits"])
    def move(self,when):
        with ledger_edit.ledger.store() as c: c.execute("UPDATE ledger_changes SET at=? WHERE id=(SELECT max(id) FROM ledger_changes)",(when,))
    def test_commitments_and_income(self):
        """EDIT-3."""
        item = dict(name="Room",cents=31000,dueDay=1,everyMonths=3,match="paper room",kind="housing",decision="cancelled",cancelledOn="2027-01-31",nextDate="2027-01-01")
        self.edit("commitment",at=0,item=item)
        got = self.files()[RULES]["runway"]["items"][0]
        self.assertEqual(("c",310,"made up","x",True,"2027-01-31","2027-01-01"),tuple(got[k] for k in ("id","amount","note","paidFrom","matchAmount","cancelledOn","nextDate")))
        self.edit("commitment",item=dict(name="Club",cents=999))
        items = self.files()[RULES]["runway"]["items"]; self.assertEqual(("Club",9.99,None,1,"keep"),tuple(items[1][k] for k in ("name","amount","dueDay","everyMonths","decision")))
        self.edit("commitment",at=0,item=None); self.assertEqual(["Club"],[i["name"] for i in self.files()[RULES]["runway"]["items"]])
        self.undo(); self.undo(); self.undo(); self.assertEqual(records()[RULES]["runway"],self.files()[RULES]["runway"]); self.undo(409)
        self.edit("income",cents=250000); self.assertEqual((2500,20),tuple(self.files()[RULES]["runway"][k] for k in ("monthlyIncome","everydayMonthly")))
        for bad in (dict(item),dict(item,decision="cancelled",cancelledOn=""),dict(item,nextDate="2027-02-30"),dict(item,dueDay=32),dict(item,everyMonths=25),dict(item,cents=0),dict(item,name=" "),dict(item,extra=1)):
            self.edit("commitment",422 if bad!=item else 409,at=7 if bad==item else 0,item=bad)
    def test_bills(self):
        """EDIT-4."""
        self.edit("bill",item=dict(name="Kite hall",cents=4000,dueDay=2)); self.edit("bill",at=0,item=dict(name="Parcel box",cents=1300,dueDay=None))
        bills = self.files()[RULES]["manualBills"]; self.assertEqual([("Parcel box",13,None),("Kite hall",40,2)],[(b["name"],b["amount"],b["dueDay"]) for b in bills])
        self.edit("bill",at=1,item=None); self.edit("bill",at=0,item=None); self.assertEqual([],self.files()[RULES]["manualBills"])
        self.undo(); self.assertEqual(["Parcel box"],[b["name"] for b in self.files()[RULES]["manualBills"]])
        self.edit("dismiss",key="Kite  Club"); self.assertEqual(["kite club"],self.files()[RULES]["dismissedBills"])
        self.assertEqual(0,self.edit("dismiss",key="kite club")["changed"])
        self.edit("restore",key="kite club"); self.assertEqual([],self.files()[RULES]["dismissedBills"])
    def test_an_account(self):
        """EDIT-5."""
        one = lambda:self.files()[DATA]["accounts"]["old"]; types = lambda:self.files()[RULES].get("accountTypeOverrides",{})
        self.edit("account",id="old",type="ignore"); self.assertEqual(("other","","ignore"),(one()["type"],one()["subtype"],types()["old"]))
        self.edit("account",id="old",type="credit_card"); self.assertEqual(("credit","credit_card"),(one()["type"],one()["subtype"]))
        self.undo(); self.undo(); self.assertTrue(shape.same(records()[DATA]["accounts"]["old"],one())); self.assertEqual({},types())
        self.edit("account",id="u",type="savings"); self.assertEqual("savings",types()["u"]); self.assertNotIn("u",self.files()[DATA]["accounts"])
        self.assertIn("for good",self.edit("account",422,id="u",type="ignore")); self.assertEqual("savings",types()["u"])
        self.edit("account",404,id="nobody",type="savings"); self.edit("account",422,id="old",type="vault")
    def test_the_type_it_already_has(self):
        """EDIT-5 and EDIT-6. Undo of a choice that changed only the choice leaves the account as it was."""
        self.edit("account",id="old",type="checking"); self.undo()
        self.assertTrue(shape.same(records()[DATA]["accounts"]["old"],self.files()[DATA]["accounts"]["old"]))
        self.edit("account",id="old",type="checking"); self.assertEqual(0,self.edit("account",id="old",type="checking")["changed"])
    @unittest.skipUnless(shutil.which("node"),"needs node")
    def test_a_card_left_out_keeps_income_and_spending(self):
        """EDIT-5, with figures.js."""
        files = records()
        files[DATA]["accounts"]["card"] = dict(files[DATA]["accounts"]["a"],id="card",type="credit",subtype="credit_card",ledger="-50.00")
        for id,amount,text in (("buy","80.00","Paper kite"),("pay","-2000.00","AUTOPAY PYMT RECEIVED"),("back","-15.00","Paper kite refund")):
            files[DATA]["transactions"][id] = dict(id=id,accountId="card",accountSubtype="credit_card",amount=amount,date="2026-12-21",description=text,counterparty=text,category="uncategorized",status="posted")
        self.ok("owner","ledger/import",records=shape.write(files),replace=True)
        script = """const F='../apps/finance/',{figures}=require(F+'figures.js'),owner=require(F+'owner.sample.json')
            const f=figures(JSON.parse(require('fs').readFileSync(0,'utf8')),owner,{now:new Date('2026-12-30T18:00:00Z')}),t=f.spending.value.totals
            console.log(JSON.stringify([t.spending,t.income,f.accounts.value.cardDebt]))"""
        worked = lambda:json.loads(subprocess.run(["node","-e",script],input=json.dumps(self.files()),capture_output=True,text=True,encoding="utf-8",check=True,cwd=Path(__file__).parent).stdout)
        before = worked(); self.edit("account",id="card",type="ignore"); after = worked()
        self.assertEqual(before[:2],after[:2]); self.assertEqual((50,0),(before[2],after[2]))
    def test_an_old_view_and_a_press_sent_twice(self):
        """EDIT-6."""
        seen = self.screen()["edit"]["version"]
        first = self.edit("bill",version=seen,rid="press",item=dict(name="Kite hall",cents=4000))
        again = self.post("owner","ledger/edit/change",rid="press",version=seen,change=json.dumps(dict(op="bill",item=dict(name="Kite hall",cents=4000))))
        self.assertEqual((200,first),(again.status_code,again.json())); self.assertEqual(2,len(self.files()[RULES]["manualBills"]))
        self.assertIn("changed since",self.edit("income",409,version=seen,cents=1))
        self.refused(409,"owner","ledger/edit/undo",version=seen)
        self.assertNotEqual(seen,self.screen()["edit"]["version"]); self.assertEqual(100,self.files()[RULES]["runway"]["monthlyIncome"])
    def test_another_copy_cannot_undo_them(self):
        """EDIT-7."""
        other = records(); other[BUDGET]["monthlySpendLimit"] = 5
        self.edit("income",cents=1)
        self.assertIn("changes you made",self.refused(409,"owner","ledger/import",records=shape.write(other),replace=True))
        self.undo(); self.assertEqual("replaced",self.ok("owner","ledger/import",records=shape.write(other),replace=True)["result"])
    def test_only_the_owner_and_nothing_in_the_logs(self):
        """EDIT-8."""
        self.scoped("helper","read","task","memory","home","report"); self.scoped("maker","worker")
        version = self.screen()["edit"]["version"]
        for who in ("helper","maker"):
            for path,body in (("change",dict(change=json.dumps(dict(op="income",cents=1)))),("undo",{})):
                self.refused(403,who,"ledger/edit/"+path,version=version,**body)
        self.assertEqual(401,self.http.post("/v1/ledger/edit/change",json=dict(request_id="a",version=version,change="{}")).status_code)
        self.edit("bill",item=dict(name="Zebrafinch hall",cents=73191)); self.edit("row",id="t1",category="dining",every="Zebrafinch")
        self.assertIn(screen.MESSAGE,self.edit("bill",422,item=dict(name="sk-"+"a1B2"*10,cents=1)))
        for name in ("a\x00b","x"*81): self.edit("bill",422,item=dict(name=name,cents=1))
        for bad in ("{","[]","{}",json.dumps(dict(op="wipe"))):
            self.refused(422,"owner","ledger/edit/change",version=self.screen()["edit"]["version"],change=bad)
        self.assertNotRegex(json.dumps(self.sql("SELECT * FROM audit"))+json.dumps(self.sql("SELECT * FROM request_log")),"(?i)zebrafinch|73191|731\\.91")

class Sync(BankCase):
    """EDIT-7, with the real merge."""
    def setUp(self):
        super().setUp(); p = patch.object(bank.bank_merge,"merge",REAL); p.start(); self.addCleanup(p.stop)
        self.data = self.given_answer("-4.50","-12.00"); self.connect()
        self.rows = sorted(self.files()[DATA]["transactions"]); [self.account] = self.files()[DATA]["accounts"]
    def given_answer(self,*amounts):
        data = answer(*amounts)
        for t in data["accounts"][0]["transactions"]: t["posted"] = int(self.clock)-86400
        return data
    def files(self): return self.records()
    def version(self): return self.get("owner","ledger/screen")["edit"]["version"]
    def edit(self,op,version=None,**more): return self.ok("owner","ledger/edit/change",version=version or self.version(),change=json.dumps(dict(op=op,**more)))
    def stands(self,left="ignore"):
        files = self.files(); rules = files[RULES]
        self.assertEqual(("dining","ignore"),(rules["expenseCategoryOverrides"][self.rows[0]],rules["overrides"][self.rows[0]]))
        self.assertEqual((1,77,"" if left else "checking",left),(len(rules["manualBills"]),files[BUDGET]["monthlySpendLimit"],files[DATA]["accounts"][self.account]["subtype"],rules.get("accountTypeOverrides",{}).get(self.account)))
        self.assertIn(self.rows[0],files[DATA]["transactions"]); self.assertEqual([("Kite boat",5000.5)],[(l["name"],l["startingBalance"]) for l in files[DATA]["manualLoans"].values()])
    def changes(self,leave=True):
        self.edit("row",id=self.rows[0],category="dining",kind="ignore"); self.edit("bill",item=dict(name="Kite hall",cents=100)); self.edit("budget",limit=7700); self.edit("loan",item=dict(name="Kite boat",rate=6490,cents=500050,asOf="2026-12-01",payment=0))
        if leave: self.edit("account",id=self.account,type="ignore")
    def test_a_sync_after_a_change_keeps_it(self):
        self.changes(); seen = self.version(); self.assertTrue(self.sync()["last_try"]["ok"]); self.stands()
        self.assertEqual(seen,self.version())      # new bank rows do not make a page out of date
        self.assertEqual(0,self.bank()["summary"]["missing"])
    def test_a_typed_balance_and_the_history(self):
        """BALANCE-3 and BALANCE-4: today's figure at once, also after undo, and no sync takes the balance back."""
        files = self.files(); files[DATA]["accounts"]["s"] = dict(id="s",name="Made up s",type="depository",subtype="savings",currency="USD",ledger="10.00",balanceDate="2026-01-01",source="statements")
        with ledger_edit.ledger.store() as c: ledger_edit.store(c,files)
        self.assertTrue(self.sync()["last_try"]["ok"]); days = lambda:self.get("owner","ledger/screen")["balances"]; before = days(); [day,first] = before[-1]
        self.edit("balance",id="s",cents=51000,asOf="2026-01-02"); self.assertEqual([*before[:-1],[day,first+50000]],days()); self.assertEqual(510,self.files()[DATA]["balanceSnapshots"][-1]["savingsBalance"])
        self.assertTrue(self.sync()["last_try"]["ok"]); self.assertEqual((510,"2026-01-02"),tuple(self.files()[DATA]["accounts"]["s"][k] for k in ("ledger","balanceDate"))); self.assertEqual([day,first+50000],days()[-1])
        self.ok("owner","ledger/edit/undo",version=self.version()); self.assertEqual(before,days()); self.assertEqual("10.00",self.files()[DATA]["accounts"]["s"]["ledger"])
        # The type of an account counts at once too.
        self.edit("account",id="s",type="credit_card"); self.edit("balance",id="s",cents=2000,asOf="2026-01-02"); self.assertEqual([day,first-3000],days()[-1])
        [self.ok("owner","ledger/edit/undo",version=self.version()) for _ in range(2)]; self.assertEqual(before,days())
        # On a day without a sync so far, the days before stay as Atlas kept them.
        self.clock += 86400; self.edit("balance",id="s",cents=51000,asOf="2026-01-02"); self.assertEqual(before,days())
        # Without the bank the day is not known, and typing still works.
        self.assertEqual(200,self.post("owner","bank/disconnect").status_code); self.edit("balance",id="s",cents=52000,asOf="2026-01-02"); self.assertEqual(before,days())
    def test_a_change_during_a_sync_stays(self):
        def while_asking(request): self.changes(leave=False); return __import__("httpx").Response(200,json=self.given_answer("-4.50","-12.00","-1.00"))
        self.given = while_asking
        self.assertTrue(self.sync()["last_try"]["ok"]); self.stands(left=None); self.assertEqual(3,len(self.files()[DATA]["transactions"]))
    def test_an_account_left_out_during_a_sync_stays_out(self):
        def while_asking(request): self.edit("account",id=self.account,type="ignore"); return __import__("httpx").Response(200,json=self.given_answer("-4.50","-12.00","-1.00"))
        self.given = while_asking; self.assertTrue(self.sync()["last_try"]["ok"])
        files = self.files(); self.assertEqual(("",2),(files[DATA]["accounts"][self.account]["subtype"],len(files[DATA]["transactions"])))
    def test_undo_of_a_first_type_after_a_sync_made_the_account(self):
        self.data["accounts"].append(dict(id="x9",name="Lantern fund",balance="50.00",transactions=[])); self.sync(); [new] = self.files()[DATA]["unsupportedAccounts"]
        self.edit("account",id=new,type="savings"); self.sync(); self.assertEqual("savings",self.files()[DATA]["accounts"][new]["subtype"])
        self.ok("owner","ledger/edit/undo",version=self.version())
        kind = lambda:tuple(self.files()[DATA]["accounts"][new][k] for k in ("type","subtype"))
        self.assertEqual(("other",""),kind()); self.sync(); self.assertEqual(("other",""),kind()); self.assertIn(new,self.files()[DATA]["unsupportedAccounts"])
        self.assertEqual(0,self.bank()["summary"]["missing"])
    def test_an_account_brought_back_is_fed_again(self):
        self.edit("account",id=self.account,type="ignore"); self.sync(); self.edit("account",id=self.account,type="savings")
        self.data = self.given_answer("-4.50","-12.00","-2.00"); self.assertTrue(self.sync()["last_try"]["ok"])
        files = self.files(); self.assertEqual(("savings",3),(files[DATA]["accounts"][self.account]["subtype"],len(files[DATA]["transactions"])))
    def test_a_pending_row_that_posts_under_a_new_id_loses_its_change(self):
        self.data = self.given_answer("-4.50","-12.00","-3.00"); self.data["accounts"][0]["transactions"][2]["pending"] = True; self.sync()
        [new] = set(self.files()[DATA]["transactions"])-set(self.rows); self.edit("row",id=new,kind="ignore")
        self.data = self.given_answer("-4.50","-12.00","-3.00"); self.data["accounts"][0]["transactions"][2]["id"] = "later"; self.sync()
        files = self.files(); self.assertNotIn(new,files[DATA]["transactions"]); self.assertEqual(3,len(files[DATA]["transactions"]))
        self.assertEqual(["ignore"],list(files[RULES]["overrides"].values()))

class Answers(Case):
    """FIN-18: the two answers the Finance page asks for are stored in the private settings."""
    OWN = dict(profile=dict(employerMatch="feldspar",reimbursementBelow=150,autoWorkTravel=True),words=dict(lenders=["pumice"]),plan=dict(billWords=["dulcimer"]))
    def settings(self): text = self.get("owner","ledger/settings")["settings"]; return None if text is None else json.loads(text)
    def upload(self,given): self.ok("owner","ledger/settings",settings=json.dumps(given))
    def answer(self,setting,words,code=200,**more): return self.edit("answer",code,setting=setting,words=words,**more)
    def test_one_list_changes_and_undo_puts_it_back(self):
        """ASK-2."""
        self.upload(self.OWN); before = self.files()
        self.assertEqual(1,self.answer("unlistedCards",["  example   bank "])["changed"])
        self.assertEqual({**self.OWN,"plan":dict(billWords=["dulcimer"],unlistedCards=["example bank"])},self.settings())
        self.assertEqual("answer",self.screen()["edit"]["undo"]["what"]); self.assertEqual(before,self.files())
        self.answer("neverBills",[]); self.assertEqual([],self.settings()["plan"]["neverBills"])
        self.assertEqual(0,self.answer("neverBills",[])["changed"])
        self.answer("unlistedCards",["example bank","*yew bank*"]); self.assertEqual(["example bank","*yew bank*"],self.settings()["plan"]["unlistedCards"])
        self.undo(); self.assertEqual(["example bank"],self.settings()["plan"]["unlistedCards"])
        self.undo(); self.undo(); self.assertEqual(self.OWN,self.settings()); self.assertIsNone(self.screen()["edit"]["undo"])
    def test_without_a_plan_or_any_settings_undo_leaves_none_behind(self):
        """ASK-2."""
        self.assertIsNone(self.settings()); self.answer("neverBills",["kite club"]); self.assertEqual(dict(plan=dict(neverBills=["kite club"])),self.settings())
        self.undo(); self.assertIsNone(self.settings())
        self.upload(dict(words={})); self.answer("unlistedCards",[]); self.undo(); self.assertEqual(dict(words={}),self.settings())
    def test_what_is_refused_saves_nothing(self):
        """ASK-3."""
        self.upload(self.OWN)
        for words in (["ab"],["x"*121],["kite*club"],[5],"kite club",["kite\x07club"],["ghp_"+"a1B2"*9]): self.answer("neverBills",words,422)
        self.answer("billWords",["kite club"],422); self.answer("neverBills",["word"]*501,422)
        stale = self.screen()["edit"]["version"]; self.upload({**self.OWN,"words":{}})
        self.assertIn("changed since",self.answer("neverBills",[],409,version=stale))
        self.assertEqual({**self.OWN,"words":{}},self.settings()); self.assertIsNone(self.screen()["edit"]["undo"])
        self.scoped("r","read"); r = self.post("r","ledger/edit/change",version="x",change=json.dumps(dict(op="answer",setting="neverBills",words=[]))); self.assertEqual(403,r.status_code)
    def test_a_repeated_request_counts_once(self):
        """ASK-3."""
        version = self.screen()["edit"]["version"]
        for _ in range(2): self.answer("neverBills",["kite club"],rid="again",version=version)
        self.undo(); self.assertIsNone(self.screen()["edit"]["undo"])
    def test_a_new_file_wins_and_undo_cannot_bring_an_old_answer_back(self):
        """ASK-3."""
        self.edit("row",id="t1",category="dining"); self.upload(self.OWN); self.answer("neverBills",["kite club"])
        new = dict(words={},plan=dict(neverBills=["paper shop"])); self.upload(new)
        self.assertEqual("transaction",self.screen()["edit"]["undo"]["what"])
        self.undo(); self.assertEqual(new,self.settings())
    def test_an_answer_does_not_stop_an_import(self):
        """ASK-3."""
        self.answer("neverBills",[]); self.ok("owner","ledger/import",records=shape.write(records()),replace=True)
        self.assertEqual([],self.settings()["plan"]["neverBills"])

if __name__=="__main__": unittest.main()
