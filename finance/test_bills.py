import unittest, finance, bills

CSV = "date,amount,description\n2026-12-04,-500.00,Sample rent\n2026-12-20,-42.00,Phone plan\n2026-12-21,-10.00,Coffee\n"
BILLS = [dict(name="rent",day=4,cents=50000),dict(name="phone",day=20,cents=4000),dict(name="insurance",day=12,cents=9500),dict(name="power",day=29,cents=6000)]

class Bills(unittest.TestCase):
    def setUp(self):
        self.c = finance.db(); self.addCleanup(self.c.close)
        finance.import_csv(self.c,"a","s",CSV,"2026-12-01","2026-12-31")
    def test_paid_differs_missing_and_upcoming(self):
        got = {b["name"]:b["status"] for b in bills.match(self.c,"a",BILLS,"2026-12-01","2026-12-31","2026-12-28")}
        self.assertEqual(got,dict(rent="paid",phone="differs",insurance="missing",power="upcoming"))
    def test_one_payment_settles_one_bill(self):
        twice = [dict(name="rent",day=4,cents=50000)]*2
        self.assertEqual([b["status"] for b in bills.match(self.c,"a",twice,"2026-12-01","2026-12-31","2026-12-28")],["paid","missing"])
    def test_a_near_match_cannot_take_another_bills_payment(self):
        both = [dict(name="rent",day=2,cents=60000),dict(name="rent",day=4,cents=50000)]
        self.assertEqual([b["status"] for b in bills.match(self.c,"a",both,"2026-12-01","2026-12-31","2026-12-28")],["missing","paid"])
    def billed(self,due,cents=10000,paid=None,name="phone"): return dict(name=name,due=due,cents=cents,paid_cents=paid)
    def test_overdue_bills_still_leave_the_account(self):
        r = bills.runway(5000,[],[],"2026-12-28",days=5,matched=[self.billed("2026-12-20",4000)])
        self.assertEqual((r["ending_cents"],r["lowest_cents"]),(1000,1000))
    def test_the_unpaid_rest_of_a_bill_is_still_owed(self):
        one = [dict(name="phone",date="2026-12-30",cents=10000)]
        def left(due,paid): return bills.runway(50000,one if due=="2026-12-30" else [],[],"2026-12-28",days=5,matched=[self.billed(due,paid=paid)])["ending_cents"]
        for due in ("2026-12-26","2026-12-30"):   # late, and paid early
            self.assertEqual([50000-left(due,p) for p in (None,2000,9500,10000,12000)],[10000,8000,500,0,0],due)
    def test_the_rest_of_an_early_payment_leaves_on_the_due_date(self):
        one = [dict(name="phone",date="2026-12-30",cents=10000)]
        r = bills.runway(100,one,[],"2026-12-28",days=5,matched=[self.billed("2026-12-30",paid=9500)])
        self.assertEqual(r["first_shortfall"],dict(date="2026-12-30",bill="phone",balance_cents=-400))
    def test_one_of_two_equal_bills_paid_leaves_the_other(self):
        two = [dict(name="phone",date="2026-12-30",cents=10000)]*2
        r = bills.runway(50000,two,[],"2026-12-28",days=5,matched=[self.billed("2026-12-30",paid=10000),self.billed("2026-12-30")])
        self.assertEqual(r["ending_cents"],40000)
    def test_month_end_dates(self):
        import datetime as dt
        got = bills.due_dates(dict(day=31),dt.date(2026,12,1),dt.date(2027,4,30))
        self.assertEqual([d.isoformat() for d in got],["2026-12-31","2027-01-31","2027-02-28","2027-03-31","2027-04-30"])
    def test_runway_takes_bills_before_income_on_the_same_day(self):
        r = bills.runway(40000,[dict(name="rent",day=1,cents=50000)],[dict(name="pay",day=1,cents=60000)],"2026-12-28",days=40)
        self.assertEqual((r["runway_days"],r["first_shortfall"]["bill"],r["lowest_cents"],r["ending_cents"]),(4,"rent",-10000,60000))
    def test_runway_past_the_horizon_is_unknown_not_forever(self):
        r = bills.runway(100000,[dict(name="x",date="2027-01-01",cents=1)],[],"2026-12-28",days=30)
        self.assertEqual((r["runway_days"],r["horizon_days"]),(None,30))
    def test_paid_bills_are_not_taken_twice(self):
        one = [dict(name="rent",date="2026-12-30",cents=50000)]
        self.assertEqual(bills.runway(100,one,[],"2026-12-28",days=5,matched=[self.billed("2026-12-30",50000,50000,"rent")])["ending_cents"],100)
    def test_target_and_bad_input(self):
        self.assertEqual(bills.target(9271,250000),dict(target_cents=250000,actual_cents=9271,gap_cents=240729,pct=3))
        import datetime as dt
        with self.assertRaises(ValueError): bills.target(1,0)
        for bad in (dict(name="x",day=1,cents=-1),dict(name="",day=1,cents=1),dict(name="x",day=32,cents=1)):
            with self.assertRaises(ValueError): bills.occurrences([bad],dt.date(2026,12,1),dt.date(2026,12,31))

if __name__=="__main__": unittest.main()
