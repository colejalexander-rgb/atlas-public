"""BANK-4, the record side of BANK-5, and GAP-6 and 7. Everything here is made up."""
import copy, unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo
import bank_merge
import ledger_shape as shape

NOW = datetime(2026,12,30,15,0,0,123000,tzinfo=timezone.utc)
ZONE = ZoneInfo("America/New_York")
START = "2026-11-16"
A,CARD = "simplefin:c1:a1","simplefin:c1:k1"
DATA = shape.RECORDS
def at(day,hour=17): return int(datetime.fromisoformat(f"{day}T{hour:02d}:00:00+00:00").timestamp())
def row(id="t1",amount="-12.50",day="2026-12-20",**more): return dict(dict(id=id,amount=amount,posted=at(day),description="Kite Shop"),**more)
def account(id="a1",rows=(),name="Everyday Checking",balance="100.00",**more):
    return dict(dict(id=id,conn_id="c1",name=name,balance=balance,transactions=list(rows),**{"balance-date":at("2026-12-30",12)}),**more)
def said(*accounts,**more): return dict(accounts=list(accounts),connections=[dict(conn_id="c1",name="Made Up Bank",org_url="https://bank.example")],**more)
def merge(files,result,now=NOW,**more): return bank_merge.merge(files,result,START,now,ZONE,**more)
def rows(files): return files[DATA]["transactions"]
def first(*given,**more): return merge({},said(account(rows=given or [row()]),**more))[0]

class Merge(unittest.TestCase):
    def test_the_first_answer(self):
        files,summary = merge({},said(account(rows=[row(),row("t2","1500.00")]),account("k1",name="Rewards Card",balance="-40.10")))
        self.assertEqual((2,2,0,0,0,0,[]),tuple(summary[k] for k in ("accounts","added","changed","removed","missing","unsupported","warnings")))
        data = files[DATA]
        self.assertEqual(("checking","depository","100.00","100.00","2026-12-30"),tuple(data["accounts"][A][k] for k in ("subtype","type","ledger","available","balanceDate")))
        self.assertEqual("credit",data["accounts"][CARD]["type"])
        self.assertEqual(dict(date="2026-12-30",cashBalance=100,checkingBalance=100,savingsBalance=0,creditCardDebt=40.1,netLiquidPosition=59.9),data["balanceSnapshots"][0])
        self.assertEqual([(CARD,-40.1)],[(s["accountId"],s["rawBalance"]) for s in data["cardBalanceSnapshots"]])
        self.assertEqual(("2026-12-30T15:00:00.123Z","complete",2),(data["lastSync"],data["lastSyncAttempt"]["status"],data["lastSyncAttempt"]["accountsReturned"]))

    def test_money_out_is_positive_here_and_written_as_the_older_app_writes_it(self):
        for given,kept,kind in (("-12.50","12.5","debit"),("3.00","-3","credit"),("0","0","credit"),("-0.00","0","credit"),(-7,"7","debit"),(0.29,"-0.29","credit"),(Decimal("-1.10"),"1.1","debit")):
            t = rows(first(row(amount=given)))[f"{A}:t1"]
            self.assertEqual((kept,kind),(t["amount"],t["type"]),given)

    def test_the_owners_day(self):
        for zone,day in (("America/New_York","2026-12-19"),("Asia/Tokyo","2026-12-20")):
            files,_ = bank_merge.merge({},said(account(rows=[row(posted=at("2026-12-20",3))])),START,NOW,ZoneInfo(zone))
            self.assertEqual(day,rows(files)[f"{A}:t1"]["date"],zone)

    def test_the_same_answer_twice_changes_only_times(self):
        """BANK-4: a purchase keeps its ID."""
        answer = said(account(rows=[row(),row("t2",pending=True,posted=0,transacted_at=at("2026-12-29"))]),account("k1",name="Rewards Card"))
        one,_ = merge({},answer)
        two,summary = merge(one,answer,NOW.replace(hour=21))
        self.assertEqual((0,0,0),(summary["added"],summary["changed"],summary["removed"]))
        self.assertEqual(rows(one),rows(two))
        self.assertEqual(1,len(two[DATA]["balanceSnapshots"]))
        self.assertEqual(2,len(two[DATA]["cardBalanceSnapshots"]))
        for files in (one,two):
            for k in ("lastSync","lastSyncAttempt","cardBalanceSnapshots"): del files[DATA][k]
            for a in files[DATA]["accounts"].values(): del a["updatedAt"]
        self.assertTrue(shape.same(one,two))

    def test_a_hold_without_a_day_keeps_the_day_it_first_came(self):
        """BANK-4: on 31 December at nine in the evening in New York it is 1 January in UTC already."""
        hold = lambda **more:row("h",pending=True,**{"posted":0,**more}); day = lambda files:rows(files)[f"{A}:h"]["date"]
        for zone,want in (("America/New_York","2026-12-31"),("Asia/Tokyo","2027-01-01")):
            one,_ = bank_merge.merge({},said(account(rows=[hold()])),START,datetime(2027,1,1,2,tzinfo=timezone.utc),ZoneInfo(zone)); self.assertEqual(want,day(one),zone)
            two,summary = bank_merge.merge(one,said(account(rows=[hold()])),START,datetime(2027,1,3,15,tzinfo=timezone.utc),ZoneInfo(zone)); self.assertEqual((want,0),(day(two),summary["changed"]),zone)
        # A day that the bank does give counts, then and later.
        self.assertEqual("2026-12-29",day(merge(one,said(account(rows=[hold(transacted_at=at("2026-12-29"))])))[0]))
        self.assertEqual(("2027-01-02","posted"),(lambda r:(r["date"],r["status"]))(rows(merge(one,said(account(rows=[row("h",posted=at("2027-01-02"))])))[0])[f"{A}:h"]))

    def test_a_pending_row_posts_or_goes(self):
        """BANK-4."""
        one = first(row("t1",pending=True),row("t2",pending=True),row("t3",day="2026-12-01"))
        two,summary = merge(one,said(account(rows=[row("t1"),row("t3",day="2026-12-01")])))
        self.assertEqual(({f"{A}:t1",f"{A}:t3"},"posted",1,1),(set(rows(two)),rows(two)[f"{A}:t1"]["status"],summary["changed"],summary["removed"]))

    def test_a_row_stays_when_the_bank_reported_an_error_for_its_account(self):
        """BANK-4."""
        one = first(row("t1"),row("t2",pending=True))
        for error in (dict(code="act.failed",account_id="a1"),dict(code="gen.failed"),dict(code="con.auth",conn_id="c1")):
            two,summary = merge(one,said(account(rows=[row("t1")]),errlist=[dict(error,msg="Sign in again")]))
            self.assertEqual((2,["Sign in again"],"warnings"),(len(rows(two)),summary["warnings"],two[DATA]["lastSyncAttempt"]["status"]),error)
        for result in (said(account(rows=[row("t1")]),errlist=[dict(code="act.failed",account_id="other")]),said(account(rows=[row("t1")]))):
            self.assertEqual(1,len(rows(merge(one,result)[0])))
        self.assertEqual(2,len(rows(merge(one,said(account(rows=[row("t1")]),errors=["Try later"]))[0])))

    def test_a_problem_at_one_bank_leaves_the_others_alone(self):
        """GAP-7."""
        two = lambda *rows,**more:said(account(rows=rows,**more),account("b1",rows=rows,conn_id="c2",name="Second Checking"))
        one,_ = merge({},two(row("t1"),row("t2",pending=True)))
        left = lambda errors,**more:{k for k,r in rows(merge(one,dict(two(row("t1"),**more),errlist=errors))[0]).items() if r["status"]=="pending"}
        a,b = f"{A}:t2","simplefin:c2:b1:t2"
        for errors,stay in (([dict(code="con.auth",conn_id="c2")],{b}),([dict(code="con.auth",conn_id="c1")],{a}),([dict(code="con.auth",conn_id="c7")],set()),([dict(code="con.")],{a,b}),
                ([dict(code="gen.api",conn_id="c2")],{a,b}),([dict(code="act.failed",account_id="b1",conn_id="c2")],{b}),([dict(code="con.a",conn_id="c1"),dict(code="con.a",conn_id="c2")],{a,b})):
            self.assertEqual(stay,left(errors),errors)
        # An account that names no connection could belong to any.
        bare = lambda *rows,**more:said(account(rows=rows,conn_id=None),**more)
        self.assertEqual(2,len(rows(merge(merge({},bare(row("t1"),row("t2",pending=True)))[0],bare(row("t1"),errlist=[dict(code="con.auth",conn_id="c2")]))[0])))

    def test_a_longer_look_removes_no_history(self):
        """GAP-6: asked for 89 days, the bank gives the last 40 only."""
        old = [row(f"o{n}",day=f"2026-10-{n+5:02d}",amount=f"-{n+1}") for n in range(8)]
        one = bank_merge.merge({},said(account(rows=[*old,row("p",day="2026-10-20",pending=True),row("t1"),row("gone")])),"2026-10-02",NOW,ZONE)[0]
        two,summary = bank_merge.merge(one,said(account(rows=[row("t1")])),"2026-10-02",NOW,ZONE)
        self.assertEqual({f"{A}:{r['id']}" for r in old}|{f"{A}:t1"},set(rows(two))); self.assertEqual((2,[]),(summary["removed"],summary["warnings"]))

    def far(self,held,*sent,start="2026-10-02",**more): return bank_merge.merge(held,said(account(rows=sent),**more),start,NOW,ZONE)
    def with_history(self,*days,files=None):
        """An older export, with these (day, amount) rows."""
        files = files or first()
        for n,(day,amount) in enumerate(days): files[DATA]["transactions"][f"csv-{n}"] = dict(id=f"csv-{n}",accountId=A,amount=amount,date=day,source="history-csv",status="posted")
        return files
    def named(self,summary): return [(new["date"],new["amount"],held["date"]) for _,_,new,held in summary["left"]]
    def test_a_longer_look_counts_no_purchase_twice(self):
        """GAP-6: the export dates each purchase some days after or before the bank does."""
        amount = lambda d:str(d%9*3+1)
        for off in (-3,-1,0,1,3):
            held = self.with_history(*((f"2026-10-{d+off:02d}",amount(d)) for d in range(5,29)))
            two,summary = self.far(held,row(),*(row(f"n{d}","-"+amount(d),f"2026-10-{d:02d}") for d in range(5,29)))
            self.assertEqual((0,25,[]),(summary["added"],len(rows(two)),summary["warnings"]),off)
            self.assertEqual([(f"2026-10-{d:02d}",amount(d),f"2026-10-{d+off:02d}") for d in range(5,29)],sorted(self.named(summary)))
            three,summary = merge(two,said(account(rows=[row()]))); self.assertEqual((rows(two),[]),(rows(three),summary["left"]))
    def test_an_export_with_the_day_of_the_purchase(self):
        """GAP-6: the bank gives the day it was booked, up to 10 days later. The same for all, or not."""
        amount = lambda d:str(d%9*3+1)
        for days in ((4,),(5,),(10,),(0,1,2,4,5),(3,7,2,6)):
            held = self.with_history(*((f"2026-10-{d:02d}",amount(d)) for d in range(3,19)))
            sent = [row(f"n{d}","-"+amount(d),f"2026-10-{d+days[d%len(days)]:02d}") for d in range(3,19)]
            two,summary = self.far(held,row(),*sent,row("new","-500","2026-10-12"),row("after","-501","2026-10-30"))
            self.assertEqual((2,16,[]),(summary["added"],len(summary["left"]),summary["warnings"]),days); self.assertLessEqual({f"{A}:new",f"{A}:after"},set(rows(two)))
            self.assertEqual(0,self.far(two,row(),*sent,row("new","-500","2026-10-12"),row("after","-501","2026-10-30"))[1]["added"],days)
    def test_a_number_the_bank_changed_still_needs_a_near_day(self):
        held = self.far({},row(),row("o","-5","2026-10-10"),row("a","-71","2026-10-04"),row("b","-72","2026-10-25"))[0]
        for day,added in (("2026-10-13",0),("2026-10-14",1)): self.assertEqual(added,self.far(held,row(),row("n","-5",day))[1]["added"],day)
    ENDS = (("2026-10-04","71"),("2026-10-25","72"))
    def test_two_real_purchases_both_stay(self):
        """GAP-6: an export from 4 to 25 October with one purchase of 5."""
        held = self.with_history(("2026-10-10","5"),*self.ENDS)
        for sent,left in (([("n1","2026-10-10"),("n2","2026-10-10")],1),([("n1","2026-10-09"),("n2","2026-10-11")],1),([("n1","2026-10-20")],0),([("n1","2026-10-21")],1),([("n1","2026-10-06"),("n2","2026-10-14")],1),([("n1","2026-10-13")],0)):
            two,_ = self.far(held,row(),*(row(id,"-5",day) for id,day in sent)); self.assertEqual(left,sum(k.startswith(f"{A}:n") for k in rows(two)),sent)
        self.assertEqual(1,self.far(held,row(),row("n1","-5.01","2026-10-10"))[1]["added"]); self.assertEqual(1,self.far(held,row(),row("n1","5","2026-10-10"))[1]["added"])
        self.assertIn(f"{A}:n2",rows(self.far(held,row(),row("n1","-5","2026-10-10"),row("n2","-5","2026-10-11"))[0]))      # the nearest is the one held
    def test_a_purchase_after_the_export_is_added(self):
        """GAP-6: the export ends on 30 September with 5, and the bank brings the 5 of 3 October. Also when that is all there is."""
        for more in ((),(("2026-09-20","8"),("2026-09-25","9"))):
            held = self.with_history(("2026-09-30","5"),*more)
            for sent in ((row("n","-5","2026-10-03"),),(row("n","-5","2026-10-03"),row("m","-5","2026-09-30"))):
                two,summary = self.far(held,row(),*sent,start="2026-09-20"); self.assertIn(f"{A}:n",rows(two)); self.assertEqual([("2026-09-30","5","2026-09-30")][:len(sent)-1],self.named(summary))
    def test_a_row_is_not_matched_to_one_that_can_still_go(self):
        """GAP-6: the bank numbers a purchase anew and dates it back over the edge of the 44 days. The held one goes later."""
        held = first(row(),row("o","-5","2026-11-16"),row("p","-6"),row("q","-7","2026-11-10"))
        two,summary = self.far(held,row(),row("p","-6"),row("n","-5","2026-11-15"),errlist=[dict(code="act.failed",account_id="a1")])
        self.assertEqual([],summary["left"]); self.assertIn(f"{A}:n",rows(two))
        self.assertEqual({f"{A}:t1",f"{A}:p",f"{A}:q",f"{A}:n"},set(rows(self.far(two,row(),row("p","-6"),row("q","-7","2026-11-10"),row("n","-5","2026-11-15"))[0])))
    def test_the_same_fare_every_day(self):
        """GAP-6: an export of days 0 to 20, also with days before the request, and the bank sends days 0 to 40."""
        start = datetime(2026,9,20).date(); day = lambda n:(start+timedelta(n)).isoformat()
        for before in (0,3,30):
            held = self.with_history(*((day(n),"2.75") for n in range(-before,21)))
            two,summary = self.far(held,row(),*(row(f"n{n}","-2.75",day(n)) for n in range(41)),start=day(0))
            self.assertEqual({day(n) for n in range(21,41)},{r["date"] for k,r in rows(two).items() if k.startswith(f"{A}:n")},before); self.assertEqual(21,len(summary["left"]))
    def test_an_export_may_be_off_by_other_days_here_and_there(self):
        held = self.with_history(*((f"2026-10-{d+1:02d}",str(d)) for d in range(5,15)),("2026-10-18","16"),("2026-10-26","90"))
        two,summary = self.far(held,row(),*(row(f"n{d}",f"-{d}",f"2026-10-{d:02d}") for d in (*range(5,15),16)))
        self.assertEqual((0,11),(summary["added"],len(summary["left"]))); self.assertIn(("2026-10-16","16","2026-10-18"),self.named(summary))
    def test_history_in_an_account_of_its_own(self):
        """GAP-6: only said, and nothing is left out."""
        held = self.with_history(*((f"2026-10-{d:02d}",str(d)) for d in range(5,15)))
        for r in rows(held).values(): r["accountId"] = "statements:x" if r["source"]=="history-csv" else r["accountId"]
        held[DATA]["accounts"]["statements:x"] = dict(id="statements:x",name="Old checking",source="statements",type="depository",subtype="checking")
        two,summary = self.far(held,row(),*(row(f"n{d}",f"-{d}",f"2026-10-{d:02d}") for d in range(5,20)))
        self.assertEqual((15,[],[[A,"statements:x",10,"2026-10-05","2026-10-14"]]),(summary["added"],summary["left"],summary["double"]))
        self.assertEqual([],self.far(two,row(),*(row(f"n{d}",f"-{d}",f"2026-10-{d:02d}") for d in range(5,20)))[1]["double"])
        self.assertEqual([],self.far(held,row(),*(row(f"n{d}",f"-{d}.5",f"2026-10-{d:02d}") for d in range(5,20)))[1]["double"])      # other purchases
    def test_a_bank_that_numbers_old_rows_anew(self):
        """GAP-6: newer rows are known, and the older ones come back under other IDs."""
        old = [(f"2026-10-{d:02d}",f"-{d}") for d in range(5,25)]
        held = self.far({},row(),*(row(f"o{d}",a,d) for d,a in old))[0]
        for code in ([],[dict(code="con.auth",conn_id="c1")]):
            two,summary = self.far(held,row(),*(row(f"n{d}",a,d) for d,a in old),row("new","-5","2026-10-30"),errlist=code)
            self.assertEqual((1,0,22,20),(summary["added"],summary["removed"],len(rows(two)),len(summary["left"]))); self.assertIn(f"{A}:new",rows(two))
    def test_a_row_the_bank_was_not_asked_for_stands_for_nothing(self):
        """GAP-6: the same amount again two days later, and the first lies before the days asked for."""
        held = self.far({},row(),row("o","-5","2026-10-10"))[0]
        self.assertEqual(1,self.far(held,row(),row("n","-5","2026-10-12"),start="2026-10-11")[1]["added"])
    def test_a_pending_row_that_was_imported_since_goes(self):
        held = self.with_history(("2026-10-11","5"),*self.ENDS,files=self.far({},row(),row("p","-5","2026-10-10",pending=True))[0])
        self.assertEqual({"csv-0","csv-1","csv-2",f"{A}:t1"},set(rows(self.far(held,row(),row("p","-5","2026-10-10"))[0])))
    def test_imported_history_of_the_last_weeks_is_still_refused(self):
        with self.assertRaisesRegex(shape.Problem,"possible duplicate"): self.far(self.with_history(("2026-11-16","5")),row(),row("n","-5","2026-11-16"))
        self.assertEqual(0,self.far(self.with_history(("2026-11-15","5")),row(),row("n","-5","2026-11-15"))[1]["added"])
    def test_a_day_that_begins_earlier_than_the_request(self):
        """GAP-6: in Tokyo a row of the first day can lie before the first moment asked for."""
        zone = ZoneInfo("Asia/Tokyo"); given = [row(),row("e",posted=at("2026-11-15",20)),row("l",posted=at("2026-11-16",1))]
        held = bank_merge.merge({},said(account(rows=given)),"2026-10-02",NOW,zone)[0]; self.assertEqual("2026-11-16",rows(held)[f"{A}:e"]["date"])
        self.assertEqual({f"{A}:t1",f"{A}:e"},set(rows(bank_merge.merge(held,said(account(rows=[row()])),START,NOW,zone)[0])))

    def test_rows_before_the_asked_for_days_stay(self):
        one = first(row("old",day="2026-10-01"),row("t1"))
        self.assertEqual({f"{A}:old",f"{A}:t1"},set(rows(merge(one,said(account(rows=[row("t1")])))[0])))

    def test_an_account_the_bank_left_out_stays_marked(self):
        """BANK-4."""
        one,_ = merge({},said(account(rows=[row()]),account("s1",name="Rainy Day Savings")))
        two,summary = merge(one,said(account("s1",name="Rainy Day Savings")))
        self.assertEqual((1,True,1),(summary["missing"],two[DATA]["accounts"][A]["syncMissing"],len(rows(two))))
        self.assertNotIn("syncMissing",merge(two,said(account(rows=[row()])))[0][DATA]["accounts"][A])

    def test_ignored_overridden_and_unrecognized_accounts(self):
        files = dict({DATA:dict(accounts={},transactions={})},**{"analysis-settings":dict(accountTypeOverrides={A:"ignore","simplefin:c1:x1":"savings"})})
        out,summary = merge(files,said(account(rows=[row(amount="bad")]),account("x1",name="Thing"),account("x2",name="Thing",rows=[row()])))
        self.assertEqual((["simplefin:c1:x1"],["simplefin:c1:x2"],"savings",1,{}),
            (list(out[DATA]["accounts"]),list(out[DATA]["unsupportedAccounts"]),out[DATA]["accounts"]["simplefin:c1:x1"]["subtype"],summary["unsupported"],rows(out)))

    def test_what_the_owner_made_and_imported_stays(self):
        """BANK-4."""
        imported = dict(id="csv-1",accountId=A,amount="5",date="2026-12-02",description="Old row",source="history-csv",status="posted")
        files = {DATA:dict(accounts={},transactions={"csv-1":imported},manualLoans={"l1":dict(id="l1",name="Made up")},historyImports=[dict(id="h1")],note="kept"),
            "transaction-overrides":{f"{A}:t1":dict(category="gifts",note="For Sam")},
            "analysis-settings":dict(rules=[dict(id="r1",match="kite",classification="expense")],expenseCategories=[dict(id="gifts",label="Gifts")],
                manualBills=[dict(id="b1",name="Rent",amount=900,dueDay=1)],overrides={f"{A}:t1":"expense"}),
            "budget-settings":dict(categoryBudgets={"gifts":50}),"projection-settings":dict(years=5),"card-payment-decisions":{}}
        before = copy.deepcopy(files)
        out,_ = merge(files,said(account(rows=[row()])))
        self.assertEqual(before,files)        # and the input is left alone
        for name in set(files)-{DATA}: self.assertEqual(before[name],out[name])
        self.assertEqual(imported,rows(out)["csv-1"])
        for section in ("manualLoans","historyImports","note"): self.assertEqual(before[DATA][section],out[DATA][section])

    def test_the_result_is_kept_exactly(self):
        out,_ = merge({},said(account(rows=[row(),row("t2",description="Half \U0001F600"*60)],balance="12.50"),account("k1",name="Rewards Card",balance=-3.5),account("x",name="Thing")))
        self.assertTrue(shape.same(out,shape.build(*shape.lay(out))))

    def test_imported_history_is_not_counted_twice(self):
        files = {DATA:dict(accounts={},transactions={"csv-1":dict(id="csv-1",accountId=A,amount="12.5",date="2026-12-20",source="history-csv")})}
        with self.assertRaisesRegex(shape.Problem,"possible duplicate"): merge(files,said(account(rows=[row()])))
        merge(files,said(account(rows=[row(pending=True)])))
        merge(files,said(account(rows=[row(amount="-12.51")])))

    def refused(self,result,words):
        files = first()
        before = copy.deepcopy(files)
        with self.assertRaisesRegex(shape.Problem,words): merge(files,result)
        self.assertEqual(before,files)

    def test_an_amount_that_is_not_whole_cents_is_refused(self):
        """BANK-5: never rounded, never skipped."""
        for bad in ("1.005","NaN","Infinity","1e3","$5","",None,True,[],{},.1+.2,float("nan"),Decimal("1.001"),Decimal("NaN")):
            self.refused(said(account(rows=[row("ok"),row("t9",bad)])),"transaction amount")
        for bad in ("1.005","twelve",False,[1]):
            for result in (account(balance=bad),account(**{"available-balance":bad})): self.refused(said(result),"balance")
        # One that Atlas does not count may be a fund or a coin. Its balance is left out, and the rest comes in.
        out,summary = merge({},said(account(),account("x",name="Thing",balance="0.01234567")))
        self.assertEqual(1,summary["unsupported"]); self.assertNotIn("ledger",out[DATA]["unsupportedAccounts"]["simplefin:c1:x"]); self.assertIn(A,out[DATA]["accounts"])

    def test_bad_ids_and_a_missing_account_list_are_refused(self):
        """BANK-5."""
        for result,words in ((said(account(),account()),"same account ID"),(said(account(rows=[row(),row()])),"same transaction ID"),
                (said(account(id=7)),"account without a text ID"),(said(account(id="")),"account without a text ID"),(said(account(conn_id=1)),"account without a text ID"),
                (said(account(rows=[row(id=5)])),"transaction without a text ID"),(said(account(rows=[row(id=None)])),"transaction without a text ID"),
                (said(account(rows=["x"])),"damaged transaction"),(said("x"),"damaged account"),(dict(accounts={}),"account list"),(dict(errors=["no"]),"account list"),([],"account list")):
            self.refused(result,words)

    def test_something_that_looks_like_a_secret_is_refused(self):
        self.refused(said(account(rows=[row("t9",description="https://made:up@host.example")])),"password, token or key")

    def test_what_the_connection_said_is_not_stored(self):
        out,summary = merge({},said(account(),errlist=[dict(code="con.auth",conn_id="c1",msg="Go to https://bank.example/login?x=1 or bank.example now "+"z"*400)]*12))
        self.assertEqual(dict(code="con.auth",connectionId="c1",accountId=None),out[DATA]["providerErrors"][0])
        self.assertNotIn("organizationUrl",out[DATA]["institutions"]["c1"])
        self.assertNotIn("bank.example",shape.write([out,summary]))
        self.assertEqual((10,200,12),(len(summary["warnings"]),len(summary["warnings"][0]),out[DATA]["lastSyncAttempt"]["warningCount"]))

    def test_an_account_keeps_its_rows_when_the_bank_sends_none(self):
        one = first(row(),row("t2"))
        two,summary = merge(one,said(account()))
        self.assertEqual(2,len(rows(two)))
        self.assertIn("no transactions",summary["warnings"][0])

    def test_an_account_keeps_its_rows_when_more_than_half_would_go(self):
        for held,sent,left in ((10,4,10),(10,5,5),(9,1,1),(20,9,20)):
            one = first(*(row(f"t{n}") for n in range(held)))
            two,summary = merge(one,said(account(rows=[row(f"t{n}") for n in range(sent)])))
            self.assertEqual((left,left==held),(len(rows(two)),bool(summary["warnings"])),(held,sent))

    def renumbered(self,files,result):
        before = copy.deepcopy(files)
        with self.assertRaises(shape.Problem) as seen: merge(files,result)
        self.assertEqual(("The bank feed gave known accounts new numbers, so nothing was stored",before),(str(seen.exception),files))

    def test_known_accounts_under_new_numbers_are_refused(self):
        one = first()
        for given in (account(conn_id="c2"),account("z9"),account("z9",conn_id="c9",conn_name="Made Up Bank")):
            self.renumbered(one,said(given))

    def test_new_accounts_next_to_known_ones_pass(self):
        one,_ = merge({},said(account(),account("a2")))       # two of one name
        for answer in (said(account(),account("a2"),account("a3")),said(account(),account("z9",name="Holiday Savings")),said(account("a2"))):
            merge(one,answer)
        merge(one,said(account("z9",currency="EUR")))
        other = said(account("z9"))
        other["connections"][0]["org_name"] = "Another Made Up Bank"
        merge(one,other)

    def test_known_rows_under_new_numbers_are_refused(self):
        days = [f"2026-12-{d:02d}" for d in range(1,11)]
        one = first(*(row(f"t{n}",day=d,amount=f"-{n+1}") for n,d in enumerate(days)))
        new = [row(f"n{n}",day=d,amount=f"-{n+1}") for n,d in enumerate(days)]
        self.renumbered(one,said(account(rows=new)))
        self.renumbered(one,said(account(rows=new[4:]+[row(f"l{n}",day=f"2026-12-{20+n}") for n in range(8)])))
        for code in ("gen.api","con.auth","act.failed"):       # also when the answer reports a problem
            self.renumbered(one,said(account(rows=new),errlist=[dict(code=code,msg="Made up",conn_id="c7",account_id="a1")]))
        merge(one,said(account(rows=new[:4])))                                       # too few to tell
        merge(one,said(account(rows=[*new[:9],row("t9",day=days[9],amount="-10")])))   # one known ID
        merge(one,said(account(rows=[dict(r,amount=f"-{n+500}") for n,r in enumerate(new)])))  # other purchases
        merge(one,said(account(rows=[dict(r,pending=True) for r in new])))

    def test_records_that_end_two_weeks_before_the_answer_join_on(self):
        old = [row(f"t{n}",day=f"2026-12-{n+1:02d}",amount=f"-{n+1}") for n in range(16)]
        later = [row(f"t{n}",day=f"2026-12-{n+1:02d}",amount=f"-{n+1}") for n in range(16,30)]
        one = first(*old)
        two,summary = merge(one,said(account(rows=old+later)))
        self.assertEqual((14,0,30),(summary["added"],summary["removed"],len(rows(two))))
        self.renumbered(one,said(account(rows=[dict(r,id="n"+r["id"]) for r in old+later])))

    def test_a_known_card_keeps_its_kind(self):
        given = said(account(name="Zorpay"))
        self.assertEqual({},merge({},given)[0][DATA]["accounts"])
        held = first(row())
        held[DATA]["accounts"][A].update(name="Zorpay",type="credit",subtype="credit_card")
        out,summary = merge(held,given)
        self.assertEqual(("credit_card","credit",0),(out[DATA]["accounts"][A]["subtype"],out[DATA]["accounts"][A]["type"],summary["unsupported"]))

    def test_what_was_imported_about_a_monthly_card_stays(self):
        held = first(row()); held[DATA]["delayedCardReconciliations"] = {A:dict(accountId=A,lastDebt=25)}
        self.assertEqual({A:dict(accountId=A,lastDebt=25)},merge(held,said(account(rows=[row()])))[0][DATA]["delayedCardReconciliations"])

if __name__=="__main__": unittest.main()
